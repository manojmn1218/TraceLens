import { useCallback, useEffect, useState } from "react";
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
import RunsTable from "./components/RunsTable";
import ChatPanel from "./components/ChatPanel";
import { API_URL } from "./config";

import "./App.css";

async function loadMonitoringRuns() {
  const response = await fetch(`${API_URL}/monitoring/runs?limit=100`);

  if (!response.ok) {
    throw new Error(`Monitoring API returned HTTP ${response.status}`);
  }

  const data = await response.json();

  if (!Array.isArray(data.runs)) {
    throw new Error("The API response does not contain a runs array.");
  }

  return data.runs;
}

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchRuns = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const nextRuns = await loadMonitoringRuns();
      setRuns(nextRuns);
    } catch (err) {
      setError(`${err.message}. Check that the FastAPI backend is running.`);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function init() {
      try {
        const nextRuns = await loadMonitoringRuns();
        if (!cancelled) {
          setRuns(nextRuns);
        }
      } catch (err) {
        if (!cancelled) {
          setError(`${err.message}. Check that the FastAPI backend is running.`);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    init();
    return () => {
      cancelled = true;
    };
  }, []);

  const successfulRuns = runs.filter((run) => run.status === "success").length;

  const failedRuns = runs.filter((run) => run.status === "error").length;

  const latencies = runs
    .map((run) => run.latency_seconds)
    .filter((value) => typeof value === "number" && Number.isFinite(value));

  const averageLatency =
    latencies.length > 0
      ? `${(
          (latencies.reduce((sum, value) => sum + value, 0) /
            latencies.length) *
          1000
        ).toFixed(0)} ms`
      : "—";

  const tokenValues = runs
    .map((run) => run.total_tokens)
    .filter((value) => typeof value === "number" && Number.isFinite(value));

  const totalTokens =
    tokenValues.length > 0
      ? tokenValues.reduce((sum, value) => sum + value, 0)
      : null;

  const pageTitles = {
    overview: {
      title: "Observability Overview",
      subtitle: "Monitor your AI agent's performance in real time.",
    },
    executions: {
      title: "Agent Executions",
      subtitle: "Inspect recent runs retrieved from LangSmith.",
    },
    chat: {
      title: "Test Your Agent",
      subtitle: "Send prompts and generate new agent traces.",
    },
  };

  const page = pageTitles[activePage];

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        connected={!error}
      />

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">
            <span>TraceLens</span>
            <span className="breadcrumb-divider">/</span>
            <strong>{page.title}</strong>
          </div>

          <button
            className="refresh-button"
            type="button"
            onClick={fetchRuns}
            disabled={loading}
          >
            <RefreshCw
              size={16}
              className={loading ? "refresh-spinning" : ""}
              aria-hidden="true"
            />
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
              <span
                className={`connection-dot ${error ? "offline" : ""}`}
                aria-hidden="true"
              />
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
                  value={loading && runs.length === 0 ? "…" : runs.length}
                  subtitle="Executions returned by LangSmith"
                  icon={Activity}
                />

                <MetricCard
                  title="Successful Runs"
                  value={loading && runs.length === 0 ? "…" : successfulRuns}
                  subtitle="Completed without errors"
                  icon={CheckCircle2}
                />

                <MetricCard
                  title="Failed Runs"
                  value={loading && runs.length === 0 ? "…" : failedRuns}
                  subtitle="Runs reporting an error"
                  icon={XCircle}
                />

                <MetricCard
                  title="Average Latency"
                  value={loading && runs.length === 0 ? "…" : averageLatency}
                  subtitle="Across runs with timing data"
                  icon={Clock3}
                />

                <MetricCard
                  title="Recorded Tokens"
                  value={
                    loading && runs.length === 0
                      ? "…"
                      : totalTokens == null
                        ? "—"
                        : totalTokens.toLocaleString()
                  }
                  subtitle={
                    totalTokens == null
                      ? "Token usage unavailable"
                      : `Available for ${tokenValues.length} runs`
                  }
                  icon={Coins}
                />
              </section>

              <RunsTable runs={runs.slice(0, 10)} loading={loading} />
            </>
          )}

          {activePage === "executions" && (
            <RunsTable runs={runs} loading={loading} />
          )}

          {activePage === "chat" && <ChatPanel />}

          <footer className="app-footer">
            <span>TraceLens · My_Agent</span>
            <span>Groq + LangChain + LangSmith</span>
          </footer>
        </div>
      </main>
    </div>
  );
}
