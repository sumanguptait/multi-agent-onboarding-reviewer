"""Base agent abstraction and Gemini structured-output client with retries and timeouts."""

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
from pathlib import Path
from typing import Generic, TypeVar

from fastapi import status
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.schemas.agents import AgentExecutionMetadata

logger = logging.getLogger(__name__)

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=BaseModel)

_PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"


class AgentExecutionError(AppError):
    """Raised when an AI agent fails after exhausting bounded retries."""

    def __init__(
        self,
        message: str,
        *,
        agent_name: str,
        attempts: int,
        last_error: str,
    ) -> None:
        super().__init__(
            message=message,
            code="AGENT_EXECUTION_FAILED",
            status_code=status.HTTP_502_BAD_GATEWAY,
            details={
                "agent_name": agent_name,
                "attempts": attempts,
                "last_error": last_error,
            },
        )
        self.agent_name = agent_name
        self.attempts = attempts
        self.last_error = last_error


def load_prompt(filename: str, fallback: str) -> str:
    """Load a system prompt from prompts/<filename>, falling back to default text."""
    prompt_path = _PROMPTS_DIR / filename
    if prompt_path.is_file():
        return prompt_path.read_text(encoding="utf-8").strip()
    return fallback.strip()


def _strip_markdown_fences(raw_text: str) -> str:
    """Remove optional ```json ... ``` fences from model output."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


class GeminiStructuredClient:
    """Thin wrapper around the official google-genai SDK for structured JSON outputs."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model_name: str | None = None,
        timeout_seconds: int | None = None,
        raw_caller: Callable[[str, str, type[BaseModel]], str] | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model_name = model_name or settings.GEMINI_MODEL
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.AGENT_TIMEOUT_SECONDS
        )
        self._raw_caller = raw_caller
        self._client: genai.Client | None = None
        self.last_token_usage: dict[str, int] | None = None

    def _get_client(self) -> genai.Client:
        if self._client is None:
            if not self.api_key:
                raise ValueError("GEMINI_API_KEY is not configured")
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=self.timeout_seconds * 1000),
            )
        return self._client

    def generate_raw(
        self,
        *,
        system_prompt: str,
        user_payload_json: str,
        output_schema: type[BaseModel],
    ) -> str:
        """Invoke Gemini (or injected mock caller) with timeout enforcement."""
        self.last_token_usage = None
        if self._raw_caller is not None:
            return self._raw_caller(system_prompt, user_payload_json, output_schema)

        def _call_sdk() -> str:
            client = self._get_client()
            response = client.models.generate_content(
                model=self.model_name,
                contents=user_payload_json,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_schema=output_schema,
                ),
            )
            usage = getattr(response, "usage_metadata", None)
            if usage is not None:
                self.last_token_usage = {
                    "prompt_tokens": int(getattr(usage, "prompt_token_count", 0) or 0),
                    "candidates_tokens": int(getattr(usage, "candidates_token_count", 0) or 0),
                    "total_tokens": int(getattr(usage, "total_token_count", 0) or 0),
                }
            if not response.text:
                raise ValueError("Gemini API returned an empty response")
            return response.text

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_call_sdk)
            try:
                return future.result(timeout=self.timeout_seconds)
            except FuturesTimeoutError as exc:
                raise TimeoutError(
                    f"Gemini request timed out after {self.timeout_seconds}s"
                ) from exc


class BaseAgent(Generic[InputT, OutputT]):
    """Base class for independent Pydantic-validated onboarding review agents."""

    agent_name: str
    system_prompt: str
    input_schema: type[InputT]
    output_schema: type[OutputT]

    def __init__(
        self,
        *,
        llm_client: GeminiStructuredClient | None = None,
        max_retries: int | None = None,
    ) -> None:
        settings = get_settings()
        self.llm_client = llm_client or GeminiStructuredClient()
        self.max_retries = (
            max_retries if max_retries is not None else settings.AGENT_MAX_RETRIES
        )

    def run(self, payload: InputT | dict) -> OutputT:
        """Validate input, invoke Gemini with bounded retries, and return validated output."""
        validated_input = (
            payload
            if isinstance(payload, self.input_schema)
            else self.input_schema.model_validate(payload)
        )
        payload_json = validated_input.model_dump_json()

        started = time.perf_counter()
        last_error = "Unknown error"
        total_attempts = max(1, self.max_retries + 1)

        for attempt in range(1, total_attempts + 1):
            try:
                raw_text = self.llm_client.generate_raw(
                    system_prompt=self.system_prompt,
                    user_payload_json=payload_json,
                    output_schema=self.output_schema,
                )
                cleaned = _strip_markdown_fences(raw_text)
                output = self.output_schema.model_validate_json(cleaned)
                duration_ms = int((time.perf_counter() - started) * 1000)
                metadata = AgentExecutionMetadata(
                    agent_name=self.agent_name,
                    model_name=self.llm_client.model_name,
                    attempt_count=attempt,
                    duration_ms=duration_ms,
                    timestamp=datetime.now(timezone.utc),
                    status="SUCCESS",
                    token_usage=self.llm_client.last_token_usage,
                )
                return output.model_copy(update={"execution_metadata": metadata})
            except (ValidationError, ValueError, TimeoutError, Exception) as exc:  # noqa: BLE001
                last_error = f"{exc.__class__.__name__}: {exc}"
                logger.warning(
                    "Agent %s attempt %d/%d failed: %s",
                    self.agent_name,
                    attempt,
                    total_attempts,
                    last_error,
                )

        raise AgentExecutionError(
            message=f"{self.agent_name} failed after {total_attempts} attempt(s)",
            agent_name=self.agent_name,
            attempts=total_attempts,
            last_error=last_error,
        )
