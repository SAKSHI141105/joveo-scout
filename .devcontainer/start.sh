#!/usr/bin/env bash
# Starts the API on port 8000 and the web app on port 3000. Stop both with Ctrl+C.
# Add --demo to try it with made-up postings and no API keys.
set -euo pipefail

if [ "${1:-}" = "--demo" ]; then
  export DEMO_MODE=true
  echo "Demo mode: made-up postings, not real job market data."
fi

cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:$PATH"

(cd backend && exec uv run uvicorn --factory scout.api.app:app_factory --host 0.0.0.0 --port 8000) &
api=$!
trap 'kill "$api" 2>/dev/null || true' EXIT INT TERM

cd frontend
npx next dev --hostname 0.0.0.0 --port 3000
