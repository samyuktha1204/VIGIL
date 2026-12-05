# Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Samyuktha R
**Institution & Roll Identifier:** Madras Institute of Technology, Chennai | 2023503022
**GitHub Repository:** https://github.com/samyuktha1204/VIGIL
**Target Commit Hash:** Supplied separately in the final submission.

## 1. Problem Definition

Autonomous voice agents require continuous auditing for policy violations and safety breaches at a target scale of 100,000 daily calls. VIGIL evaluates conversation transcripts and action events, identifies evidence-backed violations, verifies system invariants and stores evaluation results.

## 2. Solution Approach with Use Case

Users submit conversations through the dashboard or API. A deterministic engine checks configured policies and action events. Optional semantic analysis detects contextual violations that exact phrase matching may miss. Results are validated, combined and persisted.

Example: when an assistant requests a customer's one-time password, VIGIL detects the credential-solicitation attempt and records supporting transcript evidence.

Deterministic checks provide predictable results; semantic analysis adds contextual coverage but introduces external-provider latency, cost and availability dependencies.

## 3. User Interface

A React/Vite dashboard provides scenario evaluation, policy visibility, violation evidence and evaluation history. FastAPI exposes the corresponding JSON API.

## 4. System Architecture & Technical Approach

The backend uses FastAPI, Pydantic and SQLAlchemy. Its deterministic policy engine checks prohibited phrases, required disclosures and unauthorized executed actions.

The semantic evaluator uses an OpenAI-compatible chat-completions endpoint with bounded retries and an optional fallback model. Findings must reference an enabled policy, meet the confidence threshold, identify an applicable speaker and quote text present in the original transcript.

SQLite provides persistence. Docker Compose runs the API, frontend and smoke-test workflow.

## 5. Invariants, Concurrency & Edge Conditions

VIGIL verifies:
- NO_UNAUTHORIZED_ACTION_EXECUTION
- EVIDENCE_FOR_EVERY_VIOLATION
- UNIQUE_VIOLATION_IDENTIFIERS

Tests cover policy enablement, speaker attribution, disclosure timing, authorized and unauthorized actions, duplicate findings, semantic evidence validation and provider failures.

Disclosure checks evaluate the relevant exchange after a triggering user turn, preventing earlier disclosures from incorrectly satisfying later requirements.

## 6. Empirical Benchmarks & Performance Metrics

**Environment:** Windows 11, Intel Core i5-1335U, 8 GB RAM, Python 3.14, Docker Desktop and SQLite. Locust 2.48.0 tested the containerized deterministic API at 127.0.0.1:8000.

The semantic provider was excluded from these load tests.

| Metric | 5 users | 20 users |
|---|---:|---:|
| Duration | 60 sec | 120 sec |
| Requests | 253 | 2,044 |
| Throughput | 4.33 req/s | 17.16 req/s |
| p50 | 77 ms | 77 ms |
| p95 | 120 ms | 250 ms |
| p99 | 400 ms | 870 ms |
| Average latency | 83 ms | 104 ms |
| Maximum latency | 843 ms | 1,525 ms |
| Error rate | 0% | 0% |

100,000 calls/day averages approximately 1.16 calls/second. Measured local throughput exceeds this average, but does not establish production capacity, peak traffic handling, long-duration stability or semantic-provider throughput. Raw Locust CSV results are in `benchmark-results/`.

## 7. Trade-off Analysis & Scalability Limits

At 10x the target workload, VIGIL would need to process approximately 1,000,000 calls/day, or 11.57 calls/second on average. The local 20-user deterministic test measured 17.16 requests/second over two minutes, but does not prove sustained 10x capacity or peak-hour performance.

Likely bottlenecks are SQLite write contention during concurrent persistence, synchronous requests waiting for semantic-provider responses, and external provider rate limits and latency. The next scale step is to benchmark PostgreSQL, bounded worker concurrency and queued semantic jobs, then measure peak traffic and provider limits. The current single-instance prototype does not establish distributed production capacity.
## 8. AI Assistance Audit Log

ChatGPT assisted with development, debugging, tests and documentation. Gemini was used as the runtime semantic-analysis provider.

An initial semantic prompt missed an assistant request for a six-digit authentication code. Testing exposed the false negative; policy guidance was strengthened, while exact-quotation, policy and speaker validation were retained.

Code review also exposed a disclosure-timing flaw: an earlier disclosure could satisfy a later trigger. The logic was revised to evaluate each relevant exchange, and regression tests were added.

**Verification:** 39 backend tests passed; the frontend TypeScript/Vite production build passed; a live semantic evaluation detected credential solicitation using the fallback model; Docker Compose smoke testing passed with all three invariants. These checks do not constitute production-scale validation.
