"""Builds the v1.6.1 registers from the repository records (never hand-edited), following docs/v1.6.0/make_registers.py
(quoted CSV, LF; qualification fields PENDING until a qualification run of the v1.6.1 frozen candidate is bound).
v1.6.1 is a corrective release of v1.6.0 (build 3b4309b): nothing of the v1.6.0 qualification is transferred to the
v1.6.1 candidate (INT-161-06); the v1.6.0 runs appear only as history / errata.

Usage:
    python docs/v1.6.1/make_registers.py [--check]

Outputs (docs/v1.6.1/):
- decision_register_v1.6.1.csv            OWN-161-* / INT-161-* of DECISIONS_v1.6.1.md + every v1.6.0 decision carried
                                          (status: OWN-160-01..25 re-confirmed by OWN-161-02; INT-160-* still proposed)
- defect_register_v1.6.1.csv              AUD160-001..003 (P2, OWN-161-03), review R1 findings F1..F6 with their
                                          dispositions, the record errata of the traceability investigation
                                          (docs/v1.6.1/WS_TRACE_NOTES.md), and every v1.6.0 row carried (kind kept)
- Gate_Register_v1.6.1.csv                G0 - G6 for the v1.6.1 candidate (all NOT_RUN; G4 PENDING_OWNER, never PASS
                                          before the owner's attended runs) + the matrix boundary route G08 (no gate)
- Run_Register_v1.6.1.csv                 developer-side runs of v1.6.1 (never qualification) + every v1.6.1
                                          qualification run (PENDING) + the v1.6.0 Q1 attempts 1 / 2 / 3 as errata
- requirements_traceability_v1.6.1.csv    the 703 released rows (docs/v1.6.0/requirements_traceability_v1.6.0.csv)
                                          carried, candidate tests applied only where they genuinely cover the route
                                          (INT-161-04, column v161_change), + the AUD160 / R1 regression rows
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
V160 = ROOT / "docs" / "v1.6.0"
VERSION = "1.6.1"
PENDING = "PENDING"
BASE = "3b4309b47641b6deb65977f7d58f5e85f158ab63"   # v1.6.0 build (published); v1.6.1 corrects it
GATES = {   # protocol 11 gates for the v1.6.1 corrective candidate (scope = the binding plan; status from RESULTS only)
    "G0": "identity: v1.6.0 baseline 3b4309b / ancestry and the exact frozen v1.6.1 candidate (portable, exe, source, "
          "kit, ATA, runtime, PF v0.19.0 when bound, roster, runner manifests; build metadata 1.6.1, candidate null, clean)",
    "G1": "science: AUD160-001..003 and R1 corrections (regression tests, kit X161), route registry dispositions, native "
          "R and independent oracles, refusals (source suite v1.6 / v1.6.1 stages, PF v0.19.0, route crosswalk)",
    "G2": "integration: acceptance kit SX-ACC-1.6.1-1 on the real display (495 / 12, N1, X161) and ATA adapter 0.11.1 / "
          "ATA-CONTRACT-1.10.0 (frozen + killed pilots, configured suite)",
    "G3": "regression: entire source suite of record on the frozen roster (runner F161, JUnit reconciled, declared skips "
          "only) + traceability reconciliation of the 703 + new rows on that suite of record",
    "G4": "owner-attended: matched performance (four-version comparison PERF-REV-1 / PERF-REV-2 with the v1.6.1 candidate, "
          "tools/perf_protocol_v161_rev1.json) and actual offline firewall-block qualification (OWN-160-02) - run by "
          "the owner personally; PENDING_OWNER until then, never PASS before",
    "G5": "Q1 / Q2 on the same frozen build + fresh-context review (developer side; not independent certification)",
    "G6": "acceptance: no open P0-P2, no unapproved P3, dispositions, identifier gate on every asset, owner authorization "
          "(private candidate; no publication by the workstreams)",
}
QUAL_RUNS = [   # (run_key, scope, gate)
    ("G0_IDENTITY", "frozen v1.6.1 candidate identity manifest + binding (hashes, provenance, inventory)", "G0"),
    ("ATA_PILOTS", "ATA source / frozen / killed pilots (adapter 0.11.1)", "G2"),
    ("SUITE_OF_RECORD", "source suite of record (clean extract, frozen roster F161, ATA env)", "G3"),
    ("TRACE_V161_SOR", "traceability reconciliation on the v1.6.1 suite of record (tools/trace161)", "G3"),
    ("KIT_REAL_DISPLAY", "acceptance kit SX-ACC-1.6.1-1, real display", "G2"),
    ("ATA_CONFIGURED", "configured ATA (adapter 0.11.1)", "G2"),
    ("PERF_MATCHED", "matched performance v1.4.0 / v1.5.0 / v1.5.1 / v1.6.1, 2 + 20 per block (PERF161-REV-1)", "G4"),
    ("PERF_NEW_CALIBRATION", "new-workload calibration (PERF161-REV-1, as PERF-REV-2)", "G4"),
    ("PERF_NEW_TIMING", "new-workload timing (PERF161-REV-1, as PERF-REV-2)", "G4"),
    ("PERF_V160_BASELINE_OPTIONAL", "optional separate v1.6.0 baseline block (owner's choice; reported separately, never "
                                    "transferred)", "G4"),
    ("OFFLINE_REHEARSAL", "offline rehearsal A1 on an already-released portable (not candidate evidence)", "G4"),
    ("OFFLINE", "firewall-block offline run of the v1.6.1 candidate (OWN-160-02)", "G4"),
    ("Q1", "Q1 round (runner F161, operator agent)", "G5"),
    ("Q2", "Q2 round (runner F161, operator agent)", "G5"),
    ("PF019_BIND", "PF v0.19.0 bound into the runner (PF130 = this candidate's gate evidence)", "G1"),
    ("PF130_PF0191", "PF130 bound from this candidate's gate evidence + PF v0.19.1 append build", "G1"),
    ("IDENTIFIER_GATE", "identifier / privacy gate over the staged assets", "G6"),
]
OWNER_RUNS = {"PERF_MATCHED", "PERF_NEW_CALIBRATION", "PERF_NEW_TIMING", "PERF_V160_BASELINE_OPTIONAL", "OFFLINE_REHEARSAL",
              "OFFLINE"}
FROZEN = "e23cff25a7e8afa05b87ae0aad8d3f8ae00e6e69"   # frozen candidate (attempt 3; WS_FREEZE_NOTES.md section 11)
PORTABLE = "6a86f9a05f3ab59912f741eb78b85fbd4aedbc52682c73d50dd4d17f5c9b0b42"
RUN_RESULTS: dict[str, tuple[str, str, str, str, str]] = {   # key -> (commit, evidence, raw_result, status, note)
    "G0_IDENTITY": (FROZEN, "E:/sx_v161_work/freeze/candidate_SHA256SUMS.txt; E:/sx161fq/BINDING_F161.json",
                    "portable 6a86f9a0..., exe 0a527870..., source 9ead5e0e..., kit 48b6e43a..., ATA kit 59c21b77...; "
                    "_build.json 1.6.1 / candidate null / clean / commit e23cff25; src_digest c540f319...; runtime inventory "
                    "= INVENTORY_PIN_160 f1d7f1a1... (8882 files, 159 packages); portable vs v1.6.0: 5 files differ (exe, "
                    "base_library.zip, _build.json / .txt, README.md); --selftest --full OK", "PASS",
                    "the runner's identity_g0 stage re-checks in Q1"),
    "ATA_PILOTS": (FROZEN, "E:/sx_v161_work/freeze/ata/pilots (source 5b07822b, frozen 4baa32b9, killed ffc61fad)",
                   "source and frozen: 49 CONTRACT_PASS + 2 REFUSAL_PASS, 32 A3 GUI_PASS, runtime 8882 verified; killed "
                   "(--timeout 3): 29 CONTRACT_PASS + genuine FAIL / BLOCKED (timing-dependent; evidence for the configured "
                   "suite)", "PASS", "adapter 0.11.1, controller digest 50897e9d..."),
    "SUITE_OF_RECORD": (FROZEN, "E:/sx_v161_work/freeze/sor/run (reconciliation.json 6e0ba724...)",
                        "RECONCILED: 10071 roster nodes in 47 stages, 9806 PASS, 0 FAIL / ERROR / NOT_RUN, 265 declared skips "
                        "(1 declaration unused: the private-runner derivative test ran); a first launch on this build was "
                        "interrupted by host memory exhaustion (MemoryError in suite_g4, the run then died in suite_g5; kept "
                        "in sor/interrupted1) and the identical generated suite was relaunched in full", "PASS",
                        "clean source extract of e23cff2, frozen roster F161"),
    "TRACE_V161_SOR": (FROZEN, "docs/v1.6.1/qualification/trace_v161/ (annotations route_annotations_v161.csv)",
                       "708 rows: 595 ALL_PASS, 101 REFUSAL_VERIFIED, 8 GATE_EVIDENCE_ONLY, 3 PARTIAL (declared skips), 1 "
                       "NO_TEST_EVIDENCE (X02.backlog_p4); 0 node FAIL / not in the suite of record", "REVIEW_REQUIRED",
                       "family-level mapping; mapping is not acceptance"),
    "KIT_REAL_DISPLAY": (FROZEN, "E:/sx_v161_work/freeze/kitx/StatExplore-1.6.1-Acceptance-Kit/results "
                         "(StatExplore_v1.6.1_Acceptance_Results_20261217_234945_603.zip 1114c9e6...)",
                         "SX-ACC-1.6.1-1 real display: 495 / 495 PASS (X161 12 / 12), 0 FAIL, 0 BLOCKED, 16 native dialog "
                         "interactions, 0 Qt widget dialogs; standalone N1 9 / 9", "PASS", "automated real display"),
    "ATA_CONFIGURED": (FROZEN, "E:/sx_v161_work/freeze/ata/out_q (recon.json, adapter_configured.xml, py313_unittest.txt)",
                       "ACCOUNTED (QUALIFICATION RUN): 455 testcases passed + 15 subtests, ATA_REQUIRE_FROZEN=1, CPython 3.11 + "
                       "3.13, incl. the adapter 0.11.0 legacy replay", "PASS", ">= the accounted v1.6.0 configured run (447)"),
    "PF019_BIND": (FROZEN, "E:/sx161fq/BINDING_F161.json inputs.pf019",
                   "PF v0.19.0 re-cut 269f2d37... bound (hashes --pf019); PF v0.18.0 606117b2... bound as the parent", "PASS",
                   "the withdrawn first cut 3b521b36... is never bound"),
    "Q1": (FROZEN, "E:/sx161fq/Results/SX_F161_Q1_20261218_042349_c00f8818.zip (7aa5be81...)",
           "FQ161 Q1: 68 stages, 50 PASS_WITHIN_SCOPE, 18 REVIEW_REQUIRED (owner-review stages), 0 FAIL / BLOCKED; evidence "
           "pinned (evidence.q1_*)", "REVIEW_REQUIRED", "perf.* left open for the owner session"),
    "Q2": (FROZEN, "E:/sx161fq/Results/SX_F161_Q2_20261218_060853_f93d4b26.zip (d7889af2...)",
           "FQ161 Q2: 41 stages, 33 PASS_WITHIN_SCOPE, 8 REVIEW_REQUIRED, 0 FAIL / BLOCKED", "REVIEW_REQUIRED",
           "independent second round"),
    "PF130_PF0191": (FROZEN, "tests/fixtures/v161/PF130_candidate/bound_v1.6.1-e23cff2; E:/sx_v161_work/freeze/pf0191",
                     "PF130 bound (ata / sor / kit / runner EVIDENCE_PRESENT; timing / offline ABSENT); PF v0.19.1 private "
                     "a0b17d28..., public-1 c6ed26c9...; test_v161_pf0191 rebuild reproduces the pin", "PASS",
                     "timing and offline stay owner-run (G4)"),
    "IDENTIFIER_GATE": (FROZEN, "E:/sx_v161_work/publish161/assets (SHA256SUMS.txt); host_gate_assets.json",
                       "8 assets; identifier gate PASS (0 hits); host gate first run FAIL (57 HOSTNAME_ATTR rows, all reviewed "
                       "non-identifying: REDACTED-COMPUTER placeholder in v1.3.4 / v1.3.5 junit, the independent auditors' "
                       "container IDs 78f74e95f889 / 71748e6f9e4f in inherited runner components, regex / placeholder text in "
                       "sanitiser code and audit prose); declared in tools/v161_privacy/allow_assets_v161.txt (FREEZE161-04); "
                       "rerun PASS (0 unexpected, 20 allowed, 0 unused); pushable history 3b4309b..v161/freeze2 PASS",
                       "PASS", "raw FAIL kept: E:/sx_v161_work/freeze/publish161_rest1"),
}
GATE_RESULTS: dict[str, tuple[str, str, str, str, str]] = {}
DEV_RUNS = [   # developer-side runs of v1.6.1 (never qualification evidence): key, scope, tree, evidence, result, note
    ("DEV_AUD160_REDGREEN", "AUD160 regression tests: red on the v1.6.0 source, green on the fix", "4b611b8",
     "E:/sx_v161_work/redgreen (red_tests_v160src.txt, red_reproduce*.txt, green_reproduce*.txt)",
     "red: 23 failed on the v1.6.0 source; green: 41 passed", "tasks/todo.md v1.6.1 plan"),
    ("DEV_R1_REVIEW", "fresh-context review R1 of 4b611b8 (probes, differential run, performance)", "4b611b8",
     "E:/sx_v161_work/review/R1_fix_review.md (+ probes)", "GO-with-fixes: F1 P2, F2 / F3 P3, F4..F6 P4",
     "fixes in 5796482; R1-F1 red evidence E:/sx_v161_work/redgreen/red_R1_tests_v160src.txt"),
    ("DEV_TRACE_BASELINE", "traceability reconciliation on the v1.6.0 suite of record", "67b3a6c",
     "docs/v1.6.1/qualification/trace_baseline_v160 (run.json)",
     "703 rows: 587 ALL_PASS, 101 REFUSAL_VERIFIED, 8 GATE_EVIDENCE_ONLY, 5 NO_TEST_EVIDENCE, 2 PARTIAL",
     "docs/v1.6.1/WS_TRACE_NOTES.md; baseline of the v1.6.0 build, not v1.6.1 evidence"),
    ("DEV_KIT_X161_REDGREEN", "kit case X161 from source: red on the v1.6.0 source, green on this tree", "v161/freeze",
     "E:/sx_v161_work/freeze/redgreen (x161_red_v160src.txt, x161_green_src.txt)",
     "red: 12 / 12 FAIL on the v1.6.0 source; green: 12 / 12 PASS, contract.verify satisfied",
     "docs/v1.6.1/WS_FREEZE_NOTES.md"),
    ("DEV_FREEZE_PHASE_A_TESTS", "kit / runner / ATA / records tests of the freeze workstream (phase A)", "v161/freeze",
     "E:/sx_v161_work/freeze (logs listed in WS_FREEZE_NOTES.md)", "see docs/v1.6.1/WS_FREEZE_NOTES.md",
     "docs/v1.6.1/WS_FREEZE_NOTES.md"),
]
W = "E:/sx_v161_work/freeze/"
V161_HISTORY = [   # superseded v1.6.1 freeze attempts (kept as evidence under a superseded label; never candidate evidence)
    ("FREEZE_ATTEMPT1_B3598F1", "v1.6.1 freeze attempt 1 (build b3598f1): suite of record", "b3598f1 (superseded)",
     W + "superseded_attempt1_b3598f1/sor/run (reconciliation.json 9b2d6196...)",
     "NOT_RECONCILED: 9790 PASS, 1 FAIL (FREEZE161-01, test environment), 265 declared skips", "FAIL",
     "test fixed; rebuilt"),
    ("FREEZE_ATTEMPT2_33D9509", "v1.6.1 freeze attempt 2 (build 33d9509): full chain", "33d9509 (superseded)",
     W + "superseded_attempt2_33d9509/ (sor, ata, kitx, qual, publish161, pf130 binding)",
     "SoR RECONCILED 9791 PASS / 265 declared skips; kit 495 / 495; configured ATA 455 + 15; Q1 51 PASS_WITHIN_SCOPE / 17 "
     "REVIEW_REQUIRED; Q2 33 / 8; staging scan found the host name in the PF128 fixture JUnit (FREEZE161-02)", "SUPERSEDED",
     "superseded by the privacy fix (pf history rewrite, PF v0.19.0 re-cut) and the G5 fixes a1a0182; no pass transferred"),
]
V160_HISTORY = [   # v1.6.0 Q1 attempts (erratum: the v1.6.0 Run register listed only the Q1 of record)
    ("V160_Q1_ATTEMPT_1", "v1.6.0 Q1 attempt 1 (runner F160)", BASE,
     "E:/sx160fq/Results/SX_F160_Q1_20261216_014647_8c77c654.zip (6489b4ce...); session E:/sx160fq/Q1_blocked_1",
     "BLOCKED at start: 'Runner file changed: Run_Combined_Qualification.bat' (runner defect 9); no stage ran",
     "BLOCKED", "fix 86168db applied to the bound runner (OWN-160-22); whole Q1 rerun"),
    ("V160_Q1_ATTEMPT_2", "v1.6.0 Q1 attempt 2 (runner F160)", BASE,
     "session E:/sx160fq/Q1_blocked_2_longpath (no results ZIP was produced)",
     "frozen_acceptance BLOCKED_OR_INTERRUPTED: kit 481 / 483, 2 checks refused with PathTooLongError (runner path "
     "depth); matched_power REVIEW (Q2-POWER-ENV), 6 stages PASS_WITHIN_SCOPE before it", "BLOCKED",
     "runner moved unchanged to a short root (E:/sx160fq); whole Q1 rerun"),
    ("V160_Q1_ATTEMPT_3", "v1.6.0 Q1 attempt 3 (runner F160)", BASE,
     "E:/sx160fq/Results/SX_F160_Q1_20261216_053010_80b0b202.zip (2629bf62...)",
     "62 stages: 2 BLOCKED_OR_INTERRUPTED (v160_other empty stage, pf018 KeyError: runner defect 10)", "BLOCKED",
     "the 2 stages retried with --retry-blocked in the same session -> v1.6.0 Q1 of record 053307 (20ebb6c6...)"),
]
AUDIT = [   # (id, area, summary, fix, evidence)
    ("AUD160-001", "D03 longitudinal inspector (analysis/structure_checks.py inspect)",
     "incomplete person keys were counted as persons; duplicate and missing times inflated the row-based repeated "
     "eligibility and produced zero gaps (audit example: 4 persons / 4 eligible / gap 0-1 instead of 3 / 1 / 1-1)",
     "4b611b8 + 5796482: persons = complete keys; distinct observed visits and eligibility per outcome; gaps over distinct "
     "valid times; conflicting duplicate cells counted once and reported (OWN-161-04); incomplete-key / missing-time / "
     "filtered rows reported; row-count metric kept and labelled 'Row count, not visits'; missing visits counted over "
     "complete-key rows with a valid time",
     "tests/test_v161_aud160.py (AUD160_001_*, randomized brute-force grid); kit X161.inspect.*; E:/sx_v161_work/redgreen"),
    ("AUD160-002", "D03 longitudinal inspector (declared nesting)",
     "a declared nesting was ignored unless local ids were observed to be reused (key pid instead of site + pid)",
     "4b611b8: a declared nesting defines the key (new key kind nested_declared), the same key as long -> wide",
     "tests/test_v161_aud160.py (AUD160_002_*); kit X161.inspect.aud002_nested_declared"),
    ("AUD160-003", "D03 time coding (core/structure.py TimeCoding.encode, wide_to_long)",
     "+/-infinity accepted as a time; non-numeric non-missing occasion-index values silently became missing ([0, inf] -> "
     "[1, 2])", "4b611b8 + 5796482: non-finite / non-numeric non-missing times refused with d03.reshape.invalid_spec "
     "(numeric and occasion-index coding, inspector, long -> wide, wide -> long declared times), the detail names the "
     "column, the count and an example; missing stays missing",
     "tests/test_v161_aud160.py (AUD160_003_*); kit X161.time.*"),
]
REVIEW = [   # review R1 (E:/sx_v161_work/review/R1_fix_review.md): id, severity, summary, disposition, status
    ("R1-F1", "P2", "ordered-visit coding crashed on an imported text visit column (pandas string dtype: TypeError "
     "unhashable type 'list') and refused pd.NA as an unknown visit; pre-existing since v1.6.0, inside the AUD160-003 "
     "scope", "FIXED 5796482 (plain-list keys, pd.NA kept missing); tests test_R1_F1_*; kit X161.visit.text_ordered; "
     "red on the v1.6.0 source (E:/sx_v161_work/redgreen/red_R1_tests_v160src.txt)", "FIXED_PENDING_QUALIFICATION"),
    ("R1-F2", "P3", "rows reported as excluded (incomplete key) still shifted occasion-index ranks and the equidistance "
     "refusal", "FIXED 5796482 (all rows validated, ranks over included rows); test_R1_F2_*; kit X161.time.valid_controls",
     "FIXED_PENDING_QUALIFICATION"),
    ("R1-F3", "P3", "with undeclared local-id reuse the new conflict / eligibility lines read as data defects (artefacts of "
     "an ambiguous key)", "FIXED 5796482 (lines suppressed with the reason; d03.keys.ambiguous_nesting note kept); "
     "test_R1_F3_*; kit X161.inspect.ambiguous_key", "FIXED_PENDING_QUALIFICATION"),
    ("R1-F4", "P4", "refusal wording without column / count / example; 'filter' also covered holdout rows; stale key_kind "
     "comment; undocumented narrower meaning of missing_visits", "FIXED 5796482 (detail names column, count, example; "
     "'filter / holdout'; comment) + DISCLOSED (missing-visits meaning in the release notes)", "CLOSED"),
    ("R1-F5", "P4", "inspector ~20-25 % slower on 200k clean rows; duplicate-cell loop O(dups x rows) (pre-existing)",
     "FIXED 5796482 (duplicate loop over duplicate rows only) + DISCLOSED (clean-data overhead; re-measured on this tree, "
     "docs/v1.6.1/WS_FREEZE_NOTES.md; the owner's matched performance is the qualification measurement)", "CLOSED"),
    ("R1-F6", "P4", "test adequacy: oracle mirrors the implementation's definitions; no coverage of ties / duplicate cells "
     "/ conflicting persons / ordered visits / filter / holdout in the oracle", "PARTLY FIXED: F1 / F2 tests added; the kit "
     "X161 oracle also checks ties, duplicate cells, conflicting persons, singletons; holdout / ordered-visit oracle "
     "coverage not added (accepted residual)", "CLOSED"),
]
FREEZE = [   # freeze findings: id, severity, area, summary, evidence, status
    ("FREEZE161-01", "P4 (test environment; no product impact)", "tests (PF v0.19.0)",
     "test_PF019_verifier_R_step_pinned_libs_and_failure resolved R libraries only from the developer checkout; FAILED in "
     "the clean extract of the suite of record (attempt 1)", W + "superseded_attempt1_b3598f1/sor/run/logs/v161_pf019.log",
     "FIXED (test uses the environment's declared application libraries)"),
    ("FREEZE161-02", "P2 proposed (privacy)", "Permanent Fixtures PF128 / source history",
     "the PF128 fixture native_results/junit.xml carried the developer machine's host name (pytest hostname attribute) and "
     "the local UTC offset; it reached the source ZIP and PF v0.19.0 public-1 of attempt 2",
     "docs/v1.6.1/WS_FREEZE_NOTES.md section 10; docs/v1.6.1/WS_PF_NOTES.md section 3.1",
     "FIXED: unpushed pf history rewritten (v161/pf2; the old local branches stay local-only, never pushed), PF v0.19.0 "
     "re-cut (withdrawn first cut 3b521b36... / 38c11d34...), extended host gate (tools/v161_privacy/host_gate.py) in the "
     "PF builds and the release scan incl. git history, full re-freeze"),
    ("FREEZE161-03", "P4 (tooling)", "tools/v160_closeout/privacy_derivative.py",
     "derive crashed on the F161 runner's manifest chain (intermediate hash in a re-issued line)",
     "tests/test_v161_records_privacy_derivative.py", "FIXED"),
    ("FREEZE161-04", "P4 (gate tuning)", "tools/v161_privacy/host_gate.py on the attempt-3 assets",
     "first asset scan FAIL: 57 HOSTNAME_ATTR rows, every value reviewed as non-identifying (REDACTED-COMPUTER placeholder in "
     "v1.3.4 / v1.3.5 junit; independent auditors' container IDs 78f74e95f889 / 71748e6f9e4f in inherited runner components; "
     "regex / placeholder text in sanitiser code and audit prose); no real identifier",
     "tools/v161_privacy/allow_assets_v161.txt; WS_FREEZE_NOTES.md section 11",
     "DISPOSED: exact values declared (HOSTNAME_VALUE lines; unused declarations fail) + member globs; rerun PASS"),
]
G5 = [   # G5 fresh-context review of 33d9509: id, severity, summary, disposition, status
    ("G5-01", "P4", "wide_to_long declared-time guard checked only floats (None / pd.NA / NaT / Decimal infinity passed)",
     "fixed a1a0182 + regression tests", "FIXED_PENDING_QUALIFICATION"),
    ("G5-02", "P4", "non-unique DataFrame index gave false ties / conflicts (regression against v1.6.0, API only)",
     "fixed a1a0182 (positional labels); the oracle grid also runs with a non-unique index", "FIXED_PENDING_QUALIFICATION"),
    ("G5-03", "P4 (pre-existing)", "with values=[] identical duplicate rows were reported as ties", "fixed a1a0182",
     "FIXED_PENDING_QUALIFICATION"),
    ("G5-04", "P4 (pre-existing)", "irregular-gap test uses exact float equality ([0.1, 0.2, 0.3] reported irregular)",
     "not changed: v1.6.0 behaviour preserved; disclosed in the release notes", "DISCLOSED"),
    ("G5-05", "P4 (pre-existing)", "an object time holding an integer > 1e308 raised an untyped OverflowError",
     "fixed a1a0182 (typed refusal d03.reshape.invalid_spec)", "FIXED_PENDING_QUALIFICATION"),
    ("G5-06", "P3", "owner-attended perf commands used a placeholder python path (not exact)",
     "OWNER_ATTENDED_STEPS uses %USERPROFILE%-relative exact commands and records the B0 interpreter", "FIXED"),
    ("G5-07", "P4", "release-notes header stale; G6 row identifier-gate wording contradicted the Run register",
     "rewritten from the bound evidence", "FIXED"),
    ("G5-08", "P4", "trace gaps quoted the v1.6.0 G4 deferral and the PF v0.18.0 PF130 gap",
     "v1.6.1 annotations tools/trace161/route_annotations_v161.csv", "FIXED"),
    ("G5-09", "P4 (plausible)", "oracle restates the definitions; grid covers numeric coding / float times / object ids only",
     "accepted residual (R1-F6); scope noted; grid now includes a non-unique index", "ACCEPTED_RESIDUAL"),
]
ERRATA = [   # record errata of the traceability investigation (docs/v1.6.1/WS_TRACE_NOTES.md item 6 and section 1.3)
    ("ERR161-01", "traceability matrix", "I04.refuse.reiter_domain: refusal_or_flag_id is free text, not a typed id; the "
     "reason reiter_domain is live in mi/pooling.py but has no capability-register row",
     "v1.6.1 capability register: row 'reason:reiter_domain' (live reason key, mi/pooling.py); the matrix text is kept "
     "verbatim (released record); a typed id needs an application change (not in this corrective scope)", "-"),
    ("ERR161-02", "capability register", "v02.validation.clmm.uncalibrated / .mmrm.uncalibrated texts say 'did not pass "
     "its predeclared calibration'; CLMM / MMRM passed for the new-cluster target and the ids refuse only forecast / "
     "crossed targets (WS_AMD_NOTES)", "v1.6.1 capability register: v161_note states the scope; the live refusal text is "
     "application text and stays unchanged in v1.6.1 (proposed wording fix reported for a later release)", "-"),
    ("ERR161-03", "Gate register", "matrix gate route G08.gate (roadmap / platform boundary v1.8) has no Gate register row",
     "v1.6.1 Gate register: informational row G08 (SCOPE_ONLY, no gate); no decision id for the v1.8 boundary found "
     "(owner question)", "-"),
    ("ERR161-04", "Gate register", "the committed v1.6.0 Gate register still says G6 READY / PENDING:G6 although v1.6.0 "
     "was published", "v1.6.0 records are historical and not rewritten; stated here and in the v1.6.1 release notes",
     "OWN-160-01"),
    ("ERR161-05", "Run register", "the v1.6.0 Run register lists only the Q1 of record; Q1 attempts 1 (blocked, runner "
     "defect 9) and 2 (blocked, path length) are missing; attempt 3 appears only as '2 BLOCKED stages of Q1 053010'",
     "v1.6.1 Run register: V160_Q1_ATTEMPT_1 / _2 / _3 rows (history, not v1.6.1 evidence)", "OWN-160-22"),
    ("ERR161-06", "traceability matrix", "family-level, name-generated mapping: only 262 / 703 rows have a node named after "
     "the route; X02 / X03 had no mapped evidence (generator rule)", "v1.6.1 matrix: candidate tests applied where they "
     "genuinely cover the route (INT-161-04); X02.backlog_p4 stays NOT FOUND; route-specific mapping of the other rows is "
     "an owner question", "INT-161-04"),
    ("ERR161-07", "test hygiene", "test_P05_efa_recovery_replay_vs_native starts its own RWorker and the qapp fixture of "
     "test_v160_infra2_x01_export.py imports PySide6 without importorskip: in an environment without R / PySide6 they "
     "fail / error instead of skipping (auditor logs)", "not changed (existing tests are not edited); environment-only, "
     "the nodes pass in every suite of record with R and PySide6; a guard would be a separately reviewed change", "-"),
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
    text = (HERE / "DECISIONS_v1.6.1.md").read_text(encoding="utf-8")
    return [m.groups() for m in re.finditer(r"^\| ((?:OWN|INT)-161-\d{2}) \| (.*) \|$", text, re.M)]


def decisions() -> list[list[str]]:
    out = [["decision_id", "date", "kind", "decision", "status", "evidence", "release", "qualification_pending"]]
    for did, body in decision_rows():
        own = did.startswith("OWN")
        out.append([did, "2026-12-17", "OWNER_DECISION" if own else "INTEGRATOR_DECISION", body.strip(),
                    "DECIDED" if own else "PROPOSED_PENDING_OWNER_RATIFICATION", "docs/v1.6.1/DECISIONS_v1.6.1.md",
                    VERSION, PENDING])
    for r in _csv(V160 / "decision_register_v1.6.0.csv"):
        did = r["decision_id"]
        reconfirmed = re.fullmatch(r"OWN-160-(\d{2})", did) and 1 <= int(did[-2:]) <= 25
        status = ("DECIDED; RE-CONFIRMED (OWN-161-02)" if reconfirmed
                  else r["status"] + ("; not part of the OWN-161-02 re-confirmation" if did.startswith("INT-") else ""))
        out.append([did, r["date"], r["kind"], r["decision"], status, r["evidence"], "1.6.0 (carried)", "none"])
    return out


def defects() -> list[list[str]]:
    out = [["id", "kind", "severity", "area", "summary", "evidence", "decision_ids", "status", "origin",
            "qualification_pending"]]
    for aid, area, summary, fix, ev in AUDIT:
        out.append([aid, "AUDIT_FINDING", "P2 (owner-ratified)", area, f"{summary}. Fix: {fix}", ev,
                    "OWN-161-03" + ("; OWN-161-04" if aid == "AUD160-001" else ""), "FIXED_PENDING_QUALIFICATION",
                    "independent post-release audit of v1.6.0 (3b4309b)", PENDING])
    for rid, sev, summary, disp, status in REVIEW:
        out.append([rid, "REVIEW_FINDING", f"{sev} (review R1; owner ratification requested)" if sev == "P2" else sev,
                    "D03 inspector / time coding", summary, "E:/sx_v161_work/review/R1_fix_review.md; " + disp,
                    "INT-161-03", status, "pre-existing since v1.6.0" if rid == "R1-F1" else "fix review of 4b611b8",
                    PENDING if status.startswith("FIXED_PENDING") else "none"])
    for fid, sev, area, summary, ev, status in FREEZE:
        out.append([fid, "FREEZE_FINDING", sev, area, summary, ev, "-", status, "freeze", "none"])
    for gid, sev, summary, disp, status in G5:
        out.append([gid, "REVIEW_FINDING", sev, "D03 inspector / time coding / records", summary,
                    "docs/v1.6.1/qualification/G5_REVIEW.md; " + disp, "-", status, "G5 fresh-context review of 33d9509",
                    "none"])
    for eid, area, summary, disp, dec in ERRATA:
        out.append([eid, "RECORD_ERRATUM", "-", area, summary, "docs/v1.6.1/WS_TRACE_NOTES.md; " + disp, dec,
                    "RECORDED", "traceability reconciliation (workstream trace)", "none"])
    out.append(["SX161-KL-PF019", "KNOWN_LIMITATION", "-", "Permanent Fixtures v0.19.0",
                "PF v0.19.0 (OWN-161-01 practical fill, append-only over v0.18.0): PF121 / PF128 campaign folders added; "
                "PF130 PENDING_CANDIDATE until bound from this candidate's gate evidence (bind_pf130.py -> PF v0.19.1); "
                "reference re-runs 31 REFERENCE_PASS, 1 REFERENCE_PASS_WITH_DEFERRALS (PF123), 6 NO_REFERENCE_SCRIPT; the "
                "remaining gaps B1-B16 await owner decisions; a reference re-run is not an application PASS",
                "docs/v1.6.1/WS_PF_NOTES.md; docs/v1.6.1/PF019_ALTERNATIVE_EVIDENCE_REQUEST.md", "OWN-161-01; OWN-160-25",
                "DISCLOSED (supersedes SX160-KL-PF018-GAPS for v1.6.1)", "workstream pf", PENDING])
    for r in _csv(V160 / "defect_register_v1.6.0.csv"):
        out.append([r["id"], r["kind"], "-", r["area"], r["summary"], r["evidence"], r["decision_ids"],
                    r["status"] + " (carried from v1.6.0)", "v1.6.0", r["qualification_pending"]])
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
                        "(docs/v1.6.1/OWNER_ATTENDED_STEPS.md); not DEFERRED, never PASS before", "PENDING_OWNER:G4"])
        else:
            out.append([g, scope, PENDING, PENDING, PENDING, "NOT_RUN", PENDING, f"PENDING:{g}"])
    out.append(["G08", "matrix gate route G08.gate: roadmap / platform boundary (display scaling, accessibility, installer, "
                "upgrade, rollback / uninstall, clean-machine deferred to v1.8)", "-", "-",
                "README (deferred to v1.8, owner-approved); no decision id found (ERR161-03)", "SCOPE_ONLY",
                "no gate: a scope statement, not a qualification", "OWNER_QUESTION"])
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
                        f"PENDING_OWNER:{key}", "the owner runs it personally from docs/v1.6.1/OWNER_ATTENDED_STEPS.md"
                        + ("; optional" if key.endswith("_OPTIONAL") else "")])
        else:
            out.append([key, scope, "QUALIFICATION", PENDING, PENDING, PENDING, "NOT_RUN", g, f"PENDING:{key}", ""])
    for key, scope, c, ev, raw, status, note in V161_HISTORY:
        out.append([key, scope, "HISTORY_V161_FREEZE (superseded; not candidate evidence)", c, ev, raw, status, "-", "none",
                    note])
    for key, scope, c, ev, raw, status, note in V160_HISTORY:
        out.append([key, scope, "HISTORY_V160 (erratum ERR161-05; not v1.6.1 evidence)", c, ev, raw, status, "-", "none",
                    note])
    return out


# ---- traceability -------------------------------------------------------------------------------------------------------
SUPPLEMENT = ROOT / "tools" / "trace161" / "candidate_supplement_v160.csv"
# candidate rows that genuinely cover their route (INT-161-04); X04.offline_no_network is NOT applied (runner logic on
# synthetic rounds is not offline behaviour: G4)
APPLY = {"X02.audit24_replay", "X02.rootcause37_replay", "X03.privacy_derivative", "X03.records_reconcile",
         "I04.refuse.unsupported_model", "I04.pool.mmrm.fixed", "I04.pool.gee.fixed", "F03.matrix.smooth.explicit",
         "P02.power.gee.sim", "I03.2l.random_slopes", "R01.alpha.raw"}
X03_V161 = {"X03.records_reconcile": "tests/test_v161_records.py::test_REL161_*; tests/test_v161_trace.py"}
T = "tests/test_v161_aud160.py::"
K = "tests/test_v161_kit_cases.py::test_KIT161_X161_case_passes_on_this_tree"
NEW_ROWS = [   # route_id, scope, planned_disposition, refusal_or_flag_id, nodes, change
    ("D03.v161.aud160_001_inspector_counts", "CORE", "IMPLEMENT", "",
     [T + "test_AUD160_001_*", T + "test_AUD160_001_002_randomized_grid_matches_bruteforce_oracle",
      T + "test_AUD160_gui_inspector_reports_incomplete_rows_and_refuses_infinite_time", K],
     "NEW_V161: AUD160-001 (OWN-161-03 / -04); kit X161.inspect.aud001_example / duplicates_conflict / "
     "missing_and_outcomes / oracle_grid"),
    ("D03.v161.aud160_002_declared_nesting", "CORE", "IMPLEMENT", "",
     [T + "test_AUD160_002_*", T + "test_AUD160_001_002_randomized_grid_matches_bruteforce_oracle", K],
     "NEW_V161: AUD160-002 (OWN-161-03); kit X161.inspect.aud002_nested_declared"),
    ("D03.v161.aud160_003_time_refusal", "CORE", "REFUSE_WITH_REASON (d03.reshape.invalid_spec)",
     "d03.reshape.invalid_spec",
     [T + "test_AUD160_003_*", T + "test_AUD160_gui_inspector_reports_incomplete_rows_and_refuses_infinite_time", K],
     "NEW_V161: AUD160-003 (OWN-161-03); kit X161.time.*"),
    ("D03.v161.r1_f1_ordered_text_visits", "CORE", "IMPLEMENT", "",
     [T + "test_R1_F1_*", K], "NEW_V161: R1-F1 (pre-existing P2); kit X161.visit.text_ordered"),
    ("D03.v161.r1_f2_f3_inspector_scope", "CORE", "IMPLEMENT", "",
     [T + "test_R1_F2_*", T + "test_R1_F3_*", K],
     "NEW_V161: R1-F2 / R1-F3; kit X161.time.valid_controls / X161.inspect.ambiguous_key"),
]


def traceability() -> list[list[str]]:
    released = _csv(V160 / "requirements_traceability_v1.6.0.csv")
    sup = {r["route_id"]: r for r in _csv(SUPPLEMENT)}
    cols = list(released[0].keys())
    out = [cols + ["v161_change"]]
    for r in released:
        row = dict(r)
        change = "UNCHANGED (released row)"
        if r["route_id"] in APPLY:
            nodes = [] if r["test_node_ids"].startswith("none named") else [r["test_node_ids"]]
            nodes += [sup[r["route_id"]]["test_node_ids"]] + ([X03_V161[r["route_id"]]] if r["route_id"] in X03_V161 else [])
            row["test_node_ids"] = "; ".join(nodes)
            change = "MAPPED_CANDIDATE (INT-161-04): " + sup[r["route_id"]]["source"]
        elif r["route_id"] == "X02.backlog_p4":
            change = "NO_EVIDENCE_FOUND (WS_TRACE_NOTES: NOT FOUND); owner question"
        row["qualification_pending"] = PENDING
        out.append([row[c] for c in cols] + [change])
    for rid, scope, disp, ref, nodes, change in NEW_ROWS:
        row = {"route_id": rid, "family_id": "D03", "scope": scope, "planned_disposition": disp,
               "refusal_or_flag_id": ref, "workstream": "v161", "pf_campaign": "PF106", "test_node_ids": "; ".join(nodes),
               "gate": "G1", "qualification_pending": PENDING}
        out.append([row[c] for c in cols] + [change])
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
