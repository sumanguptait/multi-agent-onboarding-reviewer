"""Thin FastAPI router for triggering supervisor multi-agent onboarding reviews."""

from uuid import UUID

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.orchestration.supervisor import OnboardingSupervisor
from app.schemas.reviews import ReviewExecutionResponse, ReviewTriggerRequest

router = APIRouter(prefix="/onboarding-cases", tags=["onboarding-reviews"])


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
