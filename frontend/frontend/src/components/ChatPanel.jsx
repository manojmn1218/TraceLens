import { useCallback, useEffect, useRef, useState } from "react";
import {
  Bot,
  Database,
  LoaderCircle,
  MessageSquare,
  Plus,
  Send,
  Trash2,
  User,
} from "lucide-react";
import { API_URL } from "../config";

const suggestions = [
  "Calculate sqrt(144) + (25 * 4) and solve 2x + 5 = 15",
  "What is the current weather in Bengaluru?",
  "Convert 100 USD to INR and 5 km to miles",
  "What is the current time in IST and New York?",
  "Search the web for latest FastAPI updates",
];

async function readResponseData(response) {
  const raw = await response.text();
  if (!raw) return {};
  try {
    return JSON.parse(raw);
  } catch {
    return { detail: raw };
  }
}

export default function ChatPanel() {
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [dbStatus, setDbStatus] = useState("checking");
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [error, setError] = useState("");
  const messagesEndRef = useRef(null);

  const loadSessionMessages = useCallback(async (sessionId) => {
    setLoadingMessages(true);
    setError("");
    try {
      const response = await fetch(
        `${API_URL}/chat/sessions/${sessionId}/messages`
      );
      const data = await readResponseData(response);
      if (!response.ok) {
        throw new Error(data.detail || "Unable to load chat messages.");
      }
      setActiveSessionId(sessionId);
      setMessages(
        (data.messages || []).map((msg) => ({
          id: msg.id,
          role: msg.role,
          content: msg.content,
        }))
      );
    } catch (err) {
      setError(err.message || "Unable to load chat history.");
    } finally {
      setLoadingMessages(false);
    }
  }, []);

  const refreshSessions = useCallback(async () => {
    try {
      const response = await fetch(`${API_URL}/chat/sessions`);
      const data = await readResponseData(response);
      if (!response.ok) return null;
      const list = Array.isArray(data.sessions) ? data.sessions : [];
      setDbStatus(data.database_status || "not_configured");
      setSessions(list);
      return { list, status: data.database_status };
    } catch {
      setDbStatus("offline");
      return null;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function init() {
      try {
        const response = await fetch(`${API_URL}/chat/sessions`);
        const data = await readResponseData(response);
        if (cancelled || !response.ok) return;

        const list = Array.isArray(data.sessions) ? data.sessions : [];
        setDbStatus(data.database_status || "not_configured");
        setSessions(list);

        if (list.length > 0) {
          const msgResponse = await fetch(
            `${API_URL}/chat/sessions/${list[0].id}/messages`
          );
          const msgData = await readResponseData(msgResponse);
          if (!cancelled && msgResponse.ok) {
            setActiveSessionId(list[0].id);
            setMessages(
              (msgData.messages || []).map((msg) => ({
                id: msg.id,
                role: msg.role,
                content: msg.content,
              }))
            );
          }
        }
      } catch {
        if (!cancelled) setDbStatus("offline");
      }
    }

    init();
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
      const response = await fetch(
        `${API_URL}/chat/sessions/${activeSessionId}`,
        { method: "DELETE" }
      );
      const data = await readResponseData(response);
      if (!response.ok) {
        throw new Error(data.detail || "Unable to delete chat session.");
      }

      const remaining = sessions.filter((s) => s.id !== activeSessionId);
      setSessions(remaining);
      if (remaining.length > 0) {
        await loadSessionMessages(remaining[0].id);
      } else {
        setActiveSessionId(null);
        setMessages([]);
      }
    } catch (err) {
      setError(err.message || "Unable to delete chat session.");
    }
  }

  async function sendMessage(text = question) {
    const prompt = text.trim();

    if (!prompt || loading) return;

    setMessages((previous) => [
      ...previous,
      { role: "user", content: prompt },
    ]);
    setQuestion("");
    setError("");
    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: prompt,
          session_id: activeSessionId,
        }),
      });

      const data = await readResponseData(response);

      if (!response.ok) {
        throw new Error(data.detail || "The agent request failed.");
      }

      setMessages((previous) => [
        ...previous,
        { role: "assistant", content: data.answer },
      ]);

      if (data.session_id) {
        setActiveSessionId(data.session_id);
        await refreshSessions();
      }
    } catch (err) {
      setError(
        err.message || "Unable to connect. Check whether the backend is running."
      );
    } finally {
      setLoading(false);
    }
  }

  const statusBadgeText =
    dbStatus === "connected"
      ? "Supabase Memory"
      : dbStatus === "schema_missing"
        ? "Run SQL Schema"
        : "Online";

  return (
    <section className="chat-panel">
      <div className="chat-heading">
        <div className="chat-heading-icon" aria-hidden="true">
          <MessageSquare size={22} />
        </div>
        <div>
          <h2>Agent Chat</h2>
          <p>
            {dbStatus === "connected"
              ? "Multi-turn conversations saved to Supabase"
              : "Ask your AI agent a question"}
          </p>
        </div>
        <span className="chat-online">
          <span className="connection-dot" />
          {dbStatus === "connected" && <Database size={13} aria-hidden="true" />}
          {statusBadgeText}
        </span>
      </div>

      {dbStatus === "connected" && (
        <div className="chat-sessions-bar">
          <button
            type="button"
            className="session-action-btn"
            onClick={startNewChat}
            disabled={loading}
          >
            <Plus size={15} aria-hidden="true" />
            <span>New Chat</span>
          </button>

          <select
            className="session-select"
            aria-label="Saved chat sessions"
            value={activeSessionId || ""}
            disabled={loading || loadingMessages || sessions.length === 0}
            onChange={(event) => {
              const id = event.target.value;
              if (id) {
                loadSessionMessages(id);
              } else {
                startNewChat();
              }
            }}
          >
            <option value="">
              {sessions.length === 0 ? "No saved sessions yet" : "New unsaved chat"}
            </option>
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
              Send a question to your Groq-powered agent.
              Its execution can then be inspected in LangSmith.
            </p>

            <div className="chat-suggestions">
              {suggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  disabled={loading}
                  onClick={() => sendMessage(suggestion)}
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((message, index) => (
          <div
            className={`chat-message ${message.role}`}
            key={message.id || `${message.role}-${index}`}
          >
            <div className="message-avatar" aria-hidden="true">
              {message.role === "user" ? (
                <User size={17} />
              ) : (
                <Bot size={17} />
              )}
            </div>
            <div className="message-content">
              <span>
                {message.role === "user" ? "You" : "My_Agent"}
              </span>
              <p>{message.content}</p>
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
