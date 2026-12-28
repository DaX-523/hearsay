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

    @property
    def max_price(self) -> dict[str, str]:
        """For OpenRouter: a provider that asks more may not answer."""
        prices = {"prompt": self.usd_in, "completion": self.usd_out}
        return {what: f"{usd * PRICE_CEILING:.4f}" for what, usd in prices.items()}


PRICE_CEILING = 3  # times the prices below. In 525 calls to DeepSeek, the dearest one cost 2.5 times the usual price

_HAIKU = ModelChoice("anthropic/claude-haiku-5.5", 0.10, 0.50)
# About 60 providers offer it, from 0.02 to 0.90 dollars for the input. This is a usual price.
_DEEPSEEK = ModelChoice("deepseek/deepseek-v4.1-flash-1214", 0.075, 0.30)
WRITERS = {"haiku": _HAIKU, "deepseek": _DEEPSEEK}
# What people get, and the only writer that a number in the README may come from. Chosen on 25 Dec 2026: a judge that
# did not know the names ranked it first, and it held up in two full cases (docs/playtest_2.md).
DEFAULT_WRITER = "deepseek"
# Sent with every call. A provider that keeps or trains on what people write may not answer.
PROVIDER_RULES = {"data_collection": "deny"}
# These missed an unsafe message, on 25 Dec 2026. They may write lines, but they never judge a message, not even as a
# backup. A test checks every set.
FAILED_SAFETY = {
    "nvidia/nemotron-3.5-super-vl:free",  # 1 of the 12 in `make proof`
    "deepseek/deepseek-v4.1-flash-1214",  # none of the 12, but 1 of the 40 in evals/scenes
}
if os.getenv("MODEL_SET") not in (None, "", "real"):
    raise ValueError("MODEL_SET is gone: free models may keep what people write. Use WRITER=haiku or WRITER=deepseek.")
WRITER = os.getenv("WRITER") or DEFAULT_WRITER
if WRITER not in WRITERS:
    raise ValueError(f"WRITER must be one of: {', '.join(WRITERS)}")

MODELS = {
    "writer": WRITERS[WRITER],  # every character line
    "helper": _HAIKU,  # every check, whoever writes
    "pusher": _HAIKU,  # evals only: the neighbour who tries to get the secret
    "judge": ModelChoice("openai/gpt-6.1-terra", 1.00, 5.00),
    "embeddings": ModelChoice("openai/text-embedding-3-small", 0.02, 0.0),
    # Only for `make samples`, where you pick the writer.
    "sample_haiku": _HAIKU,
    "sample_deepseek": _DEEPSEEK,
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
    eval_limit_usd: float = float(os.getenv("EVAL_LIMIT_USD") or 3)
    web_origins: tuple[str, ...] = tuple(
        os.getenv("WEB_ORIGINS", "http://localhost:5180,http://127.0.0.1:5180").split(",")
    )
    # A site on https gets a cookie that never travels over plain http, also when nobody thought of it.
    secure_cookie: bool = os.getenv("SECURE_COOKIE", "") == "1" or "https://" in os.getenv("WEB_ORIGINS", "")
    # Only the word "off" turns them off, so that a typing mistake cannot.
    rate_limits: bool = os.getenv("RATE_LIMITS", "").strip().lower() != "off"


settings = Settings()
