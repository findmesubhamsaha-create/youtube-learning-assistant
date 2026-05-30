"""
OpenRouterProvider — implements AIProvider by delegating to OpenRouterClient.

The full OpenRouter cascade logic (model sequence, retry predicate, httpx transport)
lives in app.core.ai_client.  This provider is a thin adapter that exposes it through
the standard AIProvider interface.
"""

import structlog

from app.config import Settings
from app.core.ai_client import OpenRouterClient
from app.core.providers.base import AIHealthResponse, AIProvider, AIVerifyResult, ChatMessage

log = structlog.get_logger(__name__)


class OpenRouterProvider(AIProvider):
    """AI provider backed by OpenRouter with multi-model cascade fallback."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = OpenRouterClient(settings)

    async def aclose(self) -> None:
        await self._client.aclose()

    # ── AIProvider interface ───────────────────────────────────────────────────

    async def health_check(self) -> AIHealthResponse:
        return AIHealthResponse(
            status="configured",
            provider="openrouter",
            model=self._settings.openrouter_primary_model,
            environment=self._settings.app_env,
        )

    async def verify(self) -> AIVerifyResult:
        log.info(
            "ai_request_start",
            provider="openrouter",
            primary_model=self._settings.openrouter_primary_model,
        )
        result = await self._client.verify_connectivity()
        log.info("ai_request_success", provider="openrouter", model=result.model)
        return AIVerifyResult(
            status="healthy",
            provider="openrouter",
            model=result.model,
            latency_ms=result.latency_ms,
        )

    async def generate_completion(
        self,
        messages: list[ChatMessage],
        *,
        response_format: dict[str, str] | None = None,
    ) -> str:
        log.info(
            "ai_request_start",
            provider="openrouter",
            primary_model=self._settings.openrouter_primary_model,
            message_count=len(messages),
        )
        result = await self._client.generate_completion(
            messages,
            response_format=response_format,
        )
        log.info("ai_request_success", provider="openrouter")
        return result
