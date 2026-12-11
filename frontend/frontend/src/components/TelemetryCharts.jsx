import { useState } from "react";
import { formatLatency } from "../api";

function getMedian(values) {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 0
    ? (sorted[mid - 1] + sorted[mid]) / 2
    : sorted[mid];
}

export default function TelemetryCharts({ runs = [] }) {
  const [hoveredIndex, setHoveredIndex] = useState(null);

  if (runs.length === 0) return null;

  const recentRuns = [...runs].slice(0, 14).reverse();
  const timedLatencies = recentRuns
    .map((r) => r.latency_seconds)
    .filter((v) => typeof v === "number" && Number.isFinite(v));

  const maxLatency = Math.max(...timedLatencies, 0.001);
  const medianLatency = getMedian(timedLatencies);

  const successCount = runs.filter((r) => r.status === "success").length;
  const failedCount = runs.filter((r) => r.status === "error").length;
  const successRate = runs.length > 0 ? Math.round((successCount / runs.length) * 100) : 0;

  const promptTokens = runs.reduce(
    (sum, r) => sum + (typeof r.prompt_tokens === "number" ? r.prompt_tokens : 0),
    0
  );
  const completionTokens = runs.reduce(
    (sum, r) => sum + (typeof r.completion_tokens === "number" ? r.completion_tokens : 0),
    0
  );
  const totalSplitTokens = promptTokens + completionTokens;
  const promptPct = totalSplitTokens > 0 ? Math.round((promptTokens / totalSplitTokens) * 100) : 0;

  const activeRun = hoveredIndex != null ? recentRuns[hoveredIndex] : null;

  return (
    <section className="telemetry-grid" aria-label="Execution analytics">
      <div className="telemetry-card">
        <div className="telemetry-header">
          <div>
            <h3>Latency Trend</h3>
            <p>
              {activeRun
                ? `${activeRun.name || "Run"} · ${formatLatency(activeRun.latency_seconds)} (${activeRun.status})`
                : `Latest ${recentRuns.length} executions · Median ${formatLatency(medianLatency)}`}
            </p>
          </div>
          <span className="run-count">Max {formatLatency(timedLatencies.length ? maxLatency : null)}</span>
        </div>

        <div className="latency-bars" role="img" aria-label="Bar chart of recent execution latencies">
          {recentRuns.map((run, index) => {
            const lat = typeof run.latency_seconds === "number" ? run.latency_seconds : 0;
            const heightPct = timedLatencies.length > 0 ? Math.max(8, Math.round((lat / maxLatency) * 100)) : 8;
            const isError = run.status === "error";
            return (
              <button
                key={run.id}
                type="button"
                className={`latency-bar-col ${hoveredIndex === index ? "active" : ""}`}
                onMouseEnter={() => setHoveredIndex(index)}
                onMouseLeave={() => setHoveredIndex(null)}
                onFocus={() => setHoveredIndex(index)}
                onBlur={() => setHoveredIndex(null)}
                aria-label={`${run.name || "Agent run"}: ${formatLatency(run.latency_seconds)}, ${run.status}`}
                title={`${run.name || "Run"} · ${formatLatency(run.latency_seconds)} · ${run.status}`}
              >
                <span
                  className={`latency-bar ${isError ? "error" : ""}`}
                  style={{ height: `${heightPct}%` }}
                />
              </button>
            );
          })}
        </div>
      </div>

      <div className="telemetry-card">
        <div className="telemetry-header">
          <div>
            <h3>Reliability & Token Split</h3>
            <p>Success ratio and input vs. output token usage</p>
          </div>
          <span className="run-count">{successRate}% ok</span>
        </div>

        <div className="breakdown-stack">
          <div className="breakdown-item">
            <div className="breakdown-labels">
              <span>Success rate ({successCount} passed · {failedCount} failed)</span>
              <strong>{successRate}%</strong>
            </div>
            <div className="progress-track">
              <span className="progress-fill success" style={{ width: `${successRate}%` }} />
            </div>
          </div>

          <div className="breakdown-item">
            <div className="breakdown-labels">
              <span>
                Prompt vs. Completion ({promptTokens.toLocaleString()} in · {completionTokens.toLocaleString()} out)
              </span>
              <strong>{totalSplitTokens > 0 ? `${promptPct}% / ${100 - promptPct}%` : "—"}</strong>
            </div>
            <div className="progress-track">
              <span
                className="progress-fill accent"
                style={{ width: `${totalSplitTokens > 0 ? promptPct : 0}%` }}
              />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
