from fastapi import APIRouter

from app.config import get_settings
from app.db.models import StoredLearningRecord
from app.db.repository import get_repository
from app.exceptions import VideoNotFound

router = APIRouter(prefix="/learning", tags=["learning"])


@router.get(
    "/{video_id}",
    response_model=StoredLearningRecord,
    summary="Retrieve a stored learning record by video ID",
)
async def get_learning_record(video_id: str) -> StoredLearningRecord:
    """Return the previously generated and persisted learning package for a video.

    Includes the full ``LearningPackage``, the ``ContentAnalysisResult``,
    the transcript hash, and the timestamp of when the record was created.

    Returns 404 if no record exists for the given video ID.  Call
    ``POST /api/v1/learn`` first to generate and persist a record.
    """
    settings = get_settings()
    repo = get_repository(settings)
    record = await repo.get(video_id)

    if record is None:
        raise VideoNotFound(
            f"No learning record found for video_id '{video_id}'. "
            "Generate one first via POST /api/v1/learn.",
            code="VIDEO_NOT_FOUND",
        )

    return record
