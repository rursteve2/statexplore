"""Recompute from returned raw artifacts; never execute returned scripts."""
from pathlib import Path,PurePosixPath
import argparse,sys,zipfile,tempfile,json,hashlib,stat,io,csv,contextlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from controller.adapter import controller_digest,ROOT,IDS,IDS_13,IDS_14,IDS_15,IDS_16,IDS_17,IDS_18,IDS_19,IDS_110,IDS_111,PLANNED,REFUSAL,gui_planned as gui_planned_case,PROCESS_FILE,PIN,SRC_PIN,PORTABLE_PIN,ADAPTER_VERSION,sha,require,load,readcsv,evaluate,evaluate_gui,verify,dump,ProcessEvidenceError,process_records,failed_status,detail
from controller import contract, x14, x15, x16, x17, x18, x19, x20, x21, runtime

RESERVED={'con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))}
MAX_TOTAL=256_000_000;MAX_ENTRIES=5000
# Strict replay of an archive written by an EARLIER adapter under the SAME contract (AUD-ATA3-01). Allowed only where the
# scoring of every record is unchanged: adapter 0.3.1's frozen controller ran CPython 3.11, whose float sum() is the
# left-to-right summation that ATA-ARITH-1 now specifies explicitly, and W0-D11 only adds the process record (a 0.3.1
# archive has none: only a kill is recognised). Its checks.json and summary must match the recomputation exactly.
# The equivalence is verified, not algebraic (FABLE-W0C-03): 0.3.1 squared residuals with C pow(x, 2), 0.3.2 with x * x;
# on UCRT they differ by 1 ulp for about 0.1 % of doubles (1 of the 1440 ATA-008 residuals), which left every scored
# value of the pinned archives unchanged (tests/test_xver.py pins initialised scale 11.95413584854234). Any archive
# where it mattered would fail strict replay (closed), never pass.
# Adapter 0.3.2 (qa.ata.4) scored exactly as 0.3.3 and wrote the process records, but its own reviewer accepted a JSON-null
# record as 'absent' (AUD-ATA4-01). Its archives are replayed here with the 0.3.3 process validation and only for the
# pinned 0.3.2 controller digest: a historical replay, never evidence for the current candidate.
_M031=('adapter','baseline','candidate_src_digest','contract','contract_sha256','controller_tree_sha256','fixture_sha256','gui','gui_offscreen','mode','note','planned','portable_sha256','rscript_sha256','source_sha256','sup1_sha256','timeout_seconds','worker_module_root','worker_sha256','worker_tree_sha256')
_M032=tuple(sorted(set(_M031)-{'controller_tree_sha256'}|{'controller_digest'}))
_M033=_M032   # adapter 0.3.3 wrote the same run-manifest fields as 0.3.2
_M040=tuple(sorted(set(_M033)|set(x14.FILES_14)))   # adapter 0.4.0: + the five ATA-CONTRACT-1.4 file digests
_M041=tuple(sorted(set(_M033)|set(x14.FILES_141)))  # adapter 0.4.1: + the 1.4.1 contract digest
_M042=tuple(sorted(set(_M033)|set(x14.FILES_142)))  # adapter 0.4.2: + the 1.4.2 contract and GLM reference digests
_M043=tuple(sorted(set(_M033)|set(x14.FILES)))      # adapter 0.4.3: + the 1.4.3 contract and GLM reference digests (0.4.4 writes the same fields)
_M050=tuple(sorted(set(_M043)|set(x15.FILES)))      # adapter 0.5.0: + the 1.5.0 contract, reference and case-map digests
RUNTIME_KEYS=('runtime_rule','runtime_inventory_sha256','approved_additions_sha256','runtime_files_verified')
_M060=tuple(sorted(set(_M050)|set(x16.FILES)|set(RUNTIME_KEYS)))   # adapter 0.6.0: + the 1.6.0 digests and the runtime rule (EXT-A5-07)
_M070=tuple(sorted(set(_M060)|set(x17.FILES)))      # adapter 0.7.0: + the 1.7.0 contract, GUI contract and case-map digests
_M080=tuple(sorted(set(_M070)|set(x18.FILES)))      # adapter 0.8.0: + the 1.8.0 contract, GUI contract and case-map digests
_M090=_M080                                          # adapter 0.9.0 writes the same run-manifest fields (contract unchanged)
_M0100=tuple(sorted(set(_M090)|set(x19.FILES)))      # adapter 0.10.0: + the 1.9.0 contract and case-map digests
_M0101=_M0100                                        # adapter 0.10.1 writes the same run-manifest fields (contract unchanged)
_M0110=tuple(sorted(set(_M0101)|set(x20.FILES)))     # adapter 0.11.0: + the 1.10.0 contract, case-map and check-table digests
_M0111=_M0110                                        # adapter 0.11.1 writes the same run-manifest fields (contract unchanged)
_M0112=_M0111                                        # adapter 0.11.2 writes the same run-manifest fields (contract unchanged)
_M0113=_M0112                                        # adapter 0.11.3 writes the same run-manifest fields (contract unchanged)
_M0120=tuple(sorted(set(_M0113)|set(x21.FILES)))     # adapter 0.12.0: + the 1.11.0 contract, case-map and check-table digests
_M0121=_M0120                                        # adapter 0.12.1 writes the same run-manifest fields (contract unchanged)
_M0130=_M0121                                        # adapter 0.13.0 writes the same run-manifest fields (contract unchanged; the runtime rule is a value)
_M0131=_M0130                                        # adapter 0.13.1 writes the same run-manifest fields (contract and runtime rule unchanged)
_M0140=_M0131                                        # adapter 0.14.0 writes the same run-manifest fields (contract unchanged; the runtime rule is a value)
CONTRACT_VERSION=x21.VERSION                         # the contract revision current archives must carry (adapter 0.12.0 / 0.12.1 / 0.13.0 / 0.13.1 / 0.14.0: ATA-CONTRACT-1.11.0; 0.11.0 - 0.11.3: 1.10.0)
# Each historical version must also look like what it wrote (AUD-W0D-01): the exact run-manifest fields and the presence
# or absence of process records. A newer archive relabelled as 0.3.1 (to skip the process records) is rejected.
# AUD-W0D-08: the labels above are self-declared, so --legacy replays only the historical archives it exists for,
# identified by their SHA-256 (published outside the archives). Any other archive needs a fresh current run.
LEGACY_ARCHIVES={'03f9ddebf2a81284e9d46317d594e9192f7f2f24e4f6c0075b433f6961f3324a':'QA-ATA.3 owner-kit dry run ATA_Pilot_20261130_122223_a30a5377 (0.3.1)',
                 'aba0dd61357df4a2cbc67820a94d9852724f6bf28729f19aa3f3b579e65e3587':'QA-ATA.3 SR04 forced termination (0.3.1)',
                 '1d797ce51bb00dc9f9197d3452c799f3300632132761384abe370f8798b01de7':'QA-ATA.4 final dry run ATA_Pilot_20261130_155143_340ded39 (0.3.2)',
                 '01957c2d7806f21f4be5f2b64eb4e5af241de25aa937f77dc558290c4af5eb53':'QA-ATA.4 forced termination ATA_Pilot_20261130_155258_23c05f7d (0.3.2)',
                 # adapter 0.3.3 (accepted W0 adapter, ATA-CONTRACT-1.3), moved to --legacy by adapter 0.4.0 (ATA-CONTRACT-1.4)
                 'e2b3cc17cb925a842f38adcce38c2a017403bed8e604dc4178fc6b50f014e2ed':'W0 acceptance owner evidence ATA_Pilot_20261130_231943_ede208ad (0.3.3)',
                 '710d45cb8f61a6bf9751db465009348ca67070f5582a2acf0329ba167a2b7828':'QA-ATA.5 C4 frozen dry run ATA_Pilot_20261130_214731_22135fdd (0.3.3)',
                 'd4b0caa688979890e4bfc62a3c4982e256b80b3aa28f0a0963a307a12e2f54b2':'QA-ATA.5 C4 forced termination ATA_Pilot_20261130_214848_dfec12bf (0.3.3)',
                 '146d29155711f2ee13a75708fd0708d4813902afde473be7f4429b3f9b3e384b':'QA-ATA.5 C4 candidate-source pilot ATA_Pilot_20261130_214505_cc885940 (0.3.3)',
                 '36764f94445ffe5792338bcaa592d83e4d17279a8e294b195a16713e7b85d60e':'Alpha.3 dev/alpha3 88af0d5 candidate-source pilot before ATA-CONTRACT-1.4, ATA_Pilot_20261202_044223_60324b66 (0.3.3)',
                 # adapter 0.4.0 (ATA-CONTRACT-1.4), moved to --legacy by adapter 0.4.1 (ATA-CONTRACT-1.4.1)
                 'ad0a301e515ceddddb61b9b7d2a7ff4ae3dbe57162d8715aeae301ed892f06b6':'Alpha.3 a3/ata eae991f ATA-CONTRACT-1.4 pilot ATA_Pilot_20261202_045113_840d64bd (0.4.0)',
                 'ee5b826666db1063850819f624766f27cc39dc37658d8d42397e2ba570eb5087':'Alpha.3 a3/ata f85b6ad ATA-X14 corrections pilot ATA_Pilot_20261202_074832_6d59570a (0.4.0)',
                 # adapter 0.4.1 (ATA-CONTRACT-1.4.1), moved to --legacy by adapter 0.4.2 (ATA-CONTRACT-1.4.2, AUD21-03 / -05)
                 '94c881914999fad83093e264432a77d809fa5ea58c71b9b3cd380537caae2467':'Alpha.3 a3/ata 99455e4 developer pilot ATA_Pilot_20261202_080854_2778eeeb (0.4.1)',
                 '1c9170e1234f4592292e4b579f431836b2e6de4373237ec79fd40ab1657423ed':'ALPHA3-AUD21 auditor pilot on a893f9b ATA_Pilot_20261202_090427_238cf614 (0.4.1)',
                 # adapter 0.4.2 (ATA-CONTRACT-1.4.2), moved to --legacy by adapter 0.4.3 (ATA-CONTRACT-1.4.3, ATA-X14-F04 decision)
                 '57abad84c50a8c2e5a828646a8202b329bdea897c37da2e1cdd303eb39296a49':'Alpha.3 a3/ata 2aa4438 pilot ATA_Pilot_20261202_094403_053776d7 (0.4.2)',
                 # adapter 0.4.3 (ATA-CONTRACT-1.4.3), moved to --legacy by adapter 0.4.4 (same contract; application version by mode)
                 '4c6ab250b8feb72dbd93332972c87441b01959f12b79251285c71e5b890ccfd2':'Alpha.3 a3/ata a92ce43 pilot ATA_Pilot_20261202_101752_01b442ae (0.4.3)',
                 # adapter 0.4.4 (ATA-CONTRACT-1.4.3, W1.10 qualification of fc01c93), moved to --legacy by adapter 0.4.5 (AUD22-06)
                 '1209eb10eb736b0a91dd81703d014714423667d4672c650a6eca9b16beb6e739':'Alpha.3 a3/qual fc01c93 candidate-source pilot ATA_Pilot_20261202_121758_d14188da (0.4.4)',
                 '764030f6f4244fc00013303ef33dcc16570e3daea3b7bf2de685e1b2f7f4d10e':'Alpha.3 a3/qual fc01c93 frozen owner-kit dry run ATA_Pilot_20261202_141858_2d949e28 (0.4.4)',
                 '02dfaca77c4c69cdcbe35a4fd334b5cf284e83f042df4da9317d0776b709fcb6':'Alpha.3 a3/qual fc01c93 SR04 forced termination ATA_Pilot_20261202_142202_be85cc1b (0.4.4)',
                 # adapter 0.4.5 (ATA-CONTRACT-1.4.3, AUD22-06; the Alpha.3 release evidence), moved to --legacy by adapter 0.5.0 (ATA-CONTRACT-1.5.0)
                 'c92b6839891154b38656e20c255b6da866d95d9b4f6f508e189f84d460081f53':'Alpha.3 candidate-source pilot ATA_Pilot_20261202_191209_bdf75a9c (0.4.5)',
                 '83f10fc819809a32eea9e2acc49386775af56002a35449e5ba595325fa30cf05':'Alpha.3 frozen owner-kit dry run, real display ATA_Pilot_20261202_193248_bc7846b6 (0.4.5)',
                 '095872e82ab066eb40f90ea0f527522a4d14828df06f07969623933480807f43':'Alpha.3 frozen forced termination ATA_Pilot_20261202_193535_db2338b7 (0.4.5)',
                 # adapter 0.5.0 (ATA-CONTRACT-1.5.0, Alpha.5 WS-E), moved to --legacy by adapter 0.6.0 (ATA-CONTRACT-1.6.0, EXT-A5-07)
                 '74ebb7b592c769215bb8a20dd396e2b39c6dd6367bdb2a0604681769fcdd2573':'Alpha.5 a5/ata 07b977e candidate-source pilot ATA_Pilot_20261203_222021_eddbae60 (0.5.0)',
                 # adapter 0.6.0 (ATA-CONTRACT-1.6.0, Alpha.6 WS-F), moved to --legacy by adapter 0.7.0 (ATA-CONTRACT-1.7.0, Alpha.7 WS-K)
                 '644afae55628350d6832eabe9a46367bcd49db6863b6ab5663b09581300136cd':'Alpha.6 a6/ata db03617 candidate-source pilot ATA_Pilot_20261207_071816_64c6782c (0.6.0)',
                 '6bcded8603e37f56a4775d9c16d995b338c57213d99e85af3943425a74a93cfb':'Alpha.6 release 80ff1bf frozen pilot, real display ATA_Pilot_20261207_100405_aab0aa7b (0.6.0)',
                 # Beta.2 (directive 45C.2 section 5): the GENUINE 0.6.0 interruption archive of the historical source-pilot
                 # contract (ATA_KILLED_SOURCE_ZIP): the 0.6.0 controller at db03617 (digest 875d93c6) run against its own
                 # alpha.6 candidate source, workers / GUI workers killed by the controller at --timeout 4
                 '447a4cc0028cb275f85bf1064c8caa0b20c7c340d3b16088fd34ab8dbcd460c9':'Beta.2 b2/ata interruption run of the 0.6.0 controller at db03617, candidate-source pilot, workers killed at --timeout 4 ATA_Pilot_20261209_021920_c7d24f2a (0.6.0)',
                 # adapter 0.7.0 (ATA-CONTRACT-1.7.0, Alpha.7 WS-K), moved to --legacy by adapter 0.8.0 (ATA-CONTRACT-1.8.0, pre-beta WS-KIT)
                 '35789d6bcc3b99e1342274b21e9c7291d795e76852a6644d4da61bde9199d7e1':'Alpha.7 a7/kit candidate-source pilot ATA_Pilot_20261208_021041_de1e7c91 (0.7.0)',
                 '12d146231df46e648b9b39385e3fdceedea22c22f021b6e498126887757b85b9':'Alpha.7 release 5d36ac7 frozen pilot, real display ATA_Pilot_20261208_041044_37b6b86a (0.7.0)',
                 # adapter 0.8.0 (ATA-CONTRACT-1.8.0, pre-beta WS-KIT / Beta.1), moved to --legacy by adapter 0.9.0 (same contract; Beta.2, BETA1-ATA-01)
                 'af64af2613d05912b32b39267776ca2fd9c5ce11943c0ff20d673461341db74c':'Beta.1 pb/kit candidate-source pilot ATA_Pilot_20261208_174415_62e3453d (0.8.0)',
                 '733162f58fd0d11085a97b488537bd30a8d81d6cca3a4dacfb324cad1d14613a':'Beta.1 release c311f9b frozen pilot ATA_Pilot_20261208_181545_f7421e21 (0.8.0)',
                 # adapter 0.9.0 (ATA-CONTRACT-1.8.0, Beta.2 ... v1.4.0 final fa919a9), moved to --legacy by adapter 0.10.0 (ATA-CONTRACT-1.9.0, v1.5.0)
                 '4a563e0d5ac95f5cc48da5fffc060429435b69892eebd4108ad935721f516bd7':'v1.4.0 final fa919a9 candidate-source pilot ATA_Pilot_20261211_105135_7e9fd253 (0.9.0)',
                 '6f13d4f82bb81bc9a4ccc49aae0cb2f27f0b8179af6f9fe6f94fa41868f39295':'v1.4.0 final fa919a9 frozen pilot ATA_Pilot_20261211_105501_139f4a0b (0.9.0)',
                 '5de6af9804cf53c2846ee7ae9f12873e832a5e55024dc69be2742eaa4bc7ff56':'v1.4.0 final fa919a9 frozen killed-worker pilot (--timeout 3) ATA_Pilot_20261211_105936_ad0f9af9 (0.9.0)',
                 # adapter 0.10.0 (ATA-CONTRACT-1.9.0, v1.5.0 241076d), moved to --legacy by adapter 0.10.1 (same contract; v1.5.1)
                 'bb7cd42b6e519b798326fe746df96044b51acfe8147fcfa6fab02e3e15cc5cc4':'v1.5.0 release 241076d candidate-source pilot ATA_Pilot_20261213_135828_b406ebb0 (0.10.0)',
                 '8931e665d4cfc508387afddc4ef9fade2b390bc6a6469934f73205a63a2a2949':'v1.5.0 release 241076d frozen pilot ATA_Pilot_20261213_140409_8fbc0cae (0.10.0)',
                 '9c82a5a36aec5cf3b4eb91f8e1e3b4e3e56bc7a83a11f32d3ce408591b0e9b24':'v1.5.0 release 241076d frozen killed-worker pilot ATA_Pilot_20261213_141027_42fa3c2b (0.10.0)',
                 # adapter 0.10.1 (ATA-CONTRACT-1.9.0, v1.5.1 2d8f5fd), moved to --legacy by adapter 0.11.0 (ATA-CONTRACT-1.10.0; v1.6.0)
                 'f71b4db859f31c6af4582bc90a757ae60cad0c4ef14e805433088e5a52149cc0':'v1.5.1 release 2d8f5fd candidate-source pilot ATA_Pilot_20261214_055734_7f7b21fe (0.10.1)',
                 '2a4dea95a4f456c30e4d5da867ed7846c54af88d5aff877e6a9a2513f1491dc8':'v1.5.1 release 2d8f5fd frozen pilot ATA_Pilot_20261214_060227_f317699e (0.10.1)',
                 '737d9ce02a3d9eb130217afc9c0e62d7be2cbad8cb329531868f5e907a2f3ccc':'v1.5.1 release 2d8f5fd frozen killed-worker pilot ATA_Pilot_20261214_060830_41554466 (0.10.1)',
                 # adapter 0.11.0 (ATA-CONTRACT-1.10.0, v1.6.0 3b4309b), moved to --legacy by adapter 0.11.1 (same contract; v1.6.1)
                 '1a76162767c052c0ccd89c4473d4d23a0f430d2fc4be1dafc95472b9a24564e3':'v1.6.0 release 3b4309b candidate-source pilot ATA_Pilot_20261215_215156_4bafcc09 (0.11.0)',
                 '35db75152e094a710672768fcabc32fab4e5e36b830f626888cbce6d0f78a40a':'v1.6.0 release 3b4309b frozen pilot ATA_Pilot_20261215_215748_07e5253f (0.11.0)',
                 '1ea4e058215a30a52a3443029fe37f5c49d6d2783538bf61c1538dfbf91087f1':'v1.6.0 release 3b4309b frozen killed-worker pilot (--timeout 3) ATA_Pilot_20261215_220755_bec3f429 (0.11.0)',
                 # adapter 0.11.1 (ATA-CONTRACT-1.10.0, v1.6.1 e23cff2), moved to --legacy by adapter 0.11.2 (same contract; v1.6.2)
                 '941e8844b99edf2e661ea907e68c1078c82e94f70b69705fe2e8adba4ec1476d':'v1.6.1 release e23cff2 candidate-source pilot ATA_Pilot_20261217_194738_5b07822b (0.11.1)',
                 '26a465482dc28e8691643c3548ca8369afec7a60989ae3654076f8ec5a62b0e1':'v1.6.1 release e23cff2 frozen pilot ATA_Pilot_20261217_195350_4baa32b9 (0.11.1)',
                 'ac2a27f63b954dcbe0646fc47b107b1b2c7320fc206a787fd303398bafdab324':'v1.6.1 release e23cff2 frozen killed-worker pilot (--timeout 3) ATA_Pilot_20261217_200429_ffc61fad (0.11.1)',
                 # adapter 0.11.2 (ATA-CONTRACT-1.10.0, v1.6.2 dc386fb), moved to --legacy by adapter 0.11.3 (same contract; v1.6.3)
                 '34ef52e321e8a506decc148ea096791c2685c030943d14f266c590cd5c7b086d':'v1.6.2 release dc386fb candidate-source pilot ATA_Pilot_20261222_031411_c910c339 (0.11.2)',
                 '0ae1f8d42bdf1d5bf73084128994f8c2533ae366a030429c3e7d2358690d3e95':'v1.6.2 release dc386fb frozen pilot ATA_Pilot_20261222_031944_6fa56a3f (0.11.2)',
                 'a056e861e04045dfb2cbd013f96e8874159ee3b7ea83ac209e0123ab0664116b':'v1.6.2 release dc386fb frozen killed-worker pilot (--timeout 3) ATA_Pilot_20261222_032844_95702fd8 (0.11.2)',
                 # adapter 0.11.3 (ATA-CONTRACT-1.10.0, v1.6.3 45b4b87), moved to --legacy by adapter 0.12.0 (ATA-CONTRACT-1.11.0; v1.7.0)
                 'f1a5d84fe68f326ff46a8a306f8aab7ee8c7eac0e05e2f77263ea3b463da22b4':'v1.6.3 release 45b4b87 candidate-source pilot ATA_Pilot_20261223_030621_0091acd0 (0.11.3)',
                 'e75d250c314be96a9bd14ca2c576762279a1ceacc03ec8a49e5e655465619ff8':'v1.6.3 release 45b4b87 frozen pilot ATA_Pilot_20261223_031156_ffd0016c (0.11.3)',
                 '1fb39d6f8539245632485892e26ac4d1243f4ff890384e574b44790906d65ae6':'v1.6.3 release 45b4b87 frozen killed-worker pilot (--timeout 3) ATA_Pilot_20261223_032115_38842307 (0.11.3)',
                 # adapter 0.12.0 (ATA-CONTRACT-1.11.0, v1.7.0 3d2316f9), moved to --legacy by adapter 0.12.1 (same contract; v1.7.1)
                 'd4126754e55466ffe0386b8e41f884a00305aaae015589e48ec77d9f14e93183':'v1.7.0 release 3d2316f9 candidate-source pilot ATA_Pilot_20261224_205427_4e4c955a (0.12.0)',
                 '7cd476187950965cb13d197a5471feacf4350727fd9bb432fb2a65371569e487':'v1.7.0 release 3d2316f9 frozen pilot ATA_Pilot_20261224_210040_51e10563 (0.12.0)',
                 'ce55d44e7933ca348aeb43f0ee9f5bdbdecc57de41fe05bfe149c2d50e17dd59':'v1.7.0 release 3d2316f9 frozen killed-worker pilot (--timeout 3) ATA_Pilot_20261224_211053_7ff55936 (0.12.0)',
                 # adapter 0.12.1 (ATA-CONTRACT-1.11.0, v1.7.1 ce067660), moved to --legacy by adapter 0.13.0 (same contract; v1.8.0)
                 'e352742e3ed9d18d9b0aaaf3f2d19dc165f976d7271f76fd6dc1c02b0e08d99f':'v1.7.1 release ce067660 candidate-source pilot ATA_Pilot_20261226_164603_f9849440 (0.12.1)',
                 '0079f40c9a3d4be30128a727ea2a42fa80f214584d053fcb5942bc7c978e9e03':'v1.7.1 release ce067660 frozen pilot ATA_Pilot_20261226_165306_89e8d494 (0.12.1)',
                 '08e7a079b98c13e7d397d3ba2243abcf654ac276bd84f2f90ac767840e845baf':'v1.7.1 release ce067660 frozen killed-worker pilot (--timeout 3) ATA_Pilot_20261226_170357_5c417af6 (0.12.1)',
                 # adapter 0.13.0 (ATA-CONTRACT-1.11.0, v1.8.0 e94dbf2e), moved to --legacy by adapter 0.13.1 (same contract and runtime rule; v1.8.1)
                 '25ab8cdde8e3cf3c8344c4a1c9948452007500389f5f82fb34e1b34b5d8b522c':'v1.8.0 release e94dbf2e candidate-source pilot ATA_Pilot_20261228_035545_111065f4 (0.13.0)',
                 '550c89f5f920d313d74026bb75aacea59d76846b1b8834d20b9a6a8cadb439ab':'v1.8.0 release e94dbf2e frozen pilot ATA_Pilot_20261228_040213_25a03f7b (0.13.0)',
                 '3b56866bb8a01d959260b9b2aaf28384164abc96d812c2cfde57ac5833e4a444':'v1.8.0 release e94dbf2e frozen killed-worker pilot (--timeout 3) ATA_Pilot_20261228_041212_88db9f2d (0.13.0)',
                 # adapter 0.13.1 (ATA-CONTRACT-1.11.0, v1.8.1 d0d2b185), moved to --legacy by adapter 0.14.0 (same contract; v1.9.0)
                 '95da9600657870560a70f08a0dc481562583f7bf4659a20fbe811eb2efa1e64d':'v1.8.1 release d0d2b185 candidate-source pilot ATA_Pilot_20261230_042239_368fa7e7 (0.13.1)',
                 '8cd434ea14658995670bc9fd6d5ef11ddbc7ca3df3a996457c6399516558ac59':'v1.8.1 release d0d2b185 frozen pilot ATA_Pilot_20261230_042909_1cf595e9 (0.13.1)',
                 '8e8821bd26e3961414fe0cf2b4f5ee0e97942e1cd00ce3c9856772628bf82ce4':'v1.8.1 release d0d2b185 frozen killed-worker pilot (--timeout 3) ATA_Pilot_20261230_043740_67de2b82 (0.13.1)'}
LEGACY={'0.3.1':{'manifest_keys':_M031,'basis':'adapter 0.3.1 (qa.ata.3), ATA-CONTRACT-1.3, scored on CPython 3.11 before ATA-ARITH-1; equivalence verified on the pinned archives; no process records (only a kill is known)','process_records':False,'controller_digest':None},
        '0.3.2':{'manifest_keys':_M032,'basis':'adapter 0.3.2 (qa.ata.4), ATA-CONTRACT-1.3, same scoring as 0.3.3; process records validated by the 0.3.3 rules (AUD-ATA4-01); historical replay, not current qualification','process_records':True,'controller_digest':'f94e7f115500122ca5e46cac82d2a48d3bfea4f38fc8ba0118ed6e72cdbe8ace'},
        '0.3.3':{'manifest_keys':_M033,'basis':'adapter 0.3.3 (accepted W0 adapter, qa.ata.5), ATA-CONTRACT-1.3: its eight cases and ATA-R01 are scored by the unchanged 1.3 code of adapter 0.4.0; historical replay, not current qualification','process_records':True,'controller_digest':'3d8e8bb027c9a831d20da1054dae81f8695638d72e30b1c7a3abaffabd7b8eb0'},
        '0.4.0':{'manifest_keys':_M040,'basis':'adapter 0.4.0 (Alpha.3 a3/ata), ATA-CONTRACT-1.4: its 1.3 cases by the unchanged 1.3 code, its 1.4 cases by the 1.4 rows only (x14.revision); the scoring code of adapter 0.4.1 differs only by the additive 1.4.1 surfaces, which 1.4 has no rows for; historical replay, not current qualification','process_records':True,'controller_digest':'6aadfc7b4d77a8e571acf2776bc8dc3476ca1493df1a0952c7bd287317aaccb5','contract':x14.VERSION_14},
        '0.4.1':{'manifest_keys':_M041,'basis':'adapter 0.4.1 (Alpha.3 a3/ata), ATA-CONTRACT-1.4.1: its 1.4 and 1.4.1 rows only (x14.revision); adapter 0.4.2 adds the 1.4.2 rows and the claimed-check-file comparison (AUD21-03, applied to this replay too); historical replay, not current qualification','process_records':True,'controller_digest':'a8c3f4fb09e73880af909817419a72860ca51088a2306e27137a6908ea621367','contract':x14.VERSION_141},
        '0.4.2':{'manifest_keys':_M042,'basis':'adapter 0.4.2 (Alpha.3 a3/ata), ATA-CONTRACT-1.4.2: its 1.4, 1.4.1 and 1.4.2 rows (x14.revision), claim files compared as by 0.4.2; superseded by 1.4.3 (GLM tolerance of the declared control); historical replay, not current qualification','process_records':True,'controller_digest':'84982571d73c854f324027236f374a47e8a3f253fef10ca169afe1766c39b142','contract':x14.VERSION_142},
        '0.4.3':{'manifest_keys':_M043,'basis':'adapter 0.4.3 (Alpha.3 a3/ata), ATA-CONTRACT-1.4.3 (the current contract): scored by the same rows; it expected the alpha.2 application version string in every mode (adapter 0.4.4 expects the Alpha.3 candidate version in candidate-source and frozen QA runs); historical replay, not current qualification','process_records':True,'controller_digest':'058502b555850dba57fd880730da2e7372f1b82dc396502b082e211f39296185','contract':x14.VERSION},
        '0.4.4':{'manifest_keys':_M043,'basis':'adapter 0.4.4 (Alpha.3 W1.10 qualification of fc01c93), ATA-CONTRACT-1.4.3, same scoring and the same application-version rule as 0.4.5; 0.4.5 only lets a QA build omit the R uninstall log (run-time check, not part of the replay); historical replay, not current qualification','process_records':True,'controller_digest':'eac9f448b99a13e49acffeb5da25c7ce2eadfcbf7cc1dad3a296dedfa03cff00','contract':x14.VERSION},
        '0.4.5':{'manifest_keys':_M043,'basis':'adapter 0.4.5 (Alpha.3 release, AUD22-06), ATA-CONTRACT-1.4.3: its 24 cases scored by the unchanged 1.3 / 1.4.x code; it expected the Alpha.3 candidate version (1.4.0-alpha.3) in candidate-source and frozen QA runs (adapter 0.5.0 keeps that rule for its archives and adds the ATA-CONTRACT-1.5.0 C/D cases); historical replay, not current qualification','process_records':True,'controller_digest':'10a85915529f104ba1b05b134cbcd60b087c57d5fe924540c83ab435382c69ff','contract':x14.VERSION},
        '0.6.0':{'manifest_keys':_M060,'basis':'adapter 0.6.0 (Alpha.6 WS-F, EXT-A5-07), ATA-CONTRACT-1.6.0: its 33 cases scored by the unchanged 1.3 / 1.4.x / 1.5.0 / 1.6.0 code; runtime rule CANDIDATE_INVENTORY_1.4.0-alpha.6 (its inventory and pin unchanged) or the accepted Alpha.2 runtime; it expected the Alpha.6 candidate version (1.4.0-alpha.6) and planned A3 for the 1.6.0 GUI cases (adapter.GUI_2XX_16); historical replay, not current qualification','process_records':True,'controller_digest':'875d93c6f051865aa7cea913f00bdaf12ac3f27c593e20dbdff6219879a70579','contract':x16.VERSION},
        '0.7.0':{'manifest_keys':_M070,'basis':'adapter 0.7.0 (Alpha.7 WS-K), ATA-CONTRACT-1.7.0: its 37 cases scored by the unchanged 1.3 / 1.4.x / 1.5.0 / 1.6.0 / 1.7.0 code; runtime rule CANDIDATE_INVENTORY_1.4.0-alpha.7 (inventory and pin unchanged, also the beta.1 runtime) or the accepted Alpha.2 runtime; it expected the Alpha.7 candidate version (1.4.0-alpha.7) and planned A3 for adapter.GUI_2XX_17; historical replay, not current qualification','process_records':True,'controller_digest':'e9413b2c2dded9f2a362fa4203bce5ec3e4c8d924b591152c9ca00031e840760','contract':x17.VERSION},
        '0.8.0':{'manifest_keys':_M080,'basis':'adapter 0.8.0 (pre-beta WS-KIT, Beta.1 c311f9b), ATA-CONTRACT-1.8.0 (the current contract, unchanged): its 39 cases scored by the unchanged 1.3 ... 1.8.0 code; adapter 0.9.0 only makes the ATA-214 contrast-SE quadratic form an explicit left-to-right summation (ATA-ARITH-1), which is what the CPython 3.11 sum() of the 0.8.0 controller computed, so its archives recompute bit for bit on every interpreter (verified on the pinned archives); runtime rule CANDIDATE_INVENTORY_1.4.0-alpha.7 or the accepted Alpha.2 runtime; it expected the Beta.1 candidate version (1.4.0-beta.1) and planned A3 for adapter.GUI_2XX_18; historical replay, not current qualification','process_records':True,'controller_digest':'15df60b225e971cace0395783a2dd4132ecf6b839a7617d7a8d92b3d731e4825','contract':x18.VERSION},
        '0.9.0':{'manifest_keys':_M090,'basis':'adapter 0.9.0 (Beta.2 ... v1.4.0 final fa919a9), ATA-CONTRACT-1.8.0: its 39 cases scored by the unchanged 1.3 ... 1.8.0 code (adapter 0.10.0 only adds the ATA-CONTRACT-1.9.0 cases and the runtime rule CANDIDATE_INVENTORY_1.5.0); runtime rule CANDIDATE_INVENTORY_1.4.0-alpha.7 (inventory and pin 622b2490 unchanged) or the accepted Alpha.2 runtime; it expected the candidate version 1.4.0 and planned A3 for adapter.GUI_2XX_18; historical replay, not current qualification','process_records':True,'controller_digest':'bba787b8890b33891fd0fa7e16a801d3581cc699feef8c76ead6aba39eb6d73e','contract':x18.VERSION},
        '0.10.0':{'manifest_keys':_M0100,'basis':'adapter 0.10.0 (v1.5.0 kit workstream ... v1.5.0 release 241076d), ATA-CONTRACT-1.9.0 (the current contract, unchanged): its 43 cases scored by the unchanged 1.3 ... 1.9.0 code (adapter 0.10.1 only changes the expected candidate version to 1.5.1); runtime rule CANDIDATE_INVENTORY_1.5.0 (unchanged, still current) or the accepted Alpha.2 runtime; it expected the candidate version 1.5.0 and planned A3 for adapter.GUI_2XX_19; historical replay, not current qualification','process_records':True,'controller_digest':'0e5d134ca7e2e08d307a077cb5aca6c9fc28019219c3ab0bfa18904a9a9d4851','contract':x19.VERSION},
        '0.10.1':{'manifest_keys':_M0101,'basis':'adapter 0.10.1 (v1.5.1 release 2d8f5fd), ATA-CONTRACT-1.9.0: its 43 cases scored by the unchanged 1.3 ... 1.9.0 code (adapter 0.11.0 adds the ATA-CONTRACT-1.10.0 cases and the runtime rule CANDIDATE_INVENTORY_1.6.0); runtime rule CANDIDATE_INVENTORY_1.5.0 (unchanged) or the accepted Alpha.2 runtime; it expected the candidate version 1.5.1 and planned A3 for adapter.GUI_2XX_19; historical replay, not current qualification','process_records':True,'controller_digest':'24424b801a39f002ee6df04dc90899faf124d3897330ee4f6a9dc38b72e81c17','contract':x19.VERSION},
        '0.11.0':{'manifest_keys':_M0110,'basis':'adapter 0.11.0 (v1.6.0 kit workstream K ... v1.6.0 release 3b4309b), ATA-CONTRACT-1.10.0 (the current contract, unchanged): its 51 cases scored by the unchanged 1.3 ... 1.10.0 code (adapter 0.11.1 only changes the expected candidate version to 1.6.1); runtime rule CANDIDATE_INVENTORY_1.6.0 (unchanged, still current) or the accepted Alpha.2 runtime; it expected the candidate version 1.6.0 and planned A3 for adapter.GUI_2XX_110; historical replay, not current qualification','process_records':True,'controller_digest':'d4fda1f6073061ae4281ba5eda3b785761ed642460136db4ad3213cbb56c5656','contract':x20.VERSION},
        '0.11.1':{'manifest_keys':_M0111,'basis':'adapter 0.11.1 (v1.6.1 release e23cff2), ATA-CONTRACT-1.10.0 (the current contract, unchanged): its 51 cases scored by the unchanged 1.3 ... 1.10.0 code (adapter 0.11.2 only changes the expected candidate version to 1.6.2); runtime rule CANDIDATE_INVENTORY_1.6.0 (unchanged, still current) or the accepted Alpha.2 runtime; it expected the candidate version 1.6.1 and planned A3 for adapter.GUI_2XX_110; historical replay, not current qualification','process_records':True,'controller_digest':'50897e9d7bec6d7233ac0f66dfcf04134c3c67c20aa3fb53b923ce9ed7482cf5','contract':x20.VERSION},
        '0.11.2':{'manifest_keys':_M0112,'basis':'adapter 0.11.2 (v1.6.2 release dc386fb), ATA-CONTRACT-1.10.0 (the current contract, unchanged): its 51 cases scored by the unchanged 1.3 ... 1.10.0 code (adapter 0.11.3 only changes the expected candidate version to 1.6.3); runtime rule CANDIDATE_INVENTORY_1.6.0 (unchanged, still current) or the accepted Alpha.2 runtime; it expected the candidate version 1.6.2 and planned A3 for adapter.GUI_2XX_110; historical replay, not current qualification','process_records':True,'controller_digest':'828d924cf5962908f3575b60d324ec8afc8e4b10ed8874062ee2a3bcfdbf52d5','contract':x20.VERSION},
        '0.11.3':{'manifest_keys':_M0113,'basis':'adapter 0.11.3 (v1.6.3 release 45b4b87), ATA-CONTRACT-1.10.0: its 51 cases scored by the unchanged 1.3 ... 1.10.0 code (adapter 0.12.0 adds ATA-CONTRACT-1.11.0 = 1.10.0 + ATA-228 ... ATA-233 and the runtime rule CANDIDATE_INVENTORY_1.7.0); runtime rule CANDIDATE_INVENTORY_1.6.0 or the accepted Alpha.2 runtime; it expected the candidate version 1.6.3 and planned A3 for adapter.GUI_2XX_110; historical replay, not current qualification','process_records':True,'controller_digest':'09fc05e20fcb9d21dcb13d95965a206d8774abc4a12c7bbc000414af364221a0','contract':x20.VERSION},
        '0.13.1':{'manifest_keys':_M0131,'basis':'adapter 0.13.1 (v1.8.1 release d0d2b185), ATA-CONTRACT-1.11.0 (the current contract, unchanged): its 57 cases scored by the unchanged 1.3 ... 1.11.0 code (adapter 0.14.0 only changes the expected candidate version to 1.9.0 and adds the runtime rule CANDIDATE_INVENTORY_1.9.0); runtime rule CANDIDATE_INVENTORY_1.8.0 or the accepted Alpha.2 runtime; it expected the candidate version 1.8.1 and planned A3 for adapter.GUI_2XX_111; historical replay, not current qualification','process_records':True,'controller_digest':'b4e4518e2e3cfb189cf91f74d295d87e99e2826adc9b2fd1ce7c55c260214d2b','contract':x21.VERSION},
        '0.13.0':{'manifest_keys':_M0130,'basis':'adapter 0.13.0 (v1.8.0 release e94dbf2e), ATA-CONTRACT-1.11.0 (the current contract, unchanged): its 57 cases scored by the unchanged 1.3 ... 1.11.0 code (adapter 0.13.1 only changes the expected candidate version to 1.8.1); runtime rule CANDIDATE_INVENTORY_1.8.0 or the accepted Alpha.2 runtime; it expected the candidate version 1.8.0 and planned A3 for adapter.GUI_2XX_111; historical replay, not current qualification','process_records':True,'controller_digest':'38f30eebcc2432c385e64f2e24ffd5d3ab24528ea0d9ac5e0b5a56b64a913285','contract':x21.VERSION},
        '0.12.1':{'manifest_keys':_M0121,'basis':'adapter 0.12.1 (v1.7.1 release ce067660), ATA-CONTRACT-1.11.0 (the current contract, unchanged): its 57 cases scored by the unchanged 1.3 ... 1.11.0 code (adapter 0.13.0 only changes the expected candidate version to 1.8.0 and adds the runtime rule CANDIDATE_INVENTORY_1.8.0); runtime rule CANDIDATE_INVENTORY_1.7.0 or the accepted Alpha.2 runtime; it planned A3 for adapter.GUI_2XX_111; historical replay, not current qualification','process_records':True,'controller_digest':'413cdf03b00bfbd1d55a62b4b088cfaf19187a12ba0efcc808b5b67610cc3a50','contract':x21.VERSION},
        '0.12.0':{'manifest_keys':_M0120,'basis':'adapter 0.12.0 (v1.7.0 release 3d2316f9), ATA-CONTRACT-1.11.0 (the current contract, unchanged): its 57 cases scored by the unchanged 1.3 ... 1.11.0 code (adapter 0.12.1 only changes the expected candidate version to 1.7.1); runtime rule CANDIDATE_INVENTORY_1.7.0 (unchanged, still current) or the accepted Alpha.2 runtime; it expected the candidate version 1.7.0 and planned A3 for adapter.GUI_2XX_111; historical replay, not current qualification','process_records':True,'controller_digest':'2d9f1d7cdd0ff2c051c26e48fdbb54d0a2264380394811ea62fbf8293cd196b4','contract':x21.VERSION},
        '0.5.0':{'manifest_keys':_M050,'basis':'adapter 0.5.0 (Alpha.5 WS-E), ATA-CONTRACT-1.5.0: its 30 cases scored by the unchanged 1.3 / 1.4.x / 1.5.0 code against the historical R lock (it recorded no runtime rule: accepted Alpha.2 runtime only); it expected the Alpha.5 candidate version (1.4.0-alpha.5) and planned no A3 for ATA-201..206; historical replay, not current qualification','process_records':True,'controller_digest':'defb444dd2fd630618e72f01a946463f1519a48664d6fd7a5b68cdc439f6a496','contract':x15.VERSION}}
# the contract revision each legacy adapter wrote (default: ATA-CONTRACT-1.3, files of 1.3 only)
def _legacy_contract_ok(run,same_13):
    rev=LEGACY[run['adapter']].get('contract',contract.VERSION)
    if rev==contract.VERSION:return run.get('contract')==rev and same_13
    if rev==x15.VERSION:return run.get('contract')==rev and same_13 and all(run.get(k)==sha(f) for k,f in {**x14.FILES,**x15.FILES}.items())
    if rev==x16.VERSION:return run.get('contract')==rev and same_13 and all(run.get(k)==sha(f) for k,f in {**x14.FILES,**x15.FILES,**x16.FILES}.items())
    if rev==x17.VERSION:return run.get('contract')==rev and same_13 and all(run.get(k)==sha(f) for k,f in {**x14.FILES,**x15.FILES,**x16.FILES,**x17.FILES}.items())
    if rev==x18.VERSION:return run.get('contract')==rev and same_13 and all(run.get(k)==sha(f) for k,f in {**x14.FILES,**x15.FILES,**x16.FILES,**x17.FILES,**x18.FILES}.items())
    if rev==x21.VERSION:return run.get('contract')==rev and same_13 and all(run.get(k)==sha(f) for k,f in {**x14.FILES,**x15.FILES,**x16.FILES,**x17.FILES,**x18.FILES,**x19.FILES,**x20.FILES,**x21.FILES}.items())
    if rev==x20.VERSION:return run.get('contract')==rev and same_13 and all(run.get(k)==sha(f) for k,f in {**x14.FILES,**x15.FILES,**x16.FILES,**x17.FILES,**x18.FILES,**x19.FILES,**x20.FILES}.items())
    if rev==x19.VERSION:return run.get('contract')==rev and same_13 and all(run.get(k)==sha(f) for k,f in {**x14.FILES,**x15.FILES,**x16.FILES,**x17.FILES,**x18.FILES,**x19.FILES}.items())
    return run.get('contract')==rev and same_13 and all(run.get(k)==sha(f) for k,f in x14.REVISION_FILES[rev].items())
PASS_STATUS=('CONTRACT_PASS','REFUSAL_PASS')
CLAIM_FILES=('contract_checks.json','gui_checks.json','gui_path_checks.json')   # per-case check records (AUD21-03)
_ABSENT_CLAIM='<claimed file not parseable>'
def _claimed_file(z,names,name):
    """The claimed per-case check file as JSON (None when the archive has none; a marker that never equals a
    recomputation when it cannot be parsed)."""
    if name not in names:return None
    try:return json.loads(z.read(name).decode('utf-8'),parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
    except ValueError:return _ABSENT_CLAIM
def _first_diff(claimed,recomputed):
    """Name the first claimed anchor record that differs from the recomputation (diagnostic text only)."""
    if type(claimed) is not list:return ': checks.json is not a list'
    if len(claimed)!=len(recomputed):return ': %d claimed records, %d recomputed'%(len(claimed),len(recomputed))
    for a,b in zip(claimed,recomputed):
        if a!=b:
            if type(a) is not dict:return ': malformed claimed record'
            k=next((k for k in sorted(set(a)|set(b)) if a.get(k)!=b.get(k)),None)
            return ': %s %s field %s claimed %r, recomputed %r'%(b.get('case_id'),b.get('reference_key'),k,a.get(k),b.get(k))
    return ''
def _check_runtime_fields(run):
    """EXT-A5-07: the runtime rule a current (0.14.0) run declares must be one this adapter writes (the candidate rule
    CANDIDATE_INVENTORY_1.9.0 (runtime.RULE_CURRENT) or the accepted Alpha.2 rule), with the pinned inventory and additions list for the candidate rule (and none for
    the accepted Alpha.2 rule), and a positive verified-file count."""
    rule=run.get('runtime_rule');n=run.get('runtime_files_verified')
    require(rule in (runtime.RULE_ACCEPTED,runtime.RULE_CURRENT),'unknown runtime rule %r'%(rule,))
    require(type(n) is int and n>0,'run manifest records no verified runtime files')
    if rule==runtime.RULE_CURRENT:
        _c,_i,inv_pin,_a,add_pin=runtime.rule_files(rule)
        inv=runtime.inventory(rule)   # the reviewer's pinned inventory, verified against its pins
        require(run.get('runtime_inventory_sha256')==inv_pin and run.get('approved_additions_sha256')==add_pin,'run used another candidate inventory / approved-additions list')
        require(run.get('rscript_sha256')==inv['rscript_sha256'] and n==len(inv['files']),'run runtime differs from the candidate inventory (Rscript or file count)')
    else:require(run.get('runtime_inventory_sha256') is None and run.get('approved_additions_sha256') is None,'accepted-runtime run names a candidate inventory')
def audit(archive,fixtures,worker_sha=None,worker_tree_sha=None,rescore=False,legacy=False):
    """Replay a returned archive.
    Strict replay (default): written by THIS adapter and contract; checks.json and every case summary must equal the
    recomputation from the raw evidence exactly. legacy=True: the same strict replay of an archive written by an adapter
    in LEGACY (same contract and SUP-1 hashes), reported as LEGACY_STRICT_REPLAY, never as current evidence.
    rescore=True (diagnostic only): an archive written by an earlier adapter (0.2.1 ...) is integrity-checked the same way
    and its raw evidence scored under the CURRENT contract; its claimed summary (older rules) is reported, not required
    to match, and the result is never a strict consistency claim."""
    require(not (rescore and legacy),'--rescore and --legacy are different review modes')
    if worker_sha:worker_sha=worker_sha.lower()
    if worker_tree_sha:worker_tree_sha=worker_tree_sha.lower()
    require((worker_sha is None)==(worker_tree_sha is None),'frozen review needs both --worker-sha and --worker-tree-sha')
    verify(fixtures)
    if legacy:require(sha(archive) in LEGACY_ARCHIVES,'--legacy replays only the pinned historical archives (%s); this archive (SHA-256 %s) is not one of them'%('; '.join(LEGACY_ARCHIVES.values()),sha(archive)))
    with tempfile.TemporaryDirectory() as td,zipfile.ZipFile(archive) as z,zipfile.ZipFile(fixtures) as pf,contextlib.ExitStack() as es:
        p=Path(td); infos=z.infolist();seen=set();names=[];total=0;require(len(infos)<=MAX_ENTRIES,'archive entry limit')
        for i in infos:
            n=i.filename;path=PurePosixPath(n);mode=(i.external_attr>>16)&0o170000
            require(n and '\\' not in n and ':' not in n and not path.is_absolute() and all(x not in ('.','..','') for x in n.rstrip('/').split('/')) and all(x==x.rstrip(' .') for x in n.rstrip('/').split('/')) and mode!=stat.S_IFLNK and not any(ord(ch)<32 for ch in n) and all(x.split('.')[0].casefold() not in RESERVED for x in n.rstrip('/').split('/')),'unsafe archive path')
            require(n.rstrip('/').casefold() not in seen,'archive path collision');seen.add(n.rstrip('/').casefold());total+=i.file_size;require(total<=MAX_TOTAL,'archive size limit')
            if not i.is_dir():names.append(n)
        require('RESULT_SHA256SUMS.txt' in names,'missing manifest');m=z.read('RESULT_SHA256SUMS.txt').decode();listed={}
        for line in m.splitlines():
            digest,n=line.split('  ',1);require(n not in listed,'duplicate manifest entry');listed[n]=digest
        require(set(listed)==set(names)-{'RESULT_SHA256SUMS.txt'},'manifest inventory mismatch')
        for n,h in listed.items():require(hashlib.sha256(z.read(n)).hexdigest()==h,'tampered artifact '+n)
        z.extractall(p)
        run=load(p/'run_manifest.json');same_13=run.get('contract_sha256')==sha(contract.CONTRACT) and run.get('sup1_sha256')==sha(contract.SUP1)
        same_contract=run.get('contract')==CONTRACT_VERSION and same_13 and all(run.get(k)==sha(f) for k,f in {**x14.FILES,**x15.FILES,**x16.FILES,**x17.FILES,**x18.FILES,**x19.FILES,**x20.FILES,**x21.FILES}.items())   # current: 1.3 + 1.4.3 + 1.5.0 + 1.6.0 + 1.7.0 + 1.8.0 + 1.9.0 + 1.10.0 + 1.11.0 files
        same_legacy=run.get('adapter') in LEGACY and _legacy_contract_ok(run,same_13)                                     # historical: its own revision
        if rescore:require(run.get('adapter') in ('0.2.1','0.3.0','0.3.1','0.3.2','0.3.3','0.4.0','0.4.1','0.4.2','0.4.3','0.4.4','0.4.5','0.5.0','0.6.0','0.7.0','0.8.0','0.9.0','0.10.0','0.10.1','0.11.0','0.11.1','0.11.2','0.11.3','0.12.0','0.12.1','0.13.0','0.13.1',ADAPTER_VERSION),'archive written by an unknown adapter version')
        elif legacy:require(run.get('adapter') in LEGACY and same_legacy and LEGACY[run['adapter']]['controller_digest'] in (None,run.get('controller_digest')),'--legacy replays only adapter %s archives under %s with their pinned controller digest (this archive: adapter %s, %s, controller digest %s)'%('/'.join(LEGACY),contract.VERSION,run.get('adapter'),run.get('contract'),run.get('controller_digest')))
        else:require(run.get('adapter')==ADAPTER_VERSION and same_contract,'archive written by adapter %s / %s, not %s / %s (use --legacy for a strict replay of a %s archive, --rescore for a diagnostic re-scoring)'%(run.get('adapter'),run.get('contract'),ADAPTER_VERSION,CONTRACT_VERSION,'/'.join(LEGACY)))
        has_records=any(n.rsplit('/',1)[-1].casefold()==PROCESS_FILE for n in names)
        if legacy:
            L=LEGACY[run['adapter']];require(tuple(sorted(run))==L['manifest_keys'],'adapter %s archives have other run-manifest fields'%run['adapter'])
            require(has_records==L['process_records'],'adapter %s archives %s process records'%(run['adapter'],'have' if L['process_records'] else 'have no'))
        if not (rescore or legacy):
            # adapter 0.6.0 - 0.14.0 (AUD-W0D-01 applied to the current version too): exact run-manifest fields and a valid runtime rule
            require(tuple(sorted(run))==_M0140,'run manifest fields differ from what adapter %s writes'%ADAPTER_VERSION)
            _check_runtime_fields(run)
        if not (rescore or legacy):require(run.get('controller_digest')==controller_digest(),'archive written by other controller code (controller digest %s, this reviewer %s)'%(run.get('controller_digest'),controller_digest()))
        # AUD-ATA4-01: process records are mandatory and validated wherever the writing adapter recorded them
        process_required=(LEGACY[run['adapter']]['process_records'] if legacy else (run.get('adapter') not in ('0.2.1','0.3.0','0.3.1') or has_records or 'controller_digest' in run if rescore else True))
        refs=contract.load_references(fixtures);refs.update(x14.load_references(fixtures));refs.update(x15.load_references());planned=run['planned']
        ids=PLANNED if run.get('adapter') in (ADAPTER_VERSION,'0.12.0','0.12.1','0.13.0','0.13.1') else IDS_110 if run.get('adapter') in ('0.11.0','0.11.1','0.11.2','0.11.3') else IDS_19 if run.get('adapter') in ('0.10.0','0.10.1') else IDS_18 if run.get('adapter') in ('0.8.0','0.9.0') else IDS_17 if run.get('adapter')=='0.7.0' else IDS_16 if run.get('adapter')=='0.6.0' else IDS_15 if run.get('adapter')=='0.5.0' else IDS_14 if run.get('adapter') in ('0.4.0','0.4.1','0.4.2','0.4.3','0.4.4','0.4.5') else IDS_13   # 0.4.x planned 1.3 + 1.4; earlier adapters the 1.3 cases only
        require((planned==ids or (rescore and planned==IDS_13[:8])) and run['source_sha256']==SRC_PIN and run['portable_sha256']==PORTABLE_PIN and run['fixture_sha256']==PIN,'run contract mismatch');require(run['mode']==('FROZEN_QA_PILOT_UNACCEPTED_HOST' if worker_sha else ('SOURCE_CANDIDATE_UNACCEPTED' if run.get('candidate_src_digest') else 'SOURCE_REAL_R_PILOT_NOT_PORTABLE')) and run.get('worker_sha256')==worker_sha and run.get('worker_tree_sha256')==worker_tree_sha,'run mode/worker mismatch')
        claimed=load(p/'summary.json');require([x['case_id'] for x in claimed]==planned,'case summary inventory mismatch')
        cases=[x for x in readcsv(ROOT/'reference/Pilot_Case_Map.csv')+readcsv(ROOT/'reference/Refusal_Case_Map.csv')+x14.case_map()+x15.case_map()+x16.case_map()+x17.case_map()+x18.case_map()+x19.case_map()+x20.case_map()+x21.case_map() if x['case_id'] in planned];  # a 0.2.1 archive planned the 8 pilot cases only
        keys=readcsv(ROOT/'reference/Pilot_Reference_Keys.csv');rosters=readcsv(ROOT/'reference/Pilot_Expected_Input_Rosters.csv')+x14.rosters();results=[];allchecks=[];case_errors=[];mismatch=[]
        require(set(x.name for x in (p/'cases').iterdir())==set(planned),'raw case inventory mismatch')
        # an adapter-0.4.0 / 0.4.1 archive is scored under its own revision exactly as it was written (its rows only)
        if legacy and LEGACY[run['adapter']].get('contract') in x14.REVISIONS:es.enter_context(x14.revision(LEGACY[run['adapter']]['contract']))
        for case in cases:
            c=case['case_id'];d=p/'cases'/c
            pinned=sha(x17.fixture_path(case['fixture'])) if c in x17.IDS or c in x18.IDS or c in x19.IDS or c in x20.IDS or c in x21.IDS else sha(x15.FIXTURES/case['fixture']) if c in x15.IDS or c in x16.IDS else hashlib.sha256(pf.read('StatExplore_Permanent_Fixtures_v0.16.0/'+case['dataset_member'])).hexdigest()   # 1.5.0: committed synthetic fixtures
            require(sha(d/'input.csv')==case['dataset_sha256']==pinned,'fixture mismatch '+c)
            prior=next(x for x in claimed if x['case_id']==c);gui_planned=bool(run.get('gui')) and gui_planned_case(c,run.get('adapter'));a1_done=False
            # AUD21-03: the per-case claimed check files are compared with the recomputation (removed from the extraction
            # first, so a file the recomputation does not write cannot pass as recomputed)
            claimed_files={f:_claimed_file(z,names,'cases/%s/%s'%(c,f)) for f in CLAIM_FILES}
            for f in CLAIM_FILES:(d/f).unlink(missing_ok=True)
            try:
                if process_required:process_records(d,gui_planned)   # whole process.json: object, known records, each valid
                for envf in (d/'raw').glob('environment.json'):require(load(envf)['rscript_sha256']==run['rscript_sha256'],'worker used a different Rscript than the controller verified')
                actual,cc=evaluate(c,d,case,[r for r in rosters if r['case_id']==c],[k for k in keys if k['case_id']==c],refs,worker_sha,run['worker_module_root'],process_required);allchecks+=cc;a1_done=True
                if gui_planned:   # the controller starts the GUI only after a completed A1 evaluation: its record is then mandatory
                    try:actual['gui']=evaluate_gui(c,d,refs,worker_sha,run['worker_module_root'],process_required)
                    except Exception as e:actual['gui']={'status':failed_status(e,d,'gui/gui_result.json'),'detail':str(e)}
                    if 'detail' in actual['gui']:actual['gui']['detail']=detail(actual['gui']['detail'],d)
            except Exception as e:
                actual={'case_id':c,'status':failed_status(e,d,'raw/result.json'),'detail':detail(e,d)};case_errors.append('%s: %s'%(c,detail(e,d)))
                if process_required and gui_planned and not a1_done and not isinstance(e,ProcessEvidenceError) and 'gui' in load(d/PROCESS_FILE):
                    actual.update(status='EVIDENCE_INVALID',detail='GUI process record present although the recomputed A1 evaluation did not complete (the controller starts the GUI only after it): '+str(e))
                if prior.get('status') not in ('FAIL','BLOCKED','EVIDENCE_INVALID'):actual['detail']='claimed result not verified: '+actual['detail']
            # AUD-W0D-02: a claim that differs keeps the RECOMPUTED outcome (status and A3 stay as recomputed, e.g.
            # EVIDENCE_INVALID); the mismatch is stated in the detail and the replay is INCONSISTENT, never all-pass.
            # AUD-W0D-07: the mismatch is decided BEFORE the reviewer annotates the detail.
            file_diff=[f for f in CLAIM_FILES if claimed_files[f]!=((load(d/f) if (d/f).is_file() else None))]
            mismatch.append(not rescore and (actual!=prior or bool(file_diff)))
            if mismatch[-1]:
                note='claimed result not verified: summary inconsistent with recomputed result %s'%c if actual!=prior else \
                    'claimed result not verified: claimed check file(s) %s differ from the recomputation of %s'%(', '.join(file_diff),c)
                if 'claimed result not verified' not in actual.get('detail',''):actual['detail']=note+('; '+actual['detail'] if actual.get('detail') else '')
                if a1_done:case_errors.append('%s: %s'%(c,note))
            if rescore:actual['claimed_by_archive']={k:prior.get(k) for k in ('status','anchors','passed')}
            results.append(actual)
        if not rescore:require(load(p/'checks.json')==allchecks,'claimed anchor checks inconsistent with raw evidence'+_first_diff(load(p/'checks.json'),allchecks)+(' (cases whose evidence did not verify: %s)'%'; '.join(case_errors) if case_errors else ''))
        consistent=not any(mismatch) if not rescore else None
        mode='DIAGNOSTIC_RESCORE' if rescore else ('LEGACY_STRICT_REPLAY' if legacy else 'STRICT_REPLAY')
        a1={s:sum(x['status']==s for x in results) for s in sorted({x['status'] for x in results})}
        a3={s:sum(x['gui']['status']==s for x in results if 'gui' in x) for s in sorted({x['gui']['status'] for x in results if 'gui' in x})}
        all_pass=consistent is not False and all(x['status'] in PASS_STATUS and ('gui' not in x or x['gui']['status']=='GUI_PASS') for x in results) and (not run.get('gui') or all('gui' in x for x in results if gui_planned_case(x['case_id'],run.get('adapter'))))
        return {'mode':mode,'legacy_basis':LEGACY[run['adapter']]['basis'] if legacy else None,'process_records':'required and validated' if process_required else 'not recorded by adapter %s (only a kill is known)'%run.get('adapter'),'archive_adapter':run.get('adapter'),'archive_contract':run.get('contract'),'archive_contract_sha256':run.get('contract_sha256'),'current_contract_sha256':sha(contract.CONTRACT),'adapter':ADAPTER_VERSION,'contract':CONTRACT_VERSION,'runtime_rule':run.get('runtime_rule'),'scope':'review of source or QA pilot only; full adapter gates still pending','consistent_with_claimed_summary':consistent,'a1_status_counts':a1,'a3_status_counts':a3,'all_cases_pass':all_pass,'cases':results,'anchor_checks':len(allchecks),'anchor_passes':sum(x['anchor_verdict']=='PASS' for x in allchecks)}
def verdict_line(out):
    """One human line: the replay mode, whether the claims match the recomputation, and the case outcomes."""
    if out['consistent_with_claimed_summary'] is None:head='%s (diagnostic, not a strict consistency claim)'%out['mode']
    else:head='%s %s'%(out['mode'],'CONSISTENT: every claimed record matches the recomputation' if out['consistent_with_claimed_summary'] else 'INCONSISTENT: claimed results differ from the recomputation')
    cases=', '.join('%d %s'%(n,s) for s,n in out['a1_status_counts'].items())+(('; A3 '+', '.join('%d %s'%(n,s) for s,n in out['a3_status_counts'].items())) if out['a3_status_counts'] else '')
    if out['consistent_with_claimed_summary'] is None:tail='Diagnostic recomputation only (no claim about this archive): %s.'%('every recomputed case passes' if out['all_cases_pass'] else 'NOT every recomputed case passes')
    else:tail='All cases pass.' if out['all_cases_pass'] else 'NOT all cases pass.'
    return 'REVIEW: %s. Cases: %s. Anchors %d/%d. %s Not an acceptance verdict.'%(head,cases,out['anchor_passes'],out['anchor_checks'],tail)
def cli(argv,prog='review.py'):
    """Exit 2 = review completed and the archive's claims match the recomputation;
    3 = claims differ from the recomputation; 1 = archive rejected (integrity, identity or version); 64 = usage error.
    4 = diagnostic rescore completed (never a strict consistency claim).
    Exit 2 is never an acceptance verdict: read the case outcomes ('all_cases_pass', REVIEW line)."""
    a=argparse.ArgumentParser(prog=prog);a.add_argument('archive',type=Path);a.add_argument('fixtures',type=Path);a.add_argument('--worker-sha');a.add_argument('--worker-tree-sha')
    m=a.add_mutually_exclusive_group();m.add_argument('--legacy',action='store_true',help='strict replay of an archive written by adapter '+'/'.join(LEGACY)+' under the same contract');m.add_argument('--rescore',action='store_true',help='diagnostic: score an older archive under the current contract (no strict claim)')
    try:args=a.parse_args(argv)
    except SystemExit as e:return 0 if e.code==0 else 64
    try:out=audit(args.archive,args.fixtures,args.worker_sha,args.worker_tree_sha,args.rescore,args.legacy)
    except Exception as e:   # a rejected archive is a verdict, not a crash
        print('REVIEW REJECTED THE ARCHIVE:',type(e).__name__,e);return 1
    print(json.dumps(out,indent=2));print(verdict_line(out))
    if out['consistent_with_claimed_summary'] is None:return 4
    return 2 if out['consistent_with_claimed_summary'] else 3
if __name__=='__main__':
    sys.exit(cli(sys.argv[1:]))
