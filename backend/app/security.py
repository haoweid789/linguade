"""认证基础件：密码哈希、会话令牌、登录限速。

密码用标准库 scrypt（无额外依赖），格式 scrypt$n$r$p$salt$hash。
会话令牌随机 32 字节，存库并下发 HttpOnly Cookie。
"""
import base64
import hashlib
import secrets
import threading
import time
from datetime import datetime, timedelta

from fastapi import HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .models import Account, AuthSession

COOKIE_NAME = "lingguang_session"
# 旧品牌会话 Cookie 名（仅作读取回退：改名上线后首个版本仍认旧登录态，
# 与后端同步新名；此后用户自然滚动到新 Cookie，旧名可删除）
LEGACY_COOKIE_NAME = "ld" + "_session"

# 口令哈希参数（2026-11-18 修复 M7）：OWASP 对 scrypt 的最低建议是 N=2^17, r=8, p=1。
# 旧值 N=2^14 会让离线爆破成本比建议低约 8 倍。verify 时对 n 设上限，
# 防止库被改写后用超大 n 打 CPU（scrypt DoS）。
# N=2^17,r=8 需要 128*N*r = 128 MiB，超过 OpenSSL 默认 maxmem（32 MiB），
# 必须显式放行；每次登录的瞬时内存约 128 MiB，低并发场景可接受。
_N, _R, _P = 2 ** 17, 8, 1
_SCRYPT_MAXMEM = 192 * 1024 * 1024
_N_VERIFY_MAX = 2 ** 20
_FAIL_WINDOW, _FAIL_LIMIT = 60, 5
_FAIL_MAX_KEYS = 10_000          # 限速表上限：防止伪造 IP 无界增长（M6）
_fails: dict[str, list[float]] = {}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32,
                        maxmem=_SCRYPT_MAXMEM)
    b64 = lambda b: base64.b64encode(b).decode()
    return "scrypt$%d$%d$%d$%s$%s" % (_N, _R, _P, b64(salt), b64(dk))


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt_b64, hash_b64 = stored.split("$")
        if algo != "scrypt":
            return False
        n = int(n)
        if n > _N_VERIFY_MAX:            # 库被改写后 n 可能被调大，直接判失败
            return False
        dk = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt_b64),
                            n=n, r=int(r), p=int(p), dklen=32, maxmem=_SCRYPT_MAXMEM)
        return secrets.compare_digest(dk, base64.b64decode(hash_b64))
    except (ValueError, TypeError):
        return False


def _record_failure(key: str, now: float) -> None:
    recent = [t for t in _fails.get(key, []) if now - t < _FAIL_WINDOW]
    if len(recent) >= _FAIL_LIMIT:
        raise HTTPException(429, "尝试过于频繁，请 1 分钟后再试")
    recent.append(now)
    _fails[key] = recent


def check_rate_limit(ip: str, account: str = "") -> None:
    now = time.time()
    _prune_fails(now)
    _record_failure(ip, now)
    if account:
        _record_failure("acct:" + account.strip().casefold(), now)


def _prune_fails(now: float) -> None:
    """限速表防膨胀（2026-11-18 修复 M6）：条目数超上限时整体清一轮过期键；
    还超就丢掉最旧的一半，保证字典不随伪造 IP 无界增长。"""
    global _fails
    if len(_fails) < _FAIL_MAX_KEYS:
        return
    _fails = {k: v for k, v in _fails.items() if v and max(v) > now - _FAIL_WINDOW}
    if len(_fails) >= _FAIL_MAX_KEYS:
        ordered = sorted(_fails.items(), key=lambda kv: min(kv[1]))
        _fails = dict(ordered[len(ordered) // 2:])


def clear_rate_limit(ip: str, account: str = "") -> None:
    _fails.pop(ip, None)
    if account:
        _fails.pop("acct:" + account.strip().casefold(), None)


def reset_rate_limits() -> None:
    """清空限速表（测试夹具 / 管理操作用）。"""
    _fails.clear()
    from .waitlist import reset_waitlist_limits   # 延迟导入：waitlist 依赖本模块的 require_admin
    reset_waitlist_limits()


_AI_DAY = 86400
_AI_MINUTE = 60
_ai_calls: dict[str, list[float]] = {}
_ai_lock = threading.Lock()


def consume_ai_quota(key: str, daily_limit: int, minute_limit: int) -> tuple[bool, str]:
    """按账号滚动窗口限流；单进程内存计数，多 worker/多机时需换 Redis。"""
    now = time.time()
    daily_limit = max(1, daily_limit)
    minute_limit = max(1, minute_limit)
    with _ai_lock:
        calls = [t for t in _ai_calls.get(key, []) if now - t < _AI_DAY]
        if len(calls) >= daily_limit:
            return False, f"AI 调用已达上限（{daily_limit} 次/24 小时），请稍后再试"
        if sum(1 for t in calls if now - t < _AI_MINUTE) >= minute_limit:
            return False, f"AI 请求过于频繁（{minute_limit} 次/分钟），请稍后再试"
        calls.append(now)
        _ai_calls[key] = calls
        if len(_ai_calls) > 2048:
            cutoff = now - _AI_DAY
            for k in [k for k, v in _ai_calls.items() if not v or v[-1] < cutoff]:
                _ai_calls.pop(k, None)
    return True, ""


async def accounts_exist(db: AsyncSession) -> bool:
    return (await db.execute(select(func.count()).select_from(Account))).scalar_one() > 0


async def create_session(db: AsyncSession, account: Account) -> str:
    token = secrets.token_urlsafe(32)
    expires = datetime.utcnow() + timedelta(days=settings.session_days)
    db.add(AuthSession(token=token, account_id=account.id, expires_at=expires))
    await db.execute(AuthSession.__table__.delete().where(AuthSession.expires_at < datetime.utcnow()))
    await db.commit()
    return token


async def account_from_request(request: Request, db: AsyncSession) -> Account | None:
    token = request.cookies.get(COOKIE_NAME) or request.cookies.get(LEGACY_COOKIE_NAME)
    if not token:
        return None
    row = (await db.execute(select(AuthSession).where(AuthSession.token == token))).scalar_one_or_none()
    if not row or row.expires_at < datetime.utcnow():
        return None
    return (await db.execute(select(Account).where(Account.id == row.account_id))).scalar_one_or_none()


async def require_admin(request: Request, db: AsyncSession) -> Account:
    acc = await account_from_request(request, db)
    if not acc:
        raise HTTPException(401, "请先登录")
    if not acc.is_admin:
        raise HTTPException(403, "需要管理员权限")
    return acc
