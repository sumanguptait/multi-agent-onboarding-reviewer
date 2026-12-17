"""Custom Python supervisor coordinating the 4 specialised onboarding review agents."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents import (
    AgentExecutionError,
    DocumentCompletenessAgent,
    IdentityConsistencyAgent,
    RecommendationAgent,
    RiskIndicatorAgent,
)
from app.core.exceptions import AppError
from app.models.onboarding import AgentExecution, AuditEvent, OnboardingCase, ReviewRun
from app.orchestration.execution_context import ExecutionContext, TraceEntry
from app.orchestration.workflow_state import WorkflowState
from app.schemas.agents import (
    DocumentCompletenessInput,
    IdentityConsistencyInput,
    RecommendationInput,
    RecommendationOutput,
    RiskIndicatorInput,
)
from app.schemas.onboarding import (
    AddressDetailsSchema,
    AutonomyMode,
    CustomerProfileSchema,
    EmploymentDetailsSchema,
    IdentityDetailsSchema,
    RiskIndicatorSchema,
    SupportingDocumentSchema,
)
from app.schemas.reviews import (
    AgentTraceItem,
    ReviewExecutionResponse,
    ReviewFindingsSummary,
)
from app.services import onboarding_service

logger = logging.getLogger(__name__)

MIN_AUTO_COMPLETE_CONFIDENCE = 0.75

_CASE_LOCKS_GUARD = threading.Lock()
_ACTIVE_CASE_LOCKS: dict[UUID, threading.Lock] = {}


def _acquire_case_lock(case_id: UUID) -> threading.Lock:
    with _CASE_LOCKS_GUARD:
        lock = _ACTIVE_CASE_LOCKS.setdefault(case_id, threading.Lock())
    if not lock.acquire(blocking=False):
        raise AppError(
            message=f"A review workflow is already active for case '{case_id}'",
            code="REVIEW_ALREADY_IN_PROGRESS",
            status_code=status.HTTP_409_CONFLICT,
        )
    return lock


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OnboardingSupervisor:
    """Controls agent execution order, concurrency, validation, retries, and trace persistence."""

    def __init__(
        self,
        *,
        document_agent: DocumentCompletenessAgent | None = None,
        identity_agent: IdentityConsistencyAgent | None = None,
        risk_agent: RiskIndicatorAgent | None = None,
        recommendation_agent: RecommendationAgent | None = None,
    ) -> None:
        self.document_agent = document_agent or DocumentCompletenessAgent()
        self.identity_agent = identity_agent or IdentityConsistencyAgent()
        self.risk_agent = risk_agent or RiskIndicatorAgent()
        self.recommendation_agent = recommendation_agent or RecommendationAgent()

    def run_review(
        self,
        db: Session,
        case_id: UUID,
        *,
        autonomy_mode_override: AutonomyMode | None = None,
        actor_id: str = "supervisor",
    ) -> ReviewExecutionResponse:
        """Execute the full multi-agent onboarding review workflow for a case."""
        case = onboarding_service.get_onboarding_case(db, case_id)
        self._validate_case_ready(case)

        case_lock = _acquire_case_lock(case.id)
        try:
            active_run = db.scalar(
                select(ReviewRun).where(
                    ReviewRun.case_id == case.id,
                    ReviewRun.status.in_(
                        [WorkflowState.PENDING.value, WorkflowState.RUNNING.value]
                    ),
                )
            )
            if active_run is not None:
                raise AppError(
                    message=f"A review workflow is already active for case '{case.id}'",
                    code="REVIEW_ALREADY_IN_PROGRESS",
                    status_code=status.HTTP_409_CONFLICT,
                )

            return self._execute_locked_review(
                db,
                case,
                autonomy_mode_override=autonomy_mode_override,
                actor_id=actor_id,
            )
        finally:
            case_lock.release()

    def _execute_locked_review(
        self,
        db: Session,
        case: OnboardingCase,
        *,
        autonomy_mode_override: AutonomyMode | None,
        actor_id: str,
    ) -> ReviewExecutionResponse:

        effective_autonomy: AutonomyMode = autonomy_mode_override or case.autonomy_mode  # type: ignore[assignment]
        started_at = _utcnow()

        review_run = ReviewRun(
            case_id=case.id,
            autonomy_mode=effective_autonomy,
            status=WorkflowState.PENDING.value,
            requires_human_approval=True,
            started_at=started_at,
        )
        db.add(review_run)
        db.flush()

        ctx = ExecutionContext(
            review_run_id=review_run.id,
            case_id=case.id,
            case_reference=case.case_reference,
            autonomy_mode=effective_autonomy,
            workflow_state=WorkflowState.PENDING,
            started_at=started_at,
        )
        ctx.transition_to(WorkflowState.RUNNING)
        review_run.status = ctx.workflow_state.value
        db.add(
            AuditEvent(
                case_id=case.id,
                review_run_id=review_run.id,
                event_type="REVIEW_STARTED",
                actor_type="SUPERVISOR",
                actor_id=actor_id,
                summary=f"Started supervisor review {review_run.id} for case {case.case_reference}",
                details={"review_run_id": str(review_run.id), "autonomy_mode": effective_autonomy},
            )
        )

        # Build validated inputs for the 3 independent upstream agents
        doc_input = DocumentCompletenessInput(
            case_reference=case.case_reference,
            account_type=case.account_type,
            supporting_documents=[
                SupportingDocumentSchema.model_validate(doc) for doc in case.supporting_documents
            ],
        )
        id_input = IdentityConsistencyInput(
            case_reference=case.case_reference,
            customer_profile=CustomerProfileSchema.model_validate(case.customer_profile),
            identity_details=IdentityDetailsSchema.model_validate(case.identity_details),
            address_details=AddressDetailsSchema.model_validate(case.address_details),
        )
        risk_input = RiskIndicatorInput(
            case_reference=case.case_reference,
            account_type=case.account_type,
            customer_profile=CustomerProfileSchema.model_validate(case.customer_profile),
            employment_details=EmploymentDetailsSchema.model_validate(case.employment_details),
            risk_indicators=[
                RiskIndicatorSchema.model_validate(r) for r in case.risk_indicators
            ],
        )

        # Step 1: Execute the 3 independent upstream agents concurrently
        with ThreadPoolExecutor(max_workers=3) as executor:
            fut_doc = executor.submit(self._execute_step, self.document_agent, doc_input, 1)
            fut_id = executor.submit(self._execute_step, self.identity_agent, id_input, 2)
            fut_risk = executor.submit(self._execute_step, self.risk_agent, risk_input, 3)

            doc_out, doc_trace = fut_doc.result()
            id_out, id_trace = fut_id.result()
            risk_out, risk_trace = fut_risk.result()

        ctx.document_completeness = doc_out
        ctx.identity_consistency = id_out
        ctx.risk_indicator = risk_out
        ctx.add_trace(doc_trace)
        ctx.add_trace(id_trace)
        ctx.add_trace(risk_trace)

        escalation_reason: str | None = None

        # Step 2: Gate RecommendationAgent on validated upstream outputs
        if not ctx.upstream_all_succeeded():
            failed_agents = [
                t.agent_name for t in ctx.trace if t.status == "FAILED"
            ]
            escalation_reason = (
                "Critical upstream findings unavailable; escalated for manual review. "
                f"Failed agents: {', '.join(failed_agents) or 'unknown'}."
            )
            ctx.errors.append(escalation_reason)
            now = _utcnow()
            ctx.add_trace(
                TraceEntry(
                    agent_name=self.recommendation_agent.agent_name,
                    sequence_order=4,
                    status="SKIPPED",
                    attempt_count=0,
                    input_payload={"skipped_reason": escalation_reason},
                    output_payload=None,
                    error_message=escalation_reason,
                    duration_ms=0,
                    started_at=now,
                    completed_at=now,
                )
            )
            ctx.transition_to(WorkflowState.REQUIRES_MANUAL_REVIEW)
            review_run.requires_human_approval = True
            review_run.approval_status = "PENDING_APPROVAL"
            review_run.recommendation = "REFER_FOR_MANUAL_REVIEW"
            review_run.recommendation_explanation = escalation_reason
        else:
            rec_input = RecommendationInput(
                case_reference=case.case_reference,
                autonomy_mode=effective_autonomy,
                document_completeness=ctx.document_completeness,  # type: ignore[arg-type]
                identity_consistency=ctx.identity_consistency,  # type: ignore[arg-type]
                risk_indicator=ctx.risk_indicator,  # type: ignore[arg-type]
            )
            rec_out, rec_trace = self._execute_step(self.recommendation_agent, rec_input, 4)
            ctx.add_trace(rec_trace)

            if rec_out is None:
                escalation_reason = (
                    "RecommendationAgent failed to produce a valid recommendation; "
                    "escalated for manual review."
                )
                ctx.errors.append(escalation_reason)
                ctx.transition_to(WorkflowState.REQUIRES_MANUAL_REVIEW)
                review_run.requires_human_approval = True
                review_run.approval_status = "PENDING_APPROVAL"
                review_run.recommendation = "REFER_FOR_MANUAL_REVIEW"
                review_run.recommendation_explanation = escalation_reason
            else:
                ctx.recommendation = rec_out
                final_state, requires_approval, approval_status, reason = self._resolve_autonomy_outcome(
                    ctx, rec_out
                )
                escalation_reason = reason
                ctx.transition_to(final_state)
                review_run.requires_human_approval = requires_approval
                review_run.approval_status = approval_status
                review_run.recommendation = rec_out.recommendation
                review_run.recommendation_explanation = rec_out.explanation
                review_run.confidence_score = rec_out.confidence

        ctx.completed_at = _utcnow()
        review_run.status = ctx.workflow_state.value
        review_run.completed_at = ctx.completed_at

        # Persist execution trace rows & granular agent audit events
        for entry in sorted(ctx.trace, key=lambda t: t.sequence_order):
            db.add(
                AgentExecution(
                    review_run_id=review_run.id,
                    agent_name=entry.agent_name,
                    sequence_order=entry.sequence_order,
                    status=entry.status,
                    attempt_count=entry.attempt_count,
                    input_payload=entry.input_payload,
                    output_payload=entry.output_payload,
                    error_message=entry.error_message,
                    duration_ms=entry.duration_ms,
                    model_name=entry.model_name,
                    token_usage=entry.token_usage,
                    started_at=entry.started_at,
                    completed_at=entry.completed_at,
                )
            )
            if entry.status == "SUCCESS":
                db.add(
                    AuditEvent(
                        case_id=case.id,
                        review_run_id=review_run.id,
                        event_type="AGENT_EXECUTION_COMPLETED",
                        actor_type="SUPERVISOR",
                        actor_id=entry.agent_name,
                        summary=f"{entry.agent_name} completed in {entry.duration_ms}ms (attempts={entry.attempt_count})",
                        details={
                            "review_run_id": str(review_run.id),
                            "agent_name": entry.agent_name,
                            "model_name": entry.model_name,
                            "attempt_count": entry.attempt_count,
                            "duration_ms": entry.duration_ms,
                        },
                    )
                )
            elif entry.status == "FAILED":
                db.add(
                    AuditEvent(
                        case_id=case.id,
                        review_run_id=review_run.id,
                        event_type="AGENT_FAILURE",
                        actor_type="SUPERVISOR",
                        actor_id=entry.agent_name,
                        summary=f"{entry.agent_name} failed after {entry.attempt_count} attempt(s)",
                        details={
                            "review_run_id": str(review_run.id),
                            "agent_name": entry.agent_name,
                            "attempt_count": entry.attempt_count,
                            "error_message": entry.error_message,
                        },
                    )
                )

        if ctx.recommendation is not None:
            db.add(
                AuditEvent(
                    case_id=case.id,
                    review_run_id=review_run.id,
                    event_type="RECOMMENDATION_GENERATED",
                    actor_type="SUPERVISOR",
                    actor_id=self.recommendation_agent.agent_name,
                    summary=(
                        f"Generated AI recommendation '{ctx.recommendation.recommendation}' "
                        f"(confidence={ctx.recommendation.confidence:.2f})"
                    ),
                    details={
                        "review_run_id": str(review_run.id),
                        "recommendation": ctx.recommendation.recommendation,
                        "confidence": ctx.recommendation.confidence,
                    },
                )
            )

        db.add(
            AuditEvent(
                case_id=case.id,
                review_run_id=review_run.id,
                event_type=f"REVIEW_{ctx.workflow_state.value}",
                actor_type="SUPERVISOR",
                actor_id=actor_id,
                summary=(
                    f"Supervisor review {review_run.id} finished with status "
                    f"{ctx.workflow_state.value} (recommendation={review_run.recommendation})"
                ),
                details={
                    "review_run_id": str(review_run.id),
                    "autonomy_mode": effective_autonomy,
                    "workflow_status": ctx.workflow_state.value,
                    "recommendation": review_run.recommendation,
                    "requires_human_approval": review_run.requires_human_approval,
                },
            )
        )

        db.commit()

        return ReviewExecutionResponse(
            review_id=review_run.id,
            case_id=case.id,
            case_reference=case.case_reference,
            autonomy_mode=effective_autonomy,
            workflow_status=ctx.workflow_state.value,
            approval_status=review_run.approval_status,
            requires_human_approval=review_run.requires_human_approval,
            agent_findings=ReviewFindingsSummary(
                document_completeness=ctx.document_completeness,
                identity_consistency=ctx.identity_consistency,
                risk_indicator=ctx.risk_indicator,
            ),
            execution_trace=[
                AgentTraceItem(
                    agent_name=t.agent_name,
                    sequence_order=t.sequence_order,
                    status=t.status,
                    attempt_count=t.attempt_count,
                    duration_ms=t.duration_ms,
                    error_message=t.error_message,
                    started_at=t.started_at,
                    completed_at=t.completed_at,
                    output_payload=t.output_payload,
                )
                for t in sorted(ctx.trace, key=lambda item: item.sequence_order)
            ],
            final_recommendation=ctx.recommendation,
            escalation_reason=escalation_reason,
            started_at=ctx.started_at,
            completed_at=ctx.completed_at,
        )

    @staticmethod
    def _validate_case_ready(case: OnboardingCase) -> None:
        missing = [
            section
            for section in (
                "customer_profile",
                "identity_details",
                "address_details",
                "employment_details",
            )
            if getattr(case, section) is None
        ]
        if missing:
            raise AppError(
                message=f"Onboarding case is missing required sections: {', '.join(missing)}",
                code="CASE_INCOMPLETE_FOR_REVIEW",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                details={"missing_sections": missing},
            )

    @staticmethod
    def _execute_step(
        agent: Any,
        input_model: BaseModel,
        sequence_order: int,
    ) -> tuple[Any, TraceEntry]:
        step_start = _utcnow()
        perf_start = time.perf_counter()
        input_dict = input_model.model_dump(mode="json")

        try:
            output = agent.run(input_model)
            if output is None:
                raise ValueError(f"{agent.agent_name} returned None")

            duration_ms = int((time.perf_counter() - perf_start) * 1000)
            exec_meta = getattr(output, "execution_metadata", None)
            attempts = exec_meta.attempt_count if exec_meta is not None else 1
            model_name = exec_meta.model_name if exec_meta is not None else getattr(agent.llm_client, "model_name", None)
            token_usage = exec_meta.token_usage if exec_meta is not None else None
            trace = TraceEntry(
                agent_name=agent.agent_name,
                sequence_order=sequence_order,
                status="SUCCESS",
                attempt_count=attempts,
                input_payload=input_dict,
                output_payload=output.model_dump(mode="json"),
                error_message=None,
                duration_ms=duration_ms,
                model_name=model_name,
                token_usage=token_usage,
                started_at=step_start,
                completed_at=_utcnow(),
            )
            return output, trace
        except AgentExecutionError as exc:
            duration_ms = int((time.perf_counter() - perf_start) * 1000)
            logger.warning("Supervisor caught AgentExecutionError in %s: %s", agent.agent_name, exc.last_error)
            trace = TraceEntry(
                agent_name=agent.agent_name,
                sequence_order=sequence_order,
                status="FAILED",
                attempt_count=exc.attempts,
                input_payload=input_dict,
                output_payload=None,
                error_message=exc.last_error,
                duration_ms=duration_ms,
                model_name=getattr(agent.llm_client, "model_name", None),
                token_usage=None,
                started_at=step_start,
                completed_at=_utcnow(),
            )
            return None, trace
        except Exception as exc:  # noqa: BLE001
            duration_ms = int((time.perf_counter() - perf_start) * 1000)
            err = f"{exc.__class__.__name__}: {exc}"
            logger.exception("Supervisor caught unexpected error in %s", agent.agent_name)
            trace = TraceEntry(
                agent_name=agent.agent_name,
                sequence_order=sequence_order,
                status="FAILED",
                attempt_count=1,
                input_payload=input_dict,
                output_payload=None,
                error_message=err,
                duration_ms=duration_ms,
                started_at=step_start,
                completed_at=_utcnow(),
            )
            return None, trace

    @staticmethod
    def _resolve_autonomy_outcome(
        ctx: ExecutionContext,
        rec: RecommendationOutput,
    ) -> tuple[WorkflowState, bool, str, str | None]:
        """Resolve terminal WorkflowState and approval_status based on autonomy mode and findings."""
        if ctx.autonomy_mode == "HUMAN_APPROVAL_REQUIRED":
            return (
                WorkflowState.AWAITING_APPROVAL,
                True,
                "PENDING_APPROVAL",
                "Autonomy mode HUMAN_APPROVAL_REQUIRED requires human sign-off.",
            )

        # HUMAN_REVIEW_ON_EXCEPTION
        doc = ctx.document_completeness
        identity = ctx.identity_consistency
        risk = ctx.risk_indicator

        low_confidence = (
            rec.confidence < MIN_AUTO_COMPLETE_CONFIDENCE
            or (doc is not None and doc.confidence < MIN_AUTO_COMPLETE_CONFIDENCE)
            or (identity is not None and identity.confidence < MIN_AUTO_COMPLETE_CONFIDENCE)
            or (risk is not None and risk.confidence < MIN_AUTO_COMPLETE_CONFIDENCE)
        )
        has_exception = (
            rec.requires_human_review
            or rec.recommendation != "APPROVE"
            or low_confidence
            or (doc is not None and (doc.status != "COMPLETE" or bool(doc.missing_documents) or bool(doc.expired_documents)))
            or (identity is not None and (identity.status != "CONSISTENT" or bool(identity.mismatches)))
            or (risk is not None and (risk.status != "CLEAR" or risk.risk_level != "LOW"))
        )
        if has_exception:
            reason = (
                "Low confidence score flagged under HUMAN_REVIEW_ON_EXCEPTION."
                if low_confidence
                else "Exception or non-APPROVE recommendation flagged under HUMAN_REVIEW_ON_EXCEPTION."
            )
            return (
                WorkflowState.REQUIRES_MANUAL_REVIEW,
                True,
                "PENDING_APPROVAL",
                reason,
            )

        return (WorkflowState.COMPLETED, False, "AUTO_COMPLETED", None)
