"""Application configuration loaded from environment variables / .env."""

from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    gemini_embedding_model: str
    database_url: str
    chroma_persist_dir: Path
    docs_dir: Path
    tts_voice: str
    monday_api_key: str
    monday_board_id: str
    app_port: int
    log_level: str


def _resolve_path(raw: str, default_rel: str) -> Path:
    value = raw.strip() if raw else default_rel
    p = Path(value)
    return p if p.is_absolute() else (ROOT_DIR / p).resolve()


def get_settings() -> Settings:
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        gemini_embedding_model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip(),
        database_url=os.getenv(
            "DATABASE_URL", "postgresql://helpdesk:helpdesk@localhost:5432/helpdesk"
        ).strip(),
        chroma_persist_dir=_resolve_path(os.getenv("CHROMA_PERSIST_DIR", ""), "data/chroma"),
        docs_dir=_resolve_path(os.getenv("DOCS_DIR", ""), "docs"),
        tts_voice=os.getenv("TTS_VOICE", "en-US-AriaNeural").strip(),
        monday_api_key=os.getenv("MONDAY_API_KEY", "").strip(),
        monday_board_id=os.getenv("MONDAY_BOARD_ID", "").strip(),
        app_port=int(os.getenv("APP_PORT", "8000")),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip(),
    )
