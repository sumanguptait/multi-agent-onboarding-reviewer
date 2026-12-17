"""Workflow states and transition rules for supervisor-controlled onboarding reviews."""

from enum import StrEnum


class WorkflowState(StrEnum):
    """Supported lifecycle states for a supervisor ReviewRun."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REQUIRES_MANUAL_REVIEW = "REQUIRES_MANUAL_REVIEW"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"


TERMINAL_WORKFLOW_STATES: frozenset[WorkflowState] = frozenset(
    {
        WorkflowState.COMPLETED,
        WorkflowState.FAILED,
        WorkflowState.REQUIRES_MANUAL_REVIEW,
        WorkflowState.AWAITING_APPROVAL,
    }
)

_ALLOWED_TRANSITIONS: dict[WorkflowState, frozenset[WorkflowState]] = {
    WorkflowState.PENDING: frozenset({WorkflowState.RUNNING, WorkflowState.FAILED}),
    WorkflowState.RUNNING: frozenset(
        {
            WorkflowState.COMPLETED,
            WorkflowState.FAILED,
            WorkflowState.REQUIRES_MANUAL_REVIEW,
            WorkflowState.AWAITING_APPROVAL,
        }
    ),
    WorkflowState.COMPLETED: frozenset(),
    WorkflowState.FAILED: frozenset(),
    WorkflowState.REQUIRES_MANUAL_REVIEW: frozenset({WorkflowState.COMPLETED}),
    WorkflowState.AWAITING_APPROVAL: frozenset(
        {WorkflowState.COMPLETED, WorkflowState.REQUIRES_MANUAL_REVIEW}
    ),
}


def validate_transition(current: WorkflowState, target: WorkflowState) -> WorkflowState:
    """Ensure a workflow state transition is valid and return the target state."""
    allowed = _ALLOWED_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise ValueError(f"Invalid workflow state transition: {current.value} -> {target.value}")
    return target
