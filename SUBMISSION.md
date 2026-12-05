# Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** [Full Name]  
**Institution & Roll Identifier:** Madras Institute of Technology, Chennai | [Roll Number]  
**GitHub Repository Link:** [Repository URL]  
**Target Commit Hash:** [Final 7–40 character SHA]

## 1. Problem Definition

Autonomous voice agents must be continuously audited for policy violations and safety breaches at a target scale of 100,000 daily calls. VIGIL evaluates conversation transcripts and action events, reports evidence-backed violations, checks system invariants and persists completed evaluations.

## 2. Solution Approach with Use Case

A conversation is submitted through the dashboard or API. The deterministic engine checks configured policies and action events. When configured, semantic analysis examines contextual behaviour that exact phrase matching may miss. Results are merged, validated and persisted. Users can inspect violations, supporting evidence, invariant outcomes and evaluation history.

Deterministic checks are retained for predictable policy boundaries. Semantic analysis is supplemental because external model calls introduce latency, cost and availability dependencies.

## 3. User Interface

A React/Vite dashboard provides a scenario evaluation interface, policy visibility, evaluation results, evidence and evaluation history. FastAPI exposes the corresponding JSON API.

## 4. System Architecture & Technical Approach

The backend uses FastAPI, Pydantic schemas and SQLAlchemy. The deterministic policy engine checks prohibited phrases, required disclosures and unauthorized executed actions. The semantic evaluator uses an OpenAI-compatible chat-completions endpoint with bounded retries and an optional fallback model.

Semantic findings are accepted only when they reference an enabled policy, meet the confidence threshold, identify an applicable speaker and quote text present in the original transcript. SQLite is the default persistence layer. Evaluation, policy snapshots, violations, evidence and audit events are committed transactionally.

## 5. Invariants, Concurrency & Edge Conditions

The system verifies:
- NO_UNAUTHORIZED_ACTION_EXECUTION
- EVIDENCE_FOR_EVERY_VIOLATION
- UNIQUE_VIOLATION_IDENTIFIERS

Tests cover disabled policies, user-versus-assistant attribution, missing disclosures, authorized and unauthorized actions, deterministic identifiers, semantic evidence validation and provider failure handling. Semantic provider failure does not create a completed evaluation.

## 6. Empirical Benchmarks & Performance Metrics

**Benchmark results must be inserted after the load-test run. Do not treat the daily average of approximately 1.16 calls/second as measured capacity.**

Environment: [CPU, RAM, OS, Python version, database and test configuration]. Results: [requests/second, p50, p95 and p99 latency, error rate, concurrency and test duration]. Report deterministic and semantic workloads separately, and include burst results.

## 7. Trade-Off Analysis & Scalability Limits

Synchronous evaluation keeps the prototype straightforward but holds a request open during external semantic analysis. SQLite simplifies local execution but can become a write-contention bottleneck. At higher throughput, measure and consider PostgreSQL, bounded worker concurrency, asynchronous job processing, rate limits, queue-based ingestion and provider circuit breaking. Select changes based on benchmark evidence rather than assumed capacity.

## 8. AI Assistance Audit Log

ChatGPT was used for development assistance, code and test drafting, debugging and documentation. Gemini was used as the configured runtime semantic-analysis provider.

An initial semantic prompt missed an assistant request for a six-digit authentication code. The false negative was diagnosed by testing a concrete transcript. The policy was strengthened with explicit semantic guidance, and the evaluator retained exact-quotation, policy and speaker validation before accepting a model finding.

**Verification performed:** 29 backend tests passed; the frontend TypeScript/Vite production build passed; a live semantic evaluation detected a credential-solicitation attempt using the fallback model. These are functional checks, not a substitute for the workload benchmarks above.
