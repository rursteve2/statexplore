@echo off
rem StatExplore consolidated acceptance run (v1.9.0 contract SX-ACC-1.9.0-1 = SX-ACC-1.8.1-1 + case X190; v1.8.1 contract SX-ACC-1.8.1-1 = SX-ACC-1.8.0-1 + case X181; v1.8.0 contract SX-ACC-1.8.0-1 = SX-ACC-1.7.1-1 + cases X180 and P180; v1.7.1 contract SX-ACC-1.7.1-1 = SX-ACC-1.7.0-1 + case X171; v1.7.0 contract SX-ACC-1.7.0-1 = SX-ACC-1.6.3-1 + case S170; v1.6.3 contract SX-ACC-1.6.3-1 = SX-ACC-1.6.2-1 + case X163; v1.6.2 contract SX-ACC-1.6.2-1 = SX-ACC-1.6.1-1 + case X162; v1.6.1 contract SX-ACC-1.6.1-1 = SX-ACC-1.6.0-1 + case X161; v1.6.0 contract SX-ACC-1.6.0-1 = SX-ACC-1.5.1-1 + case V16, fixtures 50S / 52S; v1.5.1 contract SX-ACC-1.5.1-1 = SX-ACC-1.5.0-1 + case X151; v1.5.0 contract SX-ACC-1.5.0-1 = SX-ACC-1.4.0-1 (the beta.3 contract + case F1) + cases C15, P15, R15, T15, M15, N1; a full acceptance needs -RealDisplay). No installation, no network, no upload.
rem Usage:  Run_Acceptance.cmd                               (asks for StatExplore.exe with a file dialog)
rem         Run_Acceptance.cmd "D:\path\StatExplore.exe"     (that exact executable; never another copy)
rem         Run_Acceptance.cmd "D:\path\StatExplore.exe" -RealDisplay   (the full v1.5.1 acceptance: N1 needs the real display)
rem         Run_Acceptance.cmd "D:\path\StatExplore.exe" -Quick
rem The PowerShell script runs with a process-local execution policy (the system policy is not changed).
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run_Acceptance.ps1" %*
set RC=%ERRORLEVEL%
pause
exit /b %RC%
