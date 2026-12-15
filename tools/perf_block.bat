@echo off
rem SX-BENCH-FROZEN 1.1.0 - ONE owner-attended block of the v1.6.0 matched performance session (protocol G4 Part A,
rem OWN-160-03 / OWN-160-12). The only thing the owner is asked to let run while the PC is idle.
rem Usage: perf_block.bat SESSION_DIR BLOCK_NUMBER [PYTHON_EXE]
rem   PYTHON_EXE (or the variable SX_PERF_PYTHON): the existing Windows Python 3.11.1 venv python.exe with numpy and
rem   PyInstaller (the same CPython as the frozen builds). Nothing is installed.
rem What it does: verifies every artifact against the official SHA-256, prints the attestation text and waits for
rem Enter, runs exactly one block (warm-ups + whole repetitions; resumable), prints the next command.
setlocal EnableExtensions DisableDelayedExpansion
set "SESSION=%~1"
set "BLOCK=%~2"
if "%SESSION%"=="" goto usage
if "%BLOCK%"=="" goto usage
if not "%~3"=="" set "SX_PERF_PYTHON=%~3"
if "%SX_PERF_PYTHON%"=="" goto usage
if not exist "%SX_PERF_PYTHON%" goto nopython
cd /d "%~dp0"
rem every measured process gets its own TEMP inside the session (harness child_env); the controller's TEMP is on E: too
if not exist "%SESSION%\tmp_controller" mkdir "%SESSION%\tmp_controller"
set "TEMP=%SESSION%\tmp_controller"
set "TMP=%SESSION%\tmp_controller"
set "TMPDIR=%SESSION%\tmp_controller"
set "OPENBLAS_NUM_THREADS=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONPATH="
set "PYTHONHOME="
set "QT_QPA_PLATFORM="
set "R_LIBS="
set "R_LIBS_USER="
set "STATEXPLORE_RSCRIPT="
set "STATEXPLORE_R_LIB="
rem reviewer-fix1 controller identity: only this launcher (the venv redirector) running this harness is excluded
set "SX_BENCH_LAUNCHER=%SX_PERF_PYTHON%"
echo [%date% %time%] identity check of every artifact (official SHA-256) ...
"%SX_PERF_PYTHON%" -B "%~dp0sx_bench_frozen.py" verify --session "%SESSION%"
if errorlevel 1 goto blocked
"%SX_PERF_PYTHON%" -B "%~dp0sx_bench_frozen.py" block --session "%SESSION%" --block %BLOCK%
set "RC=%ERRORLEVEL%"
echo.
echo [%date% %time%] block %BLOCK% finished (exit %RC%). The status above names the next command, normally:
set /a NEXT=%BLOCK%+1
echo   perf_block.bat "%SESSION%" %NEXT%
echo After the last block: "%SX_PERF_PYTHON%" -B "%~dp0sx_bench_frozen.py" compare-session --session "%SESSION%"
endlocal & exit /b %RC%
:usage
echo Usage: perf_block.bat SESSION_DIR BLOCK_NUMBER [PYTHON_EXE]   (or set SX_PERF_PYTHON)
endlocal & exit /b 2
:nopython
echo BLOCKED: python.exe not found: %SX_PERF_PYTHON%
endlocal & exit /b 2
:blocked
echo BLOCKED: artifact identity check failed. Nothing was run. Return this window's text.
endlocal & exit /b 2
