# PulseFlow architecture

PulseFlow is a modular monolith. API requests write durable PostgreSQL state
and transactional outbox events. The outbox worker publishes durable RabbitMQ
messages, while workers claim PostgreSQL jobs with `SKIP LOCKED` and leases.
Redis supplies rate limiting and distributed scheduler leases. Mailpit is the
local email provider.

## Failure policy

- Database failures fail the request or worker operation.
- Redis failures fail rate-limited operations closed.
- A provider timeout produces an `uncertain` notification rather than an
  unverified success or an immediate duplicate send.
- Expired worker leases are recovered by the recovery worker.
