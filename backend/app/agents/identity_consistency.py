"""Agent 2: Identity Consistency Agent."""

from app.agents.base import BaseAgent, load_prompt
from app.schemas.agents import IdentityConsistencyInput, IdentityConsistencyOutput

_FALLBACK_PROMPT = (
    "You are the Identity Consistency Agent. Compare customer profile fields against "
    "identity document and address details to detect name, DOB, or field mismatches "
    "using ONLY the supplied synthetic JSON input."
)


class IdentityConsistencyAgent(
    BaseAgent[IdentityConsistencyInput, IdentityConsistencyOutput]
):
    """Checks consistency between synthetic customer profile and identity details."""

    agent_name = "IdentityConsistencyAgent"
    input_schema = IdentityConsistencyInput
    output_schema = IdentityConsistencyOutput
    system_prompt = load_prompt("identity_consistency.txt", _FALLBACK_PROMPT)
