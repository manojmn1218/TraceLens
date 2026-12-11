import { useEffect, useState } from "react";
import { X, Clock3, Activity, CheckCircle2, XCircle, Copy, Check } from "lucide-react";
import ExecutionFlow from "./ExecutionFlow";
import { formatLatency } from "../api";

function formatValue(value) {
  if (value == null) return "No data available";
  return typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

function formatDate(value) {
  if (!value) return "Unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Unavailable" : date.toLocaleString();
}

function formatCount(value) {
  return value == null ? "Unavailable" : Number(value).toLocaleString();
}

function DetailStat({ label, value }) {
  return (
    <div className="detail-stat">
      <span>{label}</span>
      <strong>{value ?? "Unavailable"}</strong>
    </div>
  );
}

export default function RunDetails({ run, onClose }) {
  const [showExecutionFlow, setShowExecutionFlow] = useState(false);
  const [copiedId, setCopiedId] = useState(false);

  useEffect(() => {
    if (!run) return undefined;
    const onKey = (e) => {
      if (e.key === "Escape" && !showExecutionFlow) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [run, showExecutionFlow, onClose]);

  if (!run) return null;
  const failed = run.status === "error";

  async function copyRunId() {
    try {
      await navigator.clipboard.writeText(run.id);
      setCopiedId(true);
      setTimeout(() => setCopiedId(false), 1600);
    } catch {
      setCopiedId(false);
    }
  }

  return (
    <div
      className="details-overlay"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <section className="details-panel" role="dialog" aria-modal="true" aria-labelledby="run-details-title">
        <header className="details-header">
          <div>
            <p className="eyebrow">EXECUTION INSPECTOR</p>
            <h2 id="run-details-title">{run.name || "Agent Execution"}</h2>
            <div className="details-id-row">
              <p className="details-run-id">Run ID: {run.id}</p>
              <button type="button" className="copy-mini-btn" onClick={copyRunId} aria-label="Copy Run ID">
                {copiedId ? <Check size={13} aria-hidden="true" /> : <Copy size={13} aria-hidden="true" />}
                <span>{copiedId ? "Copied" : "Copy"}</span>
              </button>
            </div>
          </div>

          <button className="details-close" type="button" onClick={onClose} aria-label="Close execution details">
            <X size={20} aria-hidden="true" />
          </button>
        </header>

        <div className="details-status-row">
          <div className="details-meta">
            <span className={`status-badge ${failed ? "status-error" : "status-success"}`}>
              {failed ? <XCircle size={13} aria-hidden="true" /> : <CheckCircle2 size={13} aria-hidden="true" />}
              {failed ? "Failed" : "Success"}
            </span>
            <span className="details-type">{run.run_type || "Unknown run type"}</span>
            <span className="details-time">
              <Clock3 size={13} aria-hidden="true" />
              <span>{formatDate(run.start_time)}</span>
            </span>
          </div>

          {run.metadata?.source !== "supabase.chat_runs" && (
            <button type="button" className="execution-flow-button" onClick={() => setShowExecutionFlow(true)}>
              <Activity size={15} aria-hidden="true" />
              View Execution Flow
            </button>
          )}
        </div>

        <div className="details-stats">
          <DetailStat label="Latency" value={formatLatency(run.latency_seconds, "Unavailable")} />
          <DetailStat label="Total tokens" value={formatCount(run.total_tokens)} />
          <DetailStat label="Prompt tokens" value={formatCount(run.prompt_tokens)} />
          <DetailStat label="Completion tokens" value={formatCount(run.completion_tokens)} />
        </div>

        {showExecutionFlow && <ExecutionFlow run={run} onClose={() => setShowExecutionFlow(false)} />}

        <div className="details-section">
          <h3>Input</h3>
          <pre>{formatValue(run.input)}</pre>
        </div>

        <div className="details-section">
          <h3>Output</h3>
          <pre>{formatValue(run.output)}</pre>
        </div>

        {failed && (
          <div className="details-section error-details">
            <h3>Error details</h3>
            <pre>{formatValue(run.error)}</pre>
          </div>
        )}

        {run.metadata && Object.keys(run.metadata).length > 0 && (
          <div className="details-section">
            <h3>Metadata</h3>
            <pre>{formatValue(run.metadata)}</pre>
          </div>
        )}
      </section>
    </div>
  );
}
