"""Add approval_status, override_reason, and decision_timestamp to review_runs.

Revision ID: 0002_human_decision_fields
Revises: 0001_initial_schema
Create Date: 2026-12-17 13:25:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_human_decision_fields"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add human approval separation fields to review_runs."""
    op.add_column(
        "review_runs",
        sa.Column(
            "approval_status",
            sa.String(length=32),
            nullable=False,
            server_default="PENDING_APPROVAL",
        ),
    )
    op.add_column("review_runs", sa.Column("override_reason", sa.Text(), nullable=True))
    op.add_column(
        "review_runs",
        sa.Column("decision_timestamp", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Remove human approval separation fields from review_runs."""
    op.drop_column("review_runs", "decision_timestamp")
    op.drop_column("review_runs", "override_reason")
    op.drop_column("review_runs", "approval_status")
