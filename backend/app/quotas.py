from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import _client_ip, get_db
from .config import settings
from .security import account_from_request, accounts_exist, consume_ai_quota


async def ai_quota_guard(request: Request, db: AsyncSession = Depends(get_db)):
    if not await accounts_exist(db):
        key = _client_ip(request)
    else:
        acc = await account_from_request(request, db)
        if not acc:
            raise HTTPException(401, "请先登录")
        key = acc.open_id
    allowed, message = consume_ai_quota(key, settings.ai_daily_limit, settings.ai_minute_limit)
    if not allowed:
        raise HTTPException(429, message)
    return key
