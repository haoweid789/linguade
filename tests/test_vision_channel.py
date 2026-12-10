# -*- coding: utf-8 -*-
"""视觉模型独立通道（3.33.0）：配置读写、掩码、回落与真实请求走向。

全部 monkeypatch，不联网：
  - llm.build_request 的通道选择（vision 完整时用 vision_*，否则回落 llm_*）
  - ocr.grade 走视觉通道时 URL/model 确实来自 vision 配置
  - 两者都空时给出可执行的错误文案
  - 健康检查的 vision / ocr 口径
  - 管理端读写：Key 不回显、留空不清除、active.vision
运行：python -m pytest tests/test_vision_channel.py -q
"""
import asyncio
import os
import pathlib
import sys
import tempfile

_DB = pathlib.Path(tempfile.gettempdir()) / "lingguang_vision_test.db"
if _DB.exists():
    _DB.unlink()
os.environ["LINGUANG_DATABASE_URL"] = "sqlite+aiosqlite:///" + _DB.as_posix()
os.environ["LINGUANG_INVITE_CODE"] = "test-invite"
os.environ["LINGUANG_ADMIN_USER"] = "owner"
for _k in ("LINGUANG_LLM_BASE_URL", "LINGUANG_LLM_API_KEY",
           "LINGUANG_VISION_BASE_URL", "LINGUANG_VISION_API_KEY", "LINGUANG_VISION_MODEL"):
    os.environ.pop(_k, None)

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))

from app.config import settings  # noqa: E402

settings.database_url = os.environ["LINGUANG_DATABASE_URL"]
settings.invite_code = "test-invite"
settings.admin_user = "owner"
settings.llm_base_url = "https://text.example.com/v1"
settings.llm_api_key = "text-key"
settings.llm_model = "deepseek-chat"
settings.vision_base_url = ""
settings.vision_api_key = ""
settings.vision_model = ""
settings.vision_api_style = "openai"
settings.vision_api_version = "2024-02-15-preview"

import httpx  # noqa: E402

from app import llm  # noqa: E402


def _run(coro):
    """与既有测试同口径：全量会话里 Playwright 残留的事件循环会让裸 asyncio.run 失败。"""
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


def _reset(monkeypatch, vision=None, text=None):
    """设定两条通道；vision/text 为 None 表示留空。"""
    text = text or {}
    monkeypatch.setattr(settings, "llm_base_url", text.get("base", "https://text.example.com/v1"), raising=False)
    monkeypatch.setattr(settings, "llm_api_key", text.get("key", "text-key"), raising=False)
    monkeypatch.setattr(settings, "llm_model", text.get("model", "deepseek-chat"), raising=False)
    monkeypatch.setattr(settings, "llm_api_style", text.get("style", "openai"), raising=False)
    v = vision or {}
    monkeypatch.setattr(settings, "vision_base_url", v.get("base", ""), raising=False)
    monkeypatch.setattr(settings, "vision_api_key", v.get("key", ""), raising=False)
    monkeypatch.setattr(settings, "vision_model", v.get("model", ""), raising=False)
    monkeypatch.setattr(settings, "vision_api_style", v.get("style", "openai"), raising=False)
    monkeypatch.setattr(settings, "vision_api_version", v.get("version", "2024-02-15-preview"), raising=False)


# ---------- 通道选择 ----------

def test_vision_config_unused_falls_back_to_text(monkeypatch):
    """视觉未配置 → build_request("vision") 与文本通道完全一致（既有部署零改动）。"""
    _reset(monkeypatch)
    assert llm.vision_ready() is False
    assert llm.channel_ready("vision") is False
    assert llm.channel_ready("llm") is True
    assert llm.build_request("vision") == llm.build_request("llm")
    style, url, _ = llm.build_request("vision")
    assert url == "https://text.example.com/v1/chat/completions"


def test_vision_config_used_when_complete(monkeypatch):
    """视觉填齐 → 走 vision_*，与文本通道彻底分开。"""
    _reset(monkeypatch, vision={"base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                                "key": "vis-key", "model": "qwen-vl-max"})
    assert llm.vision_ready() is True
    assert llm.channel_ready("vision") is True
    _, url, headers = llm.build_request("vision")
    assert "dashscope" in url and url.endswith("/chat/completions")
    assert headers["Authorization"] == "Bearer vis-key"
    # 文本通道不受影响
    _, text_url, _ = llm.build_request("llm")
    assert "text.example.com" in text_url
    assert llm._payload([{"role": "user", "content": "x"}], 0.2, False, "vision")["model"] == "qwen-vl-max"
    assert llm._payload([{"role": "user", "content": "x"}], 0.2, False, "llm")["model"] == "deepseek-chat"


def test_vision_partial_config_treated_as_unset(monkeypatch):
    """只填地址不填 Key 视为未配置，避免半配置导致 401 难排查。"""
    _reset(monkeypatch, vision={"base": "https://dashscope.aliyuncs.com/compatible-mode/v1", "key": ""})
    assert llm.vision_ready() is False
    assert llm.build_request("vision")[1] == llm.build_request("llm")[1]


def test_vision_azure_and_custom_styles(monkeypatch):
    """视觉通道也支持 azure / custom 两种接口类型。"""
    _reset(monkeypatch, vision={"base": "https://res.openai.azure.com", "key": "az-key",
                                "model": "gpt-4o", "style": "azure", "version": "2024-06-01"})
    _, url, headers = llm.build_request("vision")
    assert "/openai/deployments/gpt-4o/chat/completions?api-version=2024-06-01" in url
    assert headers["api-key"] == "az-key"

    _reset(monkeypatch, vision={"base": "https://maas.example.com/v1/chat/completions", "key": "ck",
                                "model": "my-deploy", "style": "custom"})
    _, url, _ = llm.build_request("vision")
    assert url == "https://maas.example.com/v1/chat/completions", "custom 必须原样请求，不补路径"


# ---------- 图片批改的请求走向 ----------

def test_ocr_uses_vision_channel_when_configured(monkeypatch):
    """配了视觉通道：图片请求必须打到 vision 的地址与模型。"""
    from app import ocr

    _reset(monkeypatch, vision={"base": "https://vision.example.com/v1",
                                "key": "vis-key", "model": "qwen-vl-max"})
    seen = {}

    async def fake_chat(messages, temperature=0.7, **kw):
        seen["channel"] = kw.get("channel")
        seen["url"], seen["model"] = llm.build_request(kw.get("channel", "llm"))[1], \
            llm._payload(messages, temperature, False, kw.get("channel", "llm"))["model"]
        # 确认真的带了 image_url
        content = messages[1]["content"]
        seen["has_image"] = any(isinstance(c, dict) and c.get("type") == "image_url" for c in content)
        return '{"transcript": "Ich lerne Deutsch.", "confidence": 0.9, "corrections": []}'

    async def no_hw(*a, **k):
        raise RuntimeError("hw off")

    async def no_cache(*a, **k):
        return None

    monkeypatch.setattr(ocr.llm, "chat", fake_chat)
    monkeypatch.setattr(ocr.hwcloud, "ocr_ready", lambda: False)
    monkeypatch.setattr(ocr.hwcloud, "recognize_handwriting", no_hw)
    monkeypatch.setattr(ocr.cache, "get", no_cache)
    monkeypatch.setattr(ocr.cache, "set", no_cache)

    out = _run(ocr.grade(b"\x89PNG", "image/png"))
    assert seen["channel"] == "vision", "必须走视觉通道"
    assert "vision.example.com" in seen["url"] and seen["model"] == "qwen-vl-max"
    assert seen["has_image"] is True, "图像批改必须真的带 image_url"
    assert out["source"] == "vision-llm" and out["channel"] == "vision"


def test_ocr_falls_back_to_text_channel(monkeypatch):
    """视觉留空：仍可走文本通道（3.32.0 行为不变），但 channel 标为 llm 便于诊断。"""
    from app import ocr

    _reset(monkeypatch)
    seen = {}

    async def fake_chat(messages, temperature=0.7, **kw):
        seen["channel"] = kw.get("channel")
        return '{"transcript": "x", "corrections": []}'

    async def no_hw(*a, **k):
        raise RuntimeError("hw off")

    async def no_cache(*a, **k):
        return None

    monkeypatch.setattr(ocr.llm, "chat", fake_chat)
    monkeypatch.setattr(ocr.hwcloud, "ocr_ready", lambda: False)
    monkeypatch.setattr(ocr.hwcloud, "recognize_handwriting", no_hw)
    monkeypatch.setattr(ocr.cache, "get", no_cache)
    monkeypatch.setattr(ocr.cache, "set", no_cache)

    out = _run(ocr.grade(b"\x89PNG", "image/png"))
    assert out["source"] == "vision-llm", "前端标签契约不能变"
    assert out["channel"] == "llm", "实际通道要在 channel 里如实标注"


def test_ocr_without_any_channel_gives_actionable_error(monkeypatch):
    """两条通道都空：错误文案必须同时给出管理端入口与环境变量名。"""
    from app import ocr

    _reset(monkeypatch, vision={"base": "", "key": ""}, text={"base": "", "key": ""})
    try:
        _run(ocr.grade(b"\x89PNG", "image/png"))
        raise AssertionError("应当抛错")
    except RuntimeError as e:
        msg = str(e)
        assert "LINGUANG_VISION_BASE_URL" in msg, msg
        assert "视觉模型" in msg, msg


# ---------- 健康检查口径 ----------

def test_health_reports_vision_and_ocr(monkeypatch):
    from app.main import health
    from app.models import init_db

    _run(init_db())
    _reset(monkeypatch, vision={"base": "https://vision.example.com/v1",
                                "key": "vis-key", "model": "qwen-vl-max"})
    from app import hwcloud
    monkeypatch.setattr(hwcloud, "ocr_ready", lambda: False)
    h = _run(health())
    assert h["vision"] is True
    assert "vision_model" not in h, "公开健康接口不再下发视觉模型名"
    assert h["ocr"] is True, "只有视觉通道时 ocr 也必须为真"

    _reset(monkeypatch, text={"base": "", "key": ""})
    h = _run(health())
    assert h["vision"] is False and h["ocr"] is False


# ---------- 管理端读写 ----------

async def _admin_flow():
    from app.admin import apply_saved_settings
    from app.main import app
    from app.models import Account, AppSetting, SessionLocal, init_db
    from sqlalchemy import delete, select, update

    await init_db()
    # 用独立测试账号并先清理：整轮里 test_auth_api 也注册 owner，固定用户名会撞 409
    username = "visionadmin"
    async with SessionLocal() as db:
        await db.execute(delete(Account).where(Account.username.in_([username, "guest"])))
        await db.commit()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        # 造一个管理员：注册不授予管理员（S1 口径），直接改库提升
        r = await c.post("/api/auth/register", json={
            "username": username, "password": "secret123", "invite": "test-invite"})
        assert r.status_code == 200, r.text
        async with SessionLocal() as db:
            await db.execute(update(Account).where(Account.username == username).values(is_admin=True))
            await db.commit()
        async with SessionLocal() as db:
            assert (await db.execute(select(Account).where(Account.username == username))).scalar_one().is_admin

        r = await c.get("/api/admin/settings")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["vision_key_set"] is False
        assert "vision_base_url" in body and "vision_api_version" in body

        # 保存视觉配置
        r = await c.put("/api/admin/settings", json={
            "vision_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "vision_api_key": "sk-vision-secret-4242",
            "vision_model": "qwen-vl-max",
            "vision_api_style": "openai",
        })
        assert r.status_code == 200, r.text
        saved = r.json()
        assert saved["active"]["vision"] is True, saved
        assert saved["saved"] == sorted(["vision_base_url", "vision_api_key", "vision_model", "vision_api_style"])

        # 回读：Key 不得回显原文
        r = await c.get("/api/admin/settings")
        raw = r.text
        assert "sk-vision-secret-4242" not in raw, "接口不得回显完整 Key"
        body = r.json()
        assert body["vision_key_set"] is True
        assert "•" in body["vision_api_key"]
        assert body["vision_model"] == "qwen-vl-max"

        # 留空 = 不修改：不能清掉已保存的 Key
        await c.put("/api/admin/settings", json={"vision_api_key": ""})
        assert (await c.get("/api/admin/settings")).json()["vision_key_set"] is True

        # 掩码回传也不能覆盖真实 Key（M13 口径）
        masked = (await c.get("/api/admin/settings")).json()["vision_api_key"]
        await c.put("/api/admin/settings", json={"vision_api_key": masked})
        assert (await c.get("/api/admin/settings")).json()["vision_key_set"] is True

        # 重启（清空内存单例后重新加载）仍应保留
        settings.vision_api_key = ""
        settings.vision_base_url = ""
        async with SessionLocal() as db:
            await apply_saved_settings(db)
        assert settings.vision_api_key == "sk-vision-secret-4242"
        assert settings.vision_model == "qwen-vl-max"

        # 普通用户不得访问视觉配置
        r2 = await c.post("/api/auth/register", json={
            "username": "guest", "password": "secret123", "invite": "test-invite"})
        assert r2.status_code == 200
        r = await c.get("/api/admin/settings")   # 无 Cookie
        assert r.status_code in (401, 403)

    # 清理测试账号与视觉配置，避免污染后续用例/开发库
    async with SessionLocal() as db:
        await db.execute(delete(Account).where(Account.username.in_([username, "guest"])))
        await db.execute(delete(AppSetting).where(AppSetting.key.like("vision_%")))
        await db.commit()
    for attr in ("vision_base_url", "vision_api_key", "vision_model",
                 "vision_api_style", "vision_api_version"):
        setattr(settings, attr, "")


def test_admin_vision_settings_roundtrip():
    _run(_admin_flow())