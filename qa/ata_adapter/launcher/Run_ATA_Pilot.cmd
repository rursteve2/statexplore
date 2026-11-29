@echo off
setlocal
rem StatExplore Application Testing Adapter - frozen QA pilot launcher (no Python or R packages needed).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run_ATA_Pilot.ps1"
set RC=%ERRORLEVEL%
echo.
echo Finished (exit %RC%). Exit code 2 is the normal end of a pilot run and is NOT an acceptance verdict.
pause
exit /b %RC%
