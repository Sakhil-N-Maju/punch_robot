@echo off
rem Downloads four fee and scholarship PDFs from www.adishankara.ac.in into data\site_raw\fees\
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
set "PY=%USERPROFILE%\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" tools\fetch_fee_sheets.py
echo.
echo Done. Tell Claude it has finished.
pause
