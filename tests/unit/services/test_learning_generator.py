"""
Unit tests for LearningMaterialService.

The AI provider is fully mocked — no real network calls are made.
Tests cover the full parsing path, all five output sections, the
video_id injection pattern, provider call contract, and error handling.
"""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.exceptions import AIClientError, AIResponseParseError
from app.models.responses import (
    ContentAnalysisResult,
    Flashcard,
    LearningPackage,
    QuizQuestion,
    SafetyFlags,
)
from app.services.learning_generator import LearningMaterialService

# ── Shared test data ───────────────────────────────────────────────────────────

_VIDEO_ID = "dQw4w9WgXcQ"
_TRANSCRIPT = "Welcome to this tutorial on Python programming..."

_VALID_AI_PAYLOAD: dict = {
    "executive_summary": (
        "This video introduces Python programming for beginners. "
        "It covers the fundamental building blocks of the language."
    ),
    "key_takeaways": [
        "Understand Python syntax basics",
        "Learn variable types and assignment",
        "Apply loops for repetition",
        "Define reusable functions",
        "Handle errors with exceptions",
    ],
    "study_notes": [
        "Variables: dynamically typed; no declaration needed",
        "Lists: ordered, mutable collections using []",
        "Dicts: key-value pairs using {}",
        "Functions: defined with def; return optional",
        "Loops: for iterates over sequences; while uses condition",
        "Conditionals: if / elif / else blocks",
        "Indentation: mandatory; defines scope",
        "Modules: import standard library with import keyword",
    ],
    "flashcards": [
        {"question": "What is a Python list?", "answer": "An ordered, mutable collection."},
        {"question": "How do you define a function?", "answer": "Using the def keyword."},
        {"question": "What does range() return?", "answer": "A sequence of integers."},
    ],
    "quiz": [
        {
            "question": "Which keyword defines a function in Python?",
            "options": ["A. func", "B. def", "C. function", "D. lambda"],
            "correct_answer": "B. def",
        },
        {
            "question": "What is the result of 3 ** 2?",
            "options": ["A. 6", "B. 9", "C. 5", "D. 8"],
            "correct_answer": "B. 9",
        },
    ],
}

_MOCK_ANALYSIS = ContentAnalysisResult(
    video_id=_VIDEO_ID,
    title="Introduction to Python",
    category="Technology",
    subcategory="Programming",
    difficulty="beginner",
    topics=["variables", "functions", "loops"],
    summary="A beginner-friendly Python tutorial.",
    safety=SafetyFlags(),
)


# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_provider() -> MagicMock:
    provider = MagicMock()
    provider.generate_completion = AsyncMock()
    return provider


@pytest.fixture
def service(mock_provider: MagicMock) -> LearningMaterialService:
    return LearningMaterialService(mock_provider)


# ── Happy path ─────────────────────────────────────────────────────────────────


class TestLearningMaterialServiceSuccess:
    async def test_returns_learning_package(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        assert isinstance(result, LearningPackage)

    async def test_video_id_injected_by_service_not_ai(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        """video_id must come from the caller, not from the AI response."""
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.generate(_TRANSCRIPT, "injectedid1", _MOCK_ANALYSIS)

        assert result.video_id == "injectedid1"

    async def test_executive_summary_populated(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        assert result.executive_summary == _VALID_AI_PAYLOAD["executive_summary"]

    async def test_key_takeaways_list_preserved(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        assert result.key_takeaways == _VALID_AI_PAYLOAD["key_takeaways"]
        assert len(result.key_takeaways) == 5

    async def test_study_notes_list_preserved(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        assert len(result.study_notes) == 8
        assert "Variables: dynamically typed; no declaration needed" in result.study_notes

    async def test_flashcards_are_flashcard_objects(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        assert all(isinstance(fc, Flashcard) for fc in result.flashcards)
        assert result.flashcards[0].question == "What is a Python list?"
        assert result.flashcards[0].answer == "An ordered, mutable collection."

    async def test_quiz_are_quiz_question_objects(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        assert all(isinstance(q, QuizQuestion) for q in result.quiz)

    async def test_quiz_question_has_four_options(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        assert len(result.quiz[0].options) == 4

    async def test_quiz_correct_answer_populated(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        result = await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        assert result.quiz[0].correct_answer == "B. def"


# ── Provider call contract ─────────────────────────────────────────────────────


class TestLearningGeneratorProviderContract:
    async def test_generate_completion_called_once(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        mock_provider.generate_completion.assert_called_once()

    async def test_json_object_response_format_requested(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        _, kwargs = mock_provider.generate_completion.call_args
        assert kwargs.get("response_format") == {"type": "json_object"}

    async def test_system_and_user_messages_sent(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        args, _ = mock_provider.generate_completion.call_args
        messages = args[0]
        assert messages[0].role == "system"
        assert messages[1].role == "user"

    async def test_analysis_title_in_user_message(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        args, _ = mock_provider.generate_completion.call_args
        user_msg = args[0][1].content
        assert _MOCK_ANALYSIS.title in user_msg

    async def test_analysis_difficulty_in_user_message(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)

        await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

        args, _ = mock_provider.generate_completion.call_args
        user_msg = args[0][1].content
        assert _MOCK_ANALYSIS.difficulty in user_msg

    async def test_transcript_text_in_user_message(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = json.dumps(_VALID_AI_PAYLOAD)
        transcript = "unique transcript snippet for testing"

        await service.generate(transcript, _VIDEO_ID, _MOCK_ANALYSIS)

        args, _ = mock_provider.generate_completion.call_args
        user_msg = args[0][1].content
        assert transcript in user_msg


# ── Error handling ─────────────────────────────────────────────────────────────


class TestLearningGeneratorErrorHandling:
    async def test_invalid_json_raises_parse_error(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.return_value = "not json at all"

        with pytest.raises(AIResponseParseError):
            await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

    async def test_missing_executive_summary_raises_parse_error(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        incomplete = {k: v for k, v in _VALID_AI_PAYLOAD.items() if k != "executive_summary"}
        mock_provider.generate_completion.return_value = json.dumps(incomplete)

        with pytest.raises(AIResponseParseError):
            await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

    async def test_missing_quiz_field_raises_parse_error(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        incomplete = {k: v for k, v in _VALID_AI_PAYLOAD.items() if k != "quiz"}
        mock_provider.generate_completion.return_value = json.dumps(incomplete)

        with pytest.raises(AIResponseParseError):
            await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

    async def test_malformed_flashcard_raises_parse_error(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        """A flashcard missing 'answer' must fail schema validation."""
        bad_flashcard = {"question": "What is Python?"}  # missing 'answer'
        bad_payload = {**_VALID_AI_PAYLOAD, "flashcards": [bad_flashcard]}
        mock_provider.generate_completion.return_value = json.dumps(bad_payload)

        with pytest.raises(AIResponseParseError):
            await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

    async def test_malformed_quiz_question_raises_parse_error(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        """A quiz question missing 'correct_answer' must fail schema validation."""
        bad_q = {"question": "What is Python?", "options": ["A. lang", "B. thing"]}
        bad_payload = {**_VALID_AI_PAYLOAD, "quiz": [bad_q]}
        mock_provider.generate_completion.return_value = json.dumps(bad_payload)

        with pytest.raises(AIResponseParseError):
            await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)

    async def test_ai_client_error_propagates(
        self, service: LearningMaterialService, mock_provider: MagicMock
    ) -> None:
        mock_provider.generate_completion.side_effect = AIClientError(
            "Provider unreachable.", code="AI_SERVER_ERROR"
        )

        with pytest.raises(AIClientError):
            await service.generate(_TRANSCRIPT, _VIDEO_ID, _MOCK_ANALYSIS)
