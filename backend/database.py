import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv(Path(__file__).with_name(".env"))

_cached_client: Client | None = None
_cached_creds: tuple[str, str] | None = None


def _clean_env(name: str) -> str:
    return os.getenv(name, "").strip().strip('"').strip("'")


def _normalize_url(raw_url: str) -> str:
    cleaned = raw_url.strip().strip('"').strip("'").rstrip("/")
    if not cleaned:
        return ""
    parsed = urlsplit(cleaned)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        if parsed.path in ("", "/") or parsed.path.startswith("/rest"):
            return f"{parsed.scheme}://{parsed.netloc}"
    return cleaned


def _get_credentials() -> tuple[str, str]:
    url = _normalize_url(os.getenv("SUPABASE_URL", ""))
    key = _clean_env("SUPABASE_SERVICE_ROLE_KEY") or _clean_env("SUPABASE_SECRET_KEY") or _clean_env("SUPABASE_KEY")
    return url, key


def is_database_configured() -> bool:
    """Return True when Supabase URL and service key are set."""
    return all(_get_credentials())


def get_supabase_client() -> Client | None:
    """Return a cached Supabase client, or None if credentials are not configured."""
    global _cached_client, _cached_creds

    url, key = _get_credentials()
    if not url or not key:
        return None

    if _cached_client is None or _cached_creds != (url, key):
        client = create_client(url, key)
        if key.startswith("sb_secret_"):
            client.options.headers.pop("Authorization", None)
            client.postgrest.session.headers.pop("authorization", None)
        _cached_client, _cached_creds = client, (url, key)

    return _cached_client


def _require_client() -> Client:
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase is not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
    return client


def is_valid_uuid(value: str) -> bool:
    """Return True if value is a valid UUID string."""
    try:
        UUID(value)
        return True
    except (ValueError, TypeError):
        return False


def get_database_health() -> tuple[str, str | None]:
    """Probe Supabase connectivity and return (status, safe_diagnostic_hint)."""
    if not is_database_configured():
        return "not_configured", None

    try:
        url, _ = _get_credentials()
        if "supabase.com/dashboard" in url.lower():
            return "error", "SUPABASE_URL is a dashboard link; use https://<project-ref>.supabase.co from Project Settings -> Data API."
        client = get_supabase_client()
        if client is None:
            return "not_configured", None
        client.table("chat_sessions").select("id").limit(1).execute()
        return "connected", None
    except Exception as exc:
        print(f"Supabase health check failed: {exc!r}", flush=True)
        msg = str(exc).lower()
        if "pgrst205" in msg or ("chat_sessions" in msg and ("does not exist" in msg or "could not find the table" in msg)):
            return "schema_missing", "Run backend/supabase_schema.sql in Supabase SQL Editor."
        if "pgrst125" in msg or "invalid path" in msg:
            return "error", "SUPABASE_URL has an extra path; use only https://<project-ref>.supabase.co"
        if "invalid url" in msg:
            return "error", "Invalid SUPABASE_URL; use https://<project-ref>.supabase.co"
        if any(tok in msg for tok in ("pgrst301", "invalid api key", "unauthorized", "401", "jwt")):
            return "error", "Invalid SUPABASE_SERVICE_ROLE_KEY (or wrong key type); use secret/service_role key."
        return "error", "Supabase connection failed; check Render backend logs."


def get_database_status() -> str:
    """Return only the Supabase status string."""
    return get_database_health()[0]


def _make_title(text: str) -> str:
    cleaned = " ".join(text.strip().split())
    return "New Chat" if not cleaned else f"{cleaned[:57]}..." if len(cleaned) > 60 else cleaned


def list_sessions(limit: int = 30) -> list[dict]:
    """List recent chat sessions ordered by most recently updated."""
    res = _require_client().table("chat_sessions").select("id, title, created_at, updated_at").order("updated_at", desc=True).limit(limit).execute()
    return res.data or []


def create_session(title: str = "New Chat") -> dict:
    """Create a new chat session and return its record."""
    res = _require_client().table("chat_sessions").insert({"title": _make_title(title)}).execute()
    if not res.data:
        raise RuntimeError("Failed to create chat session in Supabase.")
    return res.data[0]


def get_session(session_id: str) -> dict | None:
    """Fetch a single chat session by ID."""
    rows = _require_client().table("chat_sessions").select("id, title, created_at, updated_at").eq("id", session_id).limit(1).execute().data or []
    return rows[0] if rows else None


def delete_session(session_id: str) -> bool:
    """Delete a chat session (cascading its messages). Returns True if deleted."""
    return bool(_require_client().table("chat_sessions").delete().eq("id", session_id).execute().data)


def get_session_messages(session_id: str, limit: int = 100, latest_only: bool = False) -> list[dict]:
    """Return messages for a session in chronological order."""
    rows = (
        _require_client()
        .table("chat_messages")
        .select("id, session_id, role, content, created_at")
        .eq("session_id", session_id)
        .order("created_at", desc=latest_only)
        .limit(limit)
        .execute()
        .data
        or []
    )
    return list(reversed(rows)) if latest_only else rows


def add_message(session_id: str, role: str, content: str) -> dict:
    """Insert a chat message into Supabase."""
    res = _require_client().table("chat_messages").insert({"session_id": session_id, "role": role, "content": content}).execute()
    if not res.data:
        raise RuntimeError("Failed to save chat message in Supabase.")
    return res.data[0]


def touch_session(session_id: str, first_question: str | None = None) -> None:
    """Update session timestamp and replace default 'New Chat' title if needed."""
    payload: dict[str, str] = {"updated_at": datetime.now(timezone.utc).isoformat()}
    if first_question:
        existing = get_session(session_id)
        if existing and existing.get("title") == "New Chat":
            payload["title"] = _make_title(first_question)
    _require_client().table("chat_sessions").update(payload).eq("id", session_id).execute()


def log_chat_run(
    session_id: str | None,
    question: str,
    answer: str | None,
    status: str,
    latency_seconds: float,
    error: str | None = None,
) -> None:
    """Persist an execution summary row to chat_runs without interrupting the response on DB errors."""
    client = get_supabase_client()
    if client is None:
        return
    try:
        client.table("chat_runs").insert({
            "session_id": session_id,
            "question": question,
            "answer": answer,
            "status": status,
            "latency_seconds": round(latency_seconds, 4),
            "error": error,
        }).execute()
    except Exception as exc:
        print(f"Supabase run logging failed: {exc!r}", flush=True)


def list_chat_runs(limit: int = 50) -> list[dict]:
    """Fetch recent persisted runs from Supabase."""
    res = (
        _require_client()
        .table("chat_runs")
        .select("id, session_id, question, answer, status, latency_seconds, error, created_at")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return res.data or []
