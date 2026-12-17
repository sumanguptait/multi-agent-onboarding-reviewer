"""Thin FastAPI router for synthetic onboarding case CRUD and JSON upload."""

import json
from uuid import UUID

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppError
from app.schemas.onboarding import (
    OnboardingCaseCreate,
    OnboardingCaseResponse,
    OnboardingCaseSummary,
    OnboardingCaseUpdate,
)
from app.services import onboarding_service

router = APIRouter(prefix="/onboarding-cases", tags=["onboarding-cases"])

MAX_UPLOAD_BYTES = 1_048_576  # 1 MB limit for synthetic case JSON uploads


@router.post(
    "",
    response_model=OnboardingCaseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new synthetic onboarding case",
)
def create_case(
    payload: OnboardingCaseCreate,
    db: Session = Depends(get_db),
) -> OnboardingCaseResponse:
    case = onboarding_service.create_onboarding_case(db, payload, source="MANUAL")
    return OnboardingCaseResponse.model_validate(case)


@router.post(
    "/upload",
    response_model=OnboardingCaseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and validate a synthetic onboarding case JSON file",
)
async def upload_case_json(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> OnboardingCaseResponse:
    if not file.filename or not file.filename.lower().endswith(".json"):
        raise AppError(
            message="Only .json files are supported for synthetic case upload",
            code="INVALID_FILE_TYPE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise AppError(
            message=f"Uploaded file exceeds maximum allowed size of {MAX_UPLOAD_BYTES} bytes",
            code="FILE_TOO_LARGE",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )
    if not raw_bytes:
        raise AppError(
            message="Uploaded JSON file is empty",
            code="EMPTY_FILE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    try:
        raw_data = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AppError(
            message="Uploaded file does not contain valid UTF-8 JSON",
            code="INVALID_JSON",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=str(exc),
        ) from exc

    try:
        payload = OnboardingCaseCreate.model_validate(raw_data)
    except ValidationError as exc:
        raise AppError(
            message="Uploaded synthetic case JSON failed schema validation",
            code="INVALID_CASE_SCHEMA",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=exc.errors(),
        ) from exc

    case = onboarding_service.create_onboarding_case(db, payload, source="JSON_UPLOAD")
    return OnboardingCaseResponse.model_validate(case)


@router.get(
    "",
    response_model=list[OnboardingCaseSummary],
    summary="List all synthetic onboarding cases",
)
def list_cases(db: Session = Depends(get_db)) -> list[OnboardingCaseSummary]:
    return onboarding_service.list_onboarding_cases(db)


@router.get(
    "/{case_id}",
    response_model=OnboardingCaseResponse,
    summary="Retrieve a synthetic onboarding case by ID",
)
def get_case(case_id: UUID, db: Session = Depends(get_db)) -> OnboardingCaseResponse:
    case = onboarding_service.get_onboarding_case(db, case_id)
    return OnboardingCaseResponse.model_validate(case)


@router.put(
    "/{case_id}",
    response_model=OnboardingCaseResponse,
    summary="Update an existing synthetic onboarding case",
)
def update_case(
    case_id: UUID,
    payload: OnboardingCaseUpdate,
    db: Session = Depends(get_db),
) -> OnboardingCaseResponse:
    case = onboarding_service.update_onboarding_case(db, case_id, payload)
    return OnboardingCaseResponse.model_validate(case)


@router.delete(
    "/{case_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a synthetic onboarding case",
)
def delete_case(case_id: UUID, db: Session = Depends(get_db)) -> Response:
    onboarding_service.delete_onboarding_case(db, case_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
