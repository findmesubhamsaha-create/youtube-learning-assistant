from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.config import get_settings
from app.core.transcript import (
    TRANSCRIPT_PREVIEW_CHARS,
    TranscriptCacheStatsResponse,
    get_transcript_service,
)

router = APIRouter(prefix="/transcript", tags=["transcript"])


class TranscriptTestResponse(BaseModel):
    video_id: str
    language: str
    transcript_length: int
    preview: str


@router.get(
    "/test",
    response_model=TranscriptTestResponse,
    summary="Test transcript extraction (no AI call)",
)
async def test_transcript(
    youtube_url: str = Query(..., description="YouTube video URL or raw 11-character video ID"),
) -> TranscriptTestResponse:
    """Extract and preview a transcript from the given YouTube URL.

    Transcript extraction is fully independent of AI generation.
    This endpoint makes no calls to Gemini or OpenRouter.
    Results are cached for TRANSCRIPT_CACHE_TTL_SECONDS seconds.
    """
    settings = get_settings()
    service = get_transcript_service(settings)

    video_id = await service.extract_video_id(youtube_url)
    result = await service.get_transcript(video_id)

    return TranscriptTestResponse(
        video_id=result.video_id,
        language=result.language,
        transcript_length=result.char_count,
        preview=result.text[:TRANSCRIPT_PREVIEW_CHARS],
    )


@router.get(
    "/cache-stats",
    response_model=TranscriptCacheStatsResponse,
    summary="Transcript cache statistics",
)
async def transcript_cache_stats() -> TranscriptCacheStatsResponse:
    """Return hit/miss statistics for the transcript in-memory cache.

    Reports separate stats for the full-transcript cache and the metadata cache.
    TTL and hit_rate are included to help tune TRANSCRIPT_CACHE_TTL_SECONDS.
    If no requests have been made yet, all counters are zero.
    """
    settings = get_settings()
    return get_transcript_service(settings).get_cache_stats()
