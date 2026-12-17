"""Tests for execution trace, workflow timeline, audit history, and security redaction."""

import json
from pathlib import Path
from unittest.mock import MagicMock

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
from app.orchestration.supervisor import OnboardingSupervisor
from app.routers.reviews import get_supervisor

SAMPLE_CASES_DIR = Path(__file__).resolve().parents[2] / "database" / "sample_cases"


def _load_sample(filename: str) -> dict:
    return json.loads((SAMPLE_CASES_DIR / filename).read_text(encoding="utf-8"))


@pytest.fixture()
def db_session(tmp_path: Path):
    db_file = tmp_path / "test_trace_audit.db"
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


def _build_supervisor(*, fail_risk: bool = False) -> OnboardingSupervisor:
    def _client(payload: dict) -> GeminiStructuredClient:
        c = GeminiStructuredClient(
            api_key="super-secret-gemini-key-should-never-leak",
            model_name="gemini-2.5-flash",
        )
        mock_sdk = MagicMock()
        mock_resp = MagicMock()
        mock_resp.text = json.dumps(payload)
        mock_resp.usage_metadata = MagicMock(
            prompt_token_count=120,
            candidates_token_count=45,
            total_token_count=165,
        )
        mock_sdk.models.generate_content.return_value = mock_resp
        c._client = mock_sdk
        return c

    risk_client = (
        GeminiStructuredClient(
            api_key="super-secret-gemini-key-should-never-leak",
            raw_caller=lambda _s, _u, _sc: (_ for _ in ()).throw(RuntimeError("Risk agent down")),
        )
        if fail_risk
        else _client(
            {
                "status": "CLEAR",
                "risk_level": "LOW",
                "risk_factors": [],
                "findings": ["No risk flags."],
                "confidence": 0.95,
            }
        )
    )

    return OnboardingSupervisor(
        document_agent=DocumentCompletenessAgent(
            llm_client=_client(
                {
                    "status": "COMPLETE",
                    "missing_documents": [],
                    "expired_documents": [],
                    "findings": ["Docs complete."],
                    "confidence": 0.96,
                }
            )
        ),
        identity_agent=IdentityConsistencyAgent(
            llm_client=_client(
                {
                    "status": "CONSISTENT",
                    "consistency_score": 0.99,
                    "mismatches": [],
                    "findings": ["Identity consistent."],
                    "confidence": 0.98,
                }
            )
        ),
        risk_agent=RiskIndicatorAgent(llm_client=risk_client, max_retries=1),
        recommendation_agent=RecommendationAgent(
            llm_client=_client(
                {
                    "recommendation": "APPROVE",
                    "explanation": "All checks passed.",
                    "supporting_findings": ["Clean case"],
                    "confidence": 0.97,
                    "requires_human_review": False,
                }
            )
        ),
    )


def _client(db_session: Session, supervisor: OnboardingSupervisor) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: (yield db_session)
    app.dependency_overrides[get_supervisor] = lambda: supervisor
    return TestClient(app)


def test_review_trace_timeline_token_usage_and_audit_events(db_session: Session) -> None:
    client = _client(db_session, _build_supervisor())
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]

    # Update case to also generate CASE_UPDATED audit event
    client.put(f"/api/onboarding-cases/{case_id}", json={"notes": "Ready for trace test"})

    review_id = client.post(f"/api/onboarding-cases/{case_id}/review").json()["review_id"]
    client.post(
        f"/api/reviews/{review_id}/approve",
        json={"reviewer": "auditor.one", "notes": "Approved after trace inspection."},
    )

    trace_resp = client.get(f"/api/reviews/{review_id}/trace")
    assert trace_resp.status_code == 200
    trace = trace_resp.json()

    # Security: API key must never appear in trace output
    assert "super-secret-gemini-key-should-never-leak" not in trace_resp.text

    # Timeline milestones
    labels = [step["label"] for step in trace["timeline"]]
    assert labels[0] == "Review Started"
    assert "Document Agent Completed" in labels
    assert "Identity Agent Completed" in labels
    assert "Risk Agent Completed" in labels
    assert "Recommendation Generated" in labels
    assert "Human Decision: APPROVED" in labels
    assert labels[-1] == "Review Completed"

    # Execution telemetry
    assert len(trace["executions"]) == 4
    for ex in trace["executions"]:
        assert ex["execution_id"] is not None
        assert ex["model_name"] == "gemini-2.5-flash"
        assert ex["token_usage"] == {
            "prompt_tokens": 120,
            "candidates_tokens": 45,
            "total_tokens": 165,
        }
        assert ex["retry_count"] == 0

    # Review audit events
    audit_resp = client.get(f"/api/reviews/{review_id}/audit")
    assert audit_resp.status_code == 200
    assert "super-secret-gemini-key-should-never-leak" not in audit_resp.text
    event_types = [ev["event_type"] for ev in audit_resp.json()]
    assert "REVIEW_STARTED" in event_types
    assert event_types.count("AGENT_EXECUTION_COMPLETED") == 4
    assert "RECOMMENDATION_GENERATED" in event_types
    assert "HUMAN_APPROVED" in event_types

    # Case history
    history_resp = client.get(f"/api/onboarding-cases/{case_id}/history")
    assert history_resp.status_code == 200
    history = history_resp.json()
    assert len(history["reviews"]) == 1
    case_event_types = [ev["event_type"] for ev in history["audit_events"]]
    assert "CASE_CREATED" in case_event_types
    assert "CASE_UPDATED" in case_event_types


def test_agent_failure_audit_event_and_retry_count(db_session: Session) -> None:
    client = _client(db_session, _build_supervisor(fail_risk=True))
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]
    review_id = client.post(f"/api/onboarding-cases/{case_id}/review").json()["review_id"]

    trace = client.get(f"/api/reviews/{review_id}/trace").json()
    risk_exec = next(ex for ex in trace["executions"] if ex["agent_name"] == "RiskIndicatorAgent")
    assert risk_exec["status"] == "FAILED"
    assert risk_exec["retry_count"] == 1
    assert "Risk agent down" in risk_exec["error_message"]

    audit_events = client.get(f"/api/reviews/{review_id}/audit").json()
    event_types = [ev["event_type"] for ev in audit_events]
    assert "AGENT_FAILURE" in event_types
