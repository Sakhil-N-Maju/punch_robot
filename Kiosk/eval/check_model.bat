@echo off
rem Puts 40 questions the fixed rules do not answer through the search and the
rem model on this laptop. Answers: Kiosk\ragd\chat_eval_model_check.tsv
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0..\ragd"
set "PY=%USERPROFILE%\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"
set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if not exist "%OLLAMA%" set "OLLAMA=ollama"
"%OLLAMA%" list >nul 2>nul
if errorlevel 1 start "Ollama" /min "%OLLAMA%" serve
timeout /t 5 /nobreak >nul
"%PY%" tools\chat_eval.py --local qwen3.5:2b --questions "..\eval\model_check.tsv" --out chat_eval_model_check.tsv
echo.
echo Finished. Tell Claude it is done.
pause
