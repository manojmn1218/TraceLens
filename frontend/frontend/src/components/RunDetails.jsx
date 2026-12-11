import { useEffect, useState } from "react";
import { X, Clock3, Activity, CheckCircle2, XCircle } from "lucide-react";
import ExecutionFlow from "./ExecutionFlow";

function formatLatency(seconds) {
  if (seconds == null) return "Unavailable";
  return `${(seconds * 1000).toFixed(0)} ms`;
}

function formatValue(value) {
  if (value == null) return "No data available";

  if (typeof value === "string") return value;

  return JSON.stringify(value, null, 2);
}

function formatDate(value) {
  if (!value) return "Unavailable";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "Unavailable";

  return date.toLocaleString();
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

  useEffect(() => {
    if (!run) return undefined;

    function handleKeyDown(event) {
      if (event.key === "Escape" && !showExecutionFlow) {
        onClose();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [run, showExecutionFlow, onClose]);

  if (!run) return null;

  const failed = run.status === "error";

  return (
    <div
      className="details-overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        className="details-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="run-details-title"
      >
        <header className="details-header">
          <div>
            <p className="eyebrow">EXECUTION INSPECTOR</p>
            <h2 id="run-details-title">{run.name || "Agent Execution"}</h2>
            <p className="details-run-id">Run ID: {run.id}</p>
          </div>

          <button
            className="details-close"
            type="button"
            onClick={onClose}
            aria-label="Close execution details"
          >
            <X size={20} aria-hidden="true" />
          </button>
        </header>

        <div className="details-status-row">
          <span
            className={`status-badge ${
              failed ? "status-error" : "status-success"
            }`}
          >
            {failed ? (
              <XCircle size={13} aria-hidden="true" />
            ) : (
              <CheckCircle2 size={13} aria-hidden="true" />
            )}
            {failed ? "Failed" : "Success"}
          </span>

          <span className="details-type">
            {run.run_type || "Unknown run type"}
          </span>
        </div>

        <div className="details-stats">
          <DetailStat
            label="Latency"
            value={formatLatency(run.latency_seconds)}
          />

          <DetailStat
            label="Total tokens"
            value={
              run.total_tokens == null
                ? "Unavailable"
                : Number(run.total_tokens).toLocaleString()
            }
          />

          <DetailStat
            label="Prompt tokens"
            value={
              run.prompt_tokens == null
                ? "Unavailable"
                : Number(run.prompt_tokens).toLocaleString()
            }
          />

          <DetailStat
            label="Completion tokens"
            value={
              run.completion_tokens == null
                ? "Unavailable"
                : Number(run.completion_tokens).toLocaleString()
            }
          />
        </div>

        <button
          type="button"
          className="execution-flow-button"
          onClick={() => setShowExecutionFlow(true)}
        >
          <Activity size={16} aria-hidden="true" />
          View Execution Flow
        </button>

        {showExecutionFlow && (
          <ExecutionFlow
            run={run}
            onClose={() => setShowExecutionFlow(false)}
          />
        )}

        <div className="details-time">
          <Clock3 size={15} aria-hidden="true" />
          <span>Started: {formatDate(run.start_time)}</span>
        </div>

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
