@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo BLOCKED: Python launcher not installed. Do not install anything for this pilot yet.
  pause
  exit /b 2
)
py -3 -c "import pandas,numpy,scipy; print('Python dependencies available')"
if errorlevel 1 (
  echo BLOCKED: source-run dependencies not available. Contact developer for preconfigured QA build.
  pause
  exit /b 2
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Select_Source_Pilot.ps1"
pause
