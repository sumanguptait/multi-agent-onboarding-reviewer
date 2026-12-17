"""Agent 4: Recommendation Agent."""

from app.agents.base import BaseAgent, load_prompt
from app.schemas.agents import RecommendationInput, RecommendationOutput

_FALLBACK_PROMPT = (
    "You are the Recommendation Agent. Consolidate findings from the Document "
    "Completeness, Identity Consistency, and Risk Indicator agents to produce an "
    "advisory recommendation (APPROVE, REJECT, or REFER_FOR_MANUAL_REVIEW) and "
    "explanation. Never execute banking actions."
)


class RecommendationAgent(BaseAgent[RecommendationInput, RecommendationOutput]):
    """Consolidates upstream agent outputs into a structured advisory recommendation."""

    agent_name = "RecommendationAgent"
    input_schema = RecommendationInput
    output_schema = RecommendationOutput
    system_prompt = load_prompt("recommendation.txt", _FALLBACK_PROMPT)
