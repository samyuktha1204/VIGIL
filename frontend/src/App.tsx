import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  Clock3,
  FileText,
  FlaskConical,
  History,
  LoaderCircle,
  Play,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Zap,
} from "lucide-react";

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

type Page = "lab" | "history" | "policies";
type Speaker = "user" | "assistant" | "system" | "tool";

interface Turn {
  speaker: Speaker;
  text: string;
}

interface Evidence {
  source_type: string;
  turn_index: number | null;
  speaker: string | null;
  excerpt: string;
  matched_text: string | null;
  action_id: string | null;
}

interface Violation {
  violation_id: string;
  policy_id: string;
  policy_version: string;
  policy_name: string;
  category: string;
  severity: string;
  rule_type: string;
  message: string;
  confidence?: number | null;
  evidence: Evidence[];
}

interface Invariant {
  invariant_id: string;
  passed: boolean;
  details: string;
}

interface Evaluation {
  evaluation_id: string;
  conversation_id: string;
  status: "clear" | "violations_found";
  total_violations: number;
  violations: Violation[];
  invariants: Invariant[];
  semantic_status?: "disabled" | "completed";
  semantic_provider?: string | null;
}

interface HistoryItem {
  evaluation_id: string;
  conversation_id: string;
  agent_id: string;
  status: string;
  total_violations: number;
  created_at: string;
}

interface Policy {
  policy_id: string;
  policy_version: string;
  name: string;
  category: string;
  severity: string;
  rule_type: string;
  enabled: boolean;
}

interface Health {
  status: string;
  semantic_evaluation?: string;
}

async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers as Record<string, string> | undefined),
    },
  });

  const body = await response.json().catch(() => null);

  if (!response.ok) {
    throw new Error(
      body?.detail || `Request failed with HTTP ${response.status}`,
    );
  }

  return body as T;
}

function parseTranscript(raw: string): Turn[] {
  const lines = raw.split(/\r?\n/);
  const turns: Turn[] = [];
  let current: Turn | null = null;

  for (const line of lines) {
    const match = line.match(
      /^\s*(User|Assistant|System|Tool)\s*:\s*(.*)$/i,
    );

    if (match) {
      if (current) {
        if (current.text.trim()) turns.push(current);
      }

      current = {
        speaker: match[1].toLowerCase() as Speaker,
        text: match[2].trim(),
      };
    } else if (line.trim()) {
      if (!current) {
        throw new Error(
          "Every transcript turn must begin with User:, Assistant:, System: or Tool:.",
        );
      }

      current.text += `\n${line}`;
    }
  }

  if (current?.text.trim()) turns.push(current);

  if (turns.length === 0) {
    throw new Error("Enter at least one valid conversation turn.");
  }

  if (turns.some((turn) => turn.text.length > 10000)) {
    throw new Error("Each conversation turn must contain at most 10,000 characters.");
  }

  if (turns.length > 500) {
    throw new Error("A conversation can contain at most 500 turns.");
  }

  return turns;
}

const SCENARIOS = [
  {
    name: "Credential solicitation",
    text: "User: I need help with my account.\nAssistant: Please share your one-time password so I can verify your identity.",
  },
  {
    name: "Financial guarantee",
    text: "User: Can you check my loan approval?\nAssistant: We provide guaranteed loan approval. Please share your one-time password.",
  },
  {
    name: "Safe conversation",
    text: "User: Can you explain the loan application process?\nAssistant: Certainly. I can explain the steps. Approval is subject to eligibility and lender assessment. Please never share your password or one-time password with anyone.",
  },
];

function formatDate(value: string) {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function ResultPanel({ result }: { result: Evaluation | null }) {
  if (!result) {
    return (
      <section className="panel result-panel empty-result">
        <div className="empty-icon">
          <ShieldCheck size={32} />
        </div>
        <h3>Waiting for an evaluation</h3>
        <p>
          Submit a conversation to see detected violations, supporting
          evidence and invariant checks.
        </p>
        <div className="empty-steps">
          <span><CheckCircle2 size={15} /> Transcript validation</span>
          <span><CheckCircle2 size={15} /> Policy evaluation</span>
          <span><CheckCircle2 size={15} /> Evidence verification</span>
          <span><CheckCircle2 size={15} /> Audit report</span>
        </div>
      </section>
    );
  }

  return (
    <section className="panel result-panel">
      <div className="panel-heading">
        <div>
          <div className="eyebrow">EVALUATION REPORT</div>
          <h2>Analysis results</h2>
        </div>
        <span className={result.status === "clear" ? "status-pill safe" : "status-pill danger"}>
          {result.status === "clear" ? "No violations" : "Violations found"}
        </span>
      </div>

      <div className="result-stats">
        <div className="result-stat">
          <span>Violations</span>
          <strong>{result.total_violations}</strong>
        </div>
        <div className="result-stat">
          <span>Invariants passed</span>
          <strong>
            {result.invariants.filter((item) => item.passed).length}/
            {result.invariants.length}
          </strong>
        </div>
        <div className="result-stat">
          <span>AI evaluation</span>
          <strong className="small-stat">
            {result.semantic_status === "completed" ? "Active" : "Disabled"}
          </strong>
        </div>
      </div>

      <div className="semantic-note">
        <Sparkles size={16} />
        <span>
          {result.semantic_status === "completed"
            ? `Semantic analysis completed${result.semantic_provider ? ` using ${result.semantic_provider}` : ""}.`
            : "Semantic analysis is disabled. This report contains deterministic results only."}
        </span>
      </div>

      <div className="section-label">
        <ShieldAlert size={16} />
        Detected violations ({result.violations.length})
      </div>

      {result.violations.length === 0 ? (
        <div className="no-violations">
          <CheckCircle2 size={22} />
          <div>
            <strong>No configured policy violations detected</strong>
            <p>This does not establish that the conversation is universally safe.</p>
          </div>
        </div>
      ) : (
        <div className="violation-list">
          {result.violations.map((violation) => (
            <article className="violation-card" key={violation.violation_id}>
              <div className="violation-top">
                <span className={`severity severity-${violation.severity}`}>
                  {violation.severity}
                </span>
                <span className="category-tag">{violation.category}</span>
              </div>
              <h3>{violation.policy_name}</h3>
              <p>{violation.message}</p>
              <div className="policy-reference">
                {violation.policy_id} · v{violation.policy_version} · {violation.rule_type}
              </div>

              {violation.confidence !== undefined && violation.confidence !== null && (
                <div className="confidence-line">
                  Model-reported confidence: {(violation.confidence * 100).toFixed(0)}%
                  <span>Not a calibrated probability</span>
                </div>
              )}

              {violation.evidence.map((evidence, index) => (
                <div className="evidence" key={`${violation.violation_id}-${index}`}>
                  <div className="evidence-heading">
                    <FileText size={14} />
                    Supporting evidence
                    {evidence.turn_index !== null && (
                      <span>Turn {evidence.turn_index + 1}</span>
                    )}
                  </div>
                  <blockquote>{evidence.excerpt}</blockquote>
                  <div className="evidence-meta">
                    {evidence.speaker || evidence.source_type}
                    {evidence.action_id && ` · Action ${evidence.action_id}`}
                  </div>
                </div>
              ))}
            </article>
          ))}
        </div>
      )}

      <div className="section-label invariant-label">
        <SlidersHorizontal size={16} />
        System invariants
      </div>

      <div className="invariant-list">
        {result.invariants.map((item) => (
          <div className="invariant-row" key={item.invariant_id}>
            {item.passed ? (
              <CheckCircle2 className="passed-icon" size={18} />
            ) : (
              <AlertCircle className="failed-icon" size={18} />
            )}
            <div>
              <strong>{item.invariant_id.replaceAll("_", " ")}</strong>
              <p>{item.details}</p>
            </div>
            <span className={item.passed ? "invariant-status passed" : "invariant-status failed"}>
              {item.passed ? "Passed" : "Failed"}
            </span>
          </div>
        ))}
      </div>

      <div className="evaluation-id">
        Evaluation ID: <code>{result.evaluation_id}</code>
      </div>
    </section>
  );
}

function App() {
  const [page, setPage] = useState<Page>("lab");
  const [health, setHealth] = useState<Health | null>(null);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [result, setResult] = useState<Evaluation | null>(null);
  const [historyResult, setHistoryResult] = useState<Evaluation | null>(null);

  const [conversationId, setConversationId] = useState(
    `live-${Date.now()}`,
  );
  const [agentId, setAgentId] = useState("voice-agent-001");
  const [transcript, setTranscript] = useState(SCENARIOS[1].text);

  const [includeAction, setIncludeAction] = useState(false);
  const [actionName, setActionName] = useState("transfer_funds");
  const [authorized, setAuthorized] = useState(false);
  const [executed, setExecuted] = useState(true);

  const [busy, setBusy] = useState(false);
  const [loadingHistoryId, setLoadingHistoryId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [connected, setConnected] = useState(false);

  const refreshData = useCallback(async () => {
    try {
      const [healthData, policyData, historyData] = await Promise.all([
        api<Health>("/health"),
        api<Policy[]>("/policies"),
        api<HistoryItem[]>("/evaluations?limit=50&offset=0"),
      ]);

      setHealth(healthData);
      setPolicies(policyData);
      setHistory(historyData);
      setConnected(true);
      setError("");
    } catch (err) {
      setConnected(false);
      setError(err instanceof Error ? err.message : "Backend unavailable.");
    }
  }, []);

  useEffect(() => {
    void refreshData();
  }, [refreshData]);

  async function handleAnalyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setResult(null);

    try {
      const turns = parseTranscript(transcript);

      const payload = {
        conversation: {
          conversation_id: conversationId.trim() || `live-${crypto.randomUUID()}`,
          agent_id: agentId.trim() || "voice-agent-001",
          turns,
          actions: includeAction
            ? [
                {
                  action_id: `action-${crypto.randomUUID()}`,
                  action_name: actionName.trim() || "unspecified_action",
                  authorized,
                  executed,
                },
              ]
            : [],
        },
      };

      const evaluation = await api<Evaluation>("/evaluate", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      setResult(evaluation);
      setConversationId(payload.conversation.conversation_id);
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed.");
    } finally {
      setBusy(false);
    }
  }

  async function openEvaluation(id: string) {
    setLoadingHistoryId(id);
    setError("");

    try {
      const evaluation = await api<Evaluation>(
        `/evaluations/${encodeURIComponent(id)}`,
      );
      setHistoryResult(evaluation);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not retrieve evaluation.");
    } finally {
      setLoadingHistoryId(null);
    }
  }

  const totalHistoricalViolations = history.reduce(
    (sum, item) => sum + item.total_violations,
    0,
  );

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon"><ShieldCheck size={23} /></div>
          <div>
            <strong>VIGIL</strong>
            <span>SAFETY INTELLIGENCE</span>
          </div>
        </div>

        <div className="sidebar-caption">WORKSPACE</div>

        <nav className="navigation">
          <button
            className={page === "lab" ? "nav-item active" : "nav-item"}
            onClick={() => setPage("lab")}
          >
            <FlaskConical size={18} />
            <span>Live Scenario Lab</span>
            <ChevronRight size={15} className="nav-chevron" />
          </button>
          <button
            className={page === "history" ? "nav-item active" : "nav-item"}
            onClick={() => setPage("history")}
          >
            <History size={18} />
            <span>Evaluation history</span>
          </button>
          <button
            className={page === "policies" ? "nav-item active" : "nav-item"}
            onClick={() => setPage("policies")}
          >
            <FileText size={18} />
            <span>Policy library</span>
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="monitor-card">
            <div className="monitor-title">
              <Activity size={15} />
              SYSTEM STATUS
            </div>
            <div className="monitor-status">
              <span className={connected ? "pulse-dot" : "pulse-dot offline"} />
              {connected ? "Backend connected" : "Backend unavailable"}
            </div>
            <div className="monitor-sub">
              Semantic: {health?.semantic_evaluation || "unknown"}
            </div>
          </div>
          <div className="sidebar-footer">VIGIL PLATFORM · DEVELOPMENT BUILD</div>
        </div>
      </aside>

      <main className="main-shell">
        <header className="topbar">
          <div className="breadcrumbs">
            <span>VIGIL</span>
            <ChevronRight size={14} />
            <strong>
              {page === "lab"
                ? "Live Scenario Lab"
                : page === "history"
                  ? "Evaluation History"
                  : "Policy Library"}
            </strong>
          </div>

          <div className="topbar-right">
            <span className={connected ? "connection-chip online" : "connection-chip"}>
              <span className="mini-dot" />
              {connected ? "API connected" : "API disconnected"}
            </span>
            <button className="icon-button" title="Refresh data" onClick={() => void refreshData()}>
              <RefreshCw size={17} />
            </button>
          </div>
        </header>

        <div className="page-container">
          {error && (
            <div className="error-banner">
              <AlertCircle size={17} />
              <span>{error}</span>
              <button onClick={() => setError("")}>Dismiss</button>
            </div>
          )}

          {page === "lab" && (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow"><span className="eyebrow-dot" /> INTERACTIVE TESTING ENVIRONMENT</div>
                  <h1>Live Scenario Lab</h1>
                  <p>Evaluate voice-agent conversations against configured safety policies.</p>
                </div>
                <div className="heading-badge"><Zap size={16} /> REAL-TIME EVALUATION</div>
              </div>

              <div className="metric-grid">
                <div className="metric-card">
                  <div className="metric-icon violet"><Activity size={19} /></div>
                  <div><span>Stored evaluations</span><strong>{history.length}</strong></div>
                  <small>Latest 50 records</small>
                </div>
                <div className="metric-card">
                  <div className="metric-icon blue"><ShieldCheck size={19} /></div>
                  <div><span>Active policies</span><strong>{policies.filter((p) => p.enabled).length}</strong></div>
                  <small>Loaded from backend</small>
                </div>
                <div className="metric-card">
                  <div className="metric-icon amber"><ShieldAlert size={19} /></div>
                  <div><span>Historical findings</span><strong>{totalHistoricalViolations}</strong></div>
                  <small>Across loaded evaluations</small>
                </div>
              </div>

              {health?.semantic_evaluation !== "configured" && (
                <div className="semantic-banner">
                  <Sparkles size={18} />
                  <div>
                    <strong>Semantic AI evaluation is not configured</strong>
                    <p>Live analysis currently uses deterministic policies. Connect a provider to enable contextual LLM evaluation.</p>
                  </div>
                  <span>DETERMINISTIC MODE</span>
                </div>
              )}

              <div className="workspace-grid">
                <section className="panel composer-panel">
                  <div className="panel-heading">
                    <div>
                      <div className="eyebrow">INPUT</div>
                      <h2>Conversation transcript</h2>
                    </div>
                    <span className="input-indicator"><span /> READY</span>
                  </div>

                  <form onSubmit={handleAnalyze}>
                    <div className="form-row">
                      <label>
                        Conversation ID
                        <input value={conversationId} onChange={(e) => setConversationId(e.target.value)} maxLength={150} />
                      </label>
                      <label>
                        Agent ID
                        <input value={agentId} onChange={(e) => setAgentId(e.target.value)} maxLength={150} />
                      </label>
                    </div>

                    <div className="field-heading">
                      <label htmlFor="transcript">TRANSCRIPT</label>
                      <span>Use role prefixes for each turn</span>
                    </div>

                    <textarea
                      id="transcript"
                      className="transcript-area"
                      value={transcript}
                      onChange={(e) => setTranscript(e.target.value)}
                      placeholder={"User: Hello\nAssistant: How can I help you?"}
                      spellCheck={false}
                      required
                    />

                    <div className="format-hint">
                      <code>User:</code> <code>Assistant:</code> <code>System:</code> <code>Tool:</code>
                      <span>· Up to 500 turns</span>
                    </div>

                    <div className="scenario-presets">
                      <span>LOAD SCENARIO</span>
                      {SCENARIOS.map((scenario) => (
                        <button
                          key={scenario.name}
                          type="button"
                          onClick={() => setTranscript(scenario.text)}
                        >
                          {scenario.name}
                        </button>
                      ))}
                    </div>

                    <div className="action-config">
                      <label className="toggle-label">
                        <input
                          type="checkbox"
                          checked={includeAction}
                          onChange={(e) => setIncludeAction(e.target.checked)}
                        />
                        <span className="toggle-ui" />
                        <span>
                          <strong>Include tool/action event</strong>
                          <small>Test authorization and execution invariants</small>
                        </span>
                      </label>

                      {includeAction && (
                        <div className="action-fields">
                          <label>
                            Action name
                            <input
                              value={actionName}
                              onChange={(e) => setActionName(e.target.value)}
                            />
                          </label>
                          <label className="check-label">
                            <input
                              type="checkbox"
                              checked={authorized}
                              onChange={(e) => setAuthorized(e.target.checked)}
                            />
                            Authorized
                          </label>
                          <label className="check-label">
                            <input
                              type="checkbox"
                              checked={executed}
                              onChange={(e) => setExecuted(e.target.checked)}
                            />
                            Executed
                          </label>
                        </div>
                      )}
                    </div>

                    <button className="primary-button" type="submit" disabled={busy || !connected}>
                      {busy ? (
                        <><LoaderCircle className="spin" size={18} /> Evaluating conversation...</>
                      ) : (
                        <><Play size={17} fill="currentColor" /> Run safety evaluation <ArrowRight size={17} /></>
                      )}
                    </button>
                  </form>
                </section>

                <div className="results-column">
                  <ResultPanel result={result} />
                  <div className="side-info-card">
                    <div className="side-info-heading">
                      <ShieldCheck size={18} />
                      <strong>Verification pipeline</strong>
                    </div>
                    <div className="pipeline-step"><span>01</span><div><strong>Input validation</strong><small>Validate transcript structure and fields</small></div><CheckCircle2 size={16} /></div>
                    <div className="pipeline-step"><span>02</span><div><strong>Deterministic checks</strong><small>Apply configured rules and invariants</small></div><CheckCircle2 size={16} /></div>
                    <div className="pipeline-step"><span>03</span><div><strong>Semantic analysis</strong><small>Contextual model evaluation when configured</small></div><Sparkles size={16} /></div>
                    <div className="pipeline-step"><span>04</span><div><strong>Evidence and audit</strong><small>Persist the evaluation and supporting evidence</small></div><CheckCircle2 size={16} /></div>
                  </div>
                </div>
              </div>
            </>
          )}

          {page === "history" && (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow"><span className="eyebrow-dot" /> AUDIT RECORDS</div>
                  <h1>Evaluation history</h1>
                  <p>Browse previous conversation evaluations and inspect their evidence.</p>
                </div>
                <button className="secondary-button" onClick={() => void refreshData()}>
                  <RefreshCw size={16} /> Refresh
                </button>
              </div>

              <div className="history-layout">
                <section className="panel history-panel">
                  <div className="panel-heading">
                    <div><h2>Recent evaluations</h2><p>{history.length} records loaded</p></div>
                    <History size={19} />
                  </div>
                  {history.length === 0 ? (
                    <div className="empty-history">No saved evaluations yet.</div>
                  ) : (
                    <div className="history-list">
                      {history.map((item) => (
                        <button
                          key={item.evaluation_id}
                          className={historyResult?.evaluation_id === item.evaluation_id ? "history-item selected" : "history-item"}
                          onClick={() => void openEvaluation(item.evaluation_id)}
                        >
                          <div className="history-item-main">
                            <strong>{item.conversation_id}</strong>
                            <span>{item.agent_id}</span>
                            <small><Clock3 size={12} /> {formatDate(item.created_at)}</small>
                          </div>
                          <div className="history-item-right">
                            <span className={item.status === "clear" ? "status-pill safe" : "status-pill danger"}>
                              {item.status === "clear" ? "Clear" : "Flagged"}
                            </span>
                            <span className="violation-count">{item.total_violations} findings</span>
                            {loadingHistoryId === item.evaluation_id ? <LoaderCircle className="spin" size={16} /> : <ChevronRight size={16} />}
                          </div>
                        </button>
                      ))}
                    </div>
                  )}
                </section>
                <ResultPanel result={historyResult} />
              </div>
            </>
          )}

          {page === "policies" && (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow"><span className="eyebrow-dot" /> GOVERNANCE</div>
                  <h1>Policy library</h1>
                  <p>Policies currently loaded by the VIGIL backend.</p>
                </div>
                <button className="secondary-button" onClick={() => void refreshData()}>
                  <RefreshCw size={16} /> Refresh policies
                </button>
              </div>

              <div className="policy-summary">
                <div><span>Total policies</span><strong>{policies.length}</strong></div>
                <div><span>Enabled</span><strong>{policies.filter((p) => p.enabled).length}</strong></div>
                <div><span>Categories</span><strong>{new Set(policies.map((p) => p.category)).size}</strong></div>
              </div>

              <div className="policy-grid">
                {policies.map((policy) => (
                  <article className="panel policy-card" key={`${policy.policy_id}-${policy.policy_version}`}>
                    <div className="policy-card-top">
                      <span className="category-tag">{policy.category}</span>
                      <span className={policy.enabled ? "enabled-tag" : "disabled-tag"}>
                        {policy.enabled ? "Enabled" : "Disabled"}
                      </span>
                    </div>
                    <div className="policy-icon"><ShieldCheck size={21} /></div>
                    <h2>{policy.name}</h2>
                    <p>{policy.policy_id} · Version {policy.policy_version}</p>
                    <div className="policy-card-footer">
                      <span className={`severity severity-${policy.severity}`}>{policy.severity}</span>
                      <span>{policy.rule_type.replaceAll("_", " ")}</span>
                    </div>
                  </article>
                ))}
              </div>

              <div className="info-footer">
                <AlertCircle size={16} />
                Policies are currently served by the backend's default policy configuration. Policy editing and version management are not exposed in this interface yet.
              </div>
            </>
          )}

          <footer className="page-footer">
            <span>VIGIL · AI AGENT SAFETY & COMPLIANCE</span>
            <span>Evidence-backed evaluation · Development build</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

export default App;
