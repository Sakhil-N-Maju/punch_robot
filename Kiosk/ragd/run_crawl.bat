@echo off
rem Saves the text of the public college website into data\site_raw\ for review.
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
set "PY=%USERPROFILE%\miniconda3\python.exe"
if not exist "%PY%" set "PY=python"
echo This reads the public pages and PDFs of www.adishankara.ac.in (up to about 300 MB).
echo It can take 10 to 20 minutes. Leave this window open.
"%PY%" tools\crawl_site.py
echo.
echo Done. Tell Claude it has finished.
pause
