import hashlib
from datetime import datetime, timezone

import structlog
from fastapi import APIRouter

from app.config import get_settings
from app.core.providers.factory import create_provider
from app.core.transcript import get_transcript_service
from app.db.models import StoredLearningRecord
from app.db.repository import get_repository
from app.models.requests import AnalysisRequest
from app.models.responses import LearningPackage
from app.services.content_analyzer import ContentAnalysisService
from app.services.learning_generator import LearningMaterialService

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/learn", tags=["learn"])


@router.post(
    "",
    response_model=LearningPackage,
    summary="Generate learning materials from a YouTube video",
)
async def generate_learning_package(request: AnalysisRequest) -> LearningPackage:
    """Return a complete set of learning assets for the given YouTube video.

    **Persistence check (no AI cost on repeat requests):**
    If a record for this video already exists in the database the stored
    ``LearningPackage`` is returned immediately — Gemini is not called.

    **On first request (cache miss) the pipeline runs two sequential AI calls:**
    1. Content analysis — establishes category, difficulty, and topics.
    2. Learning generation — produces all five assets calibrated to the analysis.

    The transcript cache is also checked before any network request to YouTube.
    """
    settings = get_settings()
    repo = get_repository(settings)

    # Extract video_id first (pure CPU — no I/O) so we can query the DB
    # before touching YouTube or Gemini.
    transcript_service = get_transcript_service(settings)
    video_id = await transcript_service.extract_video_id(request.youtube_url)

    existing = await repo.get(video_id)
    if existing is not None:
        log.info("learning_db_hit", video_id=video_id)
        return existing.learning_package

    log.info("learning_db_miss", video_id=video_id)

    # Fetch transcript (uses in-memory transcript cache)
    transcript = await transcript_service.get_transcript(video_id)

    async with create_provider(settings) as provider:
        analysis = await ContentAnalysisService(provider).analyze(
            transcript.text, video_id
        )
        package = await LearningMaterialService(provider).generate(
            transcript.text, video_id, analysis
        )

    transcript_hash = hashlib.sha256(transcript.text.encode()).hexdigest()
    await repo.save(
        StoredLearningRecord(
            video_id=video_id,
            title=analysis.title,
            transcript_hash=transcript_hash,
            analysis_result=analysis,
            learning_package=package,
            created_at=datetime.now(timezone.utc),
        )
    )

    return package
