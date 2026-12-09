@echo off
rem StatExplore ATA adapter: COMPLETE configured suite (directive 45C.2 section 5) with evidence accounting.
rem usage: run_configured_suite.bat <env.bat> <out folder> [<adapter tree>]
rem   <env.bat>       sets every ATA_* input (copy env_template.bat and fill in the final candidate's paths and pins)
rem   <out folder>    receives: ata_env.txt (the ATA_* variables only), archives_sha256.txt, collect.txt,
rem                   adapter_configured.xml / .txt (pytest -v, EXIT=), py313_unittest.txt (the stdlib-only
rem                   reviewer modules run directly under the second interpreter of ATA_XVER_PYTHONS),
rem                   nodes.csv / recon.json / recon.txt (tools\ata_junit_reconcile.py against skips.csv)
rem   <adapter tree>  the PINNED checkout whose qa\ata_adapter is tested (default: this script's checkout)
rem ATA_SUITE_PYTHON (set in <env.bat>) is the project venv's python.exe. Run nothing else that starts R or
rem StatExplore meanwhile (SR08 orphan rule, memory: the run needs about 2 GB of free commit).
setlocal EnableDelayedExpansion
if "%~2"=="" (echo usage: run_configured_suite.bat ^<env.bat^> ^<out folder^> [^<adapter tree^>] & exit /b 64)
set "HERE=%~dp0"
set "TREE=%~3"
if "%TREE%"=="" for %%I in ("%HERE%..\..") do set "TREE=%%~fI"
set "OUT=%~f2"
if not exist "%OUT%" mkdir "%OUT%"
call "%~f1"
if "%ATA_SUITE_PYTHON%"=="" (echo ATA_SUITE_PYTHON not set in %~1 & exit /b 64)
set PYTHONPATH=
set PYTHONIOENCODING=utf-8
set PYTHONDONTWRITEBYTECODE=1
set QT_QPA_PLATFORM=offscreen
set OPENBLAS_NUM_THREADS=1
set ATA_ > "%OUT%\ata_env.txt"
"%ATA_SUITE_PYTHON%" -X utf8 "%HERE%archive_hashes.py" > "%OUT%\archives_sha256.txt"
cd /d "%TREE%\qa\ata_adapter"
"%ATA_SUITE_PYTHON%" -X utf8 -m pytest tests -p no:cacheprovider --collect-only -q > "%OUT%\collect.txt" 2>&1
"%ATA_SUITE_PYTHON%" -X utf8 -m pytest tests -p no:cacheprovider -v -rfEs --junitxml="%OUT%\adapter_configured.xml" --basetemp=%TEMP%\ata_configured > "%OUT%\adapter_configured.txt" 2>&1
>> "%OUT%\adapter_configured.txt" echo EXIT=%ERRORLEVEL%
rem the reviewer-side modules are standard library only: run them directly under the second interpreter (3.13)
set "PY2="
for /f "tokens=2 delims=;" %%P in ("%ATA_XVER_PYTHONS%") do set "PY2=%%P"
if not "%PY2%"=="" (
  cd /d "%TREE%\qa\ata_adapter\tests"
  rem an embeddable runtime ignores the current folder (._pth): put the tests folder on sys.path explicitly
  "%PY2%" -X utf8 -c "import sys,unittest;sys.path[:0]=['.','..'];unittest.main(module=None,argv=['unittest','-v','test_adapter','test_xver','test_process_records','test_v090'])" > "%OUT%\py313_unittest.txt" 2>&1
  >> "%OUT%\py313_unittest.txt" echo EXIT=!ERRORLEVEL!
)
"%ATA_SUITE_PYTHON%" -X utf8 "%TREE%\tools\ata_junit_reconcile.py" --xml "%OUT%\adapter_configured.xml" --console "%OUT%\adapter_configured.txt" --collect "%OUT%\collect.txt" --skips "%HERE%skips.csv" --nodes-csv "%OUT%\nodes.csv" --json "%OUT%\recon.json" --require-pass > "%OUT%\recon.txt" 2>&1
set RC=%ERRORLEVEL%
type "%OUT%\recon.txt"
endlocal & exit /b %RC%
