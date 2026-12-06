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

## Architecture and Evaluation Flow

```mermaid
flowchart TD
    U[Evaluator] --> UI[React and Vite Dashboard]
    UI --> API[FastAPI API]
    API --> V[Pydantic Request Validation]
    V --> D[Deterministic Policy Engine]
    V --> S[Optional Semantic Evaluator]
    S <--> L[External Gemini Model API]
    D --> M[Merge and Validate Findings]
    S --> M
    M --> I[Verify System Invariants]
    I --> P[SQLAlchemy Transaction]
    P --> DB[(SQLite Database)]
    DB --> API
    API --> UI
```

The deterministic engine checks prohibited phrases, required disclosures and unauthorized executed actions. The optional semantic evaluator provides contextual analysis. Findings are validated before merging and persistence.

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

    VIGIL/
    ├── README.md
    ├── SUBMISSION.md
    ├── Dockerfile
    ├── requirements.txt
    ├── requirements-dev.txt
    ├── pytest.ini
    ├── src/app/       - Modular backend application
    ├── tests/         - Automated test suite
    ├── scripts/       - Container smoke test
    ├── frontend/      - React/Vite dashboard
    ├── benchmark-results/
    ├── locustfile.py
    ├── locustfile_10x.py
    ├── docker-compose.yml
    └── docker-compose.semantic.yml

The backend is modularised under src/app/. Automated tests are in the root tests/ directory, and the container smoke test is in scripts/.
## Configuration

Copy `.env.example` to `.env` in the repository root and configure the semantic provider:

    SEMANTIC_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
    SEMANTIC_API_KEY=your_api_key
    SEMANTIC_MODEL=gemini-3.8-flash
    SEMANTIC_FALLBACK_MODEL=gemini-3.5-flash-lite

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

    python -m pip install -r requirements.txt

Start from the repository root:

    python -m uvicorn app.main:app --app-dir src --reload --host 127.0.0.1 --port 8000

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

The default SQLite database is `vigil.db`. `DATABASE_URL` can select another SQLAlchemy-supported database. Related evaluation records are committed transactionally or rolled back on failure.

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

## Reproducible Load Tests

Locust measures the deterministic evaluation and persistence path. The external semantic provider is excluded.

Install dependencies:

    python -m pip install -r requirements-dev.txt

Start the application:

    docker compose up -d --build

Baseline test:

    python -m locust -f locustfile.py --host http://127.0.0.1:8000 --headless -u 5 -r 1 -t 60s --csv benchmark-results/baseline

Higher-concurrency test:

    python -m locust -f locustfile.py --host http://127.0.0.1:8000 --headless -u 20 -r 2 -t 120s --csv benchmark-results/load20

Controlled 10x average-rate test:

    python -m locust -f locustfile_10x.py --host http://127.0.0.1:8000 --headless -u 5 -r 1 -t 300s --csv benchmark-results/target10x

### Measured Results

| Metric | Baseline | Higher concurrency | 10x average-rate |
|---|---:|---:|---:|
| Users | 5 | 20 | 5 |
| Duration | 60 s | 120 s | 300 s |
| Requests | 253 | 2,044 | 3,543 |
| Throughput | 4.33 req/s | 17.16 req/s | 11.93 req/s |
| Average latency | 83 ms | 104 ms | 73 ms |
| p50 | 77 ms | 77 ms | 72 ms |
| p95 | 120 ms | 250 ms | 110 ms |
| p99 | 400 ms | 870 ms | 160 ms |
| Maximum latency | 843 ms | 1,525 ms | 530 ms |
| Failed requests | 0 | 0 | 0 |

The target of 100,000 calls/day averages approximately 1.16 requests/second. Ten times this average is approximately 11.57 requests/second. The controlled test sustained 11.93 requests/second for five minutes.

These are local, single-instance measurements, not proof of full-day endurance, peak-hour capacity, distributed scaling or semantic-provider throughput. The Locust task also validates the expected credential violation, all three invariants and persisted evaluation ID.

CSV results are stored in `benchmark-results/`.