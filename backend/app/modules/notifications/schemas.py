from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class EmailNotificationCreate(BaseModel):
    recipient: EmailStr
    subject: str = Field(min_length=1, max_length=998)
    body: str = Field(min_length=1, max_length=100000)


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    channel: str
    recipient: EmailStr
    subject: str
    status: str
    provider_message_id: str | None
    attempts: int
    last_error: str | None
    accepted_at: datetime | None
    delivered_at: datetime | None
    created_at: datetime
