@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
py -3.12 -m venv .venv
if not errorlevel 1 goto install
py -3.11 -m venv .venv
if not errorlevel 1 goto install
echo Please install Python 3.12 or 3.11 from python.org, then rerun this file.
pause
exit /b 1
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Dependency installation failed. Check connection and Python version.
    pause
    exit /b 1
)
echo Ready. Double-click START_ATLASGEO.bat.
pause
