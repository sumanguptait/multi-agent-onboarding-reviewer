# AI Usage Guidelines

This document records how AI assistants and LLM APIs are used in **Multi-Agent Onboarding Case Reviewer**.

## 1. Runtime LLM Usage (Google Gemini API)

- **Provider:** Google Gemini API (`google-genai`).
- **Scope:** Used exclusively by the four specialised onboarding review agents to analyze **synthetic** customer onboarding cases.
- **Guardrails:**
  - All inputs and outputs are validated with Pydantic schemas.
  - Agents are read-only with respect to database state; only backend services controlled by the supervisor persist results.
  - The Recommendation Agent outputs advisory recommendations and explanations only — never banking actions or automated approvals of real customers.

## 2. Development-Time AI Assistance

- AI coding assistants follow the rules in `AGENTS.md`, `GEMINI.md`, and `.agents/rules/`.
- Development proceeds strictly phase by phase.
- All generated code must be verified with `pytest` (backend) and manual/UI checks (frontend) before a phase is marked complete.
- AI session summaries and decisions may be logged under `ai-sessions/`.
