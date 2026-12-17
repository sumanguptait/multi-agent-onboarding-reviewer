"""Business logic for synthetic onboarding case CRUD and JSON ingestion."""

from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.models.onboarding import (
    AddressDetails,
    AuditEvent,
    CustomerProfile,
    EmploymentDetails,
    IdentityDetails,
    OnboardingCase,
    RiskIndicator,
    SupportingDocument,
)
from app.schemas.onboarding import (
    OnboardingCaseCreate,
    OnboardingCaseSummary,
    OnboardingCaseUpdate,
)


def _case_query():
    """Return a select statement eager-loading all case relationships."""
    return select(OnboardingCase).options(
        selectinload(OnboardingCase.customer_profile),
        selectinload(OnboardingCase.identity_details),
        selectinload(OnboardingCase.address_details),
        selectinload(OnboardingCase.employment_details),
        selectinload(OnboardingCase.supporting_documents),
        selectinload(OnboardingCase.risk_indicators),
    )


def _record_audit_event(
    db: Session,
    *,
    case_id: UUID | None,
    event_type: str,
    actor_type: str,
    actor_id: str,
    summary: str,
    details: dict | None = None,
) -> None:
    db.add(
        AuditEvent(
            case_id=case_id,
            event_type=event_type,
            actor_type=actor_type,
            actor_id=actor_id,
            summary=summary,
            details=details,
        )
    )


def create_onboarding_case(
    db: Session,
    payload: OnboardingCaseCreate,
    *,
    source: str = "MANUAL",
    actor_id: str = "analyst",
) -> OnboardingCase:
    """Create a new synthetic onboarding case and all related records."""
    existing = db.scalar(
        select(OnboardingCase).where(OnboardingCase.case_reference == payload.case_reference)
    )
    if existing is not None:
        raise AppError(
            message=f"Onboarding case with reference '{payload.case_reference}' already exists",
            code="DUPLICATE_CASE_REFERENCE",
            status_code=status.HTTP_409_CONFLICT,
        )

    case = OnboardingCase(
        case_reference=payload.case_reference,
        status=payload.status,
        autonomy_mode=payload.autonomy_mode,
        account_type=payload.account_type,
        source=source,
        notes=payload.notes,
        customer_profile=CustomerProfile(**payload.customer_profile.model_dump()),
        identity_details=IdentityDetails(**payload.identity_details.model_dump()),
        address_details=AddressDetails(**payload.address_details.model_dump()),
        employment_details=EmploymentDetails(**payload.employment_details.model_dump()),
        supporting_documents=[
            SupportingDocument(**doc.model_dump()) for doc in payload.supporting_documents
        ],
        risk_indicators=[
            RiskIndicator(**risk.model_dump()) for risk in payload.risk_indicators
        ],
    )

    db.add(case)
    db.flush()

    _record_audit_event(
        db,
        case_id=case.id,
        event_type="CASE_CREATED",
        actor_type="HUMAN" if source != "SEED" else "SYSTEM",
        actor_id=actor_id,
        summary=f"Created synthetic onboarding case {case.case_reference} via {source}",
        details={"source": source, "autonomy_mode": case.autonomy_mode},
    )

    db.commit()
    return get_onboarding_case(db, case.id)


def list_onboarding_cases(db: Session) -> list[OnboardingCaseSummary]:
    """Return all synthetic onboarding cases ordered by most recently created."""
    cases = db.scalars(_case_query().order_by(OnboardingCase.created_at.desc())).all()
    return [
        OnboardingCaseSummary(
            id=c.id,
            case_reference=c.case_reference,
            status=c.status,
            autonomy_mode=c.autonomy_mode,
            account_type=c.account_type,
            source=c.source,
            customer_name=c.customer_profile.full_name if c.customer_profile else None,
            document_count=len(c.supporting_documents),
            risk_indicator_count=len(c.risk_indicators),
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in cases
    ]


def get_onboarding_case(db: Session, case_id: UUID) -> OnboardingCase:
    """Fetch a single synthetic onboarding case by ID or raise 404."""
    case = db.scalar(_case_query().where(OnboardingCase.id == case_id))
    if case is None:
        raise AppError(
            message=f"Onboarding case '{case_id}' not found",
            code="CASE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return case


def _update_one_to_one(record: object, data: dict) -> None:
    for field, value in data.items():
        setattr(record, field, value)


def update_onboarding_case(
    db: Session,
    case_id: UUID,
    payload: OnboardingCaseUpdate,
    *,
    actor_id: str = "analyst",
) -> OnboardingCase:
    """Update an existing synthetic onboarding case and any provided nested sections."""
    case = get_onboarding_case(db, case_id)

    for scalar_field in ("status", "autonomy_mode", "account_type", "notes"):
        value = getattr(payload, scalar_field)
        if value is not None:
            setattr(case, scalar_field, value)

    if payload.customer_profile is not None:
        data = payload.customer_profile.model_dump()
        if case.customer_profile is None:
            case.customer_profile = CustomerProfile(**data)
        else:
            _update_one_to_one(case.customer_profile, data)

    if payload.identity_details is not None:
        data = payload.identity_details.model_dump()
        if case.identity_details is None:
            case.identity_details = IdentityDetails(**data)
        else:
            _update_one_to_one(case.identity_details, data)

    if payload.address_details is not None:
        data = payload.address_details.model_dump()
        if case.address_details is None:
            case.address_details = AddressDetails(**data)
        else:
            _update_one_to_one(case.address_details, data)

    if payload.employment_details is not None:
        data = payload.employment_details.model_dump()
        if case.employment_details is None:
            case.employment_details = EmploymentDetails(**data)
        else:
            _update_one_to_one(case.employment_details, data)

    if payload.supporting_documents is not None:
        case.supporting_documents.clear()
        case.supporting_documents.extend(
            SupportingDocument(**doc.model_dump()) for doc in payload.supporting_documents
        )

    if payload.risk_indicators is not None:
        case.risk_indicators.clear()
        case.risk_indicators.extend(
            RiskIndicator(**risk.model_dump()) for risk in payload.risk_indicators
        )

    _record_audit_event(
        db,
        case_id=case.id,
        event_type="CASE_UPDATED",
        actor_type="HUMAN",
        actor_id=actor_id,
        summary=f"Updated synthetic onboarding case {case.case_reference}",
    )

    db.commit()
    return get_onboarding_case(db, case.id)


def delete_onboarding_case(db: Session, case_id: UUID) -> None:
    """Delete an onboarding case and cascade-delete all child records."""
    case = get_onboarding_case(db, case_id)
    db.delete(case)
    db.commit()
