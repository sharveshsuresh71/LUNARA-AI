"""Central configuration. All secrets come from environment variables only."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("LUNARA_DATA_DIR", BASE_DIR / "data"))
FILES_DIR = DATA_DIR / "files"
DB_PATH = DATA_DIR / "lunara.sqlite3"


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    max_upload_mb: int = _int("LUNARA_MAX_UPLOAD_MB", 20)
    max_pages: int = _int("LUNARA_MAX_PAGES", 600)
    max_text_chars: int = _int("LUNARA_MAX_TEXT_CHARS", 1_500_000)
    chunk_chars: int = _int("LUNARA_CHUNK_CHARS", 900)
    chunk_overlap: int = _int("LUNARA_CHUNK_OVERLAP", 150)
    retrieval_top_k: int = _int("LUNARA_TOP_K", 5)
    # Max characters of document text sent to the model for summaries/quizzes.
    context_budget_chars: int = _int("LUNARA_CONTEXT_BUDGET", 48_000)
    llm_timeout_s: int = _int("LLM_TIMEOUT_SECONDS", 60)
    llm_max_retries: int = _int("LLM_MAX_RETRIES", 2)
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    llm_provider: str = os.getenv("LLM_PROVIDER", "auto").lower()  # auto | gemini | groq
    # Uploaded documents older than this many days are deleted automatically (0 = keep forever).
    retention_days: int = _int("LUNARA_RETENTION_DAYS", 30)


def get_settings() -> Settings:
    return Settings()


def ensure_dirs() -> None:
    FILES_DIR.mkdir(parents=True, exist_ok=True)
