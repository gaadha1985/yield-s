#!/usr/bin/env python3
"""
Yield S Universal Installer, Launcher & Uninstaller
Works on macOS, Windows, and Linux.
Requires Python 3.8+ (already installed on most systems).

Usage:
    python install.py             -- full install
    python install.py --launch    -- skip install, just launch
    python install.py --check     -- check what's installed
    python install.py --uninstall -- remove Yield S from this machine
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

SCRIPT_DIR = Path(__file__).parent.resolve()
LOG_FILE   = SCRIPT_DIR / "install.log"
VENV_DIR   = SCRIPT_DIR / ".venv"
ENV_FILE   = SCRIPT_DIR / ".env"
MIN_PY     = (3, 11)
MIN_NODE   = 18

OS     = platform.system()
IS_MAC = OS == "Darwin"
IS_WIN = OS == "Windows"
IS_LIN = OS == "Linux"

# ── Terminal colours ──────────────────────────────────────────────
def _c(code, text): return f"\033[{code}m{text}\033[0m" if not IS_WIN else text
def green(t):  return _c("32", t)
def cyan(t):   return _c("36", t)
def yellow(t): return _c("33", t)
def red(t):    return _c("31", t)
def bold(t):   return _c("1",  t)

def log(msg, level="info"):
    prefix = {"info": "  •", "ok": "  ✓", "err": "  ✗", "hdr": "\n──"}[level]
    colour = {"info": str, "ok": green, "err": red, "hdr": cyan}[level]
    print(colour(f"{prefix}  {msg}"))
    try:
        with open(LOG_FILE, "a") as f:
            f.write(f"[{level}] {msg}\n")
    except Exception:
        pass

def hdr(title):
    print()
    print(cyan(f"── {title} {'─' * max(0, 46 - len(title))}"))

def banner(subtitle="Universal Installer  v1.0"):
    print()
    print(bold("╔══════════════════════════════════════════════════════════╗"))
    print(bold("║           Yield S — Pricing Analytics Platform           ║"))
    print(bold(f"║             {subtitle:<44}║"))
    print(bold("╚══════════════════════════════════════════════════════════╝"))
    print(f"  Platform: {OS} · Python {sys.version.split()[0]}")

def run(cmd, *, capture=True, cwd=None, env=None):
    result = subprocess.run(
        cmd, shell=isinstance(cmd, str),
        capture_output=capture, text=True,
        cwd=cwd or SCRIPT_DIR, env=env
    )
    return result.returncode, result.stdout, result.stderr

def run_ok(cmd, *, cwd=None):
    rc, out, err = run(cmd, cwd=cwd)
    if rc != 0:
        raise RuntimeError(f"Command failed:\n  cmd: {cmd}\n  stderr: {err[-400:]}")
    return out

def size_of(path: Path) -> int:
    """Return total byte size of a file or directory tree."""
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    total = 0
    try:
        for f in path.rglob("*"):
            if f.is_file():
                try:
                    total += f.stat().st_size
                except Exception:
                    pass
    except Exception:
        pass
    return total

def fmt_size(b: int) -> str:
    if b >= 1_073_741_824: return f"{b / 1_073_741_824:.1f} GB"
    if b >= 1_048_576:     return f"{b / 1_048_576:.1f} MB"
    if b >= 1_024:         return f"{b / 1_024:.1f} KB"
    return f"{b} B"

# ── Dependency checks ─────────────────────────────────────────────

def find_python() -> Optional[str]:
    candidates = (
        ["python3.13", "python3", "python",
         r"C:\Python311\python.exe",
         rf"C:\Users\{os.getenv('USERNAME','')}\AppData\Local\Programs\Python\Python311\python.exe"]
        if IS_WIN else
        ["python3.13", "python3.12", "python3.13", "python3", "python"]
    )
    for c in candidates:
        try:
            rc, out, _ = run([c, "--version"])
            if rc == 0:
                parts = out.strip().split()[-1].split(".")
                if int(parts[0]) >= 3 and int(parts[1]) >= 13:
                    return c
        except Exception:
            continue
    return None

def find_node() -> bool:
    try:
        rc, out, _ = run(["node", "--version"])
        if rc == 0:
            return int(out.strip().lstrip("v").split(".")[0]) >= MIN_NODE
    except Exception:
        pass
    return False

def install_python():
    log("Python 3.13+ not found.", "err")
    if IS_MAC:
        log("Run in Terminal:  brew install python@3.13", "hdr")
        log("Then re-run:      python3.13 install.py")
    elif IS_WIN:
        log("Download Python 3.13:", "hdr")
        log("  https://www.python.org/downloads/release/python-3119/")
        log("Tick 'Add Python to PATH', then re-run install.py")
        try:
            import webbrowser
            webbrowser.open("https://www.python.org/downloads/release/python-3119/")
        except Exception:
            pass
    else:
        log("Ubuntu/Debian:  sudo apt install python3.13 python3.13-venv", "hdr")
        log("Fedora:         sudo dnf install python3.13")
        log("Arch:           sudo pacman -S python")
    sys.exit(1)

def install_node():
    log("Node.js 18+ not found — attempting auto-install...", "info")
    if IS_MAC:
        try:
            run_ok("brew install node@22"); return
        except Exception:
            pass
        log("Run:  brew install node@22", "hdr")
    elif IS_WIN:
        log("Download Node.js 20 LTS:  https://nodejs.org/en/download/", "hdr")
        try:
            import webbrowser; webbrowser.open("https://nodejs.org/en/download/")
        except Exception:
            pass
    else:
        distro = ""
        try:
            with open("/etc/os-release") as f:
                for line in f:
                    if line.startswith("ID="):
                        distro = line.split("=")[1].strip().strip('"')
        except Exception:
            pass
        if distro in ("ubuntu", "debian", "linuxmint", "pop"):
            try:
                run_ok("curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -")
                run_ok("sudo apt-get install -y nodejs")
                return
            except Exception:
                pass
        log("Install Node.js 20:  https://nodejs.org/en/download/", "hdr")
    log("Then re-run install.py", "info")
    sys.exit(1)

# ── Install steps ─────────────────────────────────────────────────

def step_venv(py_cmd: str):
    hdr("Step 1/4  Python virtual environment")
    if VENV_DIR.exists():
        log(f"Virtual environment already exists", "ok")
        return
    log("Creating virtual environment...")
    run_ok([py_cmd, "-m", "venv", str(VENV_DIR)])
    log("Virtual environment created", "ok")

def step_pip():
    hdr("Step 2/4  Python packages  (3-5 min)")
    pip = str(VENV_DIR / ("Scripts/pip.exe" if IS_WIN else "bin/pip"))
    req = SCRIPT_DIR / "backend" / "requirements.txt"
    if not req.exists():
        raise FileNotFoundError(f"requirements.txt not found at {req}")
    log("Upgrading pip...")
    run_ok([pip, "install", "--quiet", "--upgrade", "pip"])
    log("Installing packages (a few minutes)...")
    run_ok([pip, "install", "--quiet", "-r", str(req)])
    log("Python packages installed", "ok")

def step_npm():
    import shutil as _shutil
    hdr("Step 3/4  Frontend packages  (2-3 min)")
    fe_dir = SCRIPT_DIR / "frontend"
    if not fe_dir.exists():
        log("frontend/ directory not found — skipping", "info")
        return

    # Always do a clean install to avoid partial-state issues
    nm = fe_dir / "node_modules"
    pl = fe_dir / "package-lock.json"
    if nm.exists():
        log("Cleaning existing node_modules...")
        _shutil.rmtree(nm)
    if pl.exists():
        pl.unlink()

    log("Installing all frontend packages (2-3 minutes)...")
    run_ok(["npm", "install"], cwd=fe_dir)

    # Verify vite installed correctly
    vite_bin = fe_dir / "node_modules" / ".bin" / "vite"
    if not vite_bin.exists():
        raise RuntimeError(
            "vite not found after npm install. "
            "Try running: npm install in the frontend/ directory."
        )
    log("Frontend packages installed", "ok")


def step_config():
    hdr("Step 4/4  Configuration")
    if not ENV_FILE.exists():
        template = SCRIPT_DIR / ".env.template"
        shutil.copy(template, ENV_FILE) if template.exists() else \
            ENV_FILE.write_text("ANTHROPIC_API_KEY=sk-ant-...\nPIPELINE_BASE_DIR=.\n")
        log("Created .env file")

    env = {}
    for line in ENV_FILE.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()

    if not env.get("ANTHROPIC_API_KEY", "").startswith("sk-ant-") or \
       env.get("ANTHROPIC_API_KEY") == "sk-ant-...":
        print()
        print(yellow("  ┌──────────────────────────────────────────────────┐"))
        print(yellow("  │  Anthropic API key needed                        │"))
        print(yellow("  │  Get yours: console.anthropic.com → API Keys     │"))
        print(yellow("  └──────────────────────────────────────────────────┘"))
        print()
        api_key = input("  Enter Anthropic API key (sk-ant-...): ").strip()
        if api_key.startswith("sk-ant-"):
            env["ANTHROPIC_API_KEY"] = api_key
            log("API key saved", "ok")
        else:
            log("API key skipped — edit .env manually later", "info")

    if env.get("PIPELINE_BASE_DIR", ".") in (".", "/path/to/your/pricing-analytics", ""):
        print()
        d = input(f"  Pipeline project path (Enter = {SCRIPT_DIR}): ").strip()
        env["PIPELINE_BASE_DIR"] = os.path.expanduser(d) if d else str(SCRIPT_DIR)
        log(f"Pipeline directory: {env['PIPELINE_BASE_DIR']}", "ok")

    ENV_FILE.write_text("# Yield S configuration\n" +
                        "".join(f"{k}={v}\n" for k, v in env.items()))

# ── Launcher ──────────────────────────────────────────────────────

def launch():
    env_vars = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                env_vars[k.strip()] = v.strip()

    api_key      = env_vars.get("ANTHROPIC_API_KEY", "")
    pipeline_dir = env_vars.get("PIPELINE_BASE_DIR", str(SCRIPT_DIR))

    if not api_key.startswith("sk-ant-"):
        log("ANTHROPIC_API_KEY not set — edit .env before using the pipeline", "err")

    uvicorn  = str(VENV_DIR / ("Scripts/uvicorn.exe" if IS_WIN else "bin/uvicorn"))
    full_env = {**os.environ, **env_vars, "PIPELINE_BASE_DIR": pipeline_dir}

    print()
    print(bold("╔══════════════════════════════════════════════╗"))
    print(bold("║       Yield S — Starting up...               ║"))
    print(bold("╚══════════════════════════════════════════════╝"))
    print()
    print(f"  Backend:  {cyan('http://localhost:8000')}")
    print(f"  Frontend: {green('http://localhost:3000')}  ← open in browser")
    print()
    print("  Press Ctrl+C to stop")
    print()

    be_proc = subprocess.Popen(
        [uvicorn, "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"],
        cwd=SCRIPT_DIR / "backend", env=full_env
    )
    time.sleep(2)
    fe_proc = subprocess.Popen(
        ["npm", "start"], cwd=SCRIPT_DIR / "frontend",
        env={**full_env, "BROWSER": "none", "NODE_OPTIONS": "--no-deprecation"}
    )

    import threading
    def open_browser():
        time.sleep(6)
        try:
            import webbrowser; webbrowser.open("http://localhost:3000")
        except Exception:
            pass
    threading.Thread(target=open_browser, daemon=True).start()

    try:
        be_proc.wait()
    except KeyboardInterrupt:
        print("\n  Shutting down...")
        be_proc.terminate(); fe_proc.terminate()
        be_proc.wait(); fe_proc.wait()
        print("  Yield S stopped.")

# ── Check ─────────────────────────────────────────────────────────

def check():
    print()
    print(bold("Yield S — Installation check"))
    print()

    py_cmd  = find_python()
    node_ok = find_node()
    venv_ok = VENV_DIR.exists()
    nm_ok   = (SCRIPT_DIR / "frontend" / "node_modules").exists()
    env_ok  = ENV_FILE.exists()
    key_ok  = False
    if env_ok:
        for line in ENV_FILE.read_text().splitlines():
            if line.startswith("ANTHROPIC_API_KEY=sk-ant-") and \
               not line.endswith("sk-ant-..."):
                key_ok = True

    nv = subprocess.run(["node","--version"], capture_output=True, text=True).stdout.strip() if node_ok else ""
    print(green("  ✓") if py_cmd  else red("  ✗"), f"Python 3.13+ : {py_cmd or 'NOT FOUND'}")
    print(green("  ✓") if node_ok else red("  ✗"), f"Node.js 18+  : {nv or 'NOT FOUND'}")
    print(green("  ✓") if venv_ok else red("  ✗"),
          f"Virtual env  : {'.venv/ (' + fmt_size(size_of(VENV_DIR)) + ')' if venv_ok else 'NOT CREATED'}")
    print(green("  ✓") if nm_ok   else red("  ✗"),
          f"node_modules : {'installed (' + fmt_size(size_of(SCRIPT_DIR / 'frontend' / 'node_modules')) + ')' if nm_ok else 'NOT INSTALLED'}")
    print(green("  ✓") if env_ok  else red("  ✗"), f".env file    : {'.env' if env_ok else 'NOT FOUND'}")
    print(green("  ✓") if key_ok  else yellow("  ⚠"), f"API key      : {'configured' if key_ok else 'not yet set'}")
    print()
    if all([py_cmd, node_ok, venv_ok, nm_ok, env_ok]):
        print(green("  All checks passed — run: python install.py --launch"))
    else:
        print(yellow("  Some items missing — run: python install.py"))
    print()

# ── Uninstall ─────────────────────────────────────────────────────

def uninstall():
    banner("Uninstaller  v1.0")
    print()

    # --- Build inventory of what exists ---------------------------
    hdr("Scanning installed files")

    nm_dir        = SCRIPT_DIR / "frontend" / "node_modules"
    build_dir     = SCRIPT_DIR / "frontend" / "build"
    artifacts_dir = SCRIPT_DIR / "artifacts"
    db_file       = SCRIPT_DIR / "pricing.duckdb"
    desktop_lnk   = Path.home() / "Desktop" / "Yield S.lnk"
    desktop_entry = Path.home() / ".local" / "share" / "applications" / "yield-s.desktop"

    launcher_paths = [
        SCRIPT_DIR / "Launch Yield S.command",
        SCRIPT_DIR / "Launch Yield S.bat",
        SCRIPT_DIR / "launch.sh",
    ]
    found_launchers = [p for p in launcher_paths if p.exists()]

    # Map: item_id → (path_or_paths, display_label, scope)
    #   scope 1 = packages only
    #   scope 2 = packages + outputs
    #   scope 3 = everything
    items = [
        ("venv",         VENV_DIR,        ".venv/                  Python virtual environment", 1),
        ("node_modules", nm_dir,          "frontend/node_modules/  Node.js packages",           1),
        ("build",        build_dir,       "frontend/build/         Compiled React app",         1),
        ("artifacts",    artifacts_dir,   "artifacts/              Charts, decks, models, logs",2),
        ("db",           db_file,         "pricing.duckdb          Invoice data & DuckDB tables",2),
        ("env",          ENV_FILE,        ".env                    API key & configuration",     3),
        ("log",          LOG_FILE,        "install.log             Installation log",            3),
    ]
    if found_launchers:
        items.append(("launchers", found_launchers,
                      "Launcher files           " + ", ".join(p.name for p in found_launchers), 3))
    if IS_WIN and desktop_lnk.exists():
        items.append(("shortcut", desktop_lnk,   "Desktop shortcut         Yield S.lnk", 3))
    if IS_LIN and desktop_entry.exists():
        items.append(("desktop",  desktop_entry,  "App entry                yield-s.desktop", 3))

    # Compute sizes and filter to what actually exists
    present = []
    for item_id, path, label, scope in items:
        paths = path if isinstance(path, list) else [path]
        existing = [p for p in paths if p.exists()]
        if existing:
            sz = sum(size_of(p) for p in existing)
            present.append((item_id, existing, label, scope, sz))

    if not present:
        print(yellow("  Nothing found to remove — Yield S does not appear to be installed here."))
        print()
        return

    # Print what was found
    for _, _, label, scope, sz in present:
        scope_tag = {1:"[pkg]", 2:"[pkg+data]", 3:"[full]"}[scope]
        size_str  = f"({fmt_size(sz)})" if sz > 0 else ""
        print(f"  {red('×')}  {label}  {size_str}")

    total_bytes = sum(sz for *_, sz in present)
    print()
    print(f"  Total installed size: {bold(fmt_size(total_bytes))}")
    print()

    # --- Choose scope ---------------------------------------------
    hdr("Choose uninstall scope")
    print()
    print(f"  {bold('[1]')}  Packages only")
    print(f"       Removes: .venv/  node_modules/  build/")
    print(f"       Keeps:   source code, .env, pipeline outputs, CSV data")
    print()
    print(f"  {bold('[2]')}  Packages + pipeline outputs")
    print(f"       Removes: everything above + artifacts/  pricing.duckdb")
    print(f"       Keeps:   source code, .env, data/raw/ CSV files")
    print()
    print(f"  {bold('[3]')}  Full uninstall")
    print(f"       Removes: all of the above + .env  launchers  desktop shortcuts")
    print(f"       Keeps:   source code and pipeline scripts only")
    print(f"       Note:    data/raw/ CSV files are ALWAYS preserved")
    print()
    print(f"  {bold('[0]')}  Cancel")
    print()

    choice = input("  Enter choice (0 / 1 / 2 / 3): ").strip()

    if choice == "0" or not choice:
        print()
        print(yellow("  Uninstall cancelled. Nothing was removed."))
        print()
        return

    if choice not in ("1", "2", "3"):
        print(red("  Invalid choice. Uninstall cancelled."))
        return

    scope_int = int(choice)
    scope_labels = {1: "packages only", 2: "packages + pipeline outputs", 3: "full uninstall"}

    # --- Confirm --------------------------------------------------
    print()
    print(yellow(f"  You are about to perform: {bold(scope_labels[scope_int])}"))
    to_remove = [label for _, _, label, scope, _ in present if scope <= scope_int]
    print(yellow(f"  Items to remove: {len(to_remove)}"))
    print(yellow( "  This cannot be undone."))
    print()
    confirm = input("  Type  yes  to confirm: ").strip().lower()

    if confirm != "yes":
        print()
        print(yellow("  Uninstall cancelled. Nothing was removed."))
        print()
        return

    # --- Execute --------------------------------------------------
    hdr("Removing files")
    removed_bytes = 0

    def remove_one(path: Path, label: str):
        nonlocal removed_bytes
        try:
            sz = size_of(path)
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            removed_bytes += sz
            log(f"Removed  {label}", "ok")
        except PermissionError:
            log(f"Permission denied: {label}  (try running as admin)", "err")
        except Exception as e:
            log(f"Could not remove {label}: {e}", "err")

    for item_id, paths, label, scope, _ in present:
        if scope <= scope_int:
            for p in paths:
                remove_one(p, str(p.name))

    # --- Done summary ---------------------------------------------
    print()
    print(bold("╔══════════════════════════════════════════════════════════╗"))
    print(bold("║             Uninstall Complete                           ║"))
    print(bold("╠══════════════════════════════════════════════════════════╣"))
    print(bold(f"║  Space recovered:  {fmt_size(removed_bytes):<40}║"))
    print(bold("║                                                          ║"))
    if scope_int < 3:
        print(bold("║  Source code and scripts are still in place.             ║"))
        print(bold("║  To reinstall anytime:  python install.py                ║"))
    else:
        print(bold("║  Yield S removed from this machine.                      ║"))
        print(bold("║  Your data/raw/ CSV files were NOT deleted.              ║"))
        print(bold("║  To reinstall anytime:  python install.py                ║"))
    print(bold("╚══════════════════════════════════════════════════════════╝"))
    print()

    log(f"Uninstall complete ({scope_labels[scope_int]}): "
        f"{fmt_size(removed_bytes)} recovered", "ok")

# ── Main ──────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Yield S — installer, launcher and uninstaller",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  python install.py               full install (first time)
  python install.py --launch      start the app
  python install.py --check       check installation status
  python install.py --uninstall   remove Yield S from this machine
        """
    )
    parser.add_argument("--launch",    action="store_true", help="Skip install, just launch")
    parser.add_argument("--check",     action="store_true", help="Show installation status")
    parser.add_argument("--uninstall", action="store_true", help="Remove Yield S")
    args = parser.parse_args()

    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(LOG_FILE, "a") as f:
            f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
    except Exception:
        pass

    if args.uninstall:
        uninstall(); return
    if args.check:
        check(); return
    if args.launch:
        launch(); return

    # Full install
    banner()
    print()
    hdr("Checking requirements")
    py_cmd = find_python()
    if not py_cmd:
        install_python()
    log(f"Python: {py_cmd} ({run([py_cmd,'--version'])[1].strip()})", "ok")

    if not find_node():
        install_node()
    log(f"Node.js: {run(['node','--version'])[1].strip()}", "ok")

    step_venv(py_cmd)
    step_pip()
    step_npm()
    step_config()

    print()
    print(bold("╔══════════════════════════════════════════════════════════╗"))
    print(bold("║             Installation Complete!                       ║"))
    print(bold("╠══════════════════════════════════════════════════════════╣"))
    print(bold("║                                                          ║"))
    print(bold("║  Start the app:     python install.py --launch           ║"))
    print(bold("║  Check install:     python install.py --check            ║"))
    print(bold("║  Uninstall:         python install.py --uninstall        ║"))
    print(bold("║                                                          ║"))
    print(bold("║  Opens at:          http://localhost:3000                ║"))
    print(bold("╚══════════════════════════════════════════════════════════╝"))
    print()

    if input("  Launch Yield S now? (y/n): ").strip().lower() == "y":
        launch()


if __name__ == "__main__":
    main()
