import inspect

from app.infrastructure.cache.rate_limit import consume_rate_limit


def test_rate_limit_is_async() -> None:
    assert inspect.iscoroutinefunction(consume_rate_limit)
