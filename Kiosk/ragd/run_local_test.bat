@echo off
rem Downloads the local model (first time only) and runs the test questions.
rem Results: local_test_log.txt and chat_eval_qwen3.5-2b.tsv in this folder.
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
set "MODEL=qwen3.5:2b"
if not "%~1"=="" set "MODEL=%~1"
set "LOG=local_test_log.txt"

echo This test uses the model %MODEL% on this laptop. No keys needed; the test questions stay on this laptop.
echo First run downloads Ollama if it is missing, and the model - qwen3.5:2b is about 3 GB.
choice /m "Continue"
if errorlevel 2 exit /b 0

echo Run %DATE% %TIME% model %MODEL% > "%LOG%"
powershell -NoProfile -Command "'RAM GB: ' + [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB); (Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_VideoController).Name" >> "%LOG%" 2>&1

set "PY=%USERPROFILE%\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"
where node >nul 2>nul
if errorlevel 1 goto no_node

set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if exist "%OLLAMA%" goto have_ollama
where ollama >nul 2>nul
if not errorlevel 1 set "OLLAMA=ollama"
if "%OLLAMA%"=="ollama" goto have_ollama
echo Installing Ollama...
winget install --id Ollama.Ollama -e
if not exist "%OLLAMA%" goto no_ollama

:have_ollama
"%OLLAMA%" list >nul 2>nul
if errorlevel 1 start "Ollama" /min "%OLLAMA%" serve
timeout /t 8 /nobreak >nul
"%OLLAMA%" --version >> "%LOG%" 2>&1
echo Models already on this laptop: >> "%LOG%"
"%OLLAMA%" list >> "%LOG%" 2>&1

echo Downloading %MODEL% ...
"%OLLAMA%" pull %MODEL%
if errorlevel 1 goto pull_failed

set "V2=..\eval\general_prompt_v2.txt"
set "DEV=..\eval\dev.tsv"
set "HELD=..\eval\heldout.tsv"
echo Running the test questions: new prompt, then old and new on the held-back set...
call :run %MODEL% "%DEV%" v2-dev --prompt "%V2%"
call :run %MODEL% "%HELD%" current-heldout
call :run %MODEL% "%HELD%" v2-heldout --prompt "%V2%"

echo.
echo A bigger model, qwen3.5:4b, can be compared too. It is a further 3 to 4 GB download.
choice /m "Compare it"
if errorlevel 2 goto report
"%OLLAMA%" pull qwen3.5:4b
if errorlevel 1 goto report
call :run qwen3.5:4b "%DEV%" v2-dev --prompt "%V2%"

:report
"%OLLAMA%" ps >> "%LOG%" 2>&1
type "%LOG%"
goto end

:no_node
echo Node.js was not found. >> "%LOG%"
goto failed
:no_ollama
echo Ollama could not be installed. Get it from https://ollama.com/download >> "%LOG%"
goto failed
:pull_failed
echo Download of %MODEL% failed. If it asks for a newer Ollama, run: winget upgrade Ollama.Ollama >> "%LOG%"
:failed
type "%LOG%"

:end
echo.
echo Done. Tell Claude it has finished.
pause
exit /b 0

rem :run model questions label [extra options]
:run
set "NAME=%~1"
set "NAME=%NAME::=-%"
echo === %~1 %~3 === >> "%LOG%"
"%PY%" tools\chat_eval.py --local %~1 --questions %2 --out "chat_eval_%NAME%_%~3.tsv" %4 %5 >> "%LOG%" 2>&1
echo exit code %ERRORLEVEL% >> "%LOG%"
exit /b 0
