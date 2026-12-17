# Multi-Agent Onboarding Case Reviewer

A full-stack synthetic banking onboarding review application powered by a custom Python multi-agent supervisor and the Google Gemini API.

> **Disclaimer:** This project uses **synthetic data only**. It does not connect to real banking systems and must never be used to automatically approve real banking customers.

---

## Tech Stack

- **Frontend:** React.js (JavaScript only — no TypeScript) + Tailwind CSS
- **Backend:** Python + FastAPI
- **Database:** PostgreSQL + SQLAlchemy ORM + Alembic migrations
- **LLM & Validation:** Google Gemini API (`google-genai`) + Pydantic structured I/O
- **Orchestration:** Custom Python supervisor
- **Testing:** `pytest`

---

## Project Structure

```text
.
├── .agents/
│   └── rules/          # Workspace rules (e.g., JS-only enforcement)
├── ai-sessions/        # Session notes and AI development logs
├── backend/
│   ├── app/
│   │   ├── agents/         # Specialised Pydantic-validated agents
│   │   ├── core/           # Configuration, settings, and logging
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── orchestration/  # Custom Python supervisor & workflow engine
│   │   ├── routers/        # FastAPI HTTP route handlers
│   │   ├── schemas/        # Pydantic request/response & agent I/O schemas
│   │   └── services/       # Business logic & persistence services
│   ├── tests/              # pytest test suite
│   ├── .venv/              # Python virtual environment
│   └── requirements.txt    # Python dependencies
├── database/           # Database scripts, seed data, and migration helpers
├── docs/               # Architecture and technical documentation
├── frontend/           # React.js (JavaScript) + Tailwind CSS application
├── prompts/            # Versioned prompt templates for specialised agents
├── .env.example        # Environment variable template
├── .gitignore
├── AGENTS.md           # AI assistant instructions & engineering standards
├── AI_USAGE.md         # Guidelines for responsible AI usage in development
├── GEMINI.md           # Gemini-specific assistant instructions
└── README.md
```

---

## Specialised Agents & Autonomy Modes

1. **Document Completeness Agent** — Verifies required onboarding documents are present and valid.
2. **Identity Consistency Agent** — Cross-checks identity attributes across submitted synthetic records.
3. **Risk Indicator Agent** — Evaluates synthetic risk signals and compliance flags.
4. **Recommendation Agent** — Synthesizes findings into a structured recommendation and explanation (never executes banking actions).

### Autonomy Modes

- `HUMAN_APPROVAL_REQUIRED`: All cases require explicit human reviewer sign-off before finalization.
- `HUMAN_REVIEW_ON_EXCEPTION`: Routine low-risk synthetic cases may be routed as exception-free recommendations, while flagged or failed cases escalate to human review.

---

## Setup & Running (Phase 2)

1. Copy `.env.example` to `.env` and fill in your PostgreSQL and Gemini API credentials:
   ```bash
   cp .env.example .env
   ```
2. Activate the Python virtual environment and install backend dependencies:
   ```bash
   source backend/.venv/bin/activate
   pip install -r backend/requirements.txt
   ```
3. Run the FastAPI backend from `backend/`:
   ```bash
   cd backend
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
4. Verify health & database connectivity:
   ```bash
   curl http://localhost:8000/api/health
   ```
5. Run backend tests:
   ```bash
   cd backend
   pytest
   ```
6. Alembic migrations (from `backend/`):
   ```bash
   alembic current
   alembic upgrade head
   ```
7. Seed synthetic sample onboarding cases (after running migrations):
   ```bash
   python database/seed.py
   ```

### Onboarding Case Endpoints (Phase 3)

- `POST /api/onboarding-cases` — Create a synthetic onboarding case
- `POST /api/onboarding-cases/upload` — Upload and validate a synthetic case JSON file
- `GET /api/onboarding-cases` — List onboarding cases
- `GET /api/onboarding-cases/{id}` — Get full case details
- `PUT /api/onboarding-cases/{id}` — Update an onboarding case
- `DELETE /api/onboarding-cases/{id}` — Delete an onboarding case

### Specialised AI Agents (Phase 4)

All 4 agents live in `backend/app/agents/`, use the official `google-genai` SDK (`GEMINI_API_KEY`, `GEMINI_MODEL`), load system prompts from `prompts/`, validate I/O with Pydantic v2 schemas in `backend/app/schemas/agents.py`, and enforce timeouts, bounded retries, and execution metadata recording:

1. `DocumentCompletenessAgent`
2. `IdentityConsistencyAgent`
3. `RiskIndicatorAgent`
4. `RecommendationAgent` (`APPROVE`, `REJECT`, `REFER_FOR_MANUAL_REVIEW`)

### Supervisor Orchestration & Autonomy Modes (Phases 5–6)

- `POST /api/onboarding-cases/{case_id}/review` — Runs `OnboardingSupervisor` (`backend/app/orchestration/supervisor.py`), executing the 3 upstream analysis agents concurrently, validating outputs, gating `RecommendationAgent`, persisting `ReviewRun`, `AgentExecution` trace, and `AuditEvent` records, and enforcing `HUMAN_APPROVAL_REQUIRED` / `HUMAN_REVIEW_ON_EXCEPTION`.
- `POST /api/reviews/{review_id}/approve` — Record human approval separately from AI recommendation.
- `POST /api/reviews/{review_id}/reject` — Record human rejection (with optional `override_reason`).
- `POST /api/reviews/{review_id}/request-manual-review` — Route a review to manual review.
- `GET /api/reviews/{review_id}/trace` — Workflow timeline, agent execution telemetry (`model_name`, `token_usage`, retries, duration), and I/O summaries.
- `GET /api/reviews/{review_id}/audit` — Audit events for a specific review run.
- `GET /api/onboarding-cases/{case_id}/history` — Consolidated review runs and audit history for a case.

### Frontend Dashboard (Phase 7 — JavaScript Only)

From `frontend/`:
```bash
npm install
npm run dev
```
The Vite dev server runs at `http://localhost:5173` and proxies `/api` requests to the FastAPI backend (`http://localhost:8000`).

See [docs/architecture.md](docs/architecture.md) for detailed architecture documentation.
