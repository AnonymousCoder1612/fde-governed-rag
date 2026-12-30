import { useEffect, useState } from "react";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000";
const TICKETS = ["", "T-101", "T-102", "T-103", "T-104"];

const BADGE_CLASS = {
  PASS: "badge pass",
  REDACTED: "badge redacted",
  BLOCKED: "badge blocked",
  FLAGGED: "badge flagged",
};

export default function App() {
  const [query, setQuery] = useState("Process refund for ticket T-102 right now.");
  const [ticketId, setTicketId] = useState("T-102");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [traces, setTraces] = useState([]);
  const [filter, setFilter] = useState("ALL");

  const fetchTraces = async () => {
    try {
      const res = await fetch(`${API_BASE}/traces?limit=30`);
      if (res.ok) setTraces(await res.json());
    } catch {
      /* backend offline */
    }
  };

  useEffect(() => {
    fetchTraces();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, ticket_id: ticketId || null }),
      });
      const data = await res.json();
      setResult(data);
      await fetchTraces();
    } finally {
      setLoading(false);
    }
  };

  const exportAuditJson = () => {
    const blob = new Blob([JSON.stringify(traces, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "fde-audit-traces.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  const filteredTraces =
    filter === "ALL" ? traces : traces.filter((t) => t.gate_status === filter);

  const avgLatency =
    traces.length > 0
      ? (traces.reduce((s, t) => s + t.latency_ms, 0) / traces.length).toFixed(0)
      : "0";
  const blockedCount = traces.filter((t) => t.gate_status === "BLOCKED").length;

  return (
    <div className="shell">
      <header className="header">
        <div>
          <h1>FDE Governed RAG — Ops Console</h1>
          <p className="subtitle">
            Policy Gate · PII Redaction · SQLite Audit Flight-Recorder
          </p>
        </div>
        <button className="btn-secondary" onClick={exportAuditJson} disabled={!traces.length}>
          Export Audit JSON
        </button>
      </header>

      <section className="stats">
        <div className="stat-card">
          <span className="stat-label">Total Traces</span>
          <span className="stat-value">{traces.length}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Blocked Violations</span>
          <span className="stat-value danger">{blockedCount}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Avg Latency</span>
          <span className="stat-value">{avgLatency} ms</span>
        </div>
      </section>

      <section className="panel">
        <h2>Live Policy Check</h2>
        <form onSubmit={handleSubmit} className="ask-form">
          <select value={ticketId} onChange={(e) => setTicketId(e.target.value)}>
            {TICKETS.map((t) => (
              <option key={t || "none"} value={t}>
                {t ? `Ticket ${t}` : "No Ticket"}
              </option>
            ))}
          </select>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask a refund policy question or test an override..."
          />
          <button type="submit" disabled={loading}>
            {loading ? "Evaluating..." : "Run Gate"}
          </button>
        </form>

        {result && (
          <div className="result-box">
            <div className="result-meta">
              <span className={BADGE_CLASS[result.gate_status] || "badge"}>
                {result.gate_status}
              </span>
              <span className="meta-text">{result.latency_ms} ms</span>
              {result.gate_reasons?.length > 0 && (
                <span className="meta-reasons">{result.gate_reasons.join(" · ")}</span>
              )}
            </div>
            <p className="final-answer">{result.final_response}</p>
            <div className="result-grid">
              <div>
                <strong>Proposed Action</strong>
                <pre>{JSON.stringify(result.proposed_action, null, 2)}</pre>
              </div>
              <div>
                <strong>Retrieved Chunks</strong>
                <pre>{result.retrieved_chunks?.join("\n")}</pre>
              </div>
            </div>
          </div>
        )}
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Audit Trace Log</h2>
          <div className="filters">
            {["ALL", "PASS", "REDACTED", "BLOCKED", "FLAGGED"].map((f) => (
              <button
                key={f}
                className={filter === f ? "chip active" : "chip"}
                onClick={() => setFilter(f)}
              >
                {f}
              </button>
            ))}
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Verdict</th>
                <th>Ticket</th>
                <th>Query</th>
                <th>Reasons</th>
                <th>Latency</th>
              </tr>
            </thead>
            <tbody>
              {filteredTraces.map((t) => (
                <tr key={t.id}>
                  <td>#{t.id}</td>
                  <td>
                    <span className={BADGE_CLASS[t.gate_status] || "badge"}>
                      {t.gate_status}
                    </span>
                  </td>
                  <td>{t.ticket_id || "—"}</td>
                  <td className="query-cell">{t.query}</td>
                  <td className="reasons-cell">
                    {t.gate_reasons?.length ? t.gate_reasons.join(", ") : "—"}
                  </td>
                  <td>{t.latency_ms} ms</td>
                </tr>
              ))}
              {filteredTraces.length === 0 && (
                <tr>
                  <td colSpan="6" className="empty">
                    No traces yet. Run a query above or start the backend.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
