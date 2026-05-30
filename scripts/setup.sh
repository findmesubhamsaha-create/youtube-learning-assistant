#!/usr/bin/env bash
set -euo pipefail

echo "==> Creating virtual environment..."
python3.12 -m venv .venv

echo "==> Activating and installing dependencies..."
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev]"

echo "==> Copying .env.example to .env (if not present)..."
if [ ! -f .env ]; then
  cp .env.example .env
  echo "    Created .env — set OPENROUTER_API_KEY before running the app."
fi

echo "==> Done. Run: source .venv/bin/activate && bash scripts/run_dev.sh"
