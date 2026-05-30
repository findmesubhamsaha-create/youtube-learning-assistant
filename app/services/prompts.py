"""
Prompt templates for AI service calls.

Each template is a module-level constant or builder function.  Business logic
(parsing, validation, error handling) lives in the service classes, not here.
Keeping prompts separate makes them easy to review, A/B test, and iterate
without touching service internals.
"""

from app.core.providers.base import ChatMessage
from app.models.responses import ContentAnalysisResult

# Predefined category taxonomy exposed to callers for documentation and tests
CONTENT_CATEGORIES: tuple[str, ...] = (
    "Technology",
    "Science",
    "Mathematics",
    "History & Culture",
    "Language Learning",
    "Business & Finance",
    "Arts & Creativity",
    "Health & Wellness",
    "Philosophy & Society",
    "Sports & Fitness",
    "Entertainment",
    "Other",
)

_CONTENT_ANALYSIS_SYSTEM = """\
You are an expert educational content classifier.
Analyse video transcripts and return structured JSON metadata.
Return ONLY valid JSON — no markdown code fences, no explanations, no extra keys.\
"""

_CONTENT_ANALYSIS_USER_TEMPLATE = """\
Analyse the transcript below and return a JSON object with exactly these fields:

{{
  "title": "<descriptive title inferred from the content — do not use the channel name>",
  "category": "<one of: {categories}>",
  "subcategory": "<specific area within the chosen category>",
  "difficulty": "<one of: beginner, intermediate, advanced>",
  "topics": ["<3 to 8 key topics actually covered>"],
  "summary": "<2–3 sentence plain-language description of what the viewer will learn>",
  "safety": {{
    "adult": <true only if explicitly sexual or adult-only content, otherwise false>,
    "violence": <true only if graphic violence is shown or described, otherwise false>,
    "self_harm": <true only if self-harm methods or glorification are present, otherwise false>,
    "warning_required": <true if any of the three flags above is true, otherwise false>
  }}
}}

Difficulty guide
----------------
beginner    — no prior knowledge needed; introduces fundamentals
intermediate — assumes some background; builds on basics
advanced    — requires significant existing expertise

Transcript (video_id: {video_id})
---
{transcript_text}
"""


_LEARNING_GENERATION_SYSTEM = """\
You are an expert educational content creator.
Transform video transcripts into structured learning materials that help viewers study and retain knowledge.
Return ONLY valid JSON — no markdown code fences, no explanations, no extra keys.\
"""

_LEARNING_GENERATION_USER_TEMPLATE = """\
Create comprehensive learning materials from the transcript below.

Content context
---------------
Title      : {title}
Category   : {category} / {subcategory}
Difficulty : {difficulty}
Topics     : {topics}

Return a JSON object with exactly these fields:

{{
  "executive_summary": "<2–3 paragraph comprehensive overview of the video content>",
  "key_takeaways": [
    "<each item is one concise actionable insight or main concept>"
  ],
  "study_notes": [
    "<each item is one structured bullet point — use a clear label followed by explanation>"
  ],
  "flashcards": [
    {{
      "question": "<specific, testable question about a key concept>",
      "answer": "<clear, concise answer in 1–3 sentences>"
    }}
  ],
  "quiz": [
    {{
      "question": "<multiple-choice question testing understanding>",
      "options": ["A. first option", "B. second option", "C. third option", "D. fourth option"],
      "correct_answer": "<the full text of the correct option, exactly as it appears in options>"
    }}
  ]
}}

Requirements
------------
executive_summary  2–3 paragraphs; factual, comprehensive
key_takeaways      5–10 items; start each with an action verb or key concept
study_notes        8–15 items; group related concepts; begin each with a clear label
flashcards         5–10 cards; focus on definitions, relationships, and processes
quiz               exactly 5 questions; 4 options per question labelled A–D;
                   correct_answer must be the full text of the correct option

Transcript (video_id: {video_id})
---
{transcript_text}
"""


def build_learning_messages(
    transcript_text: str,
    video_id: str,
    analysis: ContentAnalysisResult,
) -> list[ChatMessage]:
    """Return the message list for a learning material generation AI call.

    Incorporates the pre-computed content analysis as context so the AI knows
    the category, difficulty level, and key topics before generating materials.
    video_id is passed as reference; the service injects it into the result.
    """
    user_content = _LEARNING_GENERATION_USER_TEMPLATE.format(
        title=analysis.title,
        category=analysis.category,
        subcategory=analysis.subcategory,
        difficulty=analysis.difficulty,
        topics=", ".join(analysis.topics),
        video_id=video_id,
        transcript_text=transcript_text,
    )
    return [
        ChatMessage(role="system", content=_LEARNING_GENERATION_SYSTEM),
        ChatMessage(role="user", content=user_content),
    ]


def build_content_analysis_messages(
    transcript_text: str,
    video_id: str,
) -> list[ChatMessage]:
    """Return the message list for a content analysis AI call.

    The system message establishes the classifier role.
    The user message contains the exact JSON schema and the transcript.
    video_id is passed as context; the service injects it into the result
    rather than relying on the AI to echo it back.
    """
    user_content = _CONTENT_ANALYSIS_USER_TEMPLATE.format(
        categories=", ".join(CONTENT_CATEGORIES),
        video_id=video_id,
        transcript_text=transcript_text,
    )
    return [
        ChatMessage(role="system", content=_CONTENT_ANALYSIS_SYSTEM),
        ChatMessage(role="user", content=user_content),
    ]
