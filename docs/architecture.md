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

## Provider Architecture

### Motivation

Binding the service layer directly to a vendor SDK (httpx + OpenRouter, google-genai, etc.)
makes it expensive to switch providers and impossible to test services in isolation.  The
provider abstraction decouples services from vendors entirely.

### Abstraction Diagram

```
app/services/*.py
      │  depends only on AIProvider (abstract)
      ▼
app/core/providers/base.py         ← AIProvider ABC + ChatMessage + response models
      │
      ├── GeminiProvider            app/core/providers/gemini_provider.py
      │     google-genai SDK
      │
      └── OpenRouterProvider        app/core/providers/openrouter_provider.py
            delegates to OpenRouterClient (app/core/ai_client.py)
            httpx cascade strategy
```

### Provider Interface (`AIProvider`)

Every provider implements three methods:

| Method | Description | Makes API call? |
|---|---|---|
| `health_check()` | Returns provider name, model, environment | No |
| `verify()` | 1-token probe; returns latency and model | Yes |
| `generate_completion(messages, *, response_format)` | Full completion | Yes |

All methods return the same Pydantic types regardless of provider.

### Factory

```python
# app/core/providers/factory.py
provider = create_provider(settings)   # selects by settings.ai_provider
async with provider:
    result = await provider.generate_completion(messages)
```

`create_provider()` reads `AI_PROVIDER` from settings and instantiates the correct class.
The caller never imports `GeminiProvider` or `OpenRouterProvider` directly.

### Adding a New Provider

1. Create `app/core/providers/<name>_provider.py`
2. Implement `class <Name>Provider(AIProvider)`
3. Add a `case "<name>":` branch in `factory.py`
4. Add credentials to `config.py` and `.env.example`

No other files need to change.

### Default Provider: Gemini

Gemini 2.5 Flash is the default because:
- Free tier available with no billing setup
- No per-model credit system
- Better rate limits than OpenRouter free tier
- Google Cloud infrastructure reliability

### OpenRouter as Optional Provider

Set `AI_PROVIDER=openrouter` to use the multi-model cascade.  OpenRouter is retained as
a fully-functional option for teams with existing credits or when Gemini rate limits are
a concern.  The cascade strategy (primary → fallback models) is an OpenRouter-specific
feature; Gemini uses a single model.

---

## Model Selection and Fallback Strategy

### Motivation

OpenRouter's free-tier models have per-model rate limits and occasionally return 402 (payment
required) for models that require a paid plan.  A fixed model slug breaks the whole pipeline
when that model is unavailable.  The cascade strategy makes the system self-healing against
transient model-level failures without any code changes.

### Execution Order

```
Request arrives at generate_completion() or verify_connectivity()
      │
      ▼
_execute_with_cascade()
      │
      ├── [attempt 0] primary_model         ← OPENROUTER_PRIMARY_MODEL
      │       retryable failure?
      │       └── advance to attempt 1
      │
      ├── [attempt 1] fallback_models[0]    ← OPENROUTER_FALLBACK_MODELS[0]
      │       retryable failure?
      │       └── advance to attempt 2
      │
      ├── [attempt 2] fallback_models[1]    ...
      │
      └── [attempt N] fallback_models[N-1]
              failure → raise AIClientError (all_models_exhausted=True)
```

### Retryable vs Non-Retryable Failures

| Error | Code | Retryable | Reason |
|---|---|---|---|
| Timeout | `AI_TIMEOUT` | ✓ | Transient; next model may respond |
| Connection error | `AI_CONNECTION_ERROR` | ✓ | Transient network issue |
| HTTP 429 | `AI_RATE_LIMIT` | ✓ | This model is throttled; try another |
| HTTP 500/502/503/504 | `AI_SERVER_ERROR` | ✓ | Provider infrastructure issue |
| Provider error body (503/429) | `AI_RATE_LIMIT` | ✓ | OpenRouter wraps these in 200 |
| HTTP 401 | `AI_AUTH_ERROR` | ✗ | Bad API key — same key on next model will also fail |
| HTTP 403 | `AI_FORBIDDEN` | ✗ | No access — won't change with a different model |
| HTTP 400 / other 4xx | `AI_REQUEST_ERROR` | ✗ | Bad request — prompt/params are wrong |
| Response parse failure | `AI_RESPONSE_PARSE_ERROR` | ✗ | Prompt engineering issue, not infrastructure |

### Free-Model Development Mode

Default configuration uses `openrouter/free` as primary (OpenRouter picks the cheapest
available option) with three `:free` tagged fallbacks.  This ensures zero cost during
development.  In production, replace `primary_model` with a specific model slug for
deterministic behaviour.

### Log Events (structured)

| Event | Level | When |
|---|---|---|
| `ai_request_start` | INFO | `_execute_with_cascade` begins |
| `ai_model_selected` | INFO | Each model attempt starts |
| `ai_fallback_triggered` | WARNING | Retryable error; moving to next model |
| `ai_request_success` | INFO | A model returned a valid response |
| `ai_request_failed` | ERROR | Non-retryable error, or all models exhausted |

---

## Persistence Layer (Phase 7)

### SQLite schema

```sql
CREATE TABLE IF NOT EXISTS learning_packages (
    video_id        TEXT PRIMARY KEY,
    title           TEXT NOT NULL,
    transcript_hash TEXT NOT NULL,
    analysis_json   TEXT NOT NULL,   -- JSON of ContentAnalysisResult
    package_json    TEXT NOT NULL,   -- JSON of LearningPackage
    created_at      TEXT NOT NULL    -- ISO 8601 UTC timestamp
)
```

`analysis_result` and `learning_package` are stored as JSON strings and
deserialised to Pydantic models via `model_dump_json()` /
`model_validate_json()`.  No schema migrations are needed while the Pydantic
models remain stable — if the model changes, the table can be dropped and
regenerated.

### Updated POST /api/v1/learn flow (with persistence)

```
POST /api/v1/learn { "youtube_url": "..." }
  │
  ├── extract_video_id()               ← CPU only — no I/O
  ├── repo.get(video_id)               ← DB lookup
  │     └── DB HIT  → return stored LearningPackage immediately
  │
  │   (DB miss — continue)
  ├── transcript_service.get_transcript()  ← transcript cache → YouTube
  │
  └── async with create_provider():
        ├── ContentAnalysisService.analyze()    ← AI call 1
        ├── LearningMaterialService.generate()  ← AI call 2
        └── repo.save(StoredLearningRecord)     ← persist to DB
```

### GET /api/v1/learning/{video_id}

Retrieves a persisted ``StoredLearningRecord`` by video ID.  Returns the full
record including analysis metadata and the generated learning package.
Returns 404 if no record exists.

### Repository metrics

`LearningPackageRepository` maintains in-process counters for:

| Metric | Description |
|---|---|
| `hits` | Successful `get()` returns (DB cache hit) |
| `misses` | `get()` returned None (DB cache miss) |
| `saves` | Completed `save()` calls |
| `hit_rate` | `hits / (hits + misses)`, 0.0 if no reads yet |

Logged at INFO level on every `get()` and `save()`.

---

## Learning Material Generation (Phase 6)

### POST /api/v1/learn flow

```
POST /api/v1/learn { "youtube_url": "..." }
  │
  ├── TranscriptService.extract_video_id(url)     ← URL parsing
  ├── TranscriptService.get_transcript(video_id)  ← cache → YouTube API
  │
  └── async with create_provider(settings):
        │
        ├── ContentAnalysisService.analyze()       ← AI call 1: metadata context
        │     └── ContentAnalysisResult (title, category, difficulty, topics)
        │
        └── LearningMaterialService.generate()     ← AI call 2: all 5 assets
              ├── build_learning_messages(transcript, video_id, analysis)
              ├── AIProvider.generate_completion(messages, json_object)
              └── _AILearningResponse.model_validate(data) → LearningPackage
```

### Two-call design rationale

Content analysis runs first and its output is fed into the learning generation
prompt as context.  This calibrates the generated assets to the correct
difficulty level and subject area — a beginner Python video gets different
flashcards than an advanced quantum computing video.  Both calls share the same
provider instance within a single `async with` block.

### LearningPackage fields

| Field | Type | Description |
|---|---|---|
| `video_id` | str | Injected by service |
| `executive_summary` | str | 2–3 paragraph overview |
| `key_takeaways` | list[str] | 5–10 actionable insights |
| `study_notes` | list[str] | 8–15 organised bullet points |
| `flashcards` | list[Flashcard] | Q/A revision cards |
| `quiz` | list[QuizQuestion] | 5 MCQ questions (A–D options) |

---

## Content Intelligence Pipeline (Phase 5)

### POST /api/v1/analyze flow

```
POST /api/v1/analyze { "youtube_url": "..." }
  │
  ├── TranscriptService.extract_video_id(url)   ← URL parsing (no I/O)
  ├── TranscriptService.get_transcript(video_id) ← cache → YouTube API
  │
  └── ContentAnalysisService.analyze(transcript.text, video_id)
        │
        ├── prompts.build_content_analysis_messages(text, video_id)
        ├── AIProvider.generate_completion(messages, response_format=json_object)
        ├── json.loads(raw_response)
        └── _AIAnalysisResponse.model_validate(data)  → ContentAnalysisResult
```

### ContentAnalysisResult fields

| Field | Type | Description |
|---|---|---|
| `video_id` | str | YouTube ID — injected by service, not generated by AI |
| `title` | str | Descriptive title inferred from content |
| `category` | str | High-level category (Technology, Science, etc.) |
| `subcategory` | str | Specific area within the category |
| `difficulty` | Literal | `beginner`, `intermediate`, or `advanced` |
| `topics` | list[str] | 3–8 key topics from the transcript |
| `summary` | str | 2–3 sentence plain-language description |
| `safety.adult` | bool | True only for explicit adult content |
| `safety.violence` | bool | True only for graphic violence |
| `safety.self_harm` | bool | True only for self-harm content |
| `safety.warning_required` | bool | True if any safety flag is true |

### Prompt architecture

Prompt templates live in `app/services/prompts.py`, isolated from service logic.
Each function in `prompts.py` returns `list[ChatMessage]` ready to pass to any
`AIProvider.generate_completion()` call.  Swapping the AI provider requires no
changes to the prompts.

---

## Transcript Extraction

### Design Principle: Independence from AI

Transcript extraction is fully independent of the AI provider layer.  `TranscriptService`
never imports from `app.core.providers` or calls Gemini/OpenRouter.  This separation means:
- Transcript tests require no API keys
- Transcript extraction can be tested, debugged, and cached without involving AI
- The pipeline can be paused at the transcript stage for inspection

### TranscriptService methods

| Method | Purpose |
|---|---|
| `extract_video_id(url)` | Parse URL or raw ID → 11-char video ID |
| `get_transcript(video_id)` | Download full transcript, cap at `MAX_TRANSCRIPT_CHARS` |
| `get_transcript_metadata(video_id)` | List available languages without downloading content |

### Supported URL formats

| Format | Example |
|---|---|
| Standard watch | `https://www.youtube.com/watch?v=VIDEO_ID` |
| Short | `https://youtu.be/VIDEO_ID` |
| Embed | `https://www.youtube.com/embed/VIDEO_ID` |
| Mobile | `https://m.youtube.com/watch?v=VIDEO_ID` |
| Raw ID | `VIDEO_ID` (11 chars, `[A-Za-z0-9_-]`) |

### Async boundary

`youtube-transcript-api` is synchronous.  Both network helpers
(`_fetch_transcript_sync`, `_fetch_metadata_sync`) are module-level sync functions
called via `asyncio.to_thread()`.  Being module-level (not methods) lets unit tests
patch them directly without mocking `asyncio.to_thread`.

### Exception mapping

| youtube-transcript-api exception | Our exception | HTTP status |
|---|---|---|
| `TranscriptsDisabled` | `TranscriptDisabled` | 403 |
| `VideoUnavailable` | `VideoNotFound` | 404 |
| `NoTranscriptFound` | `TranscriptNotAvailable` | 404 |
| URL parse failure | `InvalidYouTubeUrl` | 422 |
| Other / network | `TranscriptNotAvailable` | 404 |

---

## Security Considerations

- OpenRouter API key is never exposed to the frontend
- No user data is stored — analysis is stateless
- Input validation via Pydantic prevents malformed URLs from reaching extraction logic
- No shell execution; `youtube-transcript-api` is a Python library, not a CLI call
- Rate limiting should be added in Phase 8 (nginx or FastAPI middleware)
