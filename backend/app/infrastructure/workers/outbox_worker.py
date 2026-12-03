import asyncio

from app.infrastructure.database.engine import session_factory
from app.infrastructure.messaging.broker import broker_connection
from app.infrastructure.messaging.outbox import publish_pending_events


async def run_outbox_worker(poll_seconds: float = 1.0) -> None:
    async with broker_connection() as broker:
        while True:
            published = await publish_pending_events(session_factory, broker)
            if published == 0:
                await asyncio.sleep(poll_seconds)


if __name__ == "__main__":
    asyncio.run(run_outbox_worker())
