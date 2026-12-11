import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent import run_agent
from monitoring import get_recent_runs, get_run_trace

DEFAULT_ALLOWED_ORIGINS = (
    "http://localhost:5173,"
    "http://127.0.0.1:5173,"
    "http://localhost:5174,"
    "http://127.0.0.1:5174"
)


def get_allowed_origins() -> list[str]:
    """Return normalized CORS origins from ALLOWED_ORIGINS or local defaults."""
    raw = os.getenv("ALLOWED_ORIGINS", DEFAULT_ALLOWED_ORIGINS)
    origins = [
        origin.strip().rstrip("/")
        for origin in raw.split(",")
        if origin.strip()
    ]
    return origins or DEFAULT_ALLOWED_ORIGINS.split(",")


app = FastAPI(title="My_Agent API")

# Allow requests from the React app (local dev or configured Render origin)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    answer: str


@app.get("/health")
def health_check():
    return {"status": "ok", "agent": "My_Agent"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        answer = run_agent(request.question)
        return ChatResponse(answer=answer)
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Agent execution failed. Check the backend terminal.",
        )

@app.get("/monitoring/runs")
def monitoring_runs(limit: int = 20):
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100.",
        )

    try:
        runs = get_recent_runs(limit=limit)
        return {
            "project": "My_Agent",
            "count": len(runs),
            "runs": runs,
        }
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve runs from LangSmith. Check the backend terminal.",
        )

    
@app.get("/monitoring/runs/{run_id}/trace")
def monitoring_trace(run_id: str):
    try:
        runs = get_run_trace(run_id)

        return {
            "trace_id": run_id,
            "count": len(runs),
            "runs": runs,
        }

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve the LangSmith trace.",
        )
