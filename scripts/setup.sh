#!/usr/bin/env bash
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

[ -f backend/.env ] || cp backend/.env.example backend/.env
[ -f frontend/.env ] || cp frontend/.env.example frontend/.env
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt

cd "$REPO_ROOT/frontend"
if [ -f package-lock.json ]; then npm ci; else npm install; fi
npx playwright install chromium

cd "$REPO_ROOT/backend"
../.venv/bin/python -m app.migrate
../.venv/bin/python -m app.data.seed --reset
../.venv/bin/python -m app.ml.train
echo "Setup complete. Start with ./scripts/run.sh"
