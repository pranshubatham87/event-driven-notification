from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.database.models import OutboxEvent
from app.infrastructure.messaging.broker import Broker


async def publish_pending_events(
    session_factory: async_sessionmaker[AsyncSession],
    broker: Broker,
    batch_size: int = 100,
) -> int:
    published = 0
    async with session_factory() as session:
        events = list(
            (
                await session.scalars(
                    select(OutboxEvent)
                    .where(OutboxEvent.published_at.is_(None))
                    .order_by(OutboxEvent.created_at, OutboxEvent.id)
                    .with_for_update(skip_locked=True)
                    .limit(batch_size)
                )
            ).all()
        )
        for event in events:
            event.attempts += 1
            try:
                await broker.publish(event.event_type, event.payload, str(event.id))
            except Exception as error:
                event.last_error = str(error)[:2000]
                continue
            event.published_at = datetime.now(UTC)
            event.last_error = None
            published += 1
        await session.commit()
    return published
