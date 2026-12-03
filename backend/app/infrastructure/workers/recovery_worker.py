import asyncio

from app.infrastructure.database.engine import session_factory
from app.infrastructure.workers.jobs import recover_expired_leases


async def run_recovery_worker() -> None:
    while True:
        await recover_expired_leases(session_factory)
        await asyncio.sleep(15)


if __name__ == "__main__":
    asyncio.run(run_recovery_worker())
