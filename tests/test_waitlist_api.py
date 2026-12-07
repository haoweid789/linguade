"""等待名单接口级回归（整改方案第三节；SPEC 第五节）。

用 httpx ASGITransport 直连 FastAPI，落临时 SQLite。覆盖：
  1. 登记三态：joined（下发退订凭证）/ exists（不再下发凭证）/ 格式不合法 400
  2. 公开路径：有账号之后匿名仍可登记与退订
  3. 隐私约束：表结构只有邮箱 / 凭证 / 时间，带着登录 Cookie 提交也不产生任何关联
  4. 限速：同一 IP 10 分钟内第 6 次提交 429
  5. 退订：凭证正确即删除整行，重复退订幂等；GET 确认页不执行退订、不反射脚本
  6. 管理员导出 JSON / CSV 与按行删除；匿名 401、普通账号 403
运行：python -m pytest tests/test_waitlist_api.py -q
"""
import asyncio
import os
import pathlib
import secrets
import sys
import tempfile

_DB = pathlib.Path(tempfile.gettempdir()) / "lingguang_waitlist_test.db"
if _DB.exists():
    _DB.unlink()
os.environ["LINGUANG_DATABASE_URL"] = "sqlite+aiosqlite:///" + _DB.as_posix()
os.environ["LINGUANG_INVITE_CODE"] = "test-invite"

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))

import httpx  # noqa: E402

from app.config import settings  # noqa: E402

settings.database_url = os.environ["LINGUANG_DATABASE_URL"]
settings.invite_code = "test-invite"

from app.main import app  # noqa: E402


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _run(coro):
    """与 test_auth_api._run 相同：全量会话里主线程可能残留事件循环，此时换线程跑。"""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    import threading

    box = {}

    def target():
        try:
            box["out"] = asyncio.run(coro)
        except BaseException as e:  # noqa: BLE001
            box["err"] = e

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join()
    if "err" in box:
        raise box["err"]
    return box.get("out")


async def _make_account(is_admin):
    """直接建账号 + 会话（与 create_admin.py 同一条路），不占用注册限速，也不依赖别的测试留下的数据。"""
    from app.models import Account, SessionLocal
    from app.security import create_session

    tag = secrets.token_hex(4)
    async with SessionLocal() as db:
        acc = Account(username="wl_%s_%s" % ("adm" if is_admin else "usr", tag), password_hash="x",
                      is_admin=is_admin, open_id="u" + secrets.token_hex(8))
        db.add(acc)
        await db.commit()
        await db.refresh(acc)
        return await create_session(db, acc), acc.open_id


async def _rows():
    from sqlalchemy import select

    from app.models import SessionLocal, WaitlistEntry

    async with SessionLocal() as db:
        return list((await db.execute(select(WaitlistEntry).order_by(WaitlistEntry.id))).scalars())


async def _flow():
    from app.models import WaitlistEntry, init_db
    from app.security import reset_rate_limits

    await init_db()
    reset_rate_limits()
    tag = secrets.token_hex(3)
    mail = "kai.%s@example.com" % tag

    # 表结构就是隐私边界：多一列都要回到 SPEC 重新过一遍
    assert {c.name for c in WaitlistEntry.__table__.columns} == {"id", "email", "token", "created_at"}
    assert not WaitlistEntry.__table__.foreign_keys, "等待名单不得与账号 / 学习数据建立外键"

    user_token, user_open_id = await _make_account(False)
    admin_token, _ = await _make_account(True)

    async with _client() as anon:
        # --- 登记：joined ---（此时库里已有账号，匿名访问其它 /api 会 401，等待名单必须仍然公开）
        assert (await anon.get("/api/queue", params={"open_id": "u-anonymous"})).status_code == 401
        r = await anon.post("/api/waitlist", json={"email": "  " + mail.upper() + " "})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["ok"] is True and body["status"] == "joined" and len(body["token"]) >= 32, body
        token = body["token"]
        assert "set-cookie" not in {k.lower() for k in r.headers}, "登记接口不得下发 Cookie"

        # --- 重复：exists，且不再下发凭证 ---
        for variant in (mail, mail.upper(), " " + mail):
            r = await anon.post("/api/waitlist", json={"email": variant})
            assert r.status_code == 200 and r.json() == {"ok": True, "status": "exists"}, r.text

        # --- 失败：格式不合法 ---
        reset_rate_limits()
        bad = ["", "abc", "a@b", "a b@c.de", "a@b..de", "@x.com", "=cmd@x.com", "+a@x.com",
               "x" * 250 + "@example.com", 123, None, ["a@b.de"]]
        for i, value in enumerate(bad):
            if i and i % 4 == 0:
                reset_rate_limits()
            r = await anon.post("/api/waitlist", json={"email": value})
            assert r.status_code == 400, (value, r.status_code, r.text)
        reset_rate_limits()
        r = await anon.post("/api/waitlist", json={})
        assert r.status_code == 400

        rows = [e for e in await _rows() if e.email == mail]
        assert len(rows) == 1 and rows[0].token == token, "只应有一行，邮箱已规范化为小写"

    # --- 带登录 Cookie 提交：照常登记，但行里没有任何账号痕迹 ---
    mail2 = "second.%s@example.com" % tag
    async with _client() as logged_in:
        logged_in.cookies.set("lingguang_session", user_token)
        assert (await logged_in.get("/api/auth/me")).json()["authenticated"] is True
        r = await logged_in.post("/api/waitlist", json={"email": mail2, "open_id": user_open_id})
        assert r.status_code == 200 and r.json()["status"] == "joined"
        token2 = r.json()["token"]
    from sqlalchemy import text

    from app.models import SessionLocal

    async with SessionLocal() as db:
        dump = repr((await db.execute(text("SELECT * FROM waitlist"))).fetchall())
    assert user_open_id not in dump, "等待名单里不得出现 open_id"

    async with _client() as anon:
        # --- 限速：同一 IP 10 分钟内第 6 次 429 ---
        reset_rate_limits()
        for i in range(5):
            r = await anon.post("/api/waitlist", json={"email": mail})
            assert r.status_code == 200, (i, r.text)
        r = await anon.post("/api/waitlist", json={"email": "late.%s@example.com" % tag})
        assert r.status_code == 429 and "频繁" in r.json()["detail"], r.text
        assert not [e for e in await _rows() if e.email.startswith("late.")], "被限速的提交不得入库"
        reset_rate_limits()

        # --- 退订确认页：GET 不执行退订，也不反射脚本 ---
        r = await anon.get("/api/waitlist/unsubscribe", params={"token": token})
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
        assert "确认退出" in r.text and "灵光 Lingguang" in r.text
        assert [e for e in await _rows() if e.email == mail], "打开确认页不应直接退订（邮件网关会预取链接）"
        evil = '</script><script>alert(1)</script>'
        r = await anon.get("/api/waitlist/unsubscribe", params={"token": evil})
        assert r.status_code == 200 and "<script>alert(1)" not in r.text

        # --- 退订：凭证错误 / 未知 / 正确 / 重复 ---
        assert (await anon.post("/api/waitlist/unsubscribe", json={"token": "short"})).status_code == 400
        assert (await anon.post("/api/waitlist/unsubscribe", json={})).status_code == 400
        r = await anon.post("/api/waitlist/unsubscribe", json={"token": "x" * 43})
        assert r.status_code == 200 and r.json() == {"ok": True, "removed": False}
        r = await anon.post("/api/waitlist/unsubscribe", json={"token": token})
        assert r.status_code == 200 and r.json() == {"ok": True, "removed": True}
        assert not [e for e in await _rows() if e.email == mail], "退订即删除整行"
        r = await anon.post("/api/waitlist/unsubscribe", json={"token": token})
        assert r.json() == {"ok": True, "removed": False}, "重复退订幂等"
        # 退订后可以重新登记，拿到新的凭证
        r = await anon.post("/api/waitlist", json={"email": mail})
        assert r.json()["status"] == "joined" and r.json()["token"] != token

        # --- 管理员导出：匿名 401 ---
        assert (await anon.get("/api/admin/waitlist")).status_code == 401
        assert (await anon.delete("/api/admin/waitlist/1")).status_code == 401

    async with _client() as user:
        user.cookies.set("lingguang_session", user_token)
        assert (await user.get("/api/admin/waitlist")).status_code == 403
        assert (await user.get("/api/admin/waitlist", params={"format": "csv"})).status_code == 403
        assert (await user.delete("/api/admin/waitlist/1")).status_code == 403

    async with _client() as admin:
        admin.cookies.set("lingguang_session", admin_token)
        r = await admin.get("/api/admin/waitlist")
        assert r.status_code == 200, r.text
        data = r.json()
        mine = [it for it in data["items"] if it["email"] in (mail, mail2)]
        assert data["ok"] is True and data["count"] == len(data["items"]) and len(mine) == 2, data
        for it in mine:
            assert set(it) == {"id", "email", "created_at", "unsubscribe_path"}, it
            assert it["unsubscribe_path"].startswith("/api/waitlist/unsubscribe?token=")
        r = await admin.get("/api/admin/waitlist", params={"format": "csv"})
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
        assert "attachment" in r.headers["content-disposition"]
        lines = r.text.lstrip("\ufeff").splitlines()
        assert lines[0] == "id,email,created_at,unsubscribe_path"
        assert any(mail2 in line and token2 in line for line in lines[1:])

        # 人工兜底：按行删除
        target = [it for it in mine if it["email"] == mail2][0]
        assert (await admin.delete("/api/admin/waitlist/%d" % target["id"])).json() == {"ok": True, "removed": True}
        assert (await admin.delete("/api/admin/waitlist/%d" % target["id"])).status_code == 404
        assert not [e for e in await _rows() if e.email == mail2]


def test_waitlist_api_flow():
    from app.models import engine

    _run(_flow())
    _run(engine.dispose())
    try:
        _DB.unlink()
    except OSError:
        pass


def test_email_rule_is_shared_with_mock_and_frontend():
    """三处邮箱规则必须是同一条：真实后端、mock 后端、结果页前端。"""
    import re

    root = pathlib.Path(__file__).resolve().parents[1]
    backend = re.search(r'EMAIL_RE = re\.compile\(r"([^"]+)"\)', (root / "backend/app/waitlist.py").read_text(encoding="utf-8")).group(1)
    mock = re.search(r'WAITLIST_EMAIL_RE = re\.compile\(\s*r"([^"]+)"\)', (root / "tools/mock_backend.py").read_text(encoding="utf-8")).group(1)
    front = re.search(r"WL_EMAIL_RE = /(.+)/;", (root / "site/funnel.js").read_text(encoding="utf-8")).group(1)
    assert backend == mock == front, (backend, mock, front)
