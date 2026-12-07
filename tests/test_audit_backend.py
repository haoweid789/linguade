import asyncio
import pathlib
import sys
import threading
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))

main_mod = None
settings = None


def _load():
    global main_mod, settings
    if main_mod is None:
        from app import main as loaded_main
        from app.config import settings as loaded_settings
        main_mod, settings = loaded_main, loaded_settings


def _run(coro):
    box = {}

    def target():
        try:
            box["out"] = asyncio.run(coro)
        except BaseException as exc:
            box["err"] = exc

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join()
    if "err" in box:
        raise box["err"]
    return box.get("out")


async def _cleanup_audit_rows():
    from sqlalchemy import delete, select
    from app.models import Account, AnswerLog, RoundProgress, StudySession, SyncSnapshot, User, WrongItem, SessionLocal

    prefixes = ("audit_", "reset_", "quota_")
    async with SessionLocal() as db:
        accounts = (await db.execute(select(Account).where(
            Account.username.startswith(prefixes[0])
        ))).scalars().all()
        for prefix in prefixes[1:]:
            accounts.extend((await db.execute(select(Account).where(
                Account.username.startswith(prefix)
            ))).scalars().all())
        open_ids = [account.open_id for account in accounts]
        user_ids = [user.id for user in (await db.execute(select(User).where(
            User.open_id.in_(open_ids)
        ))).scalars().all()]
        for model in (AnswerLog, WrongItem, StudySession):
            if user_ids:
                await db.execute(delete(model).where(model.user_id.in_(user_ids)))
        if open_ids:
            await db.execute(delete(SyncSnapshot).where(SyncSnapshot.open_id.in_(open_ids)))
            await db.execute(delete(RoundProgress).where(RoundProgress.open_id.in_(open_ids)))
            await db.execute(delete(User).where(User.open_id.in_(open_ids)))
            await db.execute(delete(Account).where(Account.open_id.in_(open_ids)))
        await db.commit()


@pytest.fixture(autouse=True)
def _isolate_audit_accounts():
    _load()
    from app.models import init_db
    _run(init_db())
    _run(_cleanup_audit_rows())
    yield
    _run(_cleanup_audit_rows())


def test_empty_database_denies_anonymous_sync_by_default():
    async def flow():
        old_accounts = main_mod.accounts_exist
        old_settings = main_mod.settings

        async def no_accounts(db):
            return False

        main_mod.accounts_exist = no_accounts
        main_mod.settings = SimpleNamespace(allow_anonymous_sync=False)
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=main_mod.app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/sync", json={"open_id": "audit-empty-db", "snapshot": {"xp": 1}}
                )
                assert response.status_code == 401
        finally:
            main_mod.accounts_exist = old_accounts
            main_mod.settings = old_settings

    _run(flow())


def test_identical_sync_is_idempotent_and_stale_revision_conflicts():
    async def flow():
        import uuid
        from app.models import init_db

        await init_db()
        old_invite = settings.invite_code
        settings.invite_code = "audit-invite"
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=main_mod.app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/auth/register",
                    json={"username": "audit_" + uuid.uuid4().hex[:12], "password": "secret123", "invite": "audit-invite"},
                )
                assert response.status_code == 200
                oid = response.json()["open_id"]
                rec = {"eventId": "event-" + uuid.uuid4().hex, "t": 1, "type": "vocab", "item": "Haus", "ok": True}
                payload = {"open_id": oid, "log": [rec], "snapshot": {"diagnosed": True, "xp": 5, "log": [rec]}}
                assert (await client.post("/api/sync", json=payload)).json()["imported"] == 1
                assert (await client.post("/api/sync", json=payload)).json()["imported"] == 0
                assert (await client.get(f"/api/stats/{oid}")).json()["answers"] == 1
                first = (await client.get("/api/sync", params={"open_id": oid})).json()
                payload["snapshot"]["xp"] = 9
                assert (await client.post("/api/sync", json=payload)).status_code == 200
                stale = await client.post("/api/sync", json={**payload, "base_revision": first["revision"]})
                assert stale.status_code == 409
        finally:
            settings.invite_code = old_invite

    _run(flow())


def test_cloud_delete_resets_diagnosed():
    async def flow():
        import uuid
        from app.models import init_db

        await init_db()
        old_invite = settings.invite_code
        settings.invite_code = "audit-invite"
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=main_mod.app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/auth/register",
                    json={"username": "reset_" + uuid.uuid4().hex[:12], "password": "secret123", "invite": "audit-invite"},
                )
                assert response.status_code == 200
                oid = response.json()["open_id"]
                assert (await client.post("/api/auth/diagnosed")).status_code == 200
                assert (await client.post("/api/sync", json={"open_id": oid, "snapshot": {"diagnosed": True, "xp": 1}})).status_code == 200
                assert (await client.delete("/api/sync", params={"open_id": oid})).status_code == 200
                assert (await client.get("/api/auth/me")).json()["diagnosed"] is False
        finally:
            settings.invite_code = old_invite

    _run(flow())


def test_trusted_proxy_identity_and_account_rate_limit_are_separate():
    from fastapi import HTTPException
    from starlette.requests import Request
    from app.auth import _client_ip
    from app.security import check_rate_limit, reset_rate_limits

    old = settings.trusted_proxies
    settings.trusted_proxies = "172.18.0.0/16"
    reset_rate_limits()
    try:
        ips = []
        for i in range(6):
            scope = {"type": "http", "method": "POST", "path": "/api/auth/login",
                     "headers": [(b"x-real-ip", f"203.0.113.{i + 1}".encode())],
                     "client": ("172.18.0.2", 1234), "server": ("test", 80), "scheme": "http"}
            ips.append(_client_ip(Request(scope)))
        assert len(set(ips)) == 6
        for _ in range(5):
            check_rate_limit("203.0.113.1", "same_account")
        with pytest.raises(HTTPException) as error:
            check_rate_limit("203.0.113.2", "same_account")
        assert error.value.status_code == 429
        check_rate_limit("203.0.113.2", "other_account")
    finally:
        settings.trusted_proxies = old
        reset_rate_limits()


def test_ocr_and_tts_share_ai_quota():
    async def flow():
        import uuid
        from app import ocr, tts
        from app.models import init_db
        from app.security import _ai_calls

        await init_db()
        old_invite = settings.invite_code
        old_limit = settings.ai_minute_limit
        old_grade, old_synth = ocr.grade, tts.synthesize

        async def fake_grade(data, mime, mode, meta):
            return {"ok": True}

        async def fake_synth(text, fmt="mp3"):
            return {"audio": b"audio", "format": "mp3", "model": "mock", "cached": False}

        ocr.grade, tts.synthesize = fake_grade, fake_synth
        settings.invite_code, settings.ai_minute_limit = "audit-invite", 1
        _ai_calls.clear()
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=main_mod.app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/auth/register",
                    json={"username": "quota_" + uuid.uuid4().hex[:12], "password": "secret123", "invite": "audit-invite"},
                )
                assert response.status_code == 200
                first = await client.post(
                    "/api/ocr/grade", files={"file": ("audit.png", b"image", "image/png")}, data={"mode": "grammar"}
                )
                second = await client.post("/api/tts", json={"text": "Ein Satz", "fmt": "mp3"})
                assert first.status_code == 200
                assert second.status_code == 429
        finally:
            settings.invite_code, settings.ai_minute_limit = old_invite, old_limit
            ocr.grade, tts.synthesize = old_grade, old_synth
            _ai_calls.clear()

    _run(flow())


def test_health_returns_503_when_database_is_unavailable():
    class BrokenSession:
        async def __aenter__(self):
            raise RuntimeError("database unavailable")

        async def __aexit__(self, *args):
            return False

    async def flow():
        old = main_mod.SessionLocal
        main_mod.SessionLocal = BrokenSession
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=main_mod.app), base_url="http://test"
            ) as client:
                response = await client.get("/api/health")
                assert response.status_code == 503
                assert response.json()["ok"] is False
        finally:
            main_mod.SessionLocal = old

    _run(flow())


def test_text_only_llm_is_marked_as_fallback_not_ocr():
    async def flow():
        from app import hwcloud
        from app.models import init_db

        await init_db()
        old = (settings.llm_base_url, settings.llm_api_key, settings.vision_base_url,
               settings.vision_api_key, hwcloud.ocr_ready)
        settings.llm_base_url, settings.llm_api_key = "https://example.invalid/v1", "key"
        settings.vision_base_url = settings.vision_api_key = ""
        hwcloud.ocr_ready = lambda: False
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=main_mod.app), base_url="http://test"
            ) as client:
                body = (await client.get("/api/health")).json()
                assert body["llm"] is True
                assert body["vision"] is False
                assert body["ocr"] is False
                assert body["ocr_fallback"] is True
        finally:
            (settings.llm_base_url, settings.llm_api_key, settings.vision_base_url,
             settings.vision_api_key, hwcloud.ocr_ready) = old

    _run(flow())


def test_compose_exposes_vision_and_quota_settings():
    root = pathlib.Path(__file__).resolve().parents[1]
    compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
    for name in (
        "LINGUANG_VISION_BASE_URL", "LINGUANG_VISION_API_KEY", "LINGUANG_VISION_MODEL",
        "LINGUANG_VISION_API_STYLE", "LINGUANG_VISION_API_VERSION",
        "LINGUANG_AI_DAILY_LIMIT", "LINGUANG_AI_MINUTE_LIMIT",
    ):
        assert name in compose
