
import { useEffect, useState } from "react";
import { Activity, CheckCircle2, XCircle, Clock3, Coins } from "lucide-react";

const API_URL = "http://127.0.0.1:8000";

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
    if (!run?.id) return;

    let cancelled = false;

    async function loadTrace() {
      setLoading(true);
      setError("");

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

 
const runTree = (() => {
  const runMap = new Map();
  const roots = [];

  trace.forEach((run) => {
    runMap.set(run.id, { ...run, children: [] });
  });

  trace.forEach((run) => {
    const node = runMap.get(run.id);
    const parent = run.parent_run_id
      ? runMap.get(run.parent_run_id)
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
    <div className="details-overlay" onClick={onClose}>
      <section
        className="details-panel execution-flow-panel"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="details-header">
          <div>
            <span className="eyebrow">TRACE INSPECTOR</span>
            <h2>Execution Flow</h2>
            <p>Follow the steps performed by your agent.</p>
          </div>
          <button className="details-close" onClick={onClose}>
            ×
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
          <p className="error-details">
            Unable to load execution flow: {error}
          </p>
        )}

        {!loading && !error && trace.length === 0 && (
          <p>No trace steps were returned for this execution.</p>
        )}

        
        {!loading && !error && trace.length > 0 && (
          <div className="execution-timeline">
            {runTree.map((root) => (
              <ExecutionTreeNode
                key={root.id}
                step={root}
                depth={0}
              />
            ))}
          </div>
        )}

      </section>
    </div>
  );
}



function ExecutionTreeNode({ step, depth = 0 }) {
  const isRoot = !step.parent_run_id;
  const isError = step.status === "error";

  return (
    <div
      className={`execution-tree-node ${isRoot ? "root-step" : ""}`}
      style={{ marginLeft: depth === 0 ? 0 : 22 }}
    >
      <div className="execution-step">
        <div className="execution-step-marker">
          {isError ? (
            <XCircle size={18} />
          ) : (
            <CheckCircle2 size={18} />
          )}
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
              className={`status-pill ${
                isError ? "status-error" : "status-success"
              }`}
            >
              {step.status}
            </span>
          </div>

          <div className="execution-step-metrics">
            <span>
              <Clock3 size={14} />
              {formatLatency(step.latency_seconds)}
            </span>

            <span>
              <Coins size={14} />
              {step.total_tokens ?? "—"} tokens
            </span>

            <span>
              <Activity size={14} />
              {step.prompt_tokens ?? "—"} in /{" "}
              {step.completion_tokens ?? "—"} out
            </span>
          </div>

          {step.error && (
            <p className="error-details">{step.error}</p>
          )}
        </div>
      </div>

      {step.children?.length > 0 && (
        <div className="execution-tree-children">
          {step.children.map((child) => (
            <ExecutionTreeNode
              key={child.id}
              step={child}
              depth={depth + 1}
            />
          ))}
        </div>
      )}
    </div>
  );
}

