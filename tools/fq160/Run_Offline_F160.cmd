@echo off
rem StatExplore v1.6.0 qualification runner FQ160 1.0.0-F160.0 - OFFLINE round (OWN-160-02, protocol G4 Part B).
rem Start from a NORMAL prompt. The runner checks the inputs and the disk inventory, then asks for administrator rights
rem ONCE (one UAC prompt) for offline\SX160_Offline_Firewall.ps1, which creates temporary outbound-block rules for every
rem executable bundled in the portable (program path only), verifies them in the ActiveStore, runs the positive network
rem controls and the offline workload, and ALWAYS removes exactly those rules and verifies the removal.
rem Declined prompt => BLOCKED (never PASS), nothing created.
rem Usage: Run_Offline_F160.cmd <portable zip> <acceptance kit zip>
rem        Run_Offline_F160.cmd -cleanup <stamp>        (after a killed run: removes ONLY SX160-OFFLINE-<stamp>-* rules)
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONUNBUFFERED=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYEXE="
if defined SX_FQ_PYEXE set "PYEXE=%SX_FQ_PYEXE%"
if not defined PYEXE if exist ".venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"
if not defined PYEXE goto badpython
if not exist "%PYEXE%" goto badpython
if /I "%~1"=="-cleanup" goto cleanup
if "%~2"=="" goto usage
"%PYEXE%" -B "%~dp0f160_offline.py" round --portable-zip "%~1" --kit-zip "%~2"
exit /b %ERRORLEVEL%
:cleanup
if "%~2"=="" goto usage
"%PYEXE%" -B "%~dp0f160_offline.py" --cleanup "%~2"
exit /b %ERRORLEVEL%
:usage
echo Usage: Run_Offline_F160.cmd ^<portable zip^> ^<acceptance kit zip^>   or   Run_Offline_F160.cmd -cleanup YYYYMMDD_HHMMSS_xxxxxxxx
exit /b 2
:badpython
echo BLOCKED: isolated audit Python not located (set SX_FQ_PYEXE or provide .venv). Do not install packages blindly.
exit /b 2
