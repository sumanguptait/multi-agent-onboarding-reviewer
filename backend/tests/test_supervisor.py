"""Tests for custom Python supervisor orchestration, concurrency, retries, and failure handling."""

import json
import time
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.agents import (
    DocumentCompletenessAgent,
    GeminiStructuredClient,
    IdentityConsistencyAgent,
    RecommendationAgent,
    RiskIndicatorAgent,
)
from app.core.database import Base, get_db
from app.main import create_app
from app.models import AgentExecution, AuditEvent, OnboardingCase, ReviewRun
from app.orchestration.supervisor import OnboardingSupervisor
from app.orchestration.workflow_state import WorkflowState, validate_transition
from app.routers.reviews import get_supervisor

SAMPLE_CASES_DIR = Path(__file__).resolve().parents[2] / "database" / "sample_cases"


def _load_sample(filename: str) -> dict:
    return json.loads((SAMPLE_CASES_DIR / filename).read_text(encoding="utf-8"))


@pytest.fixture()
def db_session(tmp_path: Path):
    db_file = tmp_path / "test_supervisor.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _build_mock_supervisor(
    *,
    doc_caller=None,
    id_caller=None,
    risk_caller=None,
    rec_caller=None,
    max_retries: int = 1,
) -> OnboardingSupervisor:
    default_doc = lambda _s, _u, _sc: json.dumps(  # noqa: E731
        {
            "status": "COMPLETE",
            "missing_documents": [],
            "expired_documents": [],
            "findings": ["All mandatory documents present."],
            "confidence": 0.97,
        }
    )
    default_id = lambda _s, _u, _sc: json.dumps(  # noqa: E731
        {
            "status": "CONSISTENT",
            "consistency_score": 0.99,
            "mismatches": [],
            "findings": ["Identity fields match profile."],
            "confidence": 0.98,
        }
    )
    default_risk = lambda _s, _u, _sc: json.dumps(  # noqa: E731
        {
            "status": "CLEAR",
            "risk_level": "LOW",
            "risk_factors": [],
            "findings": ["No elevated risk indicators."],
            "confidence": 0.96,
        }
    )
    default_rec = lambda _s, _u, _sc: json.dumps(  # noqa: E731
        {
            "recommendation": "APPROVE",
            "explanation": "All checks passed cleanly.",
            "supporting_findings": ["Documents complete", "Identity consistent", "Risk clear"],
            "confidence": 0.97,
            "requires_human_review": False,
        }
    )

    return OnboardingSupervisor(
        document_agent=DocumentCompletenessAgent(
            llm_client=GeminiStructuredClient(raw_caller=doc_caller or default_doc),
            max_retries=max_retries,
        ),
        identity_agent=IdentityConsistencyAgent(
            llm_client=GeminiStructuredClient(raw_caller=id_caller or default_id),
            max_retries=max_retries,
        ),
        risk_agent=RiskIndicatorAgent(
            llm_client=GeminiStructuredClient(raw_caller=risk_caller or default_risk),
            max_retries=max_retries,
        ),
        recommendation_agent=RecommendationAgent(
            llm_client=GeminiStructuredClient(raw_caller=rec_caller or default_rec),
            max_retries=max_retries,
        ),
    )


def _make_client(db_session: Session, supervisor: OnboardingSupervisor) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: (yield db_session)
    app.dependency_overrides[get_supervisor] = lambda: supervisor
    return TestClient(app)


def test_workflow_state_transitions() -> None:
    assert validate_transition(WorkflowState.PENDING, WorkflowState.RUNNING) == WorkflowState.RUNNING
    assert validate_transition(WorkflowState.RUNNING, WorkflowState.AWAITING_APPROVAL) == WorkflowState.AWAITING_APPROVAL
    with pytest.raises(ValueError, match="Invalid workflow state transition"):
        validate_transition(WorkflowState.COMPLETED, WorkflowState.RUNNING)


def test_supervisor_review_clean_case_human_approval_required(db_session: Session) -> None:
    supervisor = _build_mock_supervisor()
    client = _make_client(db_session, supervisor)

    case_resp = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json"))
    assert case_resp.status_code == 201
    case_id = case_resp.json()["id"]

    review_resp = client.post(f"/api/onboarding-cases/{case_id}/review")
    assert review_resp.status_code == 200
    body = review_resp.json()

    assert body["workflow_status"] == "AWAITING_APPROVAL"
    assert body["requires_human_approval"] is True
    assert body["final_recommendation"]["recommendation"] == "APPROVE"
    assert len(body["execution_trace"]) == 4
    assert [t["sequence_order"] for t in body["execution_trace"]] == [1, 2, 3, 4]
    assert all(t["status"] == "SUCCESS" for t in body["execution_trace"])

    # Verify DB persistence & that case status itself was NOT auto-approved
    case = db_session.get(OnboardingCase, UUID(case_id))
    assert case is not None
    assert case.status == "READY_FOR_REVIEW"
    assert db_session.query(ReviewRun).count() == 1
    assert db_session.query(AgentExecution).count() == 4
    assert db_session.query(AuditEvent).filter_by(event_type="REVIEW_AWAITING_APPROVAL").count() == 1


def test_supervisor_review_clean_case_on_exception_completes(db_session: Session) -> None:
    supervisor = _build_mock_supervisor()
    client = _make_client(db_session, supervisor)

    case_resp = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json"))
    case_id = case_resp.json()["id"]

    review_resp = client.post(
        f"/api/onboarding-cases/{case_id}/review",
        json={"autonomy_mode": "HUMAN_REVIEW_ON_EXCEPTION"},
    )
    assert review_resp.status_code == 200
    body = review_resp.json()
    assert body["workflow_status"] == "COMPLETED"
    assert body["requires_human_approval"] is False
    assert body["final_recommendation"]["recommendation"] == "APPROVE"


def test_supervisor_upstream_agents_run_concurrently_before_recommendation(db_session: Session) -> None:
    order_log: list[str] = []

    def slow_doc(_s, _u, _sc) -> str:
        time.sleep(0.15)
        order_log.append("doc")
        return json.dumps(
            {
                "status": "COMPLETE",
                "missing_documents": [],
                "expired_documents": [],
                "findings": ["OK"],
                "confidence": 0.95,
            }
        )

    def slow_id(_s, _u, _sc) -> str:
        time.sleep(0.15)
        order_log.append("id")
        return json.dumps(
            {
                "status": "CONSISTENT",
                "consistency_score": 1.0,
                "mismatches": [],
                "findings": ["OK"],
                "confidence": 0.95,
            }
        )

    def slow_risk(_s, _u, _sc) -> str:
        time.sleep(0.15)
        order_log.append("risk")
        return json.dumps(
            {
                "status": "CLEAR",
                "risk_level": "LOW",
                "risk_factors": [],
                "findings": ["OK"],
                "confidence": 0.95,
            }
        )

    def rec(_s, _u, _sc) -> str:
        order_log.append("rec")
        return json.dumps(
            {
                "recommendation": "APPROVE",
                "explanation": "OK",
                "supporting_findings": ["OK"],
                "confidence": 0.95,
                "requires_human_review": False,
            }
        )

    supervisor = _build_mock_supervisor(
        doc_caller=slow_doc,
        id_caller=slow_id,
        risk_caller=slow_risk,
        rec_caller=rec,
    )
    client = _make_client(db_session, supervisor)
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]

    t0 = time.perf_counter()
    resp = client.post(f"/api/onboarding-cases/{case_id}/review")
    elapsed = time.perf_counter() - t0

    assert resp.status_code == 200
    # 3 x 0.15s sequentially would be >= 0.45s; concurrently should be well under 0.40s
    assert elapsed < 0.40
    # RecommendationAgent must execute strictly after all 3 upstream agents
    assert order_log[-1] == "rec"
    assert set(order_log[:3]) == {"doc", "id", "risk"}


def test_supervisor_escalates_when_upstream_agent_fails_after_retries(db_session: Session) -> None:
    def failing_id(_s, _u, _sc) -> str:
        raise RuntimeError("Gemini upstream unavailable")

    rec_called = {"flag": False}

    def should_not_run_rec(_s, _u, _sc) -> str:
        rec_called["flag"] = True
        return "{}"

    supervisor = _build_mock_supervisor(id_caller=failing_id, rec_caller=should_not_run_rec, max_retries=1)
    client = _make_client(db_session, supervisor)
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]

    resp = client.post(f"/api/onboarding-cases/{case_id}/review")
    assert resp.status_code == 200
    body = resp.json()

    assert rec_called["flag"] is False
    assert body["workflow_status"] == "REQUIRES_MANUAL_REVIEW"
    assert body["requires_human_approval"] is True
    assert body["final_recommendation"] is None
    assert "IdentityConsistencyAgent" in body["escalation_reason"]

    trace_by_name = {t["agent_name"]: t for t in body["execution_trace"]}
    assert trace_by_name["IdentityConsistencyAgent"]["status"] == "FAILED"
    assert trace_by_name["IdentityConsistencyAgent"]["attempt_count"] == 2
    assert trace_by_name["RecommendationAgent"]["status"] == "SKIPPED"


def test_supervisor_does_not_retry_valid_business_mismatch(db_session: Session) -> None:
    id_calls = {"count": 0}

    def mismatch_id(_s, _u, _sc) -> str:
        id_calls["count"] += 1
        return json.dumps(
            {
                "status": "MISMATCH",
                "consistency_score": 0.4,
                "mismatches": ["DOB mismatch"],
                "findings": ["DOB mismatch detected."],
                "confidence": 0.92,
            }
        )

    def refer_rec(_s, _u, _sc) -> str:
        return json.dumps(
            {
                "recommendation": "REFER_FOR_MANUAL_REVIEW",
                "explanation": "Identity mismatch requires manual review.",
                "supporting_findings": ["DOB mismatch"],
                "confidence": 0.94,
                "requires_human_review": True,
            }
        )

    supervisor = _build_mock_supervisor(id_caller=mismatch_id, rec_caller=refer_rec, max_retries=2)
    client = _make_client(db_session, supervisor)
    case_id = client.post(
        "/api/onboarding-cases",
        json=_load_sample("case_03_identity_mismatch_high_risk.json"),
    ).json()["id"]

    resp = client.post(
        f"/api/onboarding-cases/{case_id}/review",
        json={"autonomy_mode": "HUMAN_REVIEW_ON_EXCEPTION"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert id_calls["count"] == 1
    assert body["workflow_status"] == "REQUIRES_MANUAL_REVIEW"
    assert body["final_recommendation"]["recommendation"] == "REFER_FOR_MANUAL_REVIEW"


def test_review_nonexistent_case_returns_404(db_session: Session) -> None:
    supervisor = _build_mock_supervisor()
    client = _make_client(db_session, supervisor)

    resp = client.post(f"/api/onboarding-cases/{uuid4()}/review")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CASE_NOT_FOUND"
