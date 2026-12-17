# System Architecture

## 1. High-Level Overview

The **Multi-Agent Onboarding Case Reviewer** separates presentation, API/orchestration, persistence, and LLM reasoning into distinct layers:

```text
React.js Frontend (JavaScript + Tailwind CSS)
        │  HTTP / JSON
        ▼
Python FastAPI Backend
        ├── Routers (API endpoints)
        ├── Services (Case management, audit history, human approval)
        ├── Custom Python Supervisor (Orchestration, retries, trace)
        │       ├── Document Completeness Agent  ──▶ Gemini API (Pydantic I/O)
        │       ├── Identity Consistency Agent   ──▶ Gemini API (Pydantic I/O)
        │       ├── Risk Indicator Agent         ──▶ Gemini API (Pydantic I/O)
        │       └── Recommendation Agent         ──▶ Gemini API (Pydantic I/O)
        └── SQLAlchemy ORM + Alembic
                │
                ▼
        PostgreSQL Database
```

---

## 2. Frontend / Backend Separation

- **Frontend (`frontend/`)**: Single-page React.js application written strictly in **JavaScript** (`.js` / `.jsx`, no TypeScript) and styled with **Tailwind CSS**. Responsible for case creation/selection/JSON upload, displaying customer details, triggering workflows, visualizing agent findings, execution traces, recommendations, audit history, and human approval controls.
- **Backend (`backend/`)**: Stateless REST API built with **FastAPI**. Owns all business logic, validation, database access, agent orchestration, and Gemini API calls.

---

## 3. Python FastAPI Backend

The backend is organized into modular packages under `backend/app/`:
- `core/`: Configuration (`pydantic-settings`), environment loading, and structured logging.
- `models/`: SQLAlchemy ORM table definitions.
- `schemas/`: Pydantic models for API contracts and strict agent input/output validation.
- `routers/`: Thin HTTP endpoints delegating to services and the supervisor.
- `services/`: Case lifecycle, synthetic JSON ingestion, audit logging, and human approval recording.
- `agents/`: Independent specialised agent implementations.
- `orchestration/`: Custom Python supervisor coordinating agent execution.

---

## 4. PostgreSQL Database

- **PostgreSQL** serves as the system of record for synthetic onboarding cases, agent run findings, execution traces, recommendations, human approval decisions, and audit history.
- **SQLAlchemy ORM** manages database models and sessions.
- **Alembic** manages schema migrations reproducibly.

---

## 5. Gemini LLM Integration

- Uses the official **Google Gemini API** (`google-genai`).
- Every agent call uses **Pydantic** schemas to enforce structured inputs and validated structured outputs.
- Prompt templates are stored cleanly under `prompts/` for traceability and versioning.

---

## 6. Specialised Agents

Each agent has a single, independent responsibility and **must not** directly modify onboarding case records or execute external/banking actions:

1. **Document Completeness Agent**: Checks whether required synthetic KYC/onboarding documents are present, readable, and non-expired.
2. **Identity Consistency Agent**: Compares names, dates of birth, addresses, and identifiers across synthetic case fields and documents.
3. **Risk Indicator Agent**: Identifies synthetic risk factors (e.g., mismatched jurisdictions, high-risk indicators, unusual profile attributes).
4. **Recommendation Agent**: Aggregates outputs from the three upstream agents to produce a structured recommendation (`APPROVE`, `REJECT`, or `ESCALATE`) with a clear explanation. It never executes banking actions.

---

## 7. Custom Python Supervisor Orchestration

The supervisor in `backend/app/orchestration/` controls the entire workflow:
- Executes agents in a deterministic sequence (upstream analysis agents followed by the Recommendation Agent).
- Validates every agent's input and output via Pydantic.
- Handles agent failures, timeouts, and configurable retries.
- Records a step-by-step **execution trace** (timings, statuses, retries, errors) and persists findings via services.
- Keeps LLM recommendations strictly separate from human approval records.

---

## 8. Autonomy Modes

1. **`HUMAN_APPROVAL_REQUIRED`**:
   - The supervisor runs all agents and generates a recommendation, then places the case in a pending human review state.
   - Final case status changes only after an explicit human approval/rejection action.
2. **`HUMAN_REVIEW_ON_EXCEPTION`**:
   - The supervisor evaluates agent findings, risk indicators, and execution health.
   - If any agent fails, flags an exception, or produces a high-risk/uncertain outcome, the case is escalated for human review.
   - Even when no exceptions are raised, LLM recommendations remain distinct from human approval actions in the audit trail.
