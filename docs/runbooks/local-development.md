# Local development runbook

1. Copy `.env.example` to `.env`.
2. Start services with `docker compose -f infrastructure/docker-compose.yml up --build`.
3. Apply migrations with `alembic upgrade head` from `backend`.
4. Open the API at `http://localhost:8000`, Mailpit at `http://localhost:8025`,
   and RabbitMQ management at `http://localhost:15672`.
5. Inspect metrics at `/internal/metrics`.

Do not use the development credentials in production.
