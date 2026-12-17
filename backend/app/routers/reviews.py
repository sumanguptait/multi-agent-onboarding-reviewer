"""Thin FastAPI router for triggering supervisor multi-agent onboarding reviews."""

from uuid import UUID

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.orchestration.supervisor import OnboardingSupervisor
from app.schemas.reviews import (
    AuditEventResponse,
    CaseHistoryResponse,
    HumanDecisionRequest,
    HumanDecisionResponse,
    ReviewDetailResponse,
    ReviewExecutionResponse,
    ReviewSummaryResponse,
    ReviewTraceResponse,
    ReviewTriggerRequest,
)
from app.services import review_service

router = APIRouter(prefix="/onboarding-cases", tags=["onboarding-reviews"])
decisions_router = APIRouter(prefix="/reviews", tags=["review-decisions"])
audit_router = APIRouter(prefix="/audit-events", tags=["audit-history"])


def get_supervisor() -> OnboardingSupervisor:
    """Dependency provider for OnboardingSupervisor (overridable in tests)."""
    return OnboardingSupervisor()


@router.post(
    "/{case_id}/review",
    response_model=ReviewExecutionResponse,
    summary="Execute the supervisor-controlled multi-agent review workflow",
)
def trigger_case_review(
    case_id: UUID,
    payload: ReviewTriggerRequest | None = Body(default=None),
    db: Session = Depends(get_db),
    supervisor: OnboardingSupervisor = Depends(get_supervisor),
) -> ReviewExecutionResponse:
    autonomy_override = payload.autonomy_mode if payload is not None else None
    return supervisor.run_review(
        db,
        case_id,
        autonomy_mode_override=autonomy_override,
    )


@decisions_router.post(
    "/{review_id}/approve",
    response_model=HumanDecisionResponse,
    summary="Record human approval for a review run",
)
def approve_review(
    review_id: UUID,
    payload: HumanDecisionRequest,
    db: Session = Depends(get_db),
) -> HumanDecisionResponse:
    return review_service.approve_review(db, review_id, payload)


@decisions_router.post(
    "/{review_id}/reject",
    response_model=HumanDecisionResponse,
    summary="Record human rejection for a review run",
)
def reject_review(
    review_id: UUID,
    payload: HumanDecisionRequest,
    db: Session = Depends(get_db),
) -> HumanDecisionResponse:
    return review_service.reject_review(db, review_id, payload)


@decisions_router.post(
    "/{review_id}/request-manual-review",
    response_model=HumanDecisionResponse,
    summary="Escalate a review run to manual review",
)
def request_manual_review(
    review_id: UUID,
    payload: HumanDecisionRequest,
    db: Session = Depends(get_db),
) -> HumanDecisionResponse:
    return review_service.request_manual_review(db, review_id, payload)


@decisions_router.get(
    "",
    response_model=list[ReviewSummaryResponse],
    summary="List review runs",
)
def list_reviews(
    case_id: UUID | None = None,
    db: Session = Depends(get_db),
) -> list[ReviewSummaryResponse]:
    return review_service.list_reviews(db, case_id=case_id)


@decisions_router.get(
    "/{review_id}",
    response_model=ReviewDetailResponse,
    summary="Get full review run details and execution trace",
)
def get_review_detail(
    review_id: UUID,
    db: Session = Depends(get_db),
) -> ReviewDetailResponse:
    return review_service.get_review_detail(db, review_id)


@decisions_router.get(
    "/{review_id}/trace",
    response_model=ReviewTraceResponse,
    summary="Get full execution trace and workflow timeline for a review",
)
def get_review_trace(
    review_id: UUID,
    db: Session = Depends(get_db),
) -> ReviewTraceResponse:
    return review_service.get_review_trace(db, review_id)


@decisions_router.get(
    "/{review_id}/audit",
    response_model=list[AuditEventResponse],
    summary="Get audit events for a specific review run",
)
def get_review_audit(
    review_id: UUID,
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    return review_service.get_review_audit(db, review_id)


@router.get(
    "/{case_id}/history",
    response_model=CaseHistoryResponse,
    summary="Get full review and audit history for an onboarding case",
)
def get_case_history(
    case_id: UUID,
    db: Session = Depends(get_db),
) -> CaseHistoryResponse:
    return review_service.get_case_history(db, case_id)


@audit_router.get(
    "",
    response_model=list[AuditEventResponse],
    summary="List audit history events",
)
def list_audit_events(
    case_id: UUID | None = None,
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    return review_service.list_audit_events(db, case_id=case_id)
