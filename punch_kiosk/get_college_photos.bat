@echo off
rem Downloads 20 college photos (about 25 MB) from adishankara.ac.in, then crops and shrinks them.
setlocal
cd /d "%~dp0"
set "PY=%USERPROFILE%\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" get_college_photos.py
pause
