import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv(Path(__file__).with_name(".env"))

_cached_client: Client | None = None
_cached_credentials: tuple[str, str] | None = None


def _clean_env_value(name: str) -> str:
    return os.getenv(name, "").strip().strip('"').strip("'")


def _normalize_supabase_url(raw_url: str) -> str:
    cleaned = raw_url.strip().strip('"').strip("'").rstrip("/")
    if not cleaned:
        return ""
    parsed = urlsplit(cleaned)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        if parsed.path in ("", "/") or parsed.path.startswith("/rest"):
            return f"{parsed.scheme}://{parsed.netloc}"
    return cleaned


def _get_credentials() -> tuple[str, str]:
    url = _normalize_supabase_url(os.getenv("SUPABASE_URL", ""))
    key = (
        _clean_env_value("SUPABASE_SERVICE_ROLE_KEY")
        or _clean_env_value("SUPABASE_SECRET_KEY")
        or _clean_env_value("SUPABASE_KEY")
    )
    return url, key


def is_database_configured() -> bool:
    """Return True when Supabase URL and service key are set."""
    url, key = _get_credentials()
    return bool(url and key)


def get_supabase_client() -> Client | None:
    """Return a cached Supabase client, or None if credentials are not configured."""
    global _cached_client, _cached_credentials

    url, key = _get_credentials()
    if not url or not key:
        return None

    creds = (url, key)
    if _cached_client is None or _cached_credentials != creds:
        client = create_client(url, key)
        if key.startswith("sb_secret_"):
            # New Supabase secret keys must be sent via apikey, not Authorization: Bearer
            client.options.headers.pop("Authorization", None)
            client.postgrest.session.headers.pop("authorization", None)
        _cached_client = client
        _cached_credentials = creds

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
        message = str(exc).lower()
        if (
            "pgrst205" in message
            or ("chat_sessions" in message and ("does not exist" in message or "could not find the table" in message))
        ):
            return "schema_missing", "Run backend/supabase_schema.sql in Supabase SQL Editor."
        if "pgrst125" in message or "invalid path" in message:
            return "error", "SUPABASE_URL has an extra path; use only https://<project-ref>.supabase.co"
        if "invalid url" in message:
            return "error", "Invalid SUPABASE_URL; use https://<project-ref>.supabase.co"
        if any(token in message for token in ("pgrst301", "invalid api key", "unauthorized", "401", "jwt")):
            return "error", "Invalid SUPABASE_SERVICE_ROLE_KEY (or wrong key type); use secret/service_role key."
        return "error", "Supabase connection failed; check Render backend logs."


def get_database_status() -> str:
    """Return only the Supabase status string."""
    return get_database_health()[0]


def _build_session_title(question: str) -> str:
    cleaned = " ".join(question.strip().split())
    if not cleaned:
        return "New Chat"
    return f"{cleaned[:57]}..." if len(cleaned) > 60 else cleaned


def list_sessions(limit: int = 30) -> list[dict]:
    """List recent chat sessions ordered by most recently updated."""
    client = _require_client()
    response = (
        client.table("chat_sessions")
        .select("id, title, created_at, updated_at")
        .order("updated_at", desc=True)
        .limit(limit)
        .execute()
    )
    return response.data or []


def create_session(title: str = "New Chat") -> dict:
    """Create a new chat session and return its record."""
    client = _require_client()
    clean_title = _build_session_title(title) if title.strip() else "New Chat"
    response = (
        client.table("chat_sessions")
        .insert({"title": clean_title})
        .execute()
    )
    if not response.data:
        raise RuntimeError("Failed to create chat session in Supabase.")
    return response.data[0]


def get_session(session_id: str) -> dict | None:
    """Fetch a single chat session by ID."""
    client = _require_client()
    response = (
        client.table("chat_sessions")
        .select("id, title, created_at, updated_at")
        .eq("id", session_id)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def delete_session(session_id: str) -> bool:
    """Delete a chat session (and cascade its messages). Returns True if deleted."""
    client = _require_client()
    response = (
        client.table("chat_sessions")
        .delete()
        .eq("id", session_id)
        .execute()
    )
    return bool(response.data)


def get_session_messages(session_id: str, limit: int = 100, latest_only: bool = False) -> list[dict]:
    """Return messages for a session in chronological order."""
    client = _require_client()
    query = (
        client.table("chat_messages")
        .select("id, session_id, role, content, created_at")
        .eq("session_id", session_id)
        .order("created_at", desc=latest_only)
        .limit(limit)
    )
    rows = query.execute().data or []
    return list(reversed(rows)) if latest_only else rows


def add_message(session_id: str, role: str, content: str) -> dict:
    """Insert a chat message and refresh the parent session timestamp."""
    client = _require_client()
    response = (
        client.table("chat_messages")
        .insert({"session_id": session_id, "role": role, "content": content})
        .execute()
    )
    if not response.data:
        raise RuntimeError("Failed to save chat message in Supabase.")
    return response.data[0]


def touch_session(session_id: str, first_question: str | None = None) -> None:
    """Update session updated_at and replace default 'New Chat' title if needed."""
    client = _require_client()
    now_iso = datetime.now(timezone.utc).isoformat()
    payload: dict[str, str] = {"updated_at": now_iso}

    if first_question:
        existing = get_session(session_id)
        if existing and existing.get("title") == "New Chat":
            payload["title"] = _build_session_title(first_question)

    client.table("chat_sessions").update(payload).eq("id", session_id).execute()


def log_chat_run(
    session_id: str | None,
    question: str,
    answer: str | None,
    status: str,
    latency_seconds: float,
    error: str | None = None,
) -> None:
    """Persist an execution summary row to chat_runs without blocking the response on DB errors."""
    client = get_supabase_client()
    if client is None:
        return

    try:
        client.table("chat_runs").insert(
            {
                "session_id": session_id,
                "question": question,
                "answer": answer,
                "status": status,
                "latency_seconds": round(latency_seconds, 4),
                "error": error,
            }
        ).execute()
    except Exception as exc:
        print(f"Supabase run logging failed: {exc!r}")


def list_chat_runs(limit: int = 50) -> list[dict]:
    """Fetch recent persisted runs from Supabase."""
    client = _require_client()
    response = (
        client.table("chat_runs")
        .select("id, session_id, question, answer, status, latency_seconds, error, created_at")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return response.data or []
