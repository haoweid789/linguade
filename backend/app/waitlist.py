"""等待名单：访客在摸底结果页留邮箱，应用开放时发一次通知。

与站点隐私承诺对齐的硬约束（改动前先读 docs/Spec/2026-12-07-灵光整改方案落地/SPEC.md 第五节）：
  - 表里只有邮箱、退订凭证、登记时间；没有 open_id / 账号 / IP / UA / 任何学习数据，也不读会话 Cookie。
  - 退订即删除整行，不留软删除标记。
  - 重复提交不再下发退订凭证：否则知道别人邮箱的人可以替他退订。
  - 日志不打印邮箱。
"""
import csv
import io
import json
import re
import secrets
import time
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .models import WaitlistEntry
from .security import require_admin

router = APIRouter(tags=["waitlist"])

PUBLIC_PATHS = ("/api/waitlist", "/api/waitlist/unsubscribe")

# 本地部分 1–64 位且以字母数字开头、域名至少一个点、总长 ≤ 254；不追求覆盖 RFC 全集，只挡明显不是邮箱的输入。
# 首字符限制顺带保证导出 CSV 的邮箱列不会以 = + - @ 开头（表格软件会把这类单元格当公式）。
EMAIL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._%+\-]{0,63}@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}$")
MAX_ROWS = 20_000                 # 名单硬上限：防止被脚本灌满磁盘
_WINDOW, _LIMIT = 600, 5          # 同一 IP 10 分钟内最多 5 次提交
_MAX_KEYS = 10_000
_hits: dict[str, list[float]] = {}


async def get_db():
    from .models import SessionLocal
    async with SessionLocal() as s:
        yield s


def normalize_email(raw) -> str:
    if not isinstance(raw, str):
        return ""
    email = raw.strip().lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        return ""
    return email


def reset_waitlist_limits() -> None:
    """清空限速表（测试夹具用；由 security.reset_rate_limits 一并调用）。"""
    _hits.clear()


def _check_rate(ip: str) -> None:
    global _hits
    now = time.time()
    if len(_hits) >= _MAX_KEYS:
        _hits = {k: v for k, v in _hits.items() if v and v[-1] > now - _WINDOW}
    recent = [t for t in _hits.get(ip, []) if now - t < _WINDOW]
    if len(recent) >= _LIMIT:
        raise HTTPException(429, "提交太频繁，请 10 分钟后再试")
    recent.append(now)
    _hits[ip] = recent


def _client_ip(request: Request) -> str:
    from .auth import _client_ip as auth_client_ip
    return auth_client_ip(request)


@router.post("/api/waitlist")
async def join(payload: dict, request: Request, db: AsyncSession = Depends(get_db)):
    _check_rate(_client_ip(request))
    email = normalize_email(payload.get("email"))
    if not email:
        raise HTTPException(400, "邮箱格式不正确")
    if (await db.execute(select(WaitlistEntry.id).where(WaitlistEntry.email == email))).scalar_one_or_none():
        return {"ok": True, "status": "exists"}
    total = (await db.execute(select(func.count()).select_from(WaitlistEntry))).scalar_one()
    if total >= MAX_ROWS:
        raise HTTPException(503, "等待名单暂时无法登记，请稍后再试")
    token = secrets.token_urlsafe(32)
    db.add(WaitlistEntry(email=email, token=token))
    try:
        await db.commit()
    except IntegrityError:                      # 并发下同一邮箱同时写入：按已存在处理
        await db.rollback()
        return {"ok": True, "status": "exists"}
    return {"ok": True, "status": "joined", "token": token}


@router.post("/api/waitlist/unsubscribe")
async def unsubscribe(payload: dict, db: AsyncSession = Depends(get_db)):
    token = payload.get("token")
    if not isinstance(token, str) or not (16 <= len(token) <= 128):
        raise HTTPException(400, "退订凭证无效")
    res = await db.execute(delete(WaitlistEntry).where(WaitlistEntry.token == token))
    await db.commit()
    # 幂等：凭证不存在（已退订 / 已被管理员删除）同样返回成功，不泄露凭证是否有效以外的信息
    return {"ok": True, "removed": bool(res.rowcount)}


_UNSUB_PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex">
<title>灵光 Lingguang · 退出等待名单</title>
<style>
body{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;background:#fbfbf8;color:#1f2733}
main{max-width:30em;margin:12vh auto;padding:0 20px}
h1{font-size:22px;margin:0 0 10px}
button{font:inherit;font-weight:600;padding:10px 18px;border:0;border-radius:8px;background:#2c3a55;color:#fff;cursor:pointer}
button[disabled]{opacity:.6;cursor:default}
p.note{font-size:13.5px;color:#5c6675}
</style></head><body><main>
<h1>退出等待名单</h1>
<p id="msg">确认后，你的邮箱会从灵光 Lingguang 的等待名单里删除，不会再收到开放通知。</p>
<p><button id="go" type="button">确认退出</button></p>
<p class="note">等待名单只保存邮箱，不与任何学习数据关联；你的摸底结果始终只在你自己的浏览器里。</p>
</main>
<script>
(function () {
  var token = __TOKEN__;
  var go = document.getElementById("go"), msg = document.getElementById("msg");
  go.onclick = function () {
    go.disabled = true;
    fetch("/api/waitlist/unsubscribe", { method: "POST", credentials: "omit",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token: token }) })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); })
      .then(function (j) {
        go.hidden = true;
        msg.textContent = j.removed ? "已退出等待名单，邮箱已删除。" : "这个链接对应的邮箱已经不在等待名单里了。";
      })
      .catch(function () { go.disabled = false; msg.textContent = "没有成功，请稍后再点一次「确认退出」。"; });
  };
})();
</script></body></html>"""


@router.get("/api/waitlist/unsubscribe", response_class=HTMLResponse)
async def unsubscribe_page(token: str = ""):
    """通知邮件里的退订链接落在这里：只展示确认页，点按钮才真正退订。

    不在 GET 上直接删除，是因为邮件安全网关会预取链接，会把人误退订。"""
    safe = json.dumps(token[:128]).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return HTMLResponse(_UNSUB_PAGE.replace("__TOKEN__", safe),
                        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


def _row(e: WaitlistEntry) -> dict:
    created = e.created_at.isoformat(timespec="seconds") if isinstance(e.created_at, datetime) else str(e.created_at or "")
    return {"id": e.id, "email": e.email, "created_at": created,
            "unsubscribe_path": "/api/waitlist/unsubscribe?token=" + e.token}


@router.get("/api/admin/waitlist")
async def export(request: Request, format: str = "json", db: AsyncSession = Depends(get_db)):
    """管理员导出：发开放通知时，每封邮件带上该行的退订链接（站点域名 + unsubscribe_path）。"""
    await require_admin(request, db)
    rows = [_row(e) for e in (await db.execute(select(WaitlistEntry).order_by(WaitlistEntry.id))).scalars()]
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "email", "created_at", "unsubscribe_path"])
        for r in rows:
            w.writerow([r["id"], r["email"], r["created_at"], r["unsubscribe_path"]])
        return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="lingguang-waitlist.csv"',
                                 "Cache-Control": "private, no-store"})
    return {"ok": True, "count": len(rows), "items": rows}


@router.delete("/api/admin/waitlist/{entry_id}")
async def admin_remove(entry_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    """人工兜底：有人丢了退订凭证、来信要求删除时，由管理员按行删除。"""
    await require_admin(request, db)
    res = await db.execute(delete(WaitlistEntry).where(WaitlistEntry.id == entry_id))
    await db.commit()
    if not res.rowcount:
        raise HTTPException(404, "名单里没有这一行")
    return {"ok": True, "removed": True}
