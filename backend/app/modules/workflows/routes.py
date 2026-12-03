from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.infrastructure.database.engine import get_db_session
from app.infrastructure.database.models import IdempotencyKey, Job, OutboxEvent, User, Workflow, WorkflowRun
from app.modules.workflows.schemas import (
    JobResponse,
    RunResponse,
    WorkflowCreate,
    WorkflowResponse,
    WorkflowUpdate,
)
from app.api.rate_limit import enforce_user_rate_limit

router = APIRouter(prefix="/api/v1/workflows", tags=["workflows"])
jobs_router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


async def _owned_workflow(workflow_id: UUID, user: User, db: AsyncSession) -> Workflow:
    workflow = await db.scalar(select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user.id))
    if workflow is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")
    return workflow


@router.post("", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    payload: WorkflowCreate,
    user: User = Depends(enforce_user_rate_limit),
    db: AsyncSession = Depends(get_db_session),
) -> Workflow:
    workflow = Workflow(owner_id=user.id, **payload.model_dump())
    db.add(workflow)
    await db.commit()
    await db.refresh(workflow)
    return workflow


@router.get("", response_model=list[WorkflowResponse])
async def list_workflows(
    limit: int = 50,
    offset: int = 0,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[Workflow]:
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid pagination")
    result = await db.scalars(
        select(Workflow)
        .where(Workflow.owner_id == user.id, Workflow.status != "archived")
        .order_by(Workflow.created_at.desc(), Workflow.id)
        .offset(offset)
        .limit(limit)
    )
    return list(result.all())


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Workflow:
    return await _owned_workflow(workflow_id, user, db)


@router.patch("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: UUID,
    payload: WorkflowUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Workflow:
    workflow = await _owned_workflow(workflow_id, user, db)
    if workflow.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived workflow cannot be changed")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(workflow, key, value)
    await db.commit()
    await db.refresh(workflow)
    return workflow


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_workflow(
    workflow_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    workflow = await _owned_workflow(workflow_id, user, db)
    workflow.status = "archived"
    await db.commit()


@router.post("/{workflow_id}/pause", response_model=WorkflowResponse)
async def pause_workflow(
    workflow_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Workflow:
    workflow = await _owned_workflow(workflow_id, user, db)
    if workflow.status != "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Workflow is not active")
    workflow.status = "paused"
    await db.commit()
    await db.refresh(workflow)
    return workflow


@router.post("/{workflow_id}/resume", response_model=WorkflowResponse)
async def resume_workflow(
    workflow_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Workflow:
    workflow = await _owned_workflow(workflow_id, user, db)
    if workflow.status != "paused":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Workflow is not paused")
    workflow.status = "active"
    await db.commit()
    await db.refresh(workflow)
    return workflow


@router.post("/{workflow_id}/run", response_model=RunResponse, status_code=status.HTTP_201_CREATED)
async def run_workflow(
    workflow_id: UUID,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WorkflowRun:
    workflow = await _owned_workflow(workflow_id, user, db)
    if workflow.status != "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Workflow is not active")
    if idempotency_key is not None and not 1 <= len(idempotency_key) <= 255:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid idempotency key")

    if idempotency_key:
        existing = await db.scalar(
            select(IdempotencyKey).where(IdempotencyKey.owner_id == user.id, IdempotencyKey.key == idempotency_key)
        )
        if existing:
            response.status_code = status.HTTP_200_OK
            existing_run = await db.get(WorkflowRun, existing.run_id)
            if existing_run is None:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Idempotency record is invalid")
            return existing_run

    run = WorkflowRun(workflow_id=workflow.id, owner_id=user.id, idempotency_key=idempotency_key)
    db.add(run)
    await db.flush()
    db.add(Job(run_id=run.id))
    db.add(
        OutboxEvent(
            event_type="workflow.run.created",
            aggregate_type="workflow_run",
            aggregate_id=run.id,
            payload={"run_id": str(run.id), "workflow_id": str(workflow.id), "owner_id": str(user.id)},
        )
    )
    if idempotency_key:
        db.add(IdempotencyKey(owner_id=user.id, key=idempotency_key, run_id=run.id))
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        if idempotency_key:
            existing = await db.scalar(
                select(IdempotencyKey).where(
                    IdempotencyKey.owner_id == user.id,
                    IdempotencyKey.key == idempotency_key,
                )
            )
            if existing:
                response.status_code = status.HTTP_200_OK
                existing_run = await db.get(WorkflowRun, existing.run_id)
                if existing_run is not None:
                    return existing_run
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Run could not be created") from None
    await db.refresh(run)
    return run


@router.get("/{workflow_id}/runs", response_model=list[RunResponse])
async def list_runs(
    workflow_id: UUID,
    limit: int = 50,
    offset: int = 0,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[WorkflowRun]:
    await _owned_workflow(workflow_id, user, db)
    result = await db.scalars(
        select(WorkflowRun)
        .where(WorkflowRun.workflow_id == workflow_id, WorkflowRun.owner_id == user.id)
        .order_by(WorkflowRun.created_at.desc(), WorkflowRun.id)
        .offset(offset)
        .limit(min(limit, 100))
    )
    return list(result.all())


@jobs_router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Job:
    job = await db.scalar(
        select(Job)
        .join(WorkflowRun, WorkflowRun.id == Job.run_id)
        .where(Job.id == job_id, WorkflowRun.owner_id == user.id)
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@jobs_router.post("/{job_id}/cancel", response_model=JobResponse)
async def cancel_job(
    job_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Job:
    job = await db.scalar(
        select(Job)
        .join(WorkflowRun, WorkflowRun.id == Job.run_id)
        .where(Job.id == job_id, WorkflowRun.owner_id == user.id)
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.status not in {"queued", "retry_wait"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Job cannot be cancelled")
    job.status = "cancelled"
    await db.commit()
    await db.refresh(job)
    return job
