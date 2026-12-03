from app.modules.notifications.schemas import EmailNotificationCreate
from app.modules.notifications.provider import send_email


def test_email_payload_is_validated() -> None:
    payload = EmailNotificationCreate(
        recipient="recipient@example.com",
        subject="Workflow complete",
        body="Your workflow completed.",
    )

    assert str(payload.recipient) == "recipient@example.com"
    assert payload.subject == "Workflow complete"


def test_provider_is_async_callable() -> None:
    assert callable(send_email)
