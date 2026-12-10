@echo off
rem StatExplore consolidated acceptance run (v1.4.0 final contract SX-ACC-1.4.0-1 = the beta.3 contract + case F1). No installation, no network, no upload.
rem Usage:  Run_Acceptance.cmd                               (asks for StatExplore.exe with a file dialog)
rem         Run_Acceptance.cmd "D:\path\StatExplore.exe"     (that exact executable; never another copy)
rem         Run_Acceptance.cmd "D:\path\StatExplore.exe" -Quick
rem The PowerShell script runs with a process-local execution policy (the system policy is not changed).
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run_Acceptance.ps1" %*
set RC=%ERRORLEVEL%
pause
exit /b %RC%
