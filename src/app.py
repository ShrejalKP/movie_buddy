"""Phase 7/9: Lightweight FastAPI server for Render free tier (512 MB RAM)."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from src.guardrails import ask_movie_buddy

ROOT = Path(__file__).resolve().parent.parent
UI_HTML_PATH = ROOT / "ui" / "index.html"

app = FastAPI(title="Movie Buddy")


class AskRequest(BaseModel):
    query: str


@app.get("/", response_class=HTMLResponse)
def serve_ui() -> HTMLResponse:
    html = UI_HTML_PATH.read_text(encoding="utf-8")
    return HTMLResponse(content=html)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/ask")
def ask(payload: AskRequest) -> dict:
    # FastEmbed ONNX and committed data/chroma load lazily on first request
    return ask_movie_buddy(payload.query)
