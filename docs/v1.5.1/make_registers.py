"""Builds the v1.5.1 corrective registers (successor of docs/v1.5.0/make_registers.py). Run from the repository root:

    python docs/v1.5.1/make_registers.py [--out <folder>] [--junit <file.xml> ...] [--label <name>]
                                         [--collected <collect-only list>]

Outputs (default folder: docs/v1.5.1):
- defect_register_v1.5.1.csv             the 24 audit findings (SX150-AUD-001 .. 023, SX150-EVD-001), the adjacent
                                         findings of the workstreams, the G5 part A review findings and the carried
                                         v1.5.0 items; proposed vs actual severity, reproduction, reachability, root
                                         cause, fix, red / green tests and evidence; one primary row per root cause
- decision_register_v1.5.1.csv           owner decisions OWN-151-*, integrator defaults INT-151-* (open for owner
                                         ratification) and the v1.5.0 decisions still in force (carried unchanged)
- capability_register_v1.5.1.csv         the v1.5.0 register carried field by field + every live capability / refusal
                                         id added since (read from the LIVE code) + the v1.5.1 corrective capabilities
- requirements_traceability_v1.5.1.csv   finding -> v1.5 requirement -> tests -> evidence -> gate; release gate REL-G1
- Gate_Register_v1.5.1.csv               G0 - G6 of the corrective assignment (Outstanding_Verification_and_Acceptance)
- Test_Register_v1.5.1.csv               per finding: exact test node ids, independent oracle, red / green evidence and
                                         (with --junit) their outcome; one summary row per JUnit file
- Run_Register_v1.5.1.csv                one row per developer-side and qualification run (PENDING until it ran)
- evidence_inputs/suite_nodes_<label>.csv  (only with --junit) per-node outcome of the supplied JUnit files
- evidence_inputs/suite_summary_<label>.csv  (only with --junit) one row per JUnit file (SHA-256, counts); with the
                                         nodes file this is the committed import that later runs without --junit
                                         reuse (load_imported), so the registers stay reproducible

Rules (v1.5.0 generator, kept):
- Status vocabulary of the v1.5 handoff 11 section 7 only: PASS, PASS_WITH_EXPLICIT_APPROVED_DEVIATION, NOT_RUN, FAIL,
  BLOCKED, REVIEW_REQUIRED, DEFERRED_OWNER_APPROVED, NOT_APPLICABLE. A row is PASS only when every qualification
  stage it needs (QUAL) carries real evidence (not PENDING) AND every cited test passed in the supplied JUnit. While a
  stage is PENDING the row is NOT_RUN and `qualification_pending` names the stages as "PENDING:<stage>". An
  owner-approved deferral is never promoted to PASS. Developer-side workstream red / green runs are evidence of the
  correction, never qualification of the candidate.
- Candidate identity (IDENTITY): every field is a real value or PENDING. `pending_identity()` lists the PENDING fields;
  with RECORDS_FINAL = True the generator refuses to write anything while one identity field is still PENDING
  (lesson of the v1.5.0 records, READ_TIME_NOTES_v1.5.0_records.md R1 / R2). The src digest is the build's rule
  (tools/sx_provenance.tree_digest over src/statexplore), checked against the tree by tests/test_v151_docs.py.
- Test references: `tests/<file>.py`, `tests/<file>.py::<function>`, `tests/<file>.py::<prefix>*` or
  `tests/<file>.py::<function>[<parameters>]`, checked against the test sources (AST) before anything is written.
- JUnit import: node id / outcome / skip reason only, host and user names replaced; a fail-closed privacy scan
  (e-mail addresses, user-profile paths, this account's user / computer name) runs over every output.
- Standard library only, except the capability register, which imports the application's registries (run with the
  application's Python). Nothing here asserts that a qualification stage ran: fill QUAL / IDENTITY / RUNS from the
  evidence (location and SHA-256), then regenerate.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import os
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
VERSION = "1.5.1"
DATE = "2026-12-14"
PENDING = "PENDING"
V150 = ROOT / "docs" / "v1.5.0"

# ---- candidate identity (fill from the evidence; never before) -----------------------------------------------------
RECORDS_FINAL = True    # final records pass (2026-12-14): no IDENTITY field may stay PENDING
IDENTITY = {
    "candidate_commit": "2d8f5fde6b77167f9be5a8b39fc6eef6650d5e15",   # build commit of the qualified candidate (refreeze after the 2026-12-14 reviews; supersedes 86f4f34 and c26acd8)
    "src_digest": "cb880f618bd19314ed3865b13a67145bf314d8658618703e484990c145e54542",   # tree_digest, 368 files
    "src_files": "368",
    "portable_sha256": "589c0f8cb8c8cb74c8a3abf753acd2e8a57a699066643cff9bc1c2b723881b0f",          # StatExplore-1.5.1-portable.zip
    "exe_sha256": "2130fd88920ed4143e056e4a08df0e9a2d2bc1db6af2d9c77906251c06a6a860",               # StatExplore.exe inside it
    "source_zip_sha256": "efcbcbd2e38052d2916f4d99feab83769403fa4739b1a3748d6f714b395538cf",        # statexplore-1.5.1-source.zip (git archive of the build commit)
    "acceptance_kit_sha256": "4e284caccc92f2c49210e48c59a0f1bf3426225f28d9bffc9b2257fd456c20e6",    # SX-ACC-1.5.1-1, 408 checks
    "ata_kit_sha256": "b356a68476dd7bb5b804115d0bbf2b81aa48f6d65d8b0ae307769a6f0e3d8766",           # adapter 0.10.1
    "runtime_inventory_sha256": "51e78a3991b27e45f711e49cedd2cbd8b0794368a0e8a398c3650521a9006e66",  # CANDIDATE_INVENTORY_1.5.0, 8866 files, 158 packages (= the pin)
    "runner_binding_sha256": "74a881d976541b54c3f72212c492122b629a90647aca57bfc85c11d66e1c0b6c",    # BINDING_F151.json, runner 1.0.0-F151.0, sealed, Q1 pinned
    "test_roster_sha256": "6104e8997e459381d9c3ff6fe2eac87809c82f9a4995d79b1551fd4f2caef63f",       # contracts/b3_source_groups_f151.json (7515 nodes, 23 groups, 251 declared skips)
}


def pending_identity() -> list[str]:
    return [k for k, v in IDENTITY.items() if v == PENDING]


# ---- qualification evidence (stage -> (evidence, SHA-256) or PENDING) ----------------------------------------------
QUAL = {
    "BUILD": ("PASS: frozen build of 2d8f5fd (_build.json 1.5.1, candidate null, clean; exe 2130fd88...; src_digest "
              "cb880f61... 368 files); build.py privacy check clean; frozen --selftest --full OK; provenance OVERALL "
              "PASS; runtime inventory 51e78a39... (8866 files, 158 packages) = the pin; evidence build/, provenance/, "
              "inventory/", "6105b8327890ba17d0175c435cc8631926c217ff7f6a937e86e68cd6aa6e19d9"),
    "FULL_SUITE": ("PASS: full2 on the clean pinned build tree (2d8f5fd) with the ATA candidate environment: 7515 tests, "
                   "7264 passed, 251 declared skips (247 identical to v1.5.0 + 4 predeclared in the binding), 0 failed, "
                   "0 errors; collect-only 7515; evidence suite_of_record/full2_g1..g8.xml (SHA-256 here = of their "
                   "per-file SHA256SUMS lines; each file's SHA-256 is in the Test register junit_import rows)",
                   "012f57a6b282bcdc844a1b1b922ecf34c5e4afdd617df06b539492e6a7da2668"),
    "KIT_FROZEN": ("PASS: SX-ACC-1.5.1-1 408 / 408 (396 inherited + X151 12) on the frozen 2d8f5fd portable, real "
                   "display, 16 native dialog interactions, 0 Qt widget dialogs, internal manifest 0 mismatches; also "
                   "frozen_acceptance 408 / 408 inside Q1 and Q2", "19fd33cc75b3519aff2f0a877fd45053b9153de790a573ce75481a1ad0a21e8b"),
    "REAL_DISPLAY": ("PASS: kit -RealDisplay 408 / 408, launcher exit 0 + standalone -NativeDialogs N1 9 / 9 (exit 0); "
                     "native_dialogs 9 / 9 inside Q1 and Q2 (OWN-150-06); the missing launcher exit line seen once on "
                     "the superseded 86f4f34 did not recur", "a874570286bdc64125bc7e41e89c545a6cf480112a268e41247b836e4b51d308"),
    "ATA_PILOT": ("PASS: adapter 0.10.1, frozen QA pilot ATA_Pilot_20261214_060227_f317699e.zip (real display): 41 "
                  "CONTRACT_PASS + 2 REFUSAL_PASS, 32 GUI_PASS, anchors 55 / 55, 8866 runtime files verified; source "
                  "pilot 7f7b21fe same counts; killed-worker pilot 41554466 (genuine --timeout 3) adverse by design "
                  "(26 CONTRACT_PASS, 10 FAIL, 5 BLOCKED, 2 REFUSAL_PASS) and consumed by the configured run",
                  "2a4dea95a4f456c30e4d5da867ed7846c54af88d5aff877e6a9a2513f1491dc8"),
    "ATA_CONFIGURED": ("PASS: ACCOUNTED (QUALIFICATION RUN), ATA_REQUIRE_FROZEN=1, 429 / 429 testcases (the 421 of "
                       "v1.5.0 + 8 new for adapter 0.10.1), 15 subtests, RECONCILED, RUNNER_RC 0; also inside Q1 "
                       "ata_configured 429 + 15", "e9fa31c28294c5a004a85171b2b0f0781d77363245b9e865ff3ab10e031c391e"),
    "Q1": ("GO (G5 part B fresh-context review, review/G5_partB/REPORT.md; operator review Q1_review_2d8f5fd.md): "
           "SX_F151_Q1_20261214_091756_f7c49ce0.zip; 42 stages, 31 PASS_WITHIN_SCOPE, 11 REVIEW_REQUIRED all "
           "dispositioned (11 HRS source nodes NOT_RUN: private data withheld by design, passed in full2; "
           "Q2-POWER-ENV environment identity; declared skips; pf017 PF091 / PF092 oracle-script R warnings with "
           "byte-identical outputs), 0 FAIL / BLOCKED, no retry, not_executed empty; manifest 2001 / 2001; network "
           "monitor 0 connections (monitored, not disconnected)",
           "0a369053d286b7b77242ee22b2d0cb303037ff7446dbae83df3462f8213749c2"),
    "Q2": ("GO (G5 part B): SX_F151_Q2_20261214_102614_2fcf7ea8.zip; 28 stages, 22 PASS_WITHIN_SCOPE, 6 "
           "REVIEW_REQUIRED all dispositioned (path_long by-design typed refusal, Q2-POWER-ENV, declared skips g1 / g4 "
           "/ g6 + HRS, pf017 R warnings); Q1 archive pinned and unchanged; only retry = the designed ata_adverse "
           "control; ata_adverse 10 / 10, ata_timeout 4 / 4, q2_recovery 30 / 30, portable_relocated PASS; manifest "
           "1914 / 1914; network monitor 0 connections",
           "69eafbd7e6ddbb585f6c1f2cb2c0e80fd8ebde31e12f101e2a68f53e91b52b2c"),
    "PERF": ("DEFERRED_OWNER_APPROVED: OWN-151-01 (owner answers given in the working session of 2026-12-13/14 (recorded in tasks/todo.md)); no matched v1.4.0 -> v1.5.0 -> v1.5.1 "
             "run, no new-workload calibration / timing; not a PASS; the deferral does not carry: mandatory in v1.6 (OWN-151-06)", "not run"),
    "OFFLINE": ("DEFERRED_OWNER_APPROVED: OWN-151-02 (owner answers given in the working session of 2026-12-13/14 (recorded in tasks/todo.md)); no firewall-block round; not a PASS; the deferral does not carry: mandatory in v1.6 (OWN-151-06)",
                "not run"),
    "EVID_PUBLIC2": ("REVIEW_REQUIRED: StatExplore-1.5.0-Evidence.public-2.zip built (not published) and strictly "
                     "verified: 0 malformed XML / JSON, 0 undeclared manifest mismatches (1 declared adverse control), "
                     "0 privacy hits; auditor probe 0 / 0 for Q1 and Q2; recount 6159 / 247 skipped / 5912 passed; "
                     "confirmed by the G5 part A reviewer's own verifier (WS_EVID_NOTES.md section 4)",
                     "01f93ea81da278147570eedb38c1794c7044a7546e4e53ac181effafeb0447c7"),
    "EVID_PACKAGE": ("PASS: StatExplore-1.5.1-Evidence.zip = tools/sanitize_evidence_v151.py 1.0.1 derivative of "
                     "the private original (ledger; strict verify exit 0: 0 parse errors, 0 privacy hits, JUnit totals "
                     "identical; 74 declared pre-existing problems, all present in the original: the ATA adverse "
                     "control, 5 lines of the superseded c26acd8 SHA256SUMS and 68 lines of "
                     "work/evid/originals_before.sha256, a hash list of v1.5.0 originals kept outside this package); "
                     "independent privacy gate over all seven assets: 0 owner-identity hits in the evidence, runner, "
                     "kits and public-2; the owner's name only in the portable and source ZIP (inherited LICENSE, "
                     "installer publisher, third-party authors with the same first name, the 1.0.0 release audit's "
                     "commit-author line, and one new sanitizer docstring example, SX151-PRIV-OBS-01); adapted auditor probe (SX151-EVID-A01) Q1 / Q2 0 XML errors / 0 "
                     "mismatches / 0 missing; synthetic-sample members "
                     "private-only (EXCLUDED_SYNTHETIC_SAMPLES.txt, SX151-EVID-A02); runner derivative "
                     "StatExplore-1.5.1-Qualification-Runner.zip likewise (719 declared historical manifest entries)",
                     "758a5a762a7f184f3067a3c4a56d2ada1bb6058f98cc5bd85a523b945f517a3f"),
    "AI_REVIEW_A": ("GO-with-fixes (developer-side fresh-context AI reviewer, not independent): part A on c26acd8, "
                    "all 24 findings closed at the root cause; N1 / N2 (P3) and N3 - N7 (P4) raised, fixed in "
                    "86f4f34 (WS_FIX_NOTES.md); review/G5_partA_report.md",
                    "cfae2c0a376b54f503ab55ec11759d7a938cbb6be14a81a240a02a9b5825bafe"),
    "AI_REVIEW": ("GO-with-conditions (developer-side fresh-context AI reviewers, not independent): G5 part B on the "
                  "qualification of 2d8f5fd (review/G5_partB/REPORT.md: hashes recomputed, Q1 / Q2 stage results and "
                  "JUnit recounted from the raw files; P2-1 records named 86f4f34 -> corrected in this records commit; "
                  "P3-1 tag and assets on 2d8f5fd; P3-2 owner ratifications pending; P4-1 .. P4-6 recorded as "
                  "SX151-QUAL-OBS-01 .. -06); the six independent reviews of 2026-12-14 on 86f4f34 and the fix "
                  "branches (findings closure, diff, records, test evidence, pooling fix, display fix) whose source "
                  "findings are corrected in 2d8f5fd", "c2b2c69e705bcea25df5015c6a3eaab039463c26119f5904adddbdeb72237c4d"),
    "OWNER_DECISION": ("REVIEW_REQUIRED: publication approved by the owner on 2026-12-14 after reviewing the GitHub "
                       "DRAFT release (OWN-151-04, OWN-151-05; v1.5.1 is the Latest release); owner ratification "
                       "given on 2026-12-14 (OWN-151-06): INT-151-01, -03 .. -06, -09, -10 accepted, INT-151-02 "
                       "accepted with validation documentation, INT-151-07 / -08 and SX151-EVID-A02 conditionally "
                       "accepted (conditions outstanding), INT-151-11 NOT ratified as-is (privacy derivative "
                       "outstanding); INT-151-12, SX151-PRIV-OBS-01 and SX151-KL-01 / -02 not covered (pending); "
                       "never a PASS", "4621fb7569375540fd7b830a0250f31ac896e6488c31ececb2ad2e0a87fa01b8"),
}
STAGE_TEXT = {
    "BUILD": "frozen candidate build and provenance", "FULL_SUITE": "full source suite of record on the build tree",
    "KIT_FROZEN": "frozen acceptance kit SX-ACC-1.5.1-1 (408 checks)", "REAL_DISPLAY": "real-display kit + N1",
    "ATA_PILOT": "frozen ATA pilot (adapter 0.10.1)", "ATA_CONFIGURED": "configured ATA run (adapter 0.10.1)",
    "Q1": "Q1 broad qualification", "Q2": "Q2 complementary qualification",
    "PERF": "matched performance v1.4.0 -> v1.5.0 -> v1.5.1", "OFFLINE": "offline firewall-block run",
    "EVID_PUBLIC2": "corrected public derivative of the v1.5.0 evidence (public-2)",
    "EVID_PACKAGE": "v1.5.1 consolidated correction / evidence package", "AI_REVIEW_A": "G5 part A source review",
    "AI_REVIEW": "G5 final review of the exact candidate", "OWNER_DECISION": "owner review and publication decision",
}
STATUS_VOCAB = ("PASS", "PASS_WITH_EXPLICIT_APPROVED_DEVIATION", "NOT_RUN", "FAIL", "BLOCKED", "REVIEW_REQUIRED",
                "DEFERRED_OWNER_APPROVED", "NOT_APPLICABLE")
DEFECT_STATUS = ("OPEN", "CLOSED", "ACCEPTED_DECISION", "CORRECTED_PENDING_VERIFICATION",
                 "DISCLOSED_PENDING_OWNER_REVIEW")
KINDS = ("AUDIT_FINDING", "ADJACENT_FINDING", "REVIEW_FINDING", "CARRIED_V150", "KNOWN_LIMITATION", "OBSERVATION")
REVIEWER = ("developer-side fresh-context AI reviewer (G5 part A GO-with-fixes on c26acd8; G5 part B GO-with-conditions on "
            "the qualification of 2d8f5fd); not an independent human certification")
SCR = "evidence/work/{}/redgreen/"   # workstream raw red / green outputs, as laid out in the evidence package
N = "docs/v1.5.1/WS_{}_NOTES.md"
SRC = ("FULL_SUITE", "Q1", "Q2", "KIT_FROZEN")   # stages every source correction needs


def J(xs) -> str:
    return "; ".join(xs)


def split(field: str) -> list[str]:
    return [x.strip() for x in (field or "").replace("\n", " ").split(";") if x.strip()]


def pending(stages) -> str:
    return J(f"PENDING:{s}" for s in stages if QUAL[s] == PENDING) or "none"


# ---- test files ---------------------------------------------------------------------------------------------------
T = "tests/test_v151_{}.py"
MC, MM, MP = T.format("mcar_category"), T.format("mcar_mcar"), T.format("mcar_pooling")
RO, RG = T.format("routes"), T.format("routes_gui")
TD, TS, TR, TM, TC = (T.format("teach_design"), T.format("teach_sim"), T.format("teach_report"), T.format("teach_mi"),
                      T.format("teach_content"))
ST, SG = T.format("store"), T.format("store_gui")
EV, FX, SUP = T.format("evid_sanitizer"), T.format("fix"), T.format("superseded")
KIT, KITC, DOCS_T = T.format("kit"), T.format("kit_cases"), T.format("docs")


def t(f: str, *fns: str) -> list[str]:
    return [f"{f}::{x}" for x in fns] if fns else [f]


def p(f: str, prefix: str) -> list[str]:
    return [f"{f}::{prefix}*"]


X151 = t(KITC, "test_KIT151_X151_case_passes_on_this_tree")
N6 = ("G5-N6: on 241076d some red results are AttributeError / missing new API, not behavioural; the reviewer's "
      "baseline probes show the defect behaviourally")

# ---- defects ------------------------------------------------------------------------------------------------------
# One dict per row. counted_as: NEW_DEFECT (the one primary row of its root cause), SAME_ROOT_CAUSE_AS:<id> (an
# adjacent route / residual of a root cause already counted), CARRIED_V150, KNOWN_LIMITATION, OBSERVATION.
DEFECTS: list[dict] = []


def D(**kw) -> None:
    kw.setdefault("decisions", "")
    kw.setdefault("residual", "")
    kw.setdefault("adjacent", "")
    kw.setdefault("positive_controls", "")
    kw.setdefault("stages", SRC)
    DEFECTS.append(kw)


AUDIT = "SX150-AUD-{:03d}"
CC = "CORRECTED_PENDING_VERIFICATION"

D(id=AUDIT.format(1), kind="AUDIT_FINDING", area="MI: Little's MCAR test (mi/mcar.py)",
  summary="Little's MCAR test depends on the origin and units of the data: a valid shifted fixture is refused as "
          "singular, smaller shifts give an inaccurate statistic or 100,000 EM iterations on the GUI thread.",
  proposed="P2", actual="P2", rationale="supported operation unavailable or silently inaccurate (5.3e-6 relative at "
  "offset 1e5, outside the predeclared 1e-7 tolerance) for ordinary data; GUI freeze 38.7 s at offset 1e7",
  reproduction="round 1 probe on 241076d: PF02 MAR statistic 25.39183885060288; PF02 + 1e8 refused "
               "mi.mcar.singular_covariance; one variable x 2^20 also refused (mcar/repro/r1_base_out.json, "
               "redgreen/AUD001_timing.txt)",
  reachability="GUI: Missing data page, Little's MCAR test (run_mcar calls mcar.little_mcar on the GUI thread); "
               "data with a large origin or variables in very different units",
  root_cause="em_mvn formed Sigma as raw second moments minus the outer product of the mean (cancellation) and judged "
             "convergence and singularity on the raw scale (not invariant to units)",
  root_cause_id="RC-MCAR-SCALE", counted_as="NEW_DEFECT",
  adjacent="shift / unit change of one variable, mixed affine change, near-singular data; em_mvn public helper",
  fix="mi/mcar.py: EM on variables standardized by observed mean / SD (as norm::prelim.norm), convergence and "
      "singularity guard on that scale, mu / Sigma transformed back; tolerance, iteration cap and threshold unchanged",
  tests=p(MM, "test_SX150_AUD_001_"), oracle="exact invariance law (binary64-exact transforms of V15-PF02) + native "
  "norm::em.norm with Little d2 in R + independent base-R EM (tests/fixtures/v151/SX150-AUD-001)",
  red=SCR.format("mcar") + "red_test_v151_mcar_mcar.txt (18 failed / 11 passed, with AUD-002)",
  green=SCR.format("mcar") + "green_test_v151_mcar_mcar.txt (29 passed); kit X151", tests_extra=X151,
  positive_controls="unshifted PF02 statistic unchanged (25.391838850602873 = native tight value); genuinely "
                    "singular data still refused; tests/test_v150_mi_mcar.py unchanged and passing",
  status=CC, residual="em_tol_meaning text now applies on the standardized scale (documented in mcar.py)",
  notes=N.format("MCAR"))
D(id=AUDIT.format(2), kind="AUDIT_FINDING", area="MI: Little's MCAR test (mi/mcar.py)",
  summary="A constant observed column raises numpy LinAlgError instead of a typed refusal.",
  proposed="P2 provisional", actual="P3", rationale="visible failure (unhandled-error dialog), never a wrong number",
  reproduction="round 1 probe on 241076d: numpy.linalg.LinAlgError: Singular matrix (mcar/repro/r1_base_out.json)",
  reachability="GUI: Missing data page, Little's MCAR test (no exception handler in run_mcar)",
  root_cause="initial Sigma = diag(observed variances): a zero variance makes the first solve singular before the "
             "eigenvalue guard; no LinAlgError handling",
  root_cause_id="RC-MCAR-DEGENERATE", counted_as="NEW_DEFECT",
  adjacent="complete / shifted constant columns, two constant columns, single observed value, all-missing column, "
           "duplicated column, exact linear combination",
  fix="mi/mcar.py: constant observed column refused before the EM (mi.mcar.singular_covariance, variables named); "
      "zero / nonfinite SD refused; LinAlgError and nonfinite estimates mapped to the typed refusal",
  tests=p(MM, "test_SX150_AUD_002_"), oracle="closed form (zero variance => singular covariance); native norm "
  "behaviour recorded", red=SCR.format("mcar") + "red_test_v151_mcar_mcar.txt",
  green=SCR.format("mcar") + "green_test_v151_mcar_mcar.txt; kit X151", tests_extra=X151,
  positive_controls="a pattern with one row stays valid", status=CC, notes=N.format("MCAR"))
D(id=AUDIT.format(3), kind="AUDIT_FINDING", area="MI pooling: Barnard-Rubin df (mi/pooling.py)",
  summary="A tiny positive lambda squared underflows and raises ZeroDivisionError in the Barnard-Rubin df.",
  proposed="P3", actual="P3", rationale="crash at a numerical boundary (estimates equal to ~1e-77 relative with "
  "infinite complete-data df); no wrong number",
  reproduction="pool_scalar([0, 1e-90], [1, 1], inf) -> ZeroDivisionError on 241076d",
  reachability="API / helper; routes only for (near) identical imputations on asymptotic routes",
  root_cause="(m - 1) / (lam * lam) with lam^2 underflowing to 0 (pooling intermediates outside the binary64 range)",
  root_cause_id="RC-POOL-RANGE", counted_as="NEW_DEFECT",
  adjacent="see SX151-POOL-A01 / -A02 (same root cause, other intermediates)",
  fix="mi/pooling.py barnard_rubin_df / pool_scalar: no division by an underflowed lam^2; clean overflow to +inf "
      "(normal limit) with a note; exact b = 0 vs underflowed b decided from the estimates",
  tests=p(MP, "test_SX150_AUD_003_"), oracle="exact rationals (oracle_exact.py) + native mice pool.scalar and R "
  "tails (oracle_pool.R), tests/fixtures/v151/SX150-AUD-POOL",
  red=SCR.format("mcar") + "red_test_v151_mcar_pooling.txt (62 failed / 185 passed, whole file)",
  green=SCR.format("mcar") + "green_test_v151_mcar_pooling.txt (247 passed)",
  positive_controls="V15-PF06 (186 tests) unchanged; ordinary cases equal native mice to 1e-12", status=CC,
  notes=N.format("MCAR"))
D(id=AUDIT.format(4), kind="AUDIT_FINDING", area="MI pooling: covariance validation (mi/pooling.py)",
  summary="The covariance symmetry check depends on units: gross relative asymmetry is accepted at small scale.",
  proposed="P3", actual="P3", rationale="wrong acceptance of a malformed covariance only for synthetic inputs; the "
  "adjacent false refusals (SX151-COV-A01) are the reachable part",
  reproduction="check_covariance([[1e-16, 1e-16], [0, 1e-16]]) -> accepted; x 1e16 -> refused (241076d)",
  reachability="API (pool_vector / d1 inputs); adjacent false refusals reachable from GUI pooled routes",
  root_cause="absolute tolerance for small entries / relative for large ones: not invariant to the units of each "
             "parameter", root_cause_id="RC-COV-SYMMETRY", counted_as="NEW_DEFECT",
  adjacent="688 valid route covariances generated in R (lm, glm, clm, HC0 / HC3, multinom): see SX151-COV-A01",
  fix="mi/pooling.py _asymmetric / check_covariance: judged on the correlation scale, tolerance 64 eps max(1, kappa) "
      "capped at 1e-6 (INT-151-02)",
  tests=p(MP, "test_SX150_AUD_004_"), oracle="valid route covariances from native R (tests/fixtures/v151/"
  "SX150-AUD-004, oracle_asym.R) + closed-form threshold",
  red=SCR.format("mcar") + "red_test_v151_mcar_pooling.txt; AUD004_route_matrices_base.txt (102 / 688 refused)",
  green=SCR.format("mcar") + "green_test_v151_mcar_pooling.txt; AUD004_route_matrices_candidate.txt (0 / 688)",
  positive_controls="tests/test_v150_pool_pf06.py::test_M08_psd_tolerance_is_rounding_only unchanged; PF06 "
                    "asymmetry control still refused", status=CC, decisions="INT-151-02", notes=N.format("MCAR"))
D(id=AUDIT.format(5), kind="AUDIT_FINDING", area="MI: missingness / plan category identity (mi/missingness.py, "
  "mi/plan.py, GUI)",
  summary="Numeric-looking text categories ('01' / '1') are collapsed in observed-vs-missing proportions, level "
          "metadata and plan warnings.",
  proposed="P2", actual="P2", rationale="wrong exploratory proportions (silent 0 differences), hidden plan warnings and "
  "an emptied level set after a missing-code declaration on an ordinary GUI path",
  reproduction="round 1 probe on 241076d: '01' and '1' both 100 % in both groups; declaring '01' missing left the "
               "level metadata empty (mcar/repro/r1_base_out.json)",
  reachability="GUI Missing data page (group comparisons, frozen view levels, plan warnings, missing-code and "
               "structural-rule fields); the R round trip itself was already typed",
  root_cause="two copies of a category comparator fell back to float(a) == float(b); the GUI code parser converted "
             "text tokens with float()", root_cause_id="RC-CATEGORY-IDENTITY", counted_as="NEW_DEFECT",
  adjacent="every MI module searched for float() / to_numeric coercion of category keys (engine, diagnostics, store, "
           "routes, mnar, sensitivity, edu_binding, edu_data, core filter): typed",
  fix="mi/missingness.py level_key / same_level as the single authority (missingness._eq, plan._eq, engine, "
      "diagnostics); gui/pages/missing_data.py parse_codes / parse_rules keep text tokens typed",
  tests=p(MC, "test_SX150_AUD_005_"), oracle="closed-form counts + native mice round trip read as text by an "
  "independent R checker (tests/fixtures/v151/SX150-AUD-005/roundtrip_check.R)",
  red=SCR.format("mcar") + "red_test_v151_mcar_category.txt (10 failed / 3 passed: R bridge already typed)",
  green=SCR.format("mcar") + "green_test_v151_mcar_category.txt (13 passed); kit X151", tests_extra=X151,
  positive_controls="numeric codes still compare as numbers; native round trip", status=CC,
  residual="SX151-KL-01 (historical frozen views are not rewritten)", notes=N.format("MCAR"))
D(id=AUDIT.format(6), kind="AUDIT_FINDING", area="MI pooling: D1 Reiter df (mi/pooling.py)",
  summary="D1 with a small complete-data df raises ZeroDivisionError (r = 0, dfcom = 3).",
  proposed="P3 provisional", actual="P3", rationale="rare crash on finite-df D1 joint tests; the review (G5-N1) "
  "showed the same root cause also returns unsound df values, now refused (OWN-151-03)",
  reproduction="d1(Q = [[1, 2]] x 20, U = I2 x 20, dfcom = 3) -> ZeroDivisionError on 241076d",
  reachability="finite-df D1 joint / term tests of lm-type routes (GUI pooled analyses, records, exports)",
  root_cause="the Reiter (2007) small-sample df is evaluated outside its derivation domain c2 = v* - 4(1 + a) > 0 "
             "(at dfcom 3, r = 0: c2 = -2 and the expression is 0 / 0)", root_cause_id="RC-REITER-DOMAIN",
  counted_as="NEW_DEFECT", adjacent="G5-N1: the whole c2 <= 0 region (df2 up to 16117 against v* 8.46)",
  fix="mi/pooling.py reiter_df / reiter_in_domain / d1: typed nonestimable / reiter_domain whenever c2 <= 0 "
      "(OWN-151-03, incl. r = 0 with dfcom <= 5); exact limits inside the domain kept",
  tests=p(MP, "test_SX150_AUD_006_"), oracle="exact rational Reiter / Li et al. algebra (oracle_exact.py) and native "
  "mitml .D1 (recorded where mitml itself is wrong)",
  red="evidence/work/evid_extra/aud006/red_final_pooling_AUD006_010_004_on_v150.txt (final AUD-006 / -010 / -004 "
  "tests on 241076d: 150 failed / 77 passed; 99 x reiter_domain expected but ok returned; 31 only by the refusal-label "
  "rename reiter_t_lt_4 -> reiter_domain); " + SCR.format("fix") + "red_241076d_test_v151_fix.txt; superseded: "
  + SCR.format("mcar") + "red_test_v151_mcar_pooling.txt (tests before the OWN-151-03 rewrite)",
  green=SCR.format("fix") + "green_final.txt (test_v151_fix + test_v151_mcar_pooling 559 passed)",
  positive_controls="PF06 regular values (c2 > 0) unchanged; ATA-216.d1 / ATA-217.contrast_d1 inside the domain",
  status=CC, decisions="OWN-151-03", notes=N.format("MCAR") + "; " + N.format("FIX"))
D(id=AUDIT.format(7), kind="AUDIT_FINDING", area="MI routes: one-sided alternative (mi/routes.py, records, "
  "sensitivity, educational code)",
  summary="The selected one-sided alternative is ignored by pooled t-tests / prop_one and the complete-case "
          "comparator: two-sided p and interval are reported.",
  proposed="P2", actual="P2", rationale="wrong p value and interval sidedness; the decision reverses at 0.05 in the "
  "probe; ordinary GUI option",
  reproduction="round 2 probe on 241076d: greater / less / two.sided all p 0.0823368, CI [3.0173, 6.9827] (SciPy "
               "tails: greater 0.0411684, less 0.9588316) (routes/redgreen/reproduce_r2_on_241076d.json)",
  reachability="GUI Pooled Analyses 'Alternative hypothesis' for t_one_sample, t_independent, t_welch, t_paired, "
               "prop_one; Sensitivity complete-case comparator; stored tables, exports, educational code",
  root_cause="the alternative was not threaded through the route layer (assemble, interval, complete_case)",
  root_cause_id="RC-ROUTE-ALTERNATIVE", counted_as="NEW_DEFECT",
  adjacent="every production analysis with an alternative option and an MI route checked (cor_pair, rank methods, "
           "binom_exact have no MI route)",
  fix="mi/routes.py alternative_of / one_sided / interval_label; one-sided bound at the confidence level (t.test "
      "convention); records / sensitivity labels; educational code adds the one-sided test lines",
  tests=p(RO, "test_SX150_AUD_007_") + t(RG, "test_SX150_AUD_007_008_013_014_routes_through_the_gui"),
  oracle="Rubin + Barnard-Rubin in numpy with scipy.stats.t; incomplete-beta deep tail; native R fixture "
  "(t.test, mice::pool.scalar, pt / qt; tests/fixtures/v151/SX150-AUD-007)",
  red=SCR.format("routes") + "red_v150_241076d.txt (38 failed / 1 passed, whole files; " + N6 + ")",
  green=SCR.format("routes") + "green_candidate.txt (39 passed); kit X151", tests_extra=X151,
  positive_controls="two-sided records identical to v1.5.0 (V15-PF07 / PF08 route tests, ATA fixtures)", status=CC,
  notes=N.format("ROUTES"))
D(id=AUDIT.format(8), kind="AUDIT_FINDING", area="MI routes: group restriction (mi/routes.py)",
  summary="An imputed t-test group variable is accepted contrary to the MI-R01 contract (group membership observed).",
  proposed="P2", actual="P2", rationale="contract violation on a GUI path; the pooled estimand silently differs",
  reproduction="round 2 probe on 241076d: prepare accepted t_independent / t_welch with a group imputed A / B",
  reachability="GUI: any two-category plan target selectable as the t-test group",
  root_cause="prepare protected only the exposure (design variables), not the group", root_cause_id="RC-ROUTE-GROUP",
  counted_as="NEW_DEFECT", adjacent="every enabled route checked: MI-R11 TOST / NI Welch design restricted too "
  "(INT-151-09); model factors stay imputable (contract)",
  fix="check_completed(group_vars=) refuses with mi.option.group_imputed (new capability id)",
  tests=p(RO, "test_SX150_AUD_008_") + t(RG, "test_SX150_AUD_007_008_013_014_routes_through_the_gui"),
  oracle="the MI-R01 contract text (a refusal must happen)", red=SCR.format("routes") + "red_v150_241076d.txt",
  green=SCR.format("routes") + "green_candidate.txt; kit X151", tests_extra=X151,
  positive_controls="observed group with imputed outcome accepted; lm with an imputed factor accepted", status=CC,
  decisions="INT-151-09", residual="a validated estimand for imputed groups is new scope (not added)",
  notes=N.format("ROUTES"))
D(id=AUDIT.format(9), kind="AUDIT_FINDING", area="MI routes: nonestimable inputs (mi/routes.py)",
  summary="An R NA / null estimate crashes assemble with TypeError instead of a typed nonestimable result.",
  proposed="P2", actual="P3", rationale="narrow data conditions (k = 0 in every completion, |r| = 1, aliasing); fails "
  "closed (no number shown) but untyped and unstored", reproduction="round 2 probe: TypeError float(None); native: "
  "prop_one all 'No' -> est [null] -> TypeError on 241076d",
  reachability="GUI pooled analyses (job ends 'did not complete: TypeError')",
  root_cause="bare float() conversion before the nonfinite branch", root_cause_id="RC-ROUTE-NA",
  counted_as="NEW_DEFECT", adjacent="null V, null / missing complete-data df (was silently infinity), ragged V, "
  "null D2 statistic, complete-case df",
  fix="mi/routes.py _fnum / _finite / _nonestimable_parts: status nonestimable, reason nonfinite, affected "
      "imputations listed; complete_case refuses a missing df",
  tests=p(RO, "test_SX150_AUD_009_"), oracle="native R worker payload (raw serialization asserted); Rubin algebra "
  "in the test for the positive control", red=SCR.format("routes") + "red_v150_241076d.txt",
  positive_controls='finite fits still pool exactly as before (in-test control against independent Rubin algebra): tests/test_v151_routes.py::test_SX150_AUD_009_null_variance_df_and_statistic_are_nonestimable_not_TypeError',
  green=SCR.format("routes") + "green_candidate.txt", status=CC, decisions="INT-151-05", notes=N.format("ROUTES"))
D(id=AUDIT.format(10), kind="AUDIT_FINDING", area="MI pooling: D2 (mi/pooling.py)",
  summary="D2 with near-zero r raises OverflowError.", proposed="P3", actual="P3",
  rationale="crash at a numerical boundary; R gives df2 = Inf", reproduction="d2([1e-160, 2e-160], 1) -> "
  "OverflowError (34, 'Result too large') on 241076d", reachability="API / pooled D2 tests with equal statistics",
  root_cause="Python ** / math.fsum raise OverflowError where binary64 arithmetic gives inf",
  root_cause_id="RC-POOL-RAISE", counted_as="NEW_DEFECT", adjacent="see SX151-POOL-A03 (same root cause)",
  fix="w * w (overflows to +inf): df2 = inf, F(k, inf) = chi-square / k, with a note",
  tests=p(MP, "test_SX150_AUD_010_"), oracle="native mice D2.chisq / mitml .D2 / .D1, exact 60-digit algebra, R "
  "pchisq limit", red=SCR.format("mcar") + "red_test_v151_mcar_pooling.txt",
  positive_controls='ordinary D2 cases equal 60-digit exact / native mice values (tiny / equal / ordinary / large): tests/test_v151_mcar_pooling.py::test_SX150_AUD_010_D2_tiny_equal_ordinary_large_statistics; V15-PF06 suite unchanged',
  green=SCR.format("mcar") + "green_test_v151_mcar_pooling.txt", status=CC,
  residual="SX151-POOL-OBS-01 (D2 riv conditioning at 1e300, identical to native mice)", notes=N.format("MCAR"))
D(id=AUDIT.format(11), kind="AUDIT_FINDING", area="MI sensitivity (mi/sensitivity.py, GUI)",
  summary="The alternative-plan comparison accepts records with different specifications (levels); a locked delta "
          "grid is not bound to its base result / term.",
  proposed="P3", actual="P3", rationale="mislabelled comparison at the service boundary; post-hoc retargeting of a "
  "prespecified grid in the GUI", reproduction="round 2 probe: levels 0.90 vs 0.99 compared, 'conclusion agrees: "
  "false' attributed to the plans (241076d)", reachability="compare_plans: API; lock binding: GUI Sensitivity tab",
  root_cause="comparison and plan hash did not cover the analysis specification / base result",
  root_cause_id="RC-SENS-SPEC", counted_as="NEW_DEFECT", adjacent="nonestimable term rows crashed with float(None)",
  fix="specification_differences -> typed different_analysis; SensitivityPlan.binding (base record digest, set, "
      "spec SHA-256, term) and binding_mismatch; GUI lock shows the binding and refuses a stale grid",
  tests=p(RO, "test_SX150_AUD_011_") + p(RG, "test_SX150_AUD_011_"), oracle="sealed native records with different "
  "levels; specification diff written in the test", red=SCR.format("routes") + "red_v150_241076d.txt",
  positive_controls='two records with the same complete specification are still compared (in-test control): tests/test_v151_routes.py::test_SX150_AUD_011_plan_comparison_requires_the_complete_specification',
  green=SCR.format("routes") + "green_candidate.txt", status=CC,
  residual="historical unbound plans need a new lock before a GUI delta run (by design)", notes=N.format("ROUTES"))
D(id=AUDIT.format(12), kind="AUDIT_FINDING", area="MI routes: back-transformation (mi/routes.py)",
  summary="A finite back-transformed value is reported as infinite (exp cut at 709 instead of log(DBL_MAX)).",
  proposed="P3", actual="P4", rationale="display / record value at the edge of the double range; link-scale values "
  "were always exact; needs a log-scale value above 709", reproduction="_transform('log', 709.5, [709.1, 709.7]) "
  "-> three 'Inf' on 241076d", reachability="boundary only, not an ordinary GUI case",
  root_cause="hard-coded exp cut-off below the binary64 limit", root_cause_id="RC-EXP-LIMIT", counted_as="NEW_DEFECT",
  adjacent="logistic prediction with an unbounded pooled interval returned ci_high = inf for a probability (now 1.0)",
  fix="mi/routes.py _exp with the true limit; overflow labelled and distinguished from an unbounded bound; response "
      "scale limits", tests=p(RO, "test_SX150_AUD_012_"), oracle="50-digit decimal exp",
  positive_controls='values below the double limit back-transform to the 50-digit exp; an unbounded interval is not flagged as overflow: tests/test_v151_routes.py::test_SX150_AUD_012_back_transformation_uses_the_true_double_limit',
  red=SCR.format("routes") + "red_v150_241076d.txt", green=SCR.format("routes") + "green_candidate.txt", status=CC,
  decisions="INT-151-05", notes=N.format("ROUTES"))
D(id=AUDIT.format(13), kind="AUDIT_FINDING", area="MI display / export (mi/records.py, mi/results.py, GUI)",
  summary="Equivalence / noninferiority margin inference is absent from the standard display and export tables.",
  proposed="P2", actual="P2", rationale="the conclusion of the analysis is absent from every standard surface; the "
  "visible ordinary p invites 'non-significant = equivalent'", reproduction="round 2 probe: TOST p 1.578e-4, "
  "equivalent; tables showed only the ordinary difference (p 0.6397, 95 % CI) on 241076d",
  reachability="GUI Pooled Analyses result view, stored AnalysisResult tables, reports / exports",
  root_cause="display tables were written without the margin-specific results", root_cause_id="RC-MARGIN-DISPLAY",
  counted_as="NEW_DEFECT", adjacent="contrasts, marginal means, pairwise contrasts, predictions were not on the "
  "export path; delta grid margin decision (G5-N2)",
  fix="mi/records._extra_tables (margin test, contrasts, marginal means, pairwise, predictions) + "
      "mi/results.DISPLAY_TABLES; values unchanged; records without these fields display as in v1.5.0",
  tests=p(RO, "test_SX150_AUD_013_") + t(RG, "test_SX150_AUD_007_008_013_014_routes_through_the_gui"),
  oracle="SciPy t tails formatted through numfmt", red=SCR.format("routes") + "red_v150_241076d.txt",
  green=SCR.format("routes") + "green_candidate.txt; kit X151", tests_extra=X151, status=CC,
  positive_controls="a v1.5.0-sealed TOST / NI / marginal-means / prediction record verifies and displays (G5 part A)",
  notes=N.format("ROUTES"))
D(id=AUDIT.format(14), kind="AUDIT_FINDING", area="MI routes: ANOVA post-hoc adjustment (mi/routes.py, GUI)",
  summary="MI ANOVA accepts Tukey (declared refused) and always applies Holm whatever adjustment is selected.",
  proposed="P2", actual="P2", rationale="the user's selected method is silently substituted on a GUI path",
  reproduction="round 2 probe: prepare accepted adjust = tukey; bonferroni / none also gave Holm (241076d)",
  reachability="GUI: MI page option list (Holm / Tukey / Bonferroni / None)",
  root_cause="marginal_means had no adjustment parameter; prepare did not check the option",
  root_cause_id="RC-POSTHOC-ADJUST", counted_as="NEW_DEFECT", adjacent="ANCOVA (no pooled pairwise comparisons: note "
  "added); G5-N4 refusal text for other invalid values",
  fix="prepare refuses Tukey (mi.option.posthoc_tukey, new id); marginal_means(adjust=) Holm / Bonferroni / none; "
      "GUI offers exactly these", tests=p(RO, "test_SX150_AUD_014_") +
  t(RG, "test_SX150_AUD_007_008_013_014_routes_through_the_gui"), oracle="native R lm per completion, pool.scalar, "
  "p.adjust (tests/fixtures/v151/SX150-AUD-014)",
  positive_controls='Holm / Bonferroni / none adjustments equal R p.adjust on native fits: tests/test_v151_routes.py::test_SX150_AUD_014_native_R_selected_adjustment_matches_p_adjust',
  red=SCR.format("routes") + "red_v150_241076d.txt (" + N6 + ")", green=SCR.format("routes") +
  "green_candidate.txt; kit X151", tests_extra=X151, status=CC, notes=N.format("ROUTES"))
D(id=AUDIT.format(15), kind="AUDIT_FINDING", area="Educational R code: research design "
  "(export/edu_code_routes/design.py)",
  summary="Educational research-design code labelled EXACT prints recruitment / cluster counts that differ from the "
          "app (first arm only, attrition ignored).",
  proposed="P2", actual="P2", rationale="false exact-equivalence claim on planning numbers a user may copy into a "
  "protocol", reproduction="round 3-5 probe on 241076d: app recruited 180 (60 + 120), clusters 27; code 60 and 7 "
  "(teach/repro_base.json)", reachability="GUI Research Design page, code window 'Your analysis in R' (default tab)",
  root_cause="the generator wrote its own simplified recruitment lines instead of the app's rule",
  root_cause_id="RC-EDU-DESIGN", counted_as="NEW_DEFECT",
  adjacent="linear n search bounded; plot limited to 200 sizes; app rounding at boundaries: SX151-TEACH-A01",
  fix="export/edu_code_routes/design.py arms_at / recruit / clusters / plan_at in exact whole-number form; status "
      "downgraded when R double arithmetic cannot be exact",
  tests=p(TD, "test_SX150_AUD_015_"), oracle="each script run in a fresh Rscript --vanilla; native R power functions; "
  "fractions.Fraction arithmetic (tests/fixtures/v151/SX150-AUD-015)",
  red="evidence/work/evid_extra/aud015/base_241076d.json (native: the v1.5.0 script run in a fresh Rscript prints "
  "60 recruited / 7 clusters for two groups, oracle 180 / 27; 199 / 24 for the ANOVA, oracle 201 / 30, labelled "
  "EXACT_EQUIVALENT); " + SCR.format("teach") + "design_red.txt (40 failed / 2 passed, with A01; the main test is red "
  "only through the v1.5.1 helper plan_at)",
  positive_controls='minimum n and power unchanged (inherited tests/test_v150_rcode_routes.py::test_R04_V15_PF15_design_route_minimal_n_and_power); analysable n in fresh R equals the app: tests/test_v151_teach_design.py::test_SX150_AUD_015_edu_design_reproduces_full_recruitment_plan_in_fresh_R',
  green=SCR.format("teach") + "design_green.txt (42 passed); evidence/work/evid_extra/aud015/cand_86f4f34.json "
  "(fresh Rscript equals the oracle in both designs); kit X151", tests_extra=X151, status=CC,
  notes=N.format("TEACH"))
D(id=AUDIT.format(16), kind="AUDIT_FINDING", area="Teaching simulation SIM11 (teaching_library/simulate.py)",
  summary="SIM11 labels the adjustable interval 'ci90' at every alpha.", proposed="P2", actual="P3",
  rationale="a wrong label in a teaching display; numbers and decisions were correct; nothing stored depends on it",
  reproduction="seed 7, alpha 0.05 / 0.10 / 0.20 all keys ci90_* (levels 90 / 80 / 60 %) on 241076d",
  reachability="GUI Teaching Studio, Simulations, SIM11 with a non-default alpha",
  root_cause="fixed key names for a level that depends on alpha", root_cause_id="RC-SIM11-LABEL",
  counted_as="NEW_DEFECT", adjacent="alpha = 0.5 gave a zero-width interval (now refused); title / scope label",
  fix="ci_low / ci_high + ci_level, dynamic labels, alpha < 0.5, title 'Equivalence (TOST) vs a non-significant test'",
  tests=p(TS, "test_SX150_AUD_016_"), oracle="native R t.test(var.equal = TRUE, conf.level = 1 - 2 alpha) on the "
  "same seeded sample", red=SCR.format("teach") + "sim_red.txt (42 failed, with AUD-017; " + N6 + ")",
  positive_controls='same seed gives identical decisions and interval values (only labels changed): tests/test_v151_teach_sim.py::test_SX150_AUD_016_sim11_decisions_unchanged_positive_control (also asserts a new key, so it is red on v1.5.0)',
  green=SCR.format("teach") + "sim_green.txt (42 passed); kit X151", tests_extra=X151, status=CC,
  decisions="INT-151-05", notes=N.format("TEACH"))
D(id=AUDIT.format(17), kind="AUDIT_FINDING", area="Teaching simulation SIM10 (teaching_library/simulate.py)",
  summary="SIM10 states an unconditional complete-case bias that is invalid when rho = 0.", proposed="P3",
  actual="P3", rationale="incorrect teaching statement for some settings; numbers correct",
  reproduction="seed 7, 200 reps, rho 0, MAR: CC bias 0.0069 (MCSE 0.0059) with a 'biased' note (241076d)",
  reachability="GUI Teaching Studio, SIM10", root_cause="note text not conditional on mechanism / rho / strength",
  root_cause_id="RC-SIM10-CLAIM", counted_as="NEW_DEFECT", adjacent="lesson concept.missing_mechanisms (C04)",
  fix="sim10_notes() conditional statements; analytic expected_bias_complete_case reference; MC uncertainty note",
  tests=p(TS, "test_SX150_AUD_017_"), oracle="brentq + scipy quad on the normal density; simulated bias within 4.5 "
  "MCSE", red=SCR.format("teach") + "sim_red.txt", green=SCR.format("teach") + "sim_green.txt", positive_controls='none as a separate test: the SIM10 numerical engine is unchanged (note text only); the simulated bias agrees with the exact reference: tests/test_v151_teach_sim.py::test_SX150_AUD_017_sim10_expected_cc_bias_reference_and_mc_agreement', status=CC,
  notes=N.format("TEACH"))
D(id=AUDIT.format(18), kind="AUDIT_FINDING", area="Teaching report / p text (teaching_library/render.py, "
  "core/numfmt.py)",
  summary="Teaching reports print a malformed inequality 'p = < 1e-300'.", proposed="P3", actual="P3",
  rationale="malformed reported statistic in clinical / general styles; value correct",
  reproduction="fact_line(Fact(p = 0, log10_p = -400)) -> 'p = < 1e-300 (log10 p = -400.00)' on 241076d",
  reachability="GUI Teaching Studio result reports, teaching finder", root_cause="'p = {fmt_p()}' where fmt_p may "
  "return a bound", root_cause_id="RC-P-PHRASE", counted_as="NEW_DEFECT",
  adjacent="adjusted p, teaching_finder (3 sites), lesson X14 (C01), APA adjusted p (G5-N5)",
  fix="core.numfmt.p_phrase single authority, used by render.fact_line and teaching_finder",
  tests=p(TR, "test_SX150_AUD_018_"), oracle="pattern scan of every rendered lesson (126 x 4 levels) and report "
  "style; rule written in the test", red=SCR.format("teach") + "report_content_mi_red.txt (" + N6 + ")",
  positive_controls='ordinary p values render unchanged in every style: tests/test_v151_teach_report.py::test_SX150_AUD_018_positive_control_ordinary_p_unchanged',
  green=SCR.format("teach") + "report_content_mi_green.txt; kit X151", tests_extra=X151, status=CC,
  notes=N.format("TEACH"))
D(id=AUDIT.format(19), kind="AUDIT_FINDING", area="Precision (core/numfmt.py)",
  summary="A custom p floor is rounded into a false bound ('< 1e-10' for p = 1.4e-10 with floor 1.49e-10).",
  proposed="P3 provisional", actual="P4", rationale="not GUI-reachable (p_floor exists only in the validated API; the GUI "
  "persists mode / sig / max_sig / decimals / apply_to_exports)", reproduction="Policy(p_floor = 1.49e-10), "
  "p = 1.4e-10 -> '< 1e-10' on 241076d", reachability="API only",
  root_cause="the floor text was formatted (rounded) instead of exact", root_cause_id="RC-NUMFMT-BOUND",
  counted_as="NEW_DEFECT", adjacent="_bound_text stated a rounded reference level; reporting.fmt_p_text log tail",
  fix="numfmt._floor_text exact shortest round-trip text; _bound_text exact level; display only",
  tests=p(TR, "test_SX150_AUD_019_"), oracle="exact rational truth of the bound", red=SCR.format("teach") +
  "report_content_mi_red.txt", green=SCR.format("teach") + "report_content_mi_green.txt", positive_controls="default floor text '< 1e-300' unchanged (in-test control): tests/test_v151_teach_report.py::test_SX150_AUD_019_audit_counterexample_and_log_tail", status=CC,
  decisions="INT-151-05", notes=N.format("TEACH"))
D(id=AUDIT.format(20), kind="AUDIT_FINDING", area="MI set storage (mi/store.py)",
  summary="A user variable named row_id collides with the internal archive index: the set cannot be built.",
  proposed="P2 provisional", actual="P2", rationale="an approved capability is unavailable for a common variable name, "
  "with a misleading 'R unavailable' reason after the whole run", reproduction="round 3-5 probe on 241076d: "
  "ValueError cannot insert row_id, already exists (store/redgreen/auditor_reproduce_on_241076d.json); real mice run "
  "and GUI run fail the same way", reachability="GUI Missing Data & Imputation, Run",
  root_cause="the archive wrote the internal row ids as a column in the user column namespace",
  root_cause_id="RC-STORE-ROWID", counted_as="NEW_DEFECT",
  adjacent="completed() index name, R aliases (vNNN), pandas / pyarrow internal names, Unicode names: no collision",
  fix="new archive schema sx-mi-set/2 (row ids in their own member row_ids.bin); version-aware reader keeps "
      "schema 1 byte-identical (INT-151-01)",
  tests=p(ST, "test_SX150_AUD_020_") + t(SG, "test_SX150_AUD_020_021_gui_full_flow_with_reserved_user_names"),
  oracle="seeded generator + plain-Rscript native replay of the chains + direct zipfile / pyarrow reads + a genuine "
  "v1.5.0 project (tests/fixtures/v151/store_v150_format3)",
  red=SCR.format("store") + "red_v150_241076d.txt (40 tests: 34 failed + 4 errors / 2 passed, whole files)",
  green=SCR.format("store") + "green_candidate.txt (40 passed); kit X151", tests_extra=X151,
  positive_controls="older projects (v1.0 .. v1.4) open unchanged; v1.5.0 format-3 project keeps its archive bytes",
  status=CC, decisions="INT-151-01", residual="v1.5.0 cannot replay a set saved by v1.5.1 (typed mi.store.schema "
  "refusal, bytes kept)", notes=N.format("STORE"))
D(id=AUDIT.format(21), kind="AUDIT_FINDING", area="MI export (mi/store.py, educational MI code)",
  summary="The long export replaces a user .imp variable; a user .id raises.", proposed="P2", actual="P2",
  rationale="silent data loss in a consented export", reproduction="round 3-5 probe on 241076d: user .imp 11, 22 "
  "-> 1, 1, 2, 2; user .id -> ValueError", reachability="GUI Imputation Sets, Export (consented)",
  root_cause="fixed metadata names inserted into the user namespace", root_cause_id="RC-EXPORT-METANAMES",
  counted_as="NEW_DEFECT", adjacent="educational MI script / mice reserved names (SX151-STORE-ADJ-01); CSV formula "
  "guard unchanged", fix="store.export_metadata_names single authority (.sx_imp / .sx_id when taken); used by "
  "export_long, export_individual and the educational MI script; export record metadata_columns",
  tests=p(ST, "test_SX150_AUD_021_") + t(SG, "test_SX150_AUD_020_021_gui_full_flow_with_reserved_user_names"),
  oracle="seeded generator + native replay; fresh-R as.mids / with / pool vs the app's record (rel 1e-9)",
  red=SCR.format("store") + "red_v150_241076d.txt", green=SCR.format("store") + "green_candidate.txt; kit X151",
  tests_extra=X151, positive_controls="default exports byte-identical to v1.5.0 "
  "(default_export_bytes_v150_vs_candidate.txt)", status=CC, notes=N.format("STORE"))
D(id=AUDIT.format(22), kind="AUDIT_FINDING", area="MI storage status (mi/store.py, GUI)",
  summary="A damaged imputation set is reported as replayable until it is read.", proposed="P3 provisional",
  actual="P3", rationale="misleading status and an unhandled exception on a damaged project; no data change",
  reproduction="round 3-5 probe on 241076d: replay_status available: true for b'not a zip'; native damaged copies of "
  "a genuine v1.5.0 project show 'Replay: available'", reachability="GUI history view and set actions; API",
  root_cause="availability derived from 'archive bytes present', never from verification",
  root_cause_id="RC-STORE-VERIFY", counted_as="NEW_DEFECT", adjacent="Inspect / Export enabled for a damaged set "
  "(SX151-STORE-ADJ-02)", fix="replay_status verifies (bounded by ResourceLimits) before advertising; cached per "
  "archive; GUI shows 'Replay unavailable [mi.store.integrity]' and refuses actions",
  tests=p(ST, "test_SX150_AUD_022_") + p(SG, "test_SX150_AUD_022_"), oracle="genuine v1.5.0 project copies with "
  "independent byte mutations; zipfile / zlib behaviour checked directly", red=SCR.format("store") +
  "red_v150_241076d.txt", green=SCR.format("store") + "green_candidate.txt; kit X151", tests_extra=X151,
  positive_controls="intact copy verified and available; history kept and saved back byte-identically", status=CC,
  residual="SX151-KL-02 (project-table status column outside the trust root)", notes=N.format("STORE"))
D(id=AUDIT.format(23), kind="AUDIT_FINDING", area="MI archive reader (mi/store.py)",
  summary="A member CRC failure is not mapped to a typed refusal (raw BadZipFile).", proposed="P3", actual="P3",
  rationale="unhandled exception on a damaged archive; fails closed", reproduction="round 3-5 probe on 241076d: "
  "BadZipFile Bad CRC-32 for file 'manifest.json'; zlib.error, NotImplementedError, RuntimeError natively",
  reachability="GUI open / inspect / export of a damaged project; API",
  root_cause="only ZipFile() construction was guarded; member reads raised raw errors",
  root_cause_id="RC-STORE-CONTAINER", counted_as="NEW_DEFECT", adjacent="malformed member records (G5-N7)",
  fix="from_bytes _read_container maps CRC / truncation / decompression / method / encryption / header errors to "
      "mi.store.integrity; nothing partial kept",
  tests=p(ST, "test_SX150_AUD_023_"), oracle="Python zipfile / zlib read directly (each damaged archive really raises "
  "the stated low-level error)", red=SCR.format("store") + "red_v150_241076d.txt", green=SCR.format("store") +
  "green_candidate.txt", positive_controls='the undamaged archive reads and verifies (in-test control): tests/test_v151_store.py::test_SX150_AUD_023_damaged_zip_members_are_typed_refusals_with_no_partial_state', status=CC, notes=N.format("STORE"))
D(id="SX150-EVD-001", kind="AUDIT_FINDING", area="Public v1.5.0 evidence package (release packaging)",
  summary="The public v1.5.0 Evidence ZIP has malformed XML and nested manifest mismatches (27 / 39 in Q1 + Q2; 52 / "
          "64 over the whole asset).", proposed="P3 evidence", actual="P3",
  rationale="evidence integrity / packaging; no effect on application results; public-1 is privacy-clean but not "
  "machine-verifiable", reproduction="auditor evidence_probe.py on the released asset (1bef183b...): Q1 17 / 17 XML "
  "malformed, 24 mismatches; Q2 10 / 10, 15 (evid/redgreen/red_evidence_probe_public-1.json); strict verifier: 52 "
  "malformed XML, 64 manifest-line mismatches", reachability="release evidence only (no application route)",
  root_cause="release packaging bypassed the format-aware sanitizer authority: byte replacement in every text member, "
             "every nested ZIP re-compressed, manifests not re-issued, no format / manifest check",
  root_cause_id="RC-EVID-PACKAGING", counted_as="NEW_DEFECT", adjacent="suite_of_record full9 XML (8) and the "
  "predecessor Q1 (17): SX151-EVID-A01; runner README / binding report text (READ_TIME_NOTES R6)",
  fix="tools/sanitize_evidence_v151.py (format-aware redaction, re-issued manifests, ledger, strict verifier, typed "
      "refusals); public-2 derivative 01f93ea8... (not published; INT-151-06); read-time notes R1 - R10",
  tests=p(EV, "test_SX150_EVD_001_"), oracle="stdlib parse + hashlib + own JUnit count + plain identity scan + the "
  "probe's manifest rule at every depth; the reviewer's own verifier (p_evid.py)",
  red=SCR.format("evid") + "red_evidence_probe_public-1.json; red_strict_verify_public-1.txt; "
  "red_test_v151_evid_sanitizer.txt (1 passed / 10 errors: tool absent on 241076d)",
  green=SCR.format("evid") + "green_evidence_probe_public-2.json (0 / 0); green_strict_verify_public-2.txt; "
  "green_test_v151_evid_sanitizer.txt (11 passed)", positive_controls="identity members byte-identical to the "
  "originals; JUnit outcomes unchanged; adverse manifest control kept wrong", status=CC,
  stages=("EVID_PUBLIC2", "EVID_PACKAGE", "AI_REVIEW"), decisions="INT-151-06",
  residual="no byte verification of the private Q1 / Q2 originals is possible from public-2; the published v1.5.0 "
           "assets are unchanged", notes=N.format("EVID") + "; docs/v1.5.1/READ_TIME_NOTES_v1.5.0_records.md")

# ---- adjacent findings of the workstreams -------------------------------------------------------------------------
D(id="SX151-TEACH-A01", kind="ADJACENT_FINDING", area="Research design: app rounding (design/power.py, "
  "design/equivalence.py)",
  summary="The app's recruitment / n2 / cluster counts were one too large at exact whole-number boundaries "
          "(binary floating-point ceil: 21 / (1 - 0.3) -> 31).", proposed="-", actual="P3",
  rationale="one participant / cluster per arm too many or n2 one too large at exact boundaries (7,202 of 197,901 "
  "checked combinations); GUI-reachable", reproduction="21 / (1 - 0.3) = 30.000000000000004 -> 31 recruited; "
  "1.1 x 50 -> n2 56; 100 x 1.1 / 2 -> 56 clusters (241076d)", reachability="GUI Research Design page (attrition, "
  "ICC, allocation ratio inputs)", root_cause="math.ceil on binary floating-point products of entered decimals",
  root_cause_id="RC-DESIGN-ROUNDING", counted_as="NEW_DEFECT", adjacent="full reproducibility R scripts repeated the "
  "same expression (false self-check agreement)", fix="design/power.py entered / inflate / clusters_for / "
  "design_effect_exact / n2_exact; design/equivalence.py; R generators use whole-number forms",
  tests=p(TD, "test_SX151_TEACH_A01_"), oracle="fractions.Fraction arithmetic and hand values; fresh Rscript",
  red=SCR.format("teach") + "design_red.txt", green=SCR.format("teach") + "design_green.txt; kit X151",
  tests_extra=X151, status=CC, decisions="INT-151-04", residual="app numbers change at exact boundaries (disclosed); "
  "design reports are recomputed from their specification, nothing stored changes", notes=N.format("TEACH"))
D(id="SX151-TEACH-A02", kind="ADJACENT_FINDING", area="Teaching APA style (teaching_library/render.py)",
  summary="The teaching APA style rounded p onto / across .05 ('p = .050' for 0.0499996).", proposed="-",
  actual="P3", rationale="the shown p reads as not significant; the inference is unchanged",
  reproduction="render.apa_p(0.0499996) -> 'p = .050' (241076d)", reachability="GUI Teaching Studio reports (APA)",
  root_cause="fixed three-decimal rounding without a level-safe rule", root_cause_id="RC-APA-ROUNDING",
  counted_as="NEW_DEFECT", adjacent="analysis/interpret.py and analysis/teaching.py keep the inherited 'p = {p:.3f}' "
  "stored texts (INT-151-08)", fix="digits added until the shown value is on the same side of every conventional "
  "level", tests=p(TR, "test_SX151_TEACH_A02_"), oracle="exact side of each conventional level",
  red=SCR.format("teach") + "report_content_mi_red.txt", green=SCR.format("teach") + "report_content_mi_green.txt",
  status=CC, decisions="INT-151-08", residual="inherited stored interpretation texts unchanged (INT-151-08)",
  notes=N.format("TEACH"))
D(id="SX151-TEACH-C01", kind="ADJACENT_FINDING", area="Teaching content: crosscutting.X14",
  summary="Lesson X14 said 'evaluates to p = < 1e-300' where R returns exactly 0.", proposed="-", actual="P3",
  rationale="incorrect teaching statement (same p-phrase pattern as SX150-AUD-018)", reproduction="lesson text on "
  "241076d; native R returns 0", reachability="GUI Teaching Studio lesson X14 (mathematical)",
  root_cause="p rendered as '= <bound>' (p-phrase pattern)", root_cause_id="RC-P-PHRASE",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-018", fix="lesson text corrected; kinds of p_naive / p_cancel -> estimate "
  "(shows 0); version 2", tests=t(TC, "test_SX151_TEACH_C01_X14_underflow_example_states_what_R_returns"),
  oracle="native R", red=SCR.format("teach") + "report_content_mi_red.txt", green=SCR.format("teach") +
  "report_content_mi_green.txt", status=CC, notes=N.format("TEACH"))
D(id="SX151-TEACH-C02", kind="ADJACENT_FINDING", area="Teaching content: exercise exr.P04.domain",
  summary="Exercise premise false (p0 0.05 vs p1 0.10 gives n = 185 and no sparse-event warning).", proposed="-",
  actual="P3", rationale="an exercise whose stated premise does not hold (proposed severity)",
  reproduction="independent normal-approximation scan on 241076d content", reachability="GUI Teaching Studio exercise",
  root_cause="authored numeric premise not checked", root_cause_id="RC-CONTENT-C02", counted_as="NEW_DEFECT",
  fix="p1 = 0.15 (n = 53, 2.65 events, the app warns), design stated",
  tests=t(TC, "test_SX151_TEACH_C02_P04_domain_exercise_premise_holds"), oracle="independent normal-approximation "
  "scan", red=SCR.format("teach") + "report_content_mi_red.txt", green=SCR.format("teach") +
  "report_content_mi_green.txt", status=CC, notes=N.format("TEACH"))
D(id="SX151-TEACH-C03", kind="ADJACENT_FINDING", area="Teaching content: exercise exr.nonsig_equiv.outcomes",
  summary="Exercise intervals impossible together (90 % CI -0.9 .. 1.7 with 95 % CI -1.1 .. 1.9).", proposed="-",
  actual="P3", rationale="internally inconsistent teaching numbers (proposed severity)", reproduction="width ratio "
  "1.154 < 1.1916 (241076d content)", reachability="GUI Teaching Studio exercise",
  root_cause="authored interval pair not derived from one estimate / SE", root_cause_id="RC-CONTENT-C03",
  counted_as="NEW_DEFECT", fix="95 % CI -1.15 .. 1.95; key unchanged",
  tests=t(TC, "test_SX151_TEACH_C03_nonsig_equiv_exercise_intervals_are_consistent"), oracle="normal quantile ratio",
  red=SCR.format("teach") + "report_content_mi_red.txt", green=SCR.format("teach") + "report_content_mi_green.txt",
  status=CC, notes=N.format("TEACH"))
D(id="SX151-TEACH-C04", kind="ADJACENT_FINDING", area="Teaching content: concept.missing_mechanisms",
  summary="Unconditional 'both complete-case and standard MI are biased' under MNAR (advanced level).",
  proposed="-", actual="P3", rationale="same unconditional-bias pattern as SX150-AUD-017",
  reproduction="lesson text on 241076d", reachability="GUI Teaching Studio lesson",
  root_cause="bias statement not conditional on the setting", root_cause_id="RC-SIM10-CLAIM",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-017", fix="conditional wording",
  tests=t(TC, "test_SX151_TEACH_C04_missing_mechanisms_mnar_claim_is_conditional"), oracle="text rule in the test",
  red=SCR.format("teach") + "report_content_mi_red.txt", green=SCR.format("teach") + "report_content_mi_green.txt",
  status=CC, notes=N.format("TEACH"))
D(id="SX151-TEACH-C05", kind="ADJACENT_FINDING", area="Teaching content: method.C39",
  summary="The regulatory bound side was stated for higher-is-better only.", proposed="-", actual="P3",
  rationale="incomplete / misleading teaching statement for lower-is-better (proposed severity)",
  reproduction="lesson text on 241076d", reachability="GUI Teaching Studio lesson C39 (intermediate)",
  root_cause="direction-specific statement", root_cause_id="RC-CONTENT-C05", counted_as="NEW_DEFECT",
  fix="both directions stated", tests=t(TC, "test_SX151_TEACH_C05_C39_regulatory_bound_side_depends_on_direction"),
  oracle="text rule in the test", red=SCR.format("teach") + "report_content_mi_red.txt",
  green=SCR.format("teach") + "report_content_mi_green.txt", status=CC, notes=N.format("TEACH"))
D(id="SX151-TEACH-C06", kind="ADJACENT_FINDING", area="Teaching content: mi.MI03 (V150-PF17-01 guidance)",
  summary="Lesson MI03 implied that including the product term avoids PMM interaction attenuation.", proposed="-",
  actual="P4", rationale="guidance for the known limitation V150-PF17-01; not a code defect",
  reproduction="lesson text on 241076d vs PF17 results (coverage 85.6 % with the passive product term)",
  reachability="GUI Teaching Studio lesson MI03", root_cause="PMM known limitation not reflected in the lesson",
  root_cause_id="RC-PMM-LIMITATION", counted_as="SAME_ROOT_CAUSE_AS:V150-PF17-01",
  fix="all four levels state that PMM can leave an interaction attenuated even with the product term",
  tests=t(TC, "test_SX151_TEACH_C06_MI03_pmm_interaction_attenuation_with_product_term"),
  oracle="PF17 calibration results (docs/v1.5.0/pf17/PF17_RESULTS.md)", red=SCR.format("teach") +
  "report_content_mi_red.txt", green=SCR.format("teach") + "report_content_mi_green.txt", status=CC,
  decisions="OWN-150-10", notes=N.format("TEACH"))
D(id="SX151-STORE-ADJ-01", kind="ADJACENT_FINDING", area="Educational MI code (export/edu_code_routes/rsafe.py, mi.py)",
  summary="The educational MI script passed a user column .imp / .id to mice, whose own long / plot data use those "
          "names (densityplot fails).", proposed="-", actual="P3", rationale="the exported script fails in R for "
  "such data; no wrong number", reproduction="native run on 241076d: 'factor level [3] is duplicated'",
  reachability="Code & Audit / educational code export for data with .imp / .id columns",
  root_cause="fixed metadata names in the user namespace", root_cause_id="RC-EXPORT-METANAMES",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-021", fix="rsafe.Names(syntactic_only=True) aliases MICE_RESERVED "
  "{.imp, .id}; scripts for other data byte-identical",
  tests=t(ST, "test_SX150_AUD_021_educational_code_pools_the_collision_free_long_export_in_fresh_r"),
  oracle="fresh Rscript", red=SCR.format("store") + "red_v150_241076d.txt", green=SCR.format("store") +
  "green_candidate.txt", status=CC, notes=N.format("STORE"))
D(id="SX151-STORE-ADJ-02", kind="ADJACENT_FINDING", area="MI GUI set actions (gui/pages/missing_data.py)",
  summary="Inspect / Export stayed enabled for a set whose archive does not verify; clicking raised uncaught.",
  proposed="-", actual="P3", rationale="unhandled exception on a damaged project (part of the 022 / 023 behaviour)",
  reproduction="native damaged copies of a v1.5.0 project (241076d)", reachability="GUI Imputation Sets",
  root_cause="availability not derived from verification", root_cause_id="RC-STORE-VERIFY",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-022", fix="verified-only actions; inspect() / export_set() refuse with "
  "the reason", tests=p(SG, "test_SX150_AUD_022_"), oracle="byte-mutated genuine project copies",
  red=SCR.format("store") + "red_v150_241076d.txt", green=SCR.format("store") + "green_candidate.txt", status=CC,
  notes=N.format("STORE"))
D(id="SX151-POOL-A01", kind="ADJACENT_FINDING", area="MI pooling: Barnard-Rubin df (mi/pooling.py)",
  summary="A huge finite complete-data df (1e200 .. 1e300) gave status ok with df / p = NaN (inf / inf).",
  proposed="-", actual="P3", rationale="silent NaN on a status-ok record (native mice also gives NaN); API boundary, "
  "no route was shown to produce such a df; disclosed in the release notes (G5 part A)",
  reproduction="pool_scalar with dfcom 1e200 / 1e300 -> df NaN on 241076d; candidate df 60.5 / 6.125",
  reachability="API boundary (pooled helpers)", root_cause="nu_obs overflow: inf / inf in the Barnard-Rubin df",
  root_cause_id="RC-POOL-RANGE", counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-003",
  fix="the df expression divided through (exact limit)",
  tests=t(MP, "test_SX150_AUD_003_adjacent_nu_obs_overflow_and_riv_overflow_give_exact_values_not_nan"),
  oracle="exact rationals (oracle_exact.py)", red=SCR.format("mcar") + "red_test_v151_mcar_pooling.txt",
  green=SCR.format("mcar") + "green_test_v151_mcar_pooling.txt", status=CC, notes=N.format("MCAR") + " (AUD-003 "
  "adjacent 1); evidence/work/review/G5_partA_report.md (AUD-003)")
D(id="SX151-POOL-A02", kind="ADJACENT_FINDING", area="MI pooling: FMI / riv / between variance (mi/pooling.py)",
  summary="riv overflow gave FMI NaN; b or t overflow gave status ok with NaN lambda / df / p; riv inf made the "
          "record non-JSON; the 'identical estimates' note was shown when b merely underflowed.", proposed="-",
  actual="P3", rationale="NaN or non-serialisable values on a status-ok record at range boundaries",
  reproduction="subnormal ubar; estimates ~1e200 apart (241076d)", reachability="API boundary",
  root_cause="pooling intermediates outside the binary64 range", root_cause_id="RC-POOL-RANGE",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-003", fix="FMI from identical algebra; typed nonestimable / "
  "not_representable; riv spelled 'Inf' in to_dict; note decided from the estimates",
  tests=t(MP, "test_SX150_AUD_003_adjacent_nu_obs_overflow_and_riv_overflow_give_exact_values_not_nan",
          "test_SX150_AUD_003_adjacent_between_variance_overflow_is_typed_not_nan",
          "test_SX150_AUD_003_exact_zero_b_and_underflowed_b_are_reported_differently"),
  oracle="exact rationals; native mice", red=SCR.format("mcar") + "red_test_v151_mcar_pooling.txt",
  green=SCR.format("mcar") + "green_test_v151_mcar_pooling.txt", status=CC, notes=N.format("MCAR") +
  " (AUD-003 adjacent 2 - 5)")
D(id="SX151-POOL-A03", kind="ADJACENT_FINDING", area="MI pooling: raising arithmetic (mi/pooling.py)",
  summary="math.fsum / ** raised OverflowError in pool_scalar, pool_vector, d2, the deep t tail with a huge finite "
          "df and the Reiter expression; D1 with infinite dfcom and tiny r overflowed.", proposed="-", actual="P3",
  rationale="crashes at numerical boundaries (pool_scalar reachable with a huge finite df and |stat| > ~38)",
  reproduction="Q = [1e308, 1e308]; log_p_t(50, df = 1e100); d1 infinite dfcom tiny r (241076d)",
  reachability="API boundary; pooled routes at extreme values", root_cause="Python ** / fsum raise where binary64 "
  "gives inf", root_cause_id="RC-POOL-RAISE", counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-010",
  fix="products instead of **; typed not_representable", tests=t(
      MP, "test_SX150_AUD_003_adjacent_fsum_intermediate_overflow_is_typed",
      "test_SX150_AUD_003_adjacent_deep_tail_with_huge_finite_df_no_OverflowError",
      "test_SX150_AUD_010_adjacent_D1_infinite_dfcom_tiny_r_overflow"),
  oracle="R log(2) + pt(-50, 1e100, log.p = TRUE); mitml .D1", red=SCR.format("mcar") +
  "red_test_v151_mcar_pooling.txt", green=SCR.format("mcar") + "green_test_v151_mcar_pooling.txt", status=CC,
  notes=N.format("MCAR") + " (AUD-003 adjacent 6 - 8, AUD-010 adjacent)")
D(id="SX151-COV-A01", kind="ADJACENT_FINDING", area="MI pooling: covariance validation (mi/pooling.py)",
  summary="v1.5.0 refused 102 of 688 valid route covariances (HC0 / HC3 sandwich, multinom with collinear "
          "predictors) as asymmetric.", proposed="-", actual="P3", rationale="false refusal with a misleading reason "
  "on GUI-reachable pooled routes (robust-SE or multinomial regression with strongly correlated predictors)",
  reproduction="AUD004_route_matrices_base.txt (241076d)", reachability="GUI pooled analyses",
  root_cause="unit-dependent symmetry rule", root_cause_id="RC-COV-SYMMETRY",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-004", fix="correlation-scale rule (INT-151-02): 0 / 688 refused",
  tests=t(MP, "test_SX150_AUD_004_valid_route_covariances_from_R_are_accepted"), oracle="688 covariances from native "
  "R (tests/fixtures/v151/SX150-AUD-004)", red=SCR.format("mcar") + "AUD004_route_matrices_base.txt",
  green=SCR.format("mcar") + "AUD004_route_matrices_candidate.txt", status=CC, decisions="INT-151-02",
  notes=N.format("MCAR"))
D(id="SX151-POOL-OBS-01", kind="OBSERVATION", area="MI pooling: D2 riv (mi/pooling.py)",
  summary="D2's riv from square roots of huge, nearly equal statistics (1e300) is ill-conditioned (exact 4.1e267, "
          "app and native mice 5.0e268).", proposed="-", actual="P4", rationale="identical to native mice; not an "
  "overflow; a difference form would change pinned PF06 arithmetic", reproduction="mcar workstream probe",
  reachability="API boundary", root_cause="cancellation in sqrt differences (inherited mice algorithm)",
  root_cause_id="RC-D2-RIV", counted_as="OBSERVATION", fix="not changed (proposed for a later release / owner "
  "choice)", tests=[], oracle="exact 60-digit algebra", red="", green="", status="OPEN", notes=N.format("MCAR"))
D(id="SX151-EVID-A01", kind="ADJACENT_FINDING", area="Public v1.5.0 evidence: audit count scope",
  summary="The auditor's evidence probe selects only members named '/qualification/SX_F150_Q*' (name filter): its "
          "27 / 39 counts cover Q1 + Q2; the whole asset has 52 malformed XML (also suite_of_record full9 8, "
          "predecessor Q1 17) and 64 manifest-line mismatches (incl. 1 deliberate adverse control).", proposed="-",
  actual="P4", rationale="count deviation of the audit evidence, same packaging root cause; no separate defect",
  reproduction="strict verifier over public-1 (evid/redgreen/red_strict_verify_public-1.txt); confirmed by the G5 "
  "part A reviewer", reachability="release evidence only", root_cause="as SX150-EVD-001",
  root_cause_id="RC-EVID-PACKAGING", counted_as="SAME_ROOT_CAUSE_AS:SX150-EVD-001", fix="public-2 repairs every "
  "depth (0 malformed, 0 undeclared mismatches)", tests=t(EV, "test_SX150_EVD_001_oracle_detects_v150_packager_defect"),
  oracle="strict verifier and the reviewer's p_evid.py", red=SCR.format("evid") + "red_strict_verify_public-1.txt",
  green=SCR.format("evid") + "green_strict_verify_public-2.txt", status=CC,
  stages=("EVID_PUBLIC2", "EVID_PACKAGE", "AI_REVIEW"), notes=N.format("EVID"))

D(id="SX151-EVID-A02", kind="OBSERVATION", area="Release packaging: tools/sanitize_evidence_v151.py (deviation)",
  summary="packaging tool corrected after the build commit; the tool version used is recorded in every "
          "SANITIZATION.json and the corrected tool is tools/sanitize_evidence_v151.py on dev/v151 after the build "
          "commit (66eb2c7, fb886bf; the release tag is on the build commit 2d8f5fd, whose tool is 1.0.0); nine evidence members that carry synthetic privacy samples by design "
          "(sanitizer test logs, reviewers' sanitizer probes, the tool source and two review reports: "
          "work/fable_diff/REPORT.md and work/fable_records/REPORT.md, whose findings are carried in this register) "
          "are kept in a private-only supplement and listed with SHA-256 in EXCLUDED_SYNTHETIC_SAMPLES.txt",
  proposed="-", actual="P4", rationale="process deviation, no product change: the public runner derivative was "
  "refused because historical manifest copies (historical_docs/F140, F150) list paths relative to the historical "
  "runner root (missing entries also present in the original) and were re-issued after redaction, so the "
  "same-bytes rule could not declare them",
  reproduction="mk_release_v151.py on 2d8f5fd: SX-EVID-DERIVATIVE-INVALID (manifest missing lines)",
  reachability="release packaging only", root_cause="pre-existing-problem rule required byte-identical manifest "
  "members also for missing-entry problems", root_cause_id="RC-EVID-PACKAGING",
  counted_as="OBSERVATION", fix="tool 1.0.1: a 'manifest missing' problem present with identical text in the "
  "original is declared pre-existing (re-issue never adds or removes listed paths); privacy hits never declarable; "
  "mismatch / parse errors keep the same-bytes rule; in Python source an address-shaped match followed by '(' is the "
  "matrix-multiplication operator ('@' before a numpy call in inherited runner scripts), not an e-mail address; the source zip "
  "of the build commit carries tool 1.0.0",
  tests=p(EV, "test_SX151_EVID_A02_"), oracle="hashlib per manifest line; negative control (a new missing entry "
  "still refuses)", red=SCR.format("fix") + "evid_a02_red_tool_1.0.0.txt", green=SCR.format("fix") +
  "evid_a02_green_tool_1.0.1.txt", status="CLOSED", stages=("EVID_PACKAGE", "AI_REVIEW"), notes=N.format("EVID"),
  decisions="OWN-151-06", residual="owner conditional acceptance (OWN-151-06, 2026-12-14): conditions (tool identity "
  "published, public derivatives independently verified, build source distinguished from post-build tooling) "
  "outstanding / partial: decision_register_v1.5.1.csv row SX151-EVID-A02")

# ---- G5 part A review findings (fresh-context reviewer on c26acd8; fixed in 86f4f34) -------------------------------
FIXR = SCR.format("fix") + "red_c26acd8_test_v151_fix.txt (191 failed / 121 passed); red_241076d_test_v151_fix.txt " \
                           "(194 failed / 118 passed)"
FIXG = SCR.format("fix") + "green_test_v151_fix.txt (312 passed)"
D(id="G5-N1", kind="REVIEW_FINDING", area="MI pooling: D1 Reiter df domain (mi/pooling.py, mi/records.py)",
  summary="The Reiter df was returned in the c2 <= 0 region (erratic, anti-conservative: df2 16117 against v* "
          "8.46); only results <= 0 were refused.", proposed="P3 (reviewer)", actual="P3",
  rationale="inherited method-domain defect on finite-df D1 tests; owner decision OWN-151-03",
  reproduction="review probes p_reiter.py / p_reiter2.py on c26acd8 and 241076d", reachability="finite-df D1 joint "
  "/ term tests (GUI pooled analyses, records, exports)", root_cause="Reiter expression evaluated outside its "
  "derivation domain", root_cause_id="RC-REITER-DOMAIN", counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-006",
  fix="reiter_domain refusal whenever c2 <= 0 (incl. r = 0, dfcom <= 5); a withheld test states its reason on the "
      "display", tests=p(FX, "test_G5_N1_"), oracle="exact rational Reiter expression and domain in the test",
  red=FIXR, green=FIXG, status=CC, decisions="OWN-151-03", notes=N.format("FIX"))
D(id="G5-N2", kind="REVIEW_FINDING", area="MI sensitivity display (mi/results.py, GUI)",
  summary="Delta grids on equivalence / noninferiority routes did not show each scenario's margin decision.",
  proposed="P3 (reviewer)", actual="P3", rationale="a flip of the equivalence decision inside the grid was invisible",
  reproduction="review probe p_sens.py on c26acd8", reachability="GUI delta grid on a TOST / NI analysis, stored "
  "tables, exports", root_cause="margin-specific results absent from a standard display table",
  root_cause_id="RC-MARGIN-DISPLAY", counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-013", fix="additive columns 'margin "
  "decision' / 'differs from reference delta' and margin_summary() (INT-151-03)", tests=p(FX, "test_G5_N2_"),
  oracle="Rubin / Barnard-Rubin + SciPy tails in the test", red=FIXR, green=FIXG, status=CC, decisions="INT-151-03",
  notes=N.format("FIX"))
D(id="G5-N3", kind="REVIEW_FINDING", area="MI: Little's MCAR test (mi/mcar.py)",
  summary="Valid data beyond about 1e+-154 were refused (standardization overflow / underflow).", proposed="P4 "
  "(reviewer)", actual="P4", rationale="typed refusal, never a wrong number; extreme scales only",
  reproduction="review probe p_numeric.py mcar_huge_1e200 / mcar_tiny_1e-200 on c26acd8", reachability="GUI MCAR "
  "test at extreme scales", root_cause="scale handling not invariant at extreme magnitudes (residual of the AUD-001 "
  "fix)", root_cause_id="RC-MCAR-SCALE", counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-001",
  fix="power-of-two prescaling (_pow2); mu / Sigma withheld when not representable", tests=p(FX, "test_G5_N3_"),
  oracle="invariance under exact power-of-two scaling; native V15-PF02 value", red=FIXR, green=FIXG, status=CC,
  residual="|x| near 1e308 with opposite signs still refused (typed)", notes=N.format("FIX"))
D(id="G5-N4", kind="REVIEW_FINDING", area="MI routes: ANOVA adjustment text (mi/routes.py)",
  summary="The MI ANOVA refusal named Tukey for any invalid adjustment ('BH', 'sidak').", proposed="P4 (reviewer)",
  actual="P4", rationale="wrong refusal text on API / replay; the GUI offers only valid values",
  reproduction="review probe p_routes.py aud014_prepare_BH on c26acd8", reachability="API / replay of a spec",
  root_cause="residual of the AUD-014 fix", root_cause_id="RC-POSTHOC-ADJUST",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-014", fix="tukey keeps the refusal; other values -> invalid / "
  "posthoc_adjust without a capability id", tests=p(FX, "test_G5_N4_"), oracle="production option list",
  red=FIXR, green=FIXG, status=CC, notes=N.format("FIX"))
D(id="G5-N5", kind="REVIEW_FINDING", area="Teaching report APA style (teaching_library/render.py)",
  summary="APA style printed the adjusted p as '< 1e-300'.", proposed="P4 (reviewer)", actual="P4",
  rationale="style inconsistency; value correct", reproduction="review probe p_teach.py aud018_apa7 on c26acd8",
  reachability="GUI Teaching Studio reports (APA)", root_cause="p-phrase site not following the style",
  root_cause_id="RC-P-PHRASE", counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-018", fix="apa_p for the adjusted p in apa7",
  tests=p(FX, "test_G5_N5_"), oracle="APA 7 rule written in the test", red=FIXR, green=FIXG, status=CC,
  notes=N.format("FIX"))
D(id="G5-N6", kind="OBSERVATION", area="Red evidence record",
  summary="Some red-on-241076d results are AttributeError from the missing new API, not behavioural (3 of 12 X151 "
          "checks, 4 of 38 route tests).", proposed="P4 (reviewer, evidence)", actual="P4",
  rationale="evidence wording; the reviewer's baseline probes show each defect behaviourally",
  reproduction="integ red_x151_on_241076d.txt", reachability="evidence only", root_cause="red tests call new API",
  root_cause_id="RC-RED-EVIDENCE", counted_as="OBSERVATION", fix="stated in the Test register red_evidence of "
  "SX150-AUD-007 / -014 / -016 / -018", tests=[], oracle="", red="", green="", status="CLOSED",
  notes="evidence/work/review/G5_partA_report.md section 2")
D(id="G5-N7", kind="REVIEW_FINDING", area="MI archive reader (mi/store.py)",
  summary="A broad exception catch (KeyError / TypeError / AttributeError) could report a programming error as "
          "mi.store.integrity.", proposed="P4 (reviewer)", actual="P4", rationale="fails closed; code quality",
  reproduction="code review of c26acd8", reachability="none (fails closed)", root_cause="residual of the AUD-023 fix",
  root_cause_id="RC-STORE-CONTAINER", counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-023", fix="member records validated "
  "explicitly; programming errors no longer caught", tests=p(FX, "test_G5_N7_"), oracle="malformed member records "
  "built in the test", red=FIXR, green=FIXG, status=CC, notes=N.format("FIX"))

# ---- findings of the independent fresh-context audits of 86f4f34 (2026-12-14; fixed before the refreeze) ---------------
P2T = T.format("pool2")
FA = "independent findings-closure audit (fresh context, 2026-12-14; evidence/work/fable_audit/REPORT.md)"
FD = "independent diff review (fresh context, 2026-12-14; evidence/work/fable_diff/REPORT.md)"
FR = "independent release-records review (fresh context, 2026-12-14; evidence/work/fable_records/REPORT.md)"
POOL2_RED = (SCR.format("fix") + "pool2_red_v150_241076d.txt (148 failed / 189 passed); pool2_red_cand_86f4f34.txt "
             "(144 failed / 193 passed: 86 ValueError, 15 NaN, 34 wrong finite F log p, 3 R01 +inf df, 6 F7)")
POOL2_GREEN = SCR.format("fix") + "pool2_green_fix.txt (337 passed); pool2_existing_a..d.txt (changed modules' suites)"
FIXN = N.format("FIX") + " (Fable audit fixes, pre-refreeze)"
D(id="SX151-POOL-F1", kind="REVIEW_FINDING", area="MI pooling: deep t / F tails (mi/pooling.py)",
  summary="Deep t / F upper tails: untyped ValueError (math domain error) for very large statistics, NaN for z beyond "
          "about 1.3e154, and a finite but wrong log p for F >= 1e10 (too small by up to ~680 nats; F = 1e300 on (1, 2): "
          "-1371.6 instead of -690.8). p itself underflows to 0, so only log p (shown as log10 p) was wrong.",
  proposed="P3 (reviewer F-1 / diff F3)", actual="P3", rationale="crash of a pooled route on finite input and a silently "
  "wrong reported log10 p in the deep tail; inherited from v1.5.0; no ordinary-range value affected",
  reproduction="pool_scalar([2, 2+1e-14, 2-1e-14, 2, 2], [1e-26]*5, 98) -> ValueError on 241076d and 86f4f34; grid "
  "against native R pt / pf (log upper tail)", reachability="pooled t / F routes with extreme statistics; D1 / D2 via "
  "log_p_f", root_cause="tail integral evaluated over a guessed decay length (1 / z for t, ~2 / d1 for F) instead of "
  "the true first-order decay length; z^2, d1 x / d2 formed in the double range",
  root_cause_id="RC-POOL-DEEP-TAIL", counted_as="NEW_DEFECT", adjacent="chi-square deep tail (continued fraction) and "
  "normal (log_ndtr) unaffected; D1 / D2 use log_p_f (fixed)",
  fix="mi/pooling.py _log_tail_integral(log_ratio, scale) with the exact first-order decay length and the substitution "
      "t = scale (e^u - 1); _log_sf_t_deep / _log_sf_f_deep in the scaled variable with _log1p_exp; log_p_t(+-inf) exact "
      "limit; body of the distributions unchanged",
  tests=p(P2T, "test_SX151_POOL_F1_"), oracle="native R 4.6.2 pt / pf log upper tail (tests/fixtures/v151/pool2, "
  "generated by R only); closed forms for df = 1 (Cauchy) and df = 2", red=POOL2_RED, green=POOL2_GREEN,
  positive_controls=f"body of the distributions unchanged: {P2T}::test_SX151_POOL_F1_positive_control_body_unchanged",
  status=CC, notes=FIXN + "; " + FA + " F-1; " + FD + " F3")
D(id="SX151-POOL-R01", kind="REVIEW_FINDING", area="MI pooling: Barnard-Rubin df (mi/pooling.py)",
  summary="Residual window of SX151-POOL-A01: for a complete-data df of about 0.7e154 - 1.9e154 the Barnard-Rubin df "
          "was +inf (status ok, normal reference: p 1.8e-05 instead of 6.2e-05).", proposed="P3 (reviewer, record)",
  actual="P4", rationale="not reachable from a real analysis; the record claimed the huge-df case corrected without "
  "residual", reproduction="pool_scalar m = 5, dfcom 1.3e154 -> df +inf on 241076d and 86f4f34",
  reachability="API boundary (pooled helpers)", root_cause="(m - 1) * nu_obs overflowed while nu_obs was finite; the "
  "divided-through form was used only when nu_obs itself overflowed", root_cause_id="RC-POOL-RANGE",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-003", fix="barnard_rubin_df uses the divided-through expression whenever "
  "the product overflows; ordinary inputs keep the inherited expression bit for bit",
  tests=p(P2T, "test_SX151_POOL_R01_"), oracle="exact Fraction Barnard-Rubin df at 11 complete-data df from 5 to "
  "1.7e308", red=POOL2_RED, green=POOL2_GREEN, positive_controls=f"{P2T}::test_SX151_POOL_R01_positive_control_"
  "ordinary_df_bit_identical_to_inherited_formula", status=CC, notes=FIXN + "; " + FR + " R-01")
D(id="SX151-POOL-F7", kind="REVIEW_FINDING", area="MI pooling / routes: extreme or non-numeric statistics "
  "(mi/pooling.py, mi/routes.py)",
  summary="An infinite statistic (subnormal se) gave status ok with p = NaN; D2 at r near the double maximum gave "
          "F_untruncated = -inf; non-numeric D2 statistics (None, 'NA') and a missing stat_df raised TypeError.",
  proposed="P4 (reviewer F-7)", actual="P4", rationale="none reachable from real fits; status-ok NaN and untyped "
  "errors at the API boundary", reproduction="pool_scalar([1e150]*2, [5e-324]*2, 1); d2([0, 1.7e308], 1); "
  "d2 with None; routes._assemble_d2 with stat_df None (86f4f34)", reachability="API boundary",
  root_cause="non-representable or non-numeric statistics not mapped to typed results; (m+1)/(m-1) r formed in the "
  "double range", root_cause_id="RC-POOL-EXTREME-INPUT", counted_as="NEW_DEFECT",
  fix="typed nonestimable / not_representable for an infinite statistic; D2 untruncated F divided through; "
      "non-numeric statistics and missing stat_df typed invalid / nonfinite",
  tests=p(P2T, "test_SX151_POOL_F7_"), oracle="Fraction (exact -7/3 for d2([0, 1.7e308], 1)); typed-refusal contract",
  red=POOL2_RED, green=POOL2_GREEN, positive_controls="ordinary pooling unchanged (pool2_existing_a..d: pf06, "
  "mcar_pooling, v151_fix, routes suites)", status=CC, residual="SX151-POOL-OBS-02",
  notes=FIXN + "; " + FA + " F-7")
D(id="SX151-POOL-OBS-02", kind="OBSERVATION", area="MI pooling: stored matrices (mi/pooling.py VectorPool.to_dict)",
  summary="VectorPool.to_dict() can still carry a float inf inside the B / T matrices for inputs at the 1e308 scale.",
  proposed="P4 (reviewer F-7)", actual="P4", rationale="changing matrix entries to 'Inf' strings would alter the stored "
  "record shape; unreachable from real fits", reproduction=FA + " F-7", reachability="API boundary",
  root_cause="as SX151-POOL-F7 (representability of stored matrices)", root_cause_id="RC-POOL-EXTREME-INPUT",
  counted_as="OBSERVATION", fix="not changed (listed)", tests=[], oracle="", red="", green="", status="OPEN",
  notes=FIXN)
D(id="SX151-EVID-R04", kind="REVIEW_FINDING", area="Evidence sanitizer (tools/sanitize_evidence_v151.py)",
  summary="The redactor and strict verifier missed 8.3 short paths, home/<name> folders, non-ASCII account folders, "
          "Windows SIDs and 'OneDrive - <organisation>' folders; a third-party fixture folder name was hard-coded in "
          "the tracked allow list (R-05).", proposed="P3 (reviewer)", actual="P3", rationale="the privacy check of "
  "the public evidence could pass with an identity left; nothing leaked in public-2 (scanned)",
  reproduction=FR + " R-04 / R-05", reachability="release evidence packaging", root_cause="pattern scan built from "
  "the full account name only; folder pattern ASCII / Users only", root_cause_id="RC-EVID-PACKAGING",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-EVD-001", fix="tools/sanitize_evidence_v151.py: short-form, home, non-ASCII, "
  "SID and OneDrive forms redacted / scanned at every depth; extra allowed folders from the private identity file "
  "(INT-151-11)", tests=p(EV, "test_SX151_EVID_R0"), oracle="stdlib zipfile / json parse and plain substring scan "
  "of the derivative", red="evidence/work/docsfix/redgreen/red_R04_R05_F1_F5_on_60403c0_tool.txt (15 of 16 new tests "
  "fail on the previous tool)", green="evidence/work/docsfix/redgreen/green_evid_sanitizer.txt (27 passed); "
  "verify_public2_final_tool.txt", positive_controls="the archive without the leak verifies (in-test control); "
  "public-2 still verifies", stages=("EVID_PACKAGE",), status=CC, decisions="INT-151-11; OWN-151-06",
  residual="INT-151-11 not ratified as-is (OWN-151-06): the allow-listed third-party folder must leave the public "
  "derivatives (new versioned derivatives / withheld members; docs/v1.6.0/closeout/)",
  notes=N.format("EVID") + " (review follow-ups)")
D(id="SX151-EVID-F1", kind="REVIEW_FINDING", area="Evidence sanitizer: ZIP metadata",
  summary="ZIP archive comments, member comments and directory-entry names were copied unredacted and never scanned "
          "by verify.", proposed="P3 (reviewer)", actual="P3", rationale="the privacy check could pass with an "
  "identity in a comment; Python zipfile / Compress-Archive / 7-Zip write no comments by default",
  reproduction=FD + " F1 (scr/f_sanit.py)", reachability="release evidence packaging",
  root_cause="metadata outside member bytes not covered", root_cause_id="RC-EVID-PACKAGING",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-EVD-001", fix="comments and directory names redacted on rebuild and scanned "
  "by verify", tests=p(EV, "test_SX151_EVID_F1_"), oracle="stdlib zipfile metadata and raw byte scan",
  red="evidence/work/docsfix/redgreen/red_R04_R05_F1_F5_on_60403c0_tool.txt",
  green="evidence/work/docsfix/redgreen/green_evid_sanitizer.txt (27 passed)", positive_controls="archives without "
  "comments are copied byte for byte (inherited EVD-001 tests)", stages=("EVID_PACKAGE",), status=CC,
  notes=N.format("EVID") + " (review follow-ups)")
D(id="SX151-EVID-F5", kind="REVIEW_FINDING", area="Evidence sanitizer: manifests with Windows separators",
  summary="A manifest listing members with '\\' separators kept the original hash of a redacted member and the problem "
          "was filed as pre-existing.", proposed="P4 (reviewer)", actual="P4", rationale="no such manifest in public-2 "
  "(checked by the reviewer)", reproduction=FD + " F5 (scr/f_sanit2.py)", reachability="release evidence packaging",
  root_cause="listed paths not separator-normalised", root_cause_id="RC-EVID-PACKAGING",
  counted_as="SAME_ROOT_CAUSE_AS:SX150-EVD-001", fix="separators normalised; a line of a redacted member that cannot "
  "be re-issued refuses the run (SX-EVID-MANIFEST-NOT-REISSUED)", tests=p(EV, "test_SX151_EVID_F5_"),
  oracle="hashlib per manifest line", red="evidence/work/docsfix/redgreen/red_R04_R05_F1_F5_on_60403c0_tool.txt",
  green="evidence/work/docsfix/redgreen/green_evid_sanitizer.txt (27 passed)", positive_controls=f"'/' separators "
  f"(green on both tools): {EV}::test_SX151_EVID_F5_manifest_with_windows_separators_is_reissued", stages=("EVID_PACKAGE",),
  status=CC, notes=N.format("EVID") + " (review follow-ups)")
D(id="SX151-EDU-OBS-01", kind="OBSERVATION", area="Educational R code: full reproducibility design code",
  summary="The full reproducibility design code has no exactness guard for non-decimal inputs (API only); the "
          "educational design script downgrades its status when R double arithmetic cannot be exact.",
  proposed="P4 (reviewer)", actual="P4", rationale="the GUI enters decimals; API callers only",
  reproduction=FD, reachability="API only", root_cause="guard added to the educational script only",
  root_cause_id="RC-EDU-DESIGN-GUARD", counted_as="OBSERVATION", fix="recorded for the next release", tests=[],
  oracle="", red="", green="", status="OPEN", notes=FD)
# ---- findings of the independent diff review / findings-closure audit fixed before the refreeze (2026-12-14) --------
F2T = T.format("fix2")
FIX2N = N.format("FIX") + " (Fable diff-review fixes)"
FIX2_RED = SCR.format("fix") + "fix2_red_cand_86f4f34.txt (24 failed / 12 passed; the 12 passes are positive controls)"
FIX2_GREEN = SCR.format("fix") + "fix2_green_fix.txt (36 passed); fix2_existing_a..g.txt (changed modules' suites)"
FR2 = "fresh-context review of the diff-review fixes d3913fe (2026-12-14; D-ids, evidence/work/fable_fix2/)"
FIX3_RED = (SCR.format("fix") + "fix3_red_9287574.txt (review follow-ups D1-D7 on the pre-follow-up fix head 9287574: "
            "26 failed / 47 passed)")
FIX3_GREEN = (SCR.format("fix") + "fix3_green_fix.txt (73 passed); fix3_existing.txt (changed modules' suites)")
RC_FMT = ("new v1.5.1 surface text (MI margin / one-sided tables, route and teaching notes, interval text) formatted "
          "numbers and intervals locally (int(round()), :g, repr, fixed brackets) instead of through the core.numfmt "
          "authority and its display policy (exact level, refs side-of-level, open bracket at infinity)")
D(id="SX151-MI-D4", kind="REVIEW_FINDING", area="MI margin-test / one-sided table headers (mi/records.py)",
  summary="The MI margin-test, one-sided and pooled CI headers rounded the level to a whole percent: noninferiority at "
          "alpha 0.025 was headed '98% one-sided lower bound' (true 97.5%), alpha 0.005 '100%', TOST alpha 0.0125 "
          "'98% CI'; the route note of the same result said 97.5%.", proposed="P3 (reviewer F4)", actual="P3",
  rationale="a wrong confidence level on a GUI / report surface for a user-chosen alpha; values and decisions correct",
  reproduction=FD + " F4 (scr/f_level_label.py); red on 86f4f34", reachability="GUI: Missing data page, pooled "
  "equivalence / noninferiority / one-sided routes at an alpha whose level is not a whole percent; reports",
  root_cause=RC_FMT, root_cause_id="RC-SURFACE-FORMAT", counted_as="NEW_DEFECT",
  adjacent="routes.interval_label and simulate.level_text (exact for these levels; now delegate to the same "
  "authority); pooled two-sided level 0.975 (inherited) also corrected",
  fix="core.numfmt.fmt_level (100 x level at 12 significant digits; a level below 1 never shows '100%', a "
      "missing / non-finite level shows the numfmt special) used by mi/records.py, routes.interval_label, "
      "simulate.level_text and (review D7) the Missing data group-comparison CI header",
  tests=p(F2T, "test_SX151_FIX2_F4_") + p(F2T, "test_SX151_FIX2_D6_") + p(F2T, "test_SX151_FIX2_D7_"),
  oracle="exact decimal level 1 - alpha / 1 - 2 alpha written in the test", red=FIX2_RED + "; " + FIX3_RED,
  green=FIX2_GREEN + "; " + FIX3_GREEN,
  positive_controls=f"whole-percent levels unchanged ('95%', '90%', '99%'): {F2T}::test_SX151_FIX2_F4_"
  "noninferiority_bound_header_states_exact_level[0.05] / [0.01] / [0.1]", status=CC, notes=FIX2N + "; " + FD + " F4")
D(id="SX151-MI-D2", kind="REVIEW_FINDING", area="MI margin-test table p display (mi/records.py)",
  summary="The new MI margin-test table formatted p without the user's alpha as reference: p = 0.02499996 and "
          "0.02500004 both read '0.0250' at alpha 0.025, with opposite decisions.", proposed="P4 (reviewer F2)",
  actual="P4", rationale="the decision column is correct; only p within 5e-5 of alpha is ambiguous",
  reproduction=FD + " F2 (scr/f_margin_p.py)", reachability="GUI: pooled equivalence / noninferiority routes",
  root_cause=RC_FMT, root_cause_id="RC-SURFACE-FORMAT", counted_as="SAME_ROOT_CAUSE_AS:SX151-MI-D4",
  fix="margin-test p values formatted with refs=(alpha,) (the V150-REV-05 side-of-level policy)",
  tests=p(F2T, "test_SX151_FIX2_F2_"), oracle="side of alpha from the unrounded p in the test", red=FIX2_RED,
  green=FIX2_GREEN, positive_controls=f"{F2T}::test_SX151_FIX2_F2_tost_p_texts_keep_side_of_alpha (p far from alpha "
  "unchanged)", status=CC, notes=FIX2N + "; " + FD + " F2")
D(id="SX151-FMT-D6", kind="REVIEW_FINDING", area="Numbers formatted outside core.numfmt in new v1.5.1 text",
  summary="New notes / headers formatted user parameters with repr, :g or int(round()) instead of core.numfmt "
          "(for example mu = 0.1 + 0.2 printed as 0.30000000000000004).", proposed="P4 (reviewer F6)", actual="P4",
  rationale="no wrong value apart from SX151-MI-D4; breach of the numfmt-only rule", reproduction=FD + " F6",
  reachability="GUI: route notes, SIM10 / SIM11 notes, prediction grid", root_cause=RC_FMT,
  root_cause_id="RC-SURFACE-FORMAT", counted_as="SAME_ROOT_CAUSE_AS:SX151-MI-D4",
  fix="core.numfmt.fmt_param (user parameters at 15 significant digits) for routes._alternative_note, the overflow "
      "note limit, SIM10 / SIM11 notes and prediction-grid cells; render.apa_p (deliberate APA-7 style, uses "
      "numfmt.P_REFS) and inherited v1.5.0 notes left as is", tests=p(F2T, "test_SX151_FIX2_F6_"),
  oracle="parameter text as entered (decimal literal) in the test", red=FIX2_RED, green=FIX2_GREEN,
  positive_controls=f"{F2T}::test_SX151_FIX2_F6_sim10_notes_quote_parameters_as_entered (ordinary values unchanged)",
  status=CC, notes=FIX2N + "; " + FD + " F6")
D(id="SX151-MI-C3", kind="REVIEW_FINDING", area="MI records: one-sided interval text (mi/records.py)",
  summary="One-sided interval text used a closed bracket at infinity ('[-inf, 0.9496]').", proposed="P4 (reviewer "
  "F-3)", actual="P4", rationale="cosmetic; bounds correct", reproduction=FA + " F-3",
  reachability="GUI: pooled one-sided routes", root_cause=RC_FMT, root_cause_id="RC-SURFACE-FORMAT",
  counted_as="SAME_ROOT_CAUSE_AS:SX151-MI-D4", fix="core.numfmt.bracket: an unbounded end is open ('(-inf, x]', "
  "'[x, inf)'); the minus-infinity glyph (U+2212) is unchanged (frozen by ATA-219.specials)",
  tests=p(F2T, "test_SX151_FIX2_AF3_"), oracle="interval notation (open at an infinite end) written in the test",
  red=FIX2_RED, green=FIX2_GREEN, positive_controls="two-sided finite intervals keep '[a, b]' (same test)",
  status=CC, notes=FIX2N + "; " + FA + " F-3")
D(id="SX151-MI-D7", kind="REVIEW_FINDING", area="v1.5.0 one-sided pooled records (read-time notice, version markers)",
  summary="A v1.5.0 pooled record with a selected one-sided alternative (pooled two-sided, SX150-AUD-007) was shown by "
          "v1.5.1 as two-sided without a notice (p 0.1777; v1.5.1 gives 0.0888 for the same fits), and both versions "
          "carried the same routes / pooling version markers.", proposed="P3 (reviewer F7)", actual="P3",
  rationale="a stored historical number shown without the context that it was produced by the corrected rule; not "
  "attributable to the rule that produced it", reproduction=FD + " F7 (scr/f_hist_alt.py); fixture "
  "tests/fixtures/v151/fix2_hist_alt (record sealed by the v1.5.0 source)", reachability="GUI: opening a v1.5.0 "
  "project with such a record; reports", root_cause="the AUD-007 fix changed the pooled rule without a new routes "
  "version and without a read-time notice for records made under the old rule", root_cause_id="RC-MI-HIST-ATTRIB",
  counted_as="NEW_DEFECT", adjacent="pooling.POOLING_VERSION stays 'sx-mi-pooling/1.0' (frozen by ATA-216.version)",
  fix="records.historical_notices adds a read-time notice to v1.5.0-pool-1 records with a one-sided stored "
      "alternative and no record-level alternative, only for the five alternative-capable analyses and only when an "
      "ok term (a p value / interval) is shown (stored values and digest unchanged); mi.results.read_time_notices "
      "carries it to every read-time surface of the stored result (result view and PDF, Excel summary, Word report, "
      "teaching report text); routes.ROUTES_VERSION = 'v1.5.1-pool-2', named in the provenance line",
  tests=p(F2T, "test_SX151_FIX2_F7_") + p(F2T, "test_SX151_FIX2_D1_") + p(F2T, "test_SX151_FIX2_D2_"),
  oracle="the v1.5.0 sealed record (two-sided p 0.1776833325334735) and t symmetry (one-sided p = half)",
  red=FIX2_RED + "; " + FIX3_RED, green=FIX2_GREEN + "; " + FIX3_GREEN,
  positive_controls=f"{F2T}::test_SX151_FIX2_F7_v150_two_sided_record_has_no_notice; "
  f"{F2T}::test_SX151_FIX2_D1_v151_and_other_results_get_no_notice",
  status=CC, notes=FIX2N + "; " + FD + " F7; " + FR2 + " D1 (notice only on the Missing data page) and D2 (notice on "
  "refused / no-p / non-alternative records, malformed spec)")
D(id="SX151-MI-C2", kind="REVIEW_FINDING", area="MI routes: omitted margin (mi/routes.py)",
  summary="prepare accepted an equivalence / noninferiority spec without lower / upper / margin; assemble raised "
          "KeyError; an unstated noninferiority direction silently meant 'higher is better'.",
  proposed="P4 (reviewer F-2)", actual="P4", rationale="API only: the GUI always states the options",
  reproduction=FA + " F-2", reachability="API only", root_cause="the pooled margin test read the options directly "
  "instead of the validated production defaults that prepare() gave the R fits", root_cause_id="RC-MI-MARGIN-OPTS",
  counted_as="NEW_DEFECT", fix="routes._margin_opt reads the stated value, else the production Option default "
  "(lower / upper / margin 0.0, alpha 0.05); routes._margin_invalid refuses exactly what production prepare() refuses "
  "(unstated direction, zero noninferiority margin, equivalence bounds not in order, alpha outside the Option range, "
  "non-numeric options, unknown analysis) as a typed invalid result, and an invalid margin test makes the record "
  "status invalid with that reason (review D3; was status ok)",
  tests=p(F2T, "test_SX151_FIX2_AF2_") + p(F2T, "test_SX151_FIX2_D3_"),
  oracle="production Option defaults and production prepare()'s own refusals (analysis/margin.py check)",
  red=FIX2_RED + "; " + FIX3_RED, green=FIX2_GREEN + "; " + FIX3_GREEN, positive_controls="stated options unchanged (inherited v151_routes suite, "
  "fix2_existing_a.txt)", status=CC, notes=FIX2N + "; " + FA + " F-2")
D(id="SX151-MI-C6", kind="REVIEW_FINDING", area="MI missingness: wrong-type declared code (mi/missingness.py)",
  summary="A declared missing code of the wrong storage type (text code on a numeric variable, number on a text "
          "variable) matched nothing and gave no warning.", proposed="P4 (reviewer F-6)", actual="P4",
  rationale="no wrong value: storage-typed identity is the intended semantics; the user was not told the code is "
  "inert", reproduction=FA + " F-6", reachability="GUI: Missing data page (v1.5.0-saved spec) / API",
  root_cause="storage-typed code identity (SX150-AUD-005) had no visible diagnostic for codes that cannot match",
  root_cause_id="RC-MI-CODE-TYPE", counted_as="NEW_DEFECT", fix="mi.missingness.code_type_warnings lists codes that "
  "cannot match, worded by storage type (numeric, text, text categories, numeric categories, date/time; review D4); "
  "the Missing data page shows them after Freeze as plain text, at most five plus an 'and N more' summary (review "
  "D5); matching semantics and the frozen view hash unchanged",
  tests=p(F2T, "test_SX151_FIX2_AF6_") + p(F2T, "test_SX151_FIX2_D4_") + p(F2T, "test_SX151_FIX2_D5_"),
  oracle="storage types of the variables and codes in the test, checked against the real matcher (_same)",
  red=FIX2_RED + " (AF6 red is an AttributeError on the new function); " + FIX3_RED,
  green=FIX2_GREEN + "; " + FIX3_GREEN,
  positive_controls="matching semantics and view hash unchanged (same test)", status=CC, notes=FIX2N + "; " + FA + " F-6")
D(id="SX151-EDU-C8", kind="REVIEW_FINDING", area="Educational R code: one-arm plan table",
  summary="The generated R plan table for one-arm designs labelled both columns 'total' ('total total').",
  proposed="P4 (reviewer F-8)", actual="P4", rationale="cosmetic; numbers correct", reproduction=FA + " F-8",
  reachability="GUI: educational R code for one-arm designs", root_cause="the AUD-015 plan table named the arm "
  "column 'total' for a single arm", root_cause_id="RC-EDU-PLAN-LABEL", counted_as="NEW_DEFECT",
  fix="one-arm designs name the arm 'participants' ('pairs' for paired t)", tests=p(F2T, "test_SX151_FIX2_AF8_"),
  oracle="fresh Rscript output of the generated code (correlation, regression, chi-square)", red=FIX2_RED,
  green=FIX2_GREEN, positive_controls="two-arm tables unchanged (test_v151_teach_design suite, fix2_existing_b.txt)",
  residual="with cluster size > 1 a one-arm plan shows 'participants' as both a column and a row label (cosmetic, "
  "review D8; the one-sample t and one-proportion tables already did so in v1.5.0); left as is",
  status=CC, notes=FIX2N + "; " + FA + " F-8")

# ---- observations of the independent test-evidence and records reviews (14 Dec; not defects of the count) ----------
TA = "independent test-evidence review (fresh context, 2026-12-14; evidence/work/fable_tests/REPORT.md)"
D(id="SX151-TEVID-OBS-01", kind="OBSERVATION", area="Red evidence record (sub-claims)",
  summary="Some sub-claims are red on 241076d only through a missing v1.5.1 name (AttributeError / KeyError / "
          "ImportError): AUD-011 locked grid, AUD-014 selected adjustment, AUD-017 numeric reference, AUD-007 "
          "educational code, parts of AUD-005 / -018 / -021.", proposed="P3 (reviewer)", actual="P4",
  rationale="each finding has at least one other test that is red for the defect itself; extends G5-N6",
  reproduction=TA + " P3-2", reachability="evidence only", root_cause="red tests call new API",
  root_cause_id="RC-RED-EVIDENCE", counted_as="OBSERVATION", fix="recorded; no test changed on the frozen candidate",
  tests=[], oracle="", red="", green="", status="OPEN", notes=TA)
D(id="SX151-TEVID-OBS-02", kind="OBSERVATION", area="Oracle independence (expected side through app code)",
  summary="Some expected values pass through application code: AUD-013 and kit X151 tost_display format the native p "
          "with numfmt.fmt_p / fmt_num; AUD-019 parses text with numfmt.shown_value; AUD-020 / -021 imputed cells are "
          "checked against an app-generated R replay script; two educational-code tests compare with the app's own "
          "record; the AUD-016 positive control pins two v1.5.0 literals.", proposed="P3 (reviewer)", actual="P4",
  rationale="evidence-strength observation, not a product defect: the numbers themselves are independent (native R / SciPy / generator frame); only the formatting or "
  "the imputed-cell replay goes through app code, so a formatter defect could cancel out in those checks",
  reproduction=TA + " P3-3", reachability="evidence only", root_cause="test design",
  root_cause_id="RC-TEST-ORACLE", counted_as="OBSERVATION", fix="recorded for the next release (fully literal "
  "expected strings); no test changed on the frozen candidate", tests=[], oracle="", red="", green="",
  status="OPEN", notes=TA)
D(id="SX151-TEVID-OBS-03", kind="OBSERVATION", area="Test strength",
  summary="tests/test_v151_teach_report.py::test_SX150_AUD_019_reference_bound_text_states_exact_level asserts only "
          "when the text starts with < or >; it passes identically on v1.5.0 and tests little of its docstring. "
          "AUD-019 is covered by its other three tests.", proposed="P3 (reviewer)", actual="P4",
  rationale="the finding stays covered (custom-floor bound true either side; audit counterexample; log tail)",
  reproduction=TA + " P3-4 (probe19.py on both trees)", reachability="evidence only", root_cause="weak assertion",
  root_cause_id="RC-TEST-ORACLE", counted_as="OBSERVATION", fix="recorded for the next release",
  tests=[], oracle="", red="", green="", status="OPEN", notes=TA)
D(id="SX151-TEVID-OBS-04", kind="OBSERVATION", area="Positive controls on v1.5.0",
  summary="The positive controls of AUD-007 ([two.sided], [F]), AUD-016, AUD-020 (v1.5.0-format project) and AUD-022 "
          "(intact copy) also assert v1.5.1-only keys, so they are red on 241076d; 'valid results unchanged' rests on "
          "the inherited suites (passing on the candidate).", proposed="P3 (reviewer)", actual="P4",
  rationale="the inherited suites carry the unchanged-behaviour evidence", reproduction=TA + " P3-5",
  reachability="evidence only", root_cause="test design", root_cause_id="RC-TEST-ORACLE",
  counted_as="OBSERVATION", fix="recorded", tests=[], oracle="", red="", green="", status="OPEN", notes=TA)
D(id="SX151-TEVID-OBS-05", kind="OBSERVATION", area="Test hygiene",
  summary="Minor: tests named for a finding that pass on v1.5.0 (AUD-001 em_mvn helper / scale_all_up, AUD-005 "
          "data_files and native round trip) are unlabelled controls; test_G5_N3 [e] pins an EM statistic with ==; "
          "AUD-010 D2-7 compares with native only (documented); EVD-001 pytest red is 'tool absent' (the genuine red is "
          "the artifact probe); the reference R library of the AUD-001 / POOL oracles (norm, naniar, mitml) is not "
          "located in the repository (kept in the private workspace, mcar/reflib; not in the evidence package: "
          "third-party binaries); fixture store_v150_format3 has no README (provenance in make_fixture.py); two "
          "v1.5.1 tests were edited after their red run (recorded in WS_FIX_NOTES.md).", proposed="P4 (reviewer)",
  actual="P4", rationale="no effect on the verdicts", reproduction=TA + " P4-1..P4-6", reachability="evidence only",
  root_cause="test hygiene", root_cause_id="RC-TEST-ORACLE", counted_as="OBSERVATION", fix="recorded",
  tests=[], oracle="", red="", green="", status="OPEN", notes=TA)
D(id="SX151-KIT-OBS-01", kind="OBSERVATION", area="Acceptance kit README (packaging/acceptance_kit/README.md)",
  summary="The kit README names manual_acceptance_v1.5.0.md; the 1.5.1 kit ships manual_acceptance_v1.5.1.md. The "
          "file is in the build commit (86f4f34, unchanged in the qualified 2d8f5fd), so it is not changed without a "
          "refreeze.", proposed="P4 (reviewer)",
  actual="P4", rationale="the correct file is in the kit next to the README", reproduction="release-records review "
  "R-07", reachability="acceptance kit", root_cause="stale version string", root_cause_id="RC-KIT-README",
  counted_as="OBSERVATION", fix="at the next refreeze: name manual_acceptance_v1.5.1.md", tests=[], oracle="",
  red="", green="", status="OPEN", notes="release notes section 7")
D(id="SX151-README-OBS-01", kind="OBSERVATION", area="README of the build commit",
  summary="The README 1.5.1 entry of the build commit carries no compatibility disclosure and points to "
          "docs/v1.5.1/ for release notes and registers; in the build commit 2d8f5fd these are the pre-qualification "
          "records (identity and stages PENDING); the final records are in the records commits after it.",
  proposed="P4 (reviewer)", actual="P4", rationale="the disclosures are in the release notes and the evidence "
  "package", reproduction="release-records review R-18", reachability="portable / source ZIP", root_cause="records "
  "written after the freeze", root_cause_id="RC-README-RECORDS", counted_as="OBSERVATION", fix="release notes "
  "section 7 states where the records are; the README of the records commits carries the disclosure; README of the "
  "build at the next refreeze", tests=[], oracle="", red="", green="", status="OPEN", notes="release notes section 7")

# ---- observations of the G5 part B review of the qualification of 2d8f5fd and of the qualification chain -------------
G5B = "evidence/work/review/G5_partB/REPORT.md"


def QO(n, area, summary, rationale, fix, status="OPEN", reproduction=None):
    D(id=f"SX151-QUAL-OBS-{n:02d}", kind="OBSERVATION", area=area, summary=summary, proposed="P4 (reviewer)",
      actual="P4", rationale=rationale, reproduction=reproduction or f"{G5B} P4-{n}", reachability="qualification "
      "evidence only", root_cause="qualification process", root_cause_id="RC-QUAL-PROCESS", counted_as="OBSERVATION",
      fix=fix, tests=[], oracle="", red="", green="", status=status, stages=("AI_REVIEW",), notes=G5B)


D(id="SX151-PRIV-OBS-01", kind="OBSERVATION", area="Source: tools/sanitize_evidence_v151.py docstring (build commit)",
  summary="An example in the docstring of the 8.3 short-name rule (added for SX151-EVID-R04) is derived from the "
          "owner's first name, so the source ZIP of 2d8f5fd carries that name in one new place. The first name is "
          "already public through LICENSE, the installer publisher and the commit metadata; no path, e-mail, "
          "computer name or account folder of the builder is in any asset (independent privacy gate).",
  proposed="P4 (integrator)", actual="P4", rationale="no new identity is disclosed; the token is public by design "
  "elsewhere", reproduction="release/probe privacy gate over the seven assets (owner-token members of the source ZIP)",
  reachability="source ZIP only", root_cause="test example chosen from a real-looking name",
  root_cause_id="RC-EVID-PACKAGING", counted_as="OBSERVATION", fix="owner decision: accept (the name is public in "
  "LICENSE) or replace the example with a neutral name at the next refreeze; the qualified source ZIP of 2d8f5fd is not "
  "changed; on dev/v151 the example is already neutral (commit after the records commits)", tests=[], oracle="", red="", green="", status="DISCLOSED_PENDING_OWNER_REVIEW",
  stages=("EVID_PACKAGE",), notes="release notes section 2.4")


QO(1, "Qualification runner binding (BINDING_F151.json, sealed)",
   "source_suites.of_record_note of the sealed binding (and BINDING_REPORT_F151.md, the G3 developer-side text) "
   "says 'suite of record on 4a095b2 (same src as the build): 6691 tests'; 4a095b2 differs from 2d8f5fd in 15 src "
   "files. The bound counts (7515 nodes / 251 declared skips) are correct; only the prose is stale.",
   "prose only; every bound count and hash is correct", "recorded; the seal is not modified (re-sealing would "
   "invalidate Q1 / Q2)")
QO(2, "Q1 blocker review (operator)",
   "The operator's Q1 blocker review was written 58 s after the archive and gives the monitor end as the END "
   "marker (09:18:10; last sample 09:17:55).",
   "every disposition in it was re-checked from the raw files by the G5 part B reviewer",
   "dispositions independently confirmed (G5 part B)", status="CLOSED")
QO(3, "Network monitor scope (fq/qual/netmon.ps1)",
   "The monitor watches StatExplore, Rscript, R, Rterm and ATA_Controller only (about 1 sample / s); stages hosted "
   "in python.exe are not monitored (Q1: 3934 of 7212 sampling loops had a monitored process).",
   "the monitor is never reported as an offline run (OFFLINE is DEFERRED_OWNER_APPROVED, OWN-151-02)",
   "recorded; widen the process list in the next runner")
QO(4, "Declared-skip list (fq/devskips/mk_devskips.py)",
   "The declared-skip list is generated from the observed JUnit of the run itself.",
   "closed independently: 247 skip ids and reasons identical to the v1.5.0 list + the 4 skips predeclared in the "
   "binding", "recorded; predeclare the list in the next runner", status="CLOSED")
QO(5, "Q2 path_long self-test",
   "path_long gets the by-design typed refusal (needs 352 > 259) and the self-test stops there; project save / "
   "reopen and the R console are not exercised under the long TEMP path (inherited from v1.5.0).",
   "same as v1.5.0; the refusal is the specified behaviour", "recorded (coverage gap)")
QO(6, "Owner deferral source",
   "OWN-151-01 / OWN-151-02 cite the owner answers recorded in tasks/todo.md; the handoff folder holds no primary "
   "owner statement and its developer message still asks for performance and offline runs.",
   "owner answers given in the working session of 2026-12-13/14 (recorded in tasks/todo.md); the owner confirms "
   "them with the ratifications (publication, OWN-151-05, does not by itself confirm them)", "recorded; the owner "
   "directive of 2026-12-14 (OWN-151-06) refers to both as deferrals that are not passes and do not carry; no "
   "separate primary statement of the 2026-12-13 answers exists")
QO(7, "Matched-power environment identity (Q1 / Q2 stage matched_power)",
   "Q2-POWER-ENV: the matched-power environment-identity check compares with the historical anchor (Python 3.14 / "
   "Windows 11); this machine is Python 3.11.1 / Windows 10. All 10 matched designs are identical. Same as v1.4.0 "
   "and v1.5.0.", "environment identity only; no product result differs",
   "REVIEW_REQUIRED dispositioned (G5 part B)", status="CLOSED",
   reproduction="Q1 / Q2 stage matched_power (evidence/qualification/)")
QO(8, "Real-display kit launcher (superseded 86f4f34 only)",
   "On the superseded candidate 86f4f34 the rd1 launcher console ended without its exit line after the app had "
   "written its summary and results (Overall PASS); the exit code was not captured. It did not recur on 2d8f5fd "
   "(launcher exit 0).", "superseded candidate only", "recorded; not observed on the qualified candidate",
   status="CLOSED", reproduction="evidence/predecessors/86f4f34_superseded/evidence/kit_rd/")

# ---- known limitations disclosed in v1.5.1 (not defects of the count) ------------------------------------------------
D(id="SX151-KL-01", kind="KNOWN_LIMITATION", area="MI history (frozen views)",
  summary="A project frozen on v1.5.0 with a collapsed (empty) text level set keeps its stored descriptor "
          "(immutable history); re-freezing gives the correct levels.", proposed="-", actual="P4",
  rationale="history is never rewritten; the corrected behaviour applies to every new freeze",
  reproduction="SX150-AUD-005 residual", reachability="historical projects", root_cause="as SX150-AUD-005 (history)",
  root_cause_id="RC-CATEGORY-HISTORY", counted_as="KNOWN_LIMITATION", fix="none (disclosed)", tests=[], oracle="",
  red="", green="", status="DISCLOSED_PENDING_OWNER_REVIEW", stages=(), notes=N.format("MCAR"))
D(id="SX151-KL-02", kind="KNOWN_LIMITATION", area="MI storage trust root",
  summary="The project table's status column is not covered by the trust root (availability and displayed status now "
          "come from the verified manifest).", proposed="-", actual="P4", rationale="no false availability remains",
  reproduction="SX150-AUD-022 residual", reachability="project file", root_cause="inherited table layout",
  root_cause_id="RC-STORE-STATUS-COLUMN", counted_as="KNOWN_LIMITATION", fix="none (disclosed)", tests=[], oracle="",
  red="", green="", status="DISCLOSED_PENDING_OWNER_REVIEW", stages=(), notes=N.format("STORE"))

# ==== BEGIN pooling review follow-ups (SX151-POOL-R2-*; second fresh-context review of the SX151-POOL-F1 fix) ========
FP = "independent review of the deep-tail fix (fresh context, 2026-12-14; evidence/work/fable_pool2/)"
POOL3_RED = (SCR.format("fix") + "pool3_red_dev_9a3880b.txt (37 failed / 28 passed of the R2 tests on dev/v151 "
             "9a3880b = the reviewed fix)")
POOL3_GREEN = (SCR.format("fix") + "pool3_green_mcar.txt (402 passed); pool3_existing_a..d.txt (changed module's "
               "suites); grid evidence/work/pool3/ (reviewer's 260,689-row grid and 44,000-row fuzz re-evaluated)")
FIXP = N.format("FIX") + " (Pooling review follow-ups)"
D(id="SX151-POOL-R2-1", kind="REVIEW_FINDING", area="MI pooling: F upper tail (mi/pooling.py log_p_f)",
  summary="scipy fdtrc was trusted down to p = 1e-280, but returns 0 or a log p off by up to 0.7 (p up to 2x) for p "
          "below ~1e-250 (df1 ~ 40-100, df2 >= 1e3): a jump at the switch to the exact integral and a wrong log10 p "
          "for D1 / D2 joint tests in that band.", proposed="P3 (reviewer defect 1)", actual="P3",
  rationale="silently wrong reported log10 p (deep tail only; p itself is below 1e-250); inherited from v1.5.0",
  reproduction="log_p_f(18.994420430904444, 79.14493869587903, 93946.88139290085) = -595.1737 vs exact -595.8738 "
  "(241076d, 86f4f34, 9a3880b)", reachability="D1 / D2 joint tests with an extreme F statistic",
  root_cause="the double F tail functions (scipy fdtr / fdtrc) trusted outside their reliable range (far tail; "
  "df2 ~ 1e300)", root_cause_id="RC-POOL-F-DOUBLE-RANGE", counted_as="NEW_DEFECT",
  adjacent="t body agrees with the exact integral to 1e-12 down to 1e-280 (threshold unchanged); chi-square tail uses "
  "the continued fraction below 1e-280 (unchanged)",
  fix="log_p_f switches to the exact log-scale integral at _TINY_F = 1e-230 (scan of 12,369 points: fdtrc wrong or 0 "
      "at p <= 1e-250, accurate to ~1e-11 above); body values above the switch unchanged bit for bit",
  tests=p(P2T, "test_SX151_POOL_R2_1_"), oracle="60-digit Decimal incomplete-beta series (tests/fixtures/v151/pool2/"
  "oracle_decimal.py, gen_expected_r2.py; no application code)", red=POOL3_RED, green=POOL3_GREEN,
  positive_controls=f"{P2T}::test_SX151_POOL_R2_positive_control_f_body_bit_identical; "
  f"{P2T}::test_SX151_POOL_R2_positive_control_t_body_bit_identical", status=CC, notes=FIXP + "; " + FP + " defect 1")
D(id="SX151-POOL-R2-2", kind="REVIEW_FINDING", area="MI pooling: deep t / F tails (mi/pooling.py)",
  summary="In the SX151-POOL-F1 fix (not released): for a df near 0 (t df or F df2 below ~0.07) with a statistic whose "
          "double tail function underflows falsely (z^2 or d1 x beyond the double range), the tail integral was "
          "truncated at a finite abscissa and t (2 + t) overflowed: a silently wrong log p (t: -1.79 instead of -0.58 at "
          "df 0.001, z 2.4e249).", proposed="P3 (reviewer defect 2)", actual="P3",
  rationale="silently wrong value where v1.5.0 raised; unreachable from real fits (needs df < 0.07 and |t| > 1e154)",
  reproduction="log_p_t(2.3713737056616553e249, 0.001) on 9a3880b", reachability="API boundary",
  root_cause="as SX151-POOL-F1: the deep-tail integral evaluated incompletely (finite upper limit; ratio formed in "
  "the double range)", root_cause_id="RC-POOL-DEEP-TAIL", counted_as="SAME_ROOT_CAUSE_AS:SX151-POOL-F1",
  fix="_log_tail_integral adds the exact closed-form power-law remainder beyond the quadrature range (used only where "
      "its relative error is < 1e-14; otherwise negligible or NaN -> typed refusal); ratios from log t beyond 1e150",
  tests=p(P2T, "test_SX151_POOL_R2_2_"), oracle="60-digit Decimal incomplete-beta series (fixture expected_r2_decimal"
  ".json)", red=POOL3_RED, green=POOL3_GREEN, positive_controls=f"{P2T}::test_SX151_POOL_F1_ (unchanged, green)",
  status=CC, notes=FIXP + "; " + FP + " defect 2")
D(id="SX151-POOL-R2-3", kind="REVIEW_FINDING", area="MI pooling: F tail at a huge denominator df (mi/pooling.py)",
  summary="scipy fdtr / fdtrc are wrong at df2 ~ 1e300 below or near the mode; the deep path was entered for an x that "
          "is not an upper tail: OverflowError / ValueError (math domain error) in the SX151-POOL-F1 fix.",
  proposed="P4 (reviewer defect 3)", actual="P4", rationale="untyped exception at an unreachable df2; v1.5.0 returned "
  "a value", reproduction="log_p_f(5.623413251903491e-24, 3, 1e300) on 9a3880b", reachability="API boundary",
  root_cause="as SX151-POOL-R2-1 (double F tail functions trusted outside their reliable range)",
  root_cause_id="RC-POOL-F-DOUBLE-RANGE", counted_as="SAME_ROOT_CAUSE_AS:SX151-POOL-R2-1",
  fix="the exact integral is used only beyond the mode (slope > 0); otherwise the chi-square(df1) / df1 limit where it "
      "equals F to double precision (df1 max(1, df1) max(1, x) <= 1e-17 df2), else NaN -> typed refusal",
  tests=p(P2T, "test_SX151_POOL_R2_3_"), oracle="native R pchisq (fixture expected_r2_R.json, gen_expected_r2.R)",
  red=POOL3_RED, green=POOL3_GREEN, positive_controls="F body unchanged (positive controls above)", status=CC,
  notes=FIXP + "; " + FP + " defect 3")
D(id="SX151-POOL-R2-4", kind="REVIEW_FINDING", area="MI pooling: F tail at a huge numerator df (mi/pooling.py)",
  summary="For df1 >= ~1e10 the log density cancels terms of size ~df1 log x: log p off by up to 1.5e-6 relative "
          "(df1 1e10) and garbage, including a positive log p (p > 1), for df1 >= 1e100.",
  proposed="P4 (reviewer defect 4)", actual="P4", rationale="unreachable numerator df (the number of tested "
  "parameters); a p > 1 was returned silently where v1.5.0 raised", reproduction="log_p_f(1.7782794100389227e161, "
  "1e100, 10) = +4.97e86 on 9a3880b", reachability="API boundary", root_cause="as SX151-POOL-F7: a quantity that is "
  "not representable to the documented accuracy not mapped to a typed result", root_cause_id="RC-POOL-EXTREME-INPUT",
  counted_as="SAME_ROOT_CAUSE_AS:SX151-POOL-F7",
  fix="log B(p, q) with the ratio taken on the larger argument (_log_beta); NaN when the log density's rounding bound "
      "exceeds 1e-9 relative or the result is positive; pool_scalar / d1 / d2 turn a NaN or positive log p into "
      "nonestimable / not_representable", tests=p(P2T, "test_SX151_POOL_R2_4_"),
  oracle="native R lbeta (fixture expected_r2_R.json); typed-refusal contract", red=POOL3_RED, green=POOL3_GREEN,
  positive_controls="ordinary D1 / D2 unchanged (pool3_existing_a..d)", status=CC,
  notes=FIXP + "; " + FP + " defect 4; residual: df1 1e6 - 1e9 keeps a relative log p error up to ~3e-10 (P4, "
  "SX151-POOL-OBS-03)")
D(id="SX151-POOL-R2-5", kind="REVIEW_FINDING", area="MI pooling: Barnard-Rubin df below the double range "
  "(mi/pooling.py pool_scalar)",
  summary="ubar / t below the double range (estimates 1e150, variances 1e-300) gave a Barnard-Rubin df of 0 and an "
          "untyped ValueError (math domain error).", proposed="P3 (reviewer defect 5)", actual="P4",
  rationale="unreachable from real fits; inherited from v1.5.0", reproduction="pool_scalar([1e150, 1e150, "
  "1.0000001e150], [1e-300] * 3, 30) on 241076d and 9a3880b", reachability="API boundary",
  root_cause="as SX150-AUD-003: the Barnard-Rubin df outside the double range not mapped to a typed result",
  root_cause_id="RC-POOL-RANGE", counted_as="SAME_ROOT_CAUSE_AS:SX150-AUD-003",
  fix="pool_scalar: df <= 0 (not representable) -> nonestimable / not_representable; log_p_t returns NaN for a "
      "non-positive df (never log(0)); pool_vector reports the component", tests=p(P2T, "test_SX151_POOL_R2_5_"),
  oracle="typed-refusal contract; positive control with an infinite complete-data df", red=POOL3_RED,
  green=POOL3_GREEN, positive_controls=f"{P2T}::test_SX151_POOL_R2_5_positive_control_same_data_asymptotic_df",
  status=CC, residual="SX151-POOL-OBS-03", notes=FIXP + "; " + FP + " defect 5")
D(id="SX151-POOL-R2-6", kind="REVIEW_FINDING", area="MI pooling / routes: extreme or non-numeric inputs "
  "(mi/pooling.py, mi/routes.py)",
  summary="log(df pi) overflowed for a t df > 5.7e307 (log p -inf); log_p_f(inf) gave NaN; routes._assemble_d2 "
          "converted the statistics outside the typed guard (TypeError / ValueError for None / 'NA'); d2 with k None "
          "or text raised.", proposed="P4 (reviewer defect 6)", actual="P4", rationale="API boundary; unreachable "
  "from real fits", reproduction=FP + " defect 6", reachability="API boundary",
  root_cause="as SX151-POOL-F7 (extreme / non-numeric inputs not mapped to typed results)",
  root_cause_id="RC-POOL-EXTREME-INPUT", counted_as="SAME_ROOT_CAUSE_AS:SX151-POOL-F7",
  fix="log(df) + log(pi) beyond 1e307; log_p_f(inf) = -inf (exact limit); _assemble_d2 passes the raw statistics to "
      "d2 (typed invalid / nonfinite); d2 bad k typed invalid / k", tests=p(P2T, "test_SX151_POOL_R2_6_"),
  oracle="native R pnorm (t at df 1e308 = normal to double precision); typed-refusal contract", red=POOL3_RED,
  green=POOL3_GREEN, positive_controls="ordinary pooling unchanged (pool3_existing_a..d)", status=CC,
  notes=FIXP + "; " + FP + " defect 6")
D(id="SX151-POOL-OBS-03", kind="OBSERVATION", area="MI pooling: extreme-magnitude accuracy (mi/pooling.py)",
  summary="Barnard-Rubin df with a subnormal ubar is off by up to 50% (identical in v1.5.0); F log p for a numerator "
          "df of 1e6 - 1e9 keeps a relative error up to ~3e-10 (refused from ~1e10 on).", proposed="P4 (reviewer)",
  actual="P4", rationale="unreachable from real fits; displayed values (4-6 significant digits) unaffected at 1e6",
  reproduction=FP + " defects 4 and 6", reachability="API boundary", root_cause="as SX151-POOL-F7",
  root_cause_id="RC-POOL-EXTREME-INPUT", counted_as="OBSERVATION", fix="not changed (listed)", tests=[], oracle="",
  red="", green="", status="OPEN", notes=FIXP)
# ==== END pooling review follow-ups ==================================================================================

# ---- carried v1.5.0 items (dispositions; not new defects) -----------------------------------------------------------
CARRIED = {   # v1.5.0 id -> (kind, actual severity, v1.5.1 disposition, fix, tests, red, green, status, decisions, stages)
    "V150-PF17-01": ("KNOWN_LIMITATION", "P4 (known statistical method limitation, not a code defect)",
                     "PMM calibration limitation (tails, interactions) kept as a known limitation; user guidance added "
                     "(mi/plan.PMM_LIMITATION in the pmm rationale shown before every run; lesson MI03, "
                     "SX151-TEACH-C06); default, thresholds and plan identity unchanged; no unvalidated substitution",
                     "mi/plan.py PMM_LIMITATION", t(RO, "test_V150_PF17_01_pmm_recommendation_states_the_known_"
                                                        "limitation_without_changing_the_default"),
                     "", SCR.format("routes") + "green_candidate.txt", "ACCEPTED_DECISION", "OWN-150-10", SRC),
    "V150-REV-05": ("CARRIED_V150", "P4", "fixed in the GUI result tables and margin report text (p near a user alpha "
                    "is not shown as alpha); Word / PDF export profile left as is (INT-151-07)",
                    "gui/result_view.table_cells, analysis/reporting.margin_results", p(TR, "test_V150_REV_05_"),
                    SCR.format("teach") + "report_content_mi_red.txt", SCR.format("teach") +
                    "report_content_mi_green.txt", CC, "INT-151-07", SRC),
    "V150-REV-06": ("CARRIED_V150", "P4", "plan-only MI educational code never labelled EXACT (record route and "
                    "generator); two inherited tests superseded (SUPERSEDED_TESTS.md, INT-151-10)",
                    "export/edu_code.for_result, edu_code_routes/mi.plan_only_status",
                    t(TM, "test_V150_REV_06_plan_only_record_never_exact",
                      "test_V150_REV_06_direct_generator_unbound_is_not_exact_either") + p(SUP, "test_V150_REV_06_"),
                    SCR.format("teach") + "mi_red.txt", SCR.format("teach") + "mi_green.txt; "
                    "evidence/work/integ/redgreen/v150rec_binding.txt (superseded tests pass on 6cb4473)", CC,
                    "INT-151-10", SRC),
    "V150-REV-09": ("CARRIED_V150", "P4", "pooled MI Teaching Studio report restates m, methods and pooling; the "
                    "analysis/reporting Methods text does not type mi_pooled (unchanged)", "teaching_library/render."
                    "mi_disclosure", p(TM, "test_V150_REV_09_"), SCR.format("teach") + "mi_red.txt",
                    SCR.format("teach") + "mi_green.txt", CC, "", SRC),
    "F140-QUAL-01": ("CARRIED_V150", "P4 (monitoring, OWN-150-05)", "unchanged; monitored in every frozen A7 run of "
                     "the v1.5.1 kit / Q1 / Q2; a recurrence is investigated with the redraw log", "", [], "", "",
                     "ACCEPTED_DECISION", "OWN-150-05", ("KIT_FROZEN", "REAL_DISPLAY", "Q1", "Q2")),
    "V150-TEACH-OBS-01": ("CARRIED_V150", "P4 (code comments only)", "not changed in v1.5.1 (no behaviour involved); "
                          "remains an open P4 observation", "", [], "", "", "OPEN", "", ()),
    "V150-MIGUI-02": ("CARRIED_V150", "P4 (known gap)", "not changed in v1.5.1: custom contrasts / joint tests are not "
                      "editable in the GUI (the API exists); remains an open P4", "", [], "", "", "OPEN", "", ()),
}
CARRIED_ROOT_CAUSE = {"V150-PF17-01": "RC-PMM-LIMITATION"}   # shared with its guidance row SX151-TEACH-C06
CARRIED_UNCHANGED = ("F140-AUD-P4-3", "F140-AUD-P4-4", "F140-AUD-P4-6", "BETA3-RB-05", "M-01")
FIXED_STATES = ("CORRECTED_PENDING_VERIFICATION",)
OPEN_STATES = ("OPEN", "DISCLOSED_PENDING_OWNER_REVIEW")

# ---- requirement mapping (finding -> v1.5 requirement ids of handoff matrix 07, gates) -----------------------------
REQS = {
    "SX150-AUD-001": ("M03", "G1"), "SX150-AUD-002": ("M03; A03", "G1; G2"), "SX150-AUD-003": ("M08", "G1"),
    "SX150-AUD-004": ("M08", "G1"), "SX150-AUD-005": ("M01; M02; M04", "G1; G2"), "SX150-AUD-006": ("M08; M10", "G1"),
    "SX150-AUD-007": ("M08; M09", "G1; G2"), "SX150-AUD-008": ("M09", "G1; G2"), "SX150-AUD-009": ("M09; A03", "G2"),
    "SX150-AUD-010": ("M10", "G1"), "SX150-AUD-011": ("M11", "G1; G2"), "SX150-AUD-012": ("M10", "G1"),
    "SX150-AUD-013": ("M10; M13", "G1; G2"), "SX150-AUD-014": ("M09; M10", "G1; G2"),
    "SX150-AUD-015": ("R02; R04", "G1"), "SX150-AUD-016": ("T05", "G1"), "SX150-AUD-017": ("T05; T09", "G1"),
    "SX150-AUD-018": ("T08; A11", "G1"), "SX150-AUD-019": ("A11", "G1"), "SX150-AUD-020": ("M06; A05", "G2; G3"),
    "SX150-AUD-021": ("M06; A05", "G2"), "SX150-AUD-022": ("M06; M13", "G2; G3"), "SX150-AUD-023": ("M06; A03", "G2"),
    "SX150-EVD-001": ("Q08; Q01", "G3; G6"), "SX151-TEACH-A01": ("A02; R04", "G1"), "SX151-TEACH-A02": ("T08; A11", "G1"),
    "SX151-TEACH-C01": ("T09", "G1"), "SX151-TEACH-C02": ("T07; T09", "G1"), "SX151-TEACH-C03": ("T07; T09", "G1"),
    "SX151-TEACH-C04": ("T03; T09", "G1"), "SX151-TEACH-C05": ("T03; T09", "G1"), "SX151-TEACH-C06": ("T09; M04", "G1"),
    "SX151-STORE-ADJ-01": ("R02; M06", "G1; G2"), "SX151-STORE-ADJ-02": ("M06", "G2"), "SX151-POOL-A01": ("M08", "G1"),
    "SX151-POOL-A02": ("M08", "G1"), "SX151-POOL-A03": ("M08; M10", "G1"), "SX151-COV-A01": ("M08; M09", "G1"),
    "SX151-EVID-A01": ("Q08", "G3"), "G5-N1": ("M08; M10", "G1"), "G5-N2": ("M11; M13", "G1; G2"),
    "G5-N3": ("M03", "G1"), "G5-N4": ("M09", "G2"), "G5-N5": ("T08", "G1"), "G5-N7": ("M06", "G2"),
    "V150-PF17-01": ("M04; M08", "G1"), "V150-REV-05": ("A11", "G1"), "V150-REV-06": ("R04", "G1"),
    "V150-REV-09": ("M13; T08", "G1"),
}

# ---- decisions ----------------------------------------------------------------------------------------------------
TODO = "tasks/todo.md (section v1.5.1)"
RATIFICATION_DATE = "2026-12-14"
RATIFICATION_SOURCE = ("owner directive StatExplore_v1.5.1_Owner_Ratification_and_Closeout.md (2026-12-14, SHA-256 "
                       "4621fb7569375540fd7b830a0250f31ac896e6488c31ececb2ad2e0a87fa01b8) with "
                       "StatExplore_v1.5.1_Independent_Closure_Audit.zip (SHA-256 "
                       "f24984085be2a3941dd1347cac424e80cdbe907c5ed93178abd04678db931a3a; preserved in "
                       "docs/v1.5.1/closure_audit/)")
CLOSEOUT = "docs/v1.6.0/closeout/CLOSEOUT_RECORD_v1.5.1.md"
CF = "docs/v1.6.0/closeout/CARRY_FORWARD.md"
# owner dispositions of 2026-12-14 (OWN-151-06): id -> (disposition, owner conditions / reason, outstanding status).
# The `status` column of the integrator defaults keeps the proposal state recorded at publication (historical; pinned by
# tests/test_v151_docs.py); the ratification is recorded in these columns, never as an unconditional PASS.
OWNER_RATIFICATION = {
    "INT-151-01": ("ACCEPTED", "Schema 2 for new sets avoids collision; retain explicit backward-replay restriction, "
                   "backups and historical schema-1 read/re-save tests.",
                   "standing obligation: the mi.store.schema refusal, backups and schema-1 read / re-save tests stay "
                   "regression controls in v1.6 (G3); nothing else outstanding"),
    "INT-151-02": ("ACCEPTED_WITH_VALIDATION_DOCUMENTATION", "Correlation-scale symmetry tolerance 64 eps "
                   "max(1,kappa), capped 1e-6. Preserve independent asymmetric and valid covariance controls; do not "
                   "generalize to wider inferential tolerances.",
                   "OUTSTANDING: consolidated validation note (developer evidence exists in WS_MCAR_NOTES.md, "
                   "AUD-004: 0 / 688 valid route matrices refused, asymmetry controls refused); carried forward " + CF),
    "INT-151-03": ("ACCEPTED", "Ordinary tipping criterion visibly labelled, margin-specific decisions shown "
                   "separately; do not conflate TOST/NI with ordinary significance.",
                   "standing obligation (regression control in v1.6); nothing else outstanding"),
    "INT-151-04": ("ACCEPTED", "Exact decimal recruitment rounding fixes whole-number boundaries. Record changed "
                   "planning numbers.",
                   "PARTIAL: the change is disclosed (release notes, WS_TEACH_NOTES.md A01); an explicit list of "
                   "changed planning numbers is carried forward " + CF),
    "INT-151-05": ("ACCEPTED", "Five severity changes reflect observed reachability/impact; all fixes remain "
                   "required.", "none: all five findings are corrected in 2d8f5fd (CORRECTED_PENDING_VERIFICATION)"),
    "INT-151-06": ("ACCEPTED", "Ship corrected public-2 derivative beside v1.5.1; leave old published assets "
                   "immutable.", "done: public-2 is a v1.5.1 asset; v1.5.0 assets and SHA256SUMS unchanged (G0 "
                   "baseline verification 2026-12-14); public-2 itself carries the third-party identifier "
                   "(INT-151-11): superseded for privacy by the public-3 derivative, not replaced"),
    "INT-151-07": ("CONDITIONALLY_ACCEPTED", "Keep historical export profile for compatibility only; future reports "
                   "must not display false zero p, wrong inequality or misleading threshold rounding. Plan versioned "
                   "correction and exact exports.",
                   "OUTSTANDING: versioned correction and exact exports planned as v1.6.0 X01 (" + CF + ")"),
    "INT-151-08": ("CONDITIONALLY_ACCEPTED", "Preserve stored historical interpretations; use read-time notice where "
                   "misleading and ensure new interpretations do not imply p=0. Plan versioned correction.",
                   "OUTSTANDING: read-time notice and versioned correction planned as v1.6.0 X01 (" + CF + ")"),
    "INT-151-09": ("ACCEPTED", "Refuse imputed group membership on declared two-group pooled margin routes until "
                   "validated estimand exists.", "standing obligation (refusal kept); nothing else outstanding"),
    "INT-151-10": ("ACCEPTED", "Replace erroneous EXACT label assertion with new tests; retain old tests against "
                   "pinned historical version.", "done (SUPERSEDED_TESTS.md, HISTORICAL_TEST_BINDING.md)"),
    "INT-151-11": ("NOT_RATIFIED_AS_IS", "Third-party user-folder identifier in public fixture should be removed from "
                   "a new derivative or affected members withheld. Prior public availability does not justify "
                   "retaining personal identifiers. Keep original private evidence, ledger exclusions and avoid "
                   "repacking immutable versioned archives silently.",
                   "PARTIAL: new separately versioned derivatives built and independently verified, not yet published "
                   "(docs/v1.6.0/closeout/privacy/); the tracked repository fixtures, the source ZIPs and git history "
                   "still carry the identifier (owner decision needed, " + CLOSEOUT + ")"),
    "INT-151-12": ("ACCEPTED", "Ratified as recorded (OWN-151-07, 2026-12-14; not named in the OWN-151-06 "
                   "directive).", "none: README version identity after publication as recorded (SUPERSEDED_TESTS.md)"),
}
# OWN-151-07 (owner decision in chat, 2026-12-14): the four items the OWN-151-06 directive did not name are ratified as
# recorded. Items ratified by a decision other than OWN-151-06 name it here (evidence column).
OWN_151_07_SOURCE = ("owner decision given in chat on 2026-12-14, recorded as OWN-151-07 in "
                     "docs/v1.6.0/OWNER_DECISIONS_CHAT.md")
RATIFIED_BY = {"INT-151-12": "OWN-151-07"}
OWN_151_07_ITEMS = ("INT-151-12", "SX151-PRIV-OBS-01", "SX151-KL-01", "SX151-KL-02")
OWNER_RATIFICATION_EXTRA = [   # defect-register items ratified by the directive (decision register rows of their own)
    ("SX151-EVID-A02", "Evidence packaging deviation (sanitizer 1.0.1 after the build commit)",
     "CONDITIONALLY_ACCEPTED", "Preserve 1.0.1 sanitizer version/ledger, excluded synthetic sample hashes, private "
     "originals; publish corrected source/tool identity and independently verify public derivatives; distinguish build "
     "source from post-build evidence tooling. This audit checked outer/final round manifests, not every private "
     "member.",
     "PARTIAL: tool identity and the distinction build source / post-build tooling recorded in " + CLOSEOUT + "; "
     "every-depth manifest re-verification of the public derivatives in the closeout privacy verification; private "
     "originals not re-audited member by member (verification limit)"),
    ("SX151-PRIV-OBS-01", "Owner-derived example in the v1.5.1 build's sanitizer docstring", "ACCEPTED",
     "Ratified as recorded (accepted as disclosed; fixed after the build: the example is neutral on dev/v151 since "
     "809c160; no released bytes change).", "none", "OWN-151-07"),
    ("SX151-KL-01", "v1.5.0 frozen view with a collapsed text level set keeps its descriptor", "ACCEPTED",
     "Ratified as recorded (known limitation; history immutable).",
     "none for v1.5.1; v1.6.0 shows a version-aware read-time notice (X01 / CF-27, Missing Data workspace)",
     "OWN-151-07"),
    ("SX151-KL-02", "Project table status column outside the MI trust root", "ACCEPTED",
     "Ratified as recorded (known limitation; availability and displayed status come from the verified manifest).",
     "none for v1.5.1; v1.6.0 option choice carried forward (CF-28, docs/v1.6.0/closeout/CARRY_FORWARD.md)",
     "OWN-151-07"),
]
OWNER_DECISIONS = [   # id, date, topic, decision, alternatives / impact, requirement ids, defect ids, evidence
    ("OWN-151-01", "2026-12-13", "Matched performance (G4)",
     "The matched performance comparison v1.4.0 -> v1.5.0 -> v1.5.1 and the new-workload calibration are deferred "
     "again for v1.5.1; G4 performance is recorded as DEFERRED_OWNER_APPROVED, not PASS.",
     "Alternative not taken: run the controlled idle matched benchmark with the official v1.4.0 portable. Impact: no "
     "timing evidence beyond the acceptance kit's own measurements.", "Q06", "", TODO + " (owner answers given in the working session of 2026-12-13/14 (recorded in tasks/todo.md))"),
    ("OWN-151-02", "2026-12-13", "Offline firewall-block run (G4)",
     "The offline firewall-block run is deferred again for v1.5.1 and recorded as DEFERRED_OWNER_APPROVED, not PASS.",
     "Alternative not taken: elevated firewall-block round (method OWN-150-01 / OWN-150-07). A network monitor is "
     "never reported as a disconnected run.", "A04; Q07", "", TODO + " (owner answers given in the working session of 2026-12-13/14 (recorded in tasks/todo.md))"),
    ("OWN-151-03", "2026-12-14", "D1 Reiter small-sample df outside its derivation domain",
     "Typed refusal (nonestimable / reiter_domain) whenever c2 = v* - 4(1 + a) <= 0, including r = 0 with "
     "complete-data df <= 5 (which v1.5.0 and mitml answered); exact limits inside the domain kept.",
     "Alternatives not taken: (A) keep the v1.5.0 / mitml values (erratic, anti-conservative: df2 16117 against v* "
     "8.46); (B) refuse only for r > 0. Supersedes the integrator's interim default to keep the v1.5.0 behaviour.",
     "M08; M10", "SX150-AUD-006; G5-N1", N.format("FIX") + " G5-N1; evidence/work/review/G5_partA_report.md (c); owner answers given in the working session of 2026-12-13/14 (recorded in tasks/todo.md)"),
    ("OWN-151-04", "2026-12-13", "Release form of v1.5.1",
     "Push the corrective branch and create a GitHub DRAFT release v1.5.1 with the assets; v1.5.0 stays Latest; the "
     "owner decides publication after reviewing the returned candidate.",
     "Alternative not taken: publication under a delegated authorization (as v1.5.0). Impact: no public v1.5.1 "
     "release until a new owner instruction.", "Q08", "", TODO + " (owner answers given in the working session of 2026-12-13/14 (recorded in tasks/todo.md))"),
    ("OWN-151-05", "2026-12-14", "Publication of v1.5.1",
     "Publish the reviewed GitHub draft release v1.5.1 (tag on 2d8f5fd, the qualified assets unchanged) as the Latest "
     "release; v1.5.0 stays available as the previous release.",
     "Publication does not by itself ratify the integrator defaults INT-151-01 .. INT-151-12, SX151-EVID-A02, "
     "SX151-PRIV-OBS-01 or the known limitations; they stay pending owner ratification.", "Q08", "",
     "owner instruction in the working session of 2026-12-14 (recorded in tasks/todo.md); "
     "https://github.com/rursteve2/statexplore/releases/tag/v1.5.1"),
    ("OWN-151-06", "2026-12-14", "Ratification and closeout of v1.5.1 (after publication)",
     "The owner accepts the recommendations of the independent closure audit with their conditions (per-item "
     "dispositions in the owner_disposition / owner_conditions columns): INT-151-01, -03, -04, -05, -06, -09, -10 "
     "accepted; INT-151-02 accepted with validation documentation; INT-151-07, INT-151-08 and SX151-EVID-A02 "
     "conditionally accepted (conditions outstanding, never an unconditional PASS); INT-151-11 NOT ratified as-is "
     "(the third-party user-folder identifier must leave the public fixture derivatives: new separately versioned "
     "derivatives or withheld members with an exact ledger; old released bytes unchanged). v1.5.1 is the operational "
     "baseline for v1.6; no v1.5.2 rebuild. PMM guidance (V150-PF17-01), the MI GUI custom-contrast gap "
     "(V150-MIGUI-02) and the other disclosed P4 items stay explicit backlog, not corrected. OWN-151-01 / OWN-151-02 "
     "stay DEFERRED_OWNER_APPROVED for v1.5.1 (not passed); neither deferral carries: matched performance and an actual "
     "offline qualification are mandatory for v1.6. Not covered by the directive (still pending): INT-151-12, "
     "SX151-PRIV-OBS-01, SX151-KL-01, SX151-KL-02.",
     "Directive scope: decisions only; it does not claim the follow-up actions are done (their status: "
     "outstanding_status column and docs/v1.6.0/closeout/CLOSEOUT_RECORD_v1.5.1.md). No independent human "
     "certification implied.", "Q06; Q07; Q08", "SX151-EVID-A02; V150-PF17-01; V150-MIGUI-02",
     RATIFICATION_SOURCE),
    ("OWN-151-07", "2026-12-14", "Ratification of the v1.5.1 items not named in OWN-151-06",
     "INT-151-12, SX151-PRIV-OBS-01, SX151-KL-01 and SX151-KL-02 are ratified as recorded (per-item dispositions in "
     "the owner_disposition / owner_conditions columns).",
     "Records only: no released bytes, tags or assets change; the defect register keeps the publication-time status "
     "of the three disclosures and names this decision.", "Q08", "SX151-PRIV-OBS-01; SX151-KL-01; SX151-KL-02",
     OWN_151_07_SOURCE),
]
INTEGRATOR_DEFAULTS = [   # id, topic, decision, alternatives / impact, requirement ids, defect ids, evidence
    ("INT-151-01", "MI set archive schema",
     "Every new imputation set is written as sx-mi-set/2 (row ids in their own member), also without a row_id column; "
     "sx-mi-set/1 archives are read and re-serialised byte-identically.",
     "Alternative: schema 1 when there is no collision (v1.5.0 could replay most new sets). Impact: v1.5.0 refuses a "
     "set saved by v1.5.1 with the typed mi.store.schema refusal and keeps its bytes when it saves (release notes).",
     "M06", "SX150-AUD-020", N.format("STORE") + " (owner decisions / residuals); G5 part A (a) agrees"),
    ("INT-151-02", "Covariance symmetry tolerance (SX150-AUD-004)",
     "Symmetry judged on the correlation scale with tolerance 64 eps max(1, kappa), capped at 1e-6.",
     "Alternatives: pure relative 64 eps (refuses 117 / 688 valid route matrices); v1.5.0 rule (keeps the audit "
     "defect and 102 / 688 false refusals). Changes a validation tolerance (not widened for the audit case).", "M08",
     "SX150-AUD-004; SX151-COV-A01", N.format("MCAR") + " (AUD-004); G5 part A (b) agrees"),
    ("INT-151-03", "Delta tipping on equivalence / noninferiority routes",
     "The tipping table keeps the ordinary 'CI excludes the null' rule, labelled, and each scenario shows its margin "
     "decision and whether it differs from the reference delta.",
     "Alternatives: tip on the margin decision (method change of the sensitivity display); refuse delta tipping for "
     "margin routes (scope reduction).", "M11", "SX150-AUD-011; G5-N2",
     N.format("ROUTES") + " (owner decisions 1); " + N.format("FIX") + " G5-N2"),
    ("INT-151-04", "Exact rounding at whole-number boundaries (research design)",
     "Recruitment, n2 and cluster counts use exact decimal arithmetic of the entered values; app numbers change at "
     "exact boundaries (one fewer recruited / cluster / n2).",
     "Alternative: keep the binary floating-point ceil (one too many at boundaries, false self-check agreement). "
     "Design reports are recomputed from the specification; nothing stored changes.", "A02; R04", "SX151-TEACH-A01",
     N.format("TEACH") + " (A01)"),
    ("INT-151-05", "Severity downgrades",
     "Actual severities lower than proposed by the audit: SX150-AUD-002 P2 -> P3, SX150-AUD-009 P2 -> P3, "
     "SX150-AUD-012 P3 -> P4, SX150-AUD-016 P2 -> P3, SX150-AUD-019 P3 -> P4. All five are corrected (no unresolved "
     "material impact); the downgrade only records the actual impact.",
     "Alternative: keep the audit's proposed severities.", "Q02",
     "SX150-AUD-002; SX150-AUD-009; SX150-AUD-012; SX150-AUD-016; SX150-AUD-019",
     N.format("MCAR") + "; " + N.format("ROUTES") + "; " + N.format("TEACH") + "; G5 part A (f)"),
    ("INT-151-06", "Corrected public v1.5.0 evidence (public-2)",
     "StatExplore-1.5.0-Evidence.public-2.zip is shipped with the v1.5.1 evidence only; the v1.5.0 release and its "
     "SHA256SUMS.txt stay unchanged.",
     "Alternative: attach public-2 to the v1.5.0 release as an added asset with its own checksum note.", "Q08",
     "SX150-EVD-001", N.format("EVID") + " section 7"),
    ("INT-151-07", "V150-REV-05 Word / PDF exports",
     "The byte-frozen v1.4 Word / PDF text profile (V15-PREC01) keeps its 4-decimal p; the user-alpha rule applies "
     "to the GUI tables and margin report text.",
     "Alternative: change the export profile with new golden records.", "A11", "V150-REV-05",
     N.format("TEACH") + " (V150-REV-05)"),
    ("INT-151-08", "Inherited stored interpretation texts",
     "analysis/interpret.py and analysis/teaching.py keep the inherited 'p = {p:.3f}' texts stored with results "
     "(changing them changes stored / ATA-checked bytes).", "Alternative: change them with new golden records.",
     "T08; A11", "SX151-TEACH-A02", N.format("TEACH") + " (A02)"),
    ("INT-151-09", "Imputed group restriction extended to MI-R11",
     "The observed-group restriction of MI-R01 also applies to the Welch design of equivalence_tost / noninferiority "
     "(their estimate and df are declared 'as MI-R01 / R02'); a validated imputed-group estimand is not added.",
     "Alternative: restrict MI-R01 only.", "M09", "SX150-AUD-008", N.format("ROUTES") + " (AUD-008)"),
    ("INT-151-10", "V150-REV-06 superseded tests",
     "Unbound plan-only MI code is never EXACT, also from the direct generator; the two inherited tests that pinned "
     "the EXACT label run only on the v1.5.0 build tree and are replaced by v1.5.1 tests.",
     "Alternative: keep the generator label (two labels for one situation).", "R04", "V150-REV-06",
     "docs/v1.5.1/SUPERSEDED_TESTS.md"),
    ("INT-151-11", "Third-party user-folder name inside the public Test50 fixture",
     "The user-folder name embedded in the public Test50 fixture project (public since v1.4.0-beta.1) stays in the "
     "evidence derivatives; binary project members cannot be redacted. The name is no longer written in tracked "
     "source: the sanitizer reads extra allowed folders from the private identity file (key allowed_folders).",
     "Alternative: drop the fixture-derived project members from the public evidence. Not the builder's identity; "
     "already public in v1.5.0.", "Q08", "SX150-EVD-001", N.format("EVID") + "; release-records review R-05"),
    ("INT-151-12", "README version identity after publication",
     "README.md names 1.5.1 as the current stable version with the v1.5.1 downloads and keeps 1.5.0 linked as the "
     "previous release; three inherited README version-identity checks (tests/test_v150_docs.py Q08, "
     "tests/test_f140_docs.py, docs/v1.4.0-beta.3 SUCCESSOR_READMES) accept 1.5.1 as the successor, as v1.5.0 did "
     "for itself (INT-150-13). No program-behaviour assertion changes.",
     "Alternative: keep README naming 1.5.0 as current (wrong for users after publication). The qualified portable "
     "of 2d8f5fd carries the earlier, state-neutral README.", "Q08", "", "docs/v1.5.1/SUPERSEDED_TESTS.md"),
]
CARRY_DECISIONS = ("OWN-150-01", "OWN-150-04", "OWN-150-05", "OWN-150-06", "OWN-150-07", "OWN-150-09", "OWN-150-10",
                   "OWN-150-11", "OWN-150-12", "INH-150-01", "INH-150-02")

# ---- gates (Outstanding_Verification_and_Acceptance.md, "Qualification gates") -------------------------------------
GATES = [   # gate, scope, developer-side evidence so far, stages, decisions
    ("G0", "Exact freeze / provenance: build commit, source / portable / runtime identity, src digest, runner binding",
     "build commit 2d8f5fd, src_digest cb880f61... (368 files) recomputed from the tree and from a git archive by the "
     "G5 part B reviewer; the builds of c26acd8 (G5 part A fixes) and 86f4f34 (independent reviews of 2026-12-14) "
     "and their assets are superseded", ("BUILD",), ""),
    ("G1", "Independent statistical / teaching / educational R references and new red / green fixtures",
     "every finding red on 241076d and green on the corrected tree against an independent oracle (Test register); "
     "fixtures tests/fixtures/v151/; kit case X151 12 / 12 red on 241076d, 12 / 12 green",
     ("FULL_SUITE", "KIT_FROZEN", "Q1"), "OWN-151-03; INT-151-02; INT-151-04"),
    ("G2", "Integration, typed results, privacy, UI and consent", "developer GUI tests offscreen (routes / store GUI); "
     "typed refusal ids mi.option.group_imputed / mi.option.posthoc_tukey in the capability register",
     ("FULL_SUITE", "KIT_FROZEN", "REAL_DISPLAY", "Q1", "Q2"), "INT-151-01; INT-151-09"),
    ("G3", "Inherited / new regression, historical compatibility, migration, Q1 / Q2 with all review-required "
     "dispositions", "developer-side full suite on 4a095b2 (before the G5 fixes; not the suite of record): 6691 tests, 0 failed, 251 declared skips; "
     "suite of record full2 on 2d8f5fd: 7515 tests, 0 failed, 251 declared skips; historical binding and superseded "
     "tests recorded", ("FULL_SUITE", "ATA_PILOT", "ATA_CONFIGURED", "Q1", "Q2",
                                                          "EVID_PUBLIC2"), "INT-151-06; INT-151-10"),
    ("G4", "Matched performance, resource / cancel and offline evidence", "performance and offline: owner-approved "
     "deferrals (not PASS); resource / cancel / recovery are Q2 stages", ("PERF", "OFFLINE", "Q2"),
     "OWN-151-01; OWN-151-02"),
    ("G5", "Distinct reviewer audit (developer-side fresh-context AI reviewer)", "G5 part A on c26acd8: GO-with-fixes; "
     "N1 - N7 fixed in 86f4f34 and carried into 2d8f5fd; six independent reviews of 2026-12-14 (fixed in 2d8f5fd); G5 "
     "part B on the qualification of 2d8f5fd: GO-with-conditions", ("AI_REVIEW_A", "AI_REVIEW"), ""),
    ("G6", "Final acceptance record and owner publication decision", "Final_Acceptance_Record_v1.5.1.md (candidate "
     "returned for owner review as a DRAFT release, then published as Latest by owner decision; ratified with conditions "
     "on 2026-12-14, INT-151-11 not ratified as-is, conditions outstanding)",
     ("EVID_PACKAGE", "AI_REVIEW", "OWNER_DECISION"), "OWN-151-04; OWN-151-05; OWN-151-06"),
]

# ---- test reference checking -------------------------------------------------------------------------------------
_DEFS: dict[str, set[str] | None] = {}


def defs(path: str) -> set[str] | None:
    """Test function names of a test file (module level and `Class::name` inside test classes), or None."""
    if path not in _DEFS:
        f = ROOT / path
        if not f.is_file():
            _DEFS[path] = None
        else:
            tree = ast.parse(f.read_text(encoding="utf-8"))
            out = set()
            for n in tree.body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
                    out.add(n.name)
                elif isinstance(n, ast.ClassDef):
                    out |= {f"{n.name}::{m.name}" for m in n.body
                            if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name.startswith("test")}
            _DEFS[path] = out
    return _DEFS[path]


def ref_problem(ref: str, collected: set[str] | None = None) -> str | None:
    """None when `ref` names existing tests (see the module docstring), else the reason."""
    path, _, fn = ref.partition("::")
    if not re.fullmatch(r"(?:tests|qa/[\w/]+/tests)/[\w/]+\.py", path):
        return f"{ref}: not a tests/<file>.py reference"
    d = defs(path)
    if d is None:
        return f"{ref}: file does not exist"
    if not fn:
        return None if d else f"{ref}: file has no test"
    if fn.endswith("*"):
        return None if any(x.startswith(fn[:-1]) for x in d) else f"{ref}: no test starts with {fn[:-1]}"
    base = fn.split("[", 1)[0]
    if base not in d:
        return f"{ref}: no such test"
    if "[" in fn and not fn.endswith("[*]") and collected is not None and ref not in collected:
        return f"{ref}: parametrised id not collected"
    return None


# ---- JUnit import and privacy (v1.5.0 rules) -------------------------------------------------------------------------
def _identity() -> list[str]:
    return [v for v in (os.environ.get("USERNAME"), os.environ.get("USER"), os.environ.get("COMPUTERNAME"))
            if v and len(v) >= 5]


def sanitize(text: str) -> str:
    prof = os.environ.get("USERPROFILE")
    if prof and len(prof) > 3:
        for form in (prof, prof.replace("\\", "/")):
            text = re.sub(re.escape(form), "C:\\\\Users\\\\<user>", text, flags=re.I)
    text = re.sub(r"(?i)(Users[\\/]+)(?!<user>|Public|Default)[^\\/\s\"'<>]{1,40}(?=[\\/])", r"\1<user>", text)
    for v in _identity():
        text = re.sub(r"(?i)(?<![^\W_])" + re.escape(v) + r"(?![^\W_])",
                      "<host>" if v == os.environ.get("COMPUTERNAME") else "<user>", text)
    return text


EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# synthetic user folders of the evidence tests (WS_EVID_NOTES.md positive controls) are not personal paths
USERPATH = re.compile(r"(?i)(?:[A-Z]:[\\/]+Users[\\/]+(?!(?:<user>|me|Probeuser)[\\/])[^\\/\s\"'<>]+|/home/[A-Za-z]|"
                      r"/mnt/[a-z]/Users/)")


def privacy_problems(text: str, name: str) -> list[str]:
    out = []
    for m in EMAIL.finditer(text):
        if not m.group(0).endswith(("@example.org", "@example.com", ".invalid")):
            out.append(f"{name}: e-mail address")
    if USERPATH.search(text):
        out.append(f"{name}: user-profile path")
    low = text.lower()
    for v in _identity():
        if re.search(r"(?<![^\W_])" + re.escape(v.lower()) + r"(?![^\W_])", low):
            out.append(f"{name}: this account's user / computer name")
    return out


def _node(classname: str, name: str) -> str:
    parts = classname.split(".")
    for i in range(len(parts), 0, -1):
        f = "/".join(parts[:i]) + ".py"
        if (ROOT / f).is_file():
            return "::".join([f] + parts[i:] + [name])
    return "::".join(["/".join(parts) + ".py", name])


RANK = {"passed": 0, "skipped": 1, "xfailed": 1, "failed": 2, "error": 3}


def import_junit(files: list[str]) -> tuple[dict[str, tuple[str, str, str]], list[dict]]:
    """node id -> (file label, outcome, sanitized skip reason); one summary per file."""
    nodes, summ = {}, []
    for f in files:
        fp = pathlib.Path(f)
        try:
            data = fp.read_bytes()
            cases = list(ET.fromstring(data).iter("testcase"))
        except (OSError, ET.ParseError) as e:
            raise SystemExit(f"junit refused: {fp.name} cannot be read as JUnit XML ({type(e).__name__})")
        if not cases:
            raise SystemExit(f"junit refused: {fp.name} has no testcase")
        c = Counter()
        for tc in cases:
            nid = _node(tc.get("classname") or "", tc.get("name") or "")
            out, why = "passed", ""
            for ch in tc:
                o = {"failure": "failed", "error": "error"}.get(ch.tag) or (
                    ("xfailed" if "xfail" in (ch.get("type") or "") else "skipped") if ch.tag == "skipped" else None)
                if o and RANK[o] > RANK[out]:
                    out, why = o, sanitize(" ".join((ch.get("message") or "").split())) if ch.tag == "skipped" else ""
            if nid in nodes:
                out, why = max((nodes[nid][1], nodes[nid][2]), (out, why), key=lambda x: RANK[x[0]])
            nodes[nid] = (fp.stem, out, why)
            c[out] += 1
        summ.append({"file": fp.name, "sha256": hashlib.sha256(data).hexdigest(), "testcases": len(cases),
                     **{k: c[k] for k in ("passed", "skipped", "xfailed", "failed", "error")}})
    return nodes, summ


def outcome(refs: list[str], junit: dict | None) -> tuple[str, bool]:
    """('NOT_IMPORTED' | 'n passed / f failed / s skipped / k missing', all passed)."""
    if junit is None:
        return "NOT_IMPORTED (no JUnit supplied)", False
    if not refs:
        return "no test cited", False
    c, missing = Counter(), 0
    for r in refs:
        path, _, fn = r.partition("::")
        if not fn:
            hit = [v for k, v in junit.items() if k.split("::", 1)[0] == path]
        elif fn.endswith("*"):
            hit = [v for k, v in junit.items() if k.startswith(f"{path}::{fn[:-1]}")]
        elif "[" in fn:
            hit = [junit[r]] if r in junit else []
        else:
            hit = [v for k, v in junit.items() if k == r or k.startswith(r + "[")]
        if not hit:
            missing += 1
        for _, o, _ in hit:
            c[o] += 1
    txt = f"{c['passed']} passed / {c['failed'] + c['error']} failed / {c['skipped'] + c['xfailed']} skipped / " \
          f"{missing} references without a result"
    return txt, bool(c["passed"]) and not (c["failed"] or c["error"] or c["skipped"] or c["xfailed"] or missing)


def _deferred(stage: str) -> bool:
    q = QUAL.get(stage)
    return isinstance(q, tuple) and str(q[0]).startswith("DEFERRED_OWNER_APPROVED")


def qual_status(stages, refs, junit) -> str:
    """PASS only with real evidence for every stage and every cited test passed in the supplied JUnit; NOT_RUN while a
    stage is PENDING; an owner-approved deferral stays DEFERRED_OWNER_APPROVED; FAIL when a cited test failed;
    REVIEW_REQUIRED otherwise (skips, missing results, no JUnit)."""
    if any(QUAL[s] == PENDING for s in stages):
        return "NOT_RUN"
    if any(_deferred(s) for s in stages):
        return "DEFERRED_OWNER_APPROVED"
    txt, ok = outcome(refs, junit)
    if ok:
        return "PASS"
    m = re.search(r"/ (\d+) failed", txt)
    return "FAIL" if m and int(m.group(1)) else "REVIEW_REQUIRED"


def read(path: pathlib.Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---- builders: defects ----------------------------------------------------------------------------------------------
DEFECT_FIELDS = ["id", "kind", "area", "summary", "proposed_severity", "actual_severity", "severity_rationale",
                 "reproduction_on_241076d", "reachability", "root_cause", "root_cause_id", "counted_as",
                 "adjacent_routes_checked", "fix", "regression_tests", "independent_oracle", "red_evidence",
                 "green_evidence", "positive_controls", "status", "decision_ids", "residual", "requirement_ids",
                 "qualification_pending", "source_suite_outcome", "notes"]


def build_defects(junit) -> list[dict]:
    rows = []
    for d in DEFECTS:
        tests = d["tests"] + d.get("tests_extra", [])
        st = d["status"]
        rows.append({"id": d["id"], "kind": d["kind"], "area": d["area"], "summary": d["summary"],
                     "proposed_severity": d["proposed"], "actual_severity": d["actual"],
                     "severity_rationale": d["rationale"], "reproduction_on_241076d": d["reproduction"],
                     "reachability": d["reachability"], "root_cause": d["root_cause"],
                     "root_cause_id": d["root_cause_id"], "counted_as": d["counted_as"],
                     "adjacent_routes_checked": d["adjacent"], "fix": d["fix"], "regression_tests": J(tests),
                     "independent_oracle": d["oracle"], "red_evidence": d["red"], "green_evidence": d["green"],
                     "positive_controls": d["positive_controls"], "status": st,
                     "decision_ids": J(x for x in (d["decisions"], "OWN-151-07" if d["id"] in OWN_151_07_ITEMS else "")
                                       if x),
                     "residual": d["residual"], "requirement_ids": REQS.get(d["id"], ("", ""))[0],
                     "qualification_pending": (pending(d["stages"]) if st in FIXED_STATES else
                                               "none (owner-ratified as recorded, OWN-151-07, 2026-12-14)"
                                               if st == "DISCLOSED_PENDING_OWNER_REVIEW" and d["id"] in OWN_151_07_ITEMS
                                               else "owner review of the disclosure"
                                               if st == "DISCLOSED_PENDING_OWNER_REVIEW"
                                               else "fix or disposition first" if st in OPEN_STATES else "none"),
                     "source_suite_outcome": outcome(tests, junit)[0], "notes": d["notes"]})
    old = {r["id"]: r for r in read(V150 / "defect_register_v1.5.0.csv")}
    for i, (kind, sev, disp, fix, tests, red, green, st, dec, stages) in CARRIED.items():
        o = old[i]
        rc = CARRIED_ROOT_CAUSE.get(i, f"RC-{i}")
        rows.append({"id": i, "kind": kind, "area": "carried from defect_register_v1.5.0.csv",
                     "summary": o["summary"], "proposed_severity": o["severity"], "actual_severity": sev,
                     "severity_rationale": "v1.5.0 severity kept", "reproduction_on_241076d": "v1.5.0 record",
                     "reachability": "", "root_cause": "as recorded in v1.5.0", "root_cause_id": rc,
                     "counted_as": "KNOWN_LIMITATION" if kind == "KNOWN_LIMITATION" else "CARRIED_V150",
                     "adjacent_routes_checked": "", "fix": f"{disp}" + (f" ({fix})" if fix else ""),
                     "regression_tests": J(tests), "independent_oracle": "", "red_evidence": red,
                     "green_evidence": green, "positive_controls": "", "status": st, "decision_ids": dec,
                     "residual": "", "requirement_ids": REQS.get(i, ("", ""))[0],
                     "qualification_pending": (pending(stages) if st in FIXED_STATES or stages else
                                               "fix or disposition first" if st in OPEN_STATES else "none"),
                     "source_suite_outcome": outcome(tests, junit)[0],
                     "notes": f"v1.5.0 status {o['status']}; " + o["notes"]})
    for i in CARRIED_UNCHANGED:
        o = old[i]
        rows.append({"id": i, "kind": "CARRIED_V150", "area": "carried from defect_register_v1.5.0.csv",
                     "summary": o["summary"], "proposed_severity": o["severity"], "actual_severity": o["severity"],
                     "severity_rationale": "owner-accepted (v1.4.0), unchanged", "reproduction_on_241076d": "",
                     "reachability": "", "root_cause": "as recorded in v1.4.0", "root_cause_id": f"RC-{i}",
                     "counted_as": "CARRIED_V150", "adjacent_routes_checked": "", "fix": o["correction"],
                     "regression_tests": "", "independent_oracle": "", "red_evidence": "", "green_evidence": "",
                     "positive_controls": "", "status": o["status"], "decision_ids": "", "residual": "",
                     "requirement_ids": "", "qualification_pending": "none", "source_suite_outcome": "no test cited",
                     "notes": "carried unchanged; not touched in v1.5.1"})
    return rows


def count_summary(rows: list[dict]) -> dict:
    """Unique root causes of new defects (primary rows) and their actual severities."""
    prim = [r for r in rows if r["counted_as"] == "NEW_DEFECT"]
    grade = Counter((re.match(r"\s*(P[0-4])\b", r["actual_severity"]) or [None, "?"])[1] for r in prim)
    return {"new_defect_root_causes": len(prim), "by_actual_severity": dict(sorted(grade.items())),
            "audit_findings": sum(1 for r in rows if r["kind"] == "AUDIT_FINDING"),
            "same_root_cause_rows": sum(1 for r in rows if r["counted_as"].startswith("SAME_ROOT_CAUSE_AS:")),
            "known_limitations": sum(1 for r in rows if r["counted_as"] == "KNOWN_LIMITATION"),
            "carried": sum(1 for r in rows if r["counted_as"] == "CARRIED_V150"),
            "observations": sum(1 for r in rows if r["counted_as"] == "OBSERVATION")}


# ---- builders: decisions --------------------------------------------------------------------------------------------
DECISION_FIELDS = ["decision_id", "date", "kind", "topic", "decision", "alternatives_and_impact", "requirement_ids",
                   "defect_ids", "evidence", "status", "owner_disposition", "owner_disposition_date",
                   "owner_conditions", "outstanding_status"]


def build_decisions() -> list[dict]:
    rows = []
    blank = {"owner_disposition": "", "owner_disposition_date": "", "owner_conditions": "", "outstanding_status": ""}
    for (i, d, topic, dec, alt, reqs, dfs, ev) in OWNER_DECISIONS:
        rows.append({"decision_id": i, "date": d, "kind": "OWNER_DECISION", "topic": topic, "decision": dec,
                     "alternatives_and_impact": alt, "requirement_ids": reqs, "defect_ids": dfs, "evidence": ev,
                     "status": "APPROVED", **blank,
                     **({"owner_disposition": "OWNER_DECISION", "owner_disposition_date": d,
                         "outstanding_status": "closeout actions 1 - 7: see " + CLOSEOUT} if i == "OWN-151-06" else {})})
    for (i, topic, dec, alt, reqs, dfs, ev) in INTEGRATOR_DEFAULTS:
        disp, cond, outst = OWNER_RATIFICATION[i]
        dated = disp != "NOT_COVERED_BY_DIRECTIVE"
        rows.append({"decision_id": i, "date": DATE, "kind": "INTEGRATOR_DEFAULT", "topic": topic, "decision": dec,
                     "alternatives_and_impact": alt, "requirement_ids": reqs, "defect_ids": dfs,
                     "evidence": ev + (f"; ratification: {RATIFIED_BY.get(i, 'OWN-151-06')}" if dated else ""),
                     "status": "PROPOSED_PENDING_OWNER_RATIFICATION", "owner_disposition": disp,
                     "owner_disposition_date": RATIFICATION_DATE if dated else "", "owner_conditions": cond,
                     "outstanding_status": outst})
    for (i, topic, disp, cond, outst, *by) in OWNER_RATIFICATION_EXTRA:
        by = by[0] if by else "OWN-151-06"
        rows.append({"decision_id": i, "date": RATIFICATION_DATE, "kind": "OWNER_RATIFICATION (defect register item)",
                     "topic": topic, "decision": "owner disposition of the defect-register item " + i,
                     "alternatives_and_impact": "-", "requirement_ids": "Q08", "defect_ids": i,
                     "evidence": f"{by}; " + (RATIFICATION_SOURCE if by == "OWN-151-06" else OWN_151_07_SOURCE),
                     "status": disp,
                     "owner_disposition": disp, "owner_disposition_date": RATIFICATION_DATE,
                     "owner_conditions": cond, "outstanding_status": outst})
    old = {r["decision_id"]: r for r in read(V150 / "decision_register_v1.5.0.csv")}
    for i in CARRY_DECISIONS:
        o = old[i]
        rows.append({**blank, **o, "kind": f"CARRIED_V150 ({o['kind']})",
                     "evidence": "docs/v1.5.0/decision_register_v1.5.0.csv; " + o["evidence"]})
    return rows


# ---- builders: gates, traceability, tests, runs ---------------------------------------------------------------------
GATE_FIELDS = ["gate", "candidate_commit", "src_digest", "artifact_sha256", "test_roster_hash", "evidence",
               "raw_status", "approved_deviation_id", "reviewer_disposition", "scope", "developer_side_evidence",
               "qualification_pending", "identity_pending"]


def build_gates() -> list[dict]:
    rows = []
    for (g, scope, dev, stages, dec) in GATES:
        ev = J(f"{s}: {QUAL[s][0]}" if QUAL[s] != PENDING else f"{s}: PENDING ({STAGE_TEXT[s]})" for s in stages)
        raw = ("NOT_RUN" if any(QUAL[s] == PENDING for s in stages) else
               "DEFERRED_OWNER_APPROVED (part)" if any(_deferred(s) for s in stages) else "REVIEW_REQUIRED")
        rows.append({"gate": g, "candidate_commit": IDENTITY["candidate_commit"], "src_digest": IDENTITY["src_digest"],
                     "artifact_sha256": IDENTITY["portable_sha256"], "test_roster_hash": IDENTITY["test_roster_sha256"],
                     "evidence": ev, "raw_status": raw, "approved_deviation_id": dec,
                     "reviewer_disposition": REVIEWER, "scope": scope, "developer_side_evidence": dev,
                     "qualification_pending": pending(stages),
                     "identity_pending": J(f"PENDING:{k}" for k in pending_identity()) or "none"})
    return rows


TRACE_FIELDS = ["finding_id", "finding_kind", "requirement_ids", "requirement_text", "gate", "test_node_ids",
                "evidence", "status", "qualification_pending", "dev_status", "decision_ids", "source_suite_outcome",
                "notes"]


def build_trace(junit, defects) -> list[dict]:
    rtext = {r["requirement_id"]: r["requirement"] for r in read(V150 / "requirements_traceability_v1.5.0.csv")}
    stages_of = {d["id"]: d["stages"] for d in DEFECTS}
    stages_of.update({i: v[9] for i, v in CARRIED.items()})
    rows = []
    for d in defects:
        if d["id"] not in REQS:
            continue
        reqs, gate = REQS[d["id"]]
        refs = split(d["regression_tests"])
        st = stages_of[d["id"]]
        rows.append({"finding_id": d["id"], "finding_kind": d["kind"], "requirement_ids": reqs,
                     "requirement_text": J(f"{r}: {rtext[r]}" for r in split(reqs)), "gate": gate,
                     "test_node_ids": d["regression_tests"],
                     "evidence": J(x for x in (d["red_evidence"], d["green_evidence"]) if x),
                     "status": qual_status(st, refs, junit) if st else "NOT_APPLICABLE",
                     "qualification_pending": pending(st) if st else "none",
                     "dev_status": {"CORRECTED_PENDING_VERIFICATION": "implemented+tested",
                                    "ACCEPTED_DECISION": "decided"}.get(d["status"], "known open"),
                     "decision_ids": d["decision_ids"], "source_suite_outcome": outcome(refs, junit)[0],
                     "notes": d["fix"]})
    op = [d for d in defects if d["status"] in OPEN_STATES]
    grade = {d["id"]: (re.match(r"\s*P([0-4])\b", d["actual_severity"]) or [None, None])[1] for d in op}
    o02 = sorted(i for i, g in grade.items() if g in ("0", "1", "2"))
    o3 = sorted(i for i, g in grade.items() if g == "3")
    unk = sorted(i for i, g in grade.items() if g is None)
    pend = sorted(s for s in QUAL if QUAL[s] == PENDING)
    idp = pending_identity()
    summ = count_summary(defects)
    rows.append({"finding_id": "REL-G1", "finding_kind": "RELEASE_GATE", "requirement_ids": "Q02; Q08",
                 "requirement_text": "All P0-P2 resolved; no unapproved P3; no mandatory scope reduction; evidence "
                                     "integrity and exact candidate binding (corrective assignment, Qualification gates)",
                 "gate": "G5; G6", "test_node_ids": DOCS_T, "evidence": "defect_register_v1.5.1.csv; QUAL; IDENTITY",
                 "status": "BLOCKED" if (o02 or o3 or unk or pend or idp) else "REVIEW_REQUIRED",
                 "qualification_pending": J(f"PENDING:{s}" for s in pend) or "none",
                 "dev_status": "implemented+tested", "decision_ids": "OWN-151-04",
                 "source_suite_outcome": outcome([DOCS_T], junit)[0],
                 "notes": f"open P0-P2: {len(o02)} {o02}; open P3: {len(o3)} {o3}; open with an unrecognised "
                          f"severity: {len(unk)} {unk}; open P4: {sum(1 for g in grade.values() if g == '4')}; "
                          f"stages pending: {len(pend)}; identity fields pending: {len(idp)}; new-defect root causes: "
                          f"{summ['new_defect_root_causes']} {summ['by_actual_severity']}; audit findings "
                          f"{summ['audit_findings']}"})
    return rows


TEST_FIELDS_ = ["id", "register", "scope", "candidate_commit", "exact_test_ids", "independent_reference",
                "red_evidence", "green_evidence", "source_suite_outcome", "Q1_status", "Q1_evidence", "Q2_status",
                "Q2_evidence", "physical_status", "qualification_pending", "disposition", "reviewer"]


def _q(stage: str) -> tuple[str, str]:
    v = QUAL[stage]
    return ("NOT_RUN", PENDING) if v == PENDING else ("see evidence", v[0])


def build_tests(junit, summ, defects) -> list[dict]:
    rows = []
    for d in defects:
        if not d["regression_tests"]:
            continue
        refs = split(d["regression_tests"])
        (q1s, q1e), (q2s, q2e), (pds, _) = _q("Q1"), _q("Q2"), _q("REAL_DISPLAY")
        rows.append({"id": d["id"], "register": "defect_register", "scope": d["summary"],
                     "candidate_commit": IDENTITY["candidate_commit"], "exact_test_ids": d["regression_tests"],
                     "independent_reference": d["independent_oracle"], "red_evidence": d["red_evidence"],
                     "green_evidence": d["green_evidence"], "source_suite_outcome": outcome(refs, junit)[0],
                     "Q1_status": q1s, "Q1_evidence": q1e, "Q2_status": q2s, "Q2_evidence": q2e,
                     "physical_status": pds, "qualification_pending": d["qualification_pending"],
                     "disposition": d["status"], "reviewer": REVIEWER})
    for s in summ:
        rows.append({"id": "JUNIT:" + s["file"], "register": "junit_import", "scope": "source suite JUnit file",
                     "candidate_commit": IDENTITY["candidate_commit"], "exact_test_ids": "",
                     "independent_reference": "sha256 " + s["sha256"], "red_evidence": "", "green_evidence": "",
                     "source_suite_outcome": f"{s['testcases']} testcases: {s['passed']} passed, {s['skipped']} "
                     f"skipped, {s['xfailed']} xfailed, {s['failed']} failed, {s['error']} errors",
                     "Q1_status": "", "Q1_evidence": "", "Q2_status": "", "Q2_evidence": "", "physical_status": "",
                     "qualification_pending": "", "disposition": "imported", "reviewer": REVIEWER})
    return rows


RUN_FIELDS = ("run_id", "kind", "tree_or_commit", "started", "finished", "operator", "evidence_path",
              "evidence_sha256", "raw_result")
DEV = "DEVELOPER_SIDE (not candidate qualification)"
WS_OP = "workstream developer agent"


def _R(rid, kind, tree, st, fi, ev, sha, raw, op=WS_OP):
    return dict(zip(RUN_FIELDS, (rid, kind, tree, st, fi, op, ev, sha, raw)))


RUNS = {   # run key -> fields; PENDING until the run exists (fill from its evidence, then regenerate)
    "WS_MCAR_REDGREEN": _R("mcar red / green", DEV, "241076d (red) / v151/mcar (green)", "-", "2026-12-13",
                           SCR.format("mcar"), "-", "red: category 10 F / 3 P, mcar 18 F / 11 P, pooling 62 F / 185 P; "
                           "green: 13, 29, 247 passed"),
    "WS_ROUTES_REDGREEN": _R("routes red / green", DEV, "241076d / v151/routes", "-", "2026-12-13", SCR.format("routes"),
                             "-", "red 38 F / 1 P; green 39 passed"),
    "WS_TEACH_REDGREEN": _R("teach red / green", DEV, "241076d / v151/teach", "-", "2026-12-13", SCR.format("teach"), "-",
                            "design red 40 F / 2 P, green 42; sim red 42 F, green 42; report + content + mi red 34 F / "
                            "22 P, green 56"),
    "WS_STORE_REDGREEN": _R("store red / green", DEV, "241076d / v151/store", "-", "2026-12-13", SCR.format("store"), "-",
                            "red 34 F + 4 E / 2 P (40); green 40 passed"),
    "WS_EVID_REDGREEN": _R("evid red / green", DEV, "241076d / v151/evid", "-", "2026-12-13", SCR.format("evid"), "-",
                           "public-1 probe 27 / 39, strict 52 / 64; public-2 0 / 0; sanitizer tests red 1 P / 10 E, "
                           "green 11 passed"),
    "WS_FIX_REDGREEN": _R("fix red / green", DEV, "c26acd8 and 241076d (red) / v151/fix (green)", "-", "2026-12-14",
                          SCR.format("fix"), "-", "red c26acd8 191 F / 121 P, red 241076d 194 F / 118 P; green 312 "
                          "passed; with test_v151_mcar_pooling 559 passed"),
    "KIT_X151_REDGREEN": _R("X151 in-process", DEV, "241076d (red) / integration tree (green)", "-", "2026-12-13 22:49",
                            "evidence/work/integ/red_x151_on_241076d.txt; green_x151.txt", "-",
                            "12 / 12 FAIL on 241076d; 12 / 12 PASS", op="integrator"),
    "HISTORICAL_BINDING": _R("v150rec_binding", DEV, "records tree 6cb4473 (v1.5.0 build source)", "-",
                             "2026-12-13 23:04", "evidence/work/integ/redgreen/v150rec_binding.txt / .xml", "-",
                             "20 passed, 1 skipped (fail-closed counterpart)", op="integrator"),
    "FULL_SUITE_DEV": _R("full1", DEV, "4a095b2 (integration tree before the G5 fixes; not the candidate)",
                         "2026-12-13 23:16", "2026-12-14 00:23", "evidence/work/logs/full1_g1..g8.xml", "-",
                         "6691 tests: 6440 passed, 251 declared skips, 0 failed, 0 errors", op="integrator"),
    "AI_REVIEW_A": _R("G5 part A", DEV, "c26acd8 (candidate before the G5 fixes) vs 241076d", "-", "2026-12-14 00:43",
                      "evidence/work/review/G5_partA_report.md",
                      "cfae2c0a376b54f503ab55ec11759d7a938cbb6be14a81a240a02a9b5825bafe",
                      "GO-with-fixes; N1 / N2 P3, N3 - N7 P4; no new P0 - P2", op="fresh-context AI review agent"),
    "EVID_PUBLIC2": _R("public-2", "EVIDENCE (v1.5.0 evidence derivative)", "v1.5.0 originals (Q1 6aa0a13f..., Q2 "
                       "eda2d9ab...)", "-", "2026-12-13", "release asset StatExplore-1.5.0-Evidence.public-2.zip "
                       "(built in the workspace folder evid/out; verification logs evidence/work/evid/redgreen/)",
                       "01f93ea81da278147570eedb38c1794c7044a7546e4e53ac181effafeb0447c7",
                       "strict verify 0 parse errors / 0 undeclared mismatches / 0 privacy hits; probe 0 / 0"),
    "PERF": _R("not run", "QUALIFICATION", "2d8f5fd", "-", "-", "-", "-", "DEFERRED_OWNER_APPROVED (OWN-151-01)", op="-"),
    "OFFLINE": _R("not run", "QUALIFICATION", "2d8f5fd", "-", "-", "-", "-", "DEFERRED_OWNER_APPROVED (OWN-151-02)",
                  op="-"),
}
QK, OP, C = "QUALIFICATION", "AI operator agent (qualification chain)", "2d8f5fd"
RUNS.update({   # qualification of the exact candidate 2d8f5fd (times local, 2026-12-14); evidence paths are members of
    # StatExplore-1.5.1-Evidence.zip
    "BUILD": _R("chain1", QK, C, "04:24", "04:35", "evidence/build/, provenance/, inventory/",
                "6105b8327890ba17d0175c435cc8631926c217ff7f6a937e86e68cd6aa6e19d9",
                "build exit 0, privacy check clean; frozen --selftest --full OK; provenance OVERALL PASS; inventory "
                "51e78a39... = pin", op=OP),
    "FULL_SUITE": _R("full2", QK, C + " (clean pin, ATA candidate environment)", "04:38", "05:44",
                     "evidence/suite_of_record/full2_g1..g8.xml",
                     "012f57a6b282bcdc844a1b1b922ecf34c5e4afdd617df06b539492e6a7da2668",
                     "7515 tests: 7264 passed, 251 declared skips, 0 failed, 0 errors", op=OP),
    "KIT_FROZEN": _R("kit rd1", QK, C + " frozen portable", "05:44", "05:56",
                     "evidence/acceptance_kit_real_display/StatExplore_v1.5.1_Acceptance_Results_20261214_054432_272.zip",
                     "19fd33cc75b3519aff2f0a877fd45053b9153de790a573ce75481a1ad0a21e8b",
                     "408 / 408 PASS; 16 native dialog interactions, 0 Qt widget dialogs; launcher exit 0", op=OP),
    "REAL_DISPLAY": _R("kit nd1", QK, C + " frozen portable", "05:57", "05:58",
                       "evidence/acceptance_kit_real_display/nd1/native_dialogs_results_20261214_055709.json",
                       "a874570286bdc64125bc7e41e89c545a6cf480112a268e41247b836e4b51d308", "N1 9 / 9 PASS, exit 0",
                       op=OP),
    "ATA_PILOT": _R("ATA pilots", QK, C + " (source / frozen / killed)", "05:57", "06:12",
                    "evidence/ata_pilots/frozen/ATA_Pilot_20261214_060227_f317699e.zip",
                    "2a4dea95a4f456c30e4d5da867ed7846c54af88d5aff877e6a9a2513f1491dc8",
                    "frozen and source: 41 CONTRACT_PASS + 2 REFUSAL_PASS, 32 GUI_PASS, 55 / 55 anchors; killed "
                    "(--timeout 3): 26 / 10 FAIL / 5 BLOCKED / 2 (adverse by design); exit 2 as in v1.5.0", op=OP),
    "ATA_CONFIGURED": _R("ATA run_q", QK, C + " (ATA_REQUIRE_FROZEN=1)", "06:12", "07:01",
                         "evidence/ata_configured/adapter_configured.xml",
                         "e9fa31c28294c5a004a85171b2b0f0781d77363245b9e865ff3ab10e031c391e",
                         "ACCOUNTED (QUALIFICATION RUN) 429 / 429 + 15 subtests, RECONCILED, RUNNER_RC 0", op=OP),
    "Q1": _R("SX_F151_Q1_20261214_091756_f7c49ce0", QK, C + " (runner 1.0.0-F151.0, bound and sealed)", "07:02",
             "09:18", "evidence/qualification/SX_F151_Q1_20261214_091756_f7c49ce0.zip",
             "0a369053d286b7b77242ee22b2d0cb303037ff7446dbae83df3462f8213749c2",
             "42 stages: 31 PASS_WITHIN_SCOPE, 11 REVIEW_REQUIRED (dispositioned), 0 FAIL / BLOCKED; netmon 0 "
             "connections", op=OP),
    "Q2": _R("SX_F151_Q2_20261214_102614_2fcf7ea8", QK, C + " (Q1 pinned)", "09:19", "10:26",
             "evidence/qualification/SX_F151_Q2_20261214_102614_2fcf7ea8.zip",
             "69eafbd7e6ddbb585f6c1f2cb2c0e80fd8ebde31e12f101e2a68f53e91b52b2c",
             "28 stages: 22 PASS_WITHIN_SCOPE, 6 REVIEW_REQUIRED (dispositioned), 0 FAIL / BLOCKED; netmon 0 "
             "connections", op=OP),
    "AI_REVIEW": _R("G5 part B", QK, C + " qualification evidence", "-", "2026-12-14 (after Q2)",
                    "evidence/work/review/G5_partB/REPORT.md",
                    "c2b2c69e705bcea25df5015c6a3eaab039463c26119f5904adddbdeb72237c4d",
                    "GO-with-conditions: P2-1 (records named 86f4f34; corrected), P3-1, P3-2, P4-1 .. P4-6",
                    op="fresh-context AI review agent"),
    "EVID_PACKAGE": _R("mk_release_v151 (sanitizer 1.0.1)", "EVIDENCE", C + " qualification evidence", "-",
                       "2026-12-14", "StatExplore-1.5.1-Evidence.zip (release asset)", "758a5a762a7f184f3067a3c4a56d2ada1bb6058f98cc5bd85a523b945f517a3f",
                       "strict verify exit 0; 0 privacy hits; probe 0 / 0; privacy gate 0 owner-identity hits", op=OP),
    "QUAL_86F4F34_SUPERSEDED": _R("86f4f34 chain (superseded)", "QUALIFICATION (superseded candidate)",
                                  "86f4f34 (superseded by 2d8f5fd after the independent reviews of 2026-12-14)",
                                  "01:05", "03:04", "evidence/predecessors/86f4f34_superseded/", "-",
                                  "build OK; full2 7003 tests, 0 failed, 251 declared skips; kit rd 408 / 408 (launcher "
                                  "exit line missing, SX151-QUAL-OBS-08); ATA pilots as expected; not sealed, no Q1 / Q2",
                                  op=OP),
})


def build_runs() -> list[dict]:
    rows = []
    for k, r in RUNS.items():
        filled = all(v != PENDING for v in r.values())
        st = ("NOT_RUN" if not filled else "DEFERRED_OWNER_APPROVED" if r["raw_result"].startswith("DEFERRED")
              else "REVIEW_REQUIRED")
        rows.append({"run_key": k, "scope": STAGE_TEXT.get(k, k.replace("_", " ").lower()), **r, "status": st,
                     "qualification_pending": "none" if filled else f"PENDING:{k}",
                     "notes": "developer-side evidence of the correction, never qualification of the candidate"
                     if r["kind"].startswith("DEVELOPER") else "" if st != "NOT_RUN"
                     else "fill RUNS from the run's evidence, then regenerate"})
    return rows


# ---- capability register (v1.5.0 carried + live ids added since + v1.5.1 capabilities) -----------------------------
T150 = "tests/test_v150_{}.py"
CAP_TESTS = {   # live id family -> tests that pin it (v1.5.0 families + the v1.5.1 refusal tests)
    "UI_REFUSAL": t(T150.format("carry_a08"), "test_A08_ids_are_declared_once_in_the_registry_and_used_from_there"),
    "UI_REFUSAL_MI": t(T150.format("carry_a08"), "test_A08_ids_are_declared_once_in_the_registry_and_used_from_there"),
    "MI_CAPABILITY": t(T150.format("mi_plan"), "test_M07_every_capability_id_has_reason_and_registry_lookup"),
    "MI_ROUTE": t(T150.format("pool_refusals"), "test_MI_R22_every_route_registered_and_every_production_key_decided"),
    "MI_ROUTE_REFUSAL": t(T150.format("pool_refusals"),
                          "test_MI_R22_every_route_registered_and_every_production_key_decided"),
    "MI_METRIC_REFUSAL": t(T150.format("pool_routes_cond"), "test_MI_R09_R10_unverified_options_refused_with_capability"),
    "MI_POOL": t(T150.format("pool_refusals"), "test_MI_R22_every_route_registered_and_every_production_key_decided"),
    "EDU_CODE_NOT_AVAILABLE": t(T150.format("rcode_static"),
                                "test_R01_every_production_builder_key_has_a_route_with_a_status"),
}
NEW_ID_TESTS = {"mi.option.group_imputed": p(RO, "test_SX150_AUD_008_"),
                "mi.option.posthoc_tukey": t(RO, "test_SX150_AUD_014_tukey_is_refused_at_prepare_and_not_offered")}
CAP_NEW = [   # id, capability, status, implementation, tests
    ("V151-C-01", "Imputation set archive schema sx-mi-set/2 (row ids outside the user namespace); version-aware "
     "reader, schema 1 byte-identical", "IMPLEMENTED", "mi/store.py", p(ST, "test_SX150_AUD_020_")),
    ("V151-C-02", "Collision-free export metadata names (.imp / .id or .sx_imp / .sx_id)", "IMPLEMENTED",
     "mi/store.export_metadata_names; export/edu_code_routes/mi.py", p(ST, "test_SX150_AUD_021_")),
    ("V151-C-03", "Verify-before-advertise replay status and typed archive integrity refusals", "IMPLEMENTED",
     "mi/store.py; gui/pages/missing_data.py", p(ST, "test_SX150_AUD_022_") + p(ST, "test_SX150_AUD_023_")),
    ("V151-C-04", "One-sided pooled t / prop_one tests and complete-case comparator", "IMPLEMENTED", "mi/routes.py",
     p(RO, "test_SX150_AUD_007_")),
    ("V151-C-05", "Margin test, contrasts, marginal means, predictions and delta-grid margin decisions on the "
     "standard display / export tables", "IMPLEMENTED", "mi/records.py; mi/results.py",
     p(RO, "test_SX150_AUD_013_") + p(FX, "test_G5_N2_")),
    ("V151-C-06", "MI ANOVA adjustment Holm / Bonferroni / none (Tukey refused)", "IMPLEMENTED", "mi/routes.py",
     p(RO, "test_SX150_AUD_014_") + p(FX, "test_G5_N4_")),
    ("V151-C-07", "Sensitivity plan binding (base result, set, specification, term)", "IMPLEMENTED",
     "mi/sensitivity.py; gui/pages/missing_data.py", p(RO, "test_SX150_AUD_011_")),
    ("V151-C-08", "Exact research-design rounding and educational design code for every arm", "IMPLEMENTED",
     "design/power.py; design/equivalence.py; export/edu_code_routes/design.py",
     p(TD, "test_SX150_AUD_015_") + p(TD, "test_SX151_TEACH_A01_")),
    ("V151-C-09", "SIM11 interval level from alpha; SIM10 conditional notes", "IMPLEMENTED",
     "teaching_library/simulate.py", p(TS, "test_SX150_AUD_016_") + p(TS, "test_SX150_AUD_017_")),
    ("V151-C-10", "Format-aware evidence sanitizer and strict verifier", "IMPLEMENTED", "tools/sanitize_evidence_v151.py",
     p(EV, "test_SX150_EVD_001_")),
    ("V151-C-11", "Acceptance kit SX-ACC-1.5.1-1 (396 inherited + X151 12 checks)", "IMPLEMENTED",
     "acceptance/cases_v151.py; acceptance/contract.py", t(KIT) + t(KITC)),
]
CAP_V151 = ["v151_kind", "v151_status", "v151_tests", "v151_note", "qualification_pending", "source_suite_outcome"]
REFS = re.compile(r"(?:tests|qa/[\w/]+/tests)/[\w/]+\.py(?:::[\w*]+(?:\[[^\]\s;,]*\])?)?")


def live_capabilities() -> list[tuple[str, str, str, str, str]]:
    """(id, family, capability text, status, implementation) of every capability / refusal id of the LIVE code."""
    src = str(ROOT / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from statexplore.core import registry as R
    from statexplore.export import edu_code_routes as E
    from statexplore.mi import routes as MR
    from statexplore.mi.capabilities import MI_CAPABILITIES
    from statexplore.mi.route_capabilities import METRIC_REFUSALS, ROUTE_IDS, ROUTE_REFUSAL_IDS

    out = []
    for i, txt in R.UI_REFUSALS.items():
        out.append((i, "UI_REFUSAL_MI" if i.startswith("UI-MI-") else "UI_REFUSAL", txt, "REFUSAL_ID",
                    "core/registry.py UI_REFUSALS"))
    for i, c in MI_CAPABILITIES.items():
        out.append((i, "MI_CAPABILITY", c.reason, c.kind.upper(), "mi/capabilities.py (registry.mi_capability)"))
    status = {r.route_id: r.status for r in MR.ROUTES.values()}
    for rid, i in ROUTE_IDS.items():
        out.append((i, "MI_ROUTE", f"MI route {rid} (handoff matrix 08)", status.get(rid, "unknown").upper(),
                    "mi/route_capabilities.py ROUTE_IDS; mi/routes.py"))
    for rid, i in ROUTE_REFUSAL_IDS.items():
        out.append((i, "MI_ROUTE_REFUSAL", f"MI route {rid} refused", "REFUSAL", "mi/route_capabilities.py ROUTE_REFUSAL_IDS"))
    for i, txt in METRIC_REFUSALS.items():
        out.append((i, "MI_METRIC_REFUSAL", txt, "REFUSAL", "mi/route_capabilities.py METRIC_REFUSALS"))
    for key in sorted(R.registry()):
        cid, why = R.mi_pool_refusal(key)
        out.append((f"mi_pool:{key}", "MI_POOL", why or f"pooled multiple-imputation analysis of {key} is available",
                    f"REFUSAL ({cid})" if cid else "AVAILABLE", "core/registry.py operation mi_pool (mi/routes.py)"))
    for r in sorted(E.routes().values(), key=lambda r: r.route_id):
        if r.status == "NOT_AVAILABLE":
            out.append((r.route_id, "EDU_CODE_NOT_AVAILABLE", f"{', '.join(r.method_ids)}: {r.reason}", "NOT_AVAILABLE",
                        "export/edu_code_routes (decision INT-150-11)"))
    return out


def build_capability_register(junit) -> tuple[list[str], list[dict]]:
    old = read(V150 / "capability_register_v1.5.0.csv")
    carried = [k for k in old[0] if k not in ("qualification_pending", "source_suite_outcome")]
    fields = carried + ["v150_qualification_pending", "v150_source_suite_outcome"] + CAP_V151
    live = {i: (fam, txt, st, impl) for (i, fam, txt, st, impl) in live_capabilities()}
    stages = ("FULL_SUITE", "Q1", "Q2")
    rows = []
    for r in old:
        refs = [x for x in REFS.findall(r["v150_tests"]) if ref_problem(x) is None]
        note = "carried from v1.5.0 unchanged; re-verified by the suite of record"
        if r["id"] in live and r["v150_kind"] not in ("CARRIED_V140", "NEW_V150"):
            fam, txt, st, impl = live[r["id"]]
            if (txt, st) != (r["capability"], r["status"]):
                note += f"; LIVE TEXT / STATUS CHANGED in v1.5.1: {st}: {txt}"
        elif r["v150_kind"] not in ("CARRIED_V140", "NEW_V150") and r["id"] not in live:
            note += "; NOT IN THE LIVE CODE ANY MORE"
        rows.append({**{k: r[k] for k in carried}, "v150_qualification_pending": r["qualification_pending"],
                     "v150_source_suite_outcome": r["source_suite_outcome"], "v151_kind": "CARRIED_V150",
                     "v151_status": qual_status(stages, refs, junit), "v151_tests": J(refs), "v151_note": note,
                     "qualification_pending": pending(stages), "source_suite_outcome": outcome(refs, junit)[0]})
    have = {r["id"] for r in old}
    blank = {k: "" for k in fields}
    for i in sorted(set(live) - have):
        fam, txt, st, impl = live[i]
        tests = CAP_TESTS[fam] + NEW_ID_TESTS.get(i, [])
        rows.append({**blank, "id": i, "capability": txt, "status": st, "implementation": impl, "tests": J(tests),
                     "notes": "v1.5.1 id from the live code", "v151_kind": f"NEW_V151 ({fam})",
                     "v151_status": qual_status(stages, tests, junit), "v151_tests": J(tests), "v151_note": "",
                     "qualification_pending": pending(stages), "source_suite_outcome": outcome(tests, junit)[0]})
    for (i, cap, st, impl, tests) in CAP_NEW:
        if i in have or i in live:
            raise SystemExit(f"capability id {i} exists already")
        rows.append({**blank, "id": i, "capability": cap, "status": st, "implementation": impl, "tests": J(tests),
                     "notes": "new in v1.5.1 (corrective)", "v151_kind": "NEW_V151_CORRECTIVE",
                     "v151_status": qual_status(stages, tests, junit), "v151_tests": J(tests), "v151_note": "",
                     "qualification_pending": pending(stages), "source_suite_outcome": outcome(tests, junit)[0]})
    return fields, rows


# ---- output --------------------------------------------------------------------------------------------------------
OUTPUTS = {
    "defect_register_v1.5.1.csv": DEFECT_FIELDS,
    "decision_register_v1.5.1.csv": DECISION_FIELDS,
    "requirements_traceability_v1.5.1.csv": TRACE_FIELDS,
    "Gate_Register_v1.5.1.csv": GATE_FIELDS,
    "Test_Register_v1.5.1.csv": TEST_FIELDS_,
    "Run_Register_v1.5.1.csv": ["run_key", "scope", *RUN_FIELDS, "status", "qualification_pending", "notes"],
}
STATUS_KEYS = {"requirements_traceability_v1.5.1.csv": ("status",), "Gate_Register_v1.5.1.csv": ("raw_status",),
               "capability_register_v1.5.1.csv": ("v151_status",), "Run_Register_v1.5.1.csv": ("status",)}
TEST_FIELDS = {"defect_register_v1.5.1.csv": "regression_tests", "requirements_traceability_v1.5.1.csv": "test_node_ids",
               "Test_Register_v1.5.1.csv": "exact_test_ids", "capability_register_v1.5.1.csv": "v151_tests"}


def render(fields: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fields, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


IMPORTED = HERE / "evidence_inputs"
SUMMARY_FIELDS = ["file", "sha256", "testcases", "passed", "skipped", "xfailed", "failed", "error"]


def load_imported(label: str = "source") -> tuple[dict | None, list[dict]]:
    """The committed import of the suite of record (written by `--junit`): node id -> (file label, outcome, reason) and
    one summary per JUnit file, so the registers stay reproducible without the raw JUnit files. (None, []) if absent."""
    nodes_f, summ_f = IMPORTED / f"suite_nodes_{label}.csv", IMPORTED / f"suite_summary_{label}.csv"
    if not (nodes_f.exists() and summ_f.exists()):
        return None, []
    nodes = {r["node_id"]: (r["group"], r["outcome"], r["reason"]) for r in read(nodes_f)}
    summ = [{k: (int(v) if k not in ("file", "sha256") else v) for k, v in r.items()} for r in read(summ_f)]
    return nodes, summ


def build(junit=None, summ=(), collected=None) -> dict[str, str]:
    """name -> CSV text; refuses (SystemExit) on a PENDING identity field in final records, a missing test reference, a
    status outside the vocabulary or a privacy hit. Nothing is written here. Without `junit` the committed import of
    the suite of record (evidence_inputs/, see load_imported) is used when present."""
    if junit is None:
        junit, summ = load_imported()
    if RECORDS_FINAL and pending_identity():
        raise SystemExit("final records refused: identity fields still PENDING: " + ", ".join(pending_identity()))
    defects = build_defects(junit)
    cap_fields, caps = build_capability_register(junit)
    tables = {
        "defect_register_v1.5.1.csv": defects,
        "decision_register_v1.5.1.csv": build_decisions(),
        "requirements_traceability_v1.5.1.csv": build_trace(junit, defects),
        "Gate_Register_v1.5.1.csv": build_gates(),
        "Test_Register_v1.5.1.csv": build_tests(junit, list(summ), defects),
        "capability_register_v1.5.1.csv": caps,
        "Run_Register_v1.5.1.csv": build_runs(),
    }
    fields = {**OUTPUTS, "capability_register_v1.5.1.csv": cap_fields}
    problems = []
    for d in defects:
        if d["status"] not in DEFECT_STATUS:
            problems.append(f"defect {d['id']}: status {d['status']!r}")
        if d["kind"] not in KINDS:
            problems.append(f"defect {d['id']}: kind {d['kind']!r}")
    for name, rows in tables.items():
        f = TEST_FIELDS.get(name)
        for r in rows:
            for ref in (split(r[f]) if f else []):
                pr = ref_problem(ref, collected)
                if pr:
                    problems.append(f"{name} {next(iter(r.values()))}: {pr}")
            for k in STATUS_KEYS.get(name, ()):
                if r[k].split(" ", 1)[0] not in STATUS_VOCAB:
                    problems.append(f"{name} {next(iter(r.values()))}: status {r[k]!r} outside the vocabulary")
    out = {n: render(fields[n], rows) for n, rows in tables.items()}
    for n, text in out.items():
        problems += privacy_problems(text, n)
    if problems:
        raise SystemExit("registers refused:\n  " + "\n  ".join(problems))
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=str(HERE))
    ap.add_argument("--junit", nargs="*", default=[])
    ap.add_argument("--label", default="source")
    ap.add_argument("--collected", help="pytest --collect-only list (verifies parametrised ids exactly)")
    a = ap.parse_args(argv)
    junit, summ = (import_junit(a.junit) if a.junit else (None, []))
    collected = None
    if a.collected:
        collected = {x.strip() for x in pathlib.Path(a.collected).read_text(encoding="utf-8", errors="replace")
                     .splitlines() if x.strip().startswith("tests/") and "::" in x}
    out = build(junit, summ, collected)
    extra = {}
    if junit is not None:
        if not re.fullmatch(r"[\w.-]{1,40}", a.label):
            raise SystemExit("--label: letters, digits, '.', '_' and '-' only")
        rows = [{"node_id": k, "group": v[0], "outcome": v[1], "reason": v[2]} for k, v in sorted(junit.items())]
        text = render(["node_id", "group", "outcome", "reason"], rows)
        bad = privacy_problems(text, "suite_nodes")
        if bad:
            raise SystemExit("junit import refused (privacy):\n  " + "\n  ".join(bad))
        extra[f"evidence_inputs/suite_nodes_{a.label}.csv"] = text
        extra[f"evidence_inputs/suite_summary_{a.label}.csv"] = render(SUMMARY_FIELDS, summ)
    od = pathlib.Path(a.out)
    for name, text in {**out, **extra}.items():
        fp = od / name
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(text, encoding="utf-8", newline="")
        print(fp.relative_to(od) if fp.is_relative_to(od) else fp, text.count("\n") - 1, "rows")
    if pending_identity():
        print("identity fields PENDING:", ", ".join(pending_identity()))
    print("stages PENDING:", ", ".join(s for s in QUAL if QUAL[s] == PENDING) or "none")


if __name__ == "__main__":
    sys.exit(main())
