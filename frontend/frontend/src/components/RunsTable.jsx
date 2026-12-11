import { useState } from "react";
import RunDetails from "./RunDetails";
import { formatLatency } from "../api";

function extractText(value, preferLast = false) {
  if (value == null) return "";
  if (typeof value === "string") return value;
  if (Array.isArray(value)) {
    const parts = value.map((item) => extractText(item, preferLast)).filter(Boolean);
    return preferLast && parts.length > 0 ? parts[parts.length - 1] : parts.join(" ");
  }
  if (typeof value === "object") {
    if (typeof value.content === "string") return value.content;
    if (value.kwargs) return extractText(value.kwargs, preferLast);
    if (value.type === "text" && value.text) return value.text;
    const nested = value.messages ?? value.question ?? value.answer ?? value.output;
    if (nested != null) return extractText(nested, preferLast);
  }
  return "";
}

function summarize(value, emptyMsg, fallbackMsg, preferLast) {
  if (!value) return emptyMsg;
  const text = extractText(value, preferLast);
  if (!text) return fallbackMsg;
  return text.length > 180 ? `${text.slice(0, 180)}…` : text;
}

export default function RunsTable({ runs = [], loading = false }) {
  const [selectedRun, setSelectedRun] = useState(null);

  return (
    <section className="runs-section">
      <div className="section-heading">
        <div>
          <h2>Recent Executions</h2>
          <p>Real agent runs retrieved from LangSmith</p>
        </div>
        <span className="run-count">{runs.length} runs</span>
      </div>

      {loading && <p>Loading executions...</p>}
      {!loading && runs.length === 0 && <p>No executions found. Run a question in Agent Chat first.</p>}

      {!loading && runs.length > 0 && (
        <div className="table-wrapper">
          <table className="runs-table">
            <thead>
              <tr>
                <th>Execution</th>
                <th>Status</th>
                <th>Latency</th>
                <th>Total Tokens</th>
                <th>Input</th>
                <th>Output</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => (
                <tr
                  key={run.id}
                  className="clickable-run"
                  tabIndex={0}
                  onClick={() => setSelectedRun(run)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setSelectedRun(run);
                    }
                  }}
                  title="Click to inspect this execution"
                >
                  <td>
                    <strong>{run.name || "Agent Run"}</strong>
                    <small>{run.run_type || "run"}</small>
                  </td>
                  <td>
                    <span className={`status-badge ${run.status === "error" ? "status-error" : "status-success"}`}>
                      {run.status === "error" ? "Failed" : "Success"}
                    </span>
                  </td>
                  <td>{formatLatency(run.latency_seconds)}</td>
                  <td>{run.total_tokens == null ? "—" : Number(run.total_tokens).toLocaleString()}</td>
                  <td className="run-text">{summarize(run.input, "No input available", "Input format unavailable", false)}</td>
                  <td className="run-text">{summarize(run.output, "No output available", "Output format unavailable", true)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selectedRun && <RunDetails run={selectedRun} onClose={() => setSelectedRun(null)} />}
    </section>
  );
}
