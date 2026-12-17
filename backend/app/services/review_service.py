"""Service layer for human approval, rejection, and manual review decisions."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.onboarding import AuditEvent, ReviewRun
from app.orchestration.workflow_state import WorkflowState, validate_transition
from app.schemas.reviews import HumanDecisionRequest, HumanDecisionResponse


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_review_run(db: Session, review_id: UUID) -> ReviewRun:
    run = db.scalar(select(ReviewRun).where(ReviewRun.id == review_id))
    if run is None:
        raise AppError(
            message=f"Review run '{review_id}' not found",
            code="REVIEW_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return run


def _ensure_not_finalized(run: ReviewRun) -> None:
    if run.approval_status in {"APPROVED", "REJECTED"} or run.status == WorkflowState.COMPLETED.value:
        raise AppError(
            message=f"Review run '{run.id}' has already been finalized ({run.approval_status})",
            code="REVIEW_ALREADY_FINALIZED",
            status_code=status.HTTP_409_CONFLICT,
        )


def _apply_human_decision(
    db: Session,
    *,
    review_id: UUID,
    payload: HumanDecisionRequest,
    human_decision: str,
    approval_status: str,
    target_workflow_state: WorkflowState,
    requires_human_approval: bool,
    event_type: str,
) -> HumanDecisionResponse:
    run = _get_review_run(db, review_id)
    _ensure_not_finalized(run)

    current_state = WorkflowState(run.status)
    if current_state != target_workflow_state:
        validate_transition(current_state, target_workflow_state)

    now = _utcnow()
    run.human_decision = human_decision
    run.approval_status = approval_status
    run.human_reviewer = payload.reviewer
    run.human_notes = payload.notes
    run.override_reason = payload.override_reason
    run.decision_timestamp = now
    run.status = target_workflow_state.value
    run.requires_human_approval = requires_human_approval
    if target_workflow_state == WorkflowState.COMPLETED and run.completed_at is None:
        run.completed_at = now

    db.add(
        AuditEvent(
            case_id=run.case_id,
            event_type=event_type,
            actor_type="HUMAN",
            actor_id=payload.reviewer,
            summary=(
                f"Reviewer '{payload.reviewer}' recorded decision '{human_decision}' "
                f"on review {run.id} (AI recommendation: {run.recommendation})"
            ),
            details={
                "review_run_id": str(run.id),
                "autonomy_mode": run.autonomy_mode,
                "ai_recommendation": run.recommendation,
                "human_decision": human_decision,
                "approval_status": approval_status,
                "override_reason": payload.override_reason,
                "decision_timestamp": now.isoformat(),
            },
        )
    )

    db.commit()
    db.refresh(run)

    return HumanDecisionResponse(
        review_id=run.id,
        case_id=run.case_id,
        autonomy_mode=run.autonomy_mode,
        workflow_status=run.status,
        ai_recommendation=run.recommendation,
        ai_confidence_score=run.confidence_score,
        human_decision=run.human_decision,
        approval_status=run.approval_status,
        human_reviewer=run.human_reviewer,
        human_notes=run.human_notes,
        override_reason=run.override_reason,
        decision_timestamp=run.decision_timestamp,
    )


def approve_review(
    db: Session, review_id: UUID, payload: HumanDecisionRequest
) -> HumanDecisionResponse:
    """Record human approval for a review run (never executes real banking actions)."""
    return _apply_human_decision(
        db,
        review_id=review_id,
        payload=payload,
        human_decision="APPROVED",
        approval_status="APPROVED",
        target_workflow_state=WorkflowState.COMPLETED,
        requires_human_approval=False,
        event_type="HUMAN_APPROVED",
    )


def reject_review(
    db: Session, review_id: UUID, payload: HumanDecisionRequest
) -> HumanDecisionResponse:
    """Record human rejection for a review run."""
    return _apply_human_decision(
        db,
        review_id=review_id,
        payload=payload,
        human_decision="REJECTED",
        approval_status="REJECTED",
        target_workflow_state=WorkflowState.COMPLETED,
        requires_human_approval=False,
        event_type="HUMAN_REJECTED",
    )


def request_manual_review(
    db: Session, review_id: UUID, payload: HumanDecisionRequest
) -> HumanDecisionResponse:
    """Route a review run to manual review."""
    return _apply_human_decision(
        db,
        review_id=review_id,
        payload=payload,
        human_decision="MANUAL_REVIEW_REQUESTED",
        approval_status="MANUAL_REVIEW_REQUESTED",
        target_workflow_state=WorkflowState.REQUIRES_MANUAL_REVIEW,
        requires_human_approval=True,
        event_type="HUMAN_REQUESTED_MANUAL_REVIEW",
    )
