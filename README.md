# YouTube Learning Assistant AI

Transform any YouTube video into structured learning materials using AI.

---

## Quick Start

```bash
# 1. Copy environment file and add your API key
cp .env.example .env
# Edit .env — set GEMINI_API_KEY (or OPENROUTER_API_KEY if using OpenRouter)

# 2. Start both backend and frontend with one command
docker compose up -d --build
```

| Service  | URL                     |
|----------|-------------------------|
| Frontend | http://localhost:3000   |
| Backend  | http://localhost:8000   |
| API Docs | http://localhost:8000/docs |

No manual `npm install` or `pip install` required — Docker handles all dependencies.

---

## How It Works

1. **Paste a YouTube URL** into the input field
2. Click **Analyze** — extracts the transcript and produces content metadata
   (title, category, difficulty, topics, safety flags)
3. Click **Generate Learning Material** — runs two AI calls to produce:
   - Executive summary
   - Key takeaways
   - Study notes
   - Flashcards (with show/hide toggle)
   - 5-question quiz
4. Use **Export Markdown** or **Export JSON** to download the package

Results for a video are cached in SQLite; repeat requests return instantly.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/analyze` | Content intelligence metadata |
| `POST` | `/api/v1/learn` | Generate full learning package |
| `GET`  | `/api/v1/learning/{video_id}` | Retrieve stored record |
| `GET`  | `/api/v1/export/markdown/{video_id}` | Download as Markdown |
| `GET`  | `/api/v1/export/json/{video_id}` | Download as JSON |

---

## Environment Variables

```bash
# Required — pick one provider
AI_PROVIDER=gemini          # or: openrouter
GEMINI_API_KEY=             # Google AI Studio key
OPENROUTER_API_KEY=         # OpenRouter key (if AI_PROVIDER=openrouter)

# Optional
GEMINI_MODEL=gemini-2.5-flash
DATABASE_PATH=/tmp/learning_packages.db
LOG_LEVEL=INFO
APP_ENV=development
```

---

## Development (without Docker)

```bash
# Backend
pip install -e ".[dev]"
cp .env.example .env  # fill in your API key
uvicorn app.main:app --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```
