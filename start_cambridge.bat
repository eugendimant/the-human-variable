@echo off
rem Double-click to start the Cambridge live class. Keep this window open. Close it to stop.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 start_cambridge.py
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python is not installed. Install it from https://www.python.org/downloads/ and double-click again.
  ) else (
    python start_cambridge.py
  )
)
pause
