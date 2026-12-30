@echo off
rem Live face recognition test on this laptop. Double-click me.
cd /d "%~dp0"
set "PY=%USERPROFILE%\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"

"%PY%" -c "import numpy, cv2, onnxruntime" >nul 2>&1
if errorlevel 1 (
  echo Installing numpy, opencv-python and onnxruntime, one time only...
  "%PY%" -m pip install numpy opencv-python onnxruntime
)

choice /c 012 /t 5 /d 0 /m "Camera number (0 starts in 5 seconds, press 1 for the USB webcam)"
set /a CAM=%errorlevel%-1
"%PY%" tools\laptop_face_test.py --camera %CAM%
echo.
pause
