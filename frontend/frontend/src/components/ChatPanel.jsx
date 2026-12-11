import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import {
  Bot,
  Check,
  Copy,
  Database,
  Download,
  LoaderCircle,
  MessageSquare,
  Plus,
  Send,
  Trash2,
  User,
} from "lucide-react";
import { apiFetch } from "../api";

const AGENT_MODES = [
  { id: "balanced", label: "Balanced" },
  { id: "code", label: "Code & Tech" },
  { id: "tutor", label: "Study Tutor" },
  { id: "concise", label: "Executive Brief" },
];

const suggestions = [
  "Solve x^2 - 5x + 6 = 0 and convert 100 USD to INR",
  "What is the current weather in Bengaluru?",
  "Summarize https://fastapi.tiangolo.com in 4 bullet points",
  "Define telemetry with synonyms and example",
  "Convert Unix timestamp 1765450000 and hash 'TraceLens' with SHA-256",
  "Search the web for latest Python 3.14 highlights",
];

function mapMessages(rows = []) {
  return rows.map((msg) => ({ id: msg.id, role: msg.role, content: msg.content }));
}

function renderFormattedText(text) {
  const tokens = String(text).split(/(\*\*[^*]+\*\*|`[^`]+`|https?:\/\/[^\s)]+)/g);
  return tokens.map((part, idx) => {
    if (!part) return null;
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code key={idx} className="chat-inline-code">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (/^https?:\/\//.test(part)) {
      return (
        <a key={idx} href={part} target="_blank" rel="noopener noreferrer" className="chat-link">
          {part}
        </a>
      );
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

function exportChatMarkdown(messages, title) {
  const lines = [`# ${title || "My_Agent Conversation"}`, ""];
  messages.forEach((msg) => {
    lines.push(`### ${msg.role === "user" ? "You" : "My_Agent"}`);
    lines.push(msg.content);
    lines.push("");
  });
  const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "tracelens-chat.md";
  link.click();
  URL.revokeObjectURL(url);
}

export default function ChatPanel({ onRunCompleted }) {
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [dbStatus, setDbStatus] = useState("checking");
  const [mode, setMode] = useState("balanced");
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [copiedIndex, setCopiedIndex] = useState(null);
  const [error, setError] = useState("");
  const messagesEndRef = useRef(null);

  const loadSessionMessages = useCallback(async (sessionId) => {
    setLoadingMessages(true);
    setError("");
    try {
      const data = await apiFetch(`/chat/sessions/${sessionId}/messages`);
      setActiveSessionId(sessionId);
      setMessages(mapMessages(data.messages));
    } catch (err) {
      setError(err.message || "Unable to load chat history.");
    } finally {
      setLoadingMessages(false);
    }
  }, []);

  const refreshSessions = useCallback(async () => {
    try {
      const data = await apiFetch("/chat/sessions");
      const list = Array.isArray(data.sessions) ? data.sessions : [];
      setDbStatus(data.database_status || "not_configured");
      setSessions(list);
      return list;
    } catch {
      setDbStatus("offline");
      return null;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    apiFetch("/chat/sessions")
      .then(async (data) => {
        if (cancelled) return;
        const list = Array.isArray(data.sessions) ? data.sessions : [];
        setDbStatus(data.database_status || "not_configured");
        setSessions(list);
        if (list.length > 0) {
          const msgData = await apiFetch(`/chat/sessions/${list[0].id}/messages`);
          if (!cancelled) {
            setActiveSessionId(list[0].id);
            setMessages(mapMessages(msgData.messages));
          }
        }
      })
      .catch(() => {
        if (!cancelled) setDbStatus("offline");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  function startNewChat() {
    if (loading) return;
    setActiveSessionId(null);
    setMessages([]);
    setError("");
  }

  async function handleDeleteSession() {
    if (!activeSessionId || loading) return;
    setError("");
    try {
      await apiFetch(`/chat/sessions/${activeSessionId}`, { method: "DELETE" });
      const remaining = sessions.filter((s) => s.id !== activeSessionId);
      setSessions(remaining);
      if (remaining.length > 0) {
        await loadSessionMessages(remaining[0].id);
      } else {
        startNewChat();
      }
    } catch (err) {
      setError(err.message || "Unable to delete chat session.");
    }
  }

  async function copyMessage(content, index) {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedIndex(index);
      setTimeout(() => setCopiedIndex((prev) => (prev === index ? null : prev)), 1500);
    } catch {
      setCopiedIndex(null);
    }
  }

  async function sendMessage(text = question) {
    const prompt = text.trim();
    if (!prompt || loading) return;

    setMessages((prev) => [...prev, { role: "user", content: prompt }]);
    setQuestion("");
    setError("");
    setLoading(true);

    try {
      const data = await apiFetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: prompt, session_id: activeSessionId, mode }),
      });
      setMessages((prev) => [...prev, { role: "assistant", content: data.answer }]);
      if (data.session_id) {
        setActiveSessionId(data.session_id);
        await refreshSessions();
      }
      onRunCompleted?.();
    } catch (err) {
      setError(err.message || "Unable to connect. Check whether the backend is running.");
    } finally {
      setLoading(false);
    }
  }

  const activeSession = sessions.find((s) => s.id === activeSessionId);
  const statusBadgeText =
    dbStatus === "connected" ? "Supabase Memory" : dbStatus === "schema_missing" ? "Run SQL Schema" : "Online";

  return (
    <section className="chat-panel">
      <div className="chat-heading">
        <div className="chat-heading-icon" aria-hidden="true">
          <MessageSquare size={22} />
        </div>
        <div>
          <h2>Agent Chat</h2>
          <p>
            {dbStatus === "connected" ? "Multi-turn conversations saved to Supabase" : "Ask your AI agent a question"}
          </p>
        </div>
        <span className="chat-online">
          <span className="connection-dot" />
          {dbStatus === "connected" && <Database size={13} aria-hidden="true" />}
          {statusBadgeText}
        </span>
      </div>

      <div className="chat-toolbar">
        <div className="mode-pills" role="group" aria-label="Agent response mode">
          {AGENT_MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              className={`filter-pill ${mode === m.id ? "active" : ""}`}
              disabled={loading}
              onClick={() => setMode(m.id)}
            >
              {m.label}
            </button>
          ))}
        </div>

        {messages.length > 0 && (
          <button
            type="button"
            className="export-btn"
            onClick={() => exportChatMarkdown(messages, activeSession?.title)}
            title="Download conversation as Markdown"
          >
            <Download size={14} aria-hidden="true" />
            <span>Export .md</span>
          </button>
        )}
      </div>

      {dbStatus === "connected" && (
        <div className="chat-sessions-bar">
          <button type="button" className="session-action-btn" onClick={startNewChat} disabled={loading}>
            <Plus size={15} aria-hidden="true" />
            <span>New Chat</span>
          </button>

          <select
            className="session-select"
            aria-label="Saved chat sessions"
            value={activeSessionId || ""}
            disabled={loading || loadingMessages || sessions.length === 0}
            onChange={(e) => (e.target.value ? loadSessionMessages(e.target.value) : startNewChat())}
          >
            <option value="">{sessions.length === 0 ? "No saved sessions yet" : "New unsaved chat"}</option>
            {sessions.map((session) => (
              <option key={session.id} value={session.id}>
                {session.title}
              </option>
            ))}
          </select>

          <button
            type="button"
            className="session-delete-btn"
            onClick={handleDeleteSession}
            disabled={!activeSessionId || loading}
            aria-label="Delete selected chat session"
            title="Delete current chat session"
          >
            <Trash2 size={15} aria-hidden="true" />
          </button>
        </div>
      )}

      <div className="chat-messages">
        {loadingMessages && (
          <div className="chat-loading">
            <LoaderCircle size={18} className="refresh-spinning" />
            Loading conversation...
          </div>
        )}

        {!loadingMessages && messages.length === 0 && (
          <div className="chat-welcome">
            <div className="welcome-icon" aria-hidden="true">
              <Bot size={32} />
            </div>
            <h3>Test your agent</h3>
            <p>
              Ask math, equations, live weather, currency, web search, webpage summaries, dictionary definitions, or developer utilities.
            </p>
            <div className="chat-suggestions">
              {suggestions.map((suggestion) => (
                <button key={suggestion} type="button" disabled={loading} onClick={() => sendMessage(suggestion)}>
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((message, index) => (
          <div className={`chat-message ${message.role}`} key={message.id || `${message.role}-${index}`}>
            <div className="message-avatar" aria-hidden="true">
              {message.role === "user" ? <User size={17} /> : <Bot size={17} />}
            </div>
            <div className="message-content">
              <div className="message-meta">
                <span>{message.role === "user" ? "You" : "My_Agent"}</span>
                {message.role === "assistant" && (
                  <button
                    type="button"
                    className="copy-mini-btn"
                    onClick={() => copyMessage(message.content, index)}
                    aria-label="Copy response"
                  >
                    {copiedIndex === index ? <Check size={12} aria-hidden="true" /> : <Copy size={12} aria-hidden="true" />}
                    <span>{copiedIndex === index ? "Copied" : "Copy"}</span>
                  </button>
                )}
              </div>
              <p>{message.role === "assistant" ? renderFormattedText(message.content) : message.content}</p>
            </div>
          </div>
        ))}

        {loading && (
          <div className="chat-loading">
            <LoaderCircle size={18} className="refresh-spinning" />
            Agent is thinking...
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {error && <p className="chat-error">{error}</p>}

      <form
        className="chat-input-area"
        onSubmit={(event) => {
          event.preventDefault();
          sendMessage();
        }}
      >
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Ask My_Agent something..."
          disabled={loading}
          aria-label="Your question"
        />
        <button type="submit" disabled={loading || !question.trim()}>
          <Send size={18} aria-hidden="true" />
          <span>Send</span>
        </button>
      </form>

      <p className="chat-footnote">
        Powered by Groq · Memory by Supabase · Observability by LangSmith
      </p>
    </section>
  );
}
