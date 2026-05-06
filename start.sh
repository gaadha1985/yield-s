#!/bin/bash
# start.sh — one-command setup and run for Yield S
# Usage: ./start.sh [--dev | --docker | --stop]

set -e
MODE=${1:-"--dev"}

# SciPy / scikit-learn / SHAP ship binary wheels for CPython 3.10–3.13 only.
# Python 3.14+ often falls back to building SciPy from source, which requires gfortran
# and fails on a stock Mac unless you install gcc or use an older Python.
pick_supported_python() {
  local c mj mn
  for c in python3.13 python3.12 python3.11 python3.10 python3; do
    command -v "$c" &>/dev/null || continue
    mj=$($c -c 'import sys; print(sys.version_info[0])' 2>/dev/null) || continue
    mn=$($c -c 'import sys; print(sys.version_info[1])' 2>/dev/null) || continue
    if [ "$mj" -eq 3 ] && [ "$mn" -ge 10 ] && [ "$mn" -le 13 ] 2>/dev/null; then
      echo "$c"
      return 0
    fi
  done
  return 1
}

supported_python_error() {
  echo ""
  echo "  ERROR: No Python 3.10–3.13 found on PATH."
  echo "  Your default python3 may be 3.14+, which has no SciPy wheels yet — pip tries to compile from source and needs gfortran."
  echo ""
  echo "  Fix (recommended): install Python 3.12 via Homebrew, then recreate the venv:"
  echo "    brew install python@3.12"
  echo "    rm -rf .venv"
  echo "    export PATH=\"/opt/homebrew/opt/python@3.12/bin:/usr/local/opt/python@3.12/bin:\$PATH\""
  echo "    ./start.sh --dev"
  echo ""
  echo "  (On Apple Silicon use /opt/homebrew/... ; on Intel Macs often /usr/local/... )"
  echo "  Optional: install Fortran for source builds — brew install gcc — but using Python 3.12 is simpler."
  echo ""
}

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
  if [ -z "$PIPELINE_BASE_DIR" ] || [ "$PIPELINE_BASE_DIR" = "/path" ] || [ "$PIPELINE_BASE_DIR" = "/path/to/your/pricing-analytics" ]; then
    PIPELINE_BASE_DIR="."
    echo "  PIPELINE_BASE_DIR not set (or template value). Using project directory."
  fi
  if [ -z "$ANTHROPIC_API_KEY" ] || [ "$ANTHROPIC_API_KEY" = "sk-ant-..." ]; then
    echo "  ERROR: ANTHROPIC_API_KEY is not set in .env"
    exit 1
  fi
  echo "  ANTHROPIC_API_KEY: ...${ANTHROPIC_API_KEY: -6}"
}

if [ "$MODE" = "--docker" ]; then
  echo "=== Yield S — Docker mode ==="
  check_env
  docker compose up --build -d
  echo ""
  echo "  Frontend: http://localhost:3000"
  echo "  Backend:  http://localhost:8000"
  echo ""
  echo "  Logs: docker compose logs -f"

elif [ "$MODE" = "--stop" ]; then
  echo "=== Stopping Yield S ==="
  docker compose down
  echo "  Stopped."

elif [ "$MODE" = "--dev" ]; then
  echo "=== Yield S — Development mode ==="
  check_env

  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  cd "$SCRIPT_DIR"

  if ! command -v node &>/dev/null; then echo "node not found"; exit 1; fi

  PY_BOOT="$(pick_supported_python)" || { supported_python_error; exit 1; }
  echo "  Using Python for venv: $PY_BOOT ($($PY_BOOT -c 'import sys; print(sys.version.split()[0])'))"

  # PEP 668 (Homebrew Python): never pip install into the system interpreter — use a venv
  VENV="$SCRIPT_DIR/.venv"
  if [ -d "$VENV" ]; then
    if ! "$VENV/bin/python" -c 'import sys; sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,13) else 1)' 2>/dev/null; then
      BAD_VER="$("$VENV/bin/python" -c 'import sys; print("{}.{}".format(sys.version_info[0],sys.version_info[1]))' 2>/dev/null || echo "?")"
      echo "  Removing incompatible .venv (Python $BAD_VER; need 3.10–3.13 for SciPy binary wheels)..."
      rm -rf "$VENV"
    fi
  fi
  if [ ! -d "$VENV" ]; then
    echo "  Creating virtual environment at .venv/ (first run)..."
    "$PY_BOOT" -m venv "$VENV"
  fi
  PY="$VENV/bin/python"
  if [ ! -x "$PY" ]; then
    echo "  ERROR: $PY missing or not executable — remove .venv and re-run:"
    echo "    rm -rf .venv && ./start.sh --dev"
    exit 1
  fi

  echo "  Installing backend dependencies into .venv/..."
  "$PY" -m pip install -q --upgrade pip
  (cd backend && "$PY" -m pip install -r requirements.txt -q)

  echo "  Installing frontend dependencies..."
  (cd frontend && npm install --legacy-peer-deps --silent)

  echo ""
  echo "  Starting backend on http://localhost:8000 ..."
  echo "  Starting frontend on http://localhost:3000 ..."
  echo ""
  echo "  Press Ctrl+C to stop both servers"
  echo ""

  export PIPELINE_BASE_DIR=${PIPELINE_BASE_DIR:-.}

  (cd backend && ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY PIPELINE_BASE_DIR=$PIPELINE_BASE_DIR \
    "$PY" -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload 2>&1 | sed 's/^/[backend] /') &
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
