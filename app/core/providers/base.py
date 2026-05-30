"""
Provider abstraction layer.

All AI services depend only on AIProvider — never on a specific vendor SDK.
Concrete providers (GeminiProvider, OpenRouterProvider) live in their own
modules and are selected at startup via the factory.
"""

from abc import ABC, abstractmethod
from types import TracebackType
from typing import Literal, Self

from pydantic import BaseModel


# ── Shared domain models ───────────────────────────────────────────────────────


class ChatMessage(BaseModel):
    """A single turn in a conversation prompt."""

    role: Literal["system", "user", "assistant"]
    content: str


class AIHealthResponse(BaseModel):
    """Returned by GET /api/v1/ai/health — no API call made."""

    status: Literal["configured"]
    provider: str
    model: str
    environment: str


class AIVerifyResult(BaseModel):
    """Returned by GET /api/v1/ai/verify — real API call confirms connectivity."""

    status: Literal["healthy"]
    provider: str
    model: str
    latency_ms: int


# ── Abstract provider interface ────────────────────────────────────────────────


class AIProvider(ABC):
    """Vendor-agnostic interface for all AI operations.

    All services must type-annotate against AIProvider, never against a concrete
    implementation.  This keeps the service layer decoupled from the vendor.

    Lifecycle::

        async with create_provider(settings) as provider:
            result = await provider.generate_completion(messages)
    """

    # ── Abstract API ───────────────────────────────────────────────────────────

    @abstractmethod
    async def health_check(self) -> AIHealthResponse:
        """Return configuration metadata without making an API call."""

    @abstractmethod
    async def verify(self) -> AIVerifyResult:
        """Make a minimal real API call to confirm the provider is reachable."""

    @abstractmethod
    async def generate_completion(
        self,
        messages: list[ChatMessage],
        *,
        response_format: dict[str, str] | None = None,
    ) -> str:
        """Generate a completion from the given messages.

        Args:
            messages: Ordered conversation turns (system, user, assistant …).
            response_format: Optional ``{"type": "json_object"}`` for structured output.

        Returns:
            The assistant reply as a plain string.
        """

    # ── Lifecycle (default no-op; override if cleanup is needed) ──────────────

    async def aclose(self) -> None:
        """Release any held resources (connections, SDK clients, etc.)."""

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.aclose()
