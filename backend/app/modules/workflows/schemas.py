from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    definition: dict[str, object] = Field(default_factory=dict)
    schedule: str | None = Field(default=None, max_length=160)


class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    definition: dict[str, object] | None = None
    schedule: str | None = Field(default=None, max_length=160)


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    definition: dict[str, object]
    schedule: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workflow_id: UUID
    status: str
    idempotency_key: str | None
    created_at: datetime
    completed_at: datetime | None


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    status: str
    attempts: int
    available_at: datetime
    locked_at: datetime | None
    lease_expires_at: datetime | None
    last_error: str | None
    created_at: datetime
