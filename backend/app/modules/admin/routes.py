from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.infrastructure.database.engine import get_db_session
from app.infrastructure.database.models import AuditLog, Job, User, WorkflowRun
from app.api.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


async def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.email != get_settings().admin_email:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator permission required")
    return user


@router.get("/users")
async def search_users(
    q: str = "",
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[User]:
    result = await db.scalars(select(User).where(User.email.ilike(f"%{q}%")).limit(100))
    return list(result.all())


@router.patch("/users/{user_id}/status")
async def update_user_status(
    user_id: UUID,
    active: bool,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, object]:
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = active
    db.add(AuditLog(actor_user_id=admin.id, action="user.status_changed", resource_type="user", resource_id=str(user.id)))
    await db.commit()
    return {"id": user.id, "is_active": user.is_active}


@router.get("/jobs")
async def search_jobs(
    status_filter: str | None = None,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[Job]:
    query = select(Job).order_by(Job.created_at.desc()).limit(100)
    if status_filter:
        query = query.where(Job.status == status_filter)
    return list((await db.scalars(query)).all())


@router.get("/audit-logs")
async def audit_logs(
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[AuditLog]:
    return list((await db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100))).all())
