# Gemini Assistant Instructions (`GEMINI.md`)

This repository uses Google Gemini for both runtime multi-agent reasoning and development assistance. Follow all instructions in `AGENTS.md` and `.agents/rules/`.

## Key Reminders

1. **No TypeScript**: Frontend must be React.js with JavaScript (`.js` / `.jsx`) and Tailwind CSS only.
2. **Backend Stack**: Python, FastAPI, PostgreSQL, SQLAlchemy ORM, Alembic, Pydantic, custom Python supervisor, `google-genai`, and `pytest`.
3. **Agent Isolation**:
   - Each of the 4 specialised agents (`Document Completeness`, `Identity Consistency`, `Risk Indicator`, `Recommendation`) has independent responsibilities.
   - All agent inputs and outputs must be validated with Pydantic models.
   - Agents must never write directly to onboarding case records or trigger banking actions.
4. **Human-in-the-Loop**:
   - Support `HUMAN_APPROVAL_REQUIRED` and `HUMAN_REVIEW_ON_EXCEPTION`.
   - Keep LLM recommendations strictly separate from human approval actions.
5. **Phase-by-Phase Discipline**:
   - Inspect existing code before each phase, explain the architecture first, implement only the requested phase, run `pytest`, and wait for user approval before advancing.
