from datetime import datetime
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict


class WebhookCreate(BaseModel):
    url: AnyHttpUrl


class WebhookResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    url: AnyHttpUrl
    active: bool
    created_at: datetime
