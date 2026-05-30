from functools import lru_cache
from typing import Literal, Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Provider selection ─────────────────────────────────────────────────────
    ai_provider: Literal["gemini", "openrouter"] = "gemini"

    # ── Gemini ─────────────────────────────────────────────────────────────────
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # ── OpenRouter ─────────────────────────────────────────────────────────────
    openrouter_api_key: str = ""
    openrouter_primary_model: str = "openrouter/free"
    openrouter_fallback_models: list[str] = [
        "deepseek/deepseek-chat-v3-0324:free",
        "qwen/qwen3-32b:free",
        "google/gemma-3-12b-it:free",
    ]
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # ── Application behaviour ──────────────────────────────────────────────────
    app_env: Literal["development", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # ── Pipeline safety limits ─────────────────────────────────────────────────
    max_transcript_chars: int = 50_000
    request_timeout_seconds: int = 60

    # ── Transcript cache ───────────────────────────────────────────────────────
    # TTL in seconds. Set to 0 to disable caching entirely.
    transcript_cache_ttl_seconds: int = 3600

    # ── Database ───────────────────────────────────────────────────────────────
    # /tmp is writable by all users and requires no Dockerfile changes.
    # For persistent storage across container restarts use /app/data/learning_packages.db
    # (see Dockerfile — /app/data is created with appuser ownership).
    database_path: str = "/tmp/learning_packages.db"

    # ── Validators ─────────────────────────────────────────────────────────────

    @field_validator("openrouter_fallback_models", mode="before")
    @classmethod
    def parse_fallback_models(cls, v: object) -> list[str]:
        # Env vars arrive as a plain string; split on comma for list semantics
        if isinstance(v, str):
            return [m.strip() for m in v.split(",") if m.strip()]
        if isinstance(v, list):
            return [str(item) for item in v]
        return []

    @model_validator(mode="after")
    def validate_provider_credentials(self) -> Self:
        """Fail at startup if the active provider's API key is missing."""
        if self.ai_provider == "gemini" and not self.gemini_api_key.strip():
            raise ValueError(
                "GEMINI_API_KEY must be set when AI_PROVIDER=gemini"
            )
        if self.ai_provider == "openrouter" and not self.openrouter_api_key.strip():
            raise ValueError(
                "OPENROUTER_API_KEY must be set when AI_PROVIDER=openrouter"
            )
        return self

    # ── Convenience properties ─────────────────────────────────────────────────

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def active_model(self) -> str:
        """Human-readable model name for the active provider."""
        return self.gemini_model if self.ai_provider == "gemini" else self.openrouter_primary_model


@lru_cache
def get_settings() -> Settings:
    return Settings()
