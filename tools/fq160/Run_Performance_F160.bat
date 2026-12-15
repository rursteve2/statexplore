@echo off
rem PERF round of runner 1.0.0-F160.0: binding check, then the owner-attended harness blocks (tools\perf_block.bat).
rem Usage: Run_Performance_F160.bat <python.exe> <candidate portable ZIP> <extracted candidate source root>
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
if "%~3"=="" goto usage
"%~1" -B "%~dp0perf_round_f160.py" check --portable-zip "%~2" --source "%~3"
exit /b %ERRORLEVEL%
:usage
echo Usage: Run_Performance_F160.bat ^<python.exe^> ^<candidate portable ZIP^> ^<extracted candidate source root^>
exit /b 2
