from redis.asyncio import Redis


async def consume_rate_limit(client: Redis, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
    count = int(await client.incr(key))
    if count == 1:
        await client.expire(key, window_seconds)
    return count <= limit, count
