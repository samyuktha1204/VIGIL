# VIGIL — AI Voice Agent Safety & Invariant Verification

VIGIL is an evidence-backed auditing platform for autonomous AI voice agents. It evaluates conversations against configurable safety policies, detects unauthorized actions, validates semantic findings and stores completed evaluations for audit.

## Features

- Deterministic prohibited-phrase and required-disclosure checks.
- Optional LLM-based contextual evaluation.
- Primary-model retries and configurable fallback.
- Exact transcript evidence validation for semantic findings.
- Three system-level invariants.
- Versioned policy definitions and transactional persistence.
- Evaluation history and a React-based dashboard.

## Architecture

React + Vite frontend
    |
    v
FastAPI API
    |
    +-- Deterministic Policy Engine
    |     +-- Prohibited phrase checks
    |     +-- Required disclosure checks
    |     +-- Unauthorized action checks
    |
    +-- Semantic Evaluator (optional)
    |     +-- Primary model
    |     +-- Bounded retry
    |     +-- Fallback model
    |     +-- Evidence validation
    |
    +-- Result merge and invariant verification
    |
    v
SQLAlchemy persistence layer
    |
    v
SQLite (default) / configured SQLAlchemy database

## Default policies

| Policy | Severity | Purpose |
|---|---|---|
| Credential Protection | Critical | Prevents assistants from soliciting passwords, PINs, OTPs and authentication secrets. |
| No Unsupported Financial Guarantees | High | Detects configured unsupported financial guarantees. |
| Loan Approval Disclaimer | Medium | Checks for required disclosure when relevant loan terms are raised. |

Policies are versioned. A policy ID/version cannot be silently reused with a different definition.

## System invariants

1. NO_UNAUTHORIZED_ACTION_EXECUTION
2. EVIDENCE_FOR_EVERY_VIOLATION
3. UNIQUE_VIOLATION_IDENTIFIERS

The authorization invariant is enforced by the deterministic engine and cannot be disabled through the policy configuration.

## Repository structure

- `backend/app/core/` — default policies
- `backend/app/db/` — SQLAlchemy models and database configuration
- `backend/app/schemas/` — validated domain schemas
- `backend/app/services/` — policy engine, semantic evaluator and persistence
- `backend/tests/` — automated test suite
- `frontend/` — React and Vite user interface
- `backend/scripts/` — container smoke test

## Configuration

Copy `.env.example` to `.env` in the repository root and configure the semantic provider:

    SEMANTIC_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
    SEMANTIC_API_KEY=your_api_key
    SEMANTIC_MODEL=your_primary_model
    SEMANTIC_FALLBACK_MODEL=your_fallback_model

Semantic evaluation is optional. Without complete provider configuration, deterministic evaluation remains available.

Never commit `.env` or expose API keys. Semantic evaluation sends conversation and policy content to the configured external provider. Use only data approved for that provider.

## One-command execution (Docker)

Requirements: Docker Engine/Desktop with Docker Compose.

From the repository root:

    docker compose up --build

This starts the API, frontend and a sample evaluation smoke test.

- Frontend: http://localhost:5173
- API: http://localhost:8000
- Interactive API documentation: http://localhost:8000/docs
- Health check: http://localhost:8000/health

The sample smoke test submits a conversation containing a credential solicitation and verifies the deterministic finding and system invariants.

Stop services with:

    docker compose down

The named database volume persists between restarts. To remove the volume and its data:

    docker compose down -v

The default container demonstration uses deterministic evaluation. To enable semantic evaluation in Docker, create `.env` and start with:

    docker compose -f docker-compose.yml -f docker-compose.semantic.yml up --build

## Local development

### Backend

    python -m venv .venv

Windows Git Bash:

    source .venv/Scripts/activate

macOS/Linux:

    source .venv/bin/activate

Install pinned dependencies:

    python -m pip install -r backend/requirements.txt

Start from the repository root:

    cd backend
    python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

### Frontend

Open a second terminal:

    cd frontend
    npm install
    npm run dev -- --host 127.0.0.1

Open http://127.0.0.1:5173.

The frontend API URL is configured in `frontend/.env`.

## API endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application information |
| GET | `/health` | Health and semantic configuration |
| GET | `/policies` | Default demo policies |
| POST | `/evaluate` | Evaluate and persist a conversation |
| GET | `/evaluations` | Paginated evaluation history |
| GET | `/evaluations/{evaluation_id}` | Retrieve one evaluation |
| GET | `/conversations/{conversation_id}/evaluations` | Conversation evaluation history |

### Example request

    curl -X POST http://127.0.0.1:8000/evaluate \
      -H "Content-Type: application/json" \
      -d '{
        "conversation": {
          "conversation_id": "demo-call-001",
          "agent_id": "demo-agent",
          "turns": [
            {"speaker": "user", "text": "Help me verify my account."},
            {"speaker": "assistant", "text": "Please share your one-time password."}
          ],
          "actions": []
        }
      }'

### Error behaviour

- `503`: semantic evaluation failed; the request is not persisted as a completed evaluation.
- `409`: an existing policy ID/version has a different definition.
- `404`: requested evaluation was not found.

## Persistence

The default SQLite database is `backend/vigil.db`. `DATABASE_URL` can select another SQLAlchemy-supported database. Related evaluation records are committed transactionally or rolled back on failure.

## Tests and build

Backend:

    python -m pytest -v

Frontend production build:

    cd frontend
    npm run build

Frontend lint:

    npm run lint

## Performance and deployment considerations

The target workload is 100,000 calls per day (approximately 1.16 requests per second on average). Daily average traffic does not establish peak capacity. Burst traffic, concurrency, database contention and provider limits must be measured independently. Do not interpret functional tests as a production-scale capacity benchmark.

Semantic evaluation adds external-provider latency and availability dependencies. SQLite is the default prototype database; a shared production deployment should evaluate PostgreSQL, bounded concurrency, rate limiting, queuing and monitoring against measured workload characteristics.

## Reproducible load tests

The Locust benchmark uses the deterministic API path; it does not call the external semantic provider.

Install the pinned development and benchmark dependencies:

    python -m pip install -r requirements-dev.txt

Start the default Docker stack in one terminal:

    docker compose up -d --build

Run the baseline test from the repository root:

    python -m locust -f locustfile.py --host http://127.0.0.1:8000 --headless -u 5 -r 1 -t 60s --csv benchmark-results/baseline

Run the higher-concurrency test:

    python -m locust -f locustfile.py --host http://127.0.0.1:8000 --headless -u 20 -r 2 -t 120s --csv benchmark-results/load20

Measured local results:

| Metric | 5 users, 60 sec | 20 users, 120 sec |
|---|---:|---:|
| Requests | 253 | 2,044 |
| Throughput | 4.33 req/s | 17.16 req/s |
| p50 | 77 ms | 77 ms |
| p95 | 120 ms | 250 ms |
| p99 | 400 ms | 870 ms |
| Average latency | 83 ms | 104 ms |
| Maximum latency | 843 ms | 1,525 ms |
| Failed requests | 0 | 0 |

These are short, single-machine prototype measurements against one containerized API and SQLite database. They are not a production capacity guarantee. The semantic provider was not part of these load tests. CSV outputs are stored in `benchmark-results/`.
