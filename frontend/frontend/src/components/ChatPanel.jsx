
import { useState } from "react";
import { MessageSquare, Send, LoaderCircle, Bot, User } from "lucide-react";
import { API_URL } from "../config";

const suggestions = [
  "Calculate sqrt(144) + (25 * 4) and solve 2x + 5 = 15",
  "What is the current weather in Bengaluru?",
  "Convert 100 USD to INR and 5 km to miles",
  "What is the current time in IST and New York?",
  "Search the web for latest FastAPI updates",
];

export default function ChatPanel() {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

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
        body: JSON.stringify({ question: prompt }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "The agent request failed.");
      }

      setMessages((previous) => [
        ...previous,
        { role: "assistant", content: data.answer },
      ]);
    } catch (err) {
      setError(
        err.message || "Unable to connect. Check whether the backend is running."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="chat-panel">
      <div className="chat-heading">
        <div className="chat-heading-icon">
          <MessageSquare size={22} />
        </div>
        <div>
          <h2>Agent Chat</h2>
          <p>Ask your AI agent a question</p>
        </div>
        <span className="chat-online">
          <span className="connection-dot" />
          Online
        </span>
      </div>

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="chat-welcome">
            <div className="welcome-icon">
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
            key={`${message.role}-${index}`}
          >
            <div className="message-avatar">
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
            <LoaderCircle size={18} />
            Agent is thinking...
          </div>
        )}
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
          <Send size={18} />
          <span>Send</span>
        </button>
      </form>

      <p className="chat-footnote">
        Powered by Groq · Observability by LangSmith
      </p>
    </section>
  );
}
