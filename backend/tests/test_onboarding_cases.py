"""Tests for onboarding case CRUD, synthetic JSON upload, ORM relationships, and Alembic."""

import json
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base, get_db
from app.main import create_app
from app.models import AgentExecution, AuditEvent, OnboardingCase, ReviewRun

SAMPLE_CASES_DIR = Path(__file__).resolve().parents[2] / "database" / "sample_cases"


@pytest.fixture()
def db_session(tmp_path: Path):
    """Create an isolated SQLite database per test with foreign keys enabled."""
    db_file = tmp_path / "test_onboarding.db"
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


@pytest.fixture()
def client(db_session: Session) -> TestClient:
    """FastAPI TestClient wired to the isolated test DB session."""
    app = create_app()

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


def _load_sample_payload(filename: str) -> dict:
    return json.loads((SAMPLE_CASES_DIR / filename).read_text(encoding="utf-8"))


def test_crud_onboarding_case_lifecycle(client: TestClient, db_session: Session) -> None:
    payload = _load_sample_payload("case_01_clean.json")

    # Create
    create_resp = client.post("/api/onboarding-cases", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    case_id = created["id"]
    assert created["case_reference"] == "SYN-CASE-001"
    assert created["customer_profile"]["full_name"] == "Elena Vance-Sterling"
    assert len(created["supporting_documents"]) == 3

    # Duplicate case_reference -> 409
    dup_resp = client.post("/api/onboarding-cases", json=payload)
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "DUPLICATE_CASE_REFERENCE"

    # List
    list_resp = client.get("/api/onboarding-cases")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["case_reference"] == "SYN-CASE-001"
    assert items[0]["document_count"] == 3

    # Get by ID
    get_resp = client.get(f"/api/onboarding-cases/{case_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["identity_details"]["document_number"] == "SYN-P-904812"

    # Update
    update_resp = client.put(
        f"/api/onboarding-cases/{case_id}",
        json={
            "status": "UNDER_REVIEW",
            "autonomy_mode": "HUMAN_REVIEW_ON_EXCEPTION",
            "notes": "Updated during Phase 3 test",
            "customer_profile": {
                "full_name": "Elena Vance-Sterling",
                "date_of_birth": "1991-04-12",
                "email": "elena.updated@example.test",
                "phone": "+1-555-0142",
                "nationality": "US",
                "tax_residency_country": "US",
            },
        },
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["status"] == "UNDER_REVIEW"
    assert updated["autonomy_mode"] == "HUMAN_REVIEW_ON_EXCEPTION"
    assert updated["customer_profile"]["email"] == "elena.updated@example.test"

    # Verify audit events recorded
    audits = db_session.query(AuditEvent).all()
    assert [a.event_type for a in audits] == ["CASE_CREATED", "CASE_UPDATED"]

    # Delete
    delete_resp = client.delete(f"/api/onboarding-cases/{case_id}")
    assert delete_resp.status_code == 204

    # Subsequent GET -> 404
    missing_resp = client.get(f"/api/onboarding-cases/{case_id}")
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"]["code"] == "CASE_NOT_FOUND"


def test_get_nonexistent_case_returns_404(client: TestClient) -> None:
    resp = client.get(f"/api/onboarding-cases/{uuid4()}")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CASE_NOT_FOUND"


@pytest.mark.parametrize(
    ("filename", "expected_ref", "expected_risks"),
    [
        ("case_01_clean.json", "SYN-CASE-001", 0),
        ("case_02_missing_documents.json", "SYN-CASE-002", 1),
        ("case_03_identity_mismatch_high_risk.json", "SYN-CASE-003", 2),
    ],
)
def test_upload_synthetic_sample_cases(
    client: TestClient,
    filename: str,
    expected_ref: str,
    expected_risks: int,
) -> None:
    file_bytes = (SAMPLE_CASES_DIR / filename).read_bytes()
    resp = client.post(
        "/api/onboarding-cases/upload",
        files={"file": (filename, file_bytes, "application/json")},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["case_reference"] == expected_ref
    assert data["source"] == "JSON_UPLOAD"
    assert len(data["risk_indicators"]) == expected_risks


def test_upload_validation_errors(client: TestClient) -> None:
    # Wrong extension
    resp_ext = client.post(
        "/api/onboarding-cases/upload",
        files={"file": ("case.txt", b"{}", "text/plain")},
    )
    assert resp_ext.status_code == 400
    assert resp_ext.json()["error"]["code"] == "INVALID_FILE_TYPE"

    # Malformed JSON
    resp_json = client.post(
        "/api/onboarding-cases/upload",
        files={"file": ("bad.json", b"{not valid json", "application/json")},
    )
    assert resp_json.status_code == 400
    assert resp_json.json()["error"]["code"] == "INVALID_JSON"

    # Missing required fields
    resp_schema = client.post(
        "/api/onboarding-cases/upload",
        files={"file": ("incomplete.json", b'{"case_reference": "SYN-BAD"}', "application/json")},
    )
    assert resp_schema.status_code == 422
    assert resp_schema.json()["error"]["code"] == "INVALID_CASE_SCHEMA"


def test_review_run_and_agent_execution_relationship(
    client: TestClient, db_session: Session
) -> None:
    payload = _load_sample_payload("case_02_missing_documents.json")
    resp = client.post("/api/onboarding-cases", json=payload)
    assert resp.status_code == 201
    case_id = resp.json()["id"]

    case = db_session.get(OnboardingCase, UUID(case_id))
    assert case is not None

    run = ReviewRun(
        case_id=case.id,
        autonomy_mode=case.autonomy_mode,
        status="COMPLETED",
        requires_human_approval=True,
    )
    run.agent_executions.append(
        AgentExecution(
            agent_name="DocumentCompletenessAgent",
            sequence_order=1,
            status="COMPLETED",
            attempt_count=1,
            input_payload={"case_reference": case.case_reference},
            output_payload={"complete": False},
        )
    )
    db_session.add(run)
    db_session.commit()
    db_session.refresh(case)

    assert len(case.review_runs) == 1
    assert len(case.review_runs[0].agent_executions) == 1


def test_alembic_initial_migration_upgrade_and_downgrade(tmp_path: Path, monkeypatch) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    db_url = f"sqlite:///{tmp_path / 'alembic_test.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        command.upgrade(alembic_cfg, "head")
        command.downgrade(alembic_cfg, "base")
    finally:
        get_settings.cache_clear()
