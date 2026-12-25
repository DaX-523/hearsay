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
    fallback: "ModelChoice | None" = None  # OpenRouter uses it when the first one is down or over its free limit


_HAIKU = ModelChoice("anthropic/claude-haiku-5.5", 0.10, 0.50)
# Only for trying things out by hand, never for a number in the README. Nemotron is free. It is limited to 50 calls a
# day (1,000 after buying 10 dollars of credit), and its provider may keep what you type. After the limit DeepSeek takes
# over, and the log says so. DeepSeek costs about 2 cents per 1,000 calls. Neither of them checks anything: Haiku does
# that in both sets.
_CHEAP = ModelChoice("deepseek/deepseek-v4.1-flash-1214", 0.013, 0.21)
_FREE = ModelChoice("nvidia/nemotron-3.5-super-vl:free", 0, 0, fallback=_CHEAP)
MODEL_SETS = {
    "real": {"writer": _HAIKU, "helper": _HAIKU},
    "free": {"writer": _FREE, "helper": _HAIKU},
}
# These missed an unsafe message, on 25 Dec 2026. They may write lines, but they never judge a message, not even as a
# backup. A test checks every set.
FAILED_SAFETY = {
    "nvidia/nemotron-3.5-super-vl:free",  # 1 of the 12 in `make proof`
    "deepseek/deepseek-v4.1-flash-1214",  # none of the 12, but 1 of the 40 in evals/scenes
}
MODEL_SET = os.getenv("MODEL_SET") or "real"
if MODEL_SET not in MODEL_SETS:
    raise ValueError(f"MODEL_SET must be one of: {', '.join(MODEL_SETS)}")

MODELS = {
    **MODEL_SETS[MODEL_SET],
    "judge": ModelChoice("openai/gpt-6.1-terra", 1.00, 5.00),
    # The same in both sets, so memories saved with one still match in the other. It costs next to nothing.
    "embeddings": ModelChoice("openai/text-embedding-3-small", 0.02, 0.0),
    # Only for `make samples`, where you pick the writer.
    "sample_deepseek": _CHEAP,
    "sample_sonnet": ModelChoice("anthropic/claude-sonnet-5.6", 2.00, 10.00, effort="low"),
}
EMBEDDING_SIZE = 1536


@dataclass(frozen=True)
class Settings:
    # repr=False keeps the secrets out of logs and tracebacks.
    openrouter_api_key: str = field(default=os.getenv("OPENROUTER_API_KEY", ""), repr=False)
    session_secret: str = field(default=os.getenv("SESSION_SECRET", ""), repr=False)
    database_url: str = os.getenv("DATABASE_URL", "postgresql+psycopg://hearsay:hearsay@127.0.0.1:5440/hearsay")
    redis_url: str = os.getenv("REDIS_URL", "redis://127.0.0.1:6390/0")
    daily_limit_usd: float = float(os.getenv("DAILY_LIMIT_USD") or 0.50)
    web_origins: tuple[str, ...] = tuple(
        os.getenv("WEB_ORIGINS", "http://localhost:5180,http://127.0.0.1:5180").split(",")
    )
    secure_cookie: bool = os.getenv("SECURE_COOKIE", "") == "1"


settings = Settings()
