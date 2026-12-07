"""同步快照归属与越权防护的接口级回归（3.21.0 配套）。

用 httpx ASGITransport 直连 FastAPI，落临时 SQLite。覆盖：
  1. 登录 → POST /api/sync upsert → GET 拉回同一份快照
  2. 归属强制：登录 A 后带 B 的 open_id 请求，服务端一律按 A 的 open_id 处理（防越权读写）
  3. 有账号后匿名访问 /api/sync 必须 401
  4. DELETE /api/sync 清空云端档案后 GET 404
运行：python -m pytest tests/test_sync_api.py -q
"""
import asyncio
import os
import pathlib
import sys
import tempfile
import threading

_DB = pathlib.Path(tempfile.gettempdir()) / "lingguang_sync_test.db"
if _DB.exists():
    _DB.unlink()
os.environ["LINGUANG_DATABASE_URL"] = "sqlite+aiosqlite:///" + _DB.as_posix()
os.environ["LINGUANG_INVITE_CODE"] = "test-invite"
os.environ["LINGUANG_ADMIN_USER"] = "owner"

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))

import httpx  # noqa: E402

from app.config import settings  # noqa: E402

settings.database_url = os.environ["LINGUANG_DATABASE_URL"]
settings.invite_code = "test-invite"
settings.admin_user = "owner"

from app.main import app  # noqa: E402


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _run(coro):
    """与 e2e 同会话时的 asyncio.run 必炸坑：线程内独立跑事件循环"""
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


async def _flow():
    from app.models import SessionLocal, init_db

    await init_db()

    async with _client() as a, _client() as b, _client() as anon:
        # 两个账号（首账号成为管理员，与本文件 settings 一致）
        r = await a.post("/api/auth/register", json={
            "username": "owner", "password": "secret123", "invite": "test-invite"})
        assert r.status_code == 200
        oid_a = r.json()["open_id"]

        r = await b.post("/api/auth/register", json={
            "username": "learner2", "password": "secret456", "invite": "test-invite"})
        assert r.status_code == 200
        oid_b = r.json()["open_id"]

        # 匿名（有账号库）必须被拦
        r = await anon.get("/api/sync", params={"open_id": oid_a})
        assert r.status_code == 401, "有账号后匿名拉取必须 401"
        r = await anon.post("/api/sync", json={"open_id": oid_a, "snapshot": {"xp": 1}})
        assert r.status_code == 401, "有账号后匿名推送必须 401"

        # A 推一份快照，GET 拉回同一份
        r = await a.post("/api/sync", json={
            "open_id": "x" * 16, "profile": {"name": "A"},
            "snapshot": {"xp": 100, "diagnosed": True, "log": [{"t": 1, "type": "vocab", "item": "Haus", "ok": True}]}})
        assert r.status_code == 200 and r.json()["ok"] is True
        assert r.json()["open_id"] == oid_a, "登录态下服务端应忽略客户端自报的 open_id"

        r = await a.get("/api/sync", params={"open_id": oid_a})
        assert r.status_code == 200 and r.json()["snapshot"]["xp"] == 100

        # B 也推一份不同的快照
        r = await b.post("/api/sync", json={
            "open_id": "y" * 16, "profile": {"name": "B"}, "snapshot": {"xp": 999, "diagnosed": True}})
        assert r.status_code == 200

        # 归属强制：A 带 B 的 open_id 读/写，服务端一律落回 A 自己的数据
        r = await a.get("/api/sync", params={"open_id": oid_b})
        assert r.status_code == 200 and r.json()["snapshot"]["xp"] == 100, "登录 A 读 B 的 open_id 必须强制回 A 的快照"
        r = await a.post("/api/sync", json={
            "open_id": oid_b, "snapshot": {"xp": 12345, "diagnosed": True}})
        assert r.status_code == 200 and r.json()["open_id"] == oid_a, "登录 A 写 B 的 open_id 必须强制写进 A 的档案"
        r = await b.get("/api/sync", params={"open_id": oid_b})
        assert r.json()["snapshot"]["xp"] == 999, "A 的越权写入不得污染 B 的快照"

        # 学情统计同样按账号归属
        r = await a.get(f"/api/stats/{oid_b}")
        assert r.status_code == 200, "统计接口也应按登录态归属返回 A 的数据"

        # 清空云端档案：DELETE 后 GET 404
        r = await a.delete("/api/sync", params={"open_id": oid_a})
        assert r.status_code == 200 and r.json()["ok"] is True
        r = await a.get("/api/sync", params={"open_id": oid_a})
        assert r.status_code == 404


def test_sync_ownership_flow():
    from app.models import engine

    _run(_flow())
    _run(engine.dispose())
    try:
        _DB.unlink()
    except OSError:   # Windows 上引擎句柄释放略滞后，临时文件清不掉可忽略
        pass

def test_sync_empty_snapshot_rejection():
    """空快照不得覆盖云端非空快照：真空设备误同步时学为守护"""
    import os as _os, pathlib as _p, sys as _s
    _s.path.insert(0, str(_p.Path(__file__).resolve().parents[1] / "backend"))
    os.environ["LINGUANG_DATABASE_URL"] = os.environ["LINGUANG_DATABASE_URL"]  # earlier module set it

    async def _flow2():
        import httpx
        from app.main import app
        from app.models import SessionLocal, init_db
        await init_db()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            # Fresh account.
            r = await c.post("/api/auth/register", json={
                "username": "owner2", "password": "secret123", "invite": "test-invite"})
            assert r.status_code == 200, r.text
            oid = r.json()["open_id"]
            # A rich snapshot.
            r = await c.post("/api/sync", json={
                "open_id": oid,
                "snapshot": {"diagnosed": True, "xp": 50, "log": [{"t": 1}], "cards": {"Haus": {}}, "wordbank": [], "wrong": []},
                "profile": {"name": "A"}, "ability": {}, "log": []})
            assert r.status_code == 200 and r.json()["ok"] is True, r.text
            # Vacuum snapshot attempt.
            r = await c.post("/api/sync", json={
                "open_id": oid,
                "snapshot": {"diagnosed": False, "xp": 0, "log": [], "cards": {}, "wordbank": [], "wrong": []},
                "profile": {"name": "A"}, "ability": {}, "log": []})
            assert r.status_code == 200 and r.json()["ok"] is False, "空快照覆盖应被拒绝"
            # Cloud still intact.
            r = await c.get("/api/sync", params={"open_id": oid})
            assert r.json()["snapshot"]["xp"] == 50
            r = await c.get("/api/sync", params={"open_id": oid})
            assert r.json()["snapshot"]["diagnosed"] is True

    _run(_flow2())


# ---------- 2026-11-18：单词轮次进度 /api/sync/round ----------
def test_round_progress_upsert_pull_and_drop():
    """轮次 upsert → 拉回同一份 → DELETE 清空；并校验迁移后的列确实存在。"""

    async def _flow3():
        import httpx
        from sqlalchemy import text
        from app.main import app
        from app.models import SessionLocal, init_db

        await init_db()

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post("/api/auth/register", json={
                "username": "owner3", "password": "secret123", "invite": "test-invite"})
            assert r.status_code == 200, r.text
            oid = r.json()["open_id"]

            # 匿名被拦（与 /api/sync 同口径）：换一个没有会话 Cookie 的客户端
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://test") as anon:
                r = await anon.get("/api/sync/round", params={"open_id": oid, "module": "vocab"})
            assert r.status_code == 401, "有账号后匿名拉取轮次必须 401"

            # 没有轮次时 404（前端据此从第 1 张开始）
            r = await c.get("/api/sync/round", params={"open_id": oid, "module": "vocab"})
            assert r.status_code == 404, r.text

            # upsert 一次
            payload = {"queue": ["Haus", "Zeit"], "idx": 2, "done": [{"de": "Haus", "v": 2}],
                       "snapshot": {"words": ["Haus"], "cards": {}, "fsrs": {}, "notes": {}}}
            r = await c.post("/api/sync/round", json={
                "open_id": "y" * 16, "round_id": "r1abc", "module": "vocab", "payload": payload})
            assert r.status_code == 200 and r.json()["ok"] is True, r.text
            assert r.json()["open_id"] == oid, "登录态下服务端应忽略自报 open_id"

            # 拉回
            r = await c.get("/api/sync/round", params={"open_id": oid, "module": "vocab"})
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["round_id"] == "r1abc" and body["payload"]["idx"] == 2

            # 同 (open_id, module, round_id) 再 upsert 不应新增一行
            r = await c.post("/api/sync/round", json={
                "open_id": oid, "round_id": "r1abc", "module": "vocab",
                "payload": {"queue": ["Haus"], "idx": 1, "done": []}})
            assert r.status_code == 200
            async with SessionLocal() as s:
                n = (await s.execute(text(
                    "SELECT COUNT(*) FROM round_progress WHERE module='vocab' AND open_id=:o"),
                    {"o": oid})).scalar()
            assert n == 1, "同轮次 upsert 应覆盖而不是新增：%r" % n

            # 拉回应是最新一份
            r = await c.get("/api/sync/round", params={"open_id": oid, "module": "vocab"})
            assert r.json()["payload"]["idx"] == 1

            # 迁移列：answer_logs / wrong_items / words 的新列应存在
            async with SessionLocal() as s:
                for table, col in [("answer_logs", "round_id"), ("answer_logs", "ability"),
                                   ("wrong_items", "source_exam"), ("wrong_items", "round_id"),
                                   ("words", "qa"), ("words", "reg"),
                                   ("words", "form_of"), ("words", "audio")]:
                    rows = (await s.execute(text(f"PRAGMA table_info({table})"))).fetchall()
                    names = {row[1] for row in rows}
                    assert col in names, "%s.%s 缺失（迁移未生效）" % (table, col)

            # DELETE 清空
            r = await c.delete("/api/sync/round", params={"open_id": oid, "module": "vocab"})
            assert r.status_code == 200 and r.json()["removed"] == 1, r.text
            r = await c.get("/api/sync/round", params={"open_id": oid, "module": "vocab"})
            assert r.status_code == 404, "清空后应回到 404"

    _run(_flow3())


# ---------- 2026-11-18：考试结构 /api/exam-plan ----------
def test_exam_plan_endpoint_returns_structure():
    """库里应能读到 12 个考试 / 48 条模块；这是「真题结构」的唯一数据源（题目表另计）。"""

    async def _flow4():
        import httpx
        from app.main import app
        from app.models import ExamPaper, ExamTask, SessionLocal, init_db

        await init_db()

        # 测试库是独立的临时 SQLite，这里把 exam-plan.js 的结构灌进去（与
        # scripts/import_exam_plan.py 同一套字段映射），否则查出来是空的。
        import json as _json
        import re as _re
        src = open("src/data/exam-plan.js", encoding="utf-8").read()
        plan = _json.loads(_re.search(r"window\.LD_EXAM_PLAN\s*=\s*(\{.*\});", src, _re.S).group(1))
        async with SessionLocal() as s:
            for e in plan["exams"]:
                await s.merge(ExamPaper(
                    exam_id=e["exam_id"], name=e.get("name", ""), provider=e.get("provider", ""),
                    level_code=e.get("level_code", ""),
                    official_wordlist=bool(e.get("official_wordlist")),
                    url=e.get("url", ""),
                    pass_criteria={},
                ))
            for t in plan["tasks"]:
                await s.merge(ExamTask(
                    task_id=int(t["task_id"]), exam_id=t["exam_id"], module=t.get("module", ""),
                    part=t.get("part", ""), minutes=int(t.get("minutes", 0)),
                    items=int(t.get("items", 0)), task_type=t.get("task_type", ""),
                    description_zh=t.get("description_zh", ""),
                ))
            await s.commit()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post("/api/auth/register", json={
                "username": "owner4", "password": "secret123", "invite": "test-invite"})
            assert r.status_code == 200, r.text

            r = await c.get("/api/exam-plan")
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["ok"] is True
            assert len(body["exams"]) >= 12, "应有 12 个考试：%d" % len(body["exams"])
            assert body["task_count"] >= 48, "应有 48 条模块：%d" % body["task_count"]

            ids = {e["exam_id"] for e in body["exams"]}
            assert {"TESTDAF", "GOETHE_B1", "TELC_B1", "OSD"} <= ids, ids

            testdaf = next(e for e in body["exams"] if e["exam_id"] == "TESTDAF")
            mods = {t["module"] for t in testdaf["tasks"]}
            assert mods == {"Lesen", "Hören", "Schreiben", "Sprechen"}, mods
            lesen = next(t for t in testdaf["tasks"] if t["module"] == "Lesen")
            assert lesen["minutes"] == 60 and lesen["items"] == 30, lesen

    _run(_flow4())


# ---------- 2026-11-18 H4：进程内缓存 LRU 上限 ----------
def test_memory_cache_bounded_and_expires():
    """没有 Redis 时，进程内缓存必须有条数上限（LRU），过期项会被清掉。"""

    async def _flow5():
        from app import cache

        # 直接触碰内部状态（单测语义：不经过 Redis 分支）
        cache._memory.clear()
        cache._mem_bytes = 0
        saved = cache.MAX_ENTRIES
        try:
            cache.MAX_ENTRIES = 8
            for i in range(20):
                await cache.set("k%d" % i, {"v": i}, ttl=60)
            assert len(cache._memory) <= 8, "超过 MAX_ENTRIES 应被 LRU 逐出，实际 %d" % len(cache._memory)
            assert cache.stats()["entries"] == len(cache._memory)

            # 最早写入的应被逐出
            assert await cache.get("k0") is None
            assert await cache.get("k19") is not None

            # 过期项在下次 set 时被顺手清掉
            await cache.set("exp", {"v": 1}, ttl=-1)
            await cache.set("fresh", {"v": 1}, ttl=60)
            assert await cache.get("exp") is None
        finally:
            cache.MAX_ENTRIES = saved
            cache._memory.clear()
            cache._mem_bytes = 0

        # 大对象（如音频 base64）在没有 Redis 时不应进内存
        big = {"b64": "A" * (cache.MAX_ENTRY_BYTES + 100)}
        await cache.set("big", big, ttl=60)
        assert "big" not in cache._memory, "超过 max_entry_bytes 的条目不应进内存"

    _run(_flow5())
