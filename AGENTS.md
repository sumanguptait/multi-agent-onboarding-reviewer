# AI Assistant Instructions (`AGENTS.md`)

## 1. Project Architecture

**Multi-Agent Onboarding Case Reviewer** is a phase-by-phase full-stack application:
- **Frontend (`frontend/`)**: React.js using **JavaScript only** (`.js`, `.jsx`) and Tailwind CSS.
- **Backend (`backend/`)**: Python + FastAPI, PostgreSQL, SQLAlchemy ORM, Alembic migrations, Pydantic, and Google Gemini API.
- **Orchestration (`backend/app/orchestration/`)**: Custom Python supervisor managing 4 specialised agents.

See `docs/architecture.md` for full architectural details.

---

## 2. Coding Standards

- **Frontend**:
  - **JavaScript ONLY.** Never create `.ts` or `.tsx` files, `tsconfig.json`, or TypeScript dependencies.
  - Use Tailwind CSS for styling.
- **Backend**:
  - Python 3.11+ style with type hints and Pydantic v2 models.
  - Keep routers thin; place business logic in `services/` and orchestration in `orchestration/`.
  - Use SQLAlchemy 2.x ORM and Alembic for all schema changes.
- **Development Workflow**:
  - Build strictly phase by phase; inspect existing code before each phase.
  - Never overwrite working functionality unnecessarily.
  - Explain the architecture before implementing each phase.
  - Maintain meaningful Git commits and update `README.md` / `docs/` as the project evolves.

---

## 3. Testing Standards

- Use **`pytest`** for all backend tests under `backend/tests/`.
- Test Pydantic schemas, supervisor orchestration, retry/failure handling, autonomy modes, and API endpoints.
- Mock external Gemini API calls in unit tests; never fabricate test results.
- Run relevant tests after every implementation phase and fix all failures before declaring a phase complete.

---

## 4. Security & Safety Rules

- **Synthetic Data Only**: Never use or store real customer PII or real banking credentials.
- **No Automated Real Banking Actions**: The system must never execute real banking actions or automatically approve real banking customers.
- **Separation of Concerns**:
  - Agents must **not** directly modify onboarding case database records.
  - LLM recommendations must remain strictly separate from human approval records and actions.
- **Secrets**: Never commit `.env` files, API keys, or database passwords. Use `.env.example` for templates.

---

## 5. Agent Responsibilities

1. **Document Completeness Agent**: Evaluates whether required synthetic documents are present and valid.
2. **Identity Consistency Agent**: Checks consistency of synthetic identity fields across case data and documents.
3. **Risk Indicator Agent**: Evaluates synthetic risk signals and compliance flags.
4. **Recommendation Agent**: Produces a structured recommendation and explanation from upstream findings; never mutates case state or executes actions.
5. **Supervisor**: Controls execution order, Pydantic validation, retries, failure handling, execution trace recording, and autonomy mode routing (`HUMAN_APPROVAL_REQUIRED`, `HUMAN_REVIEW_ON_EXCEPTION`).
