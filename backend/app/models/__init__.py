"""Export all SQLAlchemy ORM models for Alembic discovery and application imports."""

from app.models.onboarding import (
    AddressDetails,
    AgentExecution,
    AuditEvent,
    CustomerProfile,
    EmploymentDetails,
    IdentityDetails,
    OnboardingCase,
    ReviewRun,
    RiskIndicator,
    SupportingDocument,
)

__all__ = [
    "OnboardingCase",
    "CustomerProfile",
    "IdentityDetails",
    "AddressDetails",
    "EmploymentDetails",
    "SupportingDocument",
    "RiskIndicator",
    "ReviewRun",
    "AgentExecution",
    "AuditEvent",
]
