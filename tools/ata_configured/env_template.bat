@echo off
rem Inputs of the COMPLETE configured ATA adapter suite (adapter 0.14.0, v1.9.0; 0.13.1: v1.8.1; 0.13.0: v1.8.0; 0.12.1: v1.7.1; 0.12.0: v1.7.0; 0.11.3: v1.6.3; 0.11.2: v1.6.2; 0.11.1: v1.6.1; 0.11.0: v1.6.0; 0.10.1: v1.5.1; 0.10.0: v1.5.0; 0.9.0: Beta.2, Beta.3, v1.4.0). Copy, fill in, keep the copy private
rem (it names local paths). <...> = to fill in. Every archive is identified by SHA-256 in archives_sha256.txt.
rem BETA2-AUD-04: 1 = QUALIFICATION run (the frozen controller and frozen current / killed archives are required;
rem run_configured_suite.bat exits 65 without them). Leave it unset only for a SOURCE-ONLY (non-qualifying) run.
set ATA_REQUIRE_FROZEN=1
rem ---- interpreters ---------------------------------------------------------------------------------------------------
set "ATA_SUITE_PYTHON=<repo>\.venv\Scripts\python.exe"
rem reviewer runtimes: CPython 3.11 and 3.13 (os.pathsep = ;); the second one also runs the stdlib-only modules directly
set "ATA_XVER_PYTHONS=<Python311>\python.exe;<py313>\python.exe"
rem the frozen ATA_Controller.exe of THIS candidate's pilot kit (rebuilt by the integrator; 0.13.1's cannot review 0.14.0)
set "ATA_FROZEN_CONTROLLER=<kit>\StatExplore-1.9.0-ATA-Pilot-Kit\controller\ATA_Controller\ATA_Controller.exe"
rem ---- accepted alpha.2 inputs (pinned in controller/adapter.py) ------------------------------------------------------
set "ATA_FIXTURES_ZIP=<in>\StatExplore_Permanent_Fixtures_v0.16.0.zip"
set "ATA_SOURCE_ZIP=<in>\statexplore-1.4.0-alpha.2-source.zip"
set "ATA_PORTABLE_ZIP=<in>\StatExplore-1.4.0-alpha.2-portable.zip"
set "ATA_PORTABLE_DIR=<extracted alpha.2 portable>\StatExplore"
set "ATA_QA_SOURCE_ZIP=<release>\statexplore-1.4.0-alpha.2-QA-ATA-source.zip"
rem ---- candidate (v1.9.0, reports 1.9.0; its runtime bundles mice 3.20.0 + GLMMadaptive 0.9-9 + lavaan / pbivnorm / quadprog / semTools + metafor and its dependencies + pscl) ------
set "ATA_CANDIDATE_PORTABLE_DIR=<extracted StatExplore-1.9.0-portable.zip>\StatExplore"
set "ATA_CANDIDATE_SRC=<pinned final tree>\src"
set ATA_X17_GUI=1
set ATA_X18_GUI=1
rem adapter 0.12.0 - 0.14.0: the x21 worker on ATA_CANDIDATE_SRC with real R (r/library + r/library_v170 of that tree), test_v0120 LiveSource
set ATA_X21_LIVE=1
rem ---- current adapter 0.14.0 evidence -------------------------------------------------------------------------------
rem source pilot with --gui (tests x14 ... x18, negative controls)
set "ATA_EVIDENCE_ZIP=<runs>\cand\ATA_Pilot_*.zip"
rem frozen QA pilot of the final portable (kit run), its QA program pins (RELEASE_HASHES of the kit)
set "ATA_CURRENT_ARCHIVE=<runs>\frozen\ATA_Pilot_*.zip"
set "ATA_CURRENT_QA_SHA256=<sha256 of StatExplore.exe>"
set "ATA_CURRENT_TREE_SHA256=<sha256 of QA_BUILD_SHA256SUMS.txt>"
rem a GENUINE killed-worker archive of THIS adapter (frozen SR04: the kit controller run with --timeout 2 or 4)
set "ATA_CURRENT_KILLED=<runs>\killed\ATA_Pilot_*.zip"
rem the historical 0.6.0 source-pilot interruption contract (genuine, pinned in review.LEGACY_ARCHIVES: 447a4cc0...)
set "ATA_KILLED_SOURCE_ZIP=<killed>\ATA_Pilot_20261209_021920_c7d24f2a.zip"
rem ---- historical archives (pinned in controller/review.py LEGACY_ARCHIVES / test files) ---------------------------
set "ATA_LEGACY_EVIDENCE_ZIP=<...>\ATA_Pilot_20261129_142510_e77e166e.zip"
set "ATA_QA3_ARCHIVE=<...>\ATA_Pilot_20261130_122223_a30a5377.zip"
set "ATA_KILLED_ARCHIVE=<...>\sr04_post_d10.zip"
set "ATA_QA4_ARCHIVE=<...>\ATA_Pilot_20261130_155143_340ded39.zip"
set "ATA_QA4_KILLED=<...>\ATA_Pilot_20261130_155258_23c05f7d.zip"
set "ATA_LEGACY33_ZIPS=<five 0.3.3 archives, ; separated>"
set "ATA_LEGACY40_ZIPS=<two 0.4.0 archives>"
set "ATA_LEGACY41_ZIPS=<two 0.4.1 archives>"
set "ATA_LEGACY42_ZIPS=<one 0.4.2 archive>"
set "ATA_LEGACY43_ZIPS=<one 0.4.3 archive>"
set "ATA_LEGACY44_ZIPS=<three 0.4.4 archives>"
set "ATA_LEGACY44_QA_SHA256=c123a9cae9137bc7ba1aac8a630baa909798afde195e9c38d0f1e89797c1fcda"
set "ATA_LEGACY44_TREE_SHA256=4b69f4be04286f59803c61e4ad8b898abe09ba63f0b3cd21b9432a1253986f11"
set "ATA_LEGACY45_ZIPS=<three 0.4.5 archives>"
set "ATA_LEGACY45_QA_SHA256=f16a48c8330b83303ea4c242c2f5662db848b77a19fb4301eed14d127334e9d6"
set "ATA_LEGACY45_TREE_SHA256=60ac643de26d4c2b18171fcf23b35b32c600209247767f3591294bd186d8478d"
set "ATA_LEGACY50_ZIPS=<one 0.5.0 archive>"
set "ATA_LEGACY60_ZIPS=<two 0.6.0 archives: 64c6782c, aab0aa7b>"
set "ATA_LEGACY70_ZIPS=<two 0.7.0 archives: de1e7c91, 37b6b86a>"
rem adapter 0.8.0 (Beta.1) archives, --legacy since 0.9.0: 62e3453d (source), f7421e21 (frozen)
set "ATA_LEGACY80_ZIPS=<...>\ATA_Pilot_20261208_174415_62e3453d.zip;<...>\ATA_Pilot_20261208_181545_f7421e21.zip"
rem adapter 0.9.0 (v1.4.0 final fa919a9) archives, --legacy since 0.10.0: 7e9fd253 (source), 139f4a0b (frozen), ad0f9af9 (killed)
set "ATA_LEGACY90_ZIPS=<...>\ATA_Pilot_20261211_105135_7e9fd253.zip;<...>\ATA_Pilot_20261211_105501_139f4a0b.zip;<...>\ATA_Pilot_20261211_105936_ad0f9af9.zip"
rem adapter 0.10.0 (v1.5.0 241076d) archives, --legacy since 0.10.1: b406ebb0 (source), 8fbc0cae (frozen), 42fa3c2b (killed)
rem adapter 0.10.1 (v1.5.1 2d8f5fd) archives, --legacy since 0.11.0: 7f7b21fe (source), f317699e (frozen), 41554466 (killed)
set "ATA_LEGACY101_ZIPS=<...>\ATA_Pilot_20261214_055734_7f7b21fe.zip;<...>\ATA_Pilot_20261214_060227_f317699e.zip;<...>\ATA_Pilot_20261214_060830_41554466.zip"
set "ATA_LEGACY100_ZIPS=<...>\ATA_Pilot_20261213_135828_b406ebb0.zip;<...>\ATA_Pilot_20261213_140409_8fbc0cae.zip;<...>\ATA_Pilot_20261213_141027_42fa3c2b.zip"
rem adapter 0.11.0 (v1.6.0 3b4309b) archives, --legacy since 0.11.1: 4bafcc09 (source), 07e5253f (frozen), bec3f429 (killed)
set "ATA_LEGACY110_ZIPS=<...>\ATA_Pilot_20261215_215156_4bafcc09.zip;<...>\ATA_Pilot_20261215_215748_07e5253f.zip;<...>\ATA_Pilot_20261215_220755_bec3f429.zip"
rem adapter 0.11.1 (v1.6.1 e23cff2) archives, --legacy since 0.11.2: 5b07822b (source), 4baa32b9 (frozen), ffc61fad (killed)
set "ATA_LEGACY111_ZIPS=<...>\ATA_Pilot_20261217_194738_5b07822b.zip;<...>\ATA_Pilot_20261217_195350_4baa32b9.zip;<...>\ATA_Pilot_20261217_200429_ffc61fad.zip"
rem adapter 0.11.2 (v1.6.2 dc386fb) archives, --legacy since 0.11.3: c910c339 (source), 6fa56a3f (frozen), 95702fd8 (killed)
set "ATA_LEGACY112_ZIPS=<...>\ATA_Pilot_20261222_031411_c910c339.zip;<...>\ATA_Pilot_20261222_031944_6fa56a3f.zip;<...>\ATA_Pilot_20261222_032844_95702fd8.zip"
rem adapter 0.11.3 (v1.6.3 45b4b87) archives, --legacy since 0.12.0: 0091acd0 (source), ffd0016c (frozen), 38842307 (killed)
set "ATA_LEGACY113_ZIPS=<...>\ATA_Pilot_20261223_030621_0091acd0.zip;<...>\ATA_Pilot_20261223_031156_ffd0016c.zip;<...>\ATA_Pilot_20261223_032115_38842307.zip"
rem adapter 0.12.0 (v1.7.0 3d2316f9) archives, --legacy since 0.12.1: 4e4c955a (source), 51e10563 (frozen), 7ff55936 (killed)
set "ATA_LEGACY120_ZIPS=<...>\ATA_Pilot_20261224_205427_4e4c955a.zip;<...>\ATA_Pilot_20261224_210040_51e10563.zip;<...>\ATA_Pilot_20261224_211053_7ff55936.zip"
rem adapter 0.12.1 (v1.7.1 ce067660) archives, --legacy since 0.13.0: f9849440 (source), 89e8d494 (frozen), 5c417af6 (killed)
set "ATA_LEGACY121_ZIPS=<...>\ATA_Pilot_20261226_164603_f9849440.zip;<...>\ATA_Pilot_20261226_165306_89e8d494.zip;<...>\ATA_Pilot_20261226_170357_5c417af6.zip"
rem adapter 0.13.0 (v1.8.0 e94dbf2e) archives, --legacy since 0.13.1: 111065f4 (source), 25a03f7b (frozen), 88db9f2d (killed)
set "ATA_LEGACY130_ZIPS=<...>\ATA_Pilot_20261228_035545_111065f4.zip;<...>\ATA_Pilot_20261228_040213_25a03f7b.zip;<...>\ATA_Pilot_20261228_041212_88db9f2d.zip"
rem adapter 0.13.1 (v1.8.1 d0d2b185) archives, --legacy since 0.14.0: 368fa7e7 (source), 1cf595e9 (frozen), 67de2b82 (killed)
set "ATA_LEGACY131_ZIPS=<...>\ATA_Pilot_20261230_042239_368fa7e7.zip;<...>\ATA_Pilot_20261230_042909_1cf595e9.zip;<...>\ATA_Pilot_20261230_043740_67de2b82.zip"
