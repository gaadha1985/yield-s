#!/bin/bash
# PriceIQ Linux Installer & Uninstaller
# Supports: Ubuntu 20+, Debian 11+, Fedora 38+, CentOS/RHEL 8+, Arch/Manjaro
#
# Install:   chmod +x install.sh && ./install.sh
# Uninstall: ./install.sh --uninstall
# ────────────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG="$SCRIPT_DIR/install.log"
VENV="$SCRIPT_DIR/.venv"
MODE="${1:-install}"

clear
echo "╔══════════════════════════════════════════════════════════╗"
echo "║           PriceIQ — Pricing Analytics Platform           ║"
if [ "$MODE" = "--uninstall" ]; then
echo "║                  Linux Uninstaller                       ║"
else
echo "║                  Linux Installer  v1.0                   ║"
fi
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

log() { echo "  •  $1" | tee -a "$LOG"; }
ok()  { echo "  ✓  $1" | tee -a "$LOG"; }
err() { echo "  ✗  $1" | tee -a "$LOG"; }
hdr() { echo ""; echo "── $1 ──────────────────────────────────────────"; }

fmt_size() {
  local b=${1:-0}
  if   [ "$b" -ge 1073741824 ]; then printf "%.1f GB" "$(echo "scale=1; $b/1073741824" | bc)"
  elif [ "$b" -ge 1048576 ];    then printf "%.1f MB" "$(echo "scale=1; $b/1048576"    | bc)"
  elif [ "$b" -ge 1024 ];       then printf "%.1f KB" "$(echo "scale=1; $b/1024"       | bc)"
  else echo "${b} B"; fi
}

dir_size() {
  if [ -e "$1" ]; then du -sb "$1" 2>/dev/null | awk '{print $1}'; else echo 0; fi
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
  ENV_FILE="$SCRIPT_DIR/.env"
  LAUNCHER="$SCRIPT_DIR/launch.sh"
  DESKTOP_ENTRY="$HOME/.local/share/applications/priceiq.desktop"

  TOTAL=0

  show_item() {
    local path="$1" label="$2"
    if [ -e "$path" ]; then
      local sz; sz=$(dir_size "$path")
      TOTAL=$((TOTAL + sz))
      echo "  ✗  $label  ($(fmt_size $sz))"
    fi
  }

  show_item "$VENV"           ".venv/                   Python packages"
  show_item "$NM_DIR"         "frontend/node_modules/   Node packages"
  show_item "$BUILD_DIR"      "frontend/build/          Compiled React app"
  show_item "$ARTIFACTS_DIR"  "artifacts/               Charts, decks, models"
  show_item "$DB_FILE"        "pricing.duckdb           Invoice data"
  show_item "$ENV_FILE"       ".env                     API key & config"
  show_item "$LOG"            "install.log              Installation log"
  show_item "$LAUNCHER"       "launch.sh                App launcher"
  show_item "$DESKTOP_ENTRY"  "priceiq.desktop          App menu entry"

  if [ "$TOTAL" -eq 0 ]; then
    echo ""
    echo "  Nothing found — PriceIQ does not appear to be installed here."
    echo ""
    exit 0
  fi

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
  echo "       Removes: all of the above + .env  launch.sh  desktop entry"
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
      echo "  [ok] Removed: $label" >> "$LOG"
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
    remove_item "$ENV_FILE"       ".env"
    remove_item "$LOG"            "install.log"
    remove_item "$LAUNCHER"       "launch.sh"
    remove_item "$DESKTOP_ENTRY"  "priceiq.desktop"
    # Refresh desktop database if available
    command -v update-desktop-database &>/dev/null && \
      update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
  fi

  echo ""
  echo "╔══════════════════════════════════════════════════════════╗"
  echo "║              Uninstall Complete                          ║"
  echo "╠══════════════════════════════════════════════════════════╣"
  echo "  Space recovered: $(fmt_size $REMOVED)"
  echo "║                                                          ║"
  if [ "$CHOICE" -lt 3 ]; then
  echo "║  Source code and scripts are still in place.             ║"
  echo "║  To reinstall:  ./install.sh                             ║"
  else
  echo "║  PriceIQ removed. Your data/raw/ CSVs were preserved.    ║"
  echo "║  To reinstall:  ./install.sh                             ║"
  fi
  echo "╚══════════════════════════════════════════════════════════╝"
  echo ""
  exit 0
fi

# ════════════════════════════════════════════════════════════════
# INSTALL MODE
# ════════════════════════════════════════════════════════════════

set -e
echo "" > "$LOG"
log "Install started: $(date)"
log "OS: $(uname -sr)"
log "Dir: $SCRIPT_DIR"

if   [ -f /etc/os-release ]; then source /etc/os-release; DISTRO=$ID
elif [ -f /etc/redhat-release ]; then DISTRO="rhel"
else DISTRO="unknown"; fi
log "Distro: $DISTRO"

hdr "Step 1/6  System packages"

install_pkg() {
  case "$DISTRO" in
    ubuntu|debian|linuxmint|pop) sudo apt-get install -y -q "$@" >> "$LOG" 2>&1 ;;
    fedora)                      sudo dnf install -y -q "$@" >> "$LOG" 2>&1 ;;
    centos|rhel|rocky|almalinux) sudo yum install -y -q "$@" >> "$LOG" 2>&1 ;;
    arch|manjaro)                sudo pacman -S --noconfirm --quiet "$@" >> "$LOG" 2>&1 ;;
    *) log "Unknown distro — skipping system packages" ;;
  esac
}

case "$DISTRO" in
  ubuntu|debian|linuxmint|pop)
    sudo apt-get update -q >> "$LOG" 2>&1
    install_pkg curl wget git build-essential software-properties-common ;;
  fedora)    install_pkg curl wget git gcc gcc-c++ make ;;
  centos|rhel|rocky|almalinux) install_pkg curl wget git gcc gcc-c++ make ;;
  arch|manjaro) install_pkg curl wget git base-devel ;;
esac
ok "System packages ready"

hdr "Step 2/6  Python 3.13"
PY_CMD=""
for cmd in python3.13 python3.12 python3.13 python3 python; do
  if command -v "$cmd" &>/dev/null; then
    ver=$("$cmd" --version 2>&1 | grep -oP '3\.\K\d+' | head -1)
    if [ -n "$ver" ] && [ "$ver" -ge 11 ]; then PY_CMD="$cmd"; break; fi
  fi
done

if [ -z "$PY_CMD" ]; then
  log "Installing Python 3.13..."
  case "$DISTRO" in
    ubuntu|debian|linuxmint|pop)
      sudo add-apt-repository -y ppa:deadsnakes/ppa >> "$LOG" 2>&1
      sudo apt-get update -q >> "$LOG" 2>&1
      install_pkg python3.13 python3.13-venv python3.13-dev ;;
    fedora)   install_pkg python3.13 python3.13-devel ;;
    centos|rhel|rocky|almalinux)
      sudo dnf install -y epel-release >> "$LOG" 2>&1
      install_pkg python3.13 python3.13-devel ;;
    arch|manjaro) install_pkg python ;;
  esac
  PY_CMD="python3.13"
  ok "Python 3.13 installed"
else
  ok "Python: $($PY_CMD --version)"
fi

hdr "Step 3/6  Node.js 20"
NODE_OK=false
if command -v node &>/dev/null; then
  [ "$(node --version | tr -d 'v' | cut -d. -f1)" -ge 18 ] && NODE_OK=true
fi

if ! $NODE_OK; then
  log "Installing Node.js 20..."
  case "$DISTRO" in
    ubuntu|debian|linuxmint|pop)
      curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - >> "$LOG" 2>&1
      install_pkg nodejs ;;
    fedora|centos|rhel|rocky|almalinux)
      curl -fsSL https://rpm.nodesource.com/setup_22.x | sudo bash - >> "$LOG" 2>&1
      install_pkg nodejs ;;
    arch|manjaro) install_pkg nodejs npm ;;
    *) log "Install Node.js 20 manually from https://nodejs.org" ;;
  esac
  ok "Node.js installed: $(node --version)"
else
  ok "Node.js: $(node --version)"
fi

hdr "Step 4/6  Python dependencies"
log "Creating virtual environment..."
$PY_CMD -m venv "$VENV" >> "$LOG" 2>&1
log "Installing Python packages (3-5 minutes)..."
"$VENV/bin/pip" install --quiet --upgrade pip >> "$LOG" 2>&1
"$VENV/bin/pip" install --quiet -r "$SCRIPT_DIR/backend/requirements.txt" >> "$LOG" 2>&1
ok "Python packages installed"

hdr "Step 5/6  Frontend dependencies"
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

hdr "Step 6/6  Configuration"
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
  sed -i "s|^ANTHROPIC_API_KEY=.*|ANTHROPIC_API_KEY=$API_KEY|" "$SCRIPT_DIR/.env"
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
  sed -i "s|^PIPELINE_BASE_DIR=.*|PIPELINE_BASE_DIR=$PIPELINE_DIR|" "$SCRIPT_DIR/.env" || \
  echo "PIPELINE_BASE_DIR=$PIPELINE_DIR" >> "$SCRIPT_DIR/.env"
ok "Pipeline directory: $PIPELINE_DIR"

# Create launcher
cat > "$SCRIPT_DIR/launch.sh" << 'LAUNCHER'
#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
source "$SCRIPT_DIR/.env" 2>/dev/null
source "$SCRIPT_DIR/.venv/bin/activate" 2>/dev/null
trap 'echo "Stopping PriceIQ..."; kill $(jobs -p) 2>/dev/null' EXIT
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
export PIPELINE_BASE_DIR=${PIPELINE_BASE_DIR:-$SCRIPT_DIR}
(cd "$SCRIPT_DIR/backend" && \
  "$SCRIPT_DIR/.venv/bin/uvicorn" main:app --host 0.0.0.0 --port 8000 --reload 2>&1 | \
  sed 's/^/[backend] /') &
sleep 2
(cd "$SCRIPT_DIR/frontend" && BROWSER=none NODE_OPTIONS="--no-deprecation" npm start 2>&1 | sed 's/^/[frontend] /') &
sleep 4 && (xdg-open "http://localhost:3000" 2>/dev/null || true) &
wait
LAUNCHER
chmod +x "$SCRIPT_DIR/launch.sh"

# Desktop entry
DESKTOP_FILE="$HOME/.local/share/applications/priceiq.desktop"
mkdir -p "$(dirname "$DESKTOP_FILE")"
cat > "$DESKTOP_FILE" << DESKTOP
[Desktop Entry]
Version=1.0
Type=Application
Name=PriceIQ
Comment=B2B Pricing Analytics Dashboard
Exec=bash -c 'cd "$SCRIPT_DIR" && ./launch.sh'
Terminal=true
Categories=Office;Finance;
DESKTOP
chmod +x "$DESKTOP_FILE"
ok "Created launch.sh and app menu entry"

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║             Installation Complete!                       ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║                                                          ║"
echo "║  Start:     ./launch.sh                                  ║"
echo "║  Uninstall: ./install.sh --uninstall                     ║"
echo "║                                                          ║"
echo "║  Opens at:  http://localhost:3000                        ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
log "Installation complete: $(date)"

printf "  Launch PriceIQ now? (y/n): "
read -r LAUNCH_NOW
if [[ "$LAUNCH_NOW" == "y" || "$LAUNCH_NOW" == "Y" ]]; then
  exec "$SCRIPT_DIR/launch.sh"
fi
