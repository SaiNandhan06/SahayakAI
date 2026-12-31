"""All settings. Override any of them with environment variables or backend/.env."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
load_dotenv(BACKEND_DIR / ".env")


def _flag(name: str, default: bool) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


def _csv(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    # LLM: any OpenAI-compatible server. An empty key means demo mode.
    llm_api_key: str = field(
        default_factory=lambda: (os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY") or "").strip(),
        repr=False,  # keeps the key out of logs and tracebacks
    )
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
    llm_model: str = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
    llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))
    llm_timeout_s: float = float(os.getenv("LLM_TIMEOUT_S", "45"))
    llm_max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "2048"))
    agent_max_steps: int = int(os.getenv("AGENT_MAX_STEPS", "5"))

    # Retrieval
    embeddings_enabled: bool = _flag("EMBEDDINGS_ENABLED", True)
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    embedding_cache: str = os.getenv("EMBEDDING_CACHE", str(BACKEND_DIR / ".cache" / "fastembed"))
    retriever_k: int = int(os.getenv("RETRIEVER_K", "4"))

    # Storage
    db_path: str = os.getenv("DB_PATH", str(BACKEND_DIR / "data" / "sahayak.db"))
    session_ttl_days: int = int(os.getenv("SESSION_TTL_DAYS", "30"))

    # HTTP
    cors_origins: list[str] = field(
        default_factory=lambda: _csv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    )
    frame_ancestors: str = os.getenv("FRAME_ANCESTORS", "'self'")
    trust_proxy: bool = _flag("TRUST_PROXY", False)
    enable_docs: bool = _flag("ENABLE_DOCS", False)
    max_body_bytes: int = int(os.getenv("MAX_BODY_BYTES", "65536"))
    chat_per_minute: int = int(os.getenv("CHAT_PER_MINUTE", "15"))
    api_per_minute: int = int(os.getenv("API_PER_MINUTE", "180"))
    sessions_per_hour: int = int(os.getenv("SESSIONS_PER_HOUR", "30"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO").upper()

    dist_dir: Path = ROOT_DIR / "Frontend" / "dist"

    @property
    def demo_mode(self) -> bool:
        return not self.llm_api_key


settings = Settings()
