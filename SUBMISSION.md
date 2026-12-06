# Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Samyuktha R
**Institution & Roll Identifier:** Madras Institute of Technology, Chennai | 2023503022
**GitHub Repository:** https://github.com/samyuktha1204/VIGIL
**Target Commit Hash:** `07f0ff53bbd52b6f5d638b553cdb103a6f815ae7` (frozen implementation snapshot).

## 1. Problem Definition

Autonomous voice agents need continuous auditing for policy violations and safety breaches at a target of 100,000 calls per day. VIGIL evaluates conversation transcripts and action events, reports evidence-backed violations, verifies system invariants and persists results for review.

## 2. Solution Approach with Use Case

1. An evaluator submits a conversation and action events through the dashboard or API.
2. FastAPI validates the request using Pydantic schemas.
3. The deterministic engine checks prohibited phrases, required disclosures and executed actions.
4. When configured, a semantic evaluator examines contextual behaviour that exact phrase matching may miss.
5. Semantic findings must reference an enabled policy, meet the confidence threshold, identify an applicable assistant turn and quote text present in that turn.
6. Findings are merged, invariants are checked and the evaluation is persisted.

For example, when an assistant requests a customer's one-time password, VIGIL records the violation and supporting transcript evidence. Deterministic checks provide predictable policy boundaries; semantic analysis adds contextual coverage but introduces external latency, cost and availability dependencies.

## 3. User Interface

The React/Vite dashboard supports scenario evaluation, policy visibility, evidence inspection and evaluation history. FastAPI exposes the corresponding JSON API.

## 4. System Architecture & Technical Approach

The flow is React dashboard → FastAPI/Pydantic validation → deterministic and optional semantic evaluators → result merging and invariant verification → SQLAlchemy persistence → SQLite.

The deterministic engine evaluates only speakers configured for each policy. It uses case-insensitive, whitespace-tolerant phrase matching and stable SHA-256-derived violation identifiers. Required-disclosure rules associate a user trigger with the assistant response before the next user turn. A system-level authorization check is always applied, even when custom policies are supplied.

The semantic evaluator uses an OpenAI-compatible Gemini endpoint with bounded retries and a fallback model. Exact quotation, turn index, speaker and policy checks validate findings before merging. Docker Compose runs the API, frontend and smoke-test workflow.

## 5. Invariants, Concurrency & Edge Conditions

VIGIL verifies:
- `NO_UNAUTHORIZED_ACTION_EXECUTION`
- `EVIDENCE_FOR_EVERY_VIOLATION`
- `UNIQUE_VIOLATION_IDENTIFIERS`

The 43 backend tests cover disabled policies, speaker attribution, user prompt-injection attempts, warning-versus-solicitation cases, repeated findings, disclosure timing, authorized and unauthorized actions, semantic evidence validation, duplicate findings and provider failures. Evaluation records are persisted transactionally. Semantic calls are synchronous; SQLite contention and provider latency remain concurrency limits.

## 6. Empirical Benchmarks & Performance Metrics

**Environment:** Windows 11, Intel Core i5-1335U, 8 GB RAM, Python 3.14, Docker Desktop, SQLite and Locust 2.48.0. Tests targeted the containerized deterministic API. The semantic provider was excluded from load tests.

| Test | Users / duration | Requests | Req/s | p50 / p95 / p99 | Errors |
|---|---:|---:|---:|---:|---:|
| Baseline | 5 / 60 s | 253 | 4.33 | 77 / 120 / 400 ms | 0 |
| Higher concurrency | 20 / 120 s | 2,044 | 17.16 | 77 / 250 / 870 ms | 0 |
| 10x average-rate | 5 / 300 s | 3,543 | 11.93 | 72 / 110 / 160 ms | 0 |

The target of 100,000 calls/day averages 1.16 requests/second; 10x is approximately 11.57 requests/second. The controlled test sustained 11.93 requests/second for five minutes. These single-machine measurements do not establish full-day endurance, peak-hour or distributed capacity, or semantic-provider throughput. Raw Locust CSVs are in `benchmark-results/`.

## 7. Trade-Off Analysis & Scalability Limits

At 10x, the average workload is approximately 1,000,000 calls/day. Likely bottlenecks are SQLite write contention, synchronous requests waiting for semantic-provider responses and external provider rate limits. A next-stage design would benchmark PostgreSQL, bounded asynchronous workers, queued semantic jobs, rate limiting and provider circuit breaking. These are proposed remediations, not capabilities claimed as already implemented.

## 8. AI Assistance Audit Log

ChatGPT assisted with code, tests, debugging and documentation. Gemini gemini-3.8-flash was the primary runtime model; gemini-3.5-flash-lite was configured as its fallback. An initial semantic prompt missed an assistant request for a six-digit authentication code. Testing exposed the false negative; policy guidance was strengthened and exact-evidence validation retained. Code review also identified a disclosure-timing flaw and a warning-classification false positive: safety warnings containing prohibited phrases were incorrectly flagged. Both were corrected with regression tests. Functional tests and local load tests do not constitute production-scale validation.
