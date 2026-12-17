"""Add model_name, token_usage on agent_executions and review_run_id on audit_events.

Revision ID: 0003_trace_and_audit_links
Revises: 0002_human_decision_fields
Create Date: 2026-12-17 13:32:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_trace_and_audit_links"
down_revision: Union[str, Sequence[str], None] = "0002_human_decision_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add LLM model/token telemetry to agent_executions and review_run_id to audit_events."""
    op.add_column(
        "agent_executions",
        sa.Column("model_name", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "agent_executions",
        sa.Column("token_usage", sa.JSON(), nullable=True),
    )
    op.add_column(
        "audit_events",
        sa.Column("review_run_id", sa.Uuid(as_uuid=True), nullable=True),
    )
    op.create_index("ix_audit_events_review_run_id", "audit_events", ["review_run_id"])


def downgrade() -> None:
    """Revert trace telemetry and audit review link columns."""
    op.drop_index("ix_audit_events_review_run_id", table_name="audit_events")
    op.drop_column("audit_events", "review_run_id")
    op.drop_column("agent_executions", "token_usage")
    op.drop_column("agent_executions", "model_name")
