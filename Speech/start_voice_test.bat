@echo off
rem Chat test with the robot's OWN speech recogniser and voice instead of the browser's.
rem First run downloads the voice (about 300 MB). The recogniser is the one
rem "punch voice kit\Speech\eval\get_speech_model.bat" downloaded.
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "PY=%USERPROFILE%\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"
set "MODELS=%USERPROFILE%\punch_models"
set "STT=%MODELS%\sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
set "VOICE=%MODELS%\kokoro-en-v0_19"

if not exist "%STT%\encoder.int8.onnx" (
  echo The speech recogniser is missing. Run get_speech_model.bat first.
  goto failed
)
if exist "%VOICE%.ok" goto packages
if not exist "%MODELS%" mkdir "%MODELS%"
echo Downloading the voice...
curl.exe -L --fail --retry 3 -o "%VOICE%.tar.bz2" "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-en-v0_19.tar.bz2"
if errorlevel 1 goto failed
"%PY%" -m tarfile -e "%VOICE%.tar.bz2" "%MODELS%"
if errorlevel 1 goto failed
if not exist "%VOICE%\model.onnx" goto failed
echo ok> "%VOICE%.ok"
del "%VOICE%.tar.bz2"

:packages
"%PY%" -c "import sherpa_onnx, sounddevice, webrtcvad, websockets, numpy" 2>nul
if errorlevel 1 "%PY%" -m pip install "sherpa-onnx>=1.12,<1.13" sounddevice webrtcvad-wheels "websockets>=12.0" numpy
if errorlevel 1 goto failed

set "SPEECH_STT_BACKEND=parakeet"
set "SPEECH_PARAKEET_DIR=%STT%"
set "SPEECH_TTS_BACKEND=kokoro"
set "SPEECH_KOKORO_DIR=%VOICE%"
set "SPEECH_TTS_CACHE_DIR=%MODELS%\tts_cache"

rem The Indian English voice, if its converted model is here. Otherwise the voice above.
set "GOONJ=%MODELS%\goonj-1-82M"
if not exist "%GOONJ%\goonj.onnx" goto run
"%PY%" -c "import onnxruntime, espeakng_loader, phonemizer" 2>nul
if errorlevel 1 "%PY%" -m pip install "onnxruntime>=1.17" espeakng-loader phonemizer-fork
if errorlevel 1 goto run
set "SPEECH_TTS_BACKEND=goonj"
set "SPEECH_GOONJ_DIR=%GOONJ%"

:run
rem More threads make the voice sooner on a laptop with 8 or more cores.
if %NUMBER_OF_PROCESSORS% GEQ 16 set "SPEECH_NUM_THREADS=8"
start "punch speech - close this window to stop it" cmd /k ""%PY%" speechd.py"
rem The kiosk looks for the service only once, then uses the browser's own voice,
rem so wait until the service is listening before opening it.
echo Waiting for the voice and recogniser to load...
set /a TRIES=0
:wait
netstat -ano | findstr /r /c:":8765 .*LISTENING" >nul && goto ready
set /a TRIES+=1
if %TRIES% geq 180 goto failed
timeout /t 1 >nul
goto wait
:ready

call "%~dp0..\Kiosk\ragd\start_chat_test.bat"
goto end

:failed
echo.
echo Something failed. Send Claude the message above.
pause
:end
