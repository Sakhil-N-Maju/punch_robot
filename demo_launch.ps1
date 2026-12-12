# demo_launch.ps1 — Start the Punch Robot demo stack on Windows localhost.
#
# Launches three services in parallel PowerShell windows:
#   1. punch-kiosk     (Vite dev server  → http://localhost:5173)
#   2. greetingd       (ZMQ→WebSocket bridge, mock mode → ws://127.0.0.1:8766)
#   3. emotion_service (face detection, mock camera/models → ZMQ port 5556)
#
# Usage:  .\demo_launch.ps1
# Stop:   Close the three terminal windows that open, or Ctrl+C in each.

$Root = Split-Path $MyInvocation.MyCommand.Path

Write-Host ""
Write-Host "╔══════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║       Punch Robot — localhost demo launcher              ║" -ForegroundColor Cyan
Write-Host "╠══════════════════════════════════════════════════════════╣" -ForegroundColor Cyan
Write-Host "║  Kiosk UI   → http://localhost:5173                      ║" -ForegroundColor Cyan
Write-Host "║  greetingd  → ws://127.0.0.1:8766  (mock face signal)   ║" -ForegroundColor Cyan
Write-Host "║  emotion    → ZMQ tcp://0.0.0.0:5556  (mock camera)     ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# ── 1. Kiosk UI (npm run dev) ──────────────────────────────────────────────
Write-Host "[1/3] Starting kiosk UI (punch_kiosk)..." -ForegroundColor Green
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Write-Host 'KIOSK UI — http://localhost:5173' -ForegroundColor Green; " +
    "Set-Location '$Root\punch_kiosk'; npm run dev"
)

# ── 2. greetingd (--mock, Windows-compatible wrapper) ─────────────────────
Write-Host "[2/3] Starting greetingd (mock mode)..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Write-Host 'GREETINGD — ws://127.0.0.1:8766 (mock)' -ForegroundColor Yellow; " +
    "Set-Location '$Root\Kiosk\greetingd'; python greetingd_win.py --mock"
)

# ── 3. emotion_service (--mock) ────────────────────────────────────────────
Write-Host "[3/3] Starting face detection service (mock mode)..." -ForegroundColor Magenta
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Write-Host 'EMOTION SERVICE — ZMQ tcp://0.0.0.0:5556 (mock)' -ForegroundColor Magenta; " +
    "Set-Location '$Root\Emotion'; python emotion_service.py --mock --no-recognition"
)

Write-Host ""
Write-Host "All three services started in separate windows." -ForegroundColor Cyan
Write-Host "Open http://localhost:5173 in your browser for the kiosk." -ForegroundColor Cyan
Write-Host ""
