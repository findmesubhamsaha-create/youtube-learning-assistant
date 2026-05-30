"""
OpenRouter API client with model cascade.

Model selection strategy
------------------------
Both generate_completion() and verify_connectivity() route through
_execute_with_cascade(), which tries models in this order:

    [primary_model, fallback_0, fallback_1, ...]

A retryable failure (timeout, connection error, 429, 5xx) advances to the next
model.  A non-retryable failure (auth error, 400, 403, bad request) raises
immediately — no point trying another model with the same broken key or prompt.
"""

import time
from types import TracebackType
from typing import Any, Literal, Self  # Literal kept for AIHealthResponse below

import httpx
import structlog
from pydantic import BaseModel

from app.config import Settings
from app.core.providers.base import ChatMessage, AIVerifyResult  # shared across all providers
from app.exceptions import (
    AIAuthError,
    AIClientError,
    AIRateLimitError,
    AIResponseParseError,
)

log = structlog.get_logger(__name__)

_CHAT_PATH = "/chat/completions"
_HTTP_REFERER = "https://github.com/youtube-learning-assistant"
_APP_TITLE = "YouTube Learning Assistant"

# Codes that indicate a transient infrastructure failure — try the next model.
# Auth and request errors are excluded: a different model won't fix a bad key or prompt.
_RETRYABLE_CODES: frozenset[str] = frozenset(
    {"AI_TIMEOUT", "AI_CONNECTION_ERROR", "AI_RATE_LIMIT", "AI_SERVER_ERROR"}
)


# ChatMessage and AIVerifyResult are imported from app.core.providers.base so that
# all providers and callers share a single definition.
# AIHealthResponse is kept local — its shape (primary_model, fallback_models) differs
# from the generic provider-level AIHealthResponse in base.py.
class AIHealthResponse(BaseModel):
    """Legacy OpenRouter-specific health shape. Superseded by base.AIHealthResponse."""

    status: Literal["configured"]
    primary_model: str
    fallback_models: list[str]
    environment: str


# ── Retry predicate ────────────────────────────────────────────────────────────


def _is_retryable(exc: AIClientError) -> bool:
    """Return True when the cascade should advance to the next model."""
    if isinstance(exc, AIAuthError):
        # Auth failures apply to every model on the same key — never retryable
        return False
    return exc.code in _RETRYABLE_CODES


# ── Client ─────────────────────────────────────────────────────────────────────


class OpenRouterClient:
    """Async httpx wrapper around the OpenRouter chat completions API.

    Usage::

        async with OpenRouterClient(settings) as client:
            result = await client.generate_completion(messages)
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._http = httpx.AsyncClient(
            base_url=settings.openrouter_base_url,
            headers={
                "Authorization": f"Bearer {settings.openrouter_api_key}",
                # OpenRouter requires these two headers to identify the calling app
                "HTTP-Referer": _HTTP_REFERER,
                "X-Title": _APP_TITLE,
            },
            timeout=httpx.Timeout(settings.request_timeout_seconds),
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    # ── Public API ─────────────────────────────────────────────────────────────

    async def verify_connectivity(self) -> AIVerifyResult:
        """Probe the cascade with a 1-token request; return the first model that responds."""
        t0 = time.monotonic()
        _, winning_model = await self._execute_with_cascade(
            messages=[ChatMessage(role="user", content="ping")],
            response_format=None,
            max_tokens=1,
            model_override=None,
        )
        latency_ms = round((time.monotonic() - t0) * 1000)
        return AIVerifyResult(status="healthy", model=winning_model, latency_ms=latency_ms)

    async def generate_completion(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        response_format: dict[str, str] | None = None,
    ) -> str:
        """Generate a chat completion using the model cascade.

        Args:
            messages: Conversation history / prompt.
            model: Override the primary model for this call.  Fallbacks still apply.
            response_format: Optional ``{"type": "json_object"}`` to request structured output.

        Returns:
            The ``content`` string from the first model choice.
        """
        content, _ = await self._execute_with_cascade(
            messages=messages,
            response_format=response_format,
            max_tokens=None,
            model_override=model,
        )
        return content

    # ── Cascade execution ──────────────────────────────────────────────────────

    def _model_sequence(self, override: str | None) -> list[str]:
        """Return [override-or-primary, *fallbacks].  Always at least one element."""
        primary = override or self._settings.openrouter_primary_model
        return [primary, *self._settings.openrouter_fallback_models]

    async def _execute_with_cascade(
        self,
        messages: list[ChatMessage],
        response_format: dict[str, str] | None,
        max_tokens: int | None,
        model_override: str | None,
    ) -> tuple[str, str]:
        """Iterate through the model sequence until one succeeds.

        Returns:
            ``(content, model_that_succeeded)``

        Raises:
            AIClientError: On non-retryable failure, or when all models are exhausted.
        """
        sequence = self._model_sequence(model_override)
        log.info(
            "ai_request_start",
            primary=sequence[0],
            fallback_count=len(sequence) - 1,
        )

        last_exc: AIClientError | None = None

        for i, model in enumerate(sequence):
            log.info("ai_model_selected", model=model, attempt=i)
            try:
                content = await self._post_single(model, messages, response_format, max_tokens)
                log.info("ai_request_success", model=model)
                return content, model
            except AIClientError as exc:
                if not _is_retryable(exc):
                    log.error("ai_request_failed", model=model, code=exc.code, retryable=False)
                    raise
                last_exc = exc
                if i < len(sequence) - 1:
                    log.warning(
                        "ai_fallback_triggered",
                        from_model=model,
                        code=exc.code,
                        next_model=sequence[i + 1],
                    )
                else:
                    log.error(
                        "ai_request_failed",
                        model=model,
                        code=exc.code,
                        retryable=True,
                        all_models_exhausted=True,
                    )

        raise last_exc or AIClientError(
            "All models in the cascade failed.", code="AI_ALL_MODELS_FAILED"
        )

    # ── HTTP layer ─────────────────────────────────────────────────────────────

    async def _post_single(
        self,
        model: str,
        messages: list[ChatMessage],
        response_format: dict[str, str] | None,
        max_tokens: int | None,
    ) -> str:
        # dict[str, Any]: values span str, list[dict], dict, int — no tighter common type
        payload: dict[str, Any] = {
            "model": model,
            "messages": [m.model_dump() for m in messages],
        }
        if response_format is not None:
            payload["response_format"] = response_format
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        return await self._post(payload)

    async def _post(self, payload: dict[str, Any]) -> str:
        log.debug("openrouter_http_request", model=payload.get("model"))

        try:
            response = await self._http.post(_CHAT_PATH, json=payload)
        except httpx.TimeoutException as exc:
            log.error("openrouter_timeout", model=payload.get("model"))
            raise AIClientError(
                "Request to OpenRouter timed out.",
                code="AI_TIMEOUT",
                detail=str(exc),
            ) from exc
        except httpx.RequestError as exc:
            log.error("openrouter_connection_error", model=payload.get("model"))
            raise AIClientError(
                "Failed to connect to OpenRouter.",
                code="AI_CONNECTION_ERROR",
                detail=str(exc),
            ) from exc

        return self._parse_response(response)

    @staticmethod
    def _parse_response(response: httpx.Response) -> str:
        status = response.status_code

        if status == 401:
            raise AIAuthError(
                "OpenRouter API key is invalid or revoked.",
                code="AI_AUTH_ERROR",
            )
        if status == 403:
            # 403 uses AIAuthError because the same key will fail on every model
            raise AIAuthError(
                "Access to this model or endpoint is forbidden.",
                code="AI_FORBIDDEN",
            )
        if status == 429:
            raise AIRateLimitError(
                "OpenRouter rate limit exceeded.",
                code="AI_RATE_LIMIT",
            )
        if status in (500, 502, 503, 504):
            raise AIClientError(
                f"OpenRouter server error (HTTP {status}).",
                code="AI_SERVER_ERROR",
                detail=response.text[:200],
            )
        if status >= 400:
            # 400, 402, other 4xx — bad request or payment required; not retryable
            raise AIClientError(
                f"OpenRouter returned HTTP {status}.",
                code="AI_REQUEST_ERROR",
                detail=response.text[:200],
            )

        # Any: httpx.Response.json() is typed Any; structure verified by key access below
        try:
            data: Any = response.json()
        except ValueError as exc:
            raise AIResponseParseError(
                "OpenRouter response body is not valid JSON.",
                code="AI_RESPONSE_PARSE_ERROR",
                detail=str(exc),
            ) from exc

        # OpenRouter wraps provider-level failures in a 200 response with an error body
        if "error" in data:
            err = data["error"]
            err_code = int(err.get("code", 0))
            err_msg = str(err.get("message", "Unknown provider error"))
            if err_code in (429, 503):
                raise AIRateLimitError(
                    f"Provider error: {err_msg}",
                    code="AI_RATE_LIMIT",
                )
            raise AIClientError(
                f"Provider error: {err_msg}",
                code="AI_SERVER_ERROR",
                detail=str(err_code),
            )

        try:
            content: str = data["choices"][0]["message"]["content"]
            return content
        except (KeyError, IndexError) as exc:
            raise AIResponseParseError(
                "Could not parse OpenRouter response.",
                code="AI_RESPONSE_PARSE_ERROR",
                detail=str(exc),
            ) from exc
