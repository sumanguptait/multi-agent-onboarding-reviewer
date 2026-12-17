"""Pydantic v2 schemas for synthetic onboarding case management."""

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AutonomyMode = Literal["HUMAN_APPROVAL_REQUIRED", "HUMAN_REVIEW_ON_EXCEPTION"]
CaseStatus = Literal[
    "DRAFT",
    "READY_FOR_REVIEW",
    "UNDER_REVIEW",
    "APPROVED",
    "REJECTED",
    "ESCALATED",
]
DocumentStatus = Literal["PRESENT", "MISSING", "EXPIRED", "UNREADABLE"]
RiskSeverity = Literal["LOW", "MEDIUM", "HIGH"]


class CustomerProfileSchema(BaseModel):
    """Synthetic customer profile schema."""

    model_config = ConfigDict(from_attributes=True)

    full_name: str = Field(min_length=1, max_length=200)
    date_of_birth: date
    email: str = Field(min_length=3, max_length=255)
    phone: str = Field(min_length=3, max_length=40)
    nationality: str = Field(min_length=2, max_length=80)
    tax_residency_country: str = Field(min_length=2, max_length=80)


class IdentityDetailsSchema(BaseModel):
    """Synthetic identity document details schema."""

    model_config = ConfigDict(from_attributes=True)

    document_type: str = Field(min_length=1, max_length=64)
    document_number: str = Field(min_length=1, max_length=64)
    issuing_country: str = Field(min_length=2, max_length=80)
    issue_date: date | None = None
    expiry_date: date | None = None
    national_id_last4: str | None = Field(default=None, max_length=16)
    verified_name_on_id: str | None = Field(default=None, max_length=200)
    verified_dob_on_id: date | None = None


class AddressDetailsSchema(BaseModel):
    """Synthetic residential address schema."""

    model_config = ConfigDict(from_attributes=True)

    street_line1: str = Field(min_length=1, max_length=255)
    street_line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=1, max_length=120)
    state_province: str | None = Field(default=None, max_length=120)
    postal_code: str = Field(min_length=1, max_length=32)
    country: str = Field(min_length=2, max_length=80)
    residency_months: int | None = Field(default=None, ge=0)


class EmploymentDetailsSchema(BaseModel):
    """Synthetic employment and source-of-funds schema."""

    model_config = ConfigDict(from_attributes=True)

    employment_status: str = Field(min_length=1, max_length=64)
    employer_name: str | None = Field(default=None, max_length=200)
    occupation: str | None = Field(default=None, max_length=120)
    annual_income_usd: float | None = Field(default=None, ge=0)
    source_of_funds: str = Field(min_length=1, max_length=120)


class SupportingDocumentSchema(BaseModel):
    """Synthetic supporting document schema."""

    model_config = ConfigDict(from_attributes=True)

    document_type: str = Field(min_length=1, max_length=64)
    file_name: str | None = Field(default=None, max_length=255)
    document_status: DocumentStatus = "PRESENT"
    issued_date: date | None = None
    expiry_date: date | None = None
    extracted_fields: dict[str, Any] | None = None


class SupportingDocumentResponse(SupportingDocumentSchema):
    """Supporting document response including database ID."""

    id: UUID


class RiskIndicatorSchema(BaseModel):
    """Synthetic risk indicator schema."""

    model_config = ConfigDict(from_attributes=True)

    indicator_code: str = Field(min_length=1, max_length=64)
    category: str = Field(min_length=1, max_length=64)
    severity: RiskSeverity
    description: str = Field(min_length=1)
    detected_by: str = Field(default="SYSTEM", max_length=32)
    metadata_json: dict[str, Any] | None = None


class RiskIndicatorResponse(RiskIndicatorSchema):
    """Risk indicator response including database ID."""

    id: UUID


class OnboardingCaseCreate(BaseModel):
    """Request payload for creating a synthetic onboarding case."""

    case_reference: str = Field(min_length=2, max_length=64)
    status: CaseStatus = "READY_FOR_REVIEW"
    autonomy_mode: AutonomyMode = "HUMAN_APPROVAL_REQUIRED"
    account_type: str = Field(default="PERSONAL_CHECKING", min_length=1, max_length=64)
    notes: str | None = None
    customer_profile: CustomerProfileSchema
    identity_details: IdentityDetailsSchema
    address_details: AddressDetailsSchema
    employment_details: EmploymentDetailsSchema
    supporting_documents: list[SupportingDocumentSchema] = Field(default_factory=list)
    risk_indicators: list[RiskIndicatorSchema] = Field(default_factory=list)


class OnboardingCaseUpdate(BaseModel):
    """Request payload for updating an existing synthetic onboarding case."""

    status: CaseStatus | None = None
    autonomy_mode: AutonomyMode | None = None
    account_type: str | None = Field(default=None, min_length=1, max_length=64)
    notes: str | None = None
    customer_profile: CustomerProfileSchema | None = None
    identity_details: IdentityDetailsSchema | None = None
    address_details: AddressDetailsSchema | None = None
    employment_details: EmploymentDetailsSchema | None = None
    supporting_documents: list[SupportingDocumentSchema] | None = None
    risk_indicators: list[RiskIndicatorSchema] | None = None


class OnboardingCaseSummary(BaseModel):
    """Compact representation for listing onboarding cases."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_reference: str
    status: str
    autonomy_mode: str
    account_type: str
    source: str
    customer_name: str | None = None
    document_count: int = 0
    risk_indicator_count: int = 0
    created_at: datetime
    updated_at: datetime


class OnboardingCaseResponse(BaseModel):
    """Full onboarding case representation including all nested records."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_reference: str
    status: str
    autonomy_mode: str
    account_type: str
    source: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    customer_profile: CustomerProfileSchema | None = None
    identity_details: IdentityDetailsSchema | None = None
    address_details: AddressDetailsSchema | None = None
    employment_details: EmploymentDetailsSchema | None = None
    supporting_documents: list[SupportingDocumentResponse] = Field(default_factory=list)
    risk_indicators: list[RiskIndicatorResponse] = Field(default_factory=list)
