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

set "CAM=0"
set /p "CAM=Camera number (Enter = 0, try 1 for the USB webcam): "
"%PY%" tools\laptop_face_test.py --camera %CAM%
echo.
pause
