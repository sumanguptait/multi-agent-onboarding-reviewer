"""Agent 1: Document Completeness Agent."""

from app.agents.base import BaseAgent, load_prompt
from app.schemas.agents import DocumentCompletenessInput, DocumentCompletenessOutput

_FALLBACK_PROMPT = (
    "You are the Document Completeness Agent. Evaluate mandatory KYC documents, "
    "missing documents, expiry dates, and incomplete metadata using ONLY the supplied "
    "synthetic JSON input."
)


class DocumentCompletenessAgent(
    BaseAgent[DocumentCompletenessInput, DocumentCompletenessOutput]
):
    """Evaluates document presence, expiry dates, and metadata completeness."""

    agent_name = "DocumentCompletenessAgent"
    input_schema = DocumentCompletenessInput
    output_schema = DocumentCompletenessOutput
    system_prompt = load_prompt("document_completeness.txt", _FALLBACK_PROMPT)
