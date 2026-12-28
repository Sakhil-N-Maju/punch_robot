@echo off
rem Downloads everything the AXON speed test needs into one folder to copy to a USB drive.
setlocal
set "DEST=%USERPROFILE%\punch_models\axon_test"
set "SDK=https://raw.githubusercontent.com/airockchip/rknn-llm/release-v1.3.1"
set "HF=https://huggingface.co/Qengineering"
set "FAILED="

echo Downloads about 4.4 GB into %DEST%
echo  - Rockchip's model runner, from github.com/airockchip (official)
echo  - Qwen3.5 0.8B and 2B made ready for the AXON chip, from huggingface.co/Qengineering (community upload)
choice /m "Continue"
if errorlevel 2 exit /b 0

call :get "%SDK%/examples/rkllm_api_demo/deploy/CMakeLists.txt" "%DEST%\sdk\examples\rkllm_api_demo\deploy\CMakeLists.txt"
call :get "%SDK%/examples/rkllm_api_demo/deploy/src/llm_demo.cpp" "%DEST%\sdk\examples\rkllm_api_demo\deploy\src\llm_demo.cpp"
call :get "%SDK%/rkllm-runtime/Linux/librkllm_api/include/rkllm.h" "%DEST%\sdk\rkllm-runtime\Linux\librkllm_api\include\rkllm.h"
call :get "%SDK%/rkllm-runtime/Linux/librkllm_api/aarch64/librkllmrt.so" "%DEST%\sdk\rkllm-runtime\Linux\librkllm_api\aarch64\librkllmrt.so"
call :get "%SDK%/LICENSE" "%DEST%\sdk\LICENSE"
call :get "%HF%/Qwen3.5-0.8B-rk3588/resolve/main/qwen3.5-0.8b_w8a8_rk3588.rkllm" "%DEST%\models\qwen3.5-0.8b_w8a8_rk3588.rkllm"
call :get "%HF%/Qwen3.5-2B-rk3588/resolve/main/qwen3.5-2b_w8a8_rk3588.rkllm" "%DEST%\models\qwen3.5-2b_w8a8_rk3588.rkllm"

copy /y "%~dp0run_on_axon.sh" "%DEST%\" >nul || set "FAILED=1"
copy /y "%~dp0prompts.txt" "%DEST%\" >nul || set "FAILED=1"

echo.
if defined FAILED (
  echo Something did not download. Check the internet and double-click this file again; it carries on where it stopped.
) else (
  echo All files are ready. Copy the whole axon_test folder to a USB drive with 5 GB free.
  explorer "%DEST%"
)
pause
exit /b 0

:get
if exist "%~2.ok" (
  echo Already have %~nx2
  exit /b 0
)
echo Downloading %~nx2 ...
curl.exe -fL --retry 5 -C - --create-dirs -o "%~2" "%~1"
if errorlevel 1 (
  set "FAILED=1"
  echo FAILED: %~nx2
  exit /b 1
)
echo ok>"%~2.ok"
exit /b 0
