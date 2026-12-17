"""Deterministic unit tests for the 4 specialised AI agents and Gemini client wrapper."""

import json
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app.agents import (
    AgentExecutionError,
    DocumentCompletenessAgent,
    GeminiStructuredClient,
    IdentityConsistencyAgent,
    RecommendationAgent,
    RiskIndicatorAgent,
)
from app.schemas.agents import (
    DocumentCompletenessInput,
    DocumentCompletenessOutput,
    IdentityConsistencyInput,
    IdentityConsistencyOutput,
    RecommendationInput,
    RiskIndicatorInput,
    RiskIndicatorOutput,
)

SAMPLE_CASES_DIR = Path(__file__).resolve().parents[2] / "database" / "sample_cases"


def _load_case(filename: str) -> dict:
    return json.loads((SAMPLE_CASES_DIR / filename).read_text(encoding="utf-8"))


def test_document_completeness_agent_complete() -> None:
    case = _load_case("case_01_clean.json")
    mock_payload = json.dumps(
        {
            "status": "COMPLETE",
            "missing_documents": [],
            "expired_documents": [],
            "findings": ["All mandatory synthetic KYC documents are present and valid."],
            "confidence": 0.96,
        }
    )
    client = GeminiStructuredClient(
        model_name="gemini-2.5-flash",
        raw_caller=lambda _sys, _usr, _schema: mock_payload,
    )
    agent = DocumentCompletenessAgent(llm_client=client, max_retries=1)

    result = agent.run(
        DocumentCompletenessInput(
            case_reference=case["case_reference"],
            account_type=case["account_type"],
            supporting_documents=case["supporting_documents"],
        )
    )

    assert result.status == "COMPLETE"
    assert result.missing_documents == []
    assert result.confidence == 0.96
    assert result.execution_metadata is not None
    assert result.execution_metadata.agent_name == "DocumentCompletenessAgent"
    assert result.execution_metadata.model_name == "gemini-2.5-flash"
    assert result.execution_metadata.attempt_count == 1
    assert result.execution_metadata.status == "SUCCESS"


def test_identity_consistency_agent_mismatch() -> None:
    case = _load_case("case_03_identity_mismatch_high_risk.json")
    mock_payload = json.dumps(
        {
            "status": "MISMATCH",
            "consistency_score": 0.42,
            "mismatches": [
                "Profile DOB 1980-11-05 does not match ID DOB 1981-11-05",
                "Profile full_name differs from verified_name_on_id",
            ],
            "findings": ["Identity details exhibit name and DOB discrepancies."],
            "confidence": 0.94,
        }
    )
    client = GeminiStructuredClient(raw_caller=lambda _sys, _usr, _schema: mock_payload)
    agent = IdentityConsistencyAgent(llm_client=client)

    result = agent.run(
        IdentityConsistencyInput(
            case_reference=case["case_reference"],
            customer_profile=case["customer_profile"],
            identity_details=case["identity_details"],
            address_details=case["address_details"],
        )
    )

    assert result.status == "MISMATCH"
    assert result.consistency_score == 0.42
    assert len(result.mismatches) == 2
    assert result.execution_metadata is not None
    assert result.execution_metadata.agent_name == "IdentityConsistencyAgent"


def test_risk_indicator_agent_high_risk() -> None:
    case = _load_case("case_03_identity_mismatch_high_risk.json")
    mock_payload = json.dumps(
        {
            "status": "HIGH_RISK",
            "risk_level": "HIGH",
            "risk_factors": ["ID_MISMATCH_DOB", "CROSS_BORDER_TAX_RESIDENCY"],
            "findings": ["Two HIGH severity synthetic compliance/identity flags detected."],
            "confidence": 0.91,
        }
    )
    client = GeminiStructuredClient(raw_caller=lambda _sys, _usr, _schema: mock_payload)
    agent = RiskIndicatorAgent(llm_client=client)

    result = agent.run(
        RiskIndicatorInput(
            case_reference=case["case_reference"],
            account_type=case["account_type"],
            customer_profile=case["customer_profile"],
            employment_details=case["employment_details"],
            risk_indicators=case["risk_indicators"],
        )
    )

    assert result.status == "HIGH_RISK"
    assert result.risk_level == "HIGH"
    assert "ID_MISMATCH_DOB" in result.risk_factors
    assert result.execution_metadata is not None
    assert result.execution_metadata.agent_name == "RiskIndicatorAgent"


def test_recommendation_agent_refer_for_manual_review() -> None:
    mock_payload = json.dumps(
        {
            "recommendation": "REFER_FOR_MANUAL_REVIEW",
            "explanation": "Missing proof of address requires manual analyst review.",
            "supporting_findings": ["PROOF_OF_ADDRESS is MISSING"],
            "confidence": 0.93,
            "requires_human_review": True,
        }
    )
    client = GeminiStructuredClient(raw_caller=lambda _sys, _usr, _schema: mock_payload)
    agent = RecommendationAgent(llm_client=client)

    result = agent.run(
        RecommendationInput(
            case_reference="SYN-CASE-002",
            autonomy_mode="HUMAN_REVIEW_ON_EXCEPTION",
            document_completeness=DocumentCompletenessOutput(
                status="INCOMPLETE",
                missing_documents=["PROOF_OF_ADDRESS"],
                expired_documents=[],
                findings=["Proof of address missing."],
                confidence=0.95,
            ),
            identity_consistency=IdentityConsistencyOutput(
                status="CONSISTENT",
                consistency_score=1.0,
                mismatches=[],
                findings=["Identity fields match."],
                confidence=0.97,
            ),
            risk_indicator=RiskIndicatorOutput(
                status="ELEVATED",
                risk_level="MEDIUM",
                risk_factors=["DOC_INCOMPLETE"],
                findings=["Documentation incomplete."],
                confidence=0.9,
            ),
        )
    )

    assert result.recommendation == "REFER_FOR_MANUAL_REVIEW"
    assert result.requires_human_review is True
    assert result.execution_metadata is not None
    assert result.execution_metadata.agent_name == "RecommendationAgent"


def test_agent_handles_markdown_fenced_json_and_retries_malformed_json() -> None:
    calls = {"count": 0}

    def flaky_caller(_sys, _usr, _schema) -> str:
        calls["count"] += 1
        if calls["count"] == 1:
            return "{malformed json"
        return (
            "```json\n"
            + json.dumps(
                {
                    "status": "COMPLETE",
                    "missing_documents": [],
                    "expired_documents": [],
                    "findings": ["Recovered on retry."],
                    "confidence": 0.88,
                }
            )
            + "\n```"
        )

    client = GeminiStructuredClient(raw_caller=flaky_caller)
    agent = DocumentCompletenessAgent(llm_client=client, max_retries=2)
    case = _load_case("case_01_clean.json")

    result = agent.run(
        DocumentCompletenessInput(
            case_reference=case["case_reference"],
            account_type=case["account_type"],
            supporting_documents=case["supporting_documents"],
        )
    )

    assert calls["count"] == 2
    assert result.execution_metadata is not None
    assert result.execution_metadata.attempt_count == 2


def test_agent_raises_after_bounded_retries_on_api_or_schema_failure() -> None:
    calls = {"count": 0}

    def failing_caller(_sys, _usr, _schema) -> str:
        calls["count"] += 1
        raise RuntimeError("Simulated Gemini API 503")

    client = GeminiStructuredClient(raw_caller=failing_caller)
    agent = RiskIndicatorAgent(llm_client=client, max_retries=2)
    case = _load_case("case_01_clean.json")

    with pytest.raises(AgentExecutionError) as exc_info:
        agent.run(
            RiskIndicatorInput(
                case_reference=case["case_reference"],
                account_type=case["account_type"],
                customer_profile=case["customer_profile"],
                employment_details=case["employment_details"],
                risk_indicators=case["risk_indicators"],
            )
        )

    assert calls["count"] == 3  # 1 initial + 2 retries
    assert exc_info.value.attempts == 3
    assert "Simulated Gemini API 503" in exc_info.value.last_error


def test_gemini_client_timeout_handling() -> None:
    client = GeminiStructuredClient(api_key="test-key", timeout_seconds=1)
    mock_sdk_client = MagicMock()

    def slow_generate_content(**_kwargs):
        time.sleep(1.5)
        return MagicMock(text="{}")

    mock_sdk_client.models.generate_content.side_effect = slow_generate_content
    client._client = mock_sdk_client

    with pytest.raises(TimeoutError, match="timed out"):
        client.generate_raw(
            system_prompt="sys",
            user_payload_json="{}",
            output_schema=DocumentCompletenessOutput,
        )
