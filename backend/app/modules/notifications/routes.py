from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.infrastructure.database.engine import get_db_session
from app.infrastructure.database.models import Job, Notification, User, WorkflowRun
from app.modules.notifications.schemas import EmailNotificationCreate, NotificationResponse

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


@router.post("/email", response_model=NotificationResponse, status_code=status.HTTP_201_CREATED)
async def create_email_notification(
    payload: EmailNotificationCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Notification:
    run = WorkflowRun(owner_id=user.id, workflow_id=None, status="queued")
    db.add(run)
    await db.flush()
    job = Job(run_id=run.id, kind="email_notification")
    db.add(job)
    await db.flush()
    notification = Notification(
        job_id=job.id,
        recipient=str(payload.recipient).lower(),
        subject=payload.subject,
        body=payload.body,
    )
    db.add(notification)
    await db.commit()
    await db.refresh(notification)
    return notification


@router.get("", response_model=list[NotificationResponse])
async def list_notifications(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[Notification]:
    result = await db.scalars(
        select(Notification)
        .join(Job, Job.id == Notification.job_id)
        .join(WorkflowRun, WorkflowRun.id == Job.run_id)
        .where(WorkflowRun.owner_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id)
        .offset(offset)
        .limit(limit)
    )
    return list(result.all())
