from fastapi import APIRouter
from fastapi.responses import Response

from app.config import get_settings
from app.db.repository import get_repository
from app.exceptions import VideoNotFound
from app.services.export import ExportService

router = APIRouter(prefix="/export", tags=["export"])


async def _get_record_or_404(video_id: str):  # type: ignore[return]
    """Retrieve a stored record or raise a typed 404."""
    settings = get_settings()
    record = await get_repository(settings).get(video_id)
    if record is None:
        raise VideoNotFound(
            f"No learning record found for video_id '{video_id}'. "
            "Generate one first via POST /api/v1/learn.",
            code="VIDEO_NOT_FOUND",
        )
    return record


@router.get(
    "/markdown/{video_id}",
    response_class=Response,
    summary="Export learning package as a Markdown file",
    description=(
        "Download the stored learning package for a video as a formatted Markdown "
        "document.  Sections: title block, executive summary, key takeaways, study "
        "notes, flashcards, and a quiz with correct-answer callouts."
    ),
    responses={
        200: {
            "description": "Markdown file attachment",
            "content": {"text/markdown": {"schema": {"type": "string"}}},
            "headers": {
                "Content-Disposition": {
                    "description": 'attachment; filename="{video_id}.md"',
                    "schema": {"type": "string"},
                }
            },
        },
        404: {"description": "No learning record found for this video ID"},
    },
)
async def export_markdown(video_id: str) -> Response:
    record = await _get_record_or_404(video_id)
    content = ExportService.to_markdown(record)
    return Response(
        content=content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{video_id}.md"'},
    )


@router.get(
    "/json/{video_id}",
    response_class=Response,
    summary="Export learning package as a JSON file",
    description=(
        "Download the full stored record as indented JSON.  Includes title, "
        "video_id, transcript_hash, created_at, the content analysis result, "
        "and the complete learning package."
    ),
    responses={
        200: {
            "description": "JSON file attachment",
            "content": {"application/json": {"schema": {"type": "object"}}},
            "headers": {
                "Content-Disposition": {
                    "description": 'attachment; filename="{video_id}.json"',
                    "schema": {"type": "string"},
                }
            },
        },
        404: {"description": "No learning record found for this video ID"},
    },
)
async def export_json(video_id: str) -> Response:
    record = await _get_record_or_404(video_id)
    content = ExportService.to_json(record)
    return Response(
        content=content,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{video_id}.json"'},
    )
