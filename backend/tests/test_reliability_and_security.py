"""Security and reliability tests: upload limits, concurrent duplicate reviews, missing/invalid LLM outputs."""

import json
import threading
import time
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
from app.models import ReviewRun
from app.orchestration.supervisor import OnboardingSupervisor
from app.routers.reviews import get_supervisor

SAMPLE_CASES_DIR = Path(__file__).resolve().parents[2] / "database" / "sample_cases"


def _load_sample(filename: str) -> dict:
    return json.loads((SAMPLE_CASES_DIR / filename).read_text(encoding="utf-8"))


@pytest.fixture()
def db_session(tmp_path: Path):
    db_file = tmp_path / "test_reliability.db"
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


def _make_client(db_session: Session, supervisor: OnboardingSupervisor | None = None) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: (yield db_session)
    if supervisor is not None:
        app.dependency_overrides[get_supervisor] = lambda: supervisor
    return TestClient(app)


def test_upload_rejects_oversized_and_empty_files(db_session: Session) -> None:
    client = _make_client(db_session)

    oversized = b"{" + (b" " * (1_048_576 + 10)) + b"}"
    resp_big = client.post(
        "/api/onboarding-cases/upload",
        files={"file": ("huge.json", oversized, "application/json")},
    )
    assert resp_big.status_code == 413
    assert resp_big.json()["error"]["code"] == "FILE_TOO_LARGE"

    resp_empty = client.post(
        "/api/onboarding-cases/upload",
        files={"file": ("empty.json", b"", "application/json")},
    )
    assert resp_empty.status_code == 400
    assert resp_empty.json()["error"]["code"] == "EMPTY_FILE"


def test_duplicate_active_review_blocked_by_db_state_and_concurrent_lock(
    db_session: Session, tmp_path: Path
) -> None:
    client = _make_client(db_session)
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]

    # Case 1: Active RUNNING row in DB blocks duplicate review request
    from uuid import UUID

    db_session.add(
        ReviewRun(
            case_id=UUID(case_id),
            autonomy_mode="HUMAN_APPROVAL_REQUIRED",
            status="RUNNING",
            requires_human_approval=True,
        )
    )
    db_session.commit()

    dup_resp = client.post(f"/api/onboarding-cases/{case_id}/review")
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "REVIEW_ALREADY_IN_PROGRESS"


def test_concurrent_review_requests_only_one_executes(tmp_path: Path) -> None:
    db_file = tmp_path / "concurrent.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    entered = threading.Event()
    proceed = threading.Event()

    def slow_doc(_s, _u, _sc) -> str:
        entered.set()
        proceed.wait(timeout=3.0)
        return json.dumps(
            {
                "status": "COMPLETE",
                "missing_documents": [],
                "expired_documents": [],
                "findings": ["OK"],
                "confidence": 0.95,
            }
        )

    supervisor = OnboardingSupervisor(
        document_agent=DocumentCompletenessAgent(
            llm_client=GeminiStructuredClient(raw_caller=slow_doc)
        ),
        identity_agent=IdentityConsistencyAgent(
            llm_client=GeminiStructuredClient(
                raw_caller=lambda _s, _u, _sc: json.dumps(
                    {
                        "status": "CONSISTENT",
                        "consistency_score": 1.0,
                        "mismatches": [],
                        "findings": ["OK"],
                        "confidence": 0.95,
                    }
                )
            )
        ),
        risk_agent=RiskIndicatorAgent(
            llm_client=GeminiStructuredClient(
                raw_caller=lambda _s, _u, _sc: json.dumps(
                    {
                        "status": "CLEAR",
                        "risk_level": "LOW",
                        "risk_factors": [],
                        "findings": ["OK"],
                        "confidence": 0.95,
                    }
                )
            )
        ),
        recommendation_agent=RecommendationAgent(
            llm_client=GeminiStructuredClient(
                raw_caller=lambda _s, _u, _sc: json.dumps(
                    {
                        "recommendation": "APPROVE",
                        "explanation": "OK",
                        "supporting_findings": ["OK"],
                        "confidence": 0.95,
                        "requires_human_review": False,
                    }
                )
            )
        ),
    )

    app = create_app()

    def _override_db():
        s = SessionMaker()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_supervisor] = lambda: supervisor
    client = TestClient(app)

    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]

    results: list[int] = []

    def first_call() -> None:
        r = client.post(f"/api/onboarding-cases/{case_id}/review")
        results.append(r.status_code)

    t1 = threading.Thread(target=first_call)
    t1.start()
    assert entered.wait(timeout=2.0)

    # While first review is actively running, second concurrent request must fail with 409
    r2 = client.post(f"/api/onboarding-cases/{case_id}/review")
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "REVIEW_ALREADY_IN_PROGRESS"

    proceed.set()
    t1.join(timeout=3.0)
    assert results == [200]
    engine.dispose()


def test_missing_agent_output_and_invalid_llm_output_escalate(db_session: Session) -> None:
    doc_agent = MagicMock()
    doc_agent.agent_name = "DocumentCompletenessAgent"
    doc_agent.llm_client = MagicMock(model_name="gemini-2.5-flash")
    doc_agent.run.return_value = None  # Simulate missing output

    invalid_id_agent = IdentityConsistencyAgent(
        llm_client=GeminiStructuredClient(
            raw_caller=lambda _s, _u, _sc: json.dumps({"status": "INVALID_ENUM"})
        ),
        max_retries=1,
    )
    risk_agent = RiskIndicatorAgent(
        llm_client=GeminiStructuredClient(
            raw_caller=lambda _s, _u, _sc: json.dumps(
                {
                    "status": "CLEAR",
                    "risk_level": "LOW",
                    "risk_factors": [],
                    "findings": ["OK"],
                    "confidence": 0.95,
                }
            )
        )
    )
    rec_agent = RecommendationAgent(
        llm_client=GeminiStructuredClient(raw_caller=lambda _s, _u, _sc: "{}")
    )

    supervisor = OnboardingSupervisor(
        document_agent=doc_agent,
        identity_agent=invalid_id_agent,
        risk_agent=risk_agent,
        recommendation_agent=rec_agent,
    )
    client = _make_client(db_session, supervisor)
    case_id = client.post("/api/onboarding-cases", json=_load_sample("case_01_clean.json")).json()["id"]

    resp = client.post(f"/api/onboarding-cases/{case_id}/review")
    assert resp.status_code == 200
    body = resp.json()
    assert body["workflow_status"] == "REQUIRES_MANUAL_REVIEW"
    assert body["final_recommendation"] is None
    trace = {t["agent_name"]: t for t in body["execution_trace"]}
    assert trace["DocumentCompletenessAgent"]["status"] == "FAILED"
    assert trace["IdentityConsistencyAgent"]["status"] == "FAILED"
    assert trace["IdentityConsistencyAgent"]["attempt_count"] == 2
    assert trace["RecommendationAgent"]["status"] == "SKIPPED"
