@echo off
rem Double-click to start the Cambridge live class. Keep this window open. Close it to stop.
cd /d "%~dp0"
if not exist "%~dp0start_cambridge.py" (
  echo Unzip the folder first: right-click the zip file, choose Extract All, then double-click start_cambridge.bat inside the new folder.
  pause
  exit /b 1
)
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python is not installed. Install Python 3.10 or newer from https://www.python.org/downloads/
  echo In the installer, tick "Add python.exe to PATH". Then double-click start_cambridge.bat again.
  pause
  exit /b 1
)
%PY% start_cambridge.py
if errorlevel 9 exit /b 0
pause
