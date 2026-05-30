# CLAUDE_CONTEXT.md — AI Assistant Reference

> This file is the canonical context document for Claude Code sessions on this project.
> Read this before writing any code. It defines every architectural decision, standard,
> and constraint that governs the codebase.

---

## Project Summary

**YouTube Learning Assistant AI** is a FastAPI web application that:
1. Accepts a YouTube video URL from the user
2. Extracts the video transcript via `youtube-transcript-api`
3. Runs a sequential AI analysis pipeline against the transcript using OpenRouter
4. Returns structured learning materials: summary, content analysis, safety rating, watch score, quiz, and study notes
5. Renders results in a Jinja2/Bootstrap 5 web UI

---

## Folder Structure (Canonical)

```
youtube-learning-assistant/
├── app/
│   ├── __init__.py
│   ├── main.py                        # FastAPI app factory + lifespan
│   ├── config.py                      # pydantic-settings Settings class
│   ├── dependencies.py                # FastAPI Depends() providers
│   ├── exceptions.py                  # Custom exception hierarchy
│   ├── logging_config.py              # structlog configuration
│   ├── api/
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── router.py              # Aggregates all v1 endpoint routers
│   │       └── endpoints/
│   │           ├── __init__.py
│   │           ├── health.py          # GET /health, GET /ready
│   │           ├── web.py             # GET / (Jinja2 rendered pages)
│   │           └── analyze.py         # POST /api/v1/analyze
│   ├── core/
│   │   ├── __init__.py
│   │   ├── ai_client.py               # OpenRouter httpx client (used by OpenRouterProvider)
│   │   ├── providers/                 # Provider abstraction layer
│   │   │   ├── base.py                # AIProvider ABC + ChatMessage + response models
│   │   │   ├── gemini_provider.py     # GeminiProvider (google-genai, default)
│   │   │   ├── openrouter_provider.py # OpenRouterProvider (wraps ai_client.py)
│   │   │   └── factory.py             # create_provider(settings) → AIProvider
│   │   ├── transcript.py              # YouTube transcript extraction + chunking
│   │   └── pipeline.py               # Orchestrates all services sequentially
│   ├── services/
│   │   ├── __init__.py
│   │   ├── content_analyzer.py        # Topics, key concepts, difficulty level
│   │   ├── safety_analyzer.py         # Age-appropriateness, content warnings
│   │   ├── watch_scorer.py            # Educational value score (0–100)
│   │   ├── summarizer.py              # Concise video summary
│   │   ├── quiz_generator.py          # Multiple-choice Q&A from content
│   │   └── notes_generator.py         # Structured study notes
│   ├── models/
│   │   ├── __init__.py
│   │   ├── requests.py                # Pydantic input models
│   │   └── responses.py              # Pydantic output models (full analysis result)
│   ├── templates/
│   │   ├── base.html                  # Bootstrap 5 base layout
│   │   ├── index.html                 # Landing page with URL input form
│   │   ├── results.html               # Analysis results display
│   │   └── partials/
│   │       └── error.html             # Reusable error partial
│   └── static/
│       ├── css/
│       │   └── custom.css
│       └── js/
│           └── app.js
├── docs/
│   ├── architecture.md
│   ├── api.md
│   └── deployment.md
├── scripts/
│   ├── setup.sh                       # Dev environment bootstrap
│   └── run_dev.sh                     # Start dev server with hot reload
├── tests/
│   ├── __init__.py
│   ├── conftest.py                    # Pytest fixtures (app, client, mock AI)
│   ├── unit/
│   │   ├── __init__.py
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── test_summarizer.py
│   │       ├── test_quiz_generator.py
│   │       ├── test_notes_generator.py
│   │       ├── test_content_analyzer.py
│   │       ├── test_safety_analyzer.py
│   │       └── test_watch_scorer.py
│   └── integration/
│       ├── __init__.py
│       ├── test_pipeline.py
│       └── test_api.py
├── .env.example
├── .env                               # Local only — never committed
├── .gitignore
├── CLAUDE_CONTEXT.md                  # This file
├── PROJECT_MEMORY.md                  # Project status tracking
├── README.md
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

---

## Architecture

### Layered Design

```
Request
  │
  ▼
[FastAPI API Layer]          app/api/v1/endpoints/
  │  Validates input (Pydantic), handles HTTP concerns, renders templates
  ▼
[Pipeline Orchestrator]      app/core/pipeline.py
  │  Calls transcript client, then dispatches to each service in order
  ▼
[Service Layer]              app/services/
  │  Each service is a standalone class; receives transcript + AIProvider
  │  ContentAnalysisService (Phase 5) is the first live service
  ▼
[Core / Infrastructure]      app/core/
     providers/    — AIProvider ABC + GeminiProvider + OpenRouterProvider + factory
     ai_client.py  — OpenRouter httpx implementation (used by OpenRouterProvider)
     transcript.py — TranscriptService (URL parsing, fetch, truncation, error mapping)
```

### Analysis Pipeline (Sequential)

```
YouTube URL
    │
    ▼
[1] transcript.py         → raw transcript text (chunked if needed)
    │
    ▼
[2] content_analyzer.py   → topics, key concepts, difficulty, duration estimate
    │
    ▼
[3] safety_analyzer.py    → age rating, content flags, warnings list
    │
    ▼
[4] watch_scorer.py       → integer score 0–100 with rationale
    │
    ▼
[5] summarizer.py         → 3–5 sentence plain-language summary
    │
    ▼
[6] quiz_generator.py     → list of MCQs (question + 4 options + correct answer)
    │
    ▼
[7] notes_generator.py    → hierarchical study notes (headings + bullet points)
    │
    ▼
AnalysisResult (Pydantic model)  →  returned to API layer  →  rendered to template
```

---

## Coding Standards

### Language

- Python 3.12 only. Use all modern syntax (match/case, `|` union types, `Self`, etc.)
- All functions and methods must have full type annotations
- All public interfaces must use Pydantic models, not raw dicts
- No `Any` unless absolutely unavoidable — annotate with a comment explaining why

### Style

- Formatter: **ruff format** (replaces black)
- Linter: **ruff check** (replaces flake8/isort/pyupgrade)
- Type checker: **mypy** in strict mode
- Line length: 100 characters
- Imports: absolute only (`from app.services.summarizer import Summarizer`)
- No wildcard imports (`from module import *`)

### Naming

| Construct | Convention | Example |
|---|---|---|
| Module | `snake_case` | `content_analyzer.py` |
| Class | `PascalCase` | `ContentAnalyzer` |
| Function/method | `snake_case` | `analyze_content()` |
| Constant | `UPPER_SNAKE_CASE` | `MAX_TRANSCRIPT_TOKENS` |
| Pydantic model | `PascalCase` | `AnalysisRequest` |
| FastAPI router | `snake_case` variable | `router = APIRouter()` |

### Comments

- Write comments only when the WHY is non-obvious (hidden constraint, workaround, subtle invariant)
- Do not comment what the code does — well-named identifiers do that
- No multi-line block comments or docstring novels; one-line max per non-obvious block

### Async

- All service methods must be `async def`
- All I/O (HTTP calls, potentially file I/O) must use async libraries
- Never call blocking code from an async context without `asyncio.to_thread()`

---

## Dependency Strategy

### `pyproject.toml` is the source of truth

```toml
[project]
dependencies = [...]           # production runtime deps (unpinned ranges)

[project.optional-dependencies]
dev = [...]                    # dev tools: ruff, mypy, pytest, etc.
```

### `requirements.txt` is generated for Docker

- Generated via: `pip-compile pyproject.toml --output-file requirements.txt`
- Contains exact pinned versions for reproducible Docker builds
- Never edit `requirements.txt` manually

### Core Dependencies

| Package | Version Range | Purpose |
|---|---|---|
| `fastapi` | `>=0.115` | Web framework |
| `uvicorn[standard]` | `>=0.30` | ASGI server |
| `pydantic-settings` | `>=2.0` | Environment config |
| `httpx` | `>=0.27` | Async HTTP client (OpenRouter) |
| `youtube-transcript-api` | `>=0.6` | Transcript extraction |
| `jinja2` | `>=3.1` | HTML templating |
| `python-multipart` | `>=0.0.9` | Form data parsing |
| `structlog` | `>=24.0` | Structured logging |

### Dev Dependencies

| Package | Purpose |
|---|---|
| `ruff` | Linting + formatting |
| `mypy` | Static type checking |
| `pytest` | Test runner |
| `pytest-asyncio` | Async test support |
| `httpx` | `TestClient` for FastAPI tests |
| `pip-tools` | Lock file generation |

---

## Environment Variable Strategy

### Rules

1. All config lives in `app/config.py` as a `pydantic-settings` `Settings` class
2. The app **must fail at startup** if a required variable is missing or invalid
3. Never read `os.environ` directly anywhere in the codebase — always use `get_settings()`
4. Use `@lru_cache` on `get_settings()` so the Settings object is a singleton
5. `.env` is for local development only — never committed
6. `.env.example` documents every variable with description and example value

### Variable Categories

| Variable | Required | Description |
|---|---|---|
| `AI_PROVIDER` | No | `gemini` (default) or `openrouter` |
| `GEMINI_API_KEY` | If `AI_PROVIDER=gemini` | Google AI Studio API key |
| `GEMINI_MODEL` | No | Model slug (default: `gemini-2.5-flash`) |
| `OPENROUTER_API_KEY` | If `AI_PROVIDER=openrouter` | OpenRouter API key |
| `OPENROUTER_PRIMARY_MODEL` | No | First model tried (default: `openrouter/free`) |
| `OPENROUTER_FALLBACK_MODELS` | No | Comma-separated fallbacks (default: 3 free models) |
| `OPENROUTER_BASE_URL` | No | Override base URL (default: `https://openrouter.ai/api/v1`) |
| `APP_ENV` | No | `development` or `production` (default: `development`) |
| `LOG_LEVEL` | No | `DEBUG`, `INFO`, `WARNING`, `ERROR` (default: `INFO`) |
| `MAX_TRANSCRIPT_CHARS` | No | Safety cap for transcript length (default: `50000`) |
| `REQUEST_TIMEOUT_SECONDS` | No | HTTP timeout for AI calls (default: `60`) |

### Default Provider: Gemini

Gemini is the default (`AI_PROVIDER=gemini`) because it has a free tier requiring no
billing setup.  Get a key at [aistudio.google.com](https://aistudio.google.com) and set
`GEMINI_API_KEY` — no other configuration needed.

### OpenRouter as Optional Provider

Set `AI_PROVIDER=openrouter` and `OPENROUTER_API_KEY` to use the multi-model cascade.
`openrouter/free` routes only to `:free`-tagged models (no credits required).

---

## Logging Strategy

### Library: `structlog`

- In `development`: human-readable colorized console output
- In `production` (`APP_ENV=production`): JSON lines to stdout (for log aggregators)

### Log Levels

| Level | When to use |
|---|---|
| `DEBUG` | Detailed tracing (prompt sent, response received, pipeline step timing) |
| `INFO` | Normal operations (request received, analysis started/completed) |
| `WARNING` | Recoverable issues (transcript truncated, retry attempted) |
| `ERROR` | Failures that affect the user (transcript unavailable, AI call failed) |

### What to log

- Every incoming analysis request (video_id, not full URL)
- Each pipeline stage start/end with duration
- AI API call attempts and outcomes (no API keys or full prompts in logs)
- All exceptions before they are converted to HTTP responses

### What NOT to log

- Full transcript text (potentially large and private)
- Full AI prompts (they contain the transcript)
- OpenRouter API keys or any credentials

---

## Error Handling Strategy

### Exception Hierarchy

```
AppError (base)
├── ConfigurationError          # Bad/missing env vars — raised at startup
├── TranscriptError             # youtube-transcript-api failures
│   ├── TranscriptNotAvailable  # Video has no transcript
│   ├── TranscriptDisabled      # Transcripts disabled by owner
│   └── VideoNotFound           # Invalid video ID / URL
├── AIClientError               # OpenRouter API failures
│   ├── AIRateLimitError        # 429 from OpenRouter
│   ├── AIAuthError             # 401 — bad API key
│   └── AIResponseParseError    # Response not parseable as expected structure
└── PipelineError               # Orchestration-level failure
```

### HTTP Error Responses

All errors are returned as a consistent JSON structure:

```json
{
  "error": {
    "code": "TRANSCRIPT_NOT_AVAILABLE",
    "message": "This video does not have a transcript available.",
    "detail": null
  }
}
```

### FastAPI Exception Handlers

Registered in `app/main.py`:
- `AppError` → appropriate HTTP status code based on subclass
- `RequestValidationError` → 422 with field-level detail
- `Exception` (catch-all) → 500 with generic message, full traceback logged at ERROR level

### Retry Policy

- **Provider abstraction** (`app/core/providers/`): all services call `AIProvider.generate_completion()`.
  The factory selects `GeminiProvider` (default) or `OpenRouterProvider` based on `AI_PROVIDER`.
- **OpenRouter cascade** (OpenRouterProvider only): on any retryable error (timeout,
  connection error, 429, 500/502/503/504, provider error), `_execute_with_cascade()` advances
  to the next model in `[primary, *fallbacks]`.  Non-retryable errors (401, 403, 400, bad
  request) raise immediately — no further models are tried.
- `TranscriptError` subtypes → no retry (user must fix the URL)
- All other errors → fail fast, surface to user

---

## OpenRouter Integration Notes

- Base URL: `https://openrouter.ai/api/v1/chat/completions`
- Auth header: `Authorization: Bearer {OPENROUTER_API_KEY}`
- Required headers: `HTTP-Referer` (set to app URL), `X-Title` (set to app name)
- All requests use `response_format: { type: "json_object" }` where the service expects structured output
- Each service defines its own system prompt and expected JSON schema in its module
- Model routing uses `OPENROUTER_PRIMARY_MODEL` (default: `openrouter/free`) with
  `OPENROUTER_FALLBACK_MODELS` as a comma-separated cascade; both set in `config.py`

---

## Testing Standards

- Tests live in `tests/unit/` and `tests/integration/`
- Unit tests mock `AIProvider` — never make real API calls in unit tests
- Integration tests may use a real OpenRouter key (controlled by `INTEGRATION_TEST_API_KEY` env var) but are skipped in CI if not set
- All tests use `pytest-asyncio` with `asyncio_mode = "auto"` in `pyproject.toml`
- Target: ≥80% coverage on `app/services/` and `app/core/`
- Test file naming: `test_<module_name>.py`

---

## What Claude Should NOT Do

- Do not read `os.environ` directly — always use `get_settings()`
- Do not write synchronous I/O in async functions without `asyncio.to_thread()`
- Do not return raw dicts from service methods — always use Pydantic models
- Do not log full prompts, transcripts, or credentials
- Do not add comments explaining what code does — only add comments for non-obvious WHY
- Do not add `try/except Exception` catch-alls inside services — let exceptions propagate to the pipeline or exception handlers
- Do not commit `.env` files
- Do not add backwards-compatibility shims or feature flags unless explicitly requested
