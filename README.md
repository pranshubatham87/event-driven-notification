# PulseFlow

PulseFlow is an event-driven workflow and notification platform built as a modular monolith.

## Local development

1. Copy `.env.example` to `.env` and replace `PULSEFLOW_SECRET_KEY`.
2. Start infrastructure:

   ```text
   docker compose -f infrastructure/docker-compose.yml up --build
   ```

3. Install backend dependencies from `backend/`:

   ```text
   pip install -e ".[test]"
   ```

4. Run the tests:

   ```text
   pytest
   ```

The API is available at `http://localhost:8000`. Mailpit is available at
`http://localhost:8025`, and RabbitMQ management is available at
`http://localhost:15672`.

## Identity API

The initial identity module provides:

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `POST /api/v1/auth/logout-all`
- `GET /api/v1/auth/sessions`
- `DELETE /api/v1/auth/sessions/{session_id}`
- `GET /api/v1/users/me`

Run the identity migration from `backend/` after the database is available:

```text
alembic upgrade head
```

Refresh credentials are stored as hashed opaque tokens in PostgreSQL and
delivered to browsers through an HTTP-only cookie. Refresh requests require
the matching `X-CSRF-Token` header and non-HTTP-only CSRF cookie.

## Workflow API

After applying migrations through `0002_workflows`, authenticated users can
create and operate their own workflows:

- `POST /api/v1/workflows`
- `GET /api/v1/workflows`
- `GET /api/v1/workflows/{workflow_id}`
- `PATCH /api/v1/workflows/{workflow_id}`
- `DELETE /api/v1/workflows/{workflow_id}`
- `POST /api/v1/workflows/{workflow_id}/run`
- `POST /api/v1/workflows/{workflow_id}/pause`
- `POST /api/v1/workflows/{workflow_id}/resume`
- `GET /api/v1/workflows/{workflow_id}/runs`
- `GET /api/v1/jobs/{job_id}`
- `POST /api/v1/jobs/{job_id}/cancel`

Run creation accepts an `Idempotency-Key` header. The key is scoped to the
authenticated user and returns the original run on duplicate requests.

## Asynchronous processing

Apply the full migration chain through `0003_async_processing`:

```text
alembic upgrade head
```

Workflow run creation writes its `workflow.run.created` event to the
transactional outbox in the same database transaction as the run and job.
The outbox worker publishes durable messages with RabbitMQ publisher confirms:

```text
python -m app.infrastructure.workers.outbox_worker
```

Jobs use PostgreSQL row locks with `SKIP LOCKED`, worker leases, bounded
attempts, exponential retry delays, and a `dead_lettered` terminal state.
The initial worker boundary is available with:

```text
python -m app.infrastructure.workers.job_worker
```

Email notifications can be queued through `POST /api/v1/notifications/email`
with `recipient`, `subject`, and `body`. Delivery is performed through the
local Mailpit SMTP endpoint. Successful SMTP submission records a provider
message ID derived from the notification ID and marks the notification
`delivered`; network timeouts are recorded as `uncertain` rather than blindly
retrying a message that may already have been accepted.

The scheduler uses a Redis lease and workflow `next_run_at` field to prevent
duplicate schedule creation. The recovery worker reclaims expired job leases:

```text
python -m app.infrastructure.workers.scheduler
python -m app.infrastructure.workers.recovery_worker
```

The frontend is in `frontend/` and can be built with `npm install` followed by
`npm run build`. Nginx and Prometheus configurations are in
`infrastructure/nginx/` and `infrastructure/monitoring/`.

The migration chain now includes password-reset token storage through
`0007_one_time_tokens`. Password recovery endpoints are:

- `POST /api/v1/auth/forgot-password`
- `POST /api/v1/auth/reset-password`

The forgot-password response is enumeration-resistant. Reset tokens are
hashed, expiring, and single-use; successful password reset revokes sessions.
