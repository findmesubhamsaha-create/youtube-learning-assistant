"""
GeminiProvider — implements AIProvider using the Google Gemini API.

Uses the google-genai SDK (>=1.0) with async support via client.aio.

Response parsing notes
----------------------
gemini-2.5-flash is a thinking model.  Its response contains two part types:

  Part(text="...", thought=True)   — internal reasoning; filtered by response.text
  Part(text="...", thought=False)  — visible output; returned by response.text

With max_output_tokens=1 the thinking process may consume the entire token budget,
leaving no non-thought parts.  response.text then returns None even though the HTTP
call succeeded.  _extract_text() handles this with a multi-pass fallback:

  1. SDK convenience property (response.text) — filters thought parts automatically
  2. Manual non-thought part scan — same filter, explicit iteration
  3. Any text part at all      — last resort; proves model connectivity
"""

import time
from typing import Any, Never

import structlog
from google import genai
from google.genai import types

from app.config import Settings
from app.core.providers.base import AIHealthResponse, AIProvider, AIVerifyResult, ChatMessage
from app.exceptions import (
    AIAuthError,
    AIClientError,
    AIRateLimitError,
    AIResponseParseError,
)

log = structlog.get_logger(__name__)

# Minimum token budget for the connectivity probe.
# 1 is too small for gemini-2.5-flash: the thinking phase can exhaust it,
# leaving no visible output tokens.
_VERIFY_MAX_TOKENS = 64


# ── Response helpers ───────────────────────────────────────────────────────────


def _extract_text(response: Any) -> str | None:
    """Robustly extract visible text from a GenerateContentResponse.

    Tries three passes in decreasing preference:
    1. SDK .text property (skips thought parts, raises on safety blocks).
    2. Manual iteration skipping parts where thought=True.
    3. Any non-empty text part (thought or not) — proves the model ran.

    Returns None only when every part is empty or no parts exist.
    """
    # Pass 1: SDK property — best path, but may return None or raise ValueError
    try:
        sdk_text = response.text
        if sdk_text:
            return sdk_text
    except (ValueError, AttributeError):
        pass  # finish_reason=SAFETY etc. — fall through to manual extraction

    # Pass 2 & 3: manual traversal
    candidates = getattr(response, "candidates", [])
    if not candidates:
        return None

    parts = getattr(getattr(candidates[0], "content", None), "parts", []) or []

    # Pass 2: non-thought parts only
    for part in parts:
        if not getattr(part, "thought", False):
            text = getattr(part, "text", None)
            if text:
                return text

    # Pass 3: accept thought text as evidence the model ran (used only in verify probe)
    for part in parts:
        text = getattr(part, "text", None)
        if text:
            return text

    return None


def _response_debug_info(response: Any) -> dict[str, Any]:
    """Extract loggable metadata from a response without including content."""
    candidates = getattr(response, "candidates", [])
    if not candidates:
        return {"candidates": 0}

    cand = candidates[0]
    parts = getattr(getattr(cand, "content", None), "parts", []) or []
    finish_reason = getattr(cand, "finish_reason", None)

    return {
        "candidates": len(candidates),
        "finish_reason": str(finish_reason),
        "parts": len(parts),
        "thought_parts": sum(1 for p in parts if getattr(p, "thought", False)),
        "text_parts": sum(1 for p in parts if getattr(p, "text", None)),
    }


# ── Error mapping ──────────────────────────────────────────────────────────────


def _map_gemini_error(exc: Exception, model: str) -> Never:
    """Convert a google-genai SDK exception into the project's AIClientError hierarchy."""
    log.error(
        "gemini_error",
        model=model,
        error_type=type(exc).__name__,
        detail=str(exc)[:200],
    )

    # google-genai exceptions carry .status_code or .code on API errors
    status: int | None = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if isinstance(status, int) and status > 0:
        if status in (401, 403):
            raise AIAuthError(
                "Gemini: authentication or permission error.",
                code="AI_AUTH_ERROR",
            ) from exc
        if status == 429:
            raise AIRateLimitError(
                "Gemini: rate limit exceeded.",
                code="AI_RATE_LIMIT",
            ) from exc
        if status >= 500:
            raise AIClientError(
                f"Gemini server error (HTTP {status}).",
                code="AI_SERVER_ERROR",
                detail=str(exc)[:200],
            ) from exc
        raise AIClientError(
            f"Gemini request error (HTTP {status}).",
            code="AI_REQUEST_ERROR",
            detail=str(exc)[:200],
        ) from exc

    exc_lower = str(exc).lower()
    if any(kw in exc_lower for kw in ("timeout", "timed out", "deadline exceeded")):
        raise AIClientError("Gemini request timed out.", code="AI_TIMEOUT") from exc
    if any(kw in exc_lower for kw in ("connection", "network", "connect refused")):
        raise AIClientError("Failed to connect to Gemini.", code="AI_CONNECTION_ERROR") from exc

    raise AIClientError(
        "Unexpected Gemini error.",
        code="AI_SERVER_ERROR",
        detail=str(exc)[:200],
    ) from exc


# ── Provider ───────────────────────────────────────────────────────────────────


class GeminiProvider(AIProvider):
    """AI provider backed by Google Gemini via the google-genai SDK."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        # genai.Client is thread-safe and manages its own connection pool
        self._client = genai.Client(api_key=settings.gemini_api_key)

    # ── AIProvider interface ───────────────────────────────────────────────────

    async def health_check(self) -> AIHealthResponse:
        return AIHealthResponse(
            status="configured",
            provider="gemini",
            model=self._settings.gemini_model,
            environment=self._settings.app_env,
        )

    async def verify(self) -> AIVerifyResult:
        """Confirm Gemini is reachable and the key is valid.

        Uses _VERIFY_MAX_TOKENS instead of 1 so the thinking model has
        enough budget to emit at least one visible output token.  The
        probe succeeds as long as no exception is raised — actual content
        is not required to prove connectivity.
        """
        model = self._settings.gemini_model
        log.info("ai_request_start", provider="gemini", model=model)

        t0 = time.monotonic()
        await self._generate(
            messages=[ChatMessage(role="user", content="ping")],
            max_output_tokens=_VERIFY_MAX_TOKENS,
            require_content=False,
        )
        latency_ms = round((time.monotonic() - t0) * 1000)

        log.info("ai_request_success", provider="gemini", model=model, latency_ms=latency_ms)
        return AIVerifyResult(
            status="healthy",
            provider="gemini",
            model=model,
            latency_ms=latency_ms,
        )

    async def generate_completion(
        self,
        messages: list[ChatMessage],
        *,
        response_format: dict[str, str] | None = None,
    ) -> str:
        model = self._settings.gemini_model
        log.info("ai_request_start", provider="gemini", model=model, message_count=len(messages))

        result = await self._generate(
            messages=messages,
            response_format=response_format,
            require_content=True,
        )

        log.info("ai_request_success", provider="gemini", model=model)
        return result

    # ── Internal generation ────────────────────────────────────────────────────

    async def _generate(
        self,
        messages: list[ChatMessage],
        *,
        response_format: dict[str, str] | None = None,
        max_output_tokens: int | None = None,
        require_content: bool = True,
    ) -> str:
        """Call the Gemini API and return the response text.

        Args:
            messages: Conversation turns (system messages separated out).
            response_format: ``{"type": "json_object"}`` to request JSON output.
            max_output_tokens: Cap on visible output tokens.
            require_content: If True, raises AIResponseParseError when no
                text can be extracted.  Set False for probe calls where HTTP 200
                is sufficient proof of connectivity.
        """
        model = self._settings.gemini_model

        # Gemini does not accept role="system" in the contents list.
        # System turns are passed via GenerateContentConfig.system_instruction.
        system_text = "\n\n".join(m.content for m in messages if m.role == "system")
        dialogue = [m for m in messages if m.role != "system"]

        contents = [
            types.Content(
                # Gemini uses "model" where OpenAI uses "assistant"
                role="model" if m.role == "assistant" else "user",
                parts=[types.Part(text=m.content)],
            )
            for m in dialogue
        ]

        # dict[str, Any]: GenerateContentConfig kwargs are optional and typed differently
        cfg_kwargs: dict[str, Any] = {}
        if system_text:
            cfg_kwargs["system_instruction"] = system_text
        if response_format and response_format.get("type") == "json_object":
            cfg_kwargs["response_mime_type"] = "application/json"
        if max_output_tokens is not None:
            cfg_kwargs["max_output_tokens"] = max_output_tokens

        config = types.GenerateContentConfig(**cfg_kwargs)

        log.debug("gemini_http_request", model=model, turns=len(contents))

        try:
            response = await self._client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
        except AIClientError:
            raise
        except Exception as exc:
            _map_gemini_error(exc, model)

        # _extract_text is also guarded against response.text raising ValueError
        # (e.g. finish_reason=SAFETY), so it must run inside a boundary that can
        # produce AIResponseParseError, not a raw 500.
        text = _extract_text(response)

        if text is None:
            debug_info = _response_debug_info(response)
            log.error(
                "gemini_empty_response",
                model=model,
                require_content=require_content,
                **debug_info,
            )
            if require_content:
                raise AIResponseParseError(
                    "Gemini returned no usable text.",
                    code="AI_RESPONSE_PARSE_ERROR",
                    detail=(
                        f"candidates={debug_info['candidates']}, "
                        f"finish_reason={debug_info['finish_reason']}, "
                        f"parts={debug_info['parts']}, "
                        f"thought_parts={debug_info['thought_parts']}"
                    ),
                )
            # require_content=False: probe call — HTTP 200 proves connectivity
            return ""

        return text
