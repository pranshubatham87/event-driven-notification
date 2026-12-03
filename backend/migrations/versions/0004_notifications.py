"""create notification delivery tables

Revision ID: 0004_notifications
Revises: 0003_async_processing
Create Date: 2026-10-28
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_notifications"
down_revision = "0003_async_processing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("workflow_runs", "workflow_id", existing_type=postgresql.UUID(as_uuid=True), nullable=True)
    op.add_column("jobs", sa.Column("kind", sa.String(64), nullable=False, server_default="workflow"))
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("channel", sa.String(32), nullable=False, server_default="email"),
        sa.Column("recipient", sa.String(320), nullable=False),
        sa.Column("subject", sa.String(998), nullable=False),
        sa.Column("body", sa.String(100000), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("provider_message_id", sa.String(255)),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(2000)),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("delivered_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("job_id"),
    )
    op.create_index("ix_notifications_job_id", "notifications", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_notifications_job_id", table_name="notifications")
    op.drop_table("notifications")
    op.drop_column("jobs", "kind")
    op.alter_column("workflow_runs", "workflow_id", existing_type=postgresql.UUID(as_uuid=True), nullable=False)
