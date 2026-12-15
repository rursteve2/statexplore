@echo off
rem SX-PERF-NEWWL-V160 - ONE owner-attended new-workload block (protocol G4 A7): calibration (2 warm-ups + 5) or timing
rem (2 warm-ups + 10) of the given workload ids on the FROZEN candidate (tier B). The session estimate is printed and a
rem session above 2.5 h is refused before any run.
rem Usage: perf_new_block.bat calibration|timing PORTABLE_DIR WORK_DIR IDS F151_RUNNER_DIR [BUDGETS_JSON] [PYTHON_EXE]
rem   IDS: comma-separated workload or variant ids (e.g. SC-W01,SC-W02,RE-W01). PYTHON_EXE or SX_PERF_PYTHON as for
rem   perf_block.bat. BUDGETS_JSON (timing only): the summary.json of the pinned calibration session.
setlocal EnableExtensions DisableDelayedExpansion
set "MODE=%~1"
set "PORTABLE=%~2"
set "WORK=%~3"
set "IDS=%~4"
set "RUNNER=%~5"
set "BUDGETS=%~6"
if not "%~7"=="" set "SX_PERF_PYTHON=%~7"
if "%RUNNER%"=="" goto usage
if "%SX_PERF_PYTHON%"=="" goto usage
if not exist "%SX_PERF_PYTHON%" goto usage
cd /d "%~dp0"
if not exist "%WORK%\tmp_controller" mkdir "%WORK%\tmp_controller"
set "TEMP=%WORK%\tmp_controller"
set "TMP=%WORK%\tmp_controller"
set "TMPDIR=%WORK%\tmp_controller"
set "OPENBLAS_NUM_THREADS=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONPATH="
set "PYTHONHOME="
set "QT_QPA_PLATFORM="
set "STATEXPLORE_RSCRIPT="
set "STATEXPLORE_R_LIB="
set "SX_BENCH_LAUNCHER=%SX_PERF_PYTHON%"
echo OWNER ATTESTATION (OWN-160-03): heavy applications (browsers, emulators, IDEs, other R / Python / StatExplore
echo sessions) are closed; there will be no interactive use of this PC during the block; Windows Update is not installing.
pause
set "ATT=confirmed at %date% %time%"
set "BARG="
if /I "%MODE%"=="timing" set "BARG=--budgets"
if /I "%MODE%"=="timing" if "%BUDGETS%"=="" goto usage
if defined BARG (
  "%SX_PERF_PYTHON%" -B "%~dp0perf_newwl_v160.py" session --mode %MODE% --portable "%PORTABLE%" --work "%WORK%" --ids %IDS% --f151-runner "%RUNNER%" --attested "%ATT%" --budgets "%BUDGETS%"
) else (
  "%SX_PERF_PYTHON%" -B "%~dp0perf_newwl_v160.py" session --mode %MODE% --portable "%PORTABLE%" --work "%WORK%" --ids %IDS% --f151-runner "%RUNNER%" --attested "%ATT%"
)
set "RC=%ERRORLEVEL%"
echo [%date% %time%] new-workload block finished (exit %RC%); summary: "%WORK%\summary.json"
endlocal & exit /b %RC%
:usage
echo Usage: perf_new_block.bat calibration^|timing PORTABLE_DIR WORK_DIR IDS F151_RUNNER_DIR [BUDGETS_JSON] [PYTHON_EXE]
endlocal & exit /b 2
