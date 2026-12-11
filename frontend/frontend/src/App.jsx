import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  CheckCircle2,
  XCircle,
  Clock3,
  Coins,
  Moon,
  RefreshCw,
  Sun,
} from "lucide-react";

import Sidebar from "./components/Sidebar";
import MetricCard from "./components/MetricCard";
import RunsTable from "./components/RunsTable";
import ChatPanel from "./components/ChatPanel";
import { apiFetch } from "./api";

import "./App.css";

async function loadMonitoringRuns() {
  const data = await apiFetch("/monitoring/runs?limit=100");
  if (!Array.isArray(data.runs)) {
    throw new Error("The API response does not contain a runs array.");
  }
  return data.runs;
}

const PAGE_TITLES = {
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

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const [theme, setTheme] = useState(() => localStorage.getItem("tracelens-theme") || "dark");
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const themeTimerRef = useRef(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("tracelens-theme", theme);
  }, [theme]);

  useEffect(() => {
    return () => {
      if (themeTimerRef.current) clearTimeout(themeTimerRef.current);
      document.documentElement.classList.remove("theme-transition");
    };
  }, []);

  function toggleTheme() {
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (!reduced) {
      document.documentElement.classList.add("theme-transition");
      if (themeTimerRef.current) clearTimeout(themeTimerRef.current);
      themeTimerRef.current = setTimeout(() => {
        document.documentElement.classList.remove("theme-transition");
      }, 540);
    }
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  }

  const fetchRuns = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setRuns(await loadMonitoringRuns());
    } catch (err) {
      setError(`${err.message}. Check that the FastAPI backend is running.`);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    loadMonitoringRuns()
      .then((nextRuns) => {
        if (!cancelled) setRuns(nextRuns);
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
    };
  }, []);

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
      <Sidebar activePage={activePage} onNavigate={setActivePage} connected={!error} />

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">
            <span>TraceLens</span>
            <span className="breadcrumb-divider">/</span>
            <strong>{page.title}</strong>
          </div>

          <div className="topbar-actions">
            <button
              className="theme-toggle"
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
              <span>{theme === "dark" ? "Light" : "Dark"}</span>
            </button>

            <button className="refresh-button" type="button" onClick={fetchRuns} disabled={loading}>
              <RefreshCw size={16} className={loading ? "refresh-spinning" : ""} aria-hidden="true" />
              <span>{loading ? "Refreshing..." : "Refresh data"}</span>
            </button>
          </div>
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

              <RunsTable runs={runs.slice(0, 10)} loading={loading} />
            </>
          )}

          {activePage === "executions" && <RunsTable runs={runs} loading={loading} />}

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
