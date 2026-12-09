@echo off
rem StatExplore ATA adapter suite, configured run at c311f9b5bd32128470344320356ce0e248466e3b (E:\sx_pb_full2, read-only)
setlocal
set TEMP=E:\sx_tmp
set TMP=E:\sx_tmp
set PYTHONPATH=
set PYTHONIOENCODING=utf-8
set PYTHONDONTWRITEBYTECODE=1
set QT_QPA_PLATFORM=offscreen
set OPENBLAS_NUM_THREADS=1
rem --- accepted alpha.2 inputs (pinned in controller/adapter.py) ---
set ATA_FIXTURES_ZIP=E:\sx_ata_work\in\StatExplore_Permanent_Fixtures_v0.16.0.zip
set ATA_SOURCE_ZIP=E:\sx_ata_work\in\statexplore-1.4.0-alpha.2-source.zip
set ATA_PORTABLE_ZIP=E:\sx_ata_work\in\StatExplore-1.4.0-alpha.2-portable.zip
set ATA_PORTABLE_DIR=E:\sx_ata_work\portable\StatExplore
set ATA_QA_SOURCE_ZIP=E:\sx_ata_work\release\statexplore-1.4.0-alpha.2-QA-ATA-source.zip
rem --- candidate (beta.1) ---
set ATA_CANDIDATE_PORTABLE_DIR=E:\sx_pb_work\portable\StatExplore
set ATA_CANDIDATE_SRC=E:\sx_pb_full2\src
set ATA_X17_GUI=1
set ATA_X18_GUI=1
rem --- current adapter 0.8.0 evidence ---
set ATA_EVIDENCE_ZIP=E:\sx_pb_work\kit\pilot\ATA_Pilot_20261208_174415_62e3453d.zip
set ATA_CURRENT_ARCHIVE=E:\sx_pb_work\evid\StatExplore-1.4.0-beta.1-Evidence\ATA_Pilot_20261208_181545_f7421e21.zip
set ATA_CURRENT_QA_SHA256=3566a4417b3f23055db91e674333cd08c2489842a011731241de7a2c626ad9f8
set ATA_CURRENT_TREE_SHA256=a57b06168dd76cfdf362d23e7a9b355e81cd6df7c487504742758fb39a26956f
set ATA_FROZEN_CONTROLLER=E:\sx_pb_work\pilotkit\StatExplore-1.4.0-beta.1-ATA-Pilot-Kit\controller\ATA_Controller\ATA_Controller.exe
rem no adapter-0.8.0 killed (SR04 / short --timeout) archive exists locally:
set ATA_CURRENT_KILLED=
set ATA_KILLED_SOURCE_ZIP=
set ATA_XVER_PYTHONS=C:\Users\<user>\AppData\Local\Programs\Python\Python311\python.exe;E:\sx_w0c_work\py\py313\python.exe
rem --- historical archives (pinned in controller/review.py LEGACY_ARCHIVES / test files) ---
set ATA_LEGACY_EVIDENCE_ZIP=E:\sx_ata_work\results\run4\ATA_Pilot_20261129_142510_e77e166e.zip
set ATA_QA3_ARCHIVE=E:\sx_w0d_work\orig\ATA_Pilot_20261130_122223_a30a5377.zip
set ATA_KILLED_ARCHIVE=E:\sx_w0d_work\orig\sr04_post_d10.zip
set ATA_QA4_ARCHIVE=E:\sx_w0d_work\orig\ATA_Pilot_20261130_155143_340ded39.zip
set ATA_QA4_KILLED=E:\sx_w0d_work\orig\ATA_Pilot_20261130_155258_23c05f7d.zip
set ATA_LEGACY33_ZIPS=E:\Downloads\ATA_Pilot_20261130_231943_ede208ad.zip;E:\sx_w0d_work\owner_dry_c4\StatExplore-1.4.0-alpha.2-QA-ATA5-Pilot-Kit\results\ATA_Pilot_20261130_214731_22135fdd.zip;E:\sx_w0d_work\stress_c4\sr04_1\ATA_Pilot_20261130_214848_dfec12bf.zip;E:\sx_w0d_work\runs\candg_c4\ATA_Pilot_20261130_214505_cc885940.zip;E:\sx_a3_work\ata\runs\base88\ATA_Pilot_20261202_044223_60324b66.zip
set ATA_LEGACY40_ZIPS=E:\sx_a3_work\ata\runs\x14_final\ATA_Pilot_20261202_045113_840d64bd.zip;E:\sx_a3_work\ata\runs\fix_f85\ATA_Pilot_20261202_074832_6d59570a.zip
set ATA_LEGACY41_ZIPS=E:\sx_a3_work\ata\runs\fix_994\ATA_Pilot_20261202_080854_2778eeeb.zip;E:\sx_a3_work\audit21\runs\aud21\ATA_Pilot_20261202_090427_238cf614.zip
set ATA_LEGACY42_ZIPS=E:\sx_a3_work\ata\runs\fix_2aa\ATA_Pilot_20261202_094403_053776d7.zip
set ATA_LEGACY43_ZIPS=E:\sx_a3_work\ata\runs\fix_a92\ATA_Pilot_20261202_101752_01b442ae.zip
set ATA_LEGACY44_ZIPS=E:\sx_pb_full2\docs\v1.4.0-alpha.3\evidence\ata\ATA_Pilot_20261202_121758_d14188da.zip;E:\sx_pb_full2\docs\v1.4.0-alpha.3\evidence\ata\ATA_Pilot_20261202_141858_2d949e28.zip;E:\sx_pb_full2\docs\v1.4.0-alpha.3\evidence\ata\ATA_Pilot_20261202_142202_be85cc1b.zip
set ATA_LEGACY44_QA_SHA256=c123a9cae9137bc7ba1aac8a630baa909798afde195e9c38d0f1e89797c1fcda
set ATA_LEGACY44_TREE_SHA256=4b69f4be04286f59803c61e4ad8b898abe09ba63f0b3cd21b9432a1253986f11
set ATA_LEGACY45_ZIPS=E:\sx_pb_full2\docs\v1.4.0-alpha.3\evidence\ata\ATA_Pilot_20261202_191209_bdf75a9c.zip;E:\sx_pb_full2\docs\v1.4.0-alpha.3\evidence\ata\ATA_Pilot_20261202_193248_bc7846b6.zip;E:\sx_pb_full2\docs\v1.4.0-alpha.3\evidence\ata\ATA_Pilot_20261202_193535_db2338b7.zip
set ATA_LEGACY45_QA_SHA256=f16a48c8330b83303ea4c242c2f5662db848b77a19fb4301eed14d127334e9d6
set ATA_LEGACY45_TREE_SHA256=60ac643de26d4c2b18171fcf23b35b32c600209247767f3591294bd186d8478d
set ATA_LEGACY50_ZIPS=E:\sx_a5_work\ata\runs\cand_07b977e\ATA_Pilot_20261203_222021_eddbae60.zip
set ATA_LEGACY60_ZIPS=E:\sx_a6_work\ata\runs\cand_db03617\ATA_Pilot_20261207_071816_64c6782c.zip;E:\sx_a6_work\evid\StatExplore-1.4.0-alpha.6-Evidence\ATA_Pilot_20261207_100405_aab0aa7b.zip
set ATA_LEGACY70_ZIPS=E:\sx_a7_work\kit\runs\ATA_Pilot_20261208_021041_de1e7c91.zip;E:\sx_a7_work\evid\StatExplore-1.4.0-alpha.7-Evidence\ATA_Pilot_20261208_041044_37b6b86a.zip
set OUT=E:\sx_pb_work\final_evid\adapter
set > %OUT%\adapter_env.env.txt
cd /d E:\sx_pb_full2\qa\ata_adapter
"C:\Users\<user>\Desktop\My stuff\statexplore\.venv\Scripts\python.exe" -X utf8 -m pytest tests -p no:cacheprovider -rs --junitxml=%OUT%\adapter_env.xml --basetemp=E:\sx_tmp\ata_final > %OUT%\adapter_env.txt 2>&1
echo EXIT=%ERRORLEVEL% >> %OUT%\adapter_env.txt
endlocal
