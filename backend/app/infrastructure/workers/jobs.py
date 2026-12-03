from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.infrastructure.database.models import Job, Notification


async def claim_next_job(
    session: AsyncSession,
    worker_id: str,
) -> Job | None:
    settings = get_settings()
    now = datetime.now(UTC)
    job = await session.scalar(
        select(Job)
        .where(
            Job.status.in_(("queued", "retry_wait")),
            Job.available_at <= now,
            (Job.lease_expires_at.is_(None) | (Job.lease_expires_at < now)),
            Job.attempts < settings.job_max_attempts,
        )
        .order_by(Job.available_at, Job.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if job is None:
        return None
    job.status = "running"
    job.attempts += 1
    job.locked_at = now
    job.lease_expires_at = now + timedelta(seconds=settings.job_lease_seconds)
    job.worker_id = worker_id
    await session.commit()
    await session.refresh(job)
    return job


async def mark_job_succeeded(session: AsyncSession, job_id: UUID) -> None:
    job = await session.get(Job, job_id, with_for_update=True)
    if job is None:
        return
    job.status = "succeeded"
    job.lease_expires_at = None
    await session.commit()


async def mark_job_failed(session: AsyncSession, job_id: UUID, error: str) -> None:
    settings = get_settings()
    job = await session.get(Job, job_id, with_for_update=True)
    if job is None:
        return
    notification = await session.scalar(
        select(Notification).where(Notification.job_id == job_id).with_for_update()
    )
    if notification is not None:
        notification.status = "failed"
        notification.last_error = error[:2000]
    job.last_error = error[:2000]
    job.lease_expires_at = None
    if job.attempts >= settings.job_max_attempts:
        job.status = "dead_lettered"
    else:
        job.status = "retry_wait"
        job.available_at = datetime.now(UTC) + timedelta(
            seconds=settings.retry_base_seconds * (2 ** max(job.attempts - 1, 0))
        )
    await session.commit()


async def mark_notification_uncertain(session: AsyncSession, job_id: UUID, error: str) -> None:
    notification = await session.scalar(
        select(Notification).where(Notification.job_id == job_id).with_for_update()
    )
    if notification is not None:
        notification.status = "uncertain"
        notification.last_error = error[:2000]
    job = await session.get(Job, job_id, with_for_update=True)
    if job is not None:
        job.status = "uncertain"
        job.lease_expires_at = None
    await session.commit()


async def recover_expired_leases(
    session_factory: async_sessionmaker[AsyncSession],
) -> int:
    now = datetime.now(UTC)
    async with session_factory() as session:
        jobs = list(
            (
                await session.scalars(
                    select(Job).where(Job.status == "running", Job.lease_expires_at < now).with_for_update(skip_locked=True)
                )
            ).all()
        )
        for job in jobs:
            job.status = "retry_wait" if job.attempts < get_settings().job_max_attempts else "dead_lettered"
            job.available_at = now
            job.lease_expires_at = None
            job.last_error = "Worker lease expired"
        await session.commit()
    return len(jobs)
