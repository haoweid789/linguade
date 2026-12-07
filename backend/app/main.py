"""Lingguang 后端入口
启动： uvicorn app.main:app --reload --port 8000
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from . import hwcloud
from . import kt as kt_mod
from . import llm as llm_mod
from . import phoneme as phoneme_mod
from .admin import apply_saved_settings
from .admin import router as admin_router
from .ai import router as ai_router
from .auth import PUBLIC_PATHS
from .auth import router as auth_router
from .config import settings
from .core import router as core_router
from .content import router as content_router
from .examtext import router as examtext_router
from .kt import router as kt_router
from .models import SessionLocal, init_db
from .ocr import router as ocr_router
from .phoneme import router as phoneme_router
from .security import account_from_request, accounts_exist
from .tts import router as tts_router
from .waitlist import PUBLIC_PATHS as WAITLIST_PUBLIC_PATHS
from .waitlist import router as waitlist_router
from . import tts as tts_mod


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with SessionLocal() as db:
        await apply_saved_settings(db)
        await _startup_warnings(db)
    yield


async def _startup_warnings(db) -> None:
    """启动时把"会导致安全事故的默认配置"打进日志（2026-11-18 修复 S1 / H5）。

    不阻断启动 —— 这些是提醒，不是错误；但必须让人在日志里看得见。
    """
    log = logging.getLogger("lingguang.startup")
    try:
        from sqlalchemy import func, select

        from .models import Account

        admins = (await db.execute(
            select(func.count()).select_from(Account).where(Account.is_admin.is_(True)))).scalar() or 0
        if admins == 0:
            log.warning(
                "站点还没有管理员。请用 `python backend/scripts/create_admin.py "
                "--username <名字> --password <至少8位>` 创建后再开放注册。")
        if not settings.cookie_secure:
            log.warning(
                "LINGUANG_COOKIE_SECURE=0：若通过 HTTPS 访问，Cookie 仍会被强制加 Secure；"
                "但如果用 HTTP 暴露到公网，会话可被同网段嗅探，请改用 HTTPS 部署。")
        if not settings.invite_code:
            log.warning(
                "LINGUANG_INVITE_CODE 为空：仅空库允许首个注册，首个账号之后注册关闭。")
    except Exception as e:  # 启动告警本身失败不能阻断服务
        log.debug("startup warnings skipped: %s", e)


class AuthGate(BaseHTTPMiddleware):
    """有账号后，除公开路径外的 /api/* 一律要求登录；空库放行以兼容本地开发与 e2e。"""

    async def dispatch(self, request, call_next):
        path = request.url.path
        if (not path.startswith("/api") or request.method == "OPTIONS" or path in PUBLIC_PATHS
                or path in WAITLIST_PUBLIC_PATHS       # 等待名单登记 / 退订：访客没有账号，必须公开
                or (request.method == "GET" and path.startswith("/api/content/"))):
            return await call_next(request)
        async with SessionLocal() as db:
            if not await accounts_exist(db):
                if settings.allow_anonymous_sync:
                    return await call_next(request)
                return JSONResponse({"detail": "站点尚未初始化，请先创建管理员账号"}, status_code=401)
            acc = await account_from_request(request, db)
        if not acc:
            return JSONResponse({"detail": "请先登录"}, status_code=401)
        resp = await call_next(request)
        # M9：认证响应不允许被浏览器/中间缓存留存（共享设备/代理下会被后人读到）
        resp.headers["Cache-Control"] = "private, no-store"
        resp.headers["Pragma"] = "no-cache"
        return resp


app = FastAPI(title=settings.app_name, version="3.35.0", lifespan=lifespan)

app.add_middleware(AuthGate)

# CORS（2026-11-18 修复 H1）：
#   默认 cors_origins 为空 → 完全不启用 CORS（同源反代部署不需要）。
#   配成 "*" 时强制 allow_credentials=False：通配 + 凭据会让任意站点读取登录态数据
#   （Starlette 在这种组合下会把请求 Origin 原样回填，等价于对所有站点开放）。
_origins = [o.strip() for o in (settings.cors_origins or "").split(",") if o.strip()]
_allow_credentials = False
if "*" in _origins:
    _origins = ["*"]
elif _origins:
    _allow_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)
if _origins:
    logging.getLogger("lingguang.cors").info(
        "CORS origins=%s credentials=%s", _origins, _allow_credentials)


@app.middleware("http")
async def body_size_guard(request, call_next):
    """请求体上限（2026-11-21 对抗自测补充）：FastAPI/uvicorn 默认不限制 JSON body 大小，
    一次 1GB 的 POST 就能把进程内存打满。25MB 覆盖最大的合法载荷
    （/api/ai/transcribe 音频 20MB + 开销）；分块上传（无 Content-Length）不受此检查，
    各端点的 MAX_BYTES 兜底仍生效。"""
    raw = request.headers.get("content-length") or ""
    if raw.isdigit() and int(raw) > 25 * 1024 * 1024:
        return JSONResponse({"detail": "请求体超过 25MB 上限"}, status_code=413)
    return await call_next(request)


app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(core_router)
app.include_router(content_router)
app.include_router(examtext_router)
app.include_router(ai_router)
app.include_router(ocr_router)
app.include_router(phoneme_router)
app.include_router(kt_router)
app.include_router(tts_router)
app.include_router(waitlist_router)


@app.get("/api/health")
async def health():
    from sqlalchemy import text

    try:
        async with SessionLocal() as db:
            await db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse({"ok": False, "detail": "数据库不可用"}, status_code=503)
    llm_on = bool(settings.llm_base_url and settings.llm_api_key)
    vision_on = llm_mod.channel_ready("vision")
    huawei_on = hwcloud.ocr_ready()
    return {
        "ok": True,
        "database": settings.database_url.split("://")[0],
        "redis": bool(settings.redis_url),
        "llm": llm_on,
        "llm_model": settings.llm_model if llm_on else "",
        "llm_style": settings.llm_api_style if llm_on else "",
        "vision": vision_on,
        "vision_model": settings.vision_model if vision_on else "",
        "asr": bool(settings.asr_base_url),
        "ocr": bool(huawei_on or vision_on),
        "ocr_huawei": huawei_on,
        "ocr_fallback": bool(llm_on and not vision_on),
        "phoneme": phoneme_mod.channel_status(),
        "kt": kt_mod.channel_status(),
        "tts": tts_mod.channel_status(),
    }
