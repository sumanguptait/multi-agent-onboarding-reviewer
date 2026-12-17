"""Idempotent seed script to load synthetic sample onboarding cases into the database."""

import json
import sys
from pathlib import Path

from sqlalchemy import select

# Allow running from repository root or database/ directory
REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal  # noqa: E402
from app.models.onboarding import OnboardingCase  # noqa: E402
from app.schemas.onboarding import OnboardingCaseCreate  # noqa: E402
from app.services.onboarding_service import create_onboarding_case  # noqa: E402

SAMPLE_CASES_DIR = Path(__file__).resolve().parent / "sample_cases"


def seed_sample_cases() -> None:
    """Load all synthetic JSON sample cases if not already present."""
    json_files = sorted(SAMPLE_CASES_DIR.glob("*.json"))
    if not json_files:
        print("No sample case JSON files found.")
        return

    with SessionLocal() as db:
        for file_path in json_files:
            raw_data = json.loads(file_path.read_text(encoding="utf-8"))
            payload = OnboardingCaseCreate.model_validate(raw_data)

            existing = db.scalar(
                select(OnboardingCase).where(
                    OnboardingCase.case_reference == payload.case_reference
                )
            )
            if existing is not None:
                print(f"Skipping existing case: {payload.case_reference}")
                continue

            created = create_onboarding_case(
                db,
                payload,
                source="SEED",
                actor_id="seed_script",
            )
            print(f"Seeded synthetic case: {created.case_reference} (id={created.id})")


if __name__ == "__main__":
    seed_sample_cases()
