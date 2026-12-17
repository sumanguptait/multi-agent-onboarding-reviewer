"""Tests for autonomy modes (HUMAN_APPROVAL_REQUIRED, HUMAN_REVIEW_ON_EXCEPTION) and human decisions."""

import json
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
from app.models import AuditEvent, ReviewRun
from app.orchestration.supervisor import OnboardingSupervisor
from app.routers.reviews import get_supervisor

SAMPLE_CASES_DIR = Path(__file__).resolve().parents[2] / "database" / "sample_cases"


def _load_sample(filename: str) -> dict:
    return json.loads((SAMPLE_CASES_DIR / filename).read_text(encoding="utf-8"))


@pytest.fixture()
def db_session(tmp_path: Path):
    db_file = tmp_path / "test_autonomy.db"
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


def _supervisor_with_outputs(
    *,
    doc_payload: dict | None = None,
    id_payload: dict | None = None,
    risk_payload: dict | None = None,
    rec_payload: dict | None = None,
) -> OnboardingSupervisor:
    doc = doc_payload or {
        "status": "COMPLETE",
        "missing_documents": [],
        "expired_documents": [],
        "findings": ["All documents present."],
        "confidence": 0.95,
    }
    identity = id_payload or {
        "status": "CONSISTENT",
        "consistency_score": 0.98,
        "mismatches": [],
        "findings": ["Identity consistent."],
        "confidence": 0.96,
    }
    risk = risk_payload or {
        "status": "CLEAR",
        "risk_level": "LOW",
        "risk_factors": [],
        "findings": ["No risk flags."],
        "confidence": 0.94,
    }
    rec = rec_payload or {
        "recommendation": "APPROVE",
        "explanation": "Clean synthetic onboarding case.",
        "supporting_findings": ["All checks passed."],
        "confidence": 0.95,
        "requires_human_review": False,
    }
    return OnboardingSupervisor(
        document_agent=DocumentCompletenessAgent(
            llm_client=GeminiStructuredClient(raw_caller=lambda _s, _u, _sc: json.dumps(doc))
        ),
        identity_agent=IdentityConsistencyAgent(
            llm_client=GeminiStructuredClient(raw_caller=lambda _s, _u, _sc: json.dumps(identity))
        ),
        risk_agent=RiskIndicatorAgent(
            llm_client=GeminiStructuredClient(raw_caller=lambda _s, _u, _sc: json.dumps(risk))
        ),
        recommendation_agent=RecommendationAgent(
            llm_client=GeminiStructuredClient(raw_caller=lambda _s, _u, _sc: json.dumps(rec))
        ),
    )


def _client(db_session: Session, supervisor: OnboardingSupervisor) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: (yield db_session)
    app.dependency_overrides[get_supervisor] = lambda: supervisor
    return TestClient(app)


def test_mode1_human_approval_required_and_approve(db_session: Session) -> None:
    client = _client(db_session, _supervisor_with_outputs())
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]

    rev = client.post(f"/api/onboarding-cases/{case_id}/review").json()
    review_id = rev["review_id"]
    assert rev["autonomy_mode"] == "HUMAN_APPROVAL_REQUIRED"
    assert rev["workflow_status"] == "AWAITING_APPROVAL"
    assert rev["approval_status"] == "PENDING_APPROVAL"

    approve_resp = client.post(
        f"/api/reviews/{review_id}/approve",
        json={
            "reviewer": "alice.compliance",
            "notes": "Verified synthetic documents manually.",
        },
    )
    assert approve_resp.status_code == 200
    body = approve_resp.json()
    assert body["workflow_status"] == "COMPLETED"
    assert body["ai_recommendation"] == "APPROVE"
    assert body["human_decision"] == "APPROVED"
    assert body["approval_status"] == "APPROVED"
    assert body["human_reviewer"] == "alice.compliance"
    assert body["decision_timestamp"] is not None

    # Audit event recorded
    audit = db_session.query(AuditEvent).filter_by(event_type="HUMAN_APPROVED").one()
    assert audit.actor_id == "alice.compliance"

    # Cannot finalize twice
    dup = client.post(
        f"/api/reviews/{review_id}/reject",
        json={"reviewer": "bob.compliance"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "REVIEW_ALREADY_FINALIZED"


def test_mode1_human_reject_with_override_reason(db_session: Session) -> None:
    client = _client(db_session, _supervisor_with_outputs())
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]
    review_id = client.post(f"/api/onboarding-cases/{case_id}/review").json()["review_id"]

    reject_resp = client.post(
        f"/api/reviews/{review_id}/reject",
        json={
            "reviewer": "bob.compliance",
            "notes": "Rejecting synthetic case during QA.",
            "override_reason": "Policy hold on synthetic test batch.",
        },
    )
    assert reject_resp.status_code == 200
    body = reject_resp.json()
    assert body["ai_recommendation"] == "APPROVE"
    assert body["human_decision"] == "REJECTED"
    assert body["approval_status"] == "REJECTED"
    assert body["override_reason"] == "Policy hold on synthetic test batch."

    run = db_session.get(ReviewRun, UUID(review_id))
    assert run is not None
    assert run.recommendation == "APPROVE"
    assert run.human_decision == "REJECTED"


def test_request_manual_review_then_approve(db_session: Session) -> None:
    client = _client(db_session, _supervisor_with_outputs())
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]
    review_id = client.post(f"/api/onboarding-cases/{case_id}/review").json()["review_id"]

    manual_resp = client.post(
        f"/api/reviews/{review_id}/request-manual-review",
        json={
            "reviewer": "carol.analyst",
            "notes": "Need senior sign-off.",
        },
    )
    assert manual_resp.status_code == 200
    assert manual_resp.json()["workflow_status"] == "REQUIRES_MANUAL_REVIEW"
    assert manual_resp.json()["approval_status"] == "MANUAL_REVIEW_REQUESTED"

    # Senior reviewer can subsequently approve
    final_resp = client.post(
        f"/api/reviews/{review_id}/approve",
        json={"reviewer": "dave.senior", "notes": "Senior sign-off complete."},
    )
    assert final_resp.status_code == 200
    assert final_resp.json()["workflow_status"] == "COMPLETED"
    assert final_resp.json()["approval_status"] == "APPROVED"


def test_mode2_human_review_on_exception_auto_completes_when_clean(db_session: Session) -> None:
    client = _client(db_session, _supervisor_with_outputs())
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]

    rev = client.post(
        f"/api/onboarding-cases/{case_id}/review",
        json={"autonomy_mode": "HUMAN_REVIEW_ON_EXCEPTION"},
    ).json()
    assert rev["workflow_status"] == "COMPLETED"
    assert rev["approval_status"] == "AUTO_COMPLETED"
    assert rev["requires_human_approval"] is False


def test_mode2_routes_to_manual_review_on_low_confidence(db_session: Session) -> None:
    supervisor = _supervisor_with_outputs(
        rec_payload={
            "recommendation": "APPROVE",
            "explanation": "Uncertain due to borderline metadata.",
            "supporting_findings": ["Borderline confidence"],
            "confidence": 0.55,
            "requires_human_review": False,
        }
    )
    client = _client(db_session, supervisor)
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]

    rev = client.post(
        f"/api/onboarding-cases/{case_id}/review",
        json={"autonomy_mode": "HUMAN_REVIEW_ON_EXCEPTION"},
    ).json()
    assert rev["workflow_status"] == "REQUIRES_MANUAL_REVIEW"
    assert rev["approval_status"] == "PENDING_APPROVAL"
    assert rev["requires_human_approval"] is True
    assert "Low confidence" in rev["escalation_reason"]


def test_mode2_routes_to_manual_review_on_missing_document(db_session: Session) -> None:
    supervisor = _supervisor_with_outputs(
        doc_payload={
            "status": "INCOMPLETE",
            "missing_documents": ["PROOF_OF_ADDRESS"],
            "expired_documents": [],
            "findings": ["Missing proof of address."],
            "confidence": 0.94,
        },
        rec_payload={
            "recommendation": "REFER_FOR_MANUAL_REVIEW",
            "explanation": "Missing required document.",
            "supporting_findings": ["PROOF_OF_ADDRESS missing"],
            "confidence": 0.93,
            "requires_human_review": True,
        },
    )
    client = _client(db_session, supervisor)
    case_id = client.post(
        "/api/onboarding-cases",
        json=_load_sample("case_02_missing_documents.json"),
    ).json()["id"]

    rev = client.post(f"/api/onboarding-cases/{case_id}/review").json()
    assert rev["workflow_status"] == "REQUIRES_MANUAL_REVIEW"
    assert rev["requires_human_approval"] is True


def test_decision_on_missing_review_returns_404(db_session: Session) -> None:
    client = _client(db_session, _supervisor_with_outputs())
    resp = client.post(
        f"/api/reviews/{uuid4()}/approve",
        json={"reviewer": "alice.compliance"},
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "REVIEW_NOT_FOUND"
