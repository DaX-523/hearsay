"""Settings and model ids. Every model id in the project is in this file."""

import os
from dataclasses import dataclass, field
from pathlib import Path


def _load_env_file(path: Path) -> None:
    """Read KEY=value lines. Real environment variables win over the file."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_env_file(Path(__file__).resolve().parents[2] / ".env")


@dataclass(frozen=True)
class ModelChoice:
    id: str
    usd_in: float  # per million tokens, used only when a response reports no cost
    usd_out: float
    effort: str = "none"  # reasoning effort. Sonnet 5.6 cannot go below "low"


MODELS = {
    "writer": ModelChoice("anthropic/claude-haiku-5.5", 0.10, 0.50),
    "helper": ModelChoice("anthropic/claude-haiku-5.5", 0.10, 0.50),
    "judge": ModelChoice("openai/gpt-6.1-terra", 1.00, 5.00),
    "embeddings": ModelChoice("openai/text-embedding-3-small", 0.02, 0.0),
    # Only for `make samples`, where you pick the writer.
    "writer_candidate": ModelChoice("anthropic/claude-sonnet-5.6", 2.00, 10.00, effort="low"),
}
EMBEDDING_SIZE = 1536


@dataclass(frozen=True)
class Settings:
    # repr=False keeps the secrets out of logs and tracebacks.
    openrouter_api_key: str = field(default=os.getenv("OPENROUTER_API_KEY", ""), repr=False)
    session_secret: str = field(default=os.getenv("SESSION_SECRET", ""), repr=False)
    database_url: str = os.getenv("DATABASE_URL", "postgresql+psycopg://hearsay:hearsay@127.0.0.1:5440/hearsay")
    redis_url: str = os.getenv("REDIS_URL", "redis://127.0.0.1:6390/0")
    daily_limit_usd: float = float(os.getenv("DAILY_LIMIT_USD") or 2)
    web_origins: tuple[str, ...] = tuple(
        os.getenv("WEB_ORIGINS", "http://localhost:5180,http://127.0.0.1:5180").split(",")
    )
    secure_cookie: bool = os.getenv("SECURE_COOKIE", "") == "1"


settings = Settings()
