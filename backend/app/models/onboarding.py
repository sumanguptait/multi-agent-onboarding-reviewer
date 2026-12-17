"""SQLAlchemy 2.0 ORM models for synthetic onboarding cases, reviews, and audit events."""

import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OnboardingCase(Base):
    """Root entity representing a synthetic customer onboarding case."""

    __tablename__ = "onboarding_cases"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_reference: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="READY_FOR_REVIEW", nullable=False)
    autonomy_mode: Mapped[str] = mapped_column(
        String(32), default="HUMAN_APPROVAL_REQUIRED", nullable=False
    )
    account_type: Mapped[str] = mapped_column(String(64), default="PERSONAL_CHECKING", nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="MANUAL", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    # 1:1 relationships
    customer_profile: Mapped["CustomerProfile | None"] = relationship(
        back_populates="onboarding_case",
        uselist=False,
        cascade="all, delete-orphan",
    )
    identity_details: Mapped["IdentityDetails | None"] = relationship(
        back_populates="onboarding_case",
        uselist=False,
        cascade="all, delete-orphan",
    )
    address_details: Mapped["AddressDetails | None"] = relationship(
        back_populates="onboarding_case",
        uselist=False,
        cascade="all, delete-orphan",
    )
    employment_details: Mapped["EmploymentDetails | None"] = relationship(
        back_populates="onboarding_case",
        uselist=False,
        cascade="all, delete-orphan",
    )

    # 1:N relationships
    supporting_documents: Mapped[list["SupportingDocument"]] = relationship(
        back_populates="onboarding_case",
        cascade="all, delete-orphan",
    )
    risk_indicators: Mapped[list["RiskIndicator"]] = relationship(
        back_populates="onboarding_case",
        cascade="all, delete-orphan",
    )
    review_runs: Mapped[list["ReviewRun"]] = relationship(
        back_populates="onboarding_case",
        cascade="all, delete-orphan",
    )
    audit_events: Mapped[list["AuditEvent"]] = relationship(
        back_populates="onboarding_case",
        cascade="all, delete-orphan",
    )


class CustomerProfile(Base):
    """Synthetic customer profile details (1:1 with OnboardingCase)."""

    __tablename__ = "customer_profiles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("onboarding_cases.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    nationality: Mapped[str] = mapped_column(String(80), nullable=False)
    tax_residency_country: Mapped[str] = mapped_column(String(80), nullable=False)

    onboarding_case: Mapped["OnboardingCase"] = relationship(back_populates="customer_profile")


class IdentityDetails(Base):
    """Synthetic identity document details (1:1 with OnboardingCase)."""

    __tablename__ = "identity_details"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("onboarding_cases.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    document_number: Mapped[str] = mapped_column(String(64), nullable=False)
    issuing_country: Mapped[str] = mapped_column(String(80), nullable=False)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    national_id_last4: Mapped[str | None] = mapped_column(String(16), nullable=True)
    verified_name_on_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    verified_dob_on_id: Mapped[date | None] = mapped_column(Date, nullable=True)

    onboarding_case: Mapped["OnboardingCase"] = relationship(back_populates="identity_details")


class AddressDetails(Base):
    """Synthetic residential address details (1:1 with OnboardingCase)."""

    __tablename__ = "address_details"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("onboarding_cases.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    street_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    street_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    state_province: Mapped[str | None] = mapped_column(String(120), nullable=True)
    postal_code: Mapped[str] = mapped_column(String(32), nullable=False)
    country: Mapped[str] = mapped_column(String(80), nullable=False)
    residency_months: Mapped[int | None] = mapped_column(Integer, nullable=True)

    onboarding_case: Mapped["OnboardingCase"] = relationship(back_populates="address_details")


class EmploymentDetails(Base):
    """Synthetic employment and source-of-funds details (1:1 with OnboardingCase)."""

    __tablename__ = "employment_details"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("onboarding_cases.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    employment_status: Mapped[str] = mapped_column(String(64), nullable=False)
    employer_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    occupation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    annual_income_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_of_funds: Mapped[str] = mapped_column(String(120), nullable=False)

    onboarding_case: Mapped["OnboardingCase"] = relationship(back_populates="employment_details")


class SupportingDocument(Base):
    """Synthetic supporting KYC/onboarding documents (N:1 with OnboardingCase)."""

    __tablename__ = "supporting_documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("onboarding_cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    document_status: Mapped[str] = mapped_column(String(32), default="PRESENT", nullable=False)
    issued_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    extracted_fields: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    onboarding_case: Mapped["OnboardingCase"] = relationship(back_populates="supporting_documents")


class RiskIndicator(Base):
    """Synthetic risk signals and compliance flags (N:1 with OnboardingCase)."""

    __tablename__ = "risk_indicators"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("onboarding_cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    indicator_code: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    detected_by: Mapped[str] = mapped_column(String(32), default="SYSTEM", nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    onboarding_case: Mapped["OnboardingCase"] = relationship(back_populates="risk_indicators")


class ReviewRun(Base):
    """Supervisor review execution run for an onboarding case (N:1 with OnboardingCase)."""

    __tablename__ = "review_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("onboarding_cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    autonomy_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    recommendation: Mapped[str | None] = mapped_column(String(32), nullable=True)
    recommendation_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    requires_human_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_APPROVAL", nullable=False
    )
    human_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    human_reviewer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    human_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    onboarding_case: Mapped["OnboardingCase"] = relationship(back_populates="review_runs")
    agent_executions: Mapped[list["AgentExecution"]] = relationship(
        back_populates="review_run",
        cascade="all, delete-orphan",
    )


class AgentExecution(Base):
    """Individual agent execution step within a ReviewRun (N:1 with ReviewRun)."""

    __tablename__ = "agent_executions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("review_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    input_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    output_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    token_usage: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    review_run: Mapped["ReviewRun"] = relationship(back_populates="agent_executions")


class AuditEvent(Base):
    """Immutable audit log entry for case lifecycle, reviews, and human decisions."""

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("onboarding_cases.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    review_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("review_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    onboarding_case: Mapped["OnboardingCase | None"] = relationship(back_populates="audit_events")
