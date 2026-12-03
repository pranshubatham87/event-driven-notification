from collections import Counter
from time import monotonic

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

router = APIRouter(prefix="/internal", tags=["internal"])
_requests: Counter[str] = Counter()
_started = monotonic()


async def record_request(request: Request, call_next):
    response = await call_next(request)
    _requests[f"{request.method} {request.url.path} {response.status_code}"] += 1
    return response


@router.get("/metrics", response_class=PlainTextResponse)
async def metrics() -> str:
    lines = [f"pulseflow_uptime_seconds {monotonic() - _started}"]
    lines.extend(
        f'pulseflow_http_requests_total{{route="{route}",status="{status}"}} {count}'
        for key, count in _requests.items()
        for route, status in [key.rsplit(" ", 1)]
    )
    return "\n".join(lines) + "\n"
