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
