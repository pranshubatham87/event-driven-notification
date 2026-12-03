from app.modules.workflows.schemas import WorkflowCreate, WorkflowUpdate


def test_workflow_create_requires_a_name() -> None:
    payload = WorkflowCreate(name="Weekly digest", definition={"channel": "email"})

    assert payload.name == "Weekly digest"
    assert payload.definition == {"channel": "email"}


def test_workflow_update_preserves_unset_fields() -> None:
    payload = WorkflowUpdate(name="Renamed")

    assert payload.model_dump(exclude_unset=True) == {"name": "Renamed"}
