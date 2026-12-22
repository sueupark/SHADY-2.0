#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=src
SHADY_BROWSER_TEST=1 SHADY_RUN='' SHADY_PREVIEW='' "${PYTHON:-.venv/bin/python}" -m uvicorn shady.api.crosswalk:app --host 127.0.0.1 --port 8769 --no-access-log &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for i in {1..60}; do
  kill -0 "$pid"
  if curl -fsS http://127.0.0.1:8769/api/status >/dev/null 2>&1; then break; fi
  sleep .25
done
kill -0 "$pid"
cd dashboard
node check-dashboard.mjs
