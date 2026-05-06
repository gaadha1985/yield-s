# Yield S Windows Installer & Uninstaller
# Right-click → "Run with PowerShell"
# To uninstall: Right-click → "Run with PowerShell" and choose Uninstall
# ────────────────────────────────────────────────────────────────
#Requires -Version 5.1
param([switch]$Uninstall)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$LogFile   = "$ScriptDir\install.log"
$VenvDir   = "$ScriptDir\.venv"

function Write-Header($text) { Write-Host ""; Write-Host "── $text " -ForegroundColor Cyan }
function Write-OK($text)     { Write-Host "  ✓  $text" -ForegroundColor Green }
function Write-Log($text)    { Write-Host "  •  $text"; Add-Content $LogFile "  $text" }
function Write-Err($text)    { Write-Host "  ✗  $text" -ForegroundColor Red }

function Format-Size($bytes) {
    if     ($bytes -ge 1GB) { "{0:N1} GB" -f ($bytes / 1GB) }
    elseif ($bytes -ge 1MB) { "{0:N1} MB" -f ($bytes / 1MB) }
    elseif ($bytes -ge 1KB) { "{0:N1} KB" -f ($bytes / 1KB) }
    else                    { "$bytes B" }
}

function Get-DirSize($path) {
    if (-not (Test-Path $path)) { return 0 }
    (Get-ChildItem $path -Recurse -File -ErrorAction SilentlyContinue |
     Measure-Object -Property Length -Sum).Sum
}

Add-Content $LogFile "`n=== $(Get-Date) ==="

Clear-Host
Write-Host "╔══════════════════════════════════════════════════════════╗" -ForegroundColor Blue
Write-Host "║           Yield S — Pricing Analytics Platform           ║" -ForegroundColor Blue
if ($Uninstall) {
Write-Host "║                  Windows Uninstaller                     ║" -ForegroundColor Blue
} else {
Write-Host "║                  Windows Installer  v1.0                 ║" -ForegroundColor Blue
}
Write-Host "╚══════════════════════════════════════════════════════════╝" -ForegroundColor Blue
Write-Host ""

# ════════════════════════════════════════════════════════════════
# UNINSTALL MODE
# ════════════════════════════════════════════════════════════════
if ($Uninstall) {

    Write-Header "Scanning installed files"

    $NmDir        = "$ScriptDir\frontend\node_modules"
    $BuildDir     = "$ScriptDir\frontend\build"
    $ArtifactsDir = "$ScriptDir\artifacts"
    $DbFile       = "$ScriptDir\pricing.duckdb"
    $EnvFile      = "$ScriptDir\.env"
    $DesktopLnk   = "$env:USERPROFILE\Desktop\Yield S.lnk"
    $LauncherBat  = "$ScriptDir\Launch Yield S.bat"

    $items = @(
        @{Path=$VenvDir;        Label=".venv\                   Python packages";      Scope=1},
        @{Path=$NmDir;          Label="frontend\node_modules\   Node packages";        Scope=1},
        @{Path=$BuildDir;       Label="frontend\build\          Compiled React app";   Scope=1},
        @{Path=$ArtifactsDir;   Label="artifacts\               Charts, decks, models";Scope=2},
        @{Path=$DbFile;         Label="pricing.duckdb           Invoice data";         Scope=2},
        @{Path=$EnvFile;        Label=".env                     API key & config";     Scope=3},
        @{Path=$LogFile;        Label="install.log              Installation log";     Scope=3},
        @{Path=$LauncherBat;    Label="Launch Yield S.bat       App launcher";         Scope=3},
        @{Path=$DesktopLnk;     Label="Desktop shortcut         Yield S.lnk";          Scope=3}
    )

    $totalBytes = 0
    foreach ($item in $items) {
        if (Test-Path $item.Path) {
            $sz = Get-DirSize $item.Path
            $totalBytes += $sz
            Write-Host "  ✗  $($item.Label)  ($(Format-Size $sz))" -ForegroundColor Red
        }
    }

    if ($totalBytes -eq 0) {
        Write-Host ""
        Write-Host "  Nothing found to remove — Yield S does not appear to be installed here." -ForegroundColor Yellow
        Write-Host ""
        Read-Host "  Press Enter to close"
        exit 0
    }

    Write-Host ""
    Write-Host "  Total size: $(Format-Size $totalBytes)"
    Write-Host ""

    Write-Header "Choose uninstall scope"
    Write-Host ""
    Write-Host "  [1]  Packages only"
    Write-Host "       Removes: .venv\  node_modules\  build\"
    Write-Host "       Keeps:   source code, .env, pipeline outputs, CSVs"
    Write-Host ""
    Write-Host "  [2]  Packages + pipeline outputs"
    Write-Host "       Removes: everything above + artifacts\  pricing.duckdb"
    Write-Host "       Keeps:   source code, .env, data\raw\ CSVs"
    Write-Host ""
    Write-Host "  [3]  Full uninstall"
    Write-Host "       Removes: all of the above + .env  launchers  desktop shortcut"
    Write-Host "       Keeps:   source code and scripts only"
    Write-Host "       Note:    data\raw\ CSV files are ALWAYS preserved"
    Write-Host ""
    Write-Host "  [0]  Cancel"
    Write-Host ""

    $choice = Read-Host "  Enter choice (0/1/2/3)"

    if ($choice -eq "0" -or [string]::IsNullOrWhiteSpace($choice)) {
        Write-Host ""; Write-Host "  Uninstall cancelled. Nothing removed." -ForegroundColor Yellow
        Read-Host "  Press Enter to close"; exit 0
    }
    if ($choice -notin @("1","2","3")) {
        Write-Host "  Invalid choice. Cancelled." -ForegroundColor Red
        Read-Host "  Press Enter to close"; exit 1
    }

    Write-Host ""
    $scopeLabel = @{"1"="packages only";"2"="packages + pipeline outputs";"3"="full uninstall"}[$choice]
    Write-Host "  About to perform: $scopeLabel" -ForegroundColor Yellow
    Write-Host "  This cannot be undone." -ForegroundColor Yellow
    Write-Host ""
    $confirm = Read-Host "  Type  yes  to confirm"

    if ($confirm -ne "yes") {
        Write-Host ""; Write-Host "  Uninstall cancelled. Nothing removed." -ForegroundColor Yellow
        Read-Host "  Press Enter to close"; exit 0
    }

    Write-Header "Removing files"
    $removedBytes = 0

    foreach ($item in $items) {
        if ([int]$item.Scope -le [int]$choice -and (Test-Path $item.Path)) {
            try {
                $sz = Get-DirSize $item.Path
                Remove-Item $item.Path -Recurse -Force
                $removedBytes += $sz
                Write-OK "Removed: $($item.Label)"
                Add-Content $LogFile "  [ok] Removed: $($item.Label)"
            } catch {
                Write-Err "Could not remove $($item.Label): $_"
            }
        }
    }

    Write-Host ""
    Write-Host "╔══════════════════════════════════════════════════════════╗" -ForegroundColor Green
    Write-Host "║              Uninstall Complete                          ║" -ForegroundColor Green
    Write-Host "╠══════════════════════════════════════════════════════════╣" -ForegroundColor Green
    Write-Host "║  Space recovered: $(Format-Size $removedBytes)" -ForegroundColor Green
    Write-Host "║                                                          ║" -ForegroundColor Green
    if ([int]$choice -lt 3) {
    Write-Host "║  Source code still in place.                             ║" -ForegroundColor Green
    Write-Host "║  To reinstall: Right-click install.ps1 → Run             ║" -ForegroundColor Green
    } else {
    Write-Host "║  Yield S removed. Your data\raw\ CSVs were kept.         ║" -ForegroundColor Green
    Write-Host "║  To reinstall: Right-click install.ps1 → Run             ║" -ForegroundColor Green
    }
    Write-Host "╚══════════════════════════════════════════════════════════╝" -ForegroundColor Green
    Write-Host ""
    Read-Host "  Press Enter to close"
    exit 0
}

# ════════════════════════════════════════════════════════════════
# INSTALL MODE
# ════════════════════════════════════════════════════════════════

Add-Content $LogFile "Install started: $(Get-Date)"

Write-Header "Step 1/6  Execution policy"
$policy = Get-ExecutionPolicy -Scope CurrentUser
if ($policy -eq "Restricted" -or $policy -eq "AllSigned") {
    Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser -Force
}
Write-OK "Execution policy: $(Get-ExecutionPolicy -Scope CurrentUser)"

Write-Header "Step 2/6  Package manager"
$hasWinget = $null -ne (Get-Command winget -ErrorAction SilentlyContinue)
$hasChoco  = $null -ne (Get-Command choco  -ErrorAction SilentlyContinue)
if (-not $hasWinget -and -not $hasChoco) {
    Write-Log "Installing Chocolatey..."
    [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.SecurityProtocolType]::Tls12
    Invoke-Expression ((New-Object System.Net.WebClient).DownloadString('https://chocolatey.org/install.ps1'))
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
    $hasChoco = $true
    Write-OK "Chocolatey installed"
} else { Write-OK "Package manager available" }

Write-Header "Step 3/6  Python 3.13"
$pyCmd = $null
foreach ($cmd in @("python3.13","python3","python")) {
    if (Get-Command $cmd -ErrorAction SilentlyContinue) {
        $ver = & $cmd --version 2>&1
        if ($ver -match "3\.(1[1-9]|[2-9]\d)") { $pyCmd = $cmd; break }
    }
}
if (-not $pyCmd) {
    Write-Log "Installing Python 3.13..."
    if ($hasWinget) { winget install Python.Python.3.13 --silent --accept-source-agreements --accept-package-agreements }
    elseif ($hasChoco) { choco install python313 -y --no-progress }
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
    $pyCmd = "python"
    Write-OK "Python 3.13 installed"
} else { Write-OK "Python: $(& $pyCmd --version 2>&1)" }

Write-Header "Step 4/6  Node.js 20"
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Log "Installing Node.js 20..."
    if ($hasWinget) { winget install OpenJS.OpenJS.NodeJS.LTS --silent --accept-source-agreements --accept-package-agreements }
    elseif ($hasChoco) { choco install nodejs-lts -y --no-progress }
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
    Write-OK "Node.js installed"
} else { Write-OK "Node.js: $(node --version)" }

Write-Header "Step 5/6  Python dependencies"
Write-Log "Creating virtual environment..."
& $pyCmd -m venv $VenvDir
$pip = "$VenvDir\Scripts\pip.exe"
Write-Log "Installing Python packages (3-5 minutes)..."
& $pip install --quiet --upgrade pip 2>&1 | Out-File $LogFile -Append
& $pip install --quiet -r "$ScriptDir\backend\requirements.txt" 2>&1 | Out-File $LogFile -Append
Write-OK "Python packages installed"

Write-Header "Step 6/6  Frontend dependencies"
Write-Log "Cleaning any existing node_modules..."
$nmPath = "$ScriptDir\frontend\node_modules"
$plPath = "$ScriptDir\frontend\package-lock.json"
if (Test-Path $nmPath) { Remove-Item -Recurse -Force $nmPath }
if (Test-Path $plPath) { Remove-Item -Force $plPath }
Write-Log "Installing frontend packages (2-3 minutes)..."
Push-Location "$ScriptDir\frontend"
npm install 2>&1 | Out-File $LogFile -Append
Pop-Location
$viteBin = "$ScriptDir\frontend\node_modules\.bin\vite.cmd"
if (-not (Test-Path $viteBin)) {
    Write-Err "vite not found after npm install. Check install.log for errors."
    exit 1
}
Write-OK "Node packages installed"

Write-Header "Configuration"
if (-not (Test-Path "$ScriptDir\.env")) {
    Copy-Item "$ScriptDir\.env.template" "$ScriptDir\.env"
    Write-Log "Created .env file"
}
Write-Host ""
Write-Host "  ┌─────────────────────────────────────────────────────────┐" -ForegroundColor Yellow
Write-Host "  │  Anthropic API key needed                               │" -ForegroundColor Yellow
Write-Host "  │  Get yours at: console.anthropic.com → API Keys         │" -ForegroundColor Yellow
Write-Host "  └─────────────────────────────────────────────────────────┘" -ForegroundColor Yellow
Write-Host ""
$apiKey = Read-Host "  Enter your Anthropic API key (sk-ant-...)"
if ($apiKey -like "sk-ant-*") {
    $envContent = Get-Content "$ScriptDir\.env"
    $envContent = $envContent -replace "^ANTHROPIC_API_KEY=.*", "ANTHROPIC_API_KEY=$apiKey"
    $envContent | Set-Content "$ScriptDir\.env"
    Write-OK "API key saved"
} else { Write-Log "API key skipped — edit .env manually" }

Write-Host ""
$pipelineDir = Read-Host "  Pipeline project path (Enter for current dir)"
if ([string]::IsNullOrWhiteSpace($pipelineDir)) { $pipelineDir = $ScriptDir }
$envContent = Get-Content "$ScriptDir\.env"
if ($envContent -match "PIPELINE_BASE_DIR=") {
    $envContent = $envContent -replace "^PIPELINE_BASE_DIR=.*", "PIPELINE_BASE_DIR=$pipelineDir"
} else { $envContent += "`nPIPELINE_BASE_DIR=$pipelineDir" }
$envContent | Set-Content "$ScriptDir\.env"
Write-OK "Pipeline directory: $pipelineDir"

Write-Header "Creating launcher"
$launcherContent = @"
@echo off
title Yield S — Pricing Analytics
cd /d "%~dp0"
for /f "tokens=1,2 delims==" %%a in (.env) do (
    if not "%%a"=="" if not "%%a:~0,1%"=="#" set "%%a=%%b"
)
echo.
echo  ╔══════════════════════════════════════════════╗
echo  ║     Yield S — Starting up...                 ║
echo  ╚══════════════════════════════════════════════╝
echo.
echo   Frontend: http://localhost:3000  ^<-- Open in browser
echo   Backend:  http://localhost:8000
echo.
echo   Press Ctrl+C to stop
echo.
start "Yield S Backend" cmd /k ".venv\Scripts\uvicorn.exe main:app --host 0.0.0.0 --port 8000 --reload --app-dir backend"
timeout /t 3 /nobreak ^>nul
start "Yield S Frontend" cmd /k "cd frontend && set BROWSER=none && set NODE_OPTIONS=--no-deprecation && npm start"
timeout /t 6 /nobreak ^>nul
start http://localhost:3000
echo   Yield S is running. Close the server windows to stop.
pause
"@
$launcherContent | Out-File "$ScriptDir\Launch Yield S.bat" -Encoding ASCII
Write-OK "Created: 'Launch Yield S.bat'"

try {
    $WshShell  = New-Object -ComObject WScript.Shell
    $Shortcut  = $WshShell.CreateShortcut("$env:USERPROFILE\Desktop\Yield S.lnk")
    $Shortcut.TargetPath = "$ScriptDir\Launch Yield S.bat"
    $Shortcut.WorkingDirectory = $ScriptDir
    $Shortcut.Description = "Yield S Pricing Analytics"
    $Shortcut.Save()
    Write-OK "Desktop shortcut created"
} catch { Write-Log "Desktop shortcut skipped (non-critical)" }

Write-Host ""
Write-Host "╔══════════════════════════════════════════════════════════╗" -ForegroundColor Green
Write-Host "║             Installation Complete!                       ║" -ForegroundColor Green
Write-Host "╠══════════════════════════════════════════════════════════╣" -ForegroundColor Green
Write-Host "║                                                          ║" -ForegroundColor Green
Write-Host "║  Start:     Double-click 'Launch Yield S.bat'            ║" -ForegroundColor Green
Write-Host "║             or use the Desktop shortcut                  ║" -ForegroundColor Green
Write-Host "║                                                          ║" -ForegroundColor Green
Write-Host "║  Uninstall: Right-click install.ps1 → Run with           ║" -ForegroundColor Green
Write-Host "║             PowerShell, then choose Uninstall option     ║" -ForegroundColor Green
Write-Host "║                                                          ║" -ForegroundColor Green
Write-Host "║  Opens at:  http://localhost:3000                        ║" -ForegroundColor Green
Write-Host "╚══════════════════════════════════════════════════════════╝" -ForegroundColor Green
Write-Host ""

Add-Content $LogFile "Installation complete: $(Get-Date)"

$launch = Read-Host "  Launch Yield S now? (y/n)"
if ($launch -eq "y" -or $launch -eq "Y") {
    Start-Process "$ScriptDir\Launch Yield S.bat"
}
Write-Host ""; Read-Host "  Press Enter to close"
