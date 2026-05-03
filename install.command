#!/bin/bash
# PriceIQ macOS Installer & Uninstaller
# Double-click in Finder to install, or run: ./install.command --uninstall
# ─────────────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG="$SCRIPT_DIR/install.log"
VENV="$SCRIPT_DIR/.venv"
MODE="${1:-install}"

trap 'echo ""; echo "Press any key to close..."; read -n1' EXIT

clear
echo "╔══════════════════════════════════════════════════════════╗"
echo "║           PriceIQ — Pricing Analytics Platform           ║"
if [ "$MODE" = "--uninstall" ]; then
echo "║                  macOS Uninstaller                       ║"
else
echo "║                  macOS Installer  v1.0                   ║"
fi
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

log() { echo "  •  $1" | tee -a "$LOG"; }
ok()  { echo "  ✓  $1" | tee -a "$LOG"; }
err() { echo "  ✗  $1" | tee -a "$LOG"; }
hdr() { echo ""; echo "── $1 ──────────────────────────────────────────"; }

fmt_size() {
  local bytes=$1
  if   [ "$bytes" -ge 1073741824 ]; then echo "$(echo "scale=1; $bytes/1073741824" | bc) GB"
  elif [ "$bytes" -ge 1048576 ];    then echo "$(echo "scale=1; $bytes/1048576"    | bc) MB"
  elif [ "$bytes" -ge 1024 ];       then echo "$(echo "scale=1; $bytes/1024"       | bc) KB"
  else echo "${bytes} B"; fi
}

dir_size() {
  if [ -e "$1" ]; then
    du -sb "$1" 2>/dev/null | awk '{print $1}' || echo 0
  else echo 0; fi
}

# ════════════════════════════════════════════════════════════════
# UNINSTALL MODE
# ════════════════════════════════════════════════════════════════
if [ "$MODE" = "--uninstall" ]; then

  hdr "Scanning installed files"

  NM_DIR="$SCRIPT_DIR/frontend/node_modules"
  BUILD_DIR="$SCRIPT_DIR/frontend/build"
  ARTIFACTS_DIR="$SCRIPT_DIR/artifacts"
  DB_FILE="$SCRIPT_DIR/pricing.duckdb"
  LAUNCHER="$SCRIPT_DIR/Launch PriceIQ.command"

  TOTAL=0
  show_item() {
    local path="$1" label="$2"
    if [ -e "$path" ]; then
      local sz; sz=$(dir_size "$path")
      TOTAL=$((TOTAL + sz))
      local sz_fmt; sz_fmt=$(fmt_size "$sz")
      echo "  ✗  $label  ($sz_fmt)"
    fi
  }

  show_item "$VENV"          ".venv/                   Python packages"
  show_item "$NM_DIR"        "frontend/node_modules/   Node packages"
  show_item "$BUILD_DIR"     "frontend/build/          Compiled React app"
  show_item "$ARTIFACTS_DIR" "artifacts/               Charts, decks, models"
  show_item "$DB_FILE"       "pricing.duckdb           Invoice data"
  show_item "$SCRIPT_DIR/.env" ".env                   API key & config"
  show_item "$LAUNCHER"      "Launch PriceIQ.command   App launcher"
  show_item "$SCRIPT_DIR/launch.sh" "launch.sh         App launcher"

  echo ""
  echo "  Total size: $(fmt_size $TOTAL)"
  echo ""

  hdr "Choose uninstall scope"
  echo ""
  echo "  [1]  Packages only"
  echo "       Removes: .venv/  node_modules/  build/"
  echo "       Keeps:   source code, .env, pipeline outputs, CSVs"
  echo ""
  echo "  [2]  Packages + pipeline outputs"
  echo "       Removes: everything above + artifacts/  pricing.duckdb"
  echo "       Keeps:   source code, .env, data/raw/ CSVs"
  echo ""
  echo "  [3]  Full uninstall"
  echo "       Removes: all of the above + .env  launchers"
  echo "       Keeps:   source code and scripts only"
  echo "       Note:    data/raw/ CSV files are ALWAYS preserved"
  echo ""
  echo "  [0]  Cancel"
  echo ""
  printf "  Enter choice (0/1/2/3): "
  read -r CHOICE

  if [ "$CHOICE" = "0" ] || [ -z "$CHOICE" ]; then
    echo ""; echo "  Uninstall cancelled. Nothing removed."; echo ""; exit 0
  fi

  if [[ ! "$CHOICE" =~ ^[1-3]$ ]]; then
    echo "  Invalid choice. Cancelled."; exit 1
  fi

  echo ""
  printf "  Type  yes  to confirm: "
  read -r CONFIRM
  if [ "$CONFIRM" != "yes" ]; then
    echo ""; echo "  Uninstall cancelled. Nothing removed."; echo ""; exit 0
  fi

  hdr "Removing files"
  REMOVED=0

  remove_item() {
    local path="$1" label="$2"
    if [ -e "$path" ]; then
      local sz; sz=$(dir_size "$path")
      rm -rf "$path"
      REMOVED=$((REMOVED + sz))
      ok "Removed: $label"
    fi
  }

  # Scope 1: always
  remove_item "$VENV"      ".venv/"
  remove_item "$NM_DIR"    "frontend/node_modules/"
  remove_item "$BUILD_DIR" "frontend/build/"

  # Scope 2+
  if [ "$CHOICE" -ge 2 ]; then
    remove_item "$ARTIFACTS_DIR" "artifacts/"
    remove_item "$DB_FILE"       "pricing.duckdb"
  fi

  # Scope 3
  if [ "$CHOICE" -ge 3 ]; then
    remove_item "$SCRIPT_DIR/.env"  ".env"
    remove_item "$LOG"              "install.log"
    remove_item "$LAUNCHER"         "Launch PriceIQ.command"
    remove_item "$SCRIPT_DIR/launch.sh" "launch.sh"
    # Remove macOS application entry if present
    rm -f "$HOME/.local/share/applications/priceiq.desktop" 2>/dev/null || true
  fi

  echo ""
  echo "╔══════════════════════════════════════════════════════════╗"
  echo "║              Uninstall Complete                          ║"
  echo "╠══════════════════════════════════════════════════════════╣"
  echo "║  Space recovered: $(fmt_size $REMOVED)                               "
  echo "║                                                          ║"
  if [ "$CHOICE" -lt 3 ]; then
  echo "║  Source code and scripts are still in place.             ║"
  echo "║  To reinstall:  ./install.command                        ║"
  else
  echo "║  PriceIQ removed. CSV data in data/raw/ preserved.       ║"
  echo "║  To reinstall:  ./install.command                        ║"
  fi
  echo "╚══════════════════════════════════════════════════════════╝"
  echo ""
  exit 0
fi

# ════════════════════════════════════════════════════════════════
# INSTALL MODE
# ════════════════════════════════════════════════════════════════

echo "" > "$LOG"
log "Install started: $(date)"

hdr "Step 1/6  System tools"
if ! xcode-select -p &>/dev/null; then
  log "Installing Xcode Command Line Tools..."
  xcode-select --install 2>/dev/null || true
  log "Complete the dialog, then re-run this installer."
  exit 0
else
  ok "Xcode CLI tools present"
fi

hdr "Step 2/6  Homebrew"
if ! command -v brew &>/dev/null; then
  log "Installing Homebrew (2-3 minutes)..."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" >> "$LOG" 2>&1
  eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null || /usr/local/bin/brew shellenv 2>/dev/null)"
  ok "Homebrew installed"
else
  ok "Homebrew: $(brew --version | head -1)"
fi

hdr "Step 3/6  Python 3.13"
if ! command -v python3.13 &>/dev/null; then
  log "Installing Python 3.13..."
  brew install python@3.13 >> "$LOG" 2>&1
  ok "Python 3.13 installed"
else
  ok "Python 3.13: $(python3.13 --version)"
fi

hdr "Step 4/6  Node.js 20"
if ! command -v node &>/dev/null || [[ "$(node --version | cut -d. -f1 | tr -d 'v')" -lt 18 ]]; then
  log "Installing Node.js 20..."
  brew install node@22 >> "$LOG" 2>&1
  ok "Node.js installed"
else
  ok "Node.js: $(node --version)"
fi

hdr "Step 5/6  Python dependencies"
log "Creating virtual environment..."
python3.13 -m venv "$VENV" >> "$LOG" 2>&1
source "$VENV/bin/activate"
log "Installing Python packages (3-5 minutes)..."
pip install --quiet --upgrade pip >> "$LOG" 2>&1
pip install --quiet -r "$SCRIPT_DIR/backend/requirements.txt" >> "$LOG" 2>&1
ok "Python packages installed"

hdr "Step 6/6  Frontend dependencies"
log "Cleaning any existing node_modules..."
rm -rf "$SCRIPT_DIR/frontend/node_modules" "$SCRIPT_DIR/frontend/package-lock.json"
log "Installing frontend packages (2-3 minutes)..."
cd "$SCRIPT_DIR/frontend"
npm install >> "$LOG" 2>&1
cd "$SCRIPT_DIR"
if [ ! -f "$SCRIPT_DIR/frontend/node_modules/.bin/vite" ]; then
  err "vite not found after npm install. Check install.log for errors."
  exit 1
fi
ok "Node packages installed"

hdr "Configuration"
if [ ! -f "$SCRIPT_DIR/.env" ]; then
  cp "$SCRIPT_DIR/.env.template" "$SCRIPT_DIR/.env"
  log "Created .env file"
fi

echo ""
echo "  ┌─────────────────────────────────────────────────────────┐"
echo "  │  Anthropic API key needed                               │"
echo "  │  Get yours at: console.anthropic.com → API Keys         │"
echo "  └─────────────────────────────────────────────────────────┘"
echo ""
printf "  Enter your Anthropic API key (sk-ant-...): "
read -r API_KEY
if [[ "$API_KEY" == sk-ant-* ]]; then
  sed -i '' "s|^ANTHROPIC_API_KEY=.*|ANTHROPIC_API_KEY=$API_KEY|" "$SCRIPT_DIR/.env" 2>/dev/null || \
    echo "ANTHROPIC_API_KEY=$API_KEY" >> "$SCRIPT_DIR/.env"
  ok "API key saved"
else
  log "API key skipped — edit .env manually"
fi

echo ""
printf "  Pipeline project path (Enter for current dir): "
read -r PIPELINE_DIR
PIPELINE_DIR="${PIPELINE_DIR:-$SCRIPT_DIR}"
PIPELINE_DIR="${PIPELINE_DIR/#\~/$HOME}"
grep -q "^PIPELINE_BASE_DIR=" "$SCRIPT_DIR/.env" && \
  sed -i '' "s|^PIPELINE_BASE_DIR=.*|PIPELINE_BASE_DIR=$PIPELINE_DIR|" "$SCRIPT_DIR/.env" || \
  echo "PIPELINE_BASE_DIR=$PIPELINE_DIR" >> "$SCRIPT_DIR/.env"
ok "Pipeline directory: $PIPELINE_DIR"

hdr "Creating launchers"

cat > "$SCRIPT_DIR/Launch PriceIQ.command" << 'LAUNCHER'
#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
source "$SCRIPT_DIR/.env" 2>/dev/null
source "$SCRIPT_DIR/.venv/bin/activate" 2>/dev/null
trap 'kill $(jobs -p) 2>/dev/null; echo "PriceIQ stopped."; read -n1' EXIT
clear
echo "╔══════════════════════════════════════════════╗"
echo "║     PriceIQ — Starting up...                 ║"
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
LAUNCHER
chmod +x "$SCRIPT_DIR/Launch PriceIQ.command"
ok "Created: 'Launch PriceIQ.command'"

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║             Installation Complete!                       ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║                                                          ║"
echo "║  Start:     Double-click 'Launch PriceIQ.command'        ║"
echo "║  Uninstall: ./install.command --uninstall                ║"
echo "║                                                          ║"
echo "║  Opens at:  http://localhost:3000                        ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
log "Installation complete: $(date)"

printf "  Launch PriceIQ now? (y/n): "
read -r LAUNCH_NOW
if [[ "$LAUNCH_NOW" == "y" || "$LAUNCH_NOW" == "Y" ]]; then
  open "$SCRIPT_DIR/Launch PriceIQ.command"
fi
