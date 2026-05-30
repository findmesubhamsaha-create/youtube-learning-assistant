from datetime import datetime

from pydantic import BaseModel

from app.models.responses import ContentAnalysisResult, LearningPackage


class StoredLearningRecord(BaseModel):
    """A persisted learning package with its source metadata.

    Stored in the SQLite ``learning_packages`` table.  Also used as the
    response model for ``GET /api/v1/learning/{video_id}`` so callers can see
    when the record was generated and verify transcript integrity via the hash.
    """

    video_id: str
    title: str
    transcript_hash: str
    analysis_result: ContentAnalysisResult
    learning_package: LearningPackage
    created_at: datetime
