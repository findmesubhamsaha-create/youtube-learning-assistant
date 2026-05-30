"""
Unit tests for ContentAnalysisService.

The AI provider is fully mocked — no real network calls are made.
Tests cover the full parsing path: valid response, schema errors, JSON errors,
safety flags, and the assertion that video_id comes from the caller, not the AI.
"""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.exceptions import AIResponseParseError
from app.models.responses import ContentAnalysisResult, SafetyFlags
from app.services.content_analyzer import ContentAnalysisService

# ── Shared test data ───────────────────────────────────────────────────────────

_VALID_AI_PAYLOAD: dict = {
    "title": "Introduction to Python",
    "category": "Technology",
    "subcategory": "Programming",
    "difficulty": "beginner",
    "topics": ["variables", "functions", "loops"],
    "summary": "A beginner-friendly introduction to Python programming language.",
    "safety": {
        "adult": False,
        "violence": False,
        "self_harm": False,
        "warning_required": False,
    },
}

_VIDEO_ID = "dQw4w9WgXcQ"
_TRANSCRIPT = "Hello and welcome to this Python tutorial..."


# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_provider() -> MagicMock:
    provider = MagicMock()
    provider.generate_completion = AsyncMock()
    return provider


@pytest.fixture
def service(mock_provider: MagicMock) -> ContentAnalysisService:
    return ContentAnalysisService(mock_provider)


# ── Happy path ─────────────────────────────────────────────────────────────────


class TestContentAnalysisServiceSuccess:
    async def test_returns_content_analysis_result(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        assert isinstance(result, ContentAnalysisResult)

    async def test_video_id_injected_by_service_not_ai(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        """video_id must come from the caller, not from the AI response."""
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.analyze(_TRANSCRIPT, "myownvideoid")

        assert result.video_id == "myownvideoid"

    async def test_title_category_difficulty_mapped(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        assert result.title == "Introduction to Python"
        assert result.category == "Technology"
        assert result.subcategory == "Programming"
        assert result.difficulty == "beginner"

    async def test_topics_list_preserved(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        assert result.topics == ["variables", "functions", "loops"]

    async def test_safety_flags_all_false_by_default(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        assert isinstance(result.safety, SafetyFlags)
        assert result.safety.adult is False
        assert result.safety.violence is False
        assert result.safety.self_harm is False
        assert result.safety.warning_required is False

    async def test_safety_flags_truthy_values_propagated(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        unsafe_payload = {
            **_VALID_AI_PAYLOAD,
            "safety": {
                "adult": True,
                "violence": False,
                "self_harm": False,
                "warning_required": True,
            },
        }
        mock_provider.generate_completion.return_value = json.dumps(unsafe_payload)

        result = await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        assert result.safety.adult is True
        assert result.safety.warning_required is True
        assert result.safety.violence is False

    async def test_intermediate_difficulty_accepted(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        payload = {**_VALID_AI_PAYLOAD, "difficulty": "intermediate"}
        mock_provider.generate_completion.return_value = json.dumps(payload)

        result = await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        assert result.difficulty == "intermediate"

    async def test_advanced_difficulty_accepted(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        payload = {**_VALID_AI_PAYLOAD, "difficulty": "advanced"}
        mock_provider.generate_completion.return_value = json.dumps(payload)

        result = await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        assert result.difficulty == "advanced"


# ── Provider call contract ─────────────────────────────────────────────────────


class TestContentAnalysisProviderContract:
    async def test_generate_completion_called_once(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        mock_provider.generate_completion.assert_called_once()

    async def test_json_object_response_format_requested(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        """The service must request JSON output so the provider can set response_mime_type."""
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        _, kwargs = mock_provider.generate_completion.call_args
        assert kwargs.get("response_format") == {"type": "json_object"}

    async def test_messages_list_passed_to_provider(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        await service.analyze(_TRANSCRIPT, _VIDEO_ID)

        args, _ = mock_provider.generate_completion.call_args
        messages = args[0]
        # system + user messages
        assert len(messages) == 2
        assert messages[0].role == "system"
        assert messages[1].role == "user"

    async def test_transcript_text_included_in_user_message(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)
        transcript = "This is a specific transcript snippet."

        await service.analyze(transcript, _VIDEO_ID)

        args, _ = mock_provider.generate_completion.call_args
        user_message = args[0][1]
        assert transcript in user_message.content

    async def test_video_id_included_in_user_message(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        await service.analyze(_TRANSCRIPT, "specificvid1")

        args, _ = mock_provider.generate_completion.call_args
        user_message = args[0][1]
        assert "specificvid1" in user_message.content


# ── Error handling ─────────────────────────────────────────────────────────────


class TestContentAnalysisErrorHandling:
    async def test_invalid_json_raises_parse_error(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = "this is not json"

        with pytest.raises(AIResponseParseError):
            await service.analyze(_TRANSCRIPT, _VIDEO_ID)

    async def test_missing_title_field_raises_parse_error(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        incomplete = {k: v for k, v in _VALID_AI_PAYLOAD.items() if k != "title"}
        mock_provider.generate_completion.return_value = json.dumps(incomplete)

        with pytest.raises(AIResponseParseError):
            await service.analyze(_TRANSCRIPT, _VIDEO_ID)

    async def test_missing_safety_field_raises_parse_error(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        incomplete = {k: v for k, v in _VALID_AI_PAYLOAD.items() if k != "safety"}
        mock_provider.generate_completion.return_value = json.dumps(incomplete)

        with pytest.raises(AIResponseParseError):
            await service.analyze(_TRANSCRIPT, _VIDEO_ID)

    async def test_invalid_difficulty_value_raises_parse_error(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        bad_payload = {**_VALID_AI_PAYLOAD, "difficulty": "expert"}
        mock_provider.generate_completion.return_value = json.dumps(bad_payload)

        with pytest.raises(AIResponseParseError):
            await service.analyze(_TRANSCRIPT, _VIDEO_ID)

    async def test_empty_string_response_raises_parse_error(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = ""

        with pytest.raises(AIResponseParseError):
            await service.analyze(_TRANSCRIPT, _VIDEO_ID)

    async def test_wrapped_json_raises_parse_error(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        """AI sometimes wraps the response — the service must reject extra nesting."""
        wrapped = {"content_analysis": _VALID_AI_PAYLOAD}
        mock_provider.generate_completion.return_value = json.dumps(wrapped)

        with pytest.raises(AIResponseParseError):
            await service.analyze(_TRANSCRIPT, _VIDEO_ID)

    async def test_ai_client_error_propagates(
        self, service: ContentAnalysisService, mock_provider: MagicMock
    ) -> None:
        """AIClientError from the provider must propagate unchanged."""
        from app.exceptions import AIClientError

        mock_provider.generate_completion.side_effect = AIClientError(
            "Provider unreachable.", code="AI_SERVER_ERROR"
        )

        with pytest.raises(AIClientError):
            await service.analyze(_TRANSCRIPT, _VIDEO_ID)
