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

## Next Steps (Phase 2 Completion → then Phase 3)

**Remaining Phase 2 items:**

5. **`app/core/ai_client.py`** — async httpx OpenRouter wrapper; retry on `AIRateLimitError`
6. **`app/core/transcript.py`** — `youtube-transcript-api` wrapper; normalizes errors to hierarchy

**Then Phase 3 — Analysis Services (6 service classes)**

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

---

## Risk Register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| YouTube blocks transcript extraction | Medium | High | Cache transcripts; handle `TranscriptDisabled` gracefully |
| OpenRouter rate limits / quota | Medium | High | Exponential backoff in `ai_client.py`; surface errors clearly |
| AI response not parseable as JSON | Medium | Medium | Prompt engineering + response validation + retry with re-prompt |
| Long transcripts exceed token limits | High | Medium | Chunking strategy in `transcript.py`; configurable max tokens |
