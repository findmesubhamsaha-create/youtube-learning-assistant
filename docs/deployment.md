# Deployment Guide — YouTube Learning Assistant AI

## Local Development

### Prerequisites

- Python 3.12+
- Docker Desktop (optional, for container-based dev)

### Setup

```bash
# Clone and enter the repo
git clone <repo-url>
cd youtube-learning-assistant

# Create virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Install dependencies (dev extras)
pip install -e ".[dev]"

# Copy and configure environment
cp .env.example .env
# Edit .env — set OPENROUTER_API_KEY at minimum
```

### Run Dev Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

App available at: `http://localhost:8000`

---

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPENROUTER_API_KEY` | **Yes** | — | OpenRouter API key (free account sufficient) |
| `OPENROUTER_PRIMARY_MODEL` | No | `openrouter/free` | First model tried; `openrouter/free` routes only to free-tier models |
| `OPENROUTER_FALLBACK_MODELS` | No | 3 free models | Comma-separated list tried in order after primary fails |
| `OPENROUTER_BASE_URL` | No | `https://openrouter.ai/api/v1` | Override base URL |
| `APP_ENV` | No | `development` | `development` or `production` |
| `LOG_LEVEL` | No | `INFO` | Log verbosity |
| `MAX_TRANSCRIPT_CHARS` | No | `50000` | Transcript truncation cap |
| `REQUEST_TIMEOUT_SECONDS` | No | `60` | OpenRouter HTTP timeout |

---

## Docker

### Build and Run (Single Container)

```bash
docker build -t youtube-learning-assistant .
docker run -p 8000:8000 --env-file .env youtube-learning-assistant
```

### Docker Compose

```bash
# Start
docker compose up --build

# Stop
docker compose down
```

### Environment for Docker

Pass secrets via `--env-file .env` or Docker secrets — never bake them into the image.

---

## Production Dockerfile (Target Design)

The production Dockerfile uses a two-stage build:

1. **Builder stage** — installs dependencies into a virtual environment
2. **Runtime stage** — copies only the venv and app code; no build tools in the final image

Key production settings:
- `APP_ENV=production` → JSON structured logging
- `LOG_LEVEL=INFO`
- Uvicorn with multiple workers: `--workers 2 --worker-class uvicorn.workers.UvicornWorker`
- Health check on `/health` for container orchestration

---

## Health Checks

| Endpoint | Purpose | Check Type |
|---|---|---|
| `GET /api/v1/health` | Liveness — is the process running? | No external checks |
| `GET /api/v1/ready` | Readiness — is it configured correctly? | Validates settings |
| `GET /api/v1/ai/health` | AI config check — are models configured? | No API call |
| `GET /api/v1/ai/verify` | AI connectivity — can we reach OpenRouter? | Makes a real 1-token API call |

Configure your load balancer or orchestrator to:
- Route traffic only when `/api/v1/ready` returns 200
- Restart the container if `/api/v1/health` fails repeatedly
