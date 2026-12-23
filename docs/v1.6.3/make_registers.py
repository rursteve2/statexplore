"""Builds the v1.6.3 registers from the repository records (never hand-edited), following docs/v1.6.2/make_registers.py
(quoted CSV, LF; qualification fields PENDING until a qualification run of the v1.6.3 frozen candidate is bound).
v1.6.3 is a corrective release of v1.6.2 (build dc386fb): nothing of the v1.6.2 qualification is transferred to the
v1.6.3 candidate (OWN-162-03, OWN-163-09.6: passes are never transferred); the v1.6.2 runs appear only as history.

Usage:
    python docs/v1.6.3/make_registers.py [--check]

Outputs (docs/v1.6.3/):
- decision_register_v1.6.3.csv            OWN-163-* (incl. the Decision 8 / 9 sub-rows), INT-163-* and the open owner
                                          questions of DECISIONS_v1.6.3.md + every v1.6.2 row carried unchanged (column
                                          v163_note appended: the OWN-163-08.x ratification that applies to it)
- defect_register_v1.6.3.csv              AUD162-001, AUD162-002, TIME-D1, TIME-D2, TIME-P4-01, FREEZE162-05 and OBS162-01
                                          (v1.6.3 rows, after) every v1.6.2 row carried unchanged (column register appended;
                                          the two v1.6.2 rows with a v1.6.3 row are kept, marked SUPERSEDED_BY_V163_ROW)
- Gate_Register_v1.6.3.csv                G0 - G6 skeleton for the v1.6.3 candidate (NOT_RUN; G4 PENDING_OWNER, never PASS
                                          before the owner's attended runs) + the matrix boundary route G08 (no gate)
- Run_Register_v1.6.3.csv                 developer-side runs of v1.6.3 (never qualification) + every v1.6.3
                                          qualification run (PENDING rows for the freeze) + the v1.6.2 runs as history
- requirements_traceability_v1.6.3.csv    the 711 v1.6.2 rows carried byte for byte (column v163_change appended; REMAP
                                          lists the rows whose mapping v1.6.3 changes) + the AUD162 / TIME / INT-162-10 rows
- qualification/Qualification_Register_v1.6.3.csv   the owner's 27 prior stage rows (qualification/Qualification_27_owner.csv,
                                          byte copy of the handoff file) with the baseline columns unchanged and the v1.6.3
                                          columns left for the freeze, + the new v1.6.3 stages (Origin New)
- EXCEL_CHECKLIST_v1.6.3.md               the real-Excel checklist section of manual_acceptance_v1.6.3.md (one text, two
                                          files: the owner bundle copies this file)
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
V162 = ROOT / "docs" / "v1.6.2"
VERSION = "1.6.3"
PENDING = "PENDING"
DATE = "2026-12-22"
BASE = "dc386fb082df73dd2606428cc3751da6a4de9b12"   # v1.6.2 build (published); v1.6.3 corrects it
FROZEN = "45b4b87102fc18c200d890619e0be84f9ed775e1"   # the frozen v1.6.3 build (freeze records commit)
GATES = {   # protocol gates for the v1.6.3 corrective candidate (scope = the directive; status from RESULTS only)
    "G0": "identity: v1.6.2 baseline dc386fb / ancestry and the exact frozen v1.6.3 candidate (portable, exe, source, "
          "kit, ATA, runtime and package inventories, PF130 successor binding, roster, runner manifests; build metadata "
          "1.6.3, candidate null, clean; tooling / documentation commits after dc386fb recorded separately)",
    "G1": "science: AUD162-001, AUD162-002, TIME-D1 / TIME-D2 and INT-162-10 corrections (regression tests, kit X163 with "
          "red controls, the review scripts labels / fixed / clock / extra before / after), the time-handling audit matrix "
          "TIME-01 .. TIME-14 (OWN-163-11), refusals (source suite v163 stages, route crosswalk)",
    "G2": "integration: acceptance kit SX-ACC-1.6.3-1 on the real display (509 / 12, N1, X163) and ATA adapter 0.11.3 / "
          "ATA-CONTRACT-1.10.0 (frozen + killed pilots, configured suite incl. the 0.11.2 legacy replay)",
    "G3": "regression: entire source suite of record on the frozen roster (runner F163, JUnit reconciled, declared skips "
          "only, FREEZE162-05 nodes executing), mandatory stress checks (large inputs, repeated use, memory, "
          "cancellation, recovery) + traceability reconciliation (711 + new rows) and the conditional-route map on that "
          "suite of record (OWN-163-09.3 / -09.7)",
    "G4": "owner-attended: matched performance (four-version comparison PERF163-REV-1 with the v1.6.3 candidate, after the "
          "owner confirms the substitution and the optional baseline), actual offline firewall-block qualification with a "
          "positive control, scoped temporary rules, cleanup and restoration proof (general firewall stays enabled) and "
          "the real-Excel checks (OWN-163-05 / -06) - run by the owner personally on the final Windows portable from the "
          "owner bundle; PENDING_OWNER until then, never PASS before",
    "G5": "Q1 / Q2 on the same frozen build (a clean Q1 incl. the FREEZE162-05 nodes, OWN-163-03), the qualification "
          "register (the owner's 27 prior stage rows + the new v1.6.3 stages; matched_power Q2-POWER-ENV kept as a raw "
          "environment failure, OWN-163-04) + independent review (OWN-163-10)",
    "G6": "acceptance: zero unresolved P0-P2 (AUD162-002 blocking until the owner's disposition, OWN-163-02), no "
          "unapproved P3, dispositions, identifier gate on every asset, owner authorization (private candidate; no "
          "publication by the workstreams, OWN-163-10)",
}
QUAL_RUNS = [   # (run_key, scope, gate)
    ("G0_IDENTITY", "frozen v1.6.3 candidate identity manifest + binding (hashes, provenance, inventories)", "G0"),
    ("REVIEW_SCRIPTS_AFTER", "the review's labels.py / fixed.py / clock.py / extra.py on the frozen candidate (before = "
                             "the retained dc386fb logs)", "G1"),
    ("TIME_AUDIT_CANDIDATE", "time-handling audit matrix TIME-01 .. TIME-14 on the frozen candidate (OWN-163-11)", "G1"),
    ("POWER_RECHECK", "candidate outputs of the ten audited power designs rechecked against the exact pins "
                      "(OWN-163-04; Q2-POWER-ENV stays a raw environment failure)", "G1"),
    ("ATA_PILOTS", "ATA source / frozen / killed pilots (adapter 0.11.3)", "G2"),
    ("KIT_REAL_DISPLAY", "acceptance kit SX-ACC-1.6.3-1, real display (509 / 12 incl. X163)", "G2"),
    ("ATA_CONFIGURED", "configured ATA (adapter 0.11.3, incl. the 0.11.2 legacy replay)", "G2"),
    ("SUITE_OF_RECORD", "source suite of record (clean extract, frozen roster F163, ATA env; FREEZE162-05 nodes execute)",
     "G3"),
    ("STRESS_REGRESSION", "mandatory stress checks: large inputs, repeated use, memory, cancellation, recovery", "G3"),
    ("TRACE_V163_SOR", "traceability reconciliation (trace161/1.1) of the 711 + new rows on the v1.6.3 suite of record",
     "G3"),
    ("CONDITIONAL_MAP_SOR", "route-level map of the 142 conditional routes regenerated on the v1.6.3 suite of record "
                            "(OWN-163-09.3)", "G3"),
    ("EXCEL_ATTENDED", "owner real-Excel checks C1 - C5 (EXCEL_CHECKLIST_v1.6.3.md; OWN-163-06)", "G4"),
    ("PERF_MATCHED", "matched performance v1.4.0 / v1.5.0 / v1.5.1 / v1.6.3, 2 + 20 per block (PERF163-REV-1)", "G4"),
    ("PERF_NEW_CALIBRATION", "new-workload calibration (PERF163-REV-1, as PERF-REV-2)", "G4"),
    ("PERF_NEW_TIMING", "new-workload timing (PERF163-REV-1, as PERF-REV-2)", "G4"),
    ("PERF_V161_BASELINE_OPTIONAL", "optional separate historical v1.6.1 block (PERF163-C2, owner's confirmation; "
                                    "reported separately, never transferred)", "G4"),
    ("OFFLINE_REHEARSAL", "offline rehearsal A1 on the published v1.6.2 portable (not candidate evidence)", "G4"),
    ("OFFLINE", "firewall-block offline run of the v1.6.3 candidate (positive control, scoped rules, cleanup, "
                "restoration proof)", "G4"),
    ("Q1", "Q1 round (runner F163, operator agent; FREEZE162-05 nodes clean)", "G5"),
    ("Q2", "Q2 round (runner F163, operator agent)", "G5"),
    ("QUAL_REGISTER", "qualification/Qualification_Register_v1.6.3.csv: the owner's 27 prior stage rows + the new v1.6.3 "
                      "stages answered from Q1 / Q2", "G5"),
    ("PF130_SUCCESSOR", "PF130 successor record bound from this candidate's gate evidence (append-only; the v1.6.2 "
                        "binding bound_v1.6.2-dc386fb preserved; OWN-163-09.6)", "G1"),
    ("IDENTIFIER_GATE", "identifier / privacy gate over the staged assets", "G6"),
]
OWNER_RUNS = {"EXCEL_ATTENDED", "PERF_MATCHED", "PERF_NEW_CALIBRATION", "PERF_NEW_TIMING", "PERF_V161_BASELINE_OPTIONAL",
              "OFFLINE_REHEARSAL", "OFFLINE"}
FREEZE_FINDINGS: list[tuple] = [   # FREEZE163-NN rows (test-harness / staging / environment findings of the freeze)
    ("FREEZE163-01", "FREEZE_FINDING", "P4 (freeze staging; no product impact)", "freeze kit driver (E:/sx_v163_work/freeze/kit.sh)",
     "the ported real-display kit driver called Run_Acceptance.ps1 without -RealDisplay, so the first full kit run of "
     "45b4b87 ran offscreen: 500 PASS, 9 BLOCKED (N1 native checks: platform 'offscreen'). Corrected in the driver; the "
     "re-run on the real display passed 509 / 509; the red run is kept", "E:/sx_v163_work/ev/freeze/FREEZE163-01; "
     "E:/sx_v163_work/freeze/kitx_red_offscreen", "none", "DISCLOSED (driver corrected; red run preserved)",
     "v1.6.3 freeze (developer side)", "none"),
    ("FREEZE163-02", "FREEZE_FINDING", "P3 (runner tooling; no product impact; accepted and disclosed, fix deferred to the next version)",
     "runner F163 short root (f163_rules.ROOT_MAX_CHARS = 20) vs the v163_kit stage",
     "in Q1 from E:/sx163fq (10 characters) the v163_kit stage gave 4 ERROR at setup: the fq163 runner fixture nests "
     "_f162 / _f161 / _f160 / _f151 assemblies and one extracted member reached 260 characters (Windows limit 259; "
     "FREEZE162-03 class, one nesting level deeper). The 20-character rule is not sufficient for F163; the suite of record "
     "passed at exactly 259. Workaround: a fresh runner assembled from the frozen source, bound and sealed at E:/q3 "
     "(5 characters): Q1 v163_kit 35 / 35 PASS there. Owner's delegate: accepted as a disclosed P3, the rule change is "
     "deferred to the next version; workaround a runner root of at most 9 characters for v163_kit (noted in the owner "
     "steps; the owner rounds do not run v163_kit)",
     "E:/sx_v163_work/ev/freeze/FREEZE163-02 (Q1 SX_F163_Q1_20261223_102624_42b170ee.zip 7e02f33d..., v163_kit execution log)",
     "none (integrator decision under the owner's delegation, 2026-12-23)", "DISCLOSED (accepted P3; workaround runner root <= 9 characters; fix deferred)", "v1.6.3 freeze (Q1)", "none"),
    ("FREEZE163-03", "FREEZE_FINDING", "P4 (host environment; no product impact)", "Q1 stage suite_g8 on the developer host",
     "Q1 on E:/q3 stopped at suite_g8 with BLOCKED_OR_INTERRUPTED ([WinError 8] / [WinError 1455] the paging file is too "
     "small): host commit memory exhausted by other applications (about 7 GB free of 61 GB); two runner retries "
     "(--retry-blocked) blocked the same way. Closed by a later --retry-blocked once memory was free: Q1 77 stages, 0 FAIL / "
     "BLOCKED; Q2 43 stages, 0 FAIL / BLOCKED. Second runner observation (disclosed, runner unchanged): a stage blocked in "
     "observe() can leave its child process tree running; the orphaned suite_g8 pytest tree (PID 229604) wrote after the "
     "stage was hashed (evidence hash mismatch in the blocked package SX_F163_Q1_20261223_131144_7645feb2.zip, kept in the "
     "private supplement) and had to be ended before the successful retry",
     "E:/sx_v163_work/ev/freeze/FREEZE163-03", "none", "DISCLOSED (environment; closed by the runner retry; orphan-tree observation disclosed)", "v1.6.3 freeze (Q1)", "none"),
]
RUN_RESULTS: dict[str, tuple[str, str, str, str, str]] = {   # key -> (commit, evidence, raw, status, note): the freeze
    'G0_IDENTITY': (FROZEN, 'E:/sx_v163_work/freeze/candidate_SHA256SUMS.txt; E:/sx_v163_work/freeze/treediff_v162_v163.json (f3213ea9...); E:/sx_v163_work/freeze/Candidate_Runtime_Inventory_1.6.3.json (f1d7f1a1...)',
        'portable e0b382e5..., exe c7a007f5..., source a2c5354f..., kit 2e569348..., ATA kit 6d642d07...; _build.json 1.6.3 / candidate null / clean / src_digest d0dbeb1b...; selftest --full OK (37); tree diff vs v1.6.2: only the 5 expected files; inventory = INVENTORY_PIN_160; runner provenance ancestry checked',
        'PASS', "raw identity checks; acceptance is the reviewer's"),
    'REVIEW_SCRIPTS_AFTER': (FROZEN, 'E:/sx_v163_work/freeze/review_after (labels.log, fixed.log, clock.log, extra.log)',
        "'now' text: typed refusal d03.reshape.invalid_spec; origin 'now' / 'today': typed refusal; fixed date twice: 1 duplicate (person, time) cell (control kept); numeric schedules [0,1] / [1,2] / ns / [datetime,1]: typed refusal; NaT / None origin refused; ISO replay [0.0, 1.0]",
        'PASS', 'source extract of the frozen build; before = the retained dc386fb logs'),
    'TIME_AUDIT_CANDIDATE': (FROZEN, 'E:/sx_v163_work/freeze/q12r_steps.txt; Q1 SX_F163_Q1_20261223_150323_812f862a.zip v163_time; E:/sx163sor/junit/v163_time.xml',
        'tests/test_v163_time_audit.py 28 / 28 PASS in the suite of record and in Q1 (PASS_WITHIN_SCOPE)',
        'PASS', 'matrix rows TIME-01 .. TIME-14 by their tests'),
    'POWER_RECHECK': (FROZEN, 'E:/sx_v163_work/freeze/power/power_equiv_v163.json (a9e35424...); E:/sx_v163_work/freeze/power/Q2_POWER_ENV_RECHECK_v163.md',
        '10 / 10 designs reproduce the original exact pins (repr strings) in all 6 runs (alpha.6, alpha.7, candidate; Q1 and Q2); Q2-POWER-ENV raw FAIL kept (environment); design modules unchanged since v1.6.2',
        'REVIEW_REQUIRED', 'EQUIVALENT_OUTPUTS_ENVIRONMENT_NOT_MATCHED; scope approval OWN-163-04 only, not a runtime pass'),
    'ATA_PILOTS': (FROZEN, 'E:/sx_v163_work/freeze/ata/pilots',
        'adapter 0.11.3 digest 09fc05e2...: source and frozen 49 CONTRACT_PASS + 2 REFUSAL_PASS + 32 GUI_PASS, 0 FAIL; killed 30 + genuine time-limit failures',
        'PASS', ''),
    'KIT_REAL_DISPLAY': (FROZEN, 'E:/sx_v163_work/freeze/kitx/StatExplore-1.6.3-Acceptance-Kit/results (results ZIP 862aae46...)',
        'SX-ACC-1.6.3-1 real display: 509 / 509 PASS (X163 7 / 7), 0 FAIL, 0 BLOCKED, 16 native dialog interactions; -NativeDialogs N1 9 / 9 (a first offscreen run, FREEZE163-01, is kept as red evidence)',
        'PASS', ''),
    'ATA_CONFIGURED': (FROZEN, 'E:/sx_v163_work/freeze/ata/out_q (recon.json 26bbb5b7...)',
        'ACCOUNTED (QUALIFICATION RUN): 471 testcases passed + 15 subtests, RECONCILED; Legacy0112 (v1.6.2 0.11.2 pilots) and Legacy0111 replays passed; CPython 3.11 + 3.13',
        'PASS', ''),
    'SUITE_OF_RECORD': (FROZEN, 'E:/sx163sor/reconciliation.json (6caee6f2...)',
        'RECONCILED: 10298 roster nodes in 56 stages, 10033 PASS, 0 FAIL / ERROR / NOT_RUN, 265 declared skips (266 declarations unchanged, 87b3c499...)',
        'PASS', ''),
    'STRESS_REGRESSION': (FROZEN, 'E:/sx_v163_work/freeze/stress/out/STRESS_SUMMARY_v163.md (3d0c5e83...)',
        "inspector 1M rows x5 numeric / date / ISO text identical across reps (10.4-11.2 s, peak RSS 571-704 MB); typed refusals incl. 'now' and empty text; XLSX 200k; GUI 25x; cancel / recovery 3x 98 passed; ATA stress 3 cycles",
        'REVIEW_REQUIRED', 'raw outcomes + limitations; developer host'),
    'TRACE_V163_SOR': (FROZEN, 'docs/v1.6.3/qualification/trace_v163/run.json',
        '716 rows: 604 ALL_PASS, 101 REFUSAL_VERIFIED, 8 GATE_EVIDENCE_ONLY, 3 PARTIAL, 0 NO_TEST_EVIDENCE (trace161/1.1, SoR RECONCILED)',
        'REVIEW_REQUIRED', "acceptance is the owner's"),
    'CONDITIONAL_MAP_SOR': (FROZEN, 'docs/v1.6.3/qualification/CONDITIONAL_ROUTE_MAP_v1.6.3.csv',
        '142 routes: 45 ROUTE_NAMED_NODE, 40 SHARED_INVARIANT_WITH_ROUTE_CONDITION, 57 OPEN (byte-identical to the pre-freeze map)',
        'REVIEW_REQUIRED', '57 routes stay OPEN with reason'),
    'Q1': (FROZEN, 'E:/sx_v163_work/freeze/q12r_steps.txt; SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba176...)',
        'FQ163 Q1 on E:/q3: 77 stages, 59 PASS_WITHIN_SCOPE, 18 REVIEW_REQUIRED, 0 FAIL / BLOCKED; v162_kit 30 / 30 and v163_kit 35 / 35 PASS (FREEZE162-05 closed); evidence pinned, manifest + preflight CLEAN',
        'REVIEW_REQUIRED', 'earlier Q1 attempts kept: FREEZE163-02 (E:/sx163fq), FREEZE163-03 (memory, retries)'),
    'Q2': (FROZEN, 'E:/sx_v163_work/freeze/q12r_steps.txt; SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e09...)',
        'FQ163 Q2: 43 stages, 35 PASS_WITHIN_SCOPE, 8 REVIEW_REQUIRED, 0 FAIL / BLOCKED; preflight CLEAN',
        'REVIEW_REQUIRED', ''),
    'QUAL_REGISTER': (FROZEN, 'docs/v1.6.3/qualification/Qualification_Register_v1.6.3.csv',
        '36 rows: 27 baseline rows (baseline columns byte-identical) + 9 new; v1.6.3 raw outcomes with evidence hash; N09 real Excel PENDING_OWNER',
        'REVIEW_REQUIRED', "dispositions are the reviewer's"),
    'PF130_SUCCESSOR': (FROZEN, 'tests/fixtures/v163/PF130_candidate/bound_v1.6.3-45b4b87',
        'PF130 successor bound (ata / sor / kit / runner EVIDENCE_PRESENT; timing / offline ABSENT); bound_v1.6.2-dc386fb preserved',
        'PASS', 'PF v0.19.2 after finalization (OWN-163-07)'),
    "IDENTIFIER_GATE": (FROZEN, "E:/sx_v163_work/publish163 (identifier_gate_report.json, host_gate_assets.json, assets/SHA256SUMS.txt)",
        "8 assets: identifier gate PASS (0 hit rows, self-test 0); host gate PASS (0 hit rows, 20 allowed by the reviewed declarations, 0 unused); evidence derivative strict-verified (230 of 49 280 members changed; 2 private-only members listed by SHA-256); runner derivative VERIFIED (positive control 6 -> 0)",
        "PASS", ""),
}
GATE_RESULTS: dict[str, tuple[str, str, str, str, str]] = {   # evidence recorded for the frozen build; verdict = review
    'G0': (FROZEN, "portable e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f", 'G0_IDENTITY: candidate_SHA256SUMS, tree diff, runtime inventory, runner provenance', "EVIDENCE_RECORDED",
           "PENDING_REVIEW (independent review; owner authorization)"),
    'G1': (FROZEN, "portable e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f", 'REVIEW_SCRIPTS_AFTER, TIME_AUDIT_CANDIDATE, POWER_RECHECK, PF130_SUCCESSOR; suite-of-record stages v163_aud162 / v163_time', "EVIDENCE_RECORDED",
           "PENDING_REVIEW (independent review; owner authorization)"),
    'G2': (FROZEN, "portable e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f", 'KIT_REAL_DISPLAY (509 / 509, X163 7 / 7, N1 9 / 9), ATA_PILOTS, ATA_CONFIGURED (471 + 15, legacy 0.11.2 replay)', "EVIDENCE_RECORDED",
           "PENDING_REVIEW (independent review; owner authorization)"),
    'G3': (FROZEN, "portable e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f", 'SUITE_OF_RECORD RECONCILED (10033 PASS, 0 FAIL / ERROR / NOT_RUN), STRESS_REGRESSION, TRACE_V163_SOR, CONDITIONAL_MAP_SOR', "EVIDENCE_RECORDED",
           "PENDING_REVIEW (independent review; owner authorization)"),
    'G5': (FROZEN, "portable e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f", 'Q1 (59 PASS_WITHIN_SCOPE + 18 REVIEW_REQUIRED, 0 FAIL / BLOCKED), Q2 (35 + 8, 0 FAIL / BLOCKED), QUAL_REGISTER', "EVIDENCE_RECORDED",
           "PENDING_REVIEW (independent review; owner authorization)"),
    'G6': (FROZEN, "portable e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f", 'IDENTIFIER_GATE (8 assets PASS), defect register (0 unresolved P0-P2; AUD162-002 owner disposition), history gate', "EVIDENCE_RECORDED",
           "PENDING_REVIEW (independent review; owner authorization)"),
}
EV = "E:/sx_v163_work/ev/"
DEV_RUNS = [   # developer-side runs of v1.6.3 (never qualification evidence): key, scope, tree, evidence, result, note
    ("DEV_AUD162_REVIEW_SCRIPTS_BEFORE", "the review's labels.py / fixed.py / clock.py / extra.py on the published v1.6.2 "
     "build tree", "dc386fb (E:/sx_v163_base)", EV + "before (labels.log, labels_repeat5.log, fixed.log, clock.log, extra.log)",
     "as the review: text 'now' twice resolved to different instants (two visits, gaps change between calls); fixed "
     "date twice = one duplicate cell; origins now / today change with the clock; numeric schedules under Date / time "
     "accepted (extra.log)", "docs/v1.6.3/time_audit/ROUTE_EXPOSURE.md; source level, not the frozen portable"),
    ("DEV_AUD162_REDGREEN", "tests/test_v163_aud162.py: red on the v1.6.2 source, green on the fix", "dc386fb / 86f493f1",
     EV + "redgreen_before_aud162.log", "dc386fb: 35 failed, 21 passed (controls); 86f493f1: 56 passed",
     "fix commit 86f493f1"),
    ("DEV_FREEZE162_05", "FREEZE162-05: the three v162_kit runner-fixture nodes with the runner modules preloaded",
     "dc386fb / 9486eefb", EV + "forced_before_dc386fb.log; " + EV + "forced_after.log; " + EV + "freeze162_05_green_dev.log",
     "dc386fb with the F162 runner modules preloaded: 3 ERROR (the Q1 errors reproduced and retained); 9486eefb: 4 passed "
     "with the modules preloaded (resolved paths logged), 36 passed (fq162 / fq161 files)",
     "the clean Q1 run is the freeze's (OWN-163-03)"),
    ("DEV_TIME_AUDIT", "time-handling audit tests/test_v163_time_audit.py (28 tests, TIME-01 .. TIME-14)",
     "dc386fb / 3ba0762f / 08dc7caf", EV + "time (before_dc386fb.log, branch_prefix_red.log, after_branch.log, "
     "after_related_regression.log)", "dc386fb 16 failed / 12 passed; branch before the TIME-D1 / D2 fix 6 failed / 22 "
     "passed; 08dc7caf 28 passed; related regression 123 + 108 passed", "docs/v1.6.3/WS_TIME_NOTES.md"),
    ("DEV_KIT_X163_REDGREEN", "kit case X163 from source: red on the v1.6.2 build tree, green on this tree", "v163/kit",
     EV + "kit (x163_red_dc386fb.txt, x163_green_kit.txt)", "red: 4 / 7 FAIL on dc386fb (3 controls pass); green: 7 / 7 "
     "PASS", "docs/v1.6.3/WS_KIT_NOTES.md"),
    ("DEV_KIT_TESTS", "kit / successor / ATA tests of the kit workstream", "v163/kit", EV + "kit (g1 .. g6, ata/)",
     "39 + 76 + 60 + 100 (+1 record-dependent failure: manual guide) + 19 + 23 passed; qa_adapter 249 passed / 222 "
     "skipped (env-gated); legacy 0.11.2 / 0.11.1 replays 1 + 1 passed", "docs/v1.6.3/WS_KIT_NOTES.md"),
    ("DEV_TRACE_RECHECK_V162_SOR", "trace161/1.1 (both W2L refusal ids compared separately) re-run on the v1.6.2 suite "
     "of record", "v163/rec on E:/sx162sor (dc386fb SoR)", "docs/v1.6.3/qualification/trace_v162_recheck/",
     "711 rows; only D03.v162.w2l_declared_coding_binding changes: MISMATCH_PLANNED_TEXT_VS_REFUSAL_ID -> CONSISTENT "
     "(GAP_DISPOSITION_MISMATCH -> EVIDENCE_RECONCILED_PENDING_OWNER_ACCEPTANCE); the unchanged tool 1.0 reproduced "
     "trace_v162 byte for byte first", "docs/v1.6.3/qualification/RECONCILIATION_v1.6.3.md item 7"),
    ("DEV_REC_TESTS", "records workstream tests (test_v163_records, test_v163_records_reconciliation, test_v163_kit, "
     "test_v162_records)", "v163/rec", EV + "rec (rec_*.log)", "see docs/v1.6.3/WS_REC_NOTES.md",
     "docs/v1.6.3/WS_REC_NOTES.md"),
]
FINDINGS = [   # v1.6.3 rows: id, kind, severity, area, summary, evidence, decision_ids, status, origin, pending
    ("AUD162-001", "AUDIT_FINDING", "P2 (owner decision OWN-163-02)",
     "D03 Date / time coding (core/structure.py TimeCoding.validate / _encode_datetime) and the longitudinal inspector",
     "relative or clock-dependent text and origins ('now', 'today', time-only text) were handed to pandas and resolved "
     "against the wall clock: identical cells became different instants (a false second visit, false gaps) and results "
     "changed between calls; GUI-reachable (inspector). Fix 86f493f1: only fixed, complete dates are read (values and "
     "origin checked before parsing; _FIXED_DATETIME / _fixed_timestamp / _origin_timestamp / _check_tz); missing masks, "
     "declared units and time-zone checks kept; typed refusal d03.reshape.invalid_spec",
     "tests/test_v163_aud162.py (test_AUD162_001_*); tests/test_v163_time_audit.py (TIME-01 / -05 / -14); kit "
     "X163.date.*; E:/sx_v163_work/ev/before (review scripts on dc386fb); docs/v1.6.3/time_audit/ROUTE_EXPOSURE.md",
     "INT-163-01; INT-163-03; INT-163-04", "CORRECTED_PENDING_FREEZE",
     "independent post-release review of v1.6.2 (dc386fb)", PENDING),
    ("AUD162-002", "AUDIT_FINDING", "P2 (owner decision OWN-163-02; exposure evidence: API only)",
     "D03 wide -> long declared Date / time coding (core/structure.py wide_to_long)",
     "a declared Date / time coding accepted the numeric schedules [0,1], [1,2] and [0,86400000000000] and the stored "
     "column was refused on replay; a mixed date and integer raised TypeError. Fix 86f493f1: observed scalar types and "
     "the stored column (read-back) checked before a dataset is returned; typed refusals, no partial write, ISO replay "
     "stable, uncoded labels and numeric offsets unchanged. Exposure: API only (GUI wide -> long and mixed-model page "
     "never supply a time coding; no restored-project replay; no generated code). Stays blocking until the owner "
     "dispositions the proposed change (OWN-163-02)",
     "tests/test_v163_aud162.py (test_AUD162_002_*); tests/test_v163_time_audit.py (TIME-09 / -11); kit "
     "X163.reshape.*; docs/v1.6.3/time_audit/ROUTE_EXPOSURE.md", "INT-163-02; INT-163-04; OWN-TIME-04",
     "CORRECTED_PENDING_FREEZE; BLOCKING_PENDING_OWNER_DISPOSITION",
     "independent post-release review of v1.6.2 (dc386fb)", PENDING),
    ("TIME-D1", "AUDIT_FINDING", "P2 (proposed; owner ratification requested, OWN-TIME-04)",
     "D03 long -> wide (core/structure.py long_to_wide) / restore_long",
     "two differently written time values with the same encoded time ('2020-01-01' / '2020-01-01T00:00'; '1' / '01') "
     "created a second all-empty visit column recorded as structurally absent, and restore_long rewrote the second "
     "spelling to the first (source label lost); GUI-reachable (inspector long -> wide). Fix 08dc7caf: typed refusal "
     "d03.reshape.invalid_spec naming both values",
     "tests/test_v163_time_audit.py::test_TIME_10_two_labels_of_one_time_refused_not_relabelled; "
     "E:/sx_v163_work/ev/time", "INT-163-06; OWN-TIME-04", "CORRECTED_PENDING_FREEZE",
     "v1.6.3 time-handling audit (OWN-163-11)", PENDING),
    ("TIME-D2", "AUDIT_FINDING", "P3 (proposed; API only; owner ratification requested, OWN-TIME-04)",
     "D03 wide -> long schedule storage / provenance (core/structure.py wide_to_long)",
     "declared date objects or numpy numbers produced a dataset that could not be saved (raw TypeError: not JSON "
     "serializable; the atomic save kept the old file) and numpy integer schedules were stored as text. Fix 08dc7caf: "
     "numpy numbers become Python numbers; date objects recorded as ISO text read back to the same times",
     "tests/test_v163_time_audit.py::test_TIME_09_numpy_number_schedule_stays_numeric; "
     "tests/test_v163_time_audit.py::test_TIME_13_reshaped_schedule_of_date_or_numpy_values_saves_and_reopens",
     "INT-163-07; OWN-TIME-04", "CORRECTED_PENDING_FREEZE", "v1.6.3 time-handling audit (OWN-163-11)", PENDING),
    ("TIME-P4-01", "AUDIT_OBSERVATION", "P4 (residual; API only; not fixed, disclosed)",
     "D03 wide -> long provenance of declared values",
     "other non-JSON declared wide -> long values (e.g. Decimal) still make the reshaped dataset unsaveable (the atomic "
     "save keeps the old file; same item as REV1-P4-06); the non-ASCII-digit observation of the audit is corrected as "
     "REV1-P4-01", "docs/v1.6.3/WS_TIME_NOTES.md (Defects found)", "INT-163-08",
     "OPEN_DISCLOSED (P4 backlog; no fix in the corrective scope)", "v1.6.3 time-handling audit (OWN-163-11)", "none"),
    ("FREEZE162-05", "FREEZE_FINDING", "P4 (test harness in the Q1 environment; no product impact)",
     "tests/test_v162_kit_fq162.py / tests/test_v161_kit_fq161.py runner fixtures (tests/runner_isolation.py)",
     "v1.6.2 Q1 stage v162_kit: 3 ERROR at setup (runner modules preloaded by the stage wrapper shadowed the candidate "
     "source's tools/fq16x modules). Fix 9486eefb (test harness, OWN-163-03): the fixtures assemble in a fresh "
     "interpreter from explicit source paths; control test_F162_runner_assembly_isolated_from_preloaded_runner_modules "
     "proves the wrong module cannot be selected; original errors reproduced on dc386fb and retained; a clean Q1 run "
     "and suite of record are the freeze's",
     "E:/sx_v163_work/ev/forced_before_dc386fb.log; E:/sx_v163_work/ev/forced_after.log; "
     "E:/sx_v163_work/ev/freeze162_05_green_dev.log; v1.6.2 E:/sx_v162_work/ev/freeze/FREEZE162-05", "INT-163-09; OWN-163-03",
     "CORRECTED_PENDING_FREEZE (clean Q1 + suite of record pending)", "v1.6.2 Q1 (runner session); supersedes the v1.6.2 "
     "row (carried below unchanged)", PENDING),
    ("OBS162-01", "OBSERVATION", "P4 (API exposure; no fitted-model effect)", "analysis/longitudinal_preflight.py (AR(1) gap note)",
     "the pre-flight AR(1) spacing advisory used pd.to_numeric on the time column (a date column gave a note in storage "
     "ticks; GUI selectors exclude date columns). Fix 86f493f1 (INT-162-10, OWN-163-08.5): the note is never computed "
     "from date ticks; direct AR(1) advisory regression and GUI exposure verification added",
     "tests/test_v163_aud162.py::test_INT_162_10_ar1_note_never_reports_storage_ticks; "
     "tests/test_v163_aud162.py::test_INT_162_10_gui_time_selectors_exclude_date_columns; kit X163.preflight.ar1_date_note",
     "INT-163-05; INT-162-10", "CORRECTED_PENDING_FREEZE", "v1.6.2 downstream-consumer review; supersedes the v1.6.2 row "
     "(carried below unchanged)", PENDING),
]
RV = "E:/sx_v163_work/review1/REVIEW1.md"
RV_FIX = ("integrator correction commit 88029a93 on dev/v163; tests/test_v163_aud162.py::test_REV1_*, the REV1 preload checks "
          "in tests/test_v162_kit_fq162.py / test_v163_kit_fq163.py; forced Q1-style run E:/sx_v163_work/ev/forced_all_after.json")
for _rid, _sev, _area, _summary, _status in [
    ("REV1-P3-1", "P3 (independent review; test harness, no product impact)",
     "tests/test_v16x_kit_fq16x.py module-level / function-level runner imports",
     "FREEZE162-05 only partly closed: the fq test modules still import f160_rules / f161_rules / f162_rules at module "
     "level through sys.path, so with the runner copies preloaded (as in the Q1 session) the tests bind the runner copies "
     "and check the runner's files, not the source (no error raised; probe p_freeze.py); test_v160_kit_fq160 / "
     "_bind still assemble in process. Correction: the isolation extended to the module-level and function-level runner "
     "imports of every fq test file", "CORRECTED_PENDING_FREEZE"),
    ("REV1-P3-2", "P3 (independent review; API)", "D03 wide -> long (core/structure.py wide_to_long)",
     "two declared occasions with the same time were accepted (coded: same encoded time, e.g. '2020-01-01' and "
     "'2020-01-01T00:00'; uncoded: the same value, e.g. [1, 1.0]), giving duplicate (person, time) rows that the TIME-D1 "
     "check of long -> wide then refused (one-directional fix). Correction: typed refusal d03.reshape.invalid_spec",
     "CORRECTED_PENDING_FREEZE"),
    ("REV1-P4-01", "P4 (independent review)", "D03 Date / time coding (_FIXED_DATETIME)",
     "non-ASCII digits (e.g. Arabic-Indic) passed the fixed ISO check (deterministic, but against the ISO-only "
     "contract). Correction: ASCII-only digits", "CORRECTED_PENDING_FREEZE"),
    ("REV1-P4-02", "P4 (independent review)", "D03 long -> wide refusal wording",
     "distinct instants equal only at float precision (100 ns apart, days from 1900) were refused as 'written "
     "differently but are the same time'. Correction: the refusal wording names times equal at float precision",
     "CORRECTED_PENDING_FREEZE"),
    ("REV1-P4-03", "P4 (independent review)", "D03 wide -> long provenance (_recorded)",
     "the provenance wrote date values in ISO 'T' form while the stored column used str() form (also in 'absent' "
     "entries); nothing replays from provenance. Correction: provenance spelling = stored column",
     "CORRECTED_PENDING_FREEZE"),
    ("REV1-P4-04", "P4 (independent review; residual)", "D03 wide -> long numeric schedules",
     "a numpy float32 schedule [0.1, 0.2] is stored and recorded as its exact float64 value 0.10000000149011612 (v1.6.2: "
     "label '0.1')", "DISCLOSED (not changed)"),
    ("REV1-P4-05", "P4 (independent review; residual, performance)", "D03 Date / time encoding of text / object columns",
     "text and object date columns are encoded in a Python loop: 300k unique ISO text 0.16 -> 1.62 s, 300k datetime "
     "objects 0.04 -> 1.52 s, 1M low-cardinality text 0.26 -> 0.48 s; datetime64 unchanged; results identical",
     "DISCLOSED (not changed)"),
    ("REV1-P4-06", "P4 (independent review; residual, API)", "D03 wide -> long provenance of declared values",
     "Decimal schedules stay text and still block API saves (= TIME-P4-01)", "DISCLOSED (not changed)"),
]:
    FINDINGS.append((_rid, "REVIEW_FINDING", _sev, _area, _summary, RV + ("; " + RV_FIX if _status.startswith("CORR")
                     else ""), "INT-163-16", _status, "independent review REVIEW1 of the v1.6.3 corrective (d34c078c)",
                     PENDING if _status.startswith("CORR") else "none"))
FA = "E:/sx_v163_work/fable_final/FINAL_AUDIT.md"
FA_FIX = ("integrator correction commit a1bad630 on dev/v163; tests/test_v163_aud162.py::test_FINAL_* (red on dc386fb); "
          "preloaded two-module probe E:/sx_v163_work/fable_final/p6_both_dev.txt")
for _rid, _sev, _area, _summary, _status in [
    ("FA163-P3-1", "P3 (final audit; test harness, no product impact)", "tests/runner_isolation.py prefer_source",
     "a test module's teardown put the preloaded runner copies back before the next fq test module ran, so with both "
     "fq162 and fq163 files in one preloaded session the fq163 function-level imports could bind runner copies (latent; "
     "all tests passed). Correction: each fq module re-applies the source preference at its own setup",
     "CORRECTED_PENDING_FREEZE"),
    ("FA163-P3-2", "P3 (final audit; API and GUI)", "D03 wide -> long helper columns",
     "a wide variable named _declared (new) or _order (v1.6.2) was silently dropped from the long dataset. Correction: "
     "the helper column names are chosen so they never equal a dataset variable", "CORRECTED_PENDING_FREEZE"),
    ("FA163-P3-3", "P3 (final audit; API only)", "D03 wide -> long uncoded duplicate occasions",
     "uncoded schedules that differ only before storage ([1, '1', 2] stored as text '1', '1'; [True, 1, 2] stored as "
     "1.0, 1.0) were accepted with duplicate (person, time) cells. Correction: duplicates are also judged on the stored "
     "form (typed refusal d03.reshape.invalid_spec)", "CORRECTED_PENDING_FREEZE"),
    ("FA163-P4-1", "P4 (final audit; pre-existing in v1.6.2)", "D03 Date / time coding range",
     "a date and origin too far apart for nanosecond storage raised a raw OutOfBoundsDatetime. Correction: typed refusal",
     "CORRECTED_PENDING_FREEZE"),
    ("FA163-P4-2", "P4 (final audit; = REV1-P4-05)", "D03 Date / time encoding of text / object columns",
     "Python-loop encoding re-measured: 300k distinct ISO text 0.24 -> 2.2 s; datetime64 unchanged",
     "DISCLOSED (not changed)"),
]:
    FINDINGS.append((_rid, "REVIEW_FINDING", _sev, _area, _summary, FA + ("; " + FA_FIX if _status.startswith("CORR")
                     else ""), "INT-163-16", _status, "final independent audit of the v1.6.3 candidate (6d801adb)",
                     PENDING if _status.startswith("CORR") else "none"))
RATIFIED = {   # v1.6.2 decision -> the OWN-163-08.x row that ratifies it (with its conditions)
    **{k: "OWN-163-08.1" for k in ("INT-162-01", "INT-162-02", "INT-162-05")},
    **{k: "OWN-163-08.2" for k in ("INT-162-03", "INT-162-04")},
    **{k: "OWN-163-08.3" for k in ("INT-162-06", "INT-162-07")},
    "INT-162-08": "OWN-163-08.4", "INT-162-09": "OWN-163-08.5", "INT-162-10": "OWN-163-08.5",
}


def q(rows: list[list[str]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writerows(rows)
    return buf.getvalue()


def _csv(path: pathlib.Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _raw(path: pathlib.Path) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


ID_RE = r"(?:OWN|INT)-163-\d{2}(?:\.\d)?|OWN-TIME-\d{2}|PERF163-C\d"


def decision_rows() -> list[tuple[str, str]]:
    text = (HERE / "DECISIONS_v1.6.3.md").read_text(encoding="utf-8")
    return [m.groups() for m in re.finditer(r"^\| (" + ID_RE + r") \| (.*) \|$", text, re.M)]


def decisions() -> list[list[str]]:
    rows = _raw(V162 / "decision_register_v1.6.2.csv")
    head = rows[0]
    out = [head + ["v163_note"]]
    for did, body in decision_rows():
        if did.startswith("OWN-163"):
            kind, status = "OWNER_DECISION", "DECIDED"
        elif did.startswith("INT-163"):
            kind, status = "INTEGRATOR_DECISION", "PROPOSED_PENDING_OWNER_RATIFICATION"
        else:
            kind, status = "OWNER_QUESTION", "OPEN_PENDING_OWNER"
        out.append([did, DATE, kind, body.strip(), status, "docs/v1.6.3/DECISIONS_v1.6.3.md", VERSION, PENDING,
                    "NEW_V163"])
    for r in rows[1:]:
        note = "carried from v1.6.2 unchanged"
        if r[0] in RATIFIED:
            note += f"; ratified with conditions by {RATIFIED[r[0]]} (status column kept as recorded in v1.6.2)"
        out.append(r + [note])
    return out


def defects() -> list[list[str]]:
    rows = _raw(V162 / "defect_register_v1.6.2.csv")
    out = [rows[0] + ["register"]]
    own = {r[0] for r in FINDINGS}
    for r in rows[1:]:   # every v1.6.2 row first, unchanged; a row with a v1.6.3 row of the same id is marked
        out.append(r + ["carried from v1.6.2 unchanged" + ("; SUPERSEDED_BY_V163_ROW" if r[0] in own else "")])
    for row in FINDINGS + FREEZE_FINDINGS:   # v1.6.3 rows last: a reader keyed by id (e.g. the trace tool) takes it
        row = list(row)
        if FROZEN and row[7].startswith("CORRECTED_PENDING_FREEZE"):   # the correction is in the frozen build; its
            row[7] = row[7].replace("(clean Q1 + suite of record pending)", "(clean Q1 v162_kit 30 / 30 and suite of record: "
                                    "Run register Q1 / SUITE_OF_RECORD)")
            row[7] = ("CORRECTED_IN_FROZEN_BUILD " + FROZEN[:8] + row[7][len("CORRECTED_PENDING_FREEZE"):] +   # evidence
                      "; verification evidence in the Run register, acceptance pending the independent review")
        out.append(row + ["v1.6.3"])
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
                        "PENDING_OWNER: the owner runs the offline firewall test, the matched performance and the "
                        "real-Excel checks personally (docs/v1.6.3/OWNER_ATTENDED_STEPS_v1.6.3.md); not DEFERRED, never "
                        "PASS before", "PENDING_OWNER:G4"])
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
                        f"PENDING_OWNER:{key}", "the owner runs it personally from the owner bundle "
                        "(docs/v1.6.3/OWNER_ATTENDED_STEPS_v1.6.3.md)" + ("; optional" if key.endswith("_OPTIONAL") else "")])
        else:
            out.append([key, scope, "QUALIFICATION", PENDING, PENDING, PENDING, "NOT_RUN", g, f"PENDING:{key}",
                        "filled by the freeze from the frozen v1.6.3 candidate"])
    for r in _csv(V162 / "Run_Register_v1.6.2.csv"):
        if not r["kind"].startswith("QUALIFICATION") or r["status"] in ("NOT_RUN", "PENDING_OWNER"):
            continue
        out.append(["V162_" + r["run_key"], r["scope"], "HISTORY_V162 (v1.6.2 build dc386fb; not v1.6.3 evidence)",
                    r["tree_or_commit"], r["evidence_path"], r["raw_result"], r["status"], "-", "none",
                    "baseline result preserved; no pass transferred to v1.6.3 (OWN-162-03, OWN-163-09.6)"])
    return out


# ---- traceability -------------------------------------------------------------------------------------------------------
R = "tests/test_v163_records_reconciliation.py::"
REMAP: dict[str, tuple[str, str]] = {   # route_id -> (test_node_ids, v163_change)
    "X02.backlog_p4": ("; ".join(R + n for n in (
        "test_X02_backlog_p4_record_replay_v151_p4_dispositions",
        "test_X02_backlog_p4_red_control_detects_a_changed_disposition",
        "test_X02_backlog_p4_never_in_a_pass_numerator_and_route_carried")),
        "REMAP_V163: record-level regression evidence for the P4 backlog dispositions (OWN-163-09.1; replay of "
        "docs/v1.6.0/closeout/CARRY_FORWARD.md section B against docs/v1.5.1/defect_register_v1.5.1.csv, both pinned, "
        "with a red control); was NO_EVIDENCE_FOUND"),
}
A = "tests/test_v163_aud162.py::"
TA = "tests/test_v163_time_audit.py::"
K = "tests/test_v163_kit_cases.py::"
NEW_ROWS = [   # route_id, scope, planned_disposition, refusal_or_flag_id, nodes, change
    ("D03.v163.aud162_001_fixed_complete_dates", "CORE", "REFUSE_WITH_REASON (d03.reshape.invalid_spec)",
     "d03.reshape.invalid_spec",
     [A + "test_AUD162_001_now_text_twice_is_refused_not_two_visits",
      A + "test_AUD162_001_fixed_date_text_duplicate_counts_once",
      A + "test_AUD162_001_two_distinct_dates_and_text_dates_positive_control",
      A + "test_AUD162_001_clock_dependent_partial_or_invalid_origin_refused",
      A + "test_AUD162_001_fixed_origins_are_deterministic", A + "test_AUD162_001_002_invalid_values_refused_before_parsing",
      A + "test_AUD162_001_valid_forms_missing_masks_and_categorical",
      A + "test_AUD162_001_declared_offsets_honoured_and_naive_aware_never_mixed",
      TA + "test_TIME_01_excel_text_now_twice_today_and_time_only_refused_repeatably",
      TA + "test_TIME_05_now_today_time_only_partial_refused_across_clocks_and_timezones",
      TA + "test_TIME_14_inspector_dialog_repeated_refusal_then_valid_and_no_cancellation",
      K + "test_KIT163_X163_case_passes_on_this_tree", K + "test_KIT163_red_relative_and_partial_text_parsed"],
     "NEW_V163: AUD162-001 (OWN-163-02, INT-163-01 / -03 / -04); kit X163.date.relative_text_refused / origin_fixed / "
     "fixed_duplicate_control / excel_blank_control"),
    ("D03.v163.aud162_002_w2l_declared_date_schedule", "CORE", "REFUSE_WITH_REASON (d03.reshape.invalid_spec)",
     "d03.reshape.invalid_spec",
     [A + "test_AUD162_002_numeric_or_mixed_schedule_under_date_coding_refused",
      A + "test_AUD162_002_mixed_date_and_number_uncoded_is_typed_refusal",
      A + "test_AUD162_002_valid_iso_schedule_replays_identically",
      A + "test_AUD162_002_numeric_offsets_and_uncoded_labels_unchanged",
      A + "test_AUD162_002_round_trip_long_wide_long_with_dates",
      TA + "test_TIME_09_numeric_or_mixed_schedule_under_date_coding_refused_before_write",
      TA + "test_TIME_11_gui_scope_mixed_page_and_reshape_dialog_supply_no_date_coding",
      K + "test_KIT163_X163_case_passes_on_this_tree", K + "test_KIT163_red_wide_to_long_date_coding_recorded_only"],
     "NEW_V163: AUD162-002 (OWN-163-02, INT-163-02; exposure API only); kit X163.reshape.numeric_schedule_refused / "
     "iso_replay"),
    ("D03.v163.time_d1_one_time_two_labels", "CORE", "REFUSE_WITH_REASON (d03.reshape.invalid_spec)",
     "d03.reshape.invalid_spec", [TA + "test_TIME_10_two_labels_of_one_time_refused_not_relabelled"],
     "NEW_V163: TIME-D1 (INT-163-06)"),
    ("D03.v163.time_d2_schedule_storage", "CORE", "IMPLEMENT", "",
     [TA + "test_TIME_09_numpy_number_schedule_stays_numeric",
      TA + "test_TIME_13_reshaped_schedule_of_date_or_numpy_values_saves_and_reopens"],
     "NEW_V163: TIME-D2 (INT-163-07)"),
    ("D03.v163.int162_10_ar1_note", "CORE", "IMPLEMENT", "",
     [A + "test_INT_162_10_ar1_note_never_reports_storage_ticks",
      A + "test_INT_162_10_gui_time_selectors_exclude_date_columns",
      K + "test_KIT163_X163_case_passes_on_this_tree", K + "test_KIT163_red_ar1_note_from_storage_ticks"],
     "NEW_V163: INT-162-10 / OBS162-01 (INT-163-05, OWN-163-08.5); kit X163.preflight.ar1_date_note"),
]


def traceability() -> list[list[str]]:
    rows = _raw(V162 / "requirements_traceability_v1.6.2.csv")
    head, carried = rows[0], rows[1:]
    out = [head + ["v163_change"]]
    i_nodes = head.index("test_node_ids")
    for r in carried:
        row = list(r)
        change = "UNCHANGED (v1.6.2 row)"
        if r[0] in REMAP:
            row[i_nodes], change = REMAP[r[0]]
        out.append(row + [change])
    for rid, scope, disp, ref, nodes, change in NEW_ROWS:
        row = {"route_id": rid, "family_id": "D03", "scope": scope, "planned_disposition": disp,
               "refusal_or_flag_id": ref, "workstream": "v163", "pf_campaign": "PF106", "test_node_ids": "; ".join(nodes),
               "gate": "G1", "qualification_pending": PENDING, "v161_change": "-", "v162_change": "-"}
        out.append([row[c] for c in head] + [change])
    return out


# ---- qualification register (owner's 27 prior stage rows + new v1.6.3 stages) -------------------------------------
QDIR = HERE / "qualification"
Q27 = QDIR / "Qualification_27_owner.csv"   # byte copy of the handoff Qualification_27.csv (SHA-256 00e7f7e2...)
Q27_SHA256 = "00e7f7e2a2df89bb92357cff049d9c19e5121848202afd3a3ed47937c8eb0fb4"
BASELINE_COLS = 6                           # Prior session .. Prior owner status: never changed
Q_EXTRA = ["Register row", "Scope-specific approval (not a runtime pass)", "Original failure / test ids preserved",
           "Planned v1.6.3 counterpart", "Freeze note"]
F05 = ("3 recorded failures (v1.6.2 records: ERROR at setup, FREEZE162-05) kept with their test ids: "
       "tests/test_v162_kit_fq162.py::test_F162_runner_modules_stage_lists_and_refusals, "
       "::test_F162_runner_binding_layout_coverage_and_acceptance, "
       "::test_F162_final_manifest_written_after_binding_and_clean_preflight")
NEW_STAGES = [   # prior session, stage, scope, approval note, counterpart
    ("Q1", "v163_aud162/stage.json", "v1.6.3 source suite tests/test_v163_aud162.py (AUD162-001 / -002, INT-162-10)",
     "FQ163 Q1 v163_aud162/stage.json"),
    ("Q1", "v163_time/stage.json", "v1.6.3 time-handling audit tests/test_v163_time_audit.py (TIME-01 .. TIME-14, "
     "OWN-163-11)", "FQ163 Q1 v163_time/stage.json"),
    ("Q1", "v163_kit/stage.json", "v1.6.3 kit / runner / owner-bundle tests (test_v163_kit*, X163 red controls)",
     "FQ163 Q1 v163_kit/stage.json"),
    ("Q1", "v163_records/stage.json", "v1.6.3 records and reconciliation tests (test_v163_records*, OWN-163-09)",
     "FQ163 Q1 v163_records/stage.json"),
    ("Q1", "v163_other/stage.json", "any other tests/test_v163_*.py (expected empty)", "FQ163 Q1 v163_other/stage.json"),
    ("Q2", "q2_v163_aud162/stage.json", "AUD162 regression file under Q2 conditions", "FQ163 Q2 q2_v163_aud162/stage.json"),
    ("KIT", "X163 (SX-ACC-1.6.3-1, real display)", "kit case X163: 7 checks (AUD162-001 / -002, INT-162-10)",
     "KIT_REAL_DISPLAY run (Run register)"),
    ("TIME", "Time_Audit_Matrix TIME-01 .. TIME-14", "owner matrix on the frozen candidate "
     "(docs/v1.6.3/time_audit/Time_Audit_Matrix_v1.6.3.csv)", "TIME_AUDIT_CANDIDATE run (Run register)"),
    ("OWNER", "real Excel C1 .. C5", "owner real-Excel checks (EXCEL_CHECKLIST_v1.6.3.md)", "EXCEL_ATTENDED (owner-run)"),
]


QUAL_RESULTS = {
    'B01': ('Q1 matched_power/stage.json', 'REVIEW_REQUIRED {"FAIL": 1, "PASS": 12}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) matched_power/stage.json'),
    'B02': ('Q1 pf017/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 6, "PASS": 12, "REVIEW": 2}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) pf017/stage.json'),
    'B03': ('Q1 pf019/stage.json', 'REVIEW_REQUIRED (no counts)', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) pf019/stage.json'),
    'B04': ('Q1 suite_g1/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 6, "PASS": 1115}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) suite_g1/stage.json'),
    'B05': ('Q1 suite_g3/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 1, "PASS": 277}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) suite_g3/stage.json'),
    'B06': ('Q1 suite_g4/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 12, "PASS": 428}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) suite_g4/stage.json'),
    'B07': ('Q1 suite_g6/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 234, "PASS": 359}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) suite_g6/stage.json'),
    'B08': ('Q1 suite_g7/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 4, "PASS": 263}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) suite_g7/stage.json'),
    'B09': ('Q1 v150_carry/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 1, "PASS": 27}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v150_carry/stage.json'),
    'B10': ('Q1 v150_migui/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 1, "PASS": 23}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v150_migui/stage.json'),
    'B11': ('Q1 v150_other/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 3, "PASS": 64}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v150_other/stage.json'),
    'B12': ('Q1 v150_rcode/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 1, "PASS": 212}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v150_rcode/stage.json'),
    'B13': ('Q1 v151_other/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 3, "PASS": 807}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v151_other/stage.json'),
    'B14': ('Q1 v160_infra/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 4, "PASS": 76}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v160_infra/stage.json'),
    'B15': ('Q1 v160_infra2/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 4, "PASS": 21}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v160_infra2/stage.json'),
    'B16': ('Q1 v160_prefreeze/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 1, "PASS": 36}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v160_prefreeze/stage.json'),
    'B17': ('Q1 v161_pf019/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 1, "PASS": 20}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v161_pf019/stage.json'),
    'B18': ('Q1 v161_records/stage.json', 'REVIEW_REQUIRED {"PASS": 8}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v161_records/stage.json'),
    'B19': ('Q1 v162_kit/stage.json', 'PASS_WITHIN_SCOPE {"PASS": 30}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v162_kit/stage.json'),
    'B20': ('Q2 matched_power/stage.json', 'REVIEW_REQUIRED {"FAIL": 1, "PASS": 12}', 'PENDING_REVIEW', 'SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad) matched_power/stage.json'),
    'B21': ('Q2 path_long/stage.json', 'REVIEW_REQUIRED (no counts)', 'PENDING_REVIEW', 'SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad) path_long/stage.json'),
    'B22': ('Q2 pf017/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 6, "PASS": 12, "REVIEW": 2}', 'PENDING_REVIEW', 'SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad) pf017/stage.json'),
    'B23': ('Q2 pf019/stage.json', 'REVIEW_REQUIRED (no counts)', 'PENDING_REVIEW', 'SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad) pf019/stage.json'),
    'B24': ('Q2 q2_v160_adversarial/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 4, "PASS": 80}', 'PENDING_REVIEW', 'SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad) q2_v160_adversarial/stage.json'),
    'B25': ('Q2 suite_g1/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 6, "PASS": 1115}', 'PENDING_REVIEW', 'SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad) suite_g1/stage.json'),
    'B26': ('Q2 suite_g4/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 12, "PASS": 428}', 'PENDING_REVIEW', 'SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad) suite_g4/stage.json'),
    'B27': ('Q2 suite_g6/stage.json', 'REVIEW_REQUIRED {"NOT_RUN": 234, "PASS": 359}', 'PENDING_REVIEW', 'SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad) suite_g6/stage.json'),
    'N01': ('Q1 v163_aud162/stage.json', 'PASS_WITHIN_SCOPE {"PASS": 75}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v163_aud162/stage.json'),
    'N02': ('Q1 v163_time/stage.json', 'PASS_WITHIN_SCOPE {"PASS": 28}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v163_time/stage.json'),
    'N03': ('Q1 v163_kit/stage.json', 'PASS_WITHIN_SCOPE {"PASS": 35}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v163_kit/stage.json'),
    'N04': ('Q1 v163_records/stage.json', 'PASS_WITHIN_SCOPE {"PASS": 17}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v163_records/stage.json'),
    'N05': ('Q1 v163_other/stage.json', 'PASS_WITHIN_SCOPE {}', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v163_other/stage.json'),
    'N06': ('Q2 q2_v163_aud162/stage.json', 'PASS_WITHIN_SCOPE {"PASS": 75}', 'PENDING_REVIEW', 'SX_F163_Q2_20261223_165101_3f64f3f8.zip (518f2e099b1f463cb3d85293f6d7ec1eb63a5a14e3300f671b20ef070f86b2ad) q2_v163_aud162/stage.json'),
    'N07': ('KIT X163 (real display, full kit run)', 'PASS 509 / 509 (X163 7 / 7), 0 FAIL, 0 BLOCKED; N1 9 / 9 (-NativeDialogs)', 'PENDING_REVIEW', 'StatExplore_v1.6.3_Acceptance_Results_20261223_070259_221.zip (862aae460c5bb27d3ed37af91cd0875a2167023adbd352c8cd6d2479fd15085c)'),
    'N08': ('Q1 v163_time/stage.json (TIME-01 .. TIME-14) + suite of record v163_time', 'PASS_WITHIN_SCOPE {"PASS": 28}; suite of record RECONCILED', 'PENDING_REVIEW', 'SX_F163_Q1_20261223_150323_812f862a.zip (8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c) v163_time/stage.json'),
}   # register row -> (v1.6.3 stage, raw result, disposition, evidence path and hash): freeze of the frozen build


def _approval(stage: str) -> str:
    if stage.startswith("matched_power"):
        return ("OWN-163-04: numerical equivalence accepted for the ten audited power designs only (a scope approval, not "
                "a runtime pass; no tolerance change, no blanket equivalence); candidate outputs to be rechecked "
                "(POWER_RECHECK)")
    if stage.startswith("pf019"):
        return ("OWN-163-09.5: PF127 manifest and PF130 binding accepted as inventory only; PF118 / PF128 / PF129 evidence "
                "required, PF123 deferrals visible (qualification/RECONCILIATION_v1.6.3.md item 5)")
    if stage.startswith("v162_kit"):
        return "none: OWN-163-03 requires the FREEZE162-05 correction and a clean Q1 (no approval of the errors)"
    return "none"


def _failure(stage: str, counts: str) -> str:
    if stage.startswith("matched_power"):
        return "FAIL 1 = Q2-POWER-ENV, preserved as a raw environment failure (OWN-163-04)"
    if stage.startswith("v162_kit"):
        return F05
    if any(k in counts for k in ("FAIL", "NOT_RUN", "REVIEW")):
        return "prior non-PASS counts preserved as recorded (Prior counts)"
    return "none recorded"


def qualification_register() -> str:
    with Q27.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    head, base = rows[0], rows[1:]
    out = [head + Q_EXTRA]
    for i, r in enumerate(base, 1):
        sess, stage, counts = r[0], r[1], r[3]
        key = f"B{i:02d}"
        if FROZEN and key in QUAL_RESULTS:
            st, raw, disp, ev = QUAL_RESULTS[key]
            row = r[:BASELINE_COLS] + [st, raw, disp, ev, "PENDING"]
            note = f"v1.6.3 run of the frozen build {FROZEN[:8]}; raw outcome recorded, no v1.6.2 result transferred"
        else:
            row = r[:BASELINE_COLS] + ["", "NOT RUN", "PENDING_FREEZE", "", "PENDING"]
            note = "left for the freeze; no v1.6.2 result transferred (OWN-162-03, OWN-163-09.6)"
        out.append(row + [key, _approval(stage), _failure(stage, counts), f"FQ163 {sess} {stage}", note])
    for i, (sess, stage, scope, counterpart) in enumerate(NEW_STAGES, 1):
        owner = sess == "OWNER"
        key = f"N{i:02d}"
        if FROZEN and key in QUAL_RESULTS:
            st, raw, disp, ev = QUAL_RESULTS[key]
            vals = [st, raw, disp, ev, "PENDING"]
            note = f"v1.6.3 run of the frozen build {FROZEN[:8]}; raw outcome recorded"
        else:
            vals = ["", "NOT RUN", "PENDING_OWNER" if owner else "PENDING_FREEZE", "", "PENDING"]
            note = "owner-run on the final Windows portable (OWN-163-06)" if owner else "left for the freeze"
        out.append([sess, stage, "New", "None (new in v1.6.3)", scope, "NEW"] + vals + [key, "none", "none (new stage)",
                                                                                         counterpart, note])
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(out)      # the owner file's dialect: minimal quoting, CRLF, BOM
    return "\ufeff" + buf.getvalue()


# ---- the real-Excel checklist (one text in the manual plan, copied for the owner bundle) ---------------------------
BEGIN, END = "<!-- EXCEL_CHECKLIST_BEGIN -->", "<!-- EXCEL_CHECKLIST_END -->"


def excel_checklist() -> str:
    text = (HERE / f"manual_acceptance_v{VERSION}.md").read_text(encoding="utf-8")
    body = text.split(BEGIN, 1)[1].split(END, 1)[0].strip("\n")
    return (f"# StatExplore {VERSION} — real Excel checklist (owner-run, part C of the owner bundle)\n\n"
            f"Generated from `docs/v1.6.3/manual_acceptance_v1.6.3.md` by `docs/v1.6.3/make_registers.py`; do not edit "
            f"this copy.\n\n{body}\n")


FILES = {
    f"decision_register_v{VERSION}.csv": lambda: q(decisions()),
    f"defect_register_v{VERSION}.csv": lambda: q(defects()),
    f"Gate_Register_v{VERSION}.csv": lambda: q(gates()),
    f"Run_Register_v{VERSION}.csv": lambda: q(runs()),
    f"requirements_traceability_v{VERSION}.csv": lambda: q(traceability()),
    f"qualification/Qualification_Register_v{VERSION}.csv": qualification_register,
    f"EXCEL_CHECKLIST_v{VERSION}.md": excel_checklist,
}


def build() -> dict[str, str]:
    return {name: fn() for name, fn in FILES.items()}


def main(argv: list[str]) -> int:
    built = build()
    if "--check" in argv:
        bad = [n for n, t in built.items()
               if not (HERE / n).is_file() or (HERE / n).read_bytes() != t.encode("utf-8")]
        print("registers up to date" if not bad else "differ: " + ", ".join(bad))
        return 1 if bad else 0
    for n, t in built.items():
        (HERE / n).write_bytes(t.encode("utf-8"))
        print(f"wrote {n}: {t.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
