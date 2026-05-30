"""
Unit tests for ExportService.

ExportService methods are pure functions with no I/O — tests are synchronous
and require no mocking or database fixtures.
"""

import json
from datetime import datetime, timezone

import pytest

from app.db.models import StoredLearningRecord
from app.models.responses import (
    ContentAnalysisResult,
    Flashcard,
    LearningPackage,
    QuizQuestion,
    SafetyFlags,
)
from app.services.export import ExportService

# ── Shared test data ───────────────────────────────────────────────────────────

_VIDEO_ID = "dQw4w9WgXcQ"

_ANALYSIS = ContentAnalysisResult(
    video_id=_VIDEO_ID,
    title="Introduction to Python",
    category="Technology",
    subcategory="Programming",
    difficulty="beginner",
    topics=["variables", "functions", "loops"],
    summary="A beginner-friendly Python tutorial.",
    safety=SafetyFlags(),
)

_PACKAGE = LearningPackage(
    video_id=_VIDEO_ID,
    executive_summary=(
        "This video introduces Python programming for absolute beginners. "
        "It covers the fundamental building blocks needed to start coding."
    ),
    key_takeaways=[
        "Understand Python syntax basics",
        "Learn variable types and assignment",
        "Apply loops for repetition",
    ],
    study_notes=[
        "Variables: dynamically typed; no declaration needed",
        "Lists: ordered, mutable collections using []",
        "Functions: defined with the def keyword",
    ],
    flashcards=[
        Flashcard(question="What is a Python list?", answer="An ordered, mutable collection."),
        Flashcard(question="How do you define a function?", answer="Using the def keyword."),
    ],
    quiz=[
        QuizQuestion(
            question="Which keyword defines a function in Python?",
            options=["A. func", "B. def", "C. function", "D. lambda"],
            correct_answer="B. def",
        ),
        QuizQuestion(
            question="What is the result of 3 ** 2?",
            options=["A. 6", "B. 9", "C. 5", "D. 8"],
            correct_answer="B. 9",
        ),
    ],
)

_RECORD = StoredLearningRecord(
    video_id=_VIDEO_ID,
    title="Introduction to Python",
    transcript_hash="abc123",
    analysis_result=_ANALYSIS,
    learning_package=_PACKAGE,
    created_at=datetime(2026, 5, 30, 12, 0, 0, tzinfo=timezone.utc),
)


# ── Markdown export ────────────────────────────────────────────────────────────


class TestToMarkdown:
    def test_returns_string(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert isinstance(result, str)

    def test_contains_title_as_h1(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "# Introduction to Python" in result

    def test_contains_video_id(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert _VIDEO_ID in result

    def test_contains_category_and_subcategory(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "Technology" in result
        assert "Programming" in result

    def test_contains_difficulty(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "beginner" in result

    def test_contains_topics(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "variables" in result
        assert "functions" in result
        assert "loops" in result

    def test_contains_generated_date(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "2026-05-30" in result

    def test_executive_summary_section_present(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "## Executive Summary" in result

    def test_executive_summary_text_included(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "fundamental building blocks" in result

    def test_key_takeaways_section_present(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "## Key Takeaways" in result

    def test_all_key_takeaways_listed(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        for item in _PACKAGE.key_takeaways:
            assert item in result

    def test_study_notes_section_present(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "## Study Notes" in result

    def test_all_study_notes_listed(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        for note in _PACKAGE.study_notes:
            assert note in result

    def test_flashcards_section_present(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "## Flashcards" in result

    def test_flashcard_question_included(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "What is a Python list?" in result

    def test_flashcard_answer_included(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "An ordered, mutable collection." in result

    def test_multiple_flashcards_numbered(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "### Card 1" in result
        assert "### Card 2" in result

    def test_quiz_section_present(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "## Quiz" in result

    def test_quiz_question_text_included(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "Which keyword defines a function in Python?" in result

    def test_quiz_options_listed(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "A. func" in result
        assert "B. def" in result
        assert "C. function" in result
        assert "D. lambda" in result

    def test_correct_answer_callout_present(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "✓" in result
        assert "B. def" in result

    def test_multiple_quiz_questions_numbered(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "### Question 1" in result
        assert "### Question 2" in result

    def test_footer_present(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "YouTube Learning Assistant" in result

    def test_horizontal_rules_as_section_dividers(self) -> None:
        result = ExportService.to_markdown(_RECORD)
        assert "---" in result

    def test_section_order_is_correct(self) -> None:
        """Sections must appear in the documented order."""
        result = ExportService.to_markdown(_RECORD)
        positions = {
            "Executive Summary": result.index("## Executive Summary"),
            "Key Takeaways": result.index("## Key Takeaways"),
            "Study Notes": result.index("## Study Notes"),
            "Flashcards": result.index("## Flashcards"),
            "Quiz": result.index("## Quiz"),
        }
        order = list(positions.values())
        assert order == sorted(order)


# ── JSON export ────────────────────────────────────────────────────────────────


class TestToJson:
    def test_returns_string(self) -> None:
        result = ExportService.to_json(_RECORD)
        assert isinstance(result, str)

    def test_is_valid_json(self) -> None:
        result = ExportService.to_json(_RECORD)
        parsed = json.loads(result)
        assert isinstance(parsed, dict)

    def test_contains_video_id(self) -> None:
        parsed = json.loads(ExportService.to_json(_RECORD))
        assert parsed["video_id"] == _VIDEO_ID

    def test_contains_title(self) -> None:
        parsed = json.loads(ExportService.to_json(_RECORD))
        assert parsed["title"] == "Introduction to Python"

    def test_contains_transcript_hash(self) -> None:
        parsed = json.loads(ExportService.to_json(_RECORD))
        assert parsed["transcript_hash"] == "abc123"

    def test_contains_created_at(self) -> None:
        parsed = json.loads(ExportService.to_json(_RECORD))
        assert "created_at" in parsed

    def test_contains_analysis_result(self) -> None:
        parsed = json.loads(ExportService.to_json(_RECORD))
        assert "analysis_result" in parsed
        assert parsed["analysis_result"]["difficulty"] == "beginner"

    def test_contains_learning_package(self) -> None:
        parsed = json.loads(ExportService.to_json(_RECORD))
        assert "learning_package" in parsed

    def test_learning_package_has_flashcards(self) -> None:
        parsed = json.loads(ExportService.to_json(_RECORD))
        flashcards = parsed["learning_package"]["flashcards"]
        assert len(flashcards) == 2
        assert flashcards[0]["question"] == "What is a Python list?"

    def test_learning_package_has_quiz(self) -> None:
        parsed = json.loads(ExportService.to_json(_RECORD))
        quiz = parsed["learning_package"]["quiz"]
        assert len(quiz) == 2
        assert quiz[0]["correct_answer"] == "B. def"

    def test_is_indented(self) -> None:
        """Output should be human-readable with indentation."""
        result = ExportService.to_json(_RECORD)
        assert "\n" in result
        assert "  " in result
