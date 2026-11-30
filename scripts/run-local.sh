#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec .venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port "${MONYFRIEND_PORT:-8001}" --proxy-headers --forwarded-allow-ips 127.0.0.1 --no-access-log
