"""
Custom exception hierarchy for the YouTube Learning Assistant.

All domain errors inherit from AppError, which carries a machine-readable `code`
alongside the human-readable `message`. Exception handlers in main.py convert
each subclass to the appropriate HTTP status.
"""


class AppError(Exception):
    def __init__(self, message: str, code: str, detail: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.detail = detail


# ── Configuration ──────────────────────────────────────────────────────────────


class ConfigurationError(AppError):
    """Raised at startup when required environment variables are absent or invalid."""


# ── Transcript ─────────────────────────────────────────────────────────────────


class TranscriptError(AppError):
    """Base for all youtube-transcript-api failures."""


class TranscriptNotAvailable(TranscriptError):
    """The video exists but has no transcript track."""


class TranscriptDisabled(TranscriptError):
    """The video owner has disabled transcript access."""


class VideoNotFound(TranscriptError):
    """The URL does not resolve to a valid YouTube video."""


class InvalidYouTubeUrl(TranscriptError):
    """The string cannot be parsed as a YouTube URL or raw video ID."""


# ── AI Client ──────────────────────────────────────────────────────────────────


class AIClientError(AppError):
    """Base for all OpenRouter API failures."""


class AIRateLimitError(AIClientError):
    """OpenRouter returned HTTP 429; eligible for exponential-backoff retry."""


class AIAuthError(AIClientError):
    """OpenRouter returned HTTP 401; OPENROUTER_API_KEY is invalid or revoked."""


class AIResponseParseError(AIClientError):
    """Response received but could not be parsed into the expected JSON structure."""


# ── Pipeline ───────────────────────────────────────────────────────────────────


class PipelineError(AppError):
    """Orchestration-level failure that is not attributable to a single service."""
