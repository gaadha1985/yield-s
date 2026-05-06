#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
source "$SCRIPT_DIR/.env" 2>/dev/null
source "$SCRIPT_DIR/.venv/bin/activate" 2>/dev/null
trap 'kill $(jobs -p) 2>/dev/null; echo "Yield S stopped."; read -n1' EXIT
clear
echo "╔══════════════════════════════════════════════╗"
echo "║     Yield S — Starting up...                 ║"
echo "╚══════════════════════════════════════════════╝"
echo ""
echo "  Frontend: http://localhost:3000  ← Open in browser"
echo "  Backend:  http://localhost:8000"
echo ""
echo "  Press Ctrl+C to stop"
echo ""
export PIPELINE_BASE_DIR=${PIPELINE_BASE_DIR:-.}
(cd "$SCRIPT_DIR/backend" && \
  "$SCRIPT_DIR/.venv/bin/uvicorn" main:app --host 0.0.0.0 --port 8000 --reload 2>&1 | \
  sed 's/^/[backend] /') &
sleep 2
sleep 3 && open "http://localhost:3000" &
(cd "$SCRIPT_DIR/frontend" && BROWSER=none NODE_OPTIONS="--no-deprecation" npm start 2>&1 | sed 's/^/[frontend] /') &
wait
