"""
Unit tests for LearningPackageRepository.

Each test gets an isolated SQLite database via pytest's tmp_path fixture —
no shared state, no mocking of aiosqlite internals.  Tests exercise the full
async I/O path so they catch real serialisation and round-trip issues.
"""

import pathlib
from datetime import datetime, timezone

import pytest

from app.db.models import StoredLearningRecord
from app.db.repository import LearningPackageRepository, RepositoryMetrics
from app.models.responses import (
    ContentAnalysisResult,
    Flashcard,
    LearningPackage,
    QuizQuestion,
    SafetyFlags,
)

# ── Shared test data ───────────────────────────────────────────────────────────

_VIDEO_ID = "testvideooo1"
_TITLE = "Introduction to Testing"

_ANALYSIS = ContentAnalysisResult(
    video_id=_VIDEO_ID,
    title=_TITLE,
    category="Technology",
    subcategory="Software Engineering",
    difficulty="beginner",
    topics=["unit tests", "pytest", "mocking"],
    summary="A beginner's guide to writing unit tests in Python.",
    safety=SafetyFlags(),
)

_PACKAGE = LearningPackage(
    video_id=_VIDEO_ID,
    executive_summary="Unit testing verifies individual components of software.",
    key_takeaways=["Write tests early", "Mock external dependencies", "Aim for coverage"],
    study_notes=["Arrange-Act-Assert: the standard test structure"],
    flashcards=[Flashcard(question="What is a unit test?", answer="A test of one unit of code.")],
    quiz=[
        QuizQuestion(
            question="What does AAA stand for in testing?",
            options=["A. Arrange-Act-Assert", "B. Apply-Adjust-Approve", "C. Add-Adjust-Assert", "D. None"],
            correct_answer="A. Arrange-Act-Assert",
        )
    ],
)

_CREATED_AT = datetime(2026, 5, 30, 12, 0, 0, tzinfo=timezone.utc)

_RECORD = StoredLearningRecord(
    video_id=_VIDEO_ID,
    title=_TITLE,
    transcript_hash="abc123deadbeef",
    analysis_result=_ANALYSIS,
    learning_package=_PACKAGE,
    created_at=_CREATED_AT,
)


# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest.fixture
async def repo(tmp_path: pathlib.Path) -> LearningPackageRepository:
    """Fresh, isolated repository backed by a temp SQLite file."""
    r = LearningPackageRepository(str(tmp_path / "test.db"))
    await r.ensure_table()
    return r


# ── Table creation ─────────────────────────────────────────────────────────────


class TestEnsureTable:
    async def test_creates_table_on_first_call(self, tmp_path: pathlib.Path) -> None:
        r = LearningPackageRepository(str(tmp_path / "new.db"))
        await r.ensure_table()
        # If no exception, table was created

    async def test_idempotent_multiple_calls(self, repo: LearningPackageRepository) -> None:
        await repo.ensure_table()
        await repo.ensure_table()
        # No exception means CREATE IF NOT EXISTS works correctly


# ── get() ─────────────────────────────────────────────────────────────────────


class TestGet:
    async def test_returns_none_for_missing_video_id(
        self, repo: LearningPackageRepository
    ) -> None:
        result = await repo.get("doesnotexist")
        assert result is None

    async def test_returns_record_after_save(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        result = await repo.get(_VIDEO_ID)
        assert result is not None
        assert result.video_id == _VIDEO_ID

    async def test_title_round_trips(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        result = await repo.get(_VIDEO_ID)
        assert result is not None
        assert result.title == _TITLE

    async def test_transcript_hash_round_trips(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        result = await repo.get(_VIDEO_ID)
        assert result is not None
        assert result.transcript_hash == "abc123deadbeef"

    async def test_analysis_result_deserialised(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        result = await repo.get(_VIDEO_ID)
        assert result is not None
        assert isinstance(result.analysis_result, ContentAnalysisResult)
        assert result.analysis_result.title == _TITLE
        assert result.analysis_result.difficulty == "beginner"
        assert result.analysis_result.topics == ["unit tests", "pytest", "mocking"]

    async def test_learning_package_deserialised(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        result = await repo.get(_VIDEO_ID)
        assert result is not None
        assert isinstance(result.learning_package, LearningPackage)
        assert len(result.learning_package.flashcards) == 1
        assert result.learning_package.flashcards[0].question == "What is a unit test?"

    async def test_nested_quiz_deserialised(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        result = await repo.get(_VIDEO_ID)
        assert result is not None
        quiz = result.learning_package.quiz
        assert len(quiz) == 1
        assert isinstance(quiz[0], QuizQuestion)
        assert quiz[0].correct_answer == "A. Arrange-Act-Assert"

    async def test_created_at_round_trips(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        result = await repo.get(_VIDEO_ID)
        assert result is not None
        assert result.created_at == _CREATED_AT


# ── save() ────────────────────────────────────────────────────────────────────


class TestSave:
    async def test_upsert_replaces_existing_record(
        self, repo: LearningPackageRepository
    ) -> None:
        await repo.save(_RECORD)

        updated = StoredLearningRecord(
            **{**_RECORD.model_dump(), "title": "Updated Title"}
        )
        await repo.save(updated)

        result = await repo.get(_VIDEO_ID)
        assert result is not None
        assert result.title == "Updated Title"

    async def test_different_video_ids_stored_separately(
        self, repo: LearningPackageRepository
    ) -> None:
        record_b = StoredLearningRecord(
            **{**_RECORD.model_dump(), "video_id": "othervideo11"}
        )
        await repo.save(_RECORD)
        await repo.save(record_b)

        assert (await repo.get(_VIDEO_ID)) is not None
        assert (await repo.get("othervideo11")) is not None


# ── Metrics ───────────────────────────────────────────────────────────────────


class TestMetrics:
    async def test_initial_metrics_are_zero(self, repo: LearningPackageRepository) -> None:
        m = repo.metrics
        assert isinstance(m, RepositoryMetrics)
        assert m.hits == 0
        assert m.misses == 0
        assert m.saves == 0
        assert m.hit_rate == 0.0

    async def test_miss_increments_misses(self, repo: LearningPackageRepository) -> None:
        await repo.get("nonexistent0")
        assert repo.metrics.misses == 1
        assert repo.metrics.hits == 0

    async def test_hit_increments_hits(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        await repo.get(_VIDEO_ID)
        assert repo.metrics.hits == 1
        assert repo.metrics.misses == 0

    async def test_save_increments_saves(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        assert repo.metrics.saves == 1

    async def test_hit_rate_zero_before_any_reads(
        self, repo: LearningPackageRepository
    ) -> None:
        assert repo.metrics.hit_rate == 0.0

    async def test_hit_rate_with_one_hit_one_miss(
        self, repo: LearningPackageRepository
    ) -> None:
        await repo.save(_RECORD)
        await repo.get(_VIDEO_ID)       # hit
        await repo.get("missvideoooo")  # miss
        assert repo.metrics.hit_rate == 0.5

    async def test_hit_rate_all_hits(self, repo: LearningPackageRepository) -> None:
        await repo.save(_RECORD)
        await repo.get(_VIDEO_ID)
        await repo.get(_VIDEO_ID)
        assert repo.metrics.hit_rate == 1.0

    async def test_multiple_operations_accumulate(
        self, repo: LearningPackageRepository
    ) -> None:
        await repo.save(_RECORD)
        await repo.get(_VIDEO_ID)       # hit
        await repo.get("miss1videoid")  # miss
        await repo.get("miss2videoid")  # miss
        m = repo.metrics
        assert m.hits == 1
        assert m.misses == 2
        assert m.saves == 1
        assert m.hit_rate == round(1 / 3, 3)
