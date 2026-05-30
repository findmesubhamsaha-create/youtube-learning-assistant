from fastapi import APIRouter

from app.config import get_settings
from app.core.providers import AIHealthResponse, AIVerifyResult, create_provider

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get(
    "/health",
    response_model=AIHealthResponse,
    summary="AI configuration check (no API call)",
)
async def ai_health() -> AIHealthResponse:
    """Return the active provider and its configured model without making an API call.

    Safe to call at any time — does not consume quota.
    """
    settings = get_settings()
    async with create_provider(settings) as provider:
        return await provider.health_check()


@router.get(
    "/verify",
    response_model=AIVerifyResult,
    summary="Live AI connectivity check (makes a real API call)",
)
async def ai_verify() -> AIVerifyResult:
    """Send a minimal probe through the active provider to confirm it is reachable.

    Returns the responding model and round-trip latency.  Use this to confirm the
    configured API key is valid and the provider endpoint is accessible.
    """
    settings = get_settings()
    async with create_provider(settings) as provider:
        return await provider.verify()
