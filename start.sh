#!/bin/bash
# start.sh — one-command setup and run for PriceIQ
# Usage: ./start.sh [--dev | --docker | --stop]

set -e
MODE=${1:-"--dev"}

check_env() {
  if [ ! -f .env ]; then
    echo "  No .env file found. Creating from template..."
    cp .env.template .env
    echo ""
    echo "  !! Edit .env and set your ANTHROPIC_API_KEY before continuing !!"
    echo "  !! Also set PIPELINE_BASE_DIR to your pricing-analytics project path !!"
    echo ""
    exit 1
  fi
  source .env
  if [ -z "$ANTHROPIC_API_KEY" ] || [ "$ANTHROPIC_API_KEY" = "sk-ant-..." ]; then
    echo "  ERROR: ANTHROPIC_API_KEY is not set in .env"
    exit 1
  fi
  echo "  ANTHROPIC_API_KEY: ...${ANTHROPIC_API_KEY: -6}"
}

if [ "$MODE" = "--docker" ]; then
  echo "=== PriceIQ — Docker mode ==="
  check_env
  docker compose up --build -d
  echo ""
  echo "  Frontend: http://localhost:3000"
  echo "  Backend:  http://localhost:8000"
  echo ""
  echo "  Logs: docker compose logs -f"

elif [ "$MODE" = "--stop" ]; then
  echo "=== Stopping PriceIQ ==="
  docker compose down
  echo "  Stopped."

elif [ "$MODE" = "--dev" ]; then
  echo "=== PriceIQ — Development mode ==="
  check_env

  if ! command -v python3 &>/dev/null; then echo "python3 not found"; exit 1; fi
  if ! command -v node &>/dev/null; then echo "node not found"; exit 1; fi

  echo "  Installing backend dependencies..."
  cd backend
  pip install -r requirements.txt -q
  cd ..

  echo "  Installing frontend dependencies..."
  cd frontend
  npm install --legacy-peer-deps --silent
  cd ..

  echo ""
  echo "  Starting backend on http://localhost:8000 ..."
  echo "  Starting frontend on http://localhost:3000 ..."
  echo ""
  echo "  Press Ctrl+C to stop both servers"
  echo ""

  export PIPELINE_BASE_DIR=${PIPELINE_BASE_DIR:-.}

  (cd backend && ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY PIPELINE_BASE_DIR=$PIPELINE_BASE_DIR \
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload 2>&1 | sed 's/^/[backend] /') &
  BACKEND_PID=$!

  sleep 2

  (cd frontend && BROWSER=none NODE_OPTIONS="--no-deprecation" npm start 2>&1 | sed 's/^/[frontend] /') &
  FRONTEND_PID=$!

  trap "echo '  Shutting down...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit 0" INT TERM

  wait

else
  echo "Usage: ./start.sh [--dev | --docker | --stop]"
  echo "  --dev    Run in development mode (default)"
  echo "  --docker Run with Docker Compose"
  echo "  --stop   Stop Docker containers"
  exit 1
fi
