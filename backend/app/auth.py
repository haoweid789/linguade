"""账号路由：注册（邀请码）/ 登录 / 登出 / 当前身份。

门禁策略：库里没有任何账号时全站放行（保证本地开发与 e2e 不受影响）；
一旦注册出第一个账号，除公开路径外的 /api/* 都要求登录。
"""
import re
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .models import Account
from .security import (COOKIE_NAME, LEGACY_COOKIE_NAME, account_from_request,
                       accounts_exist, check_rate_limit, clear_rate_limit,
                       create_session, hash_password, verify_password)

router = APIRouter(prefix="/api/auth", tags=["auth"])
USERNAME_RE = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fa5]{3,32}$")

PUBLIC_PATHS = ("/api/health", "/api/auth/state", "/api/auth/register", "/api/auth/login", "/api/auth/me")

# 登录防枚举用的哑哈希（L1）：模块加载时算一次，避免每次请求都算
_DUMMY_HASH = hash_password("lingguang-dummy-password-for-timing")


async def get_db():
    from .models import SessionLocal
    async with SessionLocal() as s:
        yield s


def _is_https(request: "Request | None") -> bool:
    """反向代理后 request.url.scheme 是 http，真实协议在 X-Forwarded-Proto 里。"""
    if request is None:
        return False
    proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    if proto:
        return proto == "https"
    return request.url.scheme == "https"


def _set_cookie(resp: Response, token: str, request: "Request | None" = None) -> None:
    """下发会话 Cookie。

    2026-11-18 修复 H5：只要请求是 HTTPS（直连或经反代），就强制 Secure，
    不再完全依赖人工把 LINGUANG_COOKIE_SECURE 设成 1 —— 漏配时 Cookie 会在
    明文链路上传输，同网段可直接嗅探冒用会话。HTTP 请求仍按配置走（本地开发）。
    """
    secure = bool(settings.cookie_secure) or _is_https(request)
    resp.set_cookie(COOKIE_NAME, token, max_age=settings.session_days * 86400,
                    httponly=True, samesite="lax", path="/", secure=secure)


def _is_trusted_proxy(host: str | None) -> bool:
    """TCP 对端是否落在 LINGUANG_TRUSTED_PROXIES 的网段里（M6）。
    只有可信代理前面的请求头才可信；直连暴露时攻击者可以随便伪造 X-Real-IP。"""
    if not host:
        return False
    cidrs = [c.strip() for c in (settings.trusted_proxies or "").split(",") if c.strip()]
    if not cidrs:
        return False
    try:
        import ipaddress
        ip = ipaddress.ip_address(host)
        return any(ip in ipaddress.ip_network(c, strict=False) for c in cidrs)
    except ValueError:
        return False


async def purge_expired_sessions(db) -> None:
    """登录时顺手删掉已过期会话行（L6）：sessions 表随登录次数无界增长。"""
    from .models import AuthSession
    from sqlalchemy import delete
    await db.execute(delete(AuthSession).where(AuthSession.expires_at < datetime.utcnow()))


def _client_ip(request: Request) -> str:
    """限速用的客户端 IP（2026-11-18 修复 M6）。

    只有 TCP 对端是可信代理（nginx 容器网段）时才信任 X-Real-IP / X-Forwarded-For；
    直连暴露时一律用 socket 地址，否则攻击者每次换一个伪造头就能绕过限速。"""
    peer = request.client.host if request.client else None
    if _is_trusted_proxy(peer):
        real = (request.headers.get("x-real-ip") or "").strip()
        if real:
            return real
        fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        if fwd:
            return fwd
    return peer or "unknown"


def _acc(acc: Account) -> dict:
    return {"username": acc.username, "is_admin": acc.is_admin,
            "open_id": acc.open_id, "diagnosed": bool(acc.diagnosed)}


@router.get("/state")
async def state(db: AsyncSession = Depends(get_db)):
    exists = await accounts_exist(db)
    return {"accounts_exist": exists, "register_open": bool(settings.invite_code) or not exists}


@router.post("/register")
async def register(payload: dict, request: Request, resp: Response, db: AsyncSession = Depends(get_db)):
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))
    invite = str(payload.get("invite", "")).strip()
    check_rate_limit(_client_ip(request), username)  # 注册与登录共用 IP + 账号限速桶
    if not USERNAME_RE.match(username):
        raise HTTPException(400, "用户名需 3–32 位，仅限中英文、数字、下划线")
    if len(password) < 8:
        raise HTTPException(400, "密码至少 8 位")
    if len(password) > 1024:                        # 超长密码会在 scrypt 前占内存（L7）
        raise HTTPException(400, "密码过长（上限 1024 位）")

    exists = await accounts_exist(db)
    if settings.invite_code:
        if not secrets.compare_digest(invite, settings.invite_code):
            raise HTTPException(403, "邀请码不正确")
    elif exists:
        raise HTTPException(403, "注册已关闭，请联系站点管理员")

    if (await db.execute(select(Account).where(Account.username == username))).scalar_one_or_none():
        raise HTTPException(409, "用户名已被占用")

    # 注册接口永不产生管理员（2026-11-18 修复 S1）。
    # 旧逻辑 `username == settings.admin_user` 即管理员：默认部署（ADMIN_USER=owner、
    # 邀请码为空、空库全站放行）下，第一个用 "owner" 注册的人直接拿到管理员，
    # 可读写站点 LLM/OCR/ASR 密钥。管理员改为部署期显式创建：
    #   python backend/scripts/create_admin.py --username owner --password '...'
    is_admin = False
    acc = Account(username=username, password_hash=hash_password(password),
                  is_admin=is_admin, open_id="u" + secrets.token_hex(8))
    db.add(acc)
    await db.commit()
    await db.refresh(acc)

    _set_cookie(resp, await create_session(db, acc), request)
    await purge_expired_sessions(db)
    return {"ok": True, **_acc(acc)}


@router.post("/login")
async def login(payload: dict, request: Request, resp: Response, db: AsyncSession = Depends(get_db)):
    ip = _client_ip(request)
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))
    check_rate_limit(ip, username)
    acc = (await db.execute(select(Account).where(Account.username == username))).scalar_one_or_none()
    # L1：用户名不存在时也执行一次同参数哈希，抹平响应时间差（防枚举）
    if acc is None:
        verify_password(password, _DUMMY_HASH)
    if not acc or not verify_password(password, acc.password_hash):
        raise HTTPException(401, "用户名或密码不正确")
    clear_rate_limit(ip, username)
    _set_cookie(resp, await create_session(db, acc), request)
    return {"ok": True, **_acc(acc)}


@router.post("/logout")
async def logout(request: Request, resp: Response, db: AsyncSession = Depends(get_db)):
    token = (request.cookies.get(COOKIE_NAME)
             or request.cookies.get(LEGACY_COOKIE_NAME))
    if token:
        from .models import AuthSession
        await db.execute(AuthSession.__table__.delete().where(AuthSession.token == token))
        await db.commit()
    resp.delete_cookie(COOKIE_NAME, path="/")
    resp.delete_cookie(LEGACY_COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me")
async def me(request: Request, db: AsyncSession = Depends(get_db)):
    acc = await account_from_request(request, db)
    if not acc:
        return {"ok": True, "authenticated": False}
    return {"ok": True, "authenticated": True, **_acc(acc)}


@router.post("/diagnosed")
async def mark_diagnosed(request: Request, db: AsyncSession = Depends(get_db)):
    """入学诊断完成标记：以服务端为准，换浏览器/换设备都不会被要求重考"""
    acc = await account_from_request(request, db)
    if not acc:
        raise HTTPException(401, "请先登录")
    if not acc.diagnosed:
        acc.diagnosed = True
        await db.commit()
    return {"ok": True, "diagnosed": True}


@router.post("/diagnosed/reset")
async def reset_diagnosed(request: Request, db: AsyncSession = Depends(get_db)):
    """允许已登录用户主动重测；仅重置当前账号的诊断门禁。"""
    acc = await account_from_request(request, db)
    if not acc:
        raise HTTPException(401, "请先登录")
    if acc.diagnosed:
        acc.diagnosed = False
        await db.commit()
    return {"ok": True, "diagnosed": False}
