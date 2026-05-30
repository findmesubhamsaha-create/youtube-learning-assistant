import structlog

from app.config import Settings
from app.core.providers.base import AIProvider
from app.core.providers.gemini_provider import GeminiProvider
from app.core.providers.openrouter_provider import OpenRouterProvider
from app.exceptions import ConfigurationError

log = structlog.get_logger(__name__)


def create_provider(settings: Settings) -> AIProvider:
    """Instantiate the active AI provider based on ``settings.ai_provider``.

    The returned object is an async context manager::

        async with create_provider(settings) as provider:
            result = await provider.generate_completion(messages)

    Raises:
        ConfigurationError: If ``AI_PROVIDER`` is set to an unrecognised value.
    """
    name = settings.ai_provider
    log.info("provider_selected", provider=name)

    match name:
        case "gemini":
            return GeminiProvider(settings)
        case "openrouter":
            return OpenRouterProvider(settings)
        case _:
            raise ConfigurationError(
                f"Unknown AI_PROVIDER: {name!r}.  Valid values: 'gemini', 'openrouter'.",
                code="CONFIGURATION_ERROR",
            )
