from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1.router import router as v1_router
from app.config import get_settings
from app.db.repository import get_repository
from app.exceptions import (
    AIClientError,
    AIRateLimitError,
    AIResponseParseError,
    AppError,
    TranscriptDisabled,
    TranscriptError,
    TranscriptNotAvailable,
    VideoNotFound,
)
from app.logging_config import configure_logging


# ── HTTP status mapping ────────────────────────────────────────────────────────


def _http_status(exc: AppError) -> int:
    """Derive HTTP status from exception subclass via MRO-aware isinstance checks."""
    if isinstance(exc, (TranscriptNotAvailable, VideoNotFound)):
        return 404
    if isinstance(exc, TranscriptDisabled):
        return 403
    if isinstance(exc, AIRateLimitError):
        return 429
    if isinstance(exc, (AIResponseParseError, AIClientError)):
        return 502
    if isinstance(exc, TranscriptError):
        return 422
    return 500


# ── Exception handlers ─────────────────────────────────────────────────────────


async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    log = structlog.get_logger(__name__)
    status = _http_status(exc)
    if status >= 500:
        log.error(
            "handled_app_error",
            code=exc.code,
            exc_info=(type(exc), exc, exc.__traceback__),
        )
    else:
        log.warning("handled_app_error", code=exc.code, message=exc.message)
    return JSONResponse(
        status_code=status,
        content={"error": {"code": exc.code, "message": exc.message, "detail": exc.detail}},
    )


async def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed.",
                "detail": exc.errors(),
            }
        },
    )


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    log = structlog.get_logger(__name__)
    log.error(
        "unhandled_exception",
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred.",
                "detail": None,
            }
        },
    )


# ── Registration helpers ───────────────────────────────────────────────────────


def _register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _handle_validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _handle_unexpected_error)


def _register_routers(app: FastAPI) -> None:
    app.include_router(v1_router)
    # Placeholder mount-points (wired in later phases):
    #   /api/v1/analyze  — Phase 5 (analyze.py)
    #   /                — Phase 6 (web.py, Jinja2)


# ── Lifespan ───────────────────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    log = structlog.get_logger(__name__)

    repo = get_repository(settings)
    await repo.ensure_table()  # logs db_path_resolved; creates parent dir if needed

    log.info(
        "startup",
        env=settings.app_env,
        log_level=settings.log_level,
        ai_provider=settings.ai_provider,
        ai_model=settings.active_model,
        max_transcript_chars=settings.max_transcript_chars,
        database_path=repo.db_path,  # resolved absolute path after ensure_table()
    )
    yield
    log.info("shutdown")


# ── App factory ────────────────────────────────────────────────────────────────


def create_app() -> FastAPI:
    settings = get_settings()  # raises ValidationError at startup if config is invalid
    configure_logging()

    app = FastAPI(
        title="YouTube Learning Assistant",
        description="Analyze YouTube videos and generate structured learning materials via AI.",
        version="0.1.0",
        lifespan=lifespan,
        # Docs disabled in production to avoid leaking API shape
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
    )

    _register_exception_handlers(app)
    _register_routers(app)

    return app


app = create_app()
