"""Service layer for human approval, rejection, and manual review decisions."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.models.onboarding import AuditEvent, OnboardingCase, ReviewRun
from app.orchestration.workflow_state import WorkflowState, validate_transition
from app.schemas.reviews import (
    AgentExecutionDetail,
    AgentTraceItem,
    AuditEventResponse,
    CaseHistoryResponse,
    HumanDecisionRequest,
    HumanDecisionResponse,
    ReviewDetailResponse,
    ReviewSummaryResponse,
    ReviewTraceResponse,
    WorkflowTimelineStep,
)
from app.services import onboarding_service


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
            review_run_id=run.id,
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


def _to_review_summary(run: ReviewRun) -> ReviewSummaryResponse:
    case = run.onboarding_case
    return ReviewSummaryResponse(
        review_id=run.id,
        case_id=run.case_id,
        case_reference=case.case_reference if case else "",
        customer_name=case.customer_profile.full_name if case and case.customer_profile else None,
        autonomy_mode=run.autonomy_mode,
        workflow_status=run.status,
        approval_status=run.approval_status,
        requires_human_approval=run.requires_human_approval,
        recommendation=run.recommendation,
        recommendation_explanation=run.recommendation_explanation,
        confidence_score=run.confidence_score,
        human_decision=run.human_decision,
        human_reviewer=run.human_reviewer,
        human_notes=run.human_notes,
        override_reason=run.override_reason,
        decision_timestamp=run.decision_timestamp,
        started_at=run.started_at,
        completed_at=run.completed_at,
        created_at=run.created_at,
    )


def list_reviews(db: Session, *, case_id: UUID | None = None) -> list[ReviewSummaryResponse]:
    """List review runs ordered by newest first, optionally filtered by case_id."""
    stmt = (
        select(ReviewRun)
        .options(
            selectinload(ReviewRun.onboarding_case).selectinload(OnboardingCase.customer_profile)
        )
        .order_by(ReviewRun.created_at.desc())
    )
    if case_id is not None:
        stmt = stmt.where(ReviewRun.case_id == case_id)
    runs = db.scalars(stmt).all()
    return [_to_review_summary(run) for run in runs]


def get_review_detail(db: Session, review_id: UUID) -> ReviewDetailResponse:
    """Retrieve a single review run with its persisted agent execution trace."""
    stmt = (
        select(ReviewRun)
        .options(
            selectinload(ReviewRun.onboarding_case).selectinload(OnboardingCase.customer_profile),
            selectinload(ReviewRun.agent_executions),
        )
        .where(ReviewRun.id == review_id)
    )
    run = db.scalar(stmt)
    if run is None:
        raise AppError(
            message=f"Review run '{review_id}' not found",
            code="REVIEW_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    summary = _to_review_summary(run)
    trace = [
        AgentTraceItem(
            agent_name=ex.agent_name,
            sequence_order=ex.sequence_order,
            status=ex.status,
            attempt_count=ex.attempt_count,
            duration_ms=ex.duration_ms or 0,
            error_message=ex.error_message,
            started_at=ex.started_at or run.created_at,
            completed_at=ex.completed_at or run.created_at,
            output_payload=ex.output_payload,
        )
        for ex in sorted(run.agent_executions, key=lambda item: item.sequence_order)
    ]
    return ReviewDetailResponse(**summary.model_dump(), execution_trace=trace)


def list_audit_events(
    db: Session, *, case_id: UUID | None = None
) -> list[AuditEventResponse]:
    """List audit events ordered by newest first, optionally filtered by case_id."""
    stmt = (
        select(AuditEvent)
        .options(selectinload(AuditEvent.onboarding_case))
        .order_by(AuditEvent.created_at.desc())
    )
    if case_id is not None:
        stmt = stmt.where(AuditEvent.case_id == case_id)
    events = db.scalars(stmt).all()
    return [
        AuditEventResponse(
            id=ev.id,
            case_id=ev.case_id,
            review_run_id=ev.review_run_id,
            case_reference=ev.onboarding_case.case_reference if ev.onboarding_case else None,
            event_type=ev.event_type,
            actor_type=ev.actor_type,
            actor_id=ev.actor_id,
            summary=ev.summary,
            details=ev.details,
            created_at=ev.created_at,
        )
        for ev in events
    ]


def _build_workflow_timeline(run: ReviewRun) -> list[WorkflowTimelineStep]:
    timeline: list[WorkflowTimelineStep] = [
        WorkflowTimelineStep(
            label="Review Started",
            status="COMPLETED",
            timestamp=run.started_at or run.created_at,
            details=f"Autonomy mode: {run.autonomy_mode}",
        )
    ]

    friendly_names = {
        "DocumentCompletenessAgent": "Document Agent",
        "IdentityConsistencyAgent": "Identity Agent",
        "RiskIndicatorAgent": "Risk Agent",
        "RecommendationAgent": "Recommendation Agent",
    }

    for ex in sorted(run.agent_executions, key=lambda item: item.sequence_order):
        short = friendly_names.get(ex.agent_name, ex.agent_name)
        if ex.agent_name == "RecommendationAgent":
            label = (
                "Recommendation Generated"
                if ex.status == "SUCCESS"
                else f"Recommendation {ex.status.title()}"
            )
        else:
            verb = "Completed" if ex.status == "SUCCESS" else ex.status.title()
            label = f"{short} {verb}"
        timeline.append(
            WorkflowTimelineStep(
                label=label,
                status=ex.status,
                timestamp=ex.completed_at,
                details=ex.error_message or f"Duration: {ex.duration_ms or 0} ms",
            )
        )

    if run.status in {"AWAITING_APPROVAL", "REQUIRES_MANUAL_REVIEW"}:
        timeline.append(
            WorkflowTimelineStep(
                label=(
                    "Human Approval Pending"
                    if run.status == "AWAITING_APPROVAL"
                    else "Manual Review Required"
                ),
                status="PENDING",
                timestamp=run.completed_at,
                details=f"Approval status: {run.approval_status}",
            )
        )
    elif run.human_decision:
        timeline.append(
            WorkflowTimelineStep(
                label=f"Human Decision: {run.human_decision}",
                status="COMPLETED",
                timestamp=run.decision_timestamp,
                details=f"Reviewer: {run.human_reviewer}",
            )
        )

    if run.status == "COMPLETED":
        timeline.append(
            WorkflowTimelineStep(
                label="Review Completed",
                status="COMPLETED",
                timestamp=run.decision_timestamp or run.completed_at,
                details=f"Final approval status: {run.approval_status}",
            )
        )

    return timeline


def get_review_trace(db: Session, review_id: UUID) -> ReviewTraceResponse:
    """Return full execution trace and workflow timeline for a review run."""
    stmt = (
        select(ReviewRun)
        .options(
            selectinload(ReviewRun.onboarding_case),
            selectinload(ReviewRun.agent_executions),
        )
        .where(ReviewRun.id == review_id)
    )
    run = db.scalar(stmt)
    if run is None:
        raise AppError(
            message=f"Review run '{review_id}' not found",
            code="REVIEW_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    executions = [
        AgentExecutionDetail(
            execution_id=ex.id,
            agent_name=ex.agent_name,
            sequence_order=ex.sequence_order,
            status=ex.status,
            attempt_count=ex.attempt_count,
            retry_count=max(0, ex.attempt_count - 1),
            duration_ms=ex.duration_ms or 0,
            model_name=ex.model_name,
            token_usage=ex.token_usage,
            started_at=ex.started_at,
            completed_at=ex.completed_at,
            input_reference=ex.input_payload,
            output_payload=ex.output_payload,
            error_message=ex.error_message,
        )
        for ex in sorted(run.agent_executions, key=lambda item: item.sequence_order)
    ]

    return ReviewTraceResponse(
        review_id=run.id,
        case_id=run.case_id,
        case_reference=run.onboarding_case.case_reference if run.onboarding_case else "",
        autonomy_mode=run.autonomy_mode,
        workflow_status=run.status,
        approval_status=run.approval_status,
        recommendation=run.recommendation,
        recommendation_explanation=run.recommendation_explanation,
        confidence_score=run.confidence_score,
        human_decision=run.human_decision,
        human_reviewer=run.human_reviewer,
        human_notes=run.human_notes,
        override_reason=run.override_reason,
        decision_timestamp=run.decision_timestamp,
        started_at=run.started_at,
        completed_at=run.completed_at,
        timeline=_build_workflow_timeline(run),
        executions=executions,
    )


def get_review_audit(db: Session, review_id: UUID) -> list[AuditEventResponse]:
    """Return audit events associated with a specific review run."""
    _get_review_run(db, review_id)
    stmt = (
        select(AuditEvent)
        .options(selectinload(AuditEvent.onboarding_case))
        .where(AuditEvent.review_run_id == review_id)
        .order_by(AuditEvent.created_at.asc())
    )
    events = db.scalars(stmt).all()
    return [
        AuditEventResponse(
            id=ev.id,
            case_id=ev.case_id,
            review_run_id=ev.review_run_id,
            case_reference=ev.onboarding_case.case_reference if ev.onboarding_case else None,
            event_type=ev.event_type,
            actor_type=ev.actor_type,
            actor_id=ev.actor_id,
            summary=ev.summary,
            details=ev.details,
            created_at=ev.created_at,
        )
        for ev in events
    ]


def get_case_history(db: Session, case_id: UUID) -> CaseHistoryResponse:
    """Return all review runs and audit events for an onboarding case."""
    case = onboarding_service.get_onboarding_case(db, case_id)
    return CaseHistoryResponse(
        case_id=case.id,
        case_reference=case.case_reference,
        reviews=list_reviews(db, case_id=case.id),
        audit_events=list_audit_events(db, case_id=case.id),
    )
