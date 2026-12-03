"""add operational indexes

Revision ID: 0006_notification_indexes
Revises: 0005_scheduler
Create Date: 2026-10-28
"""
from alembic import op

revision = "0006_notification_indexes"
down_revision = "0005_scheduler"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_jobs_claimable", "jobs", ["status", "available_at", "lease_expires_at"])
    op.create_index("ix_workflow_runs_owner_created", "workflow_runs", ["owner_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_workflow_runs_owner_created", table_name="workflow_runs")
    op.drop_index("ix_jobs_claimable", table_name="jobs")
