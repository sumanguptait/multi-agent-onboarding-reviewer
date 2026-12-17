"""Execution context and trace structures for a single supervisor review run."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel

from app.orchestration.workflow_state import WorkflowState, validate_transition
from app.schemas.agents import (
    DocumentCompletenessOutput,
    IdentityConsistencyOutput,
    RecommendationOutput,
    RiskIndicatorOutput,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TraceEntry(BaseModel):
    """Structured execution trace record for a single agent step."""

    agent_name: str
    sequence_order: int
    status: Literal["SUCCESS", "FAILED", "SKIPPED"]
    attempt_count: int = 1
    input_payload: dict[str, Any]
    output_payload: dict[str, Any] | None = None
    error_message: str | None = None
    duration_ms: int = 0
    model_name: str | None = None
    token_usage: dict[str, int] | None = None
    started_at: datetime
    completed_at: datetime


@dataclass
class ExecutionContext:
    """Mutable in-memory state carried by the supervisor during a ReviewRun."""

    review_run_id: UUID
    case_id: UUID
    case_reference: str
    autonomy_mode: str
    workflow_state: WorkflowState = WorkflowState.PENDING
    started_at: datetime = field(default_factory=_utcnow)
    completed_at: datetime | None = None

    document_completeness: DocumentCompletenessOutput | None = None
    identity_consistency: IdentityConsistencyOutput | None = None
    risk_indicator: RiskIndicatorOutput | None = None
    recommendation: RecommendationOutput | None = None

    trace: list[TraceEntry] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def transition_to(self, target: WorkflowState) -> None:
        """Validate and apply a workflow state transition."""
        self.workflow_state = validate_transition(self.workflow_state, target)

    def add_trace(self, entry: TraceEntry) -> None:
        """Append an agent trace entry."""
        self.trace.append(entry)

    def upstream_all_succeeded(self) -> bool:
        """Return True only when all 3 upstream analysis agents produced validated outputs."""
        return (
            self.document_completeness is not None
            and self.identity_consistency is not None
            and self.risk_indicator is not None
        )
