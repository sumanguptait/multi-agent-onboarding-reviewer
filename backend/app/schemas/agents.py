"""Pydantic v2 input/output schemas for the 4 specialised onboarding review agents."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.onboarding import (
    AddressDetailsSchema,
    AutonomyMode,
    CustomerProfileSchema,
    EmploymentDetailsSchema,
    IdentityDetailsSchema,
    RiskIndicatorSchema,
    SupportingDocumentSchema,
)


class AgentExecutionMetadata(BaseModel):
    """Execution telemetry recorded for each agent invocation."""

    agent_name: str
    model_name: str
    attempt_count: int = Field(ge=1)
    duration_ms: int = Field(ge=0)
    timestamp: datetime
    status: Literal["SUCCESS", "FAILED"]
    token_usage: dict[str, int] | None = None


# ---------------------------------------------------------------------------
# Agent 1: Document Completeness Agent
# ---------------------------------------------------------------------------


class DocumentCompletenessInput(BaseModel):
    """Structured input for DocumentCompletenessAgent."""

    case_reference: str
    account_type: str
    reference_date: date = Field(default_factory=date.today)
    supporting_documents: list[SupportingDocumentSchema] = Field(default_factory=list)


class DocumentCompletenessOutput(BaseModel):
    """Structured output from DocumentCompletenessAgent."""

    status: Literal["COMPLETE", "INCOMPLETE", "EXPIRED"]
    missing_documents: list[str] = Field(default_factory=list)
    expired_documents: list[str] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    execution_metadata: AgentExecutionMetadata | None = None


# ---------------------------------------------------------------------------
# Agent 2: Identity Consistency Agent
# ---------------------------------------------------------------------------


class IdentityConsistencyInput(BaseModel):
    """Structured input for IdentityConsistencyAgent."""

    case_reference: str
    customer_profile: CustomerProfileSchema
    identity_details: IdentityDetailsSchema
    address_details: AddressDetailsSchema


class IdentityConsistencyOutput(BaseModel):
    """Structured output from IdentityConsistencyAgent."""

    status: Literal["CONSISTENT", "MISMATCH", "INSUFFICIENT_DATA"]
    consistency_score: float = Field(ge=0.0, le=1.0)
    mismatches: list[str] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    execution_metadata: AgentExecutionMetadata | None = None


# ---------------------------------------------------------------------------
# Agent 3: Risk Indicator Agent
# ---------------------------------------------------------------------------


class RiskIndicatorInput(BaseModel):
    """Structured input for RiskIndicatorAgent."""

    case_reference: str
    account_type: str
    customer_profile: CustomerProfileSchema
    employment_details: EmploymentDetailsSchema
    risk_indicators: list[RiskIndicatorSchema] = Field(default_factory=list)


class RiskIndicatorOutput(BaseModel):
    """Structured output from RiskIndicatorAgent."""

    status: Literal["CLEAR", "ELEVATED", "HIGH_RISK"]
    risk_level: Literal["LOW", "MEDIUM", "HIGH"]
    risk_factors: list[str] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    execution_metadata: AgentExecutionMetadata | None = None


# ---------------------------------------------------------------------------
# Agent 4: Recommendation Agent
# ---------------------------------------------------------------------------


class RecommendationInput(BaseModel):
    """Structured input for RecommendationAgent."""

    case_reference: str
    autonomy_mode: AutonomyMode
    document_completeness: DocumentCompletenessOutput
    identity_consistency: IdentityConsistencyOutput
    risk_indicator: RiskIndicatorOutput


class RecommendationOutput(BaseModel):
    """Structured output from RecommendationAgent."""

    recommendation: Literal["APPROVE", "REJECT", "REFER_FOR_MANUAL_REVIEW"]
    explanation: str = Field(min_length=1)
    supporting_findings: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    requires_human_review: bool
    execution_metadata: AgentExecutionMetadata | None = None
