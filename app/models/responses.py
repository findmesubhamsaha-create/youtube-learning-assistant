from typing import Literal

from pydantic import BaseModel

# ── Phase 5: Content analysis ──────────────────────────────────────────────────


class SafetyFlags(BaseModel):
    """Content safety classification flags."""

    adult: bool = False
    violence: bool = False
    self_harm: bool = False
    warning_required: bool = False


class ContentAnalysisResult(BaseModel):
    """Structured content intelligence metadata for a YouTube video.

    Produced by ContentAnalysisService after running the transcript through
    the AI provider.  Does not include generated learning materials — those
    are produced in later pipeline phases.
    """

    video_id: str
    title: str
    category: str
    subcategory: str
    difficulty: Literal["beginner", "intermediate", "advanced"]
    topics: list[str]
    summary: str
    safety: SafetyFlags


# ── Phase 6: Learning material generation ─────────────────────────────────────


class Flashcard(BaseModel):
    """A single question/answer revision card."""

    question: str
    answer: str


class QuizQuestion(BaseModel):
    """A multiple-choice question with one correct answer."""

    question: str
    options: list[str]
    correct_answer: str


class LearningPackage(BaseModel):
    """All learning assets generated from a YouTube video transcript.

    Produced by LearningMaterialService.  Combines an executive summary,
    structured notes, flashcards, and a quiz into a single API response.
    """

    video_id: str
    executive_summary: str
    key_takeaways: list[str]
    study_notes: list[str]
    flashcards: list[Flashcard]
    quiz: list[QuizQuestion]
