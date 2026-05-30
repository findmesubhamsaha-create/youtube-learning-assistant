# Architecture — YouTube Learning Assistant AI

## Overview

YouTube Learning Assistant AI is a FastAPI web application that accepts a YouTube URL, extracts the video transcript, runs a sequential AI analysis pipeline via OpenRouter, and presents structured learning materials in a web UI.

---

## System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        Browser / Client                         │
└───────────────────────────────┬─────────────────────────────────┘
                                │ HTTP
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      FastAPI Application                        │
│                                                                 │
│  ┌──────────────────────┐     ┌──────────────────────────────┐  │
│  │   Web Endpoints      │     │      API Endpoints           │  │
│  │  GET /               │     │  POST /api/v1/analyze        │  │
│  │  GET /results        │     │  GET  /health                │  │
│  │  (Jinja2 rendered)   │     │  GET  /ready                 │  │
│  └──────────┬───────────┘     └──────────────┬───────────────┘  │
│             │                                │                  │
│             └─────────────┬──────────────────┘                  │
│                           ▼                                     │
│              ┌────────────────────────┐                         │
│              │   Pipeline Orchestrator │                         │
│              │   app/core/pipeline.py  │                         │
│              └────────────┬───────────┘                         │
│                           │                                     │
│            ┌──────────────┼──────────────────┐                  │
│            ▼              ▼                  ▼                  │
│  ┌──────────────┐ ┌──────────────┐  ┌──────────────┐           │
│  │  Transcript  │ │  AI Client   │  │   Services   │           │
│  │  Extractor   │ │  (httpx)     │  │  (6 modules) │           │
│  │  (yt-api)    │ │  OpenRouter  │  │              │           │
│  └──────────────┘ └──────────────┘  └──────────────┘           │
└─────────────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    │                       │
                    ▼                       ▼
         ┌──────────────────┐   ┌──────────────────────┐
         │  YouTube API /   │   │  OpenRouter API      │
         │  yt-transcript   │   │  (AI model calls)    │
         └──────────────────┘   └──────────────────────┘
```

---

## Analysis Pipeline

Each step receives the previous step's output and the original transcript. The pipeline is sequential — if any step fails, the error is surfaced and remaining steps are skipped.

```
Input: YouTube URL
       │
       ▼
Step 0: URL Validation & Video ID Extraction
       │
       ▼
Step 1: Transcript Extraction          [app/core/transcript.py]
        youtube-transcript-api
        → TranscriptResult(text, language, is_chunked, chunk_count)
       │
       ▼
Step 2: Content Analysis               [app/services/content_analyzer.py]
        AI prompt: analyze topics, concepts, difficulty
        → ContentAnalysis(topics[], key_concepts[], difficulty, estimated_watch_minutes)
       │
       ▼
Step 3: Safety Analysis                [app/services/safety_analyzer.py]
        AI prompt: assess age-appropriateness, flag problematic content
        → SafetyAnalysis(age_rating, flags[], warnings[], is_safe_for_work)
       │
       ▼
Step 4: Watch Score                    [app/services/watch_scorer.py]
        AI prompt: educational value, production quality, engagement
        → WatchScore(score: int, rationale: str, strengths[], weaknesses[])
       │
       ▼
Step 5: Summary                        [app/services/summarizer.py]
        AI prompt: concise plain-language summary
        → Summary(text: str, key_takeaways[])
       │
       ▼
Step 6: Quiz Generation               [app/services/quiz_generator.py]
        AI prompt: generate MCQs from transcript content
        → Quiz(questions[QuizQuestion(question, options[], correct_index, explanation)])
       │
       ▼
Step 7: Study Notes                    [app/services/notes_generator.py]
        AI prompt: hierarchical structured notes
        → StudyNotes(sections[Section(heading, bullets[])])
       │
       ▼
Output: AnalysisResult (all above, plus video metadata, processing duration)
```

---

## Component Responsibilities

### `app/config.py`
Single `Settings` class (pydantic-settings). Reads env vars, applies defaults, validates types. Exposed via `get_settings()` with `@lru_cache`. No code reads `os.environ` directly.

### `app/logging_config.py`
Configures structlog. Selects renderer based on `APP_ENV`: JSON processor chain for production, colorized ConsoleRenderer for development. Called once during app lifespan startup.

### `app/exceptions.py`
Full custom exception hierarchy rooted at `AppError`. Each exception class maps to an HTTP status code and a machine-readable `code` string used in error responses.

### `app/main.py`
FastAPI app factory. Registers: routers, middleware (CORS if needed), Jinja2 static files, exception handlers, lifespan context manager (startup/shutdown logging).

### `app/core/ai_client.py`
Thin async httpx wrapper. Responsibilities: inject auth headers, serialize request, parse response, handle retries on `429`, raise typed `AIClientError` subclasses on failure. Does not know about business logic.

### `app/core/transcript.py`
Wraps `youtube-transcript-api`. Responsibilities: extract video ID from URL, fetch transcript, join segments into a single text, truncate to `MAX_TRANSCRIPT_CHARS`, raise typed `TranscriptError` subclasses.

### `app/core/pipeline.py`
Calls transcript extractor then dispatches to all 6 services in order. Collects results into `AnalysisResult`. Logs timing per stage. Propagates exceptions upward.

### `app/services/*.py`
Each service is a class with a single `async def run(transcript: str, settings: Settings) -> <TypedResult>` method. Each defines its own system prompt and expected JSON schema. Uses `ai_client` for all AI calls.

### `app/models/requests.py`
`AnalysisRequest(video_url: HttpUrl)` — Pydantic model for the POST body.

### `app/models/responses.py`
`AnalysisResult` — top-level Pydantic model aggregating all service outputs. Used as API response and passed to Jinja2 template context.

---

## Data Flow for a Web Request

```
POST /api/v1/analyze  { "video_url": "https://youtube.com/watch?v=..." }
  │
  ├─ FastAPI validates AnalysisRequest (Pydantic)
  ├─ Dependency injection provides: Settings, structlog logger
  ├─ pipeline.run(video_url, settings) called
  │    ├─ transcript.extract(video_url) → TranscriptResult
  │    ├─ content_analyzer.run(transcript) → ContentAnalysis
  │    ├─ safety_analyzer.run(transcript) → SafetyAnalysis
  │    ├─ watch_scorer.run(transcript) → WatchScore
  │    ├─ summarizer.run(transcript) → Summary
  │    ├─ quiz_generator.run(transcript) → Quiz
  │    └─ notes_generator.run(transcript) → StudyNotes
  └─ Returns AnalysisResult as JSON (API) or renders results.html (web)
```

---

## Security Considerations

- OpenRouter API key is never exposed to the frontend
- No user data is stored — analysis is stateless
- Input validation via Pydantic prevents malformed URLs from reaching extraction logic
- No shell execution; `youtube-transcript-api` is a Python library, not a CLI call
- Rate limiting should be added in Phase 8 (nginx or FastAPI middleware)
