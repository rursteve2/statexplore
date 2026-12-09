@echo off
setlocal
set TEMP=E:\sx_tmp
set TMP=E:\sx_tmp
set OPENBLAS_NUM_THREADS=1
set PYTHONIOENCODING=utf-8
set QT_QPA_PLATFORM=offscreen
set STATEXPLORE_RSCRIPT=E:\sx_pb_work\portable\StatExplore\R\bin\x64\Rscript.exe
set STATEXPLORE_R_LIB=E:\sx_pb_work\portable\StatExplore\rlib
set PYTHONPATH=E:\sx_pb_work\final_evid\audit\%1\src
cd /d E:\sx_pb_work\final_evid\audit\%1
"C:\Users\<user>\Desktop\My stuff\statexplore\.venv\Scripts\python.exe" -m pytest -q -p no:cacheprovider -rfEs --basetemp=E:\sx_tmp\aud_%1 tests\test_pb_integ.py "tests\test_pb_teach.py::test_ext_a7_03_switch_a_to_b_clears_output_guards_actions_and_b_draw_is_b" "tests\test_pb_teach.py::test_ext_a7_03_delayed_previous_generation_completions_are_dropped" tests\test_pb_teach.py::test_ext_a7_02_finder_uses_saved_diagnostics --timeout=900 > E:\sx_pb_work\final_evid\audit\red_%1.txt 2>&1
echo exit %ERRORLEVEL% >> E:\sx_pb_work\final_evid\audit\red_%1.txt
endlocal
