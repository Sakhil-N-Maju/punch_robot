@echo off
rem Opens the kiosk in the browser with the chatbot behind it, using the model on this laptop.
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "PY=%USERPROFILE%\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"

set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if not exist "%OLLAMA%" set "OLLAMA=ollama"
"%OLLAMA%" list >nul 2>nul
if errorlevel 1 start "Ollama" /min "%OLLAMA%" serve

"%PY%" -c "import websockets" 2>nul
if errorlevel 1 "%PY%" -m pip install "websockets>=12.0"

if not exist providers.json copy providers.local.example.json providers.json >nul
"%PY%" tools\build_index.py
if errorlevel 1 goto failed

set "RAG_LLM_ENABLED=1"
start "punch chatbot - close this window to stop it" cmd /k ""%PY%" ragd.py"

cd /d "%~dp0..\..\punch_kiosk"
if not exist node_modules call npm install
set "VITE_RAG_WS_URL=ws://127.0.0.1:8767"
set "VITE_TEST_LOG=1"
rem The chatbot is started above, so npm run dev must not start another.
set "PUNCH_CHAT=0"
call npm run dev -- --open
goto end

:failed
echo The search index could not be built. Send Claude the message above.
:end
pause
