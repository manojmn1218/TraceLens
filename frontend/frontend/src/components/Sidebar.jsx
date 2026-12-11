import {
  LayoutDashboard,
  Activity,
  MessageSquare,
  Radio,
} from "lucide-react";

const navigation = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "executions", label: "Executions", icon: Activity },
  { id: "chat", label: "Agent Chat", icon: MessageSquare },
];

export default function Sidebar({ activePage, onNavigate, connected = true, dbStatus = "checking" }) {
  const statusLabel = !connected
    ? "Connection Issue"
    : dbStatus === "connected"
      ? "Agent & DB Connected"
      : "Agent Connected";

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-icon" aria-hidden="true">
          <Radio size={22} />
        </div>

        <div>
          <h2>TraceLens</h2>
          <span>AGENT OBSERVABILITY</span>
        </div>
      </div>

      <div className="sidebar-label">WORKSPACE</div>

      <nav className="sidebar-nav">
        {navigation.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`nav-item ${activePage === id ? "active" : ""}`}
            onClick={() => onNavigate(id)}
          >
            <Icon size={19} aria-hidden="true" />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      <div className="sidebar-footer">
        <span
          className={`connection-dot ${connected ? "" : "offline"}`}
          aria-hidden="true"
        />
        <div>
          <strong>{statusLabel}</strong>
          <small>Groq · Supabase · LangSmith</small>
        </div>
      </div>
    </aside>
  );
}
