"""Central, validated application configuration.

Every module reads settings from here instead of calling os.getenv directly, so a
missing or invalid value fails at boot with one clear message instead of surfacing
later as a confusing runtime error (or, worse, a silently weakened security check).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc


def _list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Provider registry. Adding a provider = add it here + a builder in llm/factory.py
# (and processing/embedder.py for embeddings).
LLM_PROVIDERS = {"groq", "bedrock"}
EMBED_PROVIDERS = {"huggingface", "bedrock", "keyword"}
DEFAULT_LLM_MODELS = {"groq": "openai/gpt-oss-120b"}  # Bedrock model ids are region/account specific
DEFAULT_EMBED_MODELS = {
    "keyword": "fts5",
    "huggingface": "sentence-transformers/all-MiniLM-L6-v2",
    "bedrock": "amazon.titan-embed-text-v2:0",
}


@dataclass(frozen=True)
class Settings:
    app_env: str
    app_version: str

    llm_provider: str
    llm_model: str
    llm_fallback_provider: str
    llm_fallback_model: str
    embed_provider: str
    embed_model: str

    groq_api_key: str
    aws_region: str

    supabase_url: str
    supabase_jwt_secret: str
    jwt_audience: str

    redis_url: str
    eager_tasks: bool

    database_path: str
    upload_dir: str
    vector_store_dir: str
    max_upload_mb: int
    legacy_upload_bytes: int | None = None
    debug: bool = False

    cors_origins: list[str] = field(default_factory=list)

    rate_limit_storage_uri: str = "memory://"
    rate_limit_chat: str = "30/minute"
    rate_limit_generate: str = "20/hour"
    rate_limit_upload: str = "20/hour"
    rate_limit_default: str = "300/minute"

    trusted_proxy_hops: int = 0
    youtube_proxy_url: str = ""
    sentry_dsn: str = ""
    log_level: str = "INFO"
    log_json: bool = False

    # Generation budgets (characters of source text sent to the LLM)
    generation_context_chars: int = 12000
    graph_max_llm_calls: int = 6

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def max_upload_bytes(self) -> int:
        return self.legacy_upload_bytes if self.legacy_upload_bytes is not None else self.max_upload_mb * 1024 * 1024

    def validate(self) -> None:
        problems: list[str] = []
        providers = {self.llm_provider}
        if self.llm_fallback_model:
            providers.add(self.llm_fallback_provider)
        for provider in providers:
            if provider not in LLM_PROVIDERS:
                problems.append(f"Unknown LLM provider {provider!r} (choose from {sorted(LLM_PROVIDERS)})")
        if self.embed_provider not in EMBED_PROVIDERS:
            problems.append(f"Unknown EMBED_PROVIDER {self.embed_provider!r} (choose from {sorted(EMBED_PROVIDERS)})")
        if self.embed_provider == "keyword" and self.embed_model != "fts5":
            problems.append("Unset EMBED_MODEL when using keyword search")
        if not self.llm_model:
            problems.append(f"LLM_MODEL is required for provider {self.llm_provider!r}")
        if "groq" in providers and not self.groq_api_key:
            problems.append("GROQ_API_KEY is required when a Groq model is configured")
        if ("bedrock" in providers or self.embed_provider == "bedrock") and not self.aws_region:
            problems.append(
                "AWS_REGION is required for Bedrock. Credentials come from the standard AWS chain "
                "(IAM role in production; AWS_PROFILE or AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY locally)"
            )
        if not self.supabase_jwt_secret and not self.supabase_url:
            problems.append(
                "Set SUPABASE_JWT_SECRET (HS256 projects) and/or SUPABASE_URL (JWKS / asymmetric keys) "
                "so the API can verify user tokens"
            )
        if self.app_env not in {"development", "test", "production"}:
            problems.append("APP_ENV must be development, test or production")
        if self.is_production:
            if self.supabase_jwt_secret and len(self.supabase_jwt_secret.encode()) < 32:
                problems.append("SUPABASE_JWT_SECRET must contain at least 32 bytes or be blank for JWKS")
            if self.supabase_url and not self.supabase_url.startswith("https://"):
                problems.append("SUPABASE_URL must use HTTPS in production")
            if self.groq_api_key == "your-groq-api-key":
                problems.append("Replace the sample GROQ_API_KEY")
            if any("*" in origin for origin in self.cors_origins):
                problems.append("CORS_ORIGINS must list exact origins")
            if self.eager_tasks:
                problems.append("EAGER_TASKS must be false in production (tasks must run on the Celery worker)")
            if not self.cors_origins:
                problems.append("CORS_ORIGINS is required in production (comma-separated list of allowed origins)")
            if not self.rate_limit_storage_uri.startswith(("redis://", "rediss://")):
                problems.append("RATE_LIMIT_STORAGE_URI must point at Redis in production (memory:// is per-process)")
        if self.max_upload_bytes <= 0:
            problems.append("MAX_UPLOAD_MB must be positive")
        if problems:
            raise ConfigError("Invalid configuration:\n  - " + "\n  - ".join(problems))


def _load() -> Settings:
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    llm_provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    embed_provider = os.getenv("EMBED_PROVIDER", "huggingface").strip().lower()
    default_origins = (
        []
        if app_env == "production"
        else ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174", "http://127.0.0.1:5174"]
    )
    return Settings(
        app_env=app_env,
        app_version=os.getenv("APP_VERSION", "dev"),
        llm_provider=llm_provider,
        llm_model=os.getenv("LLM_MODEL") or DEFAULT_LLM_MODELS.get(llm_provider, ""),
        llm_fallback_provider=os.getenv("LLM_FALLBACK_PROVIDER", llm_provider).strip().lower(),
        llm_fallback_model=os.getenv("LLM_FALLBACK_MODEL", ""),
        embed_provider=embed_provider,
        embed_model=os.getenv("EMBED_MODEL") or DEFAULT_EMBED_MODELS.get(embed_provider, ""),
        groq_api_key=os.getenv("GROQ_API_KEY", ""),
        aws_region=os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION", ""),
        supabase_url=os.getenv("SUPABASE_URL", "").rstrip("/"),
        supabase_jwt_secret=os.getenv("SUPABASE_JWT_SECRET", ""),
        jwt_audience=os.getenv("JWT_AUDIENCE", "authenticated"),
        redis_url=redis_url,
        eager_tasks=_bool("EAGER_TASKS", default=app_env != "production"),
        database_path=os.getenv("DATABASE_PATH", os.path.join(BASE_DIR, "shadowbyte.db")),
        upload_dir=os.getenv("UPLOAD_DIR", os.path.join(BASE_DIR, "uploads")),
        vector_store_dir=os.getenv("VECTOR_STORE_DIR", os.path.join(BASE_DIR, "vector_store")),
        max_upload_mb=_int("MAX_UPLOAD_MB", 50),
        legacy_upload_bytes=_int("MAX_UPLOAD_SIZE", 0)
        if not os.getenv("MAX_UPLOAD_MB") and os.getenv("MAX_UPLOAD_SIZE")
        else None,
        debug=app_env == "development" and _bool("DEBUG", False),
        cors_origins=_list("CORS_ORIGINS", _list("ALLOWED_ORIGINS", default_origins)),
        rate_limit_storage_uri=os.getenv(
            "RATE_LIMIT_STORAGE_URI", redis_url if app_env == "production" else "memory://"
        ),
        rate_limit_chat=os.getenv("RATE_LIMIT_CHAT", "30/minute"),
        rate_limit_generate=os.getenv("RATE_LIMIT_GENERATE", "20/hour"),
        rate_limit_upload=os.getenv("RATE_LIMIT_UPLOAD", "20/hour"),
        rate_limit_default=os.getenv("RATE_LIMIT_DEFAULT", "300/minute"),
        trusted_proxy_hops=_int("TRUSTED_PROXY_HOPS", 1 if app_env == "production" else 0),
        youtube_proxy_url=os.getenv("YOUTUBE_PROXY_URL", ""),
        sentry_dsn=os.getenv("SENTRY_DSN", ""),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        log_json=_bool("LOG_JSON", default=app_env == "production"),
        generation_context_chars=_int("GENERATION_CONTEXT_CHARS", 12000),
        graph_max_llm_calls=_int("GRAPH_MAX_LLM_CALLS", 6),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return _load()


def reset_settings_cache() -> None:
    """Test helper: re-read the environment on next get_settings() call."""
    get_settings.cache_clear()
