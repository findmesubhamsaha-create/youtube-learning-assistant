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

## Security Considerations

- OpenRouter API key is never exposed to the frontend
- No user data is stored — analysis is stateless
- Input validation via Pydantic prevents malformed URLs from reaching extraction logic
- No shell execution; `youtube-transcript-api` is a Python library, not a CLI call
- Rate limiting should be added in Phase 8 (nginx or FastAPI middleware)
