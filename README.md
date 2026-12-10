# My_Agent & TraceLens

A full-stack AI assistant and observability dashboard powered by **FastAPI**, **LangChain**, **Groq**, **LangSmith**, and **React + Vite**.

`My_Agent` runs a tool-using LangChain agent (`openai/gpt-oss-20b` via Groq), while **TraceLens** provides a web interface to chat with the agent, track execution metrics, and inspect nested LangSmith trace trees.

---

## Features

- **Tool-Enabled AI Agent (`backend/agent.py`)**
  - Built with LangChain `create_agent` and `ChatGroq` (`openai/gpt-oss-20b`).
  - **Calculator tool**: Safe AST-based arithmetic evaluation (`+`, `-`, `*`, `/`, `**`, `%`) without `eval()`.
  - **Text statistics tool**: Counts words, characters, and sentences.
- **FastAPI & LangSmith Monitoring API (`backend/main.py`, `backend/monitoring.py`)**
  - `GET /health` — API health check.
  - `POST /chat` — Send a prompt to `My_Agent`.
  - `GET /monitoring/runs` — Retrieve recent root runs, latencies, and token counts from LangSmith.
  - `GET /monitoring/runs/{run_id}/trace` — Retrieve nested span trees for a trace.
- **TraceLens Dashboard (`frontend/frontend/`)**
  - **Overview**: KPI cards (Total Runs, Successful Runs, Failed Runs, Average Latency, Recorded Tokens) and recent runs.
  - **Executions**: Run history table with clickable rows opening a detailed **Execution Inspector** drawer.
  - **Execution Flow**: Nested parent-child trace step viewer with per-step status, latency, and token metrics.
  - **Agent Chat**: Interactive prompt playground with starter suggestions.

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, LangChain, `langchain-groq`, LangSmith, `python-dotenv`
- **Frontend:** React 19, Vite, Lucide React

---

## Project Structure

```text
My_Agent/
├── backend/
│   ├── agent.py             # LangChain agent, system prompt, and tools
│   ├── main.py              # FastAPI endpoints and CORS config
│   ├── monitoring.py        # LangSmith run & trace retrieval
│   ├── requirements.txt     # Python dependencies
│   ├── test_connection.py   # Groq + LangSmith smoke test
│   └── test_langsmith.py    # LangSmith @traceable test
└── frontend/
    └── frontend/            # React + Vite TraceLens dashboard
        ├── index.html
        ├── package.json
        └── src/
            ├── App.jsx
            ├── App.css
            └── components/
                ├── ChatPanel.jsx
                ├── ExecutionFlow.jsx
                ├── MetricCard.jsx
                ├── RunDetails.jsx
                ├── RunsTable.jsx
                └── Sidebar.jsx
```

---

## Local Setup

### 1. Backend
Create `backend/.env` with your API keys:
```env
GROQ_API_KEY=your_groq_api_key
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=My_Agent
```

Install dependencies and start FastAPI:
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```
Backend runs at `http://127.0.0.1:8000`.

### 2. Frontend
Install packages and start Vite on port `5174` (matching the CORS origin in `backend/main.py`):
```bash
cd frontend/frontend
npm install
npm run dev -- --port 5174
```
Open `http://localhost:5174` in your browser.
