@echo off
set TEMP=E:\sx_tmp
set TMP=E:\sx_tmp
set PYTHONPATH=
set PYTHONDONTWRITEBYTECODE=1
set A=E:\sx_pb_work\evid\StatExplore-1.4.0-beta.1-Evidence\ATA_Pilot_20261208_181545_f7421e21.zip
set F=E:\sx_ata_work\in\StatExplore_Permanent_Fixtures_v0.16.0.zip
set P=--worker-sha 3566a4417b3f23055db91e674333cd08c2489842a011731241de7a2c626ad9f8 --worker-tree-sha a57b06168dd76cfdf362d23e7a9b355e81cd6df7c487504742758fb39a26956f
cd /d E:\sx_pb_full2\qa\ata_adapter
C:\Users\<user>\AppData\Local\Programs\Python\Python311\python.exe -X utf8 controller\review.py %A% %F% %P% > E:\sx_pb_work\final_evid\adapter\diag\rev_py311.txt 2>&1
echo EXIT=%ERRORLEVEL% >> E:\sx_pb_work\final_evid\adapter\diag\rev_py311.txt
E:\sx_w0c_work\py\py313\python.exe -X utf8 controller\review.py %A% %F% %P% > E:\sx_pb_work\final_evid\adapter\diag\rev_py313.txt 2>&1
echo EXIT=%ERRORLEVEL% >> E:\sx_pb_work\final_evid\adapter\diag\rev_py313.txt
"C:\Users\<user>\Desktop\My stuff\statexplore\.venv\Scripts\python.exe" -X utf8 controller\review.py %A% %F% %P% > E:\sx_pb_work\final_evid\adapter\diag\rev_venv.txt 2>&1
echo EXIT=%ERRORLEVEL% >> E:\sx_pb_work\final_evid\adapter\diag\rev_venv.txt
E:\sx_pb_work\pilotkit\StatExplore-1.4.0-beta.1-ATA-Pilot-Kit\controller\ATA_Controller\ATA_Controller.exe review %A% %F% %P% > E:\sx_pb_work\final_evid\adapter\diag\rev_frozen.txt 2>&1
echo EXIT=%ERRORLEVEL% >> E:\sx_pb_work\final_evid\adapter\diag\rev_frozen.txt
