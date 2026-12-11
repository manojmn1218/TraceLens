import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

load_dotenv(Path(__file__).with_name(".env"))


def get_project_name() -> str:
    """Return the configured LangSmith project name."""
    return os.getenv("LANGSMITH_PROJECT", "My_Agent").strip() or "My_Agent"


@lru_cache(maxsize=1)
def _get_langsmith_client() -> Client:
    return Client()


def _compute_latency(run) -> float | None:
    if run.start_time and run.end_time:
        return (run.end_time - run.start_time).total_seconds()
    return None


def _base_run_payload(run) -> dict:
    return {
        "id": str(run.id),
        "name": run.name,
        "run_type": run.run_type,
        "status": "error" if run.error else "success",
        "start_time": run.start_time.isoformat() if run.start_time else None,
        "latency_seconds": _compute_latency(run),
        "input": run.inputs,
        "output": run.outputs,
        "error": run.error,
        "total_tokens": getattr(run, "total_tokens", None),
        "prompt_tokens": getattr(run, "prompt_tokens", None),
        "completion_tokens": getattr(run, "completion_tokens", None),
    }


def get_recent_runs(limit: int = 20) -> list[dict]:
    """Fetch recent root agent runs from the configured LangSmith project."""
    client = _get_langsmith_client()

    runs = client.list_runs(
        project_name=get_project_name(),
        is_root=True,
        run_type="chain",
        limit=limit,
    )

    results = []
    for run in runs:
        extra = run.extra or {}
        metadata = extra.get("metadata", {}) or {}
        item = _base_run_payload(run)
        item["metadata"] = metadata
        results.append(item)

    return results


def get_run_trace(run_id: str) -> list[dict]:
    """Fetch all spans belonging to a trace sorted chronologically by start_time."""
    client = _get_langsmith_client()

    try:
        trace_runs = client.list_runs(
            project_name=get_project_name(),
            trace_id=run_id,
            limit=100,
        )

        results = []
        for run in trace_runs:
            item = _base_run_payload(run)
            item["parent_run_id"] = str(run.parent_run_id) if run.parent_run_id else None
            item["trace_id"] = str(run.trace_id) if run.trace_id else None
            results.append(item)

        results.sort(key=lambda item: item.get("start_time") or "")
        return results
    except Exception as exc:
        print(f"LangSmith trace retrieval failed: {exc!r}", flush=True)
        raise
