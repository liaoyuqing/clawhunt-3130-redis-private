#!/usr/bin/env bash
# Thin wrapper around tests/conn_test.py.
# Required env: REDIS_HOST, REDIS_PASSWORD (REDIS_PORT / REDIS_DB / REDIS_CLI optional).
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
fi
exec "$PY" tests/conn_test.py
