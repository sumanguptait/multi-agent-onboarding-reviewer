"""Agent 3: Risk Indicator Agent."""

from app.agents.base import BaseAgent, load_prompt
from app.schemas.agents import RiskIndicatorInput, RiskIndicatorOutput

_FALLBACK_PROMPT = (
    "You are the Risk Indicator Agent. Evaluate supplied synthetic risk indicators, "
    "account type, and employment details to assess risk level and explain findings. "
    "Never invent external customer information."
)


class RiskIndicatorAgent(BaseAgent[RiskIndicatorInput, RiskIndicatorOutput]):
    """Evaluates supplied synthetic risk indicators and explains risk findings."""

    agent_name = "RiskIndicatorAgent"
    input_schema = RiskIndicatorInput
    output_schema = RiskIndicatorOutput
    system_prompt = load_prompt("risk_indicator.txt", _FALLBACK_PROMPT)
