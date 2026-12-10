
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

load_dotenv(Path(__file__).with_name(".env"))


def get_recent_runs(limit: int = 20):
    """Fetch recent runs from the My_Agent LangSmith project."""
    client = Client()

    runs = client.list_runs(
        project_name="My_Agent",
        is_root=True,
        limit=limit,
    )

    results = []

    for run in runs:
        latency = None
        if run.start_time and run.end_time:
            latency = (
                run.end_time - run.start_time
            ).total_seconds()

        extra = run.extra or {}
        metadata = extra.get("metadata", {}) or {}

        results.append({
            "id": str(run.id),
            "name": run.name,
            "run_type": run.run_type,
            "status": "error" if run.error else "success",
            "start_time": (
                run.start_time.isoformat()
                if run.start_time else None
            ),
            "latency_seconds": latency,
            "input": run.inputs,
            "output": run.outputs,
            "error": run.error,
            "total_tokens": getattr(run, "total_tokens", None),
            "prompt_tokens": getattr(run, "prompt_tokens", None),
            "completion_tokens": getattr(run, "completion_tokens", None),
            "metadata": metadata,
        })

    return results

def get_run_trace(run_id: str):
    client = Client()

    try:
        trace_runs = client.list_runs(
            project_name="My_Agent",
            trace_id=run_id,
            limit=100,
        )

        results = []

        for run in trace_runs:
            latency = None
            if run.start_time and run.end_time:
                latency = (
                    run.end_time - run.start_time
                ).total_seconds()

            results.append({
                "id": str(run.id),
                "parent_run_id": (
                    str(run.parent_run_id)
                    if run.parent_run_id else None
                ),
                "trace_id": (
                    str(run.trace_id)
                    if run.trace_id else None
                ),
                "name": run.name,
                "run_type": run.run_type,
                "status": "error" if run.error else "success",
                "latency_seconds": latency,
                "input": run.inputs,
                "output": run.outputs,
                "error": run.error,
                "total_tokens": getattr(run, "total_tokens", None),
                "prompt_tokens": getattr(run, "prompt_tokens", None),
                "completion_tokens": getattr(
                    run, "completion_tokens", None
                ),
            })

        results.sort(
            key=lambda item: item["start_time"] or ""
            if "start_time" in item else ""
        )

        return results

    except Exception as exc:
        print(f"LangSmith trace retrieval failed: {exc!r}")
        raise