#!/usr/bin/env bash
# Runs once when the Codespace is created: installs uv, the backend and the frontend.
# Keys come from Codespaces secrets as environment variables, so no .env file is needed.
set -euo pipefail

cd "$(dirname "$0")/.."

pip install --user --quiet uv
export PATH="$HOME/.local/bin:$PATH"

(cd backend && uv sync)

# The browser reaches the API through the web app's own address, so the app proxies /api.
if [ ! -f frontend/.env.local ]; then
  printf 'NEXT_PUBLIC_API_URL=\nAPI_PROXY_TARGET=http://localhost:8000\n' > frontend/.env.local
fi
(cd frontend && npm ci --no-audit --no-fund)

echo "Ready. Start the API and web app with: bash .devcontainer/start.sh"
