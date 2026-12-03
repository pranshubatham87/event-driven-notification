import asyncio
import os
import socket
from datetime import UTC, datetime

from sqlalchemy import select
from app.infrastructure.database.engine import session_factory
from app.infrastructure.database.models import Notification
from app.modules.notifications.provider import send_email
from app.infrastructure.workers.jobs import (
    claim_next_job,
    mark_job_failed,
    mark_job_succeeded,
    mark_notification_uncertain,
)


async def run_job_worker() -> None:
    worker_id = f"{socket.gethostname()}-{os.getpid()}"
    while True:
        async with session_factory() as session:
            job = await claim_next_job(session, worker_id)
            if job is None:
                await asyncio.sleep(1)
                continue
            try:
                if job.kind == "email_notification":
                    notification = await session.scalar(
                        select(Notification).where(Notification.job_id == job.id).with_for_update()
                    )
                    if notification is None:
                        raise RuntimeError("Notification record is missing")
                    notification.status = "sending"
                    notification.attempts += 1
                    await session.flush()
                    provider_id = await send_email(
                        notification.recipient,
                        notification.subject,
                        notification.body,
                        str(notification.id),
                    )
                    notification.provider_message_id = provider_id
                    notification.status = "delivered"
                    notification.accepted_at = notification.delivered_at = datetime.now(UTC)
                    await session.commit()
                await mark_job_succeeded(session, job.id)
            except (TimeoutError, OSError) as error:
                await mark_notification_uncertain(session, job.id, str(error))
            except Exception as error:
                await mark_job_failed(session, job.id, str(error))


if __name__ == "__main__":
    asyncio.run(run_job_worker())
