"""Builds the v1.6.2 registers from the repository records (never hand-edited), following docs/v1.6.1/make_registers.py
(quoted CSV, LF; qualification fields PENDING until a qualification run of the v1.6.2 frozen candidate is bound).
v1.6.2 is a corrective release of v1.6.1 (build e23cff2): nothing of the v1.6.1 qualification is transferred to the
v1.6.2 candidate (OWN-162-03: earlier passes cannot qualify changed bytes); the v1.6.1 runs appear only as history.

Usage:
    python docs/v1.6.2/make_registers.py [--check]

Outputs (docs/v1.6.2/):
- decision_register_v1.6.2.csv            OWN-162-* / INT-162-* of DECISIONS_v1.6.2.md + every v1.6.1 decision carried
                                          (status unchanged; v1.6.2 re-confirms nothing by itself)
- defect_register_v1.6.2.csv              AUD161-001 (P2 proposed, INT-162-01), the wide-to-long probes W2L-01..05,
                                          G5-04 (fixed), DEV162-01, FREEZE162-01, OBS162-01 and every v1.6.1 row carried
                                          (kind kept; G5-04 is superseded by its v1.6.2 row)
- Gate_Register_v1.6.2.csv                G0 - G6 for the v1.6.2 candidate (all NOT_RUN; G4 PENDING_OWNER, never PASS
                                          before the owner's attended runs) + the matrix boundary route G08 (no gate)
- Run_Register_v1.6.2.csv                 developer-side runs of v1.6.2 (never qualification) + every v1.6.2
                                          qualification run (PENDING) + the v1.6.1 runs of record as history
- requirements_traceability_v1.6.2.csv    the 708 v1.6.1 rows carried byte for byte (column v162_change appended; REMAP
                                          lists the rows whose mapping v1.6.2 changes) + the AUD161 / W2L / G5-04 rows
`--check` exits 1 when a written file differs from what the records give now.
"""
from __future__ import annotations

import csv
import io
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
V161 = ROOT / "docs" / "v1.6.1"
VERSION = "1.6.2"
PENDING = "PENDING"
BASE = "e23cff25a7e8afa05b87ae0aad8d3f8ae00e6e69"   # v1.6.1 build (published); v1.6.2 corrects it
GATES = {   # protocol gates for the v1.6.2 corrective candidate (scope = the directive; status from RESULTS only)
    "G0": "identity: v1.6.1 baseline e23cff2 / ancestry and the exact frozen v1.6.2 candidate (portable, exe, source, "
          "kit, ATA, runtime and package inventories, PF130 binding, roster, runner manifests; build metadata 1.6.2, "
          "candidate null, clean)",
    "G1": "science: AUD161-001, wide-to-long declared coding (W2L-01..05) and G5-04 corrections (regression tests, kit "
          "X162 with red controls, auditor scripts before / after), native R and independent oracles, refusals (source "
          "suite v1.6 / v1.6.1 / v1.6.2 stages, route crosswalk)",
    "G2": "integration: acceptance kit SX-ACC-1.6.2-1 on the real display (502 / 12, N1, X162 incl. the packaged GUI "
          "date case) and ATA adapter 0.11.2 / ATA-CONTRACT-1.10.0 (frozen + killed pilots, configured suite)",
    "G3": "regression: entire source suite of record on the frozen roster (runner F162, JUnit reconciled, declared skips "
          "only), mandatory stress checks (large inputs, repeated use, memory, cancellation, recovery; OWN-162-06) + "
          "traceability reconciliation of the 708 + new rows on that suite of record",
    "G4": "owner-attended: matched performance (four-version comparison PERF162-REV-1 with the v1.6.2 candidate) and "
          "actual offline firewall-block qualification with a positive control, scoped temporary rules, cleanup and "
          "restoration proof (general firewall stays enabled; OWN-162-07) - run by the owner personally on the final "
          "Windows portable; PENDING_OWNER until then, never PASS before",
    "G5": "Q1 / Q2 on the same frozen build, the 26-row qualification review register (18 Q1 + 8 Q2 stages, matched_power "
          "Q2-POWER-ENV) + fresh independent review (developer side; not independent certification)",
    "G6": "acceptance: zero unresolved P0-P2, no unapproved P3 (OWN-162-05), dispositions, identifier gate on every asset, "
          "owner authorization (private candidate; no publication by the workstreams, OWN-162-02)",
}
QUAL_RUNS = [   # (run_key, scope, gate)
    ("G0_IDENTITY", "frozen v1.6.2 candidate identity manifest + binding (hashes, provenance, inventories)", "G0"),
    ("ATA_PILOTS", "ATA source / frozen / killed pilots (adapter 0.11.2)", "G2"),
    ("SUITE_OF_RECORD", "source suite of record (clean extract, frozen roster F162, ATA env)", "G3"),
    ("STRESS_REGRESSION", "mandatory stress checks: large inputs, repeated use, memory, cancellation, recovery "
                          "(OWN-162-06)", "G3"),
    ("TRACE_V162_SOR", "traceability reconciliation of the 708 + new rows on the v1.6.2 suite of record", "G3"),
    ("KIT_REAL_DISPLAY", "acceptance kit SX-ACC-1.6.2-1, real display (incl. X162.gui.inspector_dates)", "G2"),
    ("ATA_CONFIGURED", "configured ATA (adapter 0.11.2, incl. the 0.11.1 legacy replay)", "G2"),
    ("AUD161_ATTENDED_EXCEL", "attended real-display AUD161-001 step: two-row workbook built in real Excel "
                              "(manual_acceptance_v1.6.2.md 2.23)", "G2"),
    ("PERF_MATCHED", "matched performance v1.4.0 / v1.5.0 / v1.5.1 / v1.6.2, 2 + 20 per block (PERF162-REV-1)", "G4"),
    ("PERF_NEW_CALIBRATION", "new-workload calibration (PERF162-REV-1, as PERF-REV-2)", "G4"),
    ("PERF_NEW_TIMING", "new-workload timing (PERF162-REV-1, as PERF-REV-2)", "G4"),
    ("PERF_V161_BASELINE_OPTIONAL", "optional separate v1.6.1 baseline block (owner's choice; reported separately, never "
                                    "transferred)", "G4"),
    ("OFFLINE_REHEARSAL", "offline rehearsal A1 on an already-released portable (not candidate evidence)", "G4"),
    ("OFFLINE", "firewall-block offline run of the v1.6.2 candidate (positive control, scoped rules, cleanup, "
                "restoration proof)", "G4"),
    ("Q1", "Q1 round (runner F162, operator agent)", "G5"),
    ("Q2", "Q2 round (runner F162, operator agent)", "G5"),
    ("REVIEW_REGISTER_26", "the 26-row qualification review register of the v1.6.1 Q1 / Q2 stages reconciled with their "
                           "v1.6.2 counterparts (incl. the matched_power Q2-POWER-ENV rerun or equivalence)", "G5"),
    ("PF130_BIND", "PF130 bound from this candidate's gate evidence (cumulative fixture history preserved)", "G1"),
    ("IDENTIFIER_GATE", "identifier / privacy gate over the staged assets", "G6"),
]
OWNER_RUNS = {"PERF_MATCHED", "PERF_NEW_CALIBRATION", "PERF_NEW_TIMING", "PERF_V161_BASELINE_OPTIONAL", "OFFLINE_REHEARSAL",
              "OFFLINE"}
FROZEN = "dc386fb082df73dd2606428cc3751da6a4de9b12"   # frozen candidate (attempt 2; WS_FREEZE_NOTES.md)
PORTABLE = "b6af3ebfbab77a69d2ddcec6138aef6f89ddc8bc866e6895e6e383991a9afd4a"
_Q1 = "SX_F162_Q1_20261222_102049_8cde2d40.zip (642e7c22...)"
_Q2 = "SX_F162_Q2_20261222_115818_d41a2ad0.zip (736684e8...)"
RUN_RESULTS: dict[str, tuple[str, str, str, str, str]] = {   # key -> (commit, evidence, raw_result, status, note)
    "G0_IDENTITY": (FROZEN, "E:/sx_v162_work/freeze/candidate_SHA256SUMS.txt; E:/sx162fq/BINDING_F162.json (b64eac2b...)",
                    "portable b6af3ebf..., exe 12197883..., source 23a94134..., kit 1a27a8b8..., ATA kit 6ea68dd8...; "
                    "_build.json 1.6.2 / candidate null / clean / commit dc386fb0; src_digest 7903df6a... (538 files); "
                    "runtime inventory = INVENTORY_PIN_160 f1d7f1a1... (8882 files, 159 packages); portable vs v1.6.1: 5 "
                    "files differ (exe, base_library.zip, _build.json / .txt, README.md); --selftest --full OK; provenance "
                    "with the e23cff2 / 3b4309b / 2d8f5fd / 241076d / fa919a9 ancestry checked", "PASS",
                    "the runner's identity_g0 stage re-checks in Q1 (PASS_WITHIN_SCOPE)"),
    "ATA_PILOTS": (FROZEN, "E:/sx_v162_work/freeze/ata/pilots (source c910c339, frozen 6fa56a3f, killed 95702fd8)",
                   "source and frozen: 49 CONTRACT_PASS + 2 REFUSAL_PASS, 32 A3 GUI_PASS, 0 FAIL; killed (--timeout 3): 30 "
                   "CONTRACT_PASS + the genuine time-limit failures (evidence for the configured suite)", "PASS",
                   "adapter 0.11.2, controller digest 828d924c... (source = frozen kit)"),
    "SUITE_OF_RECORD": (FROZEN, "E:/sx162sor (reconciliation.json 7cefc32e...)",
                        "RECONCILED: 10134 roster nodes in 51 stages, 9869 PASS, 0 FAIL / ERROR / NOT_RUN, 265 declared skips "
                        "(1 declaration unused: the private-runner derivative test ran); attempt 1 (build 91d4dc9) was "
                        "NOT_RECONCILED (1 FAIL FREEZE162-02, 3 ERROR FREEZE162-03) and is superseded", "PASS",
                        "clean source extract of dc386fb, frozen roster F162, short root E:/sx162sor"),
    "STRESS_REGRESSION": (FROZEN, "E:/sx_v162_work/freeze/stress/out (STRESS_SUMMARY_v162.md)",
                          "inspector 1M rows x5 numeric 10.4-10.8 s / peak RSS 571-574 MB, x5 dates 10.6-10.8 s / 590-592 MB, "
                          "identical results, typed refusals; 200k-row XLSX with blank dates: import 7.2 s, missingness kept, "
                          "numeric refused; GUI inspector 25 cycles real display: all refused / reported, RSS +0.3 MB, 0 "
                          "errors / dialogs; cancel / recovery tests 96 passed x3; ATA stress 3 cycles 0 orphans, statuses "
                          "identical", "REVIEW_REQUIRED",
                          "raw outcomes with limitations (retained RSS about 4 MB per 1M-row repetition; ATA observation ids "
                          "differ per run); developer timings are not G4"),
    "TRACE_V162_SOR": (FROZEN, "docs/v1.6.2/qualification/trace_v162/ (annotations route_annotations_v161.csv)",
                       "711 rows: 598 ALL_PASS, 101 REFUSAL_VERIFIED, 8 GATE_EVIDENCE_ONLY, 3 PARTIAL (declared skips), 1 "
                       "NO_TEST_EVIDENCE (X02.backlog_p4); the 708 baseline rows identical to the v1.6.1 trace; 0 node FAIL / "
                       "not in the suite of record; 1 records-format mismatch on the new W2L row", "REVIEW_REQUIRED",
                       "docs/v1.6.2/qualification/RECONCILIATION_NOTES.md; mapping is not acceptance"),
    "KIT_REAL_DISPLAY": (FROZEN, "E:/sx_v162_work/freeze/kitx/StatExplore-1.6.2-Acceptance-Kit/results "
                         "(StatExplore_v1.6.2_Acceptance_Results_20261222_064516_350.zip 21a4cd85...)",
                         "SX-ACC-1.6.2-1 real display: 502 / 502 PASS (X162 7 / 7), 0 FAIL, 0 BLOCKED, 16 native dialog "
                         "interactions, 0 Qt widget dialogs, 0 unexpected dialogs; standalone N1 9 / 9", "PASS",
                         "automated real display"),
    "ATA_CONFIGURED": (FROZEN, "E:/sx_v162_work/freeze/ata/out_q (recon.json a78a40d4..., adapter_configured.xml, py313_unittest.txt)",
                       "ACCOUNTED (QUALIFICATION RUN): 463 testcases passed + 15 subtests, ATA_REQUIRE_FROZEN=1, CPython 3.11 + "
                       "3.13, incl. the adapter 0.11.1 legacy replay of the v1.6.1 pilots and the 0.11.0 replay", "PASS",
                       ">= the accounted v1.6.1 configured run (455)"),
    "Q1": (FROZEN, "E:/sx162fq/Results/" + _Q1,
           "FQ162 Q1: 72 stages, 53 PASS_WITHIN_SCOPE, 19 REVIEW_REQUIRED, 0 FAIL / BLOCKED; v162_kit 26 PASS + 3 ERROR "
           "(FREEZE162-05); evidence pinned (evidence.q1_*), final manifest re-written, PREFLIGHT CLEAN; the first Q1 / Q2 "
           "of this build were BLOCKED before any stage (FREEZE162-04, preserved)", "REVIEW_REQUIRED",
           "perf.* left open for the owner session"),
    "Q2": (FROZEN, "E:/sx162fq/Results/" + _Q2,
           "FQ162 Q2: 42 stages, 34 PASS_WITHIN_SCOPE, 8 REVIEW_REQUIRED, 0 FAIL / BLOCKED; PREFLIGHT CLEAN after Q2",
           "REVIEW_REQUIRED", "independent second round on the same bytes"),
    "REVIEW_REGISTER_26": (FROZEN, "docs/v1.6.2/qualification/StatExplore_v1.6.2_Qualification_Review.csv",
                           "26 / 26 rows answered (baseline columns byte-identical); every counterpart REVIEW_REQUIRED with "
                           "the baseline counts except v161_pf019 (+2 PASS, FREEZE162-01); matched_power: written "
                           "equivalence (Q2-POWER-ENV environmental, 10 / 10 exact pins)", "REVIEW_REQUIRED",
                           "review status DEVELOPER_RESPONSE; acceptance is the reviewer's"),
    "IDENTIFIER_GATE": (FROZEN, "E:/sx_v162_work/publish162/assets (SHA256SUMS.txt); identifier_gate_report.json; "
                        "host_gate_assets.json", "8 assets; identifier gate PASS (0 hits; self-test 0); host gate PASS (0 "
                        "unexpected, 20 allowed = the reviewed FREEZE161-04 declarations ported to the 1.6.2 names, 0 unused; "
                        "self-test 10 cases passed); token scan of the evidence / runner derivatives 0 hits with a positive "
                        "control; evidence privacy derivative 149 of 33176 members sanitized; runner derivative VERIFIED",
                        "PASS", "history gate e23cff2..v162/freeze: WS_FREEZE_NOTES.md"),
    "PF130_BIND": (FROZEN, "tests/fixtures/v162/PF130_candidate/bound_v1.6.2-dc386fb",
                   "PF130 bound (ata / sor / kit / runner EVIDENCE_PRESENT; timing / offline ABSENT); PF v0.19.0 / v0.19.1 "
                   "unchanged (cumulative history); the runner input pf130_v162 stays the predeclared BLOCKED placeholder "
                   "(no PF archive with the v1.6.2 binding yet)", "PASS", "PF v0.19.2 append build: owner decision"),
}
GATE_RESULTS: dict[str, tuple[str, str, str, str, str]] = {}
EV = "E:/sx_v162_work/ev/"
DEV_RUNS = [   # developer-side runs of v1.6.2 (never qualification evidence): key, scope, tree, evidence, result, note
    ("DEV_AUD161_REPRO", "auditor check.py / gui.py unchanged on native Windows (Python 3.11.1, pandas 3.1.1): v1.6.1 "
     "source before, candidate source after", "e23cff2 src / 867402c",
     EV + "aud161_001 (before_check.log, before_gui.log, after_check.log, after_gui.log)",
     "before: identical to the audit (numeric: 1 eligible, gap 9.22495e+18; occasion index ranks the missing date "
     "first; date/time control 1 missing time, 0 eligible, no gap); after: numeric / occasion refused with the pointer, "
     "date/time control unchanged", "docs/v1.6.2/WS_DEV_NOTES.md section 1 / 5; source level, not the frozen portable"),
    ("DEV_AUD161_PROBES", "auditor probes.py (167 cases)", "e23cff2 src / 867402c",
     EV + "probes_before.log; " + EV + "probes_after.log",
     "v1.6.1: 106 STRUCTURE_MATCH + 55 MATCH + 6 DIFFERENCE (5 wide-to-long + decimal); candidate: 107 + 60, 0 "
     "DIFFERENCE", "docs/v1.6.2/WS_DEV_NOTES.md section 5"),
    ("DEV_AUDIT_SCRIPTS_AFTER", "auditor keyed.py, reproduce*.py, oracles.py, stress.py, control.py (PF106) on the "
     "candidate source", "867402c", EV + "*_after.log",
     "as the audit; keyed 167 / 167 match; PF106 control 3 / 3; stress 3 x 100 000 rows -> 10 000 eligible",
     "docs/v1.6.2/WS_DEV_NOTES.md section 5; not the OWN-162-06 stress qualification"),
    ("DEV_AUD161_REDGREEN", "tests/test_v162_aud161.py: red on the v1.6.1 source, green on the fix", "e23cff2 src / 867402c",
     EV + "redgreen_before.log", "v1.6.1 source: 16 failed, 2 passed (the positive / numeric controls); candidate: "
     "18 passed", "docs/v1.6.2/WS_DEV_NOTES.md section 5"),
    ("DEV_INHERITED_AFFECTED", "affected inherited suites (longitudinal pre-flight, infra GUI + hooks, long refusals, "
     "X161 kit cases incl. red controls, v1.2 longitudinal; d03, v161 aud160 / kit / fq161, mixed, v136)", "867402c",
     EV + "dev_b1.log", "73 passed; 159 passed + 1 failed (test_v161_kit_fq161 stage rules: FREEZE162-01, pre-existing "
     "on main)", "docs/v1.6.2/WS_DEV_NOTES.md section 5"),
    ("DEV_KIT_X162_REDGREEN", "kit case X162 from source: red on the v1.6.1 source, green on this tree", "v162/kit",
     EV + "redgreen (x162_red_v161src.txt, x162_green_src.txt)",
     "red: 5 / 7 FAIL on the v1.6.1 source (positive_control and oracle_grid are Date / time controls); green: 7 / 7 "
     "PASS", "docs/v1.6.2/WS_KIT_NOTES.md"),
    ("DEV_KIT_TESTS", "kit / successor / docs tests of the kit workstream", "v162/kit", EV + "kit (kit_b1.log, kit_b2.log)",
     "kit_b1 65 passed + 1 failed (manual-acceptance guide, record-dependent); kit_b2 81 passed, 9 declared skips, 1 "
     "failed (test_Q08 README kit name, pre-existing); kit_b6 27 passed", "docs/v1.6.2/WS_KIT_NOTES.md"),
    ("DEV_ATA_TESTS", "ATA adapter 0.11.2 tests, legacy 0.11.1 / 0.11.0 replays, root ATA tests", "v162/ata",
     EV + "kit (qa_adapter_tests.log, legacy0111.log, legacy0110.log, root_tests.log)",
     "qa_adapter 242 passed, 221 skipped (env-gated); Legacy0111 1 passed; Legacy0110 1 passed; root 80 passed, 1 "
     "skipped", "docs/v1.6.2/WS_ATA_NOTES.md"),
]
AUDIT = [   # (id, area, summary, fix, evidence)
    ("AUD161-001", "D03 time coding (core/structure.py _finite_times, TimeCoding.encode) and the longitudinal inspector",
     "a blank Excel date became a second visit under the default numeric coding: pd.to_numeric turned NaT into the "
     "finite sentinel -2**63 (1 eligible person, gap near 9.22e18); valid dates were read as storage ticks in the "
     "requested units; the occasion index ranked the missing date first; the date/time control was correct",
     "867402c: temporal types (datetime64 at any resolution, time-zone aware, periods, object dates, timedelta) detected "
     "before numeric conversion; numeric / occasion-index coding of dates and durations refused with "
     "d03.reshape.invalid_spec pointing to Date / time coding with explicit units and an origin (INT-162-02); lost "
     "missingness refused; no origin inferred; input data and missing masks unchanged",
     "tests/test_v162_aud161.py (test_AUD161_001_*); kit X162.date.* / X162.gui.inspector_dates; "
     "E:/sx_v162_work/ev/aud161_001; docs/v1.6.2/WS_DEV_NOTES.md"),
]
W2L = [   # the five wide-to-long probes of the audit (results/probes311.log): id, case, expected refusal
    ("W2L-01", "numeric coding, declared times ['0','bad','1']", "d03.reshape.invalid_spec"),
    ("W2L-02", "numeric coding, declared times ['0','Inf']", "d03.reshape.invalid_spec"),
    ("W2L-03", "occasion-index coding, declared times ['0','bad','1']", "d03.reshape.invalid_spec"),
    ("W2L-04", "occasion-index coding, declared times ['0','Inf']", "d03.reshape.invalid_spec"),
    ("W2L-05", "occasion-index coding, declared times [0,2,7]", "d03.time.equidistant_substitution"),
]
FINDINGS = [   # further v1.6.2 findings: id, kind, severity, area, summary, evidence, decision_ids, status, origin, pending
    ("G5-04", "REVIEW_FINDING", "P4 (pre-existing)", "D03 inspector (structure_checks.inspect irregular gaps)",
     "irregular-gap test used exact float equality ([0, 0.1, 0.2, 0.3] reported irregular); v1.6.1: not changed, "
     "DISCLOSED. Fix (v1.6.2, INT-162-04): the shared occasion-index tolerance equally_spaced (atol 1e-12 x max(1, "
     "|first gap|), rtol 0); [0, 0.1, 0.2, 0.3] regular, [0, 0.1, 0.2, 0.4] irregular; raw gaps still reported",
     "tests/test_v162_aud161.py::test_G5_04_decimal_spacing_regular_and_irregular_control; kit X162.inspect.decimal_spacing",
     "INT-162-04", "FIXED_PENDING_QUALIFICATION", "G5 fresh-context review of v1.6.1 33d9509 (carried, supersedes the "
     "v1.6.1 row)", PENDING),
    ("DEV162-01", "DEVELOPER_FINDING", "P3 (proposed)", "D03 time coding (TimeCoding._encode_datetime)",
     "time-zone aware dates under Date / time coding with a naive origin raised a raw TypeError (same family as "
     "AUD161-001; found while testing the fix); numbers under Date / time coding were silently read as nanoseconds "
     "since 1970. Fix: aware dates need an aware origin and naive dates a naive origin (typed refusal "
     "d03.reshape.invalid_spec otherwise, never assumed); numbers and durations refused as not dates",
     "tests/test_v162_aud161.py::test_AUD161_001_timezone_aware_dates; "
     "tests/test_v162_aud161.py::test_AUD161_001_durations_and_numbers_are_not_dates; kit X162.date.type_safety",
     "INT-162-05", "FIXED_PENDING_QUALIFICATION", "v1.6.2 fix development (pre-existing since v1.6.0)", PENDING),
    ("FREEZE162-01", "FREEZE_FINDING", "P4 (test hygiene; no product impact)", "runner stage rules (tests/test_v161_pf0191.py)",
     "tests/test_v161_pf0191.py was added after the v1.6.1 build without a runner stage, so "
     "test_v161_kit_fq161::test_F161_stage_rules_new_and_inherited_unchanged reports it as unassigned (v161_other)",
     "docs/v1.6.2/WS_DEV_NOTES.md section 5; docs/v1.6.2/WS_KIT_NOTES.md open item 2", "INT-162-09",
     "FIX_IN_FQ162 (runner FQ162 1.0.0-F162.0 assigns the stage)", "post-freeze records of v1.6.1", PENDING),
    ("FREEZE162-02", "FREEZE_FINDING", "P4 (test harness; no product impact)", "tests/test_v161_pf019.py (PF v0.19.0 rebuild)",
     "test_PF019_private_build_is_append_only_reproducible_and_pinned rebuilt the immutable PF v0.19.0 from the live "
     "repository, which since a0d69ea4 (after the v1.6.1 build) also holds the PF130 binding folder bound_v1.6.1-e23cff2 "
     "(a PF v0.19.1 member): the rebuild could not reproduce the pin (suite of record of attempt 1, 91d4dc9: 1 FAIL). Fix "
     "(test only, dc386fb): the rebuild reads a view of the v0.19.0 inputs without the bound_* folders (asserted to be the "
     "only difference); no pin changed",
     "E:/sx_v162_work/ev/freeze/FREEZE162-02 (red_sor_attempt1_v161_pf019.log; green_worktree.log 2 passed); suite of "
     "record dc386fb", "-", "FIXED (test harness)", "v1.6.2 freeze attempt 1 (suite of record)", "none"),
    ("FREEZE162-03", "FREEZE_FINDING", "P4 (staging; no product impact)", "suite-of-record location (path length)",
     "the 3 runner-fixture tests of tests/test_v162_kit_fq162.py ERROR at setup in the attempt-1 suite of record: the F162 "
     "assembly nests three scratch levels (about 217 characters below the pytest basetemp) and the root "
     "E:/sx_v162_work/freeze/sor/run exceeded the Windows 259-character limit. Fix (staging): the suite of record runs from "
     "the short root E:/sx162sor (same rule class as the runner's 20-character root); no test or tool changed",
     "E:/sx_v162_work/ev/freeze/red_sor_attempt1_v162_kit.log; suite of record dc386fb (the 3 nodes PASS)", "-",
     "FIXED (staging)", "v1.6.2 freeze attempt 1 (suite of record)", "none"),
    ("FREEZE162-04", "FREEZE_FINDING", "P3 (runner defect; no product impact)", "runner FQ162 (f162.pins, combined input scan)",
     "the predeclared BLOCKED placeholder input inputs.pf130_v162 (name / sha256 null) was passed to the round's input "
     "scan, which crashed with 'NoneType' object has no attribute 'casefold' before any stage ran: Q1 and Q2 of dc386fb "
     "were BLOCKED (sessions and result ZIPs preserved). Fix (runner only, 60c093b, tools/fq162/port_f162.py patch of "
     "f162.py): an unbound placeholder input is left out of PINS['inputs']; runner re-assembled, re-bound (binding "
     "identical except the evidence pin), sealed, final manifest, PREFLIGHT CLEAN; Q1 / Q2 re-run",
     "E:/sx_v162_work/ev/freeze/FREEZE162-04_red_Results; FREEZE162-04_green_pins.txt; FREEZE162-04_fq162_tests.log "
     "(18 passed)", "-", "FIXED (runner, after the build; no application bytes)", "v1.6.2 freeze (Q1 start)", "none"),
    ("FREEZE162-05", "FREEZE_FINDING", "P4 (test harness in the Q1 environment; no product impact)",
     "tests/test_v162_kit_fq162.py runner fixture inside the runner's Q1 session",
     "Q1 stage v162_kit: 26 PASS, 3 ERROR (stage REVIEW_REQUIRED): inside the runner session the runner's own modules "
     "(f160_rules / f161_rules / f162_rules, pre-imported by the stage wrapper b3_collect.py from the runner root) shadow "
     "the candidate source's tools/fq16x modules of the same names, so the fixture's mk_runner_f161 / mk_runner_f162 "
     "resolve to the runner-root copies, which have no inherited/ folder (FileNotFoundError). The same 3 nodes PASS in "
     "the suite of record. Not fixed in this candidate (a test change needs a re-freeze): proposed fix = the fixture "
     "loads the source tools by path (importlib) for the next build",
     "E:/sx_v162_work/ev/freeze/FREEZE162-05 (q1_v162_kit_execution.log, shadowing_probe.txt, sor_same_nodes.txt)", "-",
     "OPEN (disclosed; owner / reviewer decision)", "v1.6.2 Q1 (runner session)", "REVIEW"),
    ("FREEZE162-06", "FREEZE_FINDING", "P4 (records test; no product impact)", "tests/test_v162_records.py (owner steps)",
     "test_REL162_release_notes_draft_pending_and_disclosures required the DRAFT owner-steps page with its @@ placeholders "
     "(written for the pre-build state, 'filled after the build'). Successor edit in the records commit after the build "
     "(not part of the frozen source): the DRAFT with its placeholders, or the FINAL page of the frozen candidate with no "
     "placeholder left that names the build commit", "tests/test_v162_records.py; docs/v1.6.2/OWNER_ATTENDED_STEPS.md", "-",
     "FIXED (records test successor rule)", "v1.6.2 freeze records", "none"),
    ("OBS162-01", "OBSERVATION", "P4 (theoretical exposure)", "analysis/longitudinal_preflight.py (AR(1) gap note)",
     "the pre-flight AR(1) gap note uses pd.to_numeric on the time column; the GUI time selector excludes date columns, "
     "so only an API call with a date column would compute an advisory note on ticks; no fitted-model effect",
     "docs/v1.6.2/WS_DEV_NOTES.md section 4", "INT-162-10", "NOT_CHANGED (outside the corrective scope; disclosed)",
     "v1.6.2 downstream-consumer review", "none"),
]


def q(rows: list[list[str]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writerows(rows)
    return buf.getvalue()


def _csv(path: pathlib.Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def decision_rows() -> list[tuple[str, str]]:
    text = (HERE / "DECISIONS_v1.6.2.md").read_text(encoding="utf-8")
    return [m.groups() for m in re.finditer(r"^\| ((?:OWN|INT)-162-\d{2}) \| (.*) \|$", text, re.M)]


def decisions() -> list[list[str]]:
    out = [["decision_id", "date", "kind", "decision", "status", "evidence", "release", "qualification_pending"]]
    for did, body in decision_rows():
        own = did.startswith("OWN")
        out.append([did, "2026-12-19", "OWNER_DECISION" if own else "INTEGRATOR_DECISION", body.strip(),
                    "DECIDED" if own else "PROPOSED_PENDING_OWNER_RATIFICATION", "docs/v1.6.2/DECISIONS_v1.6.2.md",
                    VERSION, PENDING])
    for r in _csv(V161 / "decision_register_v1.6.1.csv"):
        rel = r["release"] if "carried" in r["release"] else r["release"] + " (carried)"
        out.append([r["decision_id"], r["date"], r["kind"], r["decision"], r["status"], r["evidence"], rel, "none"])
    return out


def defects() -> list[list[str]]:
    out = [["id", "kind", "severity", "area", "summary", "evidence", "decision_ids", "status", "origin",
            "qualification_pending"]]
    for aid, area, summary, fix, ev in AUDIT:
        out.append([aid, "AUDIT_FINDING", "P2 (proposed by the audit; owner ratification requested)", area,
                    f"{summary}. Fix: {fix}", ev, "INT-162-01; INT-162-02; INT-162-05", "FIXED_PENDING_QUALIFICATION",
                    "independent post-release audit of v1.6.1 (e23cff2)", PENDING])
    for wid, case, rid in W2L:
        out.append([wid, "AUDIT_OBSERVATION", "P3 (proposed; API only, no GUI failure demonstrated)",
                    "D03 wide -> long (core/structure.py wide_to_long declared time_coding)",
                    f"{case} was accepted with the coding recorded as provenance only (v1.6.1). Fix: the declared coding "
                    f"is binding (INT-162-03); now refused with {rid}; stored values stay as declared",
                    "tests/test_v162_aud161.py::test_W2L_declared_coding_invalid_values_refused; "
                    "tests/test_v162_aud161.py::test_W2L_irregular_occasion_index_refused_numeric_and_labels_kept; "
                    "kit X162.reshape.declared_coding; audit results/probes311.log", "INT-162-03",
                    "FIXED_PENDING_QUALIFICATION", "independent post-release audit of v1.6.1 (e23cff2)", PENDING])
    for row in FINDINGS:
        out.append(list(row))
    own = {r[0] for r in FINDINGS}
    for r in _csv(V161 / "defect_register_v1.6.1.csv"):
        if r["id"] in own:   # superseded by its v1.6.2 row (same id, same kind)
            continue
        out.append([r["id"], r["kind"], r["severity"], r["area"], r["summary"], r["evidence"], r["decision_ids"],
                    r["status"] + " (carried from v1.6.1)", r["origin"], r["qualification_pending"]])
    return out


def gates() -> list[list[str]]:
    out = [["gate", "scope", "candidate_commit", "artifact_sha256", "evidence", "raw_status", "reviewer_disposition",
            "qualification_pending"]]
    for g, scope in GATES.items():
        if g in GATE_RESULTS:
            c, sha, ev, raw, disp = GATE_RESULTS[g]
            done = raw == "PASS" and not disp.startswith("PENDING")
            out.append([g, scope, c, sha, ev, raw, disp, "none" if done else f"PENDING:{g}"])
        elif g == "G4":
            out.append([g, scope, PENDING, PENDING, PENDING, "PENDING_OWNER",
                        "PENDING_OWNER: the owner runs the offline firewall test and the matched performance personally "
                        "(docs/v1.6.2/OWNER_ATTENDED_STEPS.md); not DEFERRED, never PASS before", "PENDING_OWNER:G4"])
        else:
            out.append([g, scope, PENDING, PENDING, PENDING, "NOT_RUN", PENDING, f"PENDING:{g}"])
    out.append(["G08", "matrix gate route G08.gate: roadmap / platform boundary (display scaling, accessibility, installer, "
                "upgrade, rollback / uninstall, clean-machine deferred to v1.8)", "-", "-",
                "README (deferred to v1.8, owner-approved); no decision id found (ERR161-03)", "SCOPE_ONLY",
                "no gate: a scope statement, not a qualification; installer and physical scaling deferrals kept separate",
                "OWNER_QUESTION"])
    return out


def runs() -> list[list[str]]:
    out = [["run_key", "scope", "kind", "tree_or_commit", "evidence_path", "raw_result", "status", "gate",
            "qualification_pending", "notes"]]
    for key, scope, tree, ev, res, note in DEV_RUNS:
        out.append([key, scope, "DEVELOPER_SIDE (not candidate qualification)", tree, ev, res, "REVIEW_REQUIRED", "-",
                    "none", f"never qualification evidence; {note}"])
    for key, scope, g in QUAL_RUNS:
        if key in RUN_RESULTS:
            c, ev, raw, status, note = RUN_RESULTS[key]
            out.append([key, scope, "QUALIFICATION", c, ev, raw, status, g,
                        "none" if status == "PASS" else f"PENDING:{key}", note])
        elif key in OWNER_RUNS:
            out.append([key, scope, "QUALIFICATION (owner-attended)", PENDING, PENDING, PENDING, "PENDING_OWNER", g,
                        f"PENDING_OWNER:{key}", "the owner runs it personally from docs/v1.6.2/OWNER_ATTENDED_STEPS.md"
                        + ("; optional" if key.endswith("_OPTIONAL") else "")])
        else:
            out.append([key, scope, "QUALIFICATION", PENDING, PENDING, PENDING, "NOT_RUN", g, f"PENDING:{key}", ""])
    for r in _csv(V161 / "Run_Register_v1.6.1.csv"):
        if not r["kind"].startswith("QUALIFICATION") or r["status"] in ("NOT_RUN", "PENDING_OWNER"):
            continue
        out.append(["V161_" + r["run_key"], r["scope"], "HISTORY_V161 (v1.6.1 build e23cff2; not v1.6.2 evidence)",
                    r["tree_or_commit"], r["evidence_path"], r["raw_result"], r["status"], "-", "none",
                    "baseline result preserved; no pass transferred to v1.6.2 (OWN-162-03)"])
    return out


# ---- traceability -------------------------------------------------------------------------------------------------------
REMAP: dict[str, tuple[str, str]] = {}   # route_id -> (test_node_ids, v162_change); no v1.6.1 mapping changes in v1.6.2
T = "tests/test_v162_aud161.py::"
K = "tests/test_v162_kit_cases.py::test_KIT162_X162_case_passes_on_this_tree"
NEW_ROWS = [   # route_id, scope, planned_disposition, refusal_or_flag_id, nodes, change
    ("D03.v162.aud161_001_temporal_time_refusal", "CORE", "REFUSE_WITH_REASON (d03.reshape.invalid_spec)",
     "d03.reshape.invalid_spec",
     [T + "test_AUD161_001_blank_excel_date_is_no_second_visit", T + "test_AUD161_001_two_real_dates_positive_control",
      T + "test_AUD161_001_dates_randomized_grid_matches_bruteforce_oracle",
      T + "test_AUD161_001_filtered_and_all_missing_dates", T + "test_AUD161_001_every_resolution",
      T + "test_AUD161_001_timezone_aware_dates", T + "test_AUD161_001_durations_and_numbers_are_not_dates",
      T + "test_AUD161_001_numeric_ordered_and_missing_times_unchanged",
      T + "test_AUD161_001_gui_inspector_refuses_numeric_and_keeps_date_control", K,
      "tests/test_v162_kit_cases.py::test_KIT162_red_temporal_refusal_removed"],
     "NEW_V162: AUD161-001 / DEV162-01 (INT-162-01 / -02 / -05); kit X162.date.excel_blank_refused / positive_control / "
     "oracle_grid / type_safety, X162.gui.inspector_dates"),
    ("D03.v162.w2l_declared_coding_binding", "CORE",
     "REFUSE_WITH_REASON (d03.reshape.invalid_spec; d03.time.equidistant_substitution)",
     "d03.reshape.invalid_spec; d03.time.equidistant_substitution",
     [T + "test_W2L_declared_coding_invalid_values_refused",
      T + "test_W2L_irregular_occasion_index_refused_numeric_and_labels_kept", K,
      "tests/test_v162_kit_cases.py::test_KIT162_red_wide_to_long_coding_not_validated"],
     "NEW_V162: W2L-01..05 (INT-162-03); kit X162.reshape.declared_coding"),
    ("D03.v162.g5_04_decimal_spacing", "CORE", "IMPLEMENT", "",
     [T + "test_G5_04_decimal_spacing_regular_and_irregular_control", K,
      "tests/test_v162_kit_cases.py::test_KIT162_red_inspector_spacing_exact_equality"],
     "NEW_V162: G5-04 (INT-162-04); kit X162.inspect.decimal_spacing"),
]


def traceability() -> list[list[str]]:
    with (V161 / "requirements_traceability_v1.6.1.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    head, carried = rows[0], rows[1:]
    cols = head + ["v162_change"]
    out = [cols]
    i_nodes = head.index("test_node_ids")
    for r in carried:
        row = list(r)
        change = "UNCHANGED (v1.6.1 row)"
        if r[0] in REMAP:
            row[i_nodes], change = REMAP[r[0]]
        out.append(row + [change])
    for rid, scope, disp, ref, nodes, change in NEW_ROWS:
        row = {"route_id": rid, "family_id": "D03", "scope": scope, "planned_disposition": disp,
               "refusal_or_flag_id": ref, "workstream": "v162", "pf_campaign": "PF106", "test_node_ids": "; ".join(nodes),
               "gate": "G1", "qualification_pending": PENDING, "v161_change": "-"}
        out.append([row[c] for c in head] + [change])
    return out


FILES = {
    f"decision_register_v{VERSION}.csv": decisions,
    f"defect_register_v{VERSION}.csv": defects,
    f"Gate_Register_v{VERSION}.csv": gates,
    f"Run_Register_v{VERSION}.csv": runs,
    f"requirements_traceability_v{VERSION}.csv": traceability,
}


def build() -> dict[str, str]:
    return {name: q(fn()) for name, fn in FILES.items()}


def main(argv: list[str]) -> int:
    built = build()
    if "--check" in argv:
        bad = [n for n, t in built.items() if not (HERE / n).is_file() or (HERE / n).read_text(encoding="utf-8") != t]
        print("registers up to date" if not bad else "differ: " + ", ".join(bad))
        return 1 if bad else 0
    for n, t in built.items():
        (HERE / n).write_text(t, encoding="utf-8", newline="\n")
        print(f"wrote {n}: {t.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
