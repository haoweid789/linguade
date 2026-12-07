# -*- coding: utf-8 -*-
"""安全对抗自测（2026-11-21）——从攻击者视角复跑 P0/P1/P2 的防线。

与 test_sync_api 同口径：httpx ASGITransport 直连 FastAPI，临时 SQLite。
每条用例都是「攻击动作 → 期望的拒绝/隔离结果」，可反复回归。

覆盖：
  1. IDOR：登录 A 后声称 B 的 open_id 推/拉轮次与快照 → 服务端一律按 A 归属
  2. 路径穿越：/api/exam-text/{id} 的编码穿越变体 → 404
  3. 限速绕过：伪造 X-Real-IP / X-Forwarded-For（对端非可信代理）→ 仍进同一限速桶
  4. 会话 Cookie 标志：HttpOnly + SameSite=Lax；X-Forwarded-Proto=https → Secure
  5. CORS 面：外部 Origin 的 POST → 响应不带 Access-Control-Allow-Origin
  6. 注入与畸形输入：SQL 风格用户名 / 引号 id / 超长密码 / 超大声明体
  7. 权限面：非管理员访问 /api/admin/* → 403
运行：python -m pytest tests/test_security_adversarial.py -q
"""
import asyncio
import os
import pathlib
import sys
import tempfile

_DB = pathlib.Path(tempfile.gettempdir()) / "lingguang_adv_test.db"
if _DB.exists():
    _DB.unlink()
os.environ["LINGUANG_DATABASE_URL"] = "sqlite+aiosqlite:///" + _DB.as_posix()
os.environ["LINGUANG_INVITE_CODE"] = "adv-invite"
os.environ["LINGUANG_ADMIN_USER"] = "owner"

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))

import httpx  # noqa: E402

from app.config import settings  # noqa: E402

# 注意：不在模块顶部改 settings（database_url / invite_code）——全量回归时多个
# 测试模块共享同一个 settings 单例，顶部赋值会互相覆盖。邀请码在每个用例内
# 临时设置并还原（见 _run），引擎沿用首个导入者绑定的库，init_db 保证建表。

from app.main import app  # noqa: E402


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _run(coro):
    """与 test_sync_api 同口径：每个用例在独立线程跑自己的事件循环。
    用例内临时改邀请码、结束后还原；engine.dispose 释放池内连接，
    防止 aiosqlite 连接跨循环（teardown 报 no running event loop）。"""
    import threading
    box = {}

    def target():
        old_invite = settings.invite_code
        settings.invite_code = "adv-invite"

        async def wrapped():
            try:
                return await coro
            finally:
                from app.models import engine
                await engine.dispose()

        try:
            box["out"] = asyncio.run(wrapped())
        except BaseException as e:  # noqa: BLE001
            box["err"] = e
        finally:
            settings.invite_code = old_invite

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join()
    if "err" in box:
        raise box["err"]
    return box.get("out")


_REG_SEQ = [0]

async def _register_login(c, username):
    _REG_SEQ[0] += 1
    uname = "%s_%d" % (username, _REG_SEQ[0])   # DB 是模块级持久的：用户名必须唯一
    r = await c.post("/api/auth/register", json={
        "username": uname, "password": "adv-pass-123456", "invite": "adv-invite"})
    assert r.status_code == 200, r.text
    r = await c.post("/api/auth/login", json={"username": uname, "password": "adv-pass-123456"})
    assert r.status_code == 200, r.text
    return uname


async def _two_users():
    """A/B 两个已登录客户端（各自独立 Cookie 池）。"""
    a, b = _client(), _client()
    await _register_login(a, "adv_user_a")
    await _register_login(b, "adv_user_b")
    ra = await a.get("/api/auth/me")
    rb = await b.get("/api/auth/me")
    return a, b, ra.json()["open_id"], rb.json()["open_id"]


# ---------- 1. IDOR：归属强制 ----------

def test_round_push_claiming_other_open_id_stays_owned_by_attacker():
    """登录 A 推轮次却声称 B 的 open_id：必须落到 A 自己名下，B 的桶无变化。"""
    async def go():
        from app.models import init_db
        await init_db()
        a, b, oid_a, oid_b = await _two_users()
        r = await a.post("/api/sync/round", json={
            "open_id": oid_b, "round_id": "atk-round-1", "module": "vocab",
            "payload": {"hacked": True, "at": 1}})
        assert r.status_code == 200
        assert r.json()["open_id"] == oid_a, "声称的 open_id 必须被服务端改写为登录者本人"
        # B 的桶里查不到这条
        r = await b.get("/api/sync/round?open_id=%s&module=vocab" % oid_b)
        assert r.status_code == 404, "攻击载荷不得出现在受害者桶里"
        # A 自己的桶里查得到（按 A 归属）
        r = await a.get("/api/sync/round?open_id=%s&module=vocab" % oid_a)
        assert r.status_code == 200 and r.json()["round_id"] == "atk-round-1"
        await a.aclose(); await b.aclose()
    _run(go())


def test_round_pull_with_victim_open_id_returns_attacker_own_data():
    """登录 A 用受害者的 open_id 拉：返回的是 A 自己的（或 404），绝不是 B 的载荷。"""
    async def go():
        from app.models import init_db
        await init_db()
        a, b, oid_a, oid_b = await _two_users()
        # B 先放一条真实数据
        r = await b.post("/api/sync/round", json={
            "open_id": oid_b, "round_id": "victim-round", "module": "vocab",
            "payload": {"secret": "victim-data", "at": 2}})
        assert r.status_code == 200
        # A 冒用 B 的 id 拉
        r = await a.get("/api/sync/round?open_id=%s&module=vocab" % oid_b)
        if r.status_code == 200:
            body = r.json()
            assert body["open_id"] == oid_a and body.get("payload", {}).get("secret") != "victim-data"
        else:
            assert r.status_code == 404
        await a.aclose(); await b.aclose()
    _run(go())


# ---------- 2. 路径穿越 ----------

def test_exam_text_traversal_variants_all_404():
    async def go():
        c = _client()
        await _register_login(c, "adv_trav")   # 有账号后 AuthGate 会先 401，这里登录进到端点本身
        for evil in ["..%2F..%2F..%2Fetc%2Fpasswd", "%2e%2e%2findex.json", "..",
                     "DE-0019%2F..%2F..%2Findex.json", "DE-0019%00"]:
            r = await c.get("/api/exam-text/" + evil)
            assert r.status_code == 404, "穿越变体 %r 应 404，实际 %d" % (evil, r.status_code)
        # "./DE-0019" 会被路径规范化成合法 id：只允许返回这份合法文件本身
        r = await c.get("/api/exam-text/./DE-0019")
        if r.status_code == 200:
            assert r.json().get("id") == "DE-0019", "规范化路径不得泄漏其他内容"
        await c.aclose()
    _run(go())


# ---------- 3. 限速绕过 ----------

def test_rate_limit_ignores_spoofed_proxy_headers():
    """对端非可信代理时，伪造 X-Real-IP 每次换一个也不能绕过限速桶。"""
    async def go():
        from app.models import init_db
        await init_db()
        async with _client() as c:
            codes = []
            for i in range(7):
                r = await c.post("/api/auth/register", json={
                    "username": "spoof_%d" % i, "password": "x" * 12, "invite": "adv-invite"},
                    headers={"X-Real-IP": "1.2.3.%d" % i, "X-Forwarded-For": "10.0.0.%d" % i})
                codes.append(r.status_code)
            assert 429 in codes, "伪造头连发 7 次必须触发限速：%s" % codes
    _run(go())


# ---------- 4. 会话 Cookie 标志 ----------

def test_session_cookie_flags():
    async def go():
        from app.models import init_db
        await init_db()
        async with _client() as c:
            await c.post("/api/auth/register", json={
                "username": "cookie_user", "password": "adv-pass-123456", "invite": "adv-invite"})
            r = await c.post("/api/auth/login", json={
                "username": "cookie_user", "password": "adv-pass-123456"})
            sc = r.headers.get("set-cookie", "")
            assert "httponly" in sc.lower(), "会话 Cookie 必须 HttpOnly"
            assert "samesite=lax" in sc.lower(), "会话 Cookie 必须 SameSite=Lax（CSRF 缓解）"
            assert "secure" not in sc.lower(), "纯 HTTP 测试环境下不应有 Secure（部署侧 HTTPS 时自动带）"
            # 带转发协议头 → Secure
            r2 = await c.post("/api/auth/login", json={
                "username": "cookie_user", "password": "adv-pass-123456"},
                headers={"X-Forwarded-Proto": "https"})
            assert "secure" in r2.headers.get("set-cookie", "").lower(), \
                "HTTPS 反代下必须下发 Secure Cookie"
    _run(go())


# ---------- 5. CORS 面 ----------

def test_foreign_origin_gets_no_cors_grant():
    """默认 CORS 关闭：外部站点的跨源 POST 响应不得携带 ACAO，浏览器会拦截读取。"""
    async def go():
        from app.models import init_db
        await init_db()
        async with _client() as c:
            r = await c.post("/api/auth/login", json={"username": "x", "password": "y"},
                             headers={"Origin": "https://evil.example"})
            assert r.headers.get("access-control-allow-origin") is None, \
                "外部 Origin 不得获得跨源许可"
    _run(go())


# ---------- 6. 注入与畸形输入 ----------

def test_sql_style_username_fails_gracefully():
    async def go():
        c = _client()
        r = await c.post("/api/auth/login", json={
            "username": "' OR '1'='1' --", "password": "whatever-1"})
        assert r.status_code in (401, 422, 400), r.status_code
        await _register_login(c, "adv_sql")    # 登录后测 exam-text 的畸形 id
        r2 = await c.get("/api/exam-text/%27%20OR%201%3D1%20--")
        assert r2.status_code == 404
        await c.aclose()
    _run(go())


def test_oversized_password_rejected():
    async def go():
        from app.models import init_db
        await init_db()
        async with _client() as c:
            r = await c.post("/api/auth/register", json={
                "username": "longpw", "password": "x" * 2000, "invite": "adv-invite"})
            assert r.status_code in (400, 422), "超长密码必须被拒（scrypt 前占内存）"
    _run(go())


def test_oversized_declared_body_is_413():
    """Content-Length 声称 30MB → 中间件直接 413，不进业务逻辑。"""
    async def go():
        from app.models import init_db
        await init_db()
        async with _client() as c:
            r = await c.post("/api/sync/round", content=b"{}",
                             headers={"Content-Type": "application/json",
                                      "Content-Length": str(30 * 1024 * 1024)})
            assert r.status_code == 413, r.status_code
    _run(go())


def test_wrong_invite_code_rejected():
    async def go():
        from app.models import init_db
        await init_db()
        async with _client() as c:
            r = await c.post("/api/auth/register", json={
                "username": "noinvite", "password": "adv-pass-123456", "invite_code": "wrong-code"})
            assert r.status_code in (400, 403, 422), "邀请码错误不得注册成功"
    _run(go())


# ---------- 7. 权限面 ----------

def test_non_admin_blocked_from_admin_endpoints():
    async def go():
        from app.models import init_db
        await init_db()
        a, _, _, _ = await _two_users()
        r = await a.get("/api/admin/settings")
        assert r.status_code in (401, 403), "非管理员访问 /api/admin/settings 必须 401/403，实际 %d" % r.status_code
        await a.aclose()
    _run(go())
