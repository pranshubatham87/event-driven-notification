from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.infrastructure.database.engine import get_db_session
from app.infrastructure.database.models import User, WebhookEndpoint
from app.modules.identity.security import hash_token, new_opaque_token
from app.modules.webhooks.schemas import WebhookCreate, WebhookResponse

router = APIRouter(prefix="/api/v1/webhooks/endpoints", tags=["webhooks"])


@router.post("", response_model=WebhookResponse, status_code=status.HTTP_201_CREATED)
async def create_endpoint(
    payload: WebhookCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WebhookEndpoint:
    db_endpoint = WebhookEndpoint(owner_id=user.id, url=str(payload.url), secret_hash=hash_token(new_opaque_token()))
    db.add(db_endpoint)
    await db.commit()
    await db.refresh(db_endpoint)
    return db_endpoint


@router.get("", response_model=list[WebhookResponse])
async def list_endpoints(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[WebhookEndpoint]:
    return list((await db.scalars(select(WebhookEndpoint).where(WebhookEndpoint.owner_id == user.id))).all())
