"""Phase 7: Lightweight FastAPI server connecting ui/index.html to Phase 6."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from src.embeddings import get_collection, get_embedder
from src.guardrails import ask_movie_buddy

ROOT = Path(__file__).resolve().parent.parent
UI_HTML_PATH = ROOT / "ui" / "index.html"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Warm up FastEmbed ONNX model and ChromaDB collection on startup
    get_embedder()
    get_collection()
    yield


app = FastAPI(title="Movie Buddy", lifespan=lifespan)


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
    return ask_movie_buddy(payload.query)
