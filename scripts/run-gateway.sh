#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec .venv/bin/uvicorn backend.app.gateway:app --host 127.0.0.1 --port 8002 --no-access-log
