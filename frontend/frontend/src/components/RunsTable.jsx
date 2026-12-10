import { useState } from "react";
import RunDetails from "./RunDetails";

function formatLatency(seconds) {
  if (seconds == null) return "—";
  return `${(seconds * 1000).toFixed(0)} ms`;
}

function formatTokens(tokens) {
  if (tokens == null) return "—";
  return Number(tokens).toLocaleString();
}

function extractText(value) {
  if (value == null) return "";

  if (typeof value === "string") return value;

  if (Array.isArray(value)) {
    return value
      .map(extractText)
      .filter(Boolean)
      .join(" ");
  }

  if (typeof value === "object") {
    if (typeof value.content === "string") {
      return value.content;
    }

    if (value.kwargs) {
      return extractText(value.kwargs);
    }

    if (value.type === "text" && value.text) {
      return value.text;
    }

    if (value.kwargs?.content != null) {
      return extractText(value.kwargs.content);
    }

    if (value.messages) {
      return extractText(value.messages);
    }

    if (value.question) return extractText(value.question);
    if (value.answer) return extractText(value.answer);
    if (value.output) return extractText(value.output);
  }

  return "";
}

function getRunQuestion(run) {
  const input = run.input;

  if (!input) return "No input available";

  const extracted = extractText(input);

  if (extracted) {
    return extracted.length > 180
      ? `${extracted.slice(0, 180)}…`
      : extracted;
  }

  return "Input format unavailable";
}

function getRunAnswer(run) {
  const output = run.output;

  if (!output) return "No output available";

  const extracted = extractText(output);

  if (extracted) {
    return extracted.length > 180
      ? `${extracted.slice(0, 180)}…`
      : extracted;
  }

  return "Output format unavailable";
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

      {!loading && runs.length === 0 && (
        <p>No executions found. Run a question in Agent Chat first.</p>
      )}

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
                    onClick={() => setSelectedRun(run)}
                     title="Click to inspect this execution"
            >
                  <td>
                    <strong>{run.name || "Agent Run"}</strong>
                    <small>{run.run_type || "run"}</small>
                  </td>

                  <td>
                    <span
                      className={`status-badge ${
                        run.status === "error"
                          ? "status-error"
                          : "status-success"
                      }`}
                    >
                      {run.status === "error" ? "Failed" : "Success"}
                    </span>
                  </td>

                  <td>{formatLatency(run.latency_seconds)}</td>
                  <td>{formatTokens(run.total_tokens)}</td>
                  <td className="run-text">{getRunQuestion(run)}</td>
                  <td className="run-text">{getRunAnswer(run)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {selectedRun && (
        <RunDetails
        run={selectedRun}
        onClose={() => setSelectedRun(null)}
        />
      )}
    </section>
  );
}
