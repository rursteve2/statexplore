@echo off
rem Frozen QA pilots of the FINAL candidate for the configured ATA suite (adapter 0.9.0): a normal run and a genuine
rem killed-worker run (SR04: the controller kills workers at a 3 s limit). Run AFTER building the portable and the kit:
rem   python qa\ata_adapter\launcher\build_kit.py --qa-dir <dist>\StatExplore --out <kit dir>
rem usage: frozen_pilots.bat <pinned final tree> <portable StatExplore folder> <kit dir> <out folder> <python.exe>
rem   <kit dir>  the build_kit.py --out folder (holds StatExplore-1.4.0-ATA-Pilot-Kit\ and RELEASE_HASHES.txt)
rem Writes <out>\frozen\ATA_Pilot_*.zip, <out>\killed\ATA_Pilot_*.zip and their logs. Set in env.bat:
rem   ATA_CURRENT_ARCHIVE = the frozen zip, ATA_CURRENT_KILLED = the killed zip, ATA_CURRENT_QA_SHA256 /
rem   ATA_CURRENT_TREE_SHA256 = the "QA StatExplore.exe" / "QA_BUILD_SHA256SUMS.txt" lines of RELEASE_HASHES.txt,
rem   ATA_FROZEN_CONTROLLER = <kit dir>\StatExplore-1.4.0-ATA-Pilot-Kit\controller\ATA_Controller\ATA_Controller.exe,
rem   ATA_CANDIDATE_PORTABLE_DIR = <portable StatExplore folder>, ATA_CANDIDATE_SRC = <pinned final tree>\src.
rem The real display is used (no --gui-offscreen); do not touch mouse / keyboard while the windows open. Nothing else
rem that starts R or StatExplore may run meanwhile; check every non-pass of the killed run is "timeout after 3 s".
setlocal
if "%~5"=="" (echo usage: frozen_pilots.bat ^<tree^> ^<portable^> ^<kit dir^> ^<out^> ^<python.exe^> & exit /b 64)
set "TREE=%~f1"
set "QA=%~f2"
set "KIT=%~f3\StatExplore-1.4.0-ATA-Pilot-Kit"
set "OUT=%~f4"
set "PY=%~f5"
set PYTHONPATH=
set PYTHONIOENCODING=utf-8
set OPENBLAS_NUM_THREADS=1
rem neutral TEMP: the frozen GUI worker writes generated R code that embeds %TEMP% (keep profile paths out of evidence)
set "TEMP=E:\sx_tmp\ata_frozen"
set "TMP=E:\sx_tmp\ata_frozen"
if not exist "%TEMP%" mkdir "%TEMP%"
set PYTHONDONTWRITEBYTECODE=1
for /f "usebackq tokens=1" %%H in ("%KIT%\QA_EXE_SHA256.txt") do set "QASHA=%%H"
if not exist "%OUT%" mkdir "%OUT%"
cd /d "%TREE%\qa\ata_adapter"
"%PY%" -X utf8 -c "import sys;sys.path.insert(0,'.');from controller.adapter import controller_digest,ADAPTER_VERSION;print('ADAPTER',ADAPTER_VERSION,'DIGEST',controller_digest())" > "%OUT%\digest.txt"
type "%OUT%\digest.txt"
set ARGS=--source E:\sx_ata_work\in\statexplore-1.4.0-alpha.2-source.zip --portable E:\sx_ata_work\in\StatExplore-1.4.0-alpha.2-portable.zip --fixtures E:\sx_ata_work\in\StatExplore_Permanent_Fixtures_v0.16.0.zip --rscript "%QA%\R\bin\x64\Rscript.exe" --rlib "%QA%\rlib" --worker-exe "%QA%\StatExplore.exe" --worker-sha %QASHA% --worker-tree "%KIT%\QA_BUILD_SHA256SUMS.txt" --candidate-runtime --gui
"%PY%" -X utf8 controller\adapter.py %ARGS% --out "%OUT%\frozen" > "%OUT%\frozen.log" 2>&1
>> "%OUT%\frozen.log" echo exit %ERRORLEVEL%
"%PY%" -X utf8 controller\adapter.py %ARGS% --out "%OUT%\killed" --timeout 3 > "%OUT%\killed.log" 2>&1
>> "%OUT%\killed.log" echo exit %ERRORLEVEL%
endlocal
