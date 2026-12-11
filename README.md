# My_Agent & TraceLens

A full-stack AI assistant and observability dashboard powered by **FastAPI**, **LangChain**, **Groq**, **LangSmith**, and **React + Vite**.

`My_Agent` runs a tool-using LangChain agent (`openai/gpt-oss-20b` via Groq), while **TraceLens** provides a web interface to chat with the agent, track execution metrics, and inspect nested LangSmith trace trees.

---

## Features

- **Tool-Enabled AI Agent (`backend/agent.py`, `backend/tools.py`)**
  - Built with LangChain `create_agent` and `ChatGroq` (`openai/gpt-oss-20b`).
  - **Scientific Calculator (`calculator`)**: Safe AST-based arithmetic and scientific math (`sqrt`, `sin`, `cos`, `tan`, `log`, `factorial`, `pi`, `e`, etc.) without `eval()`.
  - **Equation Solver (`solve_equation`)**: Solves algebraic equations (e.g., `2x + 5 = 15`, `x^2 - 5x + 6 = 0`) via SymPy.
  - **Live Web Search (`web_search`)**: Searches live web results via DuckDuckGo (`ddgs`).
  - **Date, Time & Timezones (`get_current_datetime`)**: Current date/time and timezone comparisons via `zoneinfo` + `tzdata`.
  - **Unit & Currency Converters (`convert_units`, `convert_currency`)**: Offline unit conversions (length, mass, temperature, data, time, speed, volume, area) and cached live exchange rates with fallback.
  - **Weather Lookup (`get_weather`)**: Live conditions and 3-day forecasts via Open-Meteo (with postal cleanup, TTL cache, and `wttr.in` fallback).
  - **Webpage Summarizer (`summarize_webpage`)**: Safely fetches public `http`/`https` pages (with SSRF checks) and extracts clean readable text.
  - **Dictionary Lookup (`dictionary_lookup`)**: Definitions, phonetics, examples, and synonyms.
  - **Developer Utilities (`developer_utility`)**: JSON formatter/validator, Base64 encode/decode, Unix timestamp converter, and SHA-256 hashing.
  - **Response Modes (`balanced`, `code`, `tutor`, `concise`)**: Switchable agent styles per conversation.
  - **Text Statistics (`text_statistics`)**: Counts words, characters, and sentences.
- **FastAPI, Supabase & LangSmith API (`backend/main.py`, `backend/database.py`, `backend/monitoring.py`)**
  - `GET /`, `GET /health`, `GET /capabilities` — Service info, Supabase health status, and active tools/modes.
  - `POST /chat` — Send a prompt to `My_Agent` (with multi-turn history when `session_id` is used).
  - `GET /chat/sessions`, `POST /chat/sessions`, `GET /chat/sessions/{session_id}/messages`, `DELETE /chat/sessions/{session_id}` — Persistent multi-turn chat sessions stored in Supabase PostgreSQL.
  - `GET /monitoring/db-runs` — Retrieve execution summaries logged to Supabase (`chat_runs`).
  - `GET /monitoring/runs` — Retrieve recent root runs, latencies, and token counts from LangSmith.
  - `GET /monitoring/runs/{run_id}/trace` — Retrieve nested span trees for a trace.
- **TraceLens Dashboard (`frontend/frontend/`)**
  - **Overview**: KPI cards (Total Runs, Successful Runs, Failed Runs, Average Latency, Recorded Tokens), interactive **Latency Trend** & **Reliability / Token Split** charts, and recent runs.
  - **Executions**: Searchable, status-filterable, paginated run table switching between **LangSmith** traces and **Supabase DB** logs, with **Export CSV** and a centered **Execution Inspector** modal with one-click Run ID copy.
  - **Execution Flow**: Nested parent-child trace step viewer with per-step metrics and expandable **Inspect I/O** payloads.
  - **Agent Chat**: Interactive multi-turn prompt playground with response mode selector, formatted Markdown/link rendering, reply copy, **Export .md**, saved Supabase session switching, deletion, and starter suggestions.

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, LangChain, `langchain-groq`, LangSmith, `supabase`, `python-dotenv`, `requests`, `ddgs`, `sympy`, `tzdata`
- **Database:** Supabase (PostgreSQL) — `chat_sessions`, `chat_messages`, and `chat_runs` tables
- **Frontend:** React 19, Vite, Lucide React

---

## Project Structure

```text
My_Agent/
├── backend/
│   ├── agent.py             # LangChain agent and system prompt
│   ├── tools.py             # Agent tools (math, equations, web search, weather, time, units, currency, text)
│   ├── database.py          # Supabase PostgreSQL client and session/run persistence
│   ├── supabase_schema.sql  # SQL schema for Supabase SQL Editor
│   ├── main.py              # FastAPI endpoints and CORS config
│   ├── monitoring.py        # LangSmith run & trace retrieval
│   ├── requirements.txt     # Python dependencies
│   ├── .env.example         # Environment variable template
│   ├── tests.py             # Unit and integration tests
│   ├── test_connection.py   # Groq + LangSmith smoke test
│   └── test_langsmith.py    # LangSmith @traceable test
└── frontend/
    └── frontend/            # React + Vite TraceLens dashboard
        ├── index.html
        ├── package.json
        └── src/
            ├── api.js
            ├── App.jsx
            ├── App.css
            └── components/
                ├── ChatPanel.jsx
                ├── ExecutionFlow.jsx
                ├── MetricCard.jsx
                ├── RunDetails.jsx
                ├── RunsTable.jsx
                ├── Sidebar.jsx
                └── TelemetryCharts.jsx
├── render.yaml              # Render Blueprint deployment config
```

---

## Local Setup

### 1. Supabase Database Setup
1. Create a free project at [supabase.com](https://supabase.com).
2. Open **SQL Editor** in your Supabase project and run the contents of `backend/supabase_schema.sql` to create `chat_sessions`, `chat_messages`, and `chat_runs`.
3. Copy your **Project URL** and **`service_role` secret key** from **Project Settings → API**.

### 2. Backend
Create `backend/.env` (see `backend/.env.example`) with your API keys:
```env
GROQ_API_KEY=your_groq_api_key
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=My_Agent
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your_supabase_service_role_key
```

Install dependencies and start FastAPI:
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```
Backend runs at `http://127.0.0.1:8000`.

### 3. Frontend
Install packages and start Vite:
```bash
cd frontend/frontend
npm install
npm run dev
```
Open `http://localhost:5173` (or `5174`) in your browser.

### 4. Tests
```bash
cd backend
python -m unittest tests.py -v
```

```bash
cd frontend/frontend
npm run lint && npm run build
```
