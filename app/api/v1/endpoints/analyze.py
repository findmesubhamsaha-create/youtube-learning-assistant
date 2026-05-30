from fastapi import APIRouter

from app.config import get_settings
from app.core.providers.factory import create_provider
from app.core.transcript import get_transcript_service
from app.models.requests import AnalysisRequest
from app.models.responses import ContentAnalysisResult
from app.services.content_analyzer import ContentAnalysisService

router = APIRouter(prefix="/analyze", tags=["analyze"])


@router.post(
    "",
    response_model=ContentAnalysisResult,
    summary="Analyze a YouTube video transcript",
)
async def analyze_video(request: AnalysisRequest) -> ContentAnalysisResult:
    """Extract the transcript for a YouTube video and return structured content
    intelligence metadata: title, category, difficulty, topics, summary, and
    safety flags.

    The transcript cache is checked before making a network request to YouTube.
    The AI provider is selected by the AI_PROVIDER environment variable.

    Does **not** generate notes, quizzes, or study guides — those are produced
    in later pipeline phases.
    """
    settings = get_settings()

    transcript_service = get_transcript_service(settings)
    video_id = await transcript_service.extract_video_id(request.youtube_url)
    transcript = await transcript_service.get_transcript(video_id)

    async with create_provider(settings) as provider:
        service = ContentAnalysisService(provider)
        return await service.analyze(transcript.text, video_id)
