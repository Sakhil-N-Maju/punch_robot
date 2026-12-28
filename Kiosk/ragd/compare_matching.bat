@echo off
rem Compares search by meaning with the current word matching. About 45 MB download, once.
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "PY=%USERPROFILE%\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"
set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if not exist "%OLLAMA%" set "OLLAMA=ollama"
"%OLLAMA%" list >nul 2>nul
if errorlevel 1 (
  start "Ollama" /min "%OLLAMA%" serve
  timeout /t 5 >nul
)
"%OLLAMA%" pull all-minilm
if errorlevel 1 goto failed
"%PY%" tools\compare_matching.py
if errorlevel 1 goto failed
echo Done. Tell Claude it has finished.
goto end
:failed
echo Something failed. Send Claude the message above.
:end
pause
