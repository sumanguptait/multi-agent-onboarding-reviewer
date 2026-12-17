"""Pydantic schemas for supervisor review execution and trace responses."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.agents import (
    DocumentCompletenessOutput,
    IdentityConsistencyOutput,
    RecommendationOutput,
    RiskIndicatorOutput,
)
from app.schemas.onboarding import AutonomyMode


class ReviewTriggerRequest(BaseModel):
    """Optional parameters when triggering a supervisor review run."""

    autonomy_mode: AutonomyMode | None = None


class AgentTraceItem(BaseModel):
    """Execution trace item returned for each agent step."""

    agent_name: str
    sequence_order: int
    status: str
    attempt_count: int
    duration_ms: int
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime
    output_payload: dict[str, Any] | None = None


class ReviewFindingsSummary(BaseModel):
    """Consolidated findings from the 3 upstream analysis agents."""

    document_completeness: DocumentCompletenessOutput | None = None
    identity_consistency: IdentityConsistencyOutput | None = None
    risk_indicator: RiskIndicatorOutput | None = None


class ReviewExecutionResponse(BaseModel):
    """Consolidated response returned by POST /api/onboarding-cases/{case_id}/review."""

    review_id: UUID
    case_id: UUID
    case_reference: str
    autonomy_mode: str
    workflow_status: str
    approval_status: str
    requires_human_approval: bool
    agent_findings: ReviewFindingsSummary
    execution_trace: list[AgentTraceItem] = Field(default_factory=list)
    final_recommendation: RecommendationOutput | None = None
    escalation_reason: str | None = None
    started_at: datetime
    completed_at: datetime


class HumanDecisionRequest(BaseModel):
    """Payload for human approval, rejection, or manual review escalation."""

    reviewer: str = Field(min_length=1, max_length=120)
    notes: str | None = None
    override_reason: str | None = None


class HumanDecisionResponse(BaseModel):
    """Response recording human decision separately from AI recommendation."""

    review_id: UUID
    case_id: UUID
    autonomy_mode: str
    workflow_status: str
    ai_recommendation: str | None = None
    ai_confidence_score: float | None = None
    human_decision: str
    approval_status: str
    human_reviewer: str
    human_notes: str | None = None
    override_reason: str | None = None
    decision_timestamp: datetime


class ReviewSummaryResponse(BaseModel):
    """Compact review run summary for dashboard and review history."""

    review_id: UUID
    case_id: UUID
    case_reference: str
    customer_name: str | None = None
    autonomy_mode: str
    workflow_status: str
    approval_status: str
    requires_human_approval: bool
    recommendation: str | None = None
    recommendation_explanation: str | None = None
    confidence_score: float | None = None
    human_decision: str | None = None
    human_reviewer: str | None = None
    human_notes: str | None = None
    override_reason: str | None = None
    decision_timestamp: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class ReviewDetailResponse(ReviewSummaryResponse):
    """Full review run details including persisted agent execution trace."""

    execution_trace: list[AgentTraceItem] = Field(default_factory=list)


class AuditEventResponse(BaseModel):
    """Audit log entry returned by GET /api/audit-events."""

    id: UUID
    case_id: UUID | None = None
    review_run_id: UUID | None = None
    case_reference: str | None = None
    event_type: str
    actor_type: str
    actor_id: str
    summary: str
    details: dict[str, Any] | None = None
    created_at: datetime


class WorkflowTimelineStep(BaseModel):
    """Human-readable milestone in the review workflow timeline."""

    label: str
    status: str
    timestamp: datetime | None = None
    details: str | None = None


class AgentExecutionDetail(BaseModel):
    """Full observability record for a single agent execution."""

    execution_id: UUID
    agent_name: str
    sequence_order: int
    status: str
    attempt_count: int
    retry_count: int
    duration_ms: int
    model_name: str | None = None
    token_usage: dict[str, int] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    input_reference: dict[str, Any]
    output_payload: dict[str, Any] | None = None
    error_message: str | None = None


class ReviewTraceResponse(BaseModel):
    """Complete execution trace and workflow timeline for GET /api/reviews/{review_id}/trace."""

    review_id: UUID
    case_id: UUID
    case_reference: str
    autonomy_mode: str
    workflow_status: str
    approval_status: str
    recommendation: str | None = None
    recommendation_explanation: str | None = None
    confidence_score: float | None = None
    human_decision: str | None = None
    human_reviewer: str | None = None
    human_notes: str | None = None
    override_reason: str | None = None
    decision_timestamp: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    timeline: list[WorkflowTimelineStep] = Field(default_factory=list)
    executions: list[AgentExecutionDetail] = Field(default_factory=list)


class CaseHistoryResponse(BaseModel):
    """Consolidated review runs and audit history for GET /api/onboarding-cases/{case_id}/history."""

    case_id: UUID
    case_reference: str
    reviews: list[ReviewSummaryResponse] = Field(default_factory=list)
    audit_events: list[AuditEventResponse] = Field(default_factory=list)
