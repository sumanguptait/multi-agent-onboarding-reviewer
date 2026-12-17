# AI Usage Disclosure (`AI_USAGE.md`)

This document accurately records how AI tools and LLM APIs were used in **Multi-Agent Onboarding Case Reviewer**.

## 1. Antigravity & Development-Time AI Assistance

- **Assistant Environment:** Google Antigravity IDE/Agentic Assistant.
- **Development Model:** Built incrementally across Phases 1–10 under explicit phase-by-phase developer review and approval.
- **Developer-Directed Architecture & Decisions:**
  - Enforced strict technology constraints: React.js with JavaScript only (no TypeScript), Python + FastAPI, PostgreSQL + SQLAlchemy 2.0 + Alembic, Pydantic v2, custom Python supervisor, and Tailwind CSS.
  - Defined strict safety boundaries: synthetic data only, agents read-only with respect to database state, AI recommendations stored separately from human approval decisions, and no automated real banking actions.
  - Approved each phase sequentially after inspecting code, tests, and Git commits.
- **AI-Generated vs. Developer-Reviewed Artifacts:**
  - Backend scaffolding, SQLAlchemy models, Pydantic schemas, agent wrappers, supervisor orchestration, React JSX components, Dockerfiles, and `pytest`/`vitest` test suites were drafted with Antigravity assistance and verified by running automated test suites and production builds after every phase.
- **MCP Servers Configured:**
  - No external MCP servers were configured or used for this repository.

## 2. Runtime LLM Integration (Google Gemini API)

- **SDK:** Official `google-genai` Python SDK (`genai.Client`, `types.GenerateContentConfig`).
- **Configured Default Model:** `gemini-2.5-flash` (configurable via `GEMINI_MODEL` in `.env`).
- **Scope:** Used exclusively by the four specialised agents (`DocumentCompletenessAgent`, `IdentityConsistencyAgent`, `RiskIndicatorAgent`, `RecommendationAgent`) with structured JSON outputs validated via Pydantic v2.
- **Verification:** All unit and integration tests mock `GeminiStructuredClient` / `google-genai` responses deterministically so tests do not require live paid API calls, while verifying malformed JSON recovery, timeouts, bounded retries, and token telemetry capture.

## 3. Session & Prompt Records

- Versioned agent system prompts are stored in `prompts/`.
- Workspace rules are stored in `AGENTS.md`, `GEMINI.md`, and `.agents/rules/`.
- Session summary is recorded in [ai-sessions/session-summary.md](ai-sessions/session-summary.md).
