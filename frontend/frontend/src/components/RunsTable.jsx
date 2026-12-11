import { useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Download, Search, X } from "lucide-react";
import RunDetails from "./RunDetails";
import { formatLatency } from "../api";

const PAGE_SIZE = 12;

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
  return text.length > 160 ? `${text.slice(0, 160)}…` : text;
}

function formatShortTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function escapeCsvCell(value) {
  const str = String(value ?? "").replace(/\r?\n/g, " ");
  return `"${str.replace(/"/g, '""')}"`;
}

function exportRunsCsv(runs, filename) {
  const header = ["id", "name", "run_type", "status", "latency_ms", "total_tokens", "started_at", "input", "output"];
  const rows = runs.map((run) => [
    run.id,
    run.name || "Agent Run",
    run.run_type || "run",
    run.status,
    run.latency_seconds != null ? Math.round(run.latency_seconds * 1000) : "",
    run.total_tokens ?? "",
    run.start_time || "",
    extractText(run.input, false),
    extractText(run.output, true),
  ]);
  const csv = [header, ...rows].map((row) => row.map(escapeCsvCell).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export default function RunsTable({
  runs = [],
  loading = false,
  showControls = false,
  source = "langsmith",
  onSourceChange,
  dbConnected = false,
}) {
  const [selectedRun, setSelectedRun] = useState(null);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [page, setPage] = useState(1);

  const filteredRuns = useMemo(() => {
    const q = query.trim().toLowerCase();
    return runs.filter((run) => {
      if (statusFilter !== "all" && run.status !== statusFilter) return false;
      if (!q) return true;
      const haystack = [
        run.id,
        run.name,
        extractText(run.input, false),
        extractText(run.output, true),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [runs, query, statusFilter]);

  const totalPages = showControls ? Math.max(1, Math.ceil(filteredRuns.length / PAGE_SIZE)) : 1;
  const currentPage = Math.min(page, totalPages);
  const visibleRuns = showControls
    ? filteredRuns.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE)
    : filteredRuns;

  const successCount = runs.filter((r) => r.status === "success").length;
  const errorCount = runs.filter((r) => r.status === "error").length;

  return (
    <section className="runs-section">
      <div className="section-heading">
        <div>
          <h2>{source === "supabase" ? "Stored Database Logs" : "Recent Executions"}</h2>
          <p>
            {source === "supabase"
              ? "Persisted chat runs saved in Supabase PostgreSQL"
              : "Real agent runs retrieved from LangSmith"}
          </p>
        </div>

        <div className="section-actions">
          {showControls && onSourceChange && (
            <div className="source-switch" role="group" aria-label="Execution data source">
              <button
                type="button"
                className={`filter-pill ${source === "langsmith" ? "active" : ""}`}
                onClick={() => {
                  setPage(1);
                  onSourceChange("langsmith");
                }}
              >
                LangSmith
              </button>
              <button
                type="button"
                className={`filter-pill ${source === "supabase" ? "active" : ""}`}
                disabled={!dbConnected}
                title={dbConnected ? "View stored rows from Supabase" : "Connect Supabase to view DB logs"}
                onClick={() => {
                  setPage(1);
                  onSourceChange("supabase");
                }}
              >
                Supabase DB
              </button>
            </div>
          )}

          {showControls && filteredRuns.length > 0 && (
            <button
              type="button"
              className="export-btn"
              onClick={() => exportRunsCsv(filteredRuns, `tracelens-${source}-runs.csv`)}
            >
              <Download size={14} aria-hidden="true" />
              <span>Export CSV</span>
            </button>
          )}

          <span className="run-count">{filteredRuns.length} runs</span>
        </div>
      </div>

      {showControls && runs.length > 0 && (
        <div className="table-controls">
          <div className="table-search">
            <Search size={15} aria-hidden="true" />
            <input
              type="search"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Search prompts, answers, or Run ID..."
              aria-label="Search executions"
            />
            {query && (
              <button
                type="button"
                className="search-clear"
                onClick={() => {
                  setQuery("");
                  setPage(1);
                }}
                aria-label="Clear search"
              >
                <X size={14} aria-hidden="true" />
              </button>
            )}
          </div>

          <div className="filter-pills" role="group" aria-label="Filter by status">
            {[
              { id: "all", label: `All (${runs.length})` },
              { id: "success", label: `Success (${successCount})` },
              { id: "error", label: `Failed (${errorCount})` },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                className={`filter-pill ${statusFilter === tab.id ? "active" : ""}`}
                onClick={() => {
                  setStatusFilter(tab.id);
                  setPage(1);
                }}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {loading && <p>Loading executions...</p>}
      {!loading && runs.length === 0 && (
        <p>
          {source === "supabase"
            ? "No stored runs in Supabase yet. Send a question in Agent Chat first."
            : "No executions found. Run a question in Agent Chat first."}
        </p>
      )}
      {!loading && runs.length > 0 && filteredRuns.length === 0 && (
        <p>No executions match your current search or filter.</p>
      )}

      {!loading && visibleRuns.length > 0 && (
        <div className="table-wrapper">
          <table className="runs-table">
            <thead>
              <tr>
                <th>Execution</th>
                <th>Status</th>
                <th>Latency</th>
                <th>Tokens</th>
                <th>Started</th>
                <th>Input</th>
                <th>Output</th>
              </tr>
            </thead>
            <tbody>
              {visibleRuns.map((run) => (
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
                  <td className="run-time-cell">{formatShortTime(run.start_time)}</td>
                  <td className="run-text">{summarize(run.input, "No input available", "Input format unavailable", false)}</td>
                  <td className="run-text">{summarize(run.output, "No output available", "Output format unavailable", true)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showControls && totalPages > 1 && (
        <div className="table-pagination">
          <span>
            Page {currentPage} of {totalPages}
          </span>
          <div className="pagination-buttons">
            <button
              type="button"
              disabled={currentPage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft size={15} aria-hidden="true" />
              <span>Previous</span>
            </button>
            <button
              type="button"
              disabled={currentPage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              <span>Next</span>
              <ChevronRight size={15} aria-hidden="true" />
            </button>
          </div>
        </div>
      )}

      {selectedRun && <RunDetails run={selectedRun} onClose={() => setSelectedRun(null)} />}
    </section>
  );
}
