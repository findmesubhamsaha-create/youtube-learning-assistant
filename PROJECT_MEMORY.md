# PROJECT_MEMORY.md — YouTube Learning Assistant AI

## Project Identity

| Field | Value |
|---|---|
| **Name** | YouTube Learning Assistant AI |
| **Goal** | Analyze YouTube videos and generate structured learning materials via OpenRouter AI |
| **Stack** | Python 3.12, FastAPI, Jinja2, Bootstrap 5, OpenRouter, Docker |
| **Phase** | Phase 2 — Core Infrastructure (COMPLETE) |
| **Last Updated** | 2026-05-30 |

---

## Current Status

**Phase 2 — Core Infrastructure: COMPLETE**

The application can now start. `uvicorn app.main:app` launches a FastAPI server with
structured logging, typed config, a complete exception hierarchy, and a live `/health`
+ `/ready` probe. All remaining phases build on top of this foundation.

---

## Completed Work

### 2026-05-30 — Phase 1: Foundation

- [x] Inspected existing repository scaffold
- [x] Defined full application architecture (layered: API → Service → Core)
- [x] Defined complete folder structure with purpose annotations
- [x] Defined coding standards (PEP 8, ruff, mypy strict, type hints required)
- [x] Defined dependency strategy (pyproject.toml + pinned requirements.txt)
- [x] Defined environment variable strategy (pydantic-settings, fail-fast at startup)
- [x] Defined logging strategy (structlog, JSON in production, dev-friendly in development)
- [x] Defined error handling strategy (custom exception hierarchy, typed HTTP error responses)
- [x] Created `PROJECT_MEMORY.md`, `CLAUDE_CONTEXT.md`, `docs/`, `.env.example`, `pyproject.toml`

### 2026-05-30 — docker-compose.yml env_file fix

- **Root cause:** `.env` file exists but is **empty** — it was created as a scaffold placeholder
  and never populated. Docker Compose loaded it successfully (no error), injected zero variables
  into the container, and pydantic raised `ValidationError: openrouter_api_key field required`.
- **Why `docker compose config` showed no environment section:** Docker Compose v2 DOES expand
  `env_file` contents into the `environment:` block in config output — but only for variables
  that actually exist in the file. An empty file produces an empty (absent) `environment:` section.
  This is correct behaviour, not a bug. It misled the diagnosis into thinking env_file wasn't working.
- **Fix 1:** Kept `env_file` as the simple list form (`- .env`). The object form (`path`/`required`)
  was briefly used but caused a regression — it requires Docker Compose v2.24.0+ and is silently
  dropped by older versions, resulting in no variables reaching the container.
  The simple list form is universally supported by all Docker Compose v2 versions.
- **Fix 2:** Corrected the healthcheck URL from `/health` to `/api/v1/health` (matching the actual route).
- **Action required by developer:** Copy `.env.example` to `.env` and set `OPENROUTER_API_KEY` to a
  real OpenRouter key. The `.env` file is gitignored and must be created manually on each machine.

### 2026-05-30 — Dockerfile simplified (uvicorn not in PATH)

- **Root cause:** `pip install --target /build/deps` installs console scripts (including `uvicorn`)
  into `/build/deps/bin/`, not `/usr/local/bin`. The stage-2 `COPY` only transferred
  `/build/deps → site-packages`, so the `bin/` scripts were silently dropped. The runtime image
  had all the Python packages but no executables in `$PATH`.
- **Fix:** Replaced the two-stage `--target` pattern with a single-stage image that runs
  `pip install --no-cache-dir .` directly. A standard install writes packages to
  `/usr/local/lib/python3.12/site-packages` and scripts to `/usr/local/bin` — both are on
  `$PATH` by default in the official `python:3.12-slim` image.
- **Trade-off:** Single-stage images are slightly larger than optimised multi-stage builds but
  are simpler to reason about and sufficient for development. Multi-stage optimisation can be
  revisited in Phase 8 (Docker & Deployment) if image size becomes a concern.

### 2026-05-30 — pyproject.toml build backend fix

- **Root cause:** `build-backend = "setuptools.backends.legacy:build"` — this path was never a stable
  public API. It was a brief internal experiment in setuptools and was subsequently removed. pip raises
  `BackendUnavailable: Cannot import 'setuptools.backends.legacy'` when it tries to invoke it.
- **Fix:** Replaced with `build-backend = "setuptools.build_meta"` — the canonical, stable PEP 517
  backend that setuptools has shipped since version 43. Works on Python 3.12 and all Docker environments.
- **No other changes required:** `requires = ["setuptools>=70", "wheel"]` is correct and unchanged.

### 2026-05-30 — Docker build fix

- **Root cause:** `Dockerfile` expected `requirements.txt` on line 6 (`COPY pyproject.toml requirements.txt ./`).
  `requirements.txt` is a pip-compile artifact defined in CLAUDE_CONTEXT.md as generated — never committed.
  It did not exist, so `docker build` failed immediately with "not found".
- **Fix:** Removed `requirements.txt` from the Dockerfile entirely. Builder stage now copies `pyproject.toml`
  and `app/` source, then runs `pip install --no-cache-dir . --target /build/deps`. No generated file needed.
- **Bonus fix:** Corrected HEALTHCHECK URL from `/health` to `/api/v1/health` to match the actual route.
- **Note:** `requirements.txt` generation via `pip-compile` remains the production pinning strategy per
  CLAUDE_CONTEXT.md — it is simply not a Docker build prerequisite. Generate it separately when pinning
  for a release.

### 2026-05-30 — Phase 2: Core Infrastructure

- [x] **`app/config.py`** — `Settings(BaseSettings)` with `@lru_cache get_settings()`; validates
  `OPENROUTER_API_KEY` non-empty; `is_production` property; app fails at import if required vars missing
- [x] **`app/logging_config.py`** — `configure_logging()` wires structlog to stdlib; dev = colorized
  `ConsoleRenderer`, production = `JSONRenderer`; `uvicorn.access` propagation suppressed
- [x] **`app/exceptions.py`** — Full hierarchy: `AppError → ConfigurationError | TranscriptError
  (NotAvailable, Disabled, VideoNotFound) | AIClientError (RateLimit, Auth, ParseError) | PipelineError`
- [x] **`app/main.py`** — `create_app()` factory; `lifespan` for startup/shutdown logging;
  exception handlers for `AppError`, `RequestValidationError`, and catch-all `Exception`;
  `_http_status()` maps subclasses to 404/403/422/429/502/500; docs disabled in production
- [x] **`app/api/v1/router.py`** — v1 aggregator with `/api/v1` prefix; health router included;
  placeholders noted for analyze (Phase 5) and web (Phase 6)
- [x] **`app/api/v1/endpoints/health.py`** — `GET /api/v1/health` (liveness) and
  `GET /api/v1/ready` (readiness) stubs; readiness will gain dependency checks in Phase 2 completion

---

## Completed Work (continued)

### 2026-05-30 — Fix: database write permission denied (appuser / root:root /app)

- **Root cause:** Container runs as `appuser`; `/app` is `root:root drwxr-xr-x`.
  Default path `learning_packages.db` resolved to `/app/learning_packages.db` — no write
  permission for `appuser`. SQLite surfaces this as `OperationalError` after the
  `mkdir` path (the parent `/app` exists, so mkdir was a no-op and the write check
  was the first real failure).

- **Fix 1 — Default path** (`config.py`): changed to `/tmp/learning_packages.db`.
  `/tmp` is always writable by all users; no Dockerfile changes required for the default.

- **Fix 2 — Fail-fast writable check** (`repository.py` `ensure_table()`):
  - `mkdir` is now wrapped in `try/except PermissionError` → `ConfigurationError`
  - `os.access(parent, os.W_OK)` check after mkdir → `ConfigurationError` with
    an actionable message (`Set DATABASE_PATH=/tmp/...`) if the directory is not writable
  - `db_path_resolved` log now includes `parent_writable=True/False`

- **Fix 3 — Persistent alternative** (`Dockerfile`): `/app/data` is created and
  `chown`-ed to `appuser` before the `USER appuser` switch.
  Set `DATABASE_PATH=/app/data/learning_packages.db` + mount a volume at `/app/data`
  for data that survives container restarts.

- **Startup log sequence (clean container, default path):**
  ```
  db_path_resolved   path="/tmp/learning_packages.db"  parent_writable=true
  startup            database_path="/tmp/learning_packages.db"  ...
  ```

### 2026-05-30 — Phase 9: Frontend UI

**Tech stack:** Next.js 15, React 19, TypeScript, TailwindCSS v3, shadcn/ui (Radix UI), Lucide icons

**Location:** `frontend/` subdirectory (separate from the FastAPI backend)

**Directory structure:**
```
frontend/
├── src/
│   ├── app/           (layout.tsx, page.tsx, globals.css)
│   ├── components/
│   │   ├── ui/        (shadcn/ui: button, card, input, badge, alert, separator, collapsible)
│   │   └── (feature:  Header, UrlInput, AnalysisCard, LearningPackageCard,
│   │                   FlashcardsCard, QuizCard, ExportButtons, ErrorCard)
│   └── lib/           (types.ts, api.ts, utils.ts)
├── package.json
├── tailwind.config.ts
├── components.json
└── .env.local.example
```

**Key design decisions:**
- Single-page app: one page component, all state in useState hooks
- Two-step workflow: Analyze → Generate (Generate button disabled until Analyze succeeds)
- Export buttons open backend URLs in new tab — Content-Disposition header triggers download
- Error mapping: ApiError codes → user-friendly messages with optional retry callback
- Dark mode: globals.css CSS variables for both light and dark themes
- API client: typed fetch wrapper in api.ts; all backend URLs read from NEXT_PUBLIC_API_URL

**Environment variable:**
  NEXT_PUBLIC_API_URL=http://localhost:8000  (default if not set)

**To run:**
  cd frontend && npm install && npm run dev
  Frontend: http://localhost:3000

### 2026-05-30 — Phase 9 addendum: Docker frontend

**Startup:** `docker compose up -d --build` — starts both backend (port 8000) and frontend (port 3000). No host-side npm install needed.

**`frontend/Dockerfile`:** `node:20-alpine`, installs deps via `npm install` inside container, runs `npm run dev`. Source bind-mounted for hot reload; `node_modules` kept in a named volume so the bind mount doesn't shadow them.

**`docker-compose.yml`** frontend service:
- `BACKEND_URL=http://app:8000` — server-side only, used by Next.js rewrites
- `WATCHPACK_POLLING=true` — polling-based file watching (required for bind mounts on Windows/WSL)
- Named volume `frontend_node_modules` — ensures container's `node_modules` survive the bind mount

**Next.js rewrite proxy** (`next.config.ts`):
- `/api/:path*` → `${BACKEND_URL}/api/:path*`
- Browser calls `localhost:3000/api/*` → Next.js server forwards to `http://app:8000/api/*`
- `BACKEND_URL` is never exposed to the browser (no NEXT_PUBLIC prefix)
- Why not `NEXT_PUBLIC_API_URL=http://app:8000`: NEXT_PUBLIC vars are baked at build time into the client bundle; the browser cannot resolve `http://app:8000` (Docker-internal hostname)

**`api.ts`** `BASE_URL` changed to `""` (empty = relative URLs) so all calls go through the rewrite proxy.

**`README.md`** written with single-command startup, endpoint table, and env var reference.

### 2026-05-30 — Phase 8: Export Engine

**Goal:** Allow users to download stored learning packages as Markdown or JSON files.

**New files:**
- `app/services/export.py` — `ExportService` with two pure static methods:
  - `to_markdown(record)` — renders full learning package with title block, executive
    summary, key takeaways, study notes, flashcards (Q+A), and quiz (options + callout)
  - `to_json(record)` — serialises the full `StoredLearningRecord` via
    `model_dump_json(indent=2)` including analysis, package, and metadata
- `app/api/v1/endpoints/export.py` — two endpoints:
  - `GET /api/v1/export/markdown/{video_id}` — returns `text/markdown` with
    `Content-Disposition: attachment; filename="{video_id}.md"`
  - `GET /api/v1/export/json/{video_id}` — returns `application/json` with
    `Content-Disposition: attachment; filename="{video_id}.json"`
  Both use `_get_record_or_404()` helper → `VideoNotFound` (404) if not in DB
- `tests/unit/services/test_export.py` — 36 synchronous unit tests across two classes

**Modified:**
- `app/api/v1/router.py` — `export.router` registered

**Key decisions:**
- `ExportService` is pure static functions: no I/O, no async, no deps to mock
- 404 handling uses the existing `VideoNotFound(TranscriptError)` exception which maps
  to 404 via `_http_status()` in `main.py` — no new exception needed
- Content-Disposition `attachment` header triggers browser download for both formats
- JSON export is the full `StoredLearningRecord` (includes analysis + metadata) rather
  than just `LearningPackage` — more useful as a backup/archive format
- OpenAPI documented via `response_class=Response` + `responses=` parameter on each
  route, including content type and Content-Disposition header description

### 2026-05-30 — Fix: sqlite3.OperationalError unable to open database file

- **Root cause:** SQLite cannot create missing parent directories. If `DATABASE_PATH`
  is set to a path whose parent doesn't exist (e.g. `/data/learning_packages.db` in a
  fresh container), `aiosqlite.connect()` raises `OperationalError` before any SQL runs.
- **Fix in `ensure_table()`:**
  1. `pathlib.Path(self._db_path).resolve()` — convert to absolute path
  2. `db_path.parent.mkdir(parents=True, exist_ok=True)` — create parent dirs idempotently
  3. Update `self._db_path` to the resolved absolute path so all subsequent connections
     use the canonical form
  4. Log `db_path_resolved` (INFO) immediately after, showing the absolute path
- **`db_path` property added** so `main.py` lifespan can log the resolved path in the
  `startup` event (not the raw config string which may be relative).

### 2026-05-30 — Phase 7: Persistence Layer

**Goal:** Avoid redundant AI calls by persisting generated learning packages to SQLite.

**New files:**
- `app/db/__init__.py` — re-exports public API
- `app/db/models.py` — `StoredLearningRecord(BaseModel)`: video_id, title, transcript_hash, analysis_result, learning_package, created_at
- `app/db/repository.py` — `LearningPackageRepository` (aiosqlite, open-per-op pattern); `RepositoryMetrics(dataclass)`; `get_repository()` singleton factory
- `app/api/v1/endpoints/learning.py` — `GET /api/v1/learning/{video_id}` — returns `StoredLearningRecord` or 404 via `VideoNotFound`
- `tests/unit/test_repository.py` — 21 unit tests using `tmp_path` (real aiosqlite, no mocks)

**Modified:**
- `app/api/v1/endpoints/learn.py` — DB check before AI; save after generation; video_id extracted first so DB is queried before any I/O
- `app/api/v1/router.py` — `learning.router` registered
- `app/main.py` — `await get_repository(settings).ensure_table()` in lifespan + `database_path` logged at startup
- `app/config.py` — `database_path: str = "learning_packages.db"`
- `.env.example` — `DATABASE_PATH` documented
- `pyproject.toml` — `aiosqlite>=0.20` added

**Key decisions:**
- DB lookup happens BEFORE fetching transcript — if the record exists, neither YouTube nor Gemini is called
- `aiosqlite` (not `asyncio.to_thread(sqlite3)`) — cleaner async API, single extra dependency
- One connection per operation — safe for asyncio; avoids shared connection state
- JSON columns (`analysis_json`, `package_json`) via `model_dump_json()`/`model_validate_json()` — no extra columns per field; schema-flexible without migrations during development
- `transcript_hash` stored for future cache invalidation; not used for cache lookup in Phase 7
- `StoredLearningRecord` is both the DB model and the GET endpoint response model — no redundant model
- Tests use real SQLite (via `tmp_path`) — no mocking of aiosqlite; catches actual serialisation bugs

### 2026-05-30 — Phase 6: Learning Material Generation

**Goal:** Transform analysed transcript content into all five learning assets in a single endpoint.

**New files:**
- `app/services/learning_generator.py` — `LearningMaterialService(provider)`:
  `generate(transcript_text, video_id, analysis)` → calls provider once with `json_object`
  format, validates via `_AILearningResponse` internal model, injects `video_id`
- `app/api/v1/endpoints/learn.py` — `POST /api/v1/learn`; two sequential AI calls in one
  `async with create_provider` block: content analysis → learning generation
- `tests/unit/services/test_learning_generator.py` — 19 unit tests across 3 classes

**Modified:**
- `app/models/responses.py` — Added `Flashcard`, `QuizQuestion`, `LearningPackage`
- `app/services/prompts.py` — Added `build_learning_messages(transcript, video_id, analysis)`;
  imports `ContentAnalysisResult` for type-safe analysis context injection
- `app/api/v1/router.py` — `learn.router` registered

**Key decisions:**
- `ContentAnalysisResult` is a required parameter to `generate()` — not optional, not cached.
  The caller (endpoint) always runs content analysis first and passes the result.
  This ensures the learning prompt is calibrated to the correct difficulty and subject.
- Both AI calls share a single `async with create_provider()` context — one connection, two calls.
- `_AILearningResponse` internal model pattern (no `video_id`) mirrors Phase 5 exactly.
- `Flashcard` and `QuizQuestion` are nested Pydantic models; if the AI omits a required field
  (e.g. `answer` in Flashcard), Pydantic raises `ValidationError` → `AIResponseParseError`.
- `study_notes` is `list[str]` — flat bullet points. Hierarchical notes can be a future refactor.

### 2026-05-30 — Phase 5: Content Intelligence

**Goal:** Analyse a transcript and produce structured metadata before any learning material generation.

**New files:**
- `app/models/requests.py` — `AnalysisRequest(youtube_url: str)`
- `app/models/responses.py` — `SafetyFlags`, `ContentAnalysisResult` (full output schema)
- `app/services/prompts.py` — `build_content_analysis_messages()` — templates isolated from logic; `CONTENT_CATEGORIES` constant
- `app/services/content_analyzer.py` — `ContentAnalysisService(provider: AIProvider)`; `analyze(text, video_id)` → calls provider with `response_format=json_object`, parses via `_AIAnalysisResponse` internal model, injects `video_id`
- `app/api/v1/endpoints/analyze.py` — `POST /api/v1/analyze`; uses `get_transcript_service` singleton (cache) + `create_provider` factory
- `tests/unit/services/test_content_analyzer.py` — 17 unit tests across 3 classes: success path, provider contract, error handling

**Updated:**
- `app/api/v1/router.py` — `analyze.router` registered

**Key decisions:**
- `video_id` is injected by the service after AI parsing — the AI never generates it
- `_AIAnalysisResponse` is an internal Pydantic model (no `video_id`) that serves as the parse target before constructing `ContentAnalysisResult`
- `difficulty` is `Literal["beginner", "intermediate", "advanced"]` — Pydantic rejects any other value and raises `AIResponseParseError`
- Prompt templates are in `prompts.py`, not in service classes — enables A/B testing and independent review
- `AIClientError` propagates untouched; only JSON/schema failures become `AIResponseParseError`

### 2026-05-30 — Phase 4 addendum: Transcript caching

**New: `app/core/cache.py`**
- `InMemoryTTLCache[T](Generic[T])` — get/set/evict_expired/clear; `stats` property returns `CacheStats`
- TTL ≤ 0: `get()` always returns None, `set()` is a no-op (clean "disabled" state)
- Logging: `cache_hit/miss/expired/set` at DEBUG; business-level events logged in the service
- Designed to be swap-friendly: same interface for a future Redis backend

**Modified: `app/core/transcript.py`**
- `TranscriptCacheStatsResponse(BaseModel)` — wraps `CacheStats` for both caches
- `_service_instance` module-level singleton; `get_transcript_service(settings)` factory
- `TranscriptService.__init__` creates `_result_cache` and `_metadata_cache` instances from `transcript_cache_ttl_seconds`
- `get_transcript()` and `get_transcript_metadata()` check cache first; store on miss
- `get_cache_stats()` method returns live stats

**Modified: `app/api/v1/endpoints/transcript.py`**
- `/test` endpoint now uses `get_transcript_service(settings)` (singleton)
- New `GET /api/v1/transcript/cache-stats` endpoint

**Modified: `app/config.py`** — `transcript_cache_ttl_seconds: int = 3600` (default 1 hour; set 0 to disable)

**Modified: `tests/unit/test_transcript.py`**
- `_reset_transcript_service` autouse fixture resets `_service_instance = None` before each test
- `settings` fixture sets `transcript_cache_ttl_seconds = 0` (disables caching for all existing tests)
- `TestTranscriptCaching` (8 tests): second-call cache hit, no-cache with TTL=0, hit/miss counts, metadata caching, zero stats before use

### 2026-05-30 — Fix: YouTubeTranscriptApi must be instantiated (instance methods)

- **Root cause:** `list(self, video_id)` and `fetch(self, video_id, ...)` are **instance methods**
  in v1.2.4.  Calling `YouTubeTranscriptApi.list(video_id)` passes `video_id` as `self` and
  raises `TypeError: list() missing required argument`.
- **Fix:** Both sync helpers now instantiate the API before calling:
  ```python
  ytt_api = YouTubeTranscriptApi()
  available = list(ytt_api.list(video_id))
  fetched = ytt_api.fetch(video_id, languages=[...])
  ```
- **Regression tests added** (`test_api_is_instantiated_for_fetch`,
  `test_api_is_instantiated_for_metadata`): patch the entire `YouTubeTranscriptApi` class,
  assert `mock_class.assert_called_once_with()` (constructor called) AND
  `mock_instance.list.assert_called_once_with(video_id)` (instance used).  If code reverts
  to class-method calls both assertions fail.

### 2026-05-30 — Fix: youtube-transcript-api 1.x API compatibility

- **Root cause:** `_fetch_transcript_sync` and `_fetch_metadata_sync` used the v0.x API
  (`list_transcripts()`, `find_transcript()`, `transcript.fetch()`) which was removed in v1.0.
  Installed version is 1.2.4.

- **v0.x → v1.x migration:**
  | Old (removed) | New (v1.x) |
  |---|---|
  | `YouTubeTranscriptApi.list_transcripts(id)` | `YouTubeTranscriptApi.list(id)` |
  | `transcript_list.find_transcript([...])` | iterate `list()` result, select by language_code |
  | `transcript.fetch()` → `list[dict]` | `YouTubeTranscriptApi.fetch(id, languages=[...])` → iterable of snippet objects |
  | `entry["text"]` | `snippet.text` (attribute access) |
  | language from `transcript.*` | language from `fetched.*` |

- **No interface changes:** `_fetch_transcript_sync` still returns `tuple[list[dict], str, str, bool]`;
  `TranscriptService` is unchanged.

- **Added `TestYouTubeTranscriptApiV1xCompatibility`** (7 tests) that patch
  `youtube_transcript_api.YouTubeTranscriptApi.list/fetch` directly to assert the correct
  v1.x signatures are used.

### 2026-05-30 — Phase 4: Transcript Extraction

- **New: `app/core/transcript.py`** — `TranscriptService` with three async methods:
  - `extract_video_id(url)` — URL parser supporting watch, short (youtu.be), embed, mobile, raw ID; rejects non-YouTube or malformed strings with `InvalidYouTubeUrl`
  - `get_transcript(video_id)` — wraps `_fetch_transcript_sync` via `asyncio.to_thread()`; joins segments, applies `max_transcript_chars` cap, sets `is_truncated`; returns `TranscriptResult`
  - `get_transcript_metadata(video_id)` — wraps `_fetch_metadata_sync`; returns `TranscriptMetadata` with available languages
  - Sync helpers are module-level so tests patch them without touching `asyncio.to_thread`
  - Exception mapping: `TranscriptsDisabled→403`, `VideoUnavailable→404`, `NoTranscriptFound→404`, URL failure→422

- **New exception: `InvalidYouTubeUrl(TranscriptError)`** added to `app/exceptions.py` — maps to 422 via the existing `TranscriptError` catch-all in `_http_status`

- **New: `app/api/v1/endpoints/transcript.py`** — `GET /api/v1/transcript/test?youtube_url=...`; returns `TranscriptTestResponse(video_id, language, transcript_length, preview)`; no AI calls

- **Updated: `app/api/v1/router.py`** — transcript router registered

- **New: `tests/unit/test_transcript.py`** — 26 unit tests across four classes:
  - `TestParseVideoId` — 12 tests covering all URL formats and failure cases
  - `TestExtractVideoId` — async wrapper tests
  - `TestGetTranscript` — 11 tests: success, text joining, truncation, segment count, all exception types
  - `TestGetTranscriptMetadata` — 4 tests: success + all exception types

- **Key architectural decision:** Transcript extraction is completely independent of the AI provider layer. `TranscriptService` has zero imports from `app.core.providers`. This allows it to be tested, debugged, and cached independently.

### 2026-05-30 — Fix: gemini_provider.py AIResponseParseError on verify

- **Root cause:** `max_output_tokens=1` was passed to `gemini-2.5-flash`, a thinking model.
  The model's internal reasoning phase (thought parts) can exhaust a 1-token budget,
  leaving zero visible output tokens.  `response.text` filters out `thought=True` parts
  and returns `None` — causing `AIResponseParseError` even though the HTTP call returned 200.
  A second bug: `response.text` was accessed outside the try/except, so a `ValueError` raised
  by the SDK (e.g. `finish_reason=SAFETY`) would propagate as an unhandled 500.

- **Fixes in `gemini_provider.py`:**
  - `_VERIFY_MAX_TOKENS = 64` — probe uses 64 tokens instead of 1; gives the model enough
    budget to emit visible output after thinking
  - `_extract_text(response)` — three-pass extraction:
      1. `response.text` (SDK, filters thought parts, guarded with try/except for ValueError)
      2. Manual non-thought part scan (same filter, explicit)
      3. Any text part (last resort; proves model ran even if all parts are thoughts)
  - `_response_debug_info(response)` — logs candidate count, finish_reason, part counts
    without exposing content
  - `_generate(..., require_content: bool)` — `False` for the probe call (HTTP 200 proves
    connectivity, content not required); `True` for actual generation
  - `_extract_text` is now called inside the guarded boundary so ValueError from `response.text`
    maps to `AIResponseParseError` instead of an unhandled 500

### 2026-05-30 — Provider abstraction layer + Gemini default

- **Trigger:** OpenRouter account-level HTTP 402 blocked all AI calls.
- **Solution:** Introduced pluggable provider pattern; Gemini becomes the default.

**New package `app/core/providers/`:**
- `base.py` — `AIProvider` ABC + `ChatMessage`, `AIHealthResponse`, `AIVerifyResult` (shared types)
- `gemini_provider.py` — `GeminiProvider` using `google-genai` async SDK; maps SDK exceptions to `AIClientError` hierarchy; handles Gemini's `system_instruction` vs role="system" difference
- `openrouter_provider.py` — `OpenRouterProvider` delegating to existing `OpenRouterClient`; no logic duplication
- `factory.py` — `create_provider(settings)` returns correct provider via `match settings.ai_provider`
- `__init__.py` — re-exports public API for clean imports

**Updated files:**
- `app/core/ai_client.py` — imports `ChatMessage`, `AIVerifyResult` from `base.py`; local `AIHealthResponse` kept as legacy (superseded)
- `app/config.py` — added `ai_provider`, `gemini_api_key`, `gemini_model`; `openrouter_api_key` now optional; cross-field `model_validator` enforces correct key is set; `active_model` property
- `app/api/v1/endpoints/ai.py` — both endpoints use `create_provider()` factory
- `app/main.py` — startup log uses `ai_provider` + `ai_model`
- `pyproject.toml` — added `google-genai>=1.0`
- `.env.example` — documented all provider config with comments

**Key design decisions:**
- `AIProvider` is an async context manager (`async with create_provider(settings) as p`)
- `aclose()` is a no-op default; `OpenRouterProvider` overrides it to close the httpx client
- Services must import from `app.core.providers` (the ABC), never from provider modules directly
- `GeminiProvider._generate()` strips `role="system"` from contents list and passes it as `system_instruction` (required by Gemini's API)
- Error mapping in `_map_gemini_error()` uses attribute inspection (`getattr(.status_code)`) to avoid hard dependency on specific SDK exception class names

### 2026-05-30 — Fix: openrouter/auto → openrouter/free (HTTP 402)

- **Root cause:** `openrouter/auto` routes to the cheapest *available* model, which can be a
  paid model when free-tier slots are full. This caused HTTP 402 (Payment Required).
- **Fix:** Replaced `openrouter/auto` with `openrouter/free` everywhere.
  `openrouter/free` is a special OpenRouter pseudo-model that routes **exclusively** to
  `:free`-tagged models. It never touches paid models; no credits are required or consumed.
- **Does `openrouter/free` require account credits?** No. A free OpenRouter account with
  API key is sufficient. No billing setup, no credits. Only rate limits apply.
- **Files changed:** `app/config.py`, `app/main.py` (startup log), `.env.example`,
  `CLAUDE_CONTEXT.md` (3 occurrences), `docs/architecture.md` (1 occurrence),
  `docs/deployment.md` (env table + health endpoint URLs corrected)
- **Verified:** grep confirms no `openrouter/auto`, `anthropic/claude-3-haiku`, or other
  paid model identifiers remain as defaults in any code or config file

### 2026-05-30 — Phase 3: Free-model routing strategy

- **Root cause of HTTP 402:** Default model was `anthropic/claude-3-haiku` — a paid model.
- **Fix:** Replaced single `OPENROUTER_MODEL` with a cascade:
  - `OPENROUTER_PRIMARY_MODEL` (default: `openrouter/auto`) — cheapest available, no cost
  - `OPENROUTER_FALLBACK_MODELS` (default: 3 `:free` tagged models) — comma-separated list parsed by `field_validator(mode="before")`
- **`_execute_with_cascade()`** — single method shared by `generate_completion()` and `verify_connectivity()`; advances to next model on retryable failures; raises immediately on auth/request errors
- **Retryable codes:** `AI_TIMEOUT`, `AI_CONNECTION_ERROR`, `AI_RATE_LIMIT`, `AI_SERVER_ERROR`
- **Non-retryable codes:** `AI_AUTH_ERROR`, `AI_FORBIDDEN`, `AI_REQUEST_ERROR`, `AI_RESPONSE_PARSE_ERROR`
- **`_parse_response` improvements:** 403 → `AIAuthError`; 500/502/503/504 → `AI_SERVER_ERROR`; 400/other 4xx → `AI_REQUEST_ERROR`; OpenRouter 200-with-error-body handling added
- **`GET /api/v1/ai/health`** — refactored to config-only check (zero API cost, always fast)
- **`GET /api/v1/ai/verify`** — new endpoint; real 1-token probe through cascade; returns winning model + latency
- **Startup log** — now emits `primary_model` and `fallback_count` instead of `model`
- **Docs updated:** `CLAUDE_CONTEXT.md` (env var table, retry policy), `docs/architecture.md` (new Model Selection section)

### 2026-05-30 — Phase 3: OpenRouter Integration

- [x] **`app/core/ai_client.py`** — `OpenRouterClient` (async context manager over `httpx.AsyncClient`):
  - `ChatMessage(BaseModel)` — typed role/content for all prompt construction
  - `AIHealthResult(BaseModel)` — typed health probe response
  - `health_check()` — minimal 1-token probe; verifies auth + model access; returns latency_ms
  - `generate_completion(messages, *, model, response_format, max_retries)` — full chat completions call
  - `_post_with_retry()` — exponential backoff (1 s, 2 s, 4 s) on `AIRateLimitError`, max 3 retries
  - `_post()` — single HTTP attempt; raises `AIClientError` on timeout/connection error
  - `_parse_response()` — maps 401→`AIAuthError`, 429→`AIRateLimitError`, 4xx/5xx→`AIClientError`,
    parse failure→`AIResponseParseError`
  - All errors propagate to the FastAPI exception handlers defined in `main.py`
- [x] **`app/api/v1/endpoints/ai.py`** — `GET /api/v1/ai/health`; creates a short-lived client
  per request; returns `AIHealthResult` JSON
- [x] **`app/api/v1/router.py`** — `ai.router` registered under `/api/v1`

## Next Steps (Phase 2 Completion → then Phase 3)

**Remaining Phase 2 item:**

6. **`app/core/transcript.py`** — `youtube-transcript-api` wrapper; normalizes errors to hierarchy

**Phase 3 (OpenRouter integration) is COMPLETE — see below.**

---

## Phase Roadmap

| Phase | Name | Description | Status |
|---|---|---|---|
| 1 | Foundation | Architecture, folder structure, planning docs | COMPLETE |
| 2 | Core Infrastructure | Config, logging, exceptions, FastAPI app, AI client, transcript client | IN PROGRESS |
| 3 | Analysis Services | content_analyzer, safety_analyzer, watch_scorer, summarizer, quiz_generator, notes_generator | PENDING |
| 4 | Pipeline Orchestration | `pipeline.py` — chains all services, handles partial failures | PENDING |
| 5 | API Endpoints | `POST /api/v1/analyze`, request/response models, validation | PENDING |
| 6 | Web UI | Jinja2 templates, Bootstrap 5, results page, loading state, error display | PENDING |
| 7 | Testing | Unit tests per service, integration tests for pipeline, API tests | PENDING |
| 8 | Docker & Deployment | Production Dockerfile, docker-compose, env docs, health checks | PENDING |

---

## Key Decisions Log

| Date | Decision | Rationale |
|---|---|---|
| 2026-05-30 | Use `pydantic-settings` for config | Type-safe env vars, fail-fast validation, no silent misconfiguration |
| 2026-05-30 | Use `structlog` for logging | Structured JSON logs for production; pairs with log aggregators |
| 2026-05-30 | Use `httpx` (async) for OpenRouter | Native async, connection pooling, retry-ready, no sync blocking |
| 2026-05-30 | Custom exception hierarchy | Decouple domain errors from HTTP layer; enables precise error handling |
| 2026-05-30 | Sequential analysis pipeline | Simplicity first; transcript → content → safety → scoring → generation |
| 2026-05-30 | `pyproject.toml` as source of truth | Modern Python packaging standard; dev/prod extras separation |
| 2026-05-30 | Versioned API prefix (`/api/v1/`) | Future-proofs API for non-breaking evolution |
| 2026-05-30 | `app = create_app()` at module level | Standard uvicorn entry-point; config validation fires at process start |
| 2026-05-30 | `_http_status()` uses isinstance chain | MRO-aware; more specific subclasses checked first; mypy-friendly |
| 2026-05-30 | Docs disabled in production | Avoids exposing API shape; toggle via `APP_ENV` |
| 2026-05-30 | structlog `ProcessorFormatter` bridging | Ensures third-party stdlib loggers (uvicorn, httpx) render identically |
| 2026-05-30 | `OpenRouterClient` as async context manager | Guarantees `httpx.AsyncClient.aclose()` is called; prevents connection leaks |
| 2026-05-30 | Exponential backoff only on `AIRateLimitError` | Other errors (auth, parse, connection) are not retryable; fail fast for them |
| 2026-05-30 | `max_tokens=1` in health probe | Minimises cost of the connectivity check; we only care about the HTTP status |
| 2026-05-30 | `_parse_response` as `@staticmethod` | No instance state needed; makes testability obvious |
| 2026-05-30 | `openrouter/free` as default primary | Routes exclusively to `:free`-tagged models; zero cost, no credits required |
| 2026-05-30 | `AIProvider` abstract base class | All services depend on the interface, not the vendor; enables provider swap with zero service changes |
| 2026-05-30 | Gemini as default provider | Free tier, no billing setup, better rate limits than OpenRouter free tier |
| 2026-05-30 | `OpenRouterProvider` wraps `OpenRouterClient` | Preserves full cascade logic without duplication; delegation over inheritance |
| 2026-05-30 | `model_validator` for credentials | Can't conditionally require fields in pydantic; cross-field validator enforces the right key is set for the active provider |
| 2026-05-30 | Transcript extraction independent of AI | Zero coupling between `TranscriptService` and provider layer; testable without API keys |
| 2026-05-30 | Module-level sync helpers for transcript | `_fetch_transcript_sync` / `_fetch_metadata_sync` are module-level, not methods — tests patch them directly without mocking `asyncio.to_thread` |
| 2026-05-30 | Deferred import of `youtube-transcript-api` | Imported inside sync helpers so the library is never loaded in tests that patch the helper |
| 2026-05-30 | Cascade shared via `_execute_with_cascade()` | Single implementation used by both `generate_completion` and `verify_connectivity` — no duplicated logic |
| 2026-05-30 | `/ai/health` is config-only, `/ai/verify` makes real call | Separate cost profile: health usable in uptime monitoring; verify is opt-in |
| 2026-05-30 | 403 mapped to `AIAuthError` (non-retryable) | API key has no access to model — same key will fail on every model in the cascade |

---

## Risk Register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| YouTube blocks transcript extraction | Medium | High | Cache transcripts; handle `TranscriptDisabled` gracefully |
| OpenRouter rate limits / quota | Medium | High | Exponential backoff in `ai_client.py`; surface errors clearly |
| AI response not parseable as JSON | Medium | Medium | Prompt engineering + response validation + retry with re-prompt |
| Long transcripts exceed token limits | High | Medium | Chunking strategy in `transcript.py`; configurable max tokens |
