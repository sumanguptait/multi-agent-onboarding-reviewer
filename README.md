# Multi-Agent Onboarding Case Reviewer

> **Synthetic Data Notice:** This application is built strictly for **synthetic** banking onboarding review workflows. It must never be used with real customer PII or to automatically approve real banking customers.

---

## 1. Project Overview

**Multi-Agent Onboarding Case Reviewer** is a full-stack synthetic KYC/onboarding review platform. A custom Python supervisor coordinates four specialised Google Gemini agents to evaluate synthetic customer onboarding cases, enforce Pydantic-validated structured I/O, record step-by-step execution traces and immutable audit events, and route cases under configurable human-in-the-loop autonomy modes.

---

## 2. Architecture Diagram

```text
React.js Frontend (JavaScript Only + Tailwind CSS + Axios + React Router)
        │  HTTP / JSON (/api/*)
        ▼
Python FastAPI Backend
        ├── Routers (health, onboarding_cases, reviews, audit_events)
        ├── Services (onboarding_service, review_service)
        ├── Custom Python Supervisor (backend/app/orchestration/supervisor.py)
        │       ├── [Concurrent] DocumentCompletenessAgent ──▶ Gemini API (Pydantic I/O)
        │       ├── [Concurrent] IdentityConsistencyAgent  ──▶ Gemini API (Pydantic I/O)
        │       ├── [Concurrent] RiskIndicatorAgent        ──▶ Gemini API (Pydantic I/O)
        │       └── [Gated]      RecommendationAgent       ──▶ Gemini API (Pydantic I/O)
        └── SQLAlchemy 2.0 ORM + Alembic Migrations
                │
                ▼
        PostgreSQL Database (10 tables: cases, profiles, reviews, traces, audit_events)
```

---

## 3. Technology Stack

- **Frontend:** React 18 (JavaScript `.js`/`.jsx` only — no TypeScript), Vite, Tailwind CSS v4, Axios, React Router v6, Vitest + React Testing Library
- **Backend:** Python 3.11+, FastAPI, Pydantic v2, `pydantic-settings`, Uvicorn
- **Database:** PostgreSQL 16, SQLAlchemy 2.0 ORM, Alembic migrations, `psycopg[binary]`
- **LLM Provider:** Google Gemini API via official `google-genai` Python SDK
- **Orchestration:** Custom Python supervisor (`ThreadPoolExecutor`, state machine, bounded retries, per-case concurrency lock)
- **Testing:** `pytest` (backend), `vitest` + `@testing-library/react` (frontend)
- **Containerization:** Docker & Docker Compose

---

## 4. Installation Instructions

### Prerequisites
- Python 3.11+
- Node.js 20+ & npm
- PostgreSQL 15+ (or Docker Desktop)
- A Google Gemini API key

### Backend Setup
```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
```

### Frontend Setup
```bash
cd frontend
npm install
```

---

## 5. Environment Configuration

Copy `.env.example` to `.env` at the repository root and configure your values:

```bash
cp .env.example .env
```

Key variables in `.env.example`:
- `DATABASE_URL`: PostgreSQL connection string (`postgresql+psycopg://postgres:postgres@localhost:5432/onboarding_reviewer`)
- `GEMINI_API_KEY`: Google Gemini API key (never commit `.env`)
- `GEMINI_MODEL`: Default `gemini-2.5-flash`
- `CORS_ORIGINS`: Comma-separated frontend origins (`http://localhost:5173,http://localhost:3000`)
- `DEFAULT_AUTONOMY_MODE`: `HUMAN_APPROVAL_REQUIRED` or `HUMAN_REVIEW_ON_EXCEPTION`
- `AGENT_MAX_RETRIES`: Bounded retry count (default `2`)
- `AGENT_TIMEOUT_SECONDS`: Per-request LLM timeout in seconds (default `30`)

---

## 6. Database Setup

Create the PostgreSQL database (or use `docker compose up -d postgres`):

```bash
createdb onboarding_reviewer
```

Verify connectivity via `GET /api/health` once the backend is running.

---

## 7. Migration Commands

Run Alembic migrations from `backend/`:

```bash
cd backend
alembic current
alembic upgrade head
```

To roll back the latest migration:
```bash
alembic downgrade -1
```

---

## 8. Seed Instructions

Load the 3 built-in synthetic sample cases (`SYN-CASE-001` clean, `SYN-CASE-002` missing documents, `SYN-CASE-003` identity mismatch & high risk) from repository root:

```bash
backend/.venv/bin/python database/seed.py
```

The seed script is idempotent and skips existing `case_reference` records.

---

## 9. How to Run Frontend

```bash
cd frontend
npm run dev
```

Runs at `http://localhost:5173` and proxies `/api/*` to `http://localhost:8000`.

---

## 10. How to Run Backend

```bash
cd backend
../backend/.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Or run the entire stack with Docker Compose:
```bash
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- PostgreSQL: `localhost:5432`

---

## 11. Agent Responsibilities

All four agents are independent classes in `backend/app/agents/` using versioned prompts in `prompts/` and Pydantic schemas in `backend/app/schemas/agents.py`:

1. **Document Completeness Agent** (`DocumentCompletenessAgent`): Checks mandatory KYC documents, missing/expired documents, and metadata completeness.
2. **Identity Consistency Agent** (`IdentityConsistencyAgent`): Compares synthetic customer profile fields against identity document and address records to detect name/DOB mismatches.
3. **Risk Indicator Agent** (`RiskIndicatorAgent`): Evaluates supplied synthetic risk indicators, account type, and employment/source-of-funds attributes without inventing external customer data.
4. **Recommendation Agent** (`RecommendationAgent`): Consolidates validated outputs from the three upstream agents into `APPROVE`, `REJECT`, or `REFER_FOR_MANUAL_REVIEW` with explanation and confidence. Never mutates case records or executes banking actions.

---

## 12. Supervisor Workflow

`OnboardingSupervisor` (`backend/app/orchestration/supervisor.py`) controls execution:
1. Acquires per-case lock and verifies no `PENDING`/`RUNNING` review is already active (`409 REVIEW_ALREADY_IN_PROGRESS`).
2. Creates a `ReviewRun` (`PENDING` -> `RUNNING`) and logs `REVIEW_STARTED`.
3. Executes Document, Identity, and Risk agents concurrently via `ThreadPoolExecutor(max_workers=3)`.
4. Validates every output with Pydantic; retries transient/malformed-JSON errors up to `AGENT_MAX_RETRIES`, never retrying valid business findings.
5. If any upstream agent fails or returns missing output, skips `RecommendationAgent` and escalates to `REQUIRES_MANUAL_REVIEW`.
6. Otherwise runs `RecommendationAgent`, resolves terminal state by autonomy mode, persists `AgentExecution` trace rows (`model_name`, `token_usage`, `duration_ms`, `attempt_count`), and logs granular `AuditEvent` records.

---

## 13. Autonomy Modes

- **`HUMAN_APPROVAL_REQUIRED`**: Executes all agents, saves AI recommendation, sets `workflow_status = "AWAITING_APPROVAL"`, and waits for explicit human approval or rejection.
- **`HUMAN_REVIEW_ON_EXCEPTION`**: Auto-completes (`COMPLETED`, `approval_status = "AUTO_COMPLETED"`) only if all agents succeed, findings are clean, recommendation is `APPROVE`, and confidence >= `0.75`. Otherwise escalates to `REQUIRES_MANUAL_REVIEW`.

AI recommendations (`recommendation`, `confidence_score`) and human decisions (`human_decision`, `approval_status`, `human_reviewer`, `override_reason`, `decision_timestamp`) are stored separately.

---

## 14. API Endpoints

- `GET /api/health` — Application and PostgreSQL connectivity check
- `POST /api/onboarding-cases` — Create synthetic onboarding case
- `POST /api/onboarding-cases/upload` — Upload & validate synthetic case JSON (<= 1 MB, `.json` only)
- `GET /api/onboarding-cases` — List onboarding cases
- `GET /api/onboarding-cases/{case_id}` — Get full case details
- `PUT /api/onboarding-cases/{case_id}` — Update onboarding case
- `DELETE /api/onboarding-cases/{case_id}` — Delete onboarding case
- `GET /api/onboarding-cases/{case_id}/history` — Case review runs & audit history
- `POST /api/onboarding-cases/{case_id}/review` — Trigger supervisor multi-agent review
- `GET /api/reviews` — List all review runs
- `GET /api/reviews/{review_id}` — Get review run detail
- `GET /api/reviews/{review_id}/trace` — Get workflow timeline & agent execution trace
- `GET /api/reviews/{review_id}/audit` — Get audit events for a review run
- `POST /api/reviews/{review_id}/approve` — Record human approval
- `POST /api/reviews/{review_id}/reject` — Record human rejection
- `POST /api/reviews/{review_id}/request-manual-review` — Route review to manual review
- `GET /api/audit-events` — List all audit events

---

## 15. Testing Instructions

### Backend (`pytest`)
```bash
cd backend
.venv/bin/pytest -v
```

### Frontend (`vitest` + React Testing Library)
```bash
cd frontend
npm test
npm run build
```

---

## 16. Assumptions

- All customer, identity, document, and risk data is **synthetic** (`*.example.test`, fictional identifiers).
- A valid `GEMINI_API_KEY` is required at runtime when executing live LLM reviews; unit tests mock the Gemini SDK deterministically.
- Local PostgreSQL is used for runtime persistence; backend unit tests use isolated per-test SQLite databases with foreign-key enforcement.

---

## 17. Known Limitations

- User authentication and role-based access control (RBAC) are not implemented; `reviewer` is supplied as a request field.
- Concurrent review locking uses an in-process per-case `threading.Lock` combined with a DB active-run check; multi-instance horizontal scaling should use PostgreSQL advisory locks or `SELECT ... FOR UPDATE`.
- No live banking core integration (by design for safety).

---

## 18. Security Considerations

- `.env` is gitignored; secrets are injected via environment variables and never exposed in API responses or logs.
- Uploaded JSON files are restricted to `.json` extension, <= 1 MB, and strict Pydantic schema validation.
- All database access uses SQLAlchemy ORM parameterized queries.
- CORS origins are explicitly configured via `CORS_ORIGINS`.

---

## 19. Productionisation Roadmap

- Add OAuth2/OIDC authentication and RBAC for compliance analysts vs. senior approvers.
- Replace in-process case lock with PostgreSQL advisory locks or distributed Redis locking.
- Add structured OpenTelemetry tracing, Prometheus metrics, and centralized log aggregation.
- Add background task queue (e.g., Celery/ARQ) for asynchronous review execution with WebSocket/SSE progress updates.

---

## 20. Future Autonomy Roadmap

- Configurable per-product confidence thresholds and policy-as-code rules.
- Automated periodic calibration against human override rates (`override_reason` analytics).
- Multi-stage maker-checker dual approval for high-value synthetic business accounts.
