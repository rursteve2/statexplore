@echo off
rem StatExplore ATA adapter: COMPLETE configured suite (directive 45C.2 section 5) with evidence accounting.
rem usage: run_configured_suite.bat <env.bat> <out folder> [<adapter tree>]
rem   <env.bat>       sets every ATA_* input (copy env_template.bat and fill in the final candidate's paths and pins)
rem   <out folder>    receives: run_mode.txt, ata_env.txt (the ATA_* variables only), archives_sha256.txt, collect.txt,
rem                   adapter_configured.xml / .txt (pytest -v, EXIT=), py313_unittest.txt (the stdlib-only
rem                   reviewer modules run directly under the second interpreter of ATA_XVER_PYTHONS),
rem                   nodes.csv / recon.json / recon.txt (tools\ata_junit_reconcile.py against skips.csv),
rem                   subtests.json (per-parent subtest record, beta.3), subtests_expected.csv (the expected
rem                   per-parent split and subtest ids derived from the tested tree's source by subtest_declaration.py,
rem                   BETA3-AUD-03 / RA-12)
rem   <adapter tree>  the PINNED checkout whose qa\ata_adapter is tested (default: this script's checkout)
rem ATA_SUITE_PYTHON (set in <env.bat>) is the project venv's python.exe. Run nothing else that starts R or
rem StatExplore meanwhile (SR08 orphan rule, memory: the run needs about 2 GB of free commit).
rem BETA2-AUD-04: ATA_REQUIRE_FROZEN=1 (set in <env.bat>) makes this a QUALIFICATION run: the frozen ATA_Controller.exe,
rem the frozen current and killed archives with their QA pins and a second interpreter are required (exit 65 before
rem anything runs when one is missing; test_xver asserts the archives' frozen mode). Without it the run is
rem SOURCE-ONLY: labelled so in run_mode.txt, recon.txt and recon.json, and NOT qualification evidence.
rem BETA2-AUD-06: the exit code combines the reconciliation, the --collect-only run and the 3.13 unittest run.
setlocal EnableDelayedExpansion
if "%~2"=="" (echo usage: run_configured_suite.bat ^<env.bat^> ^<out folder^> [^<adapter tree^>] & exit /b 64)
set "HERE=%~dp0"
set "TREE=%~3"
if "%TREE%"=="" for %%I in ("%HERE%..\..") do set "TREE=%%~fI"
set "OUT=%~f2"
if not exist "%OUT%" mkdir "%OUT%"
rem BETA3-AUD-11 / RA-11: every output of an earlier run in this folder is removed before anything else (also before a
rem refused qualification run): a stale subtests.json, nodes.csv, recon.json / recon.txt is never taken for this run
rem BETA3-RB-09: ata_env.txt and run_mode.txt too (a refused run leaves only its own REFUSED run_mode.txt)
del "%OUT%\subtests.json" "%OUT%\subtests_expected.csv" "%OUT%\subtests_expected.txt" "%OUT%\adapter_configured.xml" "%OUT%\adapter_configured.txt" "%OUT%\recon.json" "%OUT%\recon.txt" "%OUT%\nodes.csv" "%OUT%\collect.txt" "%OUT%\py313_unittest.txt" "%OUT%\archives_sha256.txt" "%OUT%\ata_env.txt" "%OUT%\run_mode.txt" "%OUT%\py_versions.txt" 2>nul
call "%~f1"
if "%ATA_SUITE_PYTHON%"=="" (echo ATA_SUITE_PYTHON not set in %~1 & exit /b 64)
set "PY2="
for /f "tokens=2 delims=;" %%P in ("%ATA_XVER_PYTHONS%") do set "PY2=%%P"
rem BETA2-RA-04: the two interpreters must really differ (resolved path and major.minor version)
set "PY1="
set "PY1F="
set "PY2F="
set "V1="
set "V2="
for /f "tokens=1 delims=;" %%P in ("%ATA_XVER_PYTHONS%") do (set "PY1=%%P" & set "PY1F=%%~fP")
if not "%PY2%"=="" for %%P in ("%PY2%") do set "PY2F=%%~fP"
if not "%PY2%"=="" (
  "%PY1%" -c "import sys;print(sys.version_info[0]*100+sys.version_info[1])" > "%OUT%\py_versions.txt" 2>nul
  set /p V1=<"%OUT%\py_versions.txt"
  "%PY2%" -c "import sys;print(sys.version_info[0]*100+sys.version_info[1])" > "%OUT%\py_versions.txt" 2>nul
  set /p V2=<"%OUT%\py_versions.txt"
  del "%OUT%\py_versions.txt" 2>nul
)
if "%ATA_REQUIRE_FROZEN%"=="1" (
  set "MODE=qualification"
  set "MISSING="
  if not exist "%ATA_FROZEN_CONTROLLER%" set "MISSING=!MISSING! ATA_FROZEN_CONTROLLER"
  if not exist "%ATA_CURRENT_ARCHIVE%" set "MISSING=!MISSING! ATA_CURRENT_ARCHIVE"
  if not exist "%ATA_CURRENT_KILLED%" set "MISSING=!MISSING! ATA_CURRENT_KILLED"
  if "%ATA_CURRENT_QA_SHA256%"=="" set "MISSING=!MISSING! ATA_CURRENT_QA_SHA256"
  if "%ATA_CURRENT_TREE_SHA256%"=="" set "MISSING=!MISSING! ATA_CURRENT_TREE_SHA256"
  if not exist "!PY2!" set "MISSING=!MISSING! ATA_XVER_PYTHONS(second interpreter)"
  if /i "!PY1F!"=="!PY2F!" set "MISSING=!MISSING! ATA_XVER_PYTHONS(two different interpreters: the same path twice)"
  if "!V1!"=="" set "MISSING=!MISSING! ATA_XVER_PYTHONS(first interpreter does not run)"
  if "!V1!"=="!V2!" set "MISSING=!MISSING! ATA_XVER_PYTHONS(two different major.minor versions: both !V1!)"
  if not "!MISSING!"=="" goto :refused
  > "%OUT%\run_mode.txt" echo MODE=QUALIFICATION: frozen controller, frozen current / killed archives and two interpreters required
) else (
  set "MODE=source-only"
  > "%OUT%\run_mode.txt" echo MODE=SOURCE-ONLY ^(NON-QUALIFYING^): ATA_REQUIRE_FROZEN is not 1; frozen evidence was not required
)
type "%OUT%\run_mode.txt"
set PYTHONPATH=
set PYTHONIOENCODING=utf-8
set PYTHONDONTWRITEBYTECODE=1
set QT_QPA_PLATFORM=offscreen
set OPENBLAS_NUM_THREADS=1
set ATA_ > "%OUT%\ata_env.txt"
"%ATA_SUITE_PYTHON%" -X utf8 "%HERE%archive_hashes.py" > "%OUT%\archives_sha256.txt"
cd /d "%TREE%\qa\ata_adapter"
"%ATA_SUITE_PYTHON%" -X utf8 -m pytest tests -p no:cacheprovider --collect-only -q > "%OUT%\collect.txt" 2>&1
set COLRC=%ERRORLEVEL%
rem beta.3 (BETA2-AUD-05 decision 5): the sx_subtest_record plugin (this folder) writes subtests.json, one record per
rem subtest, so the reconciliation can account every parent's subtests (a current run without it is REJECTED)
rem BETA3-AUD-11: outputs of an earlier run were removed at the start (a stale record is never reconciled),
rem and only the plugin module is put on PYTHONPATH (a private copy in %OUT%\_plugin), not this whole tools folder
if exist "%OUT%\_plugin" rmdir /s /q "%OUT%\_plugin"
mkdir "%OUT%\_plugin"
copy /y "%HERE%sx_subtest_record.py" "%OUT%\_plugin\sx_subtest_record.py" >nul
rem BETA3-AUD-03: the expected per-parent subtest split, derived from the tested tree's source (never from the record)
"%ATA_SUITE_PYTHON%" -X utf8 "%HERE%subtest_declaration.py" "%TREE%\qa\ata_adapter\tests" "%OUT%\subtests_expected.csv" > "%OUT%\subtests_expected.txt" 2>&1
set DECLRC=%ERRORLEVEL%
set "PYTHONPATH=%OUT%\_plugin"
"%ATA_SUITE_PYTHON%" -X utf8 -m pytest tests -p no:cacheprovider -p sx_subtest_record --sx-subtest-record "%OUT%\subtests.json" -v -rfEs --junitxml="%OUT%\adapter_configured.xml" --basetemp=%TEMP%\ata_configured > "%OUT%\adapter_configured.txt" 2>&1
>> "%OUT%\adapter_configured.txt" echo EXIT=%ERRORLEVEL%
set PYTHONPATH=
rmdir /s /q "%OUT%\_plugin" 2>nul
rem the reviewer-side modules are standard library only: run them directly under the second interpreter (3.13)
set PYRC=0
if not "%PY2%"=="" (
  cd /d "%TREE%\qa\ata_adapter\tests"
  rem an embeddable runtime ignores the current folder (._pth): put the tests folder on sys.path explicitly
  "%PY2%" -X utf8 -c "import sys,unittest;sys.path[:0]=['.','..'];unittest.main(module=None,argv=['unittest','-v','test_adapter','test_xver','test_process_records','test_v090','test_v0100','test_v0101','test_v0111','test_v0112','test_v0113','test_v0120','test_v0121'])" > "%OUT%\py313_unittest.txt" 2>&1
  set PYRC=!ERRORLEVEL!
  >> "%OUT%\py313_unittest.txt" echo EXIT=!PYRC!
) else (
  > "%OUT%\py313_unittest.txt" echo NOT RUN: ATA_XVER_PYTHONS names no second interpreter ^(source-only run; a qualification run refuses this^)
)
"%ATA_SUITE_PYTHON%" -X utf8 "%TREE%\tools\ata_junit_reconcile.py" --xml "%OUT%\adapter_configured.xml" --console "%OUT%\adapter_configured.txt" --collect "%OUT%\collect.txt" --skips "%HERE%skips.csv" --nodes-csv "%OUT%\nodes.csv" --json "%OUT%\recon.json" --require-pass --require-verbose --mode %MODE% --subtest-record "%OUT%\subtests.json" --subtests "%OUT%\subtests_expected.csv" --require-subtest-declaration --current > "%OUT%\recon.txt" 2>&1
set RC=%ERRORLEVEL%
if not "%DECLRC%"=="0" (
  >> "%OUT%\recon.txt" echo REJECTED: the expected subtest declaration could not be derived from the tested source ^(subtests_expected.txt^)
  if "%RC%"=="0" set RC=1
)
if not "%COLRC%"=="0" (
  >> "%OUT%\recon.txt" echo REJECTED: pytest --collect-only exited %COLRC%
  if "%RC%"=="0" set RC=1
)
if not "%PYRC%"=="0" (
  >> "%OUT%\recon.txt" echo REJECTED: the unittest run under the second interpreter exited %PYRC% ^(py313_unittest.txt^)
  if "%RC%"=="0" set RC=1
)
type "%OUT%\recon.txt"
endlocal & exit /b %RC%
:refused
> "%OUT%\run_mode.txt" echo MODE=QUALIFICATION REFUSED: missing or not found:!MISSING!
type "%OUT%\run_mode.txt"
endlocal & exit /b 65
