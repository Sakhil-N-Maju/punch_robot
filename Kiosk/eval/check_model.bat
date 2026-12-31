@echo off
rem Puts 40 questions the fixed rules do not answer through the search and the
rem model on this laptop, then the larger model too if it is installed.
rem Answers: Kiosk\ragd\chat_eval_model_check*.tsv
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
"%OLLAMA%" list | findstr /b /c:"qwen3.5:4b" >nul
if errorlevel 1 goto done
echo Now the larger model...
"%PY%" tools\chat_eval.py --local qwen3.5:4b --questions "..\eval\model_check.tsv" --out chat_eval_model_check_4b.tsv
:done
echo.
echo Finished. Tell Claude it is done.
pause
