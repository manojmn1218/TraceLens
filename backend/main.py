import os
import time
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent import AGENT_MODES, run_agent
from tools import ALL_TOOLS
from database import (
    add_message,
    create_session,
    delete_session,
    get_database_health,
    get_database_status,
    get_session,
    get_session_messages,
    is_database_configured,
    is_valid_uuid,
    list_chat_runs,
    list_sessions,
    log_chat_run,
    touch_session,
)
from monitoring import get_project_name, get_recent_runs, get_run_trace

DEFAULT_ALLOWED_ORIGINS = (
    "http://localhost:5173,"
    "http://127.0.0.1:5173,"
    "http://localhost:5174,"
    "http://127.0.0.1:5174"
)


def get_allowed_origins() -> list[str]:
    """Return normalized CORS origins from ALLOWED_ORIGINS or local defaults."""
    raw = os.getenv("ALLOWED_ORIGINS", DEFAULT_ALLOWED_ORIGINS)
    origins = [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]
    return origins or DEFAULT_ALLOWED_ORIGINS.split(",")


app = FastAPI(title="My_Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=64)
    mode: Literal["balanced", "code", "tutor", "concise"] = "balanced"


class ChatResponse(BaseModel):
    answer: str
    session_id: str | None = None


class SessionCreateRequest(BaseModel):
    title: str = Field(default="New Chat", max_length=120)


def _check_limit(limit: int, max_limit: int = 100) -> None:
    if not 1 <= limit <= max_limit:
        raise HTTPException(status_code=400, detail=f"Limit must be between 1 and {max_limit}.")


def _require_db() -> None:
    if not is_database_configured():
        raise HTTPException(status_code=503, detail="Supabase database is not configured.")


def _validate_uuid(value: str, label: str = "session_id") -> None:
    if not is_valid_uuid(value):
        raise HTTPException(status_code=400, detail=f"Invalid {label} format.")


@app.get("/")
def root():
    return {"status": "ok", "agent": "My_Agent", "health": "/health", "docs": "/docs"}


@app.get("/health")
def health_check():
    db_status, db_hint = get_database_health()
    payload = {"status": "ok", "agent": "My_Agent", "database": db_status}
    if db_hint:
        payload["database_hint"] = db_hint
    return payload


@app.get("/capabilities")
def capabilities():
    return {
        "tools": [{"name": t.name, "description": t.description} for t in ALL_TOOLS],
        "modes": [{"id": k, "label": v["label"]} for k, v in AGENT_MODES.items()],
    }


@app.get("/chat/sessions")
def get_chat_sessions(limit: int = 30):
    _check_limit(limit)
    if not is_database_configured():
        return {"configured": False, "database_status": "not_configured", "sessions": []}

    try:
        return {"configured": True, "database_status": "connected", "sessions": list_sessions(limit=limit)}
    except Exception as exc:
        print(f"Supabase list_sessions failed: {exc!r}", flush=True)
        if get_database_status() == "schema_missing":
            return {"configured": True, "database_status": "schema_missing", "sessions": []}
        raise HTTPException(status_code=502, detail="Unable to retrieve chat sessions from Supabase.")


@app.post("/chat/sessions")
def create_chat_session(request: SessionCreateRequest | None = None):
    _require_db()
    try:
        return {"session": create_session(title=request.title if request else "New Chat")}
    except Exception as exc:
        print(f"Supabase create_session failed: {exc!r}", flush=True)
        raise HTTPException(status_code=502, detail="Unable to create chat session in Supabase.")


@app.get("/chat/sessions/{session_id}/messages")
def get_chat_session_messages(session_id: str, limit: int = 100):
    _check_limit(limit, max_limit=200)
    _require_db()
    _validate_uuid(session_id)

    try:
        session = get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found.")
        return {"session": session, "messages": get_session_messages(session_id, limit=limit)}
    except HTTPException:
        raise
    except Exception as exc:
        print(f"Supabase get_session_messages failed: {exc!r}", flush=True)
        raise HTTPException(status_code=502, detail="Unable to load messages from Supabase.")


@app.delete("/chat/sessions/{session_id}")
def delete_chat_session(session_id: str):
    _require_db()
    _validate_uuid(session_id)

    try:
        if not delete_session(session_id):
            raise HTTPException(status_code=404, detail="Chat session not found.")
        return {"deleted": True, "session_id": session_id}
    except HTTPException:
        raise
    except Exception as exc:
        print(f"Supabase delete_session failed: {exc!r}", flush=True)
        raise HTTPException(status_code=502, detail="Unable to delete chat session from Supabase.")


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    session_id = request.session_id
    history: list[dict] = []

    if session_id:
        _require_db()
        _validate_uuid(session_id)
        try:
            if not get_session(session_id):
                raise HTTPException(status_code=404, detail="Chat session not found.")
            history = get_session_messages(session_id, limit=20, latest_only=True)
        except HTTPException:
            raise
        except Exception as exc:
            print(f"Supabase session lookup failed: {exc!r}", flush=True)
            raise HTTPException(status_code=502, detail="Unable to access chat session in Supabase.")
    elif is_database_configured():
        try:
            session_id = create_session(title=request.question)["id"]
        except Exception as exc:
            print(f"Supabase auto-session creation skipped: {exc!r}", flush=True)
            session_id = None

    started = time.perf_counter()
    try:
        answer = run_agent(request.question, history=history, mode=request.mode)
        latency = time.perf_counter() - started
        if session_id:
            try:
                add_message(session_id, "user", request.question)
                add_message(session_id, "assistant", answer)
                touch_session(session_id, first_question=request.question if not history else None)
            except Exception as exc:
                print(f"Supabase message persistence failed: {exc!r}", flush=True)
        log_chat_run(session_id, request.question, answer, "success", latency)
        return ChatResponse(answer=answer, session_id=session_id)
    except Exception as exc:
        print(f"Agent execution failed: {exc!r}", flush=True)
        log_chat_run(session_id, request.question, None, "error", time.perf_counter() - started, repr(exc))
        raise HTTPException(status_code=500, detail="Agent execution failed. Check the backend terminal.")


@app.get("/monitoring/db-runs")
def monitoring_db_runs(limit: int = 50):
    _check_limit(limit)
    _require_db()
    try:
        runs = list_chat_runs(limit=limit)
        return {"count": len(runs), "runs": runs}
    except Exception as exc:
        print(f"Supabase list_chat_runs failed: {exc!r}", flush=True)
        raise HTTPException(status_code=502, detail="Unable to retrieve stored runs from Supabase.")


@app.get("/monitoring/runs")
def monitoring_runs(limit: int = 20):
    _check_limit(limit)
    try:
        runs = get_recent_runs(limit=limit)
        return {"project": get_project_name(), "count": len(runs), "runs": runs}
    except Exception as exc:
        print(f"LangSmith get_recent_runs failed: {exc!r}", flush=True)
        raise HTTPException(status_code=502, detail="Unable to retrieve runs from LangSmith. Check the backend terminal.")


@app.get("/monitoring/runs/{run_id}/trace")
def monitoring_trace(run_id: str):
    _validate_uuid(run_id, label="run_id")
    try:
        runs = get_run_trace(run_id)
        return {"trace_id": run_id, "count": len(runs), "runs": runs}
    except Exception as exc:
        print(f"LangSmith monitoring_trace failed: {exc!r}", flush=True)
        raise HTTPException(status_code=502, detail="Unable to retrieve the LangSmith trace.")
