"""FastAPI server exposing the HR/IT Helpdesk Agent (text chat + voice STT/TTS + UI)."""

from __future__ import annotations

import base64
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.agent import HelpdeskAgent
from app.config import ROOT_DIR, get_settings
from app.mcp_client import call_mcp_tool
from app.voice import synthesize_speech, transcribe_audio

settings = get_settings()
agent = HelpdeskAgent(settings=settings)
STATIC_DIR = ROOT_DIR / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        if settings.gemini_api_key:
            await agent.ensure_initialized()
    except Exception as exc:
        # Don't block startup so /api/health explains clearly what's missing
        print(f"[startup warning] {exc}")
    yield


app = FastAPI(
    title="HR/IT Helpdesk Agent",
    description="LangGraph agent with ChromaDB RAG, Postgres MCP, Guardrails, and Voice (Gemini STT + edge-tts).",
    version="1.0.0",
    lifespan=lifespan,
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


@app.get("/")
async def index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return JSONResponse({"status": "ok", "message": "UI missing; use /docs"})
    return FileResponse(index_file)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "gemini_configured": bool(settings.gemini_api_key),
        "gemini_model": settings.gemini_model,
        "embedding_model": settings.gemini_embedding_model,
        "tts_voice": settings.tts_voice,
        "chroma_chunks": agent.rag.collection.count(),
        "mcp_tools_loaded": sorted(agent._mcp_tool_names),
    }


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    if not settings.gemini_api_key:
        raise HTTPException(status_code=503, detail="GEMINI_API_KEY is missing in .env")
    try:
        return await agent.ask(req.message, channel="text")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/voice")
async def voice(audio: UploadFile = File(...)) -> dict[str, Any]:
    """Full voice loop: Audio -> STT (Gemini) -> Shared Guardrails + LangGraph Agent -> PII Redaction -> TTS (edge-tts)."""
    if not settings.gemini_api_key:
        raise HTTPException(status_code=503, detail="GEMINI_API_KEY is missing in .env")

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload.")

    mime_type = audio.content_type or "audio/webm"
    try:
        transcript = transcribe_audio(audio_bytes, mime_type=mime_type, settings=settings)
        # Same guardrails + agent pipeline runs on spoken transcript!
        result = await agent.ask(transcript, channel="voice")
        mp3_bytes = await synthesize_speech(result["answer"], settings=settings)
        audio_b64 = base64.b64encode(mp3_bytes).decode("ascii") if mp3_bytes else ""
        return {
            **result,
            "transcript": transcript,
            "audio_base64": audio_b64,
            "audio_mime": "audio/mpeg",
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/tickets/{employee_id}")
async def tickets_for_employee(employee_id: str) -> dict[str, Any]:
    import json

    raw = await call_mcp_tool("get_employee_tickets", {"employee_id": employee_id})
    return json.loads(raw)
