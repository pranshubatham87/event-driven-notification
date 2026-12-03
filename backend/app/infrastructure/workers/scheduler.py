import asyncio
import os
import socket
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.infrastructure.cache.redis_client import acquire_lease, redis_connection, release_lease
from app.infrastructure.database.engine import session_factory
from app.infrastructure.database.models import Job, Workflow, WorkflowRun


async def run_scheduler() -> None:
    owner = f"{socket.gethostname()}-{os.getpid()}"
    while True:
        async with redis_connection() as redis:
            acquired = await acquire_lease(redis, "pulseflow:scheduler", owner, 30)
            if not acquired:
                await asyncio.sleep(5)
                continue
            try:
                async with session_factory() as session:
                    now = datetime.now(UTC)
                    workflows = list((await session.scalars(select(Workflow).where(
                        Workflow.status == "active",
                        Workflow.schedule.is_not(None),
                        (Workflow.next_run_at.is_(None) | (Workflow.next_run_at <= now)),
                    ).limit(100))).all())
                    for workflow in workflows:
                        run = WorkflowRun(workflow_id=workflow.id, owner_id=workflow.owner_id, status="queued")
                        session.add(run)
                        await session.flush()
                        session.add(Job(run_id=run.id))
                        workflow.next_run_at = now + timedelta(minutes=1)
                    await session.commit()
            finally:
                await release_lease(redis, "pulseflow:scheduler", owner)
        await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(run_scheduler())
