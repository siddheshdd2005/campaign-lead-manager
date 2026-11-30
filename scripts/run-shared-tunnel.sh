#!/bin/sh
set -eu
exec ngrok http http://127.0.0.1:8002 --url https://undertake-unclamped-eastcoast.ngrok-free.dev
