#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."

HOST="${C2_HOST:-0.0.0.0}"
PORT="${C2_PORT:-8080}"

if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
fi

echo "[*] Starting C2 server on http://$HOST:$PORT"
echo "[*] Dashboard: http://127.0.0.1:$PORT"
echo "[*] API docs:  http://127.0.0.1:$PORT/docs"
echo ""
exec uvicorn server.main:app --host "$HOST" --port "$PORT" --reload
