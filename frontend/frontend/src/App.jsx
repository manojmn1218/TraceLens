import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  CheckCircle2,
  XCircle,
  Clock3,
  Coins,
  RefreshCw,
} from "lucide-react";

import Sidebar from "./components/Sidebar";
import MetricCard from "./components/MetricCard";
import TelemetryCharts from "./components/TelemetryCharts";
import RunsTable from "./components/RunsTable";
import ChatPanel from "./components/ChatPanel";
import { apiFetch } from "./api";

import "./App.css";

function normalizeDbRun(row) {
  return {
    id: row.id,
    name: "Supabase Chat Run",
    run_type: row.session_id ? "session" : "stateless",
    status: row.status,
    start_time: row.created_at,
    latency_seconds: row.latency_seconds,
    total_tokens: null,
    prompt_tokens: null,
    completion_tokens: null,
    input: { question: row.question },
    output: row.answer ? { answer: row.answer } : null,
    error: row.error,
    metadata: { session_id: row.session_id, source: "supabase.chat_runs" },
  };
}

async function loadMonitoringState() {
  const [runsResult, healthResult] = await Promise.allSettled([
    apiFetch("/monitoring/runs?limit=100"),
    apiFetch("/health"),
  ]);

  if (runsResult.status === "rejected") {
    throw runsResult.reason;
  }

  const data = runsResult.value;
  if (!Array.isArray(data.runs)) {
    throw new Error("The API response does not contain a runs array.");
  }

  const dbStatus =
    healthResult.status === "fulfilled"
      ? healthResult.value.database || "not_configured"
      : "offline";

  return { runs: data.runs, dbStatus };
}

const PAGE_TITLES = {
  overview: {
    title: "Observability Overview",
    subtitle: "Monitor your AI agent's performance in real time.",
  },
  executions: {
    title: "Agent Executions",
    subtitle: "Inspect recent runs from LangSmith or stored Supabase logs.",
  },
  chat: {
    title: "Test Your Agent",
    subtitle: "Send prompts and generate new agent traces.",
  },
};

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const [execSource, setExecSource] = useState("langsmith");
  const [runs, setRuns] = useState([]);
  const [dbRuns, setDbRuns] = useState([]);
  const [dbRunsLoading, setDbRunsLoading] = useState(false);
  const [dbStatus, setDbStatus] = useState("checking");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const refreshTimerRef = useRef(null);

  const loadDbRuns = useCallback(async () => {
    setDbRunsLoading(true);
    try {
      const data = await apiFetch("/monitoring/db-runs?limit=100");
      setDbRuns((data.runs || []).map(normalizeDbRun));
    } catch (err) {
      setError(`${err.message}. Could not load Supabase run logs.`);
    } finally {
      setDbRunsLoading(false);
    }
  }, []);

  const fetchRuns = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const state = await loadMonitoringState();
      setRuns(state.runs);
      setDbStatus(state.dbStatus);
      if (execSource === "supabase" && state.dbStatus === "connected") {
        await loadDbRuns();
      }
    } catch (err) {
      setError(`${err.message}. Check that the FastAPI backend is running.`);
    } finally {
      setLoading(false);
    }
  }, [execSource, loadDbRuns]);

  useEffect(() => {
    let cancelled = false;
    loadMonitoringState()
      .then((state) => {
        if (!cancelled) {
          setRuns(state.runs);
          setDbStatus(state.dbStatus);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(`${err.message}. Check that the FastAPI backend is running.`);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
      if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
    };
  }, []);

  const handleSourceChange = useCallback(
    (nextSource) => {
      setExecSource(nextSource);
      if (nextSource === "supabase") {
        loadDbRuns();
      }
    },
    [loadDbRuns]
  );

  const scheduleRunRefresh = useCallback(() => {
    if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
    refreshTimerRef.current = setTimeout(() => {
      fetchRuns();
    }, 1500);
  }, [fetchRuns]);

  const successfulRuns = runs.filter((r) => r.status === "success").length;
  const failedRuns = runs.filter((r) => r.status === "error").length;
  const latencies = runs
    .map((r) => r.latency_seconds)
    .filter((v) => typeof v === "number" && Number.isFinite(v));
  const averageLatency =
    latencies.length > 0
      ? `${((latencies.reduce((a, b) => a + b, 0) / latencies.length) * 1000).toFixed(0)} ms`
      : "—";
  const tokenValues = runs
    .map((r) => r.total_tokens)
    .filter((v) => typeof v === "number" && Number.isFinite(v));
  const totalTokens =
    tokenValues.length > 0 ? tokenValues.reduce((a, b) => a + b, 0) : null;

  const page = PAGE_TITLES[activePage];
  const initialWait = loading && runs.length === 0;

  return (
    <div className="app-shell">
      <Sidebar activePage={activePage} onNavigate={setActivePage} connected={!error} dbStatus={dbStatus} />

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">
            <span>TraceLens</span>
            <span className="breadcrumb-divider">/</span>
            <strong>{page.title}</strong>
          </div>

          <button className="refresh-button" type="button" onClick={fetchRuns} disabled={loading}>
            <RefreshCw size={16} className={loading ? "refresh-spinning" : ""} aria-hidden="true" />
            <span>{loading ? "Refreshing..." : "Refresh data"}</span>
          </button>
        </header>

        <div className="page-content">
          <div className="page-heading">
            <div>
              <p className="eyebrow">MY_AGENT / MONITORING</p>
              <h1>{page.title}</h1>
              <p className="page-subtitle">{page.subtitle}</p>
            </div>

            <div className="project-status">
              <span className={`connection-dot ${error ? "offline" : ""}`} aria-hidden="true" />
              LangSmith Project: My_Agent
            </div>
          </div>

          {error && (
            <div className="error-banner" role="alert">
              <XCircle size={18} aria-hidden="true" />
              <div>
                <strong>Could not load monitoring data</strong>
                <p>{error}</p>
              </div>
              <button type="button" onClick={fetchRuns}>
                Try again
              </button>
            </div>
          )}

          {activePage === "overview" && (
            <>
              <section className="metrics-grid">
                <MetricCard
                  title="Total Runs"
                  value={initialWait ? "…" : runs.length}
                  subtitle="Executions returned by LangSmith"
                  icon={Activity}
                />
                <MetricCard
                  title="Successful Runs"
                  value={initialWait ? "…" : successfulRuns}
                  subtitle="Completed without errors"
                  icon={CheckCircle2}
                />
                <MetricCard
                  title="Failed Runs"
                  value={initialWait ? "…" : failedRuns}
                  subtitle="Runs reporting an error"
                  icon={XCircle}
                />
                <MetricCard
                  title="Average Latency"
                  value={initialWait ? "…" : averageLatency}
                  subtitle="Across runs with timing data"
                  icon={Clock3}
                />
                <MetricCard
                  title="Recorded Tokens"
                  value={initialWait ? "…" : totalTokens == null ? "—" : totalTokens.toLocaleString()}
                  subtitle={totalTokens == null ? "Token usage unavailable" : `Available for ${tokenValues.length} runs`}
                  icon={Coins}
                />
              </section>

              <TelemetryCharts runs={runs} />

              <RunsTable runs={runs.slice(0, 10)} loading={loading} />
            </>
          )}

          {activePage === "executions" && (
            <RunsTable
              runs={execSource === "supabase" ? dbRuns : runs}
              loading={execSource === "supabase" ? dbRunsLoading : loading}
              showControls
              source={execSource}
              onSourceChange={handleSourceChange}
              dbConnected={dbStatus === "connected"}
            />
          )}

          {activePage === "chat" && <ChatPanel onRunCompleted={scheduleRunRefresh} />}

          <footer className="app-footer">
            <span>TraceLens · My_Agent</span>
            <span>Groq + LangChain + LangSmith</span>
          </footer>
        </div>
      </main>
    </div>
  );
}
