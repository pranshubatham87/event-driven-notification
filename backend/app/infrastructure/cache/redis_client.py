from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from typing import Any

from redis.asyncio import Redis

from app.core.config import get_settings


@asynccontextmanager
async def redis_connection() -> AsyncIterator[Redis]:
    client = Redis.from_url(get_settings().redis_url, decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()


async def acquire_lease(client: Redis, key: str, owner: str, ttl_seconds: int) -> bool:
    return bool(await client.set(key, owner, nx=True, ex=ttl_seconds))


async def release_lease(client: Redis, key: str, owner: str) -> bool:
    script = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end"
    return bool(await client.eval(script, 1, key, owner))
