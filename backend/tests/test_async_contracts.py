from app.infrastructure.messaging.broker import EXCHANGE_NAME
from app.modules.workflows.schemas import RunResponse


def test_events_use_a_durable_exchange_name() -> None:
    assert EXCHANGE_NAME == "pulseflow.events"


def test_run_response_exposes_stable_lifecycle_fields() -> None:
    assert {"id", "workflow_id", "status", "idempotency_key"} <= set(RunResponse.model_fields)
