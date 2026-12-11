#!/usr/bin/env bash
# Thin wrapper so CI (Linux/macOS) can run the plan assertions without knowing python.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
fi
exec "$PY" tests/verify.py "$@"
