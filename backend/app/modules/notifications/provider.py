import asyncio
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings


class DeliveryAccepted(Exception):
    def __init__(self, provider_message_id: str) -> None:
        self.provider_message_id = provider_message_id
        super().__init__("Provider accepted the message")


async def send_email(recipient: str, subject: str, body: str, idempotency_key: str) -> str:
    settings = get_settings()

    def _send() -> str:
        message = EmailMessage()
        message["From"] = settings.smtp_from
        message["To"] = recipient
        message["Subject"] = subject
        message["X-PulseFlow-Idempotency-Key"] = idempotency_key
        message.set_content(body)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds) as smtp:
            smtp.send_message(message)
        return idempotency_key

    return await asyncio.to_thread(_send)
