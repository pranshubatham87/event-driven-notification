from fastapi import Depends, HTTPException, Request, status

from app.api.dependencies import get_current_user
from app.infrastructure.cache.rate_limit import consume_rate_limit
from app.infrastructure.cache.redis_client import redis_connection
from app.infrastructure.database.models import User


async def enforce_user_rate_limit(
    request: Request,
    user: User = Depends(get_current_user),
) -> User:
    try:
        async with redis_connection() as redis:
            allowed, _ = await consume_rate_limit(redis, f"rate:{user.id}:{request.url.path}", 60, 60)
    except Exception:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Rate limiting unavailable") from None
    if not allowed:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded")
    return user
