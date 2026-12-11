import { useEffect, useState } from "react";
import { Activity, CheckCircle2, XCircle, Clock3, Coins, X } from "lucide-react";
import { apiFetch, formatLatency } from "../api";

function buildTree(trace) {
  const map = new Map(trace.map((item) => [item.id, { ...item, children: [] }]));
  const roots = [];

  trace.forEach((item) => {
    const node = map.get(item.id);
    const parent = item.parent_run_id ? map.get(item.parent_run_id) : null;
    (parent ? parent.children : roots).push(node);
  });

  const sortChildren = (node) => {
    node.children.sort((a, b) => (a.start_time || "").localeCompare(b.start_time || ""));
    node.children.forEach(sortChildren);
  };
  roots.forEach(sortChildren);
  return roots;
}

export default function ExecutionFlow({ run, onClose }) {
  const [trace, setTrace] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!run?.id) return undefined;
    let cancelled = false;
    apiFetch(`/monitoring/runs/${run.id}/trace`)
      .then((data) => {
        if (!cancelled) setTrace(data.runs || []);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [run?.id]);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  if (!run) return null;
  const runTree = buildTree(trace);

  return (
    <div
      className="details-overlay"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <section
        className="details-panel execution-flow-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="execution-flow-title"
      >
        <div className="details-header">
          <div>
            <span className="eyebrow">TRACE INSPECTOR</span>
            <h2 id="execution-flow-title">Execution Flow</h2>
            <p className="page-subtitle">Follow the steps performed by your agent.</p>
          </div>
          <button type="button" className="details-close" onClick={onClose} aria-label="Close execution flow">
            <X size={20} aria-hidden="true" />
          </button>
        </div>

        <div className="flow-summary">
          <div>
            <span>Execution</span>
            <strong>{run.name || "Agent run"}</strong>
          </div>
          <div>
            <span>Total latency</span>
            <strong>{formatLatency(run.latency_seconds, "—", true)}</strong>
          </div>
          <div>
            <span>Recorded steps</span>
            <strong>{trace.length}</strong>
          </div>
        </div>

        {loading && <p>Loading trace from LangSmith…</p>}
        {error && <p className="execution-error">Unable to load execution flow: {error}</p>}
        {!loading && !error && trace.length === 0 && <p>No trace steps were returned for this execution.</p>}

        {!loading && !error && trace.length > 0 && (
          <div className="execution-timeline">
            {runTree.map((root) => (
              <ExecutionTreeNode key={root.id} step={root} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function ExecutionTreeNode({ step }) {
  const isRoot = !step.parent_run_id;
  const isError = step.status === "error";

  return (
    <div className={`execution-tree-node ${isRoot ? "root-step" : ""}`}>
      <div className="execution-step">
        <div className="execution-step-marker" aria-hidden="true">
          {isError ? <XCircle size={18} /> : <CheckCircle2 size={18} />}
        </div>

        <div className="execution-step-card">
          <div className="execution-step-heading">
            <div>
              <h3>{(step.name || "").replace(/([a-z])([A-Z])/g, "$1 $2")}</h3>
              <span className="execution-step-type">
                {step.run_type}
                {isRoot ? " · Root execution" : ""}
              </span>
            </div>
            <span className={`status-badge ${isError ? "status-error" : "status-success"}`}>{step.status}</span>
          </div>

          <div className="execution-step-metrics">
            <span>
              <Clock3 size={14} aria-hidden="true" />
              {formatLatency(step.latency_seconds, "—", true)}
            </span>
            <span>
              <Coins size={14} aria-hidden="true" />
              {step.total_tokens ?? "—"} tokens
            </span>
            <span>
              <Activity size={14} aria-hidden="true" />
              {step.prompt_tokens ?? "—"} in / {step.completion_tokens ?? "—"} out
            </span>
          </div>

          {step.error && <p className="execution-error">{step.error}</p>}
        </div>
      </div>

      {step.children?.length > 0 && (
        <div className="execution-tree-children">
          {step.children.map((child) => (
            <ExecutionTreeNode key={child.id} step={child} />
          ))}
        </div>
      )}
    </div>
  );
}
