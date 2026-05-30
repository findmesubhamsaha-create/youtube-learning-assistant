# API Contract — YouTube Learning Assistant AI

## Base URL

- Development: `http://localhost:8000`
- Production: configured via deployment

All API endpoints are prefixed with `/api/v1/`.

---

## Endpoints

### `GET /health`

Liveness probe. Returns immediately with no external checks.

**Response 200**
```json
{ "status": "ok" }
```

---

### `GET /ready`

Readiness probe. Verifies configuration is valid (settings loaded, API key present).

**Response 200**
```json
{ "status": "ready" }
```

**Response 503**
```json
{
  "error": {
    "code": "CONFIGURATION_ERROR",
    "message": "Application is not ready.",
    "detail": "OPENROUTER_API_KEY is not configured."
  }
}
```

---

### `POST /api/v1/analyze`

Submit a YouTube URL for full analysis. Runs the complete pipeline synchronously.

**Request Body** (`application/json`)
```json
{
  "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
}
```

**Request Model**
```
AnalysisRequest:
  video_url: HttpUrl   # Must be a valid YouTube URL
```

**Response 200** (`application/json`)
```json
{
  "video_id": "dQw4w9WgXcQ",
  "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "transcript": {
    "language": "en",
    "character_count": 12450,
    "is_truncated": false
  },
  "content_analysis": {
    "topics": ["topic1", "topic2"],
    "key_concepts": ["concept1", "concept2"],
    "difficulty": "beginner",
    "estimated_watch_minutes": 12
  },
  "safety": {
    "age_rating": "all-ages",
    "flags": [],
    "warnings": [],
    "is_safe_for_work": true
  },
  "watch_score": {
    "score": 87,
    "rationale": "Well-structured, clear explanations, no filler content.",
    "strengths": ["Clear audio", "Practical examples"],
    "weaknesses": ["No visual aids"]
  },
  "summary": {
    "text": "A 3–5 sentence plain-language summary of the video content.",
    "key_takeaways": ["Takeaway 1", "Takeaway 2", "Takeaway 3"]
  },
  "quiz": {
    "questions": [
      {
        "question": "What is the main topic of this video?",
        "options": ["Option A", "Option B", "Option C", "Option D"],
        "correct_index": 2,
        "explanation": "The video focuses on..."
      }
    ]
  },
  "study_notes": {
    "sections": [
      {
        "heading": "Introduction",
        "bullets": ["Point 1", "Point 2"]
      }
    ]
  },
  "processing_duration_seconds": 8.3
}
```

**Response 422** — Validation error (bad URL format)
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed.",
    "detail": [
      { "field": "video_url", "message": "value is not a valid URL" }
    ]
  }
}
```

**Response 400** — Transcript not available
```json
{
  "error": {
    "code": "TRANSCRIPT_NOT_AVAILABLE",
    "message": "This video does not have a transcript available.",
    "detail": null
  }
}
```

**Response 429** — AI rate limit exceeded
```json
{
  "error": {
    "code": "AI_RATE_LIMIT",
    "message": "The AI service is currently rate limited. Please try again shortly.",
    "detail": null
  }
}
```

**Response 500** — Unexpected server error
```json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "An unexpected error occurred.",
    "detail": null
  }
}
```

---

## Error Code Reference

| Code | HTTP Status | Description |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Request body failed Pydantic validation |
| `VIDEO_NOT_FOUND` | 400 | Invalid YouTube URL or video ID |
| `TRANSCRIPT_NOT_AVAILABLE` | 400 | Video has no transcript |
| `TRANSCRIPT_DISABLED` | 400 | Video owner has disabled transcripts |
| `AI_RATE_LIMIT` | 429 | OpenRouter returned 429 after retries |
| `AI_AUTH_ERROR` | 500 | OpenRouter API key is invalid |
| `AI_RESPONSE_PARSE_ERROR` | 500 | AI returned unparseable JSON |
| `PIPELINE_ERROR` | 500 | Unrecoverable pipeline failure |
| `CONFIGURATION_ERROR` | 503 | App misconfigured (readiness check) |
| `INTERNAL_ERROR` | 500 | Unhandled exception |

---

## Web Routes (Jinja2)

| Route | Method | Description |
|---|---|---|
| `/` | GET | Landing page with URL input form |
| `/results` | GET | Analysis results page (query param: `video_id`) |

Web routes render Jinja2 templates; they are not part of the REST API contract.
