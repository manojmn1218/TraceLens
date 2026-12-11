import { useEffect, useState } from "react";
import {
  Activity,
  CheckCircle2,
  XCircle,
  Clock3,
  Coins,
  X,
} from "lucide-react";
import { API_URL } from "../config";

function formatLatency(seconds) {
  if (seconds == null) return "—";
  return seconds < 1
    ? `${(seconds * 1000).toFixed(0)} ms`
    : `${seconds.toFixed(2)} s`;
}

function formatName(name = "") {
  return name.replace(/([a-z])([A-Z])/g, "$1 $2");
}

export default function ExecutionFlow({ run, onClose }) {
  const [trace, setTrace] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!run?.id) return undefined;

    let cancelled = false;

    async function loadTrace() {
      try {
        const response = await fetch(
          `${API_URL}/monitoring/runs/${run.id}/trace`
        );

        if (!response.ok) {
          throw new Error(`Trace request failed (${response.status})`);
        }

        const data = await response.json();

        if (!cancelled) {
          setTrace(data.runs || []);
        }
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadTrace();

    return () => {
      cancelled = true;
    };
  }, [run?.id]);

  useEffect(() => {
    function handleKeyDown(event) {
      if (event.key === "Escape") {
        event.stopPropagation();
        onClose();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const runTree = (() => {
    const runMap = new Map();
    const roots = [];

    trace.forEach((item) => {
      runMap.set(item.id, { ...item, children: [] });
    });

    trace.forEach((item) => {
      const node = runMap.get(item.id);
      const parent = item.parent_run_id
        ? runMap.get(item.parent_run_id)
        : null;

      if (parent) {
        parent.children.push(node);
      } else {
        roots.push(node);
      }
    });

    const sortChildren = (node) => {
      node.children.sort((a, b) =>
        (a.start_time || "").localeCompare(b.start_time || "")
      );
      node.children.forEach(sortChildren);
    };

    roots.forEach(sortChildren);

    return roots;
  })();

  if (!run) return null;

  return (
    <div
      className="details-overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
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
            <p className="page-subtitle">
              Follow the steps performed by your agent.
            </p>
          </div>
          <button
            type="button"
            className="details-close"
            onClick={onClose}
            aria-label="Close execution flow"
          >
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
            <strong>{formatLatency(run.latency_seconds)}</strong>
          </div>
          <div>
            <span>Recorded steps</span>
            <strong>{trace.length}</strong>
          </div>
        </div>

        {loading && <p>Loading trace from LangSmith…</p>}

        {error && (
          <p className="execution-error">
            Unable to load execution flow: {error}
          </p>
        )}

        {!loading && !error && trace.length === 0 && (
          <p>No trace steps were returned for this execution.</p>
        )}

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
              <h3>{formatName(step.name)}</h3>
              <span className="execution-step-type">
                {step.run_type}
                {isRoot ? " · Root execution" : ""}
              </span>
            </div>

            <span
              className={`status-badge ${
                isError ? "status-error" : "status-success"
              }`}
            >
              {step.status}
            </span>
          </div>

          <div className="execution-step-metrics">
            <span>
              <Clock3 size={14} aria-hidden="true" />
              {formatLatency(step.latency_seconds)}
            </span>

            <span>
              <Coins size={14} aria-hidden="true" />
              {step.total_tokens ?? "—"} tokens
            </span>

            <span>
              <Activity size={14} aria-hidden="true" />
              {step.prompt_tokens ?? "—"} in / {step.completion_tokens ?? "—"}{" "}
              out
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
