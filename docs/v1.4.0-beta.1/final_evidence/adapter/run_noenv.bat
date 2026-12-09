@echo off
set TEMP=E:\sx_tmp
set TMP=E:\sx_tmp
set PYTHONIOENCODING=utf-8
set QT_QPA_PLATFORM=offscreen
set OPENBLAS_NUM_THREADS=1
cd /d E:\sx_pb_full2\qa\ata_adapter
"C:\Users\<user>\Desktop\My stuff\statexplore\.venv\Scripts\python.exe" -X utf8 -m pytest tests -p no:cacheprovider -rs --junitxml=E:\sx_pb_work\final_evid\adapter\adapter_noenv.xml --basetemp=E:\sx_tmp\ata_final_noenv > E:\sx_pb_work\final_evid\adapter\adapter_noenv.txt 2>&1
echo EXIT=%ERRORLEVEL% >> E:\sx_pb_work\final_evid\adapter\adapter_noenv.txt
