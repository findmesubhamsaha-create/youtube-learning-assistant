from pydantic import BaseModel


class AnalysisRequest(BaseModel):
    """Input body for POST /api/v1/analyze."""

    youtube_url: str
