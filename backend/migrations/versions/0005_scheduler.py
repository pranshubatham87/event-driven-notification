"""add scheduler state

Revision ID: 0005_scheduler
Revises: 0004_notifications
Create Date: 2026-10-28
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_scheduler"
down_revision = "0004_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("workflows", sa.Column("next_run_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("workflows", "next_run_at")
