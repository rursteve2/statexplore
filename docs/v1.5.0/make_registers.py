"""Builds the v1.5.0 registers (successor of docs/v1.4.0/make_registers.py). Run from the repository root:

    python docs/v1.5.0/make_registers.py [--out <folder>] [--junit <file.xml> ...] [--label <name>]
                                         [--collected <collect-only list>]

Outputs (default folder: docs/v1.5.0):
- requirements_traceability_v1.5.0.csv  handoff matrix 07, every row kept, additive columns, release gate row REL-G1
- method_coverage_v1.5.0.csv            handoff matrix 06 (97 rows), from the teach workstream's WS_TEACH_06_coverage.csv
                                        plus the MI (mi / pool / migui) and educational-code (rcode) columns
- mi_route_matrix_v1.5.0.csv            handoff matrix 08 (MI-R01 .. MI-R22)
- defect_register_v1.5.0.csv            carried v1.4.0 residuals + v1.5 workstream defects with red / green evidence
- decision_register_v1.5.0.csv          handoff decisions OD01-OD26, owner decisions, integrator defaults (open for
                                        ratification), owner review lists
- Gate_Register_v1.5.0.csv              G0-G6 / ATA-G0-G6 (handoff Final_Gate_Register_Template.csv + additive columns)
- capability_register_v1.5.0.csv        v1.4.0 register carried (fields unchanged) + every v1.5 capability / refusal id
                                        derived from the LIVE code (core/registry.py UI_REFUSALS and mi_pool,
                                        mi.capabilities, mi.route_capabilities, educational-code NOT_AVAILABLE routes)
- rev4/*.csv                            v1.4.0 Rev4 / NC / ATA-W crosswalks carried (fields unchanged) + v150_* columns
- Run_Register_v1.5.0.csv               one row per qualification / evidence run (RUNS below; the integrator fills it)
- Test_Register_v1.5.0.csv              per register item: exact test node ids and their outcome in the JUnit files
                                        given with --junit; one summary row per JUnit file
- evidence_inputs/suite_nodes_<label>.csv  (only with --junit) per-node outcome of the supplied JUnit files

Rules (handoff 00, 07, 11 section 7; v1.4.0 precedent):
- Status vocabulary of handoff 11 section 7 only: PASS, PASS_WITH_EXPLICIT_APPROVED_DEVIATION, NOT_RUN, FAIL, BLOCKED,
  REVIEW_REQUIRED, DEFERRED_OWNER_APPROVED, NOT_APPLICABLE. A row is PASS only when every qualification stage it needs
  (QUAL below) carries real evidence (not PENDING) AND every cited test passed in the supplied JUnit. Until then it is
  NOT_RUN and its `qualification_pending` column names the stages as "PENDING:<stage>". Developer-side workstream
  results are kept separately in `dev_status` (workstream vocabulary: implemented+tested, refused-with-reason, known
  open, coverage gap, needs owner decision) and never count as qualification.
- Test references: `tests/<file>.py` (every node of the file), `tests/<file>.py::<function>`,
  `tests/<file>.py::<prefix>*` (every function with that prefix) or `tests/<file>.py::<function>[<parameters>]`.
  Every reference is checked against the test sources (AST) before anything is written; with --collected also the
  exact parametrised ids. A reference that does not exist stops the run (nothing is written).
- JUnit import (v1.4.0 sanitize_junit approach): node id / outcome / skip reason only; the `hostname` attribute,
  messages and output are never copied; the user profile, user name and computer name of this account are replaced by
  <user> / <host> and a fail-closed privacy scan (e-mail addresses, user-profile paths, /home/, the account's user and
  computer names) runs over every output before it is written. Publishable sanitized copies of the raw JUnit files
  themselves are made with tools/sanitize_junit.py.
- Standard library only, except the capability register, which imports the application's registries (run the
  generator with the application's Python: `py_docs.bat docs\\v1.5.0\\make_registers.py` or the repository venv).
  Nothing here asserts that a qualification stage ran: fill QUAL with the evidence location and
  SHA-256 when it exists, then regenerate.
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
VERSION = "1.5.0"
DATE = "2026-12-12"
PENDING = "PENDING"
TEACH06 = HERE / "WS_TEACH_06_coverage.csv"
V140_DEFECTS = ROOT / "docs" / "v1.4.0" / "defect_register_v1.4.0.csv"

# ---- candidate identity and qualification evidence (fill when it exists; never before) -----------------------------
CANDIDATE_COMMIT = PENDING          # 40-hex build commit of the frozen private candidate
PORTABLE_SHA256 = PENDING           # StatExplore-1.5.0-portable.zip
TEST_ROSTER_SHA256 = PENDING        # pinned source roster (collect-only list) of the candidate
QUAL = {   # stage -> evidence location + SHA-256 (PENDING until the stage has run on the exact candidate)
    "BUILD": ('PASS: frozen build 241076d (_build.json 1.5.0, candidate null, clean; exe d3bce7c5…; src_digest ac6b466d… 367 files); provenance OVERALL PASS; runtime inventory 51e78a39… (8866 files, 158 packages)', "3066a0692bee77067ae8ff0476993a8812543c0917a7c454bed4665962288458"),
    "FULL_SUITE": ('PASS: full9 on the build tree with the ATA candidate environment: 6159 tests, 0 failed, 247 declared runtime skips (evidence suite_of_record/; also run inside Q1 suite_g1..8 + v150_*)', "eca45b2ac9ee735322814e333df10fb51f176f60c61b18968739569eedf32031"),
    "Q1": ('GO (G5 reviewer, fq Q1_review_241076d.md): SX_F150_Q1_20261213_181743_7a06b326.zip; 35 stages, 27 PASS_WITHIN_SCOPE, 8 REVIEW_REQUIRED all dispositioned (Q2-POWER-ENV environment identity; declared skips; pf017 R warnings); predecessor Q1 on fead1af failed (V150-Q1-01)', "6aa0a13f65eb6411d95c8142153a3ab7bd4ff28bd58fc2d268d790ca5a56b27b"),
    "Q2": ('GO (G5 final review): SX_F150_Q2_20261213_192959_2906b10d.zip; 26 stages, 20 PASS_WITHIN_SCOPE, 6 REVIEW_REQUIRED all dispositioned (path_long refusal, Q2-POWER-ENV, declared skips g1 / g4 / g6, pf017 R warnings); Q1 archive pinned and unchanged; no retry', "eda2d9ab88b8a8ab3dd211396b773ad5c6e719ae758fdb7c82c4a2f377abfd07"),
    "KIT_FROZEN": ('PASS: 396 / 396 on the frozen 241076d portable inside Q1 (frozen_acceptance, real display, 16 native dialogs, 0 widget dialogs); supplementary standalone run on fead1af (identical exe) 396 / 396', "6aa0a13f65eb6411d95c8142153a3ab7bd4ff28bd58fc2d268d790ca5a56b27b"),
    "REAL_DISPLAY": ('PASS: Q1 frozen_acceptance with -RealDisplay + native_dialogs N1 9 / 9 (OWN-150-06); two earlier real-display runs stalled and led to V150-KIT-RD-01 / -02', "6aa0a13f65eb6411d95c8142153a3ab7bd4ff28bd58fc2d268d790ca5a56b27b"),
    "ATA_CONFIGURED": ('PASS: ACCOUNTED (QUALIFICATION RUN), qualifying, 421 / 421 testcases, 15 subtests, RECONCILED (also inside Q1 ata_configured 421 / 421); earlier REJECTED run on 01b0cc5 -> V150-ATA-CFG-01', "4c4c37c145c69450657618658e7b322ecae0326a3929299f16c23c60be2943fe"),
    "ATA_PILOT": ('PASS: frozen QA pilot ATA_Pilot_20261213_140409_8fbc0cae.zip: 41 CONTRACT_PASS + 2 REFUSAL_PASS, 32 GUI_PASS, anchors 55 / 55; source and killed-worker pilots as expected', "8931e665d4cfc508387afddc4ef9fade2b390bc6a6469934f73205a63a2a2949"),
    "PERF": ('DEFERRED_OWNER_APPROVED: OWN-150-09; no matched run vs v1.4.0, no new-workload calibration / timing; runner 1.0.0-F150.2 refuses PERF / PERFCAL; not a PASS', "not run"),
    "OFFLINE": ('DEFERRED_OWNER_APPROVED: OWN-150-12; no firewall-block round; Q1 / Q2 network monitor (monitored, not disconnected: 0 application connections); not a PASS', "not run"),
    "PF17_500": ('PASS_WITH_EXPLICIT_APPROVED_DEVIATION: 2000 results, 0 failed; DGP 1-2 means met, pmm slope cells outside the bands; DGP 3 expectations met with residual attenuation (V150-PF17-01, OWN-150-10); docs/v1.5.0/pf17/PF17_RESULTS.md', "54a8761d34662ba527342e008423029abdf16958e7fa44986892f8b7018ca972"),
    "AI_REVIEW": ('GO: fresh-context AI reviewer (developer-side, not independent): part A GO with findings (no statistical defect; F1 / F2 / F7 closed, F5 / F6 / F9 P4), Q1 GO, final verdict GO for 241076d as v1.5.0; review/G5_final.md', "7f82b636c6631950e3f984986938069bb3fb8e0c1a5f8aa5b8a3d6795e71ffdd"),
    "PUBLICATION": ('PASS: verified 2026-12-14 00:47 UTC: release v1.5.0 published, Latest, not draft or pre-release; tag v1.5.0 -> 241076d25c36bd223b39f2f4e69f76267b7ecfb0; 8 assets downloaded back from GitHub, all SHA-256 equal SHA256SUMS.txt (byte-identical to the local manifest); no installer', "3066a0692bee77067ae8ff0476993a8812543c0917a7c454bed4665962288458"),
}
STAGE_TEXT = {
    "BUILD": "frozen candidate build and provenance", "FULL_SUITE": "full source suite of record",
    "ATA_PILOT": "frozen ATA pilot", "Q1": "Q1 broad qualification", "Q2": "Q2 complementary qualification",
    "KIT_FROZEN": "frozen acceptance kit SX-ACC-1.5.0-1", "REAL_DISPLAY": "real-display kit + N1 native dialogs",
    "ATA_CONFIGURED": "configured ATA run (adapter 0.10.0)", "PERF": "matched performance vs v1.4.0 (owner idle window)",
    "OFFLINE": "offline firewall-block run", "PF17_500": "PF17 500-replicate calibration run",
    "AI_REVIEW": "fresh-context AI review (G5)", "PUBLICATION": "publication and public hash verification",
}
STATUS_VOCAB = ("PASS", "PASS_WITH_EXPLICIT_APPROVED_DEVIATION", "NOT_RUN", "FAIL", "BLOCKED", "REVIEW_REQUIRED",
                "DEFERRED_OWNER_APPROVED", "NOT_APPLICABLE")
DEV_VOCAB = ("implemented+tested", "refused-with-reason", "known open", "coverage gap", "needs owner decision",
             "decided", "not started")
REVIEWER = "accepted by the fresh-context AI reviewer (G5 final GO; developer-side, not an independent human reviewer)"
SCR = "E:\\sx_v150_work\\{}\\"   # private scratch folders of the workstreams (raw red / green outputs; not published)
N = "docs/v1.5.0/WS_{}_NOTES.md"


def J(xs) -> str:
    return "; ".join(xs)


def split(field: str) -> list[str]:
    return [x.strip() for x in (field or "").replace("\n", " ").split(";") if x.strip()]


def pending(stages) -> str:
    return J(f"PENDING:{s}" for s in stages if QUAL[s] == PENDING) or "none"


# ---- test files ---------------------------------------------------------------------------------------------------
T = "tests/test_v150_{}.py"
MI_MISS, MI_MCAR, MI_PLAN, MI_ENG = T.format("mi_missingness"), T.format("mi_mcar"), T.format("mi_plan"), T.format("mi_engine")
MI_STORE, MI_DIAG, MI_MNAR, MI_MC, MI_PRE = (T.format("mi_store"), T.format("mi_diagnostics"), T.format("mi_mnar"),
                                             T.format("mi_mc"), T.format("mi_predeclared"))
P06, PCORE, PCOND, PSENS, PPRED, PREC_, PREF = (T.format("pool_pf06"), T.format("pool_routes_core"),
                                                 T.format("pool_routes_cond"), T.format("pool_sensitivity"),
                                                 T.format("pool_predictions"), T.format("pool_records"),
                                                 T.format("pool_refusals"))
G_GUI, G_PERS, G_PF15, G_PLAN, G_SENS, G_STORE, G_EXPL = (T.format("migui_gui"), T.format("migui_persist"),
                                                          T.format("migui_pf15"), T.format("migui_plan_gui"),
                                                          T.format("migui_sens"), T.format("migui_store"),
                                                          T.format("migui_explorer"))
TL, TE, TS, TG = T.format("teach_library"), T.format("teach_examples"), T.format("teach_sim"), T.format("teach_gui")
RR, RA, RG, RS = T.format("rcode_routes"), T.format("rcode_adverse"), T.format("rcode_gui"), T.format("rcode_static")
A07, A08, A09, A10 = T.format("carry_a07"), T.format("carry_a08"), T.format("carry_a09"), T.format("carry_a10")
PD, PP, PG, PV = T.format("prec_defects"), T.format("prec_policy"), T.format("prec_gui"), T.format("prec_v14_profile")
KIT, KITC, PF017 = T.format("kit"), T.format("kit_cases"), T.format("kit_pf017")
DOCS_T = T.format("docs")
FIX_A08, FIX_EXPL, FIX_PF102, FIX_PUBLIC, FIX_STATE = (T.format("fix_a08"), T.format("fix_explorer"), T.format("fix_pf102"),
                                                       T.format("fix_public"), T.format("fix_state"))


def t(f: str, *fns: str) -> list[str]:
    return [f"{f}::{x}" for x in fns] if fns else [f]


# ---- handoff decisions OD01-OD26 (handoff 02 / Owner_Decisions.csv, approved 2026-12-11) ---------------------------
OD = [
    ("OD01", "Teaching coverage", "All existing and new methods", "T01,T02"),
    ("OD02", "Educational R code", "Complete practical workflow: fitting, diagnostics, results and plots", "R01,R02"),
    ("OD03", "R code explanations", "Brief explanations only", "R03"),
    ("OD04", "Teaching levels", "Beginner, intermediate, advanced and mathematical", "T03"),
    ("OD05", "Interactive demonstrations", "Yes, including interactive simulations", "T05"),
    ("OD06", "Built-in learning datasets", "Yes, with synthetic nursing, clinical and general research examples", "T06"),
    ("OD07", "Statistical reporting", "Yes, with example results paragraphs, tables and reporting guidance", "T08"),
    ("OD08", "Multiple imputation coverage", "Broadest statistically valid and independently verifiable coverage", "M08,M09"),
    ("OD09", "Automated Model Discovery and imputation", "Include only with a verified selection and validation methodology", "M12"),
    ("OD10", "Teaching workspace integration", "Teaching Studio and directly from every analysis result", "T01,T04"),
    ("OD11", "Multiple imputation configuration", "Automatic recommendations with adjustable advanced settings and user confirmation", "M04"),
    ("OD12", "Number of imputations", "Adaptive recommendations based on missingness and diagnostics, with manual override", "M05"),
    ("OD13", "Original and imputed datasets", "Preserve original data, store imputation sets separately and allow explicit export", "M06"),
    ("OD14", "Missing-data sensitivity analysis", "Include complete-case comparisons, alternative imputation specifications and verified MNAR sensitivity methods", "M11"),
    ("OD15", "Educational R code accuracy", "Require runnable analysis-specific code, verify numerical agreement where equivalent, and disclose any simplifications", "R02,R04"),
    ("OD16", "Educational R code compatibility", "Yes, use standard R packages and standalone code with minimal dependencies", "R05"),
    ("OD17", "Multiple imputation for advanced models", "Implement every defensible and verifiable route; explicitly refuse unsupported combinations", "M09,M10"),
    ("OD18", "Qualification and publication", "Developer and separate AI review agent conduct qualification; conditional publication after all approved gates pass", "Q01,Q08"),
    ("OD19", "Teaching Studio learning modes", "Both standalone learning and analysis-specific teaching", "T01"),
    ("OD20", "Interactive learning exercises", "Include optional quizzes, worked exercises and explanations", "T07"),
    ("OD21", "R code execution", "Copy and export code for external RStudio use only", "R06"),
    ("OD22", "Publication reporting standards", "APA 7, clinical and general scientific reporting conventions", "T08"),
    ("OD23", "Imputation project storage", "Compressed storage, size estimates, configurable resource limits and explicit deletion", "M06,M07"),
    ("OD24", "Imputation results presentation", "Pooled results by default, with individual estimates and between-imputation variability available", "M08,M13"),
    ("OD25", "Teaching content architecture", "Versioned, structured teaching library with automated coverage and correctness tests", "T02,T09"),
    ("OD26", "Development boundaries", "Require explicit justification and owner approval for any mandatory scope reduction", "Q02,Q08"),
]

TODO = "tasks/todo.md (section v1.5.0, integration log)"
OWNER_DECISIONS = [   # id, date, topic, decision, alternatives / impact, requirement ids, defect ids, evidence
    ("OWN-150-01", "2026-12-11", "Offline qualification method",
     "The offline check is a temporary Windows Firewall outbound block per program (the portable StatExplore.exe and the "
     "bundled R), not a physical network disconnect.",
     "Alternative: physical disconnection (not required). The socket monitor stays supplementary.", "A04,Q07", "",
     TODO + "; docs/v1.5.0/KIT_FQ150_NOTES.md (offline stage)"),
    ("OWN-150-02", "2026-12-11", "Matched performance window",
     "Matched performance v1.4.0 vs v1.5.0 runs in an idle window that the owner provides.",
     "Loaded runs are not treated as idle (handoff 11 section 5).", "Q06", "", TODO),
    ("OWN-150-03", "2026-12-12", "MI test run and set-manifest privacy fix",
     "The mi workstream test run is permitted (100 passed) and its privacy fix is merged: imputation set manifests "
     "record a neutral data-folder placeholder instead of the local work folder (e96978c, merged 1ec148b).",
     "Without it, project files with imputation sets would embed a local (possibly profile) path.", "A05,M06",
     "V150-MI-01", TODO + "; " + N.format("MI") + " section 2.4; " + N.format("MIGUI") + " section 7 item 1"),
    ("OWN-150-04", "2026-12-12", "Design-aware multilevel / survey imputation (MI-R12, MI-R13, MI-R14, MI-R20)",
     "Refused with a stable capability id and a visible reason; no new R packages (the only new runtime package stays "
     "mice 3.20.0).",
     "Alternative not taken: approve and verify additional packages (e.g. pan / lme4-based mice 2l.* methods or jomo). "
     "Impact: multilevel / longitudinal / survey analyses cannot be pooled from verified design-aware imputations in "
     "v1.5.0; single-level plans on clustered data carry mi.plan.single_level_fcs.", "M09,M10", "",
     TODO + "; " + N.format("MI") + " section 9 item 3; " + N.format("POOL") + " (MI-R12..R14, R20)"),
    ("OWN-150-05", "2026-12-12", "F140-QUAL-01 disposition",
     "Reclassified to a P4 monitoring item: the A09 root cause of the single v1.4.0 occurrence is not established; the "
     "silent-loss mechanisms are fixed (red / green); the threshold is unchanged; any recurrence records the redraw log.",
     "Alternative not taken: keep the P3 open until N further frozen A7 runs under load show no timeout (measures "
     "recurrence only, not cause).", "A09", "F140-QUAL-01", TODO + "; " + N.format("CARRY") + " (A09)"),
    ("OWN-150-06", "2026-12-12", "Real-display runs",
     "Real-display runs (kit -RealDisplay, N1 native dialogs, operator steps) are allowed when prompted.",
     "Needed for F140-QUAL-04 closure and handoff 11 section 6; offscreen runs are never a substitute.", "A10,Q07",
     "F140-QUAL-04", TODO),
    ("OWN-150-07", "2026-12-12", "Offline block also covers Rterm.exe and R.exe",
     "The temporary firewall block also covers the bundled R\\bin\\x64\\Rterm.exe and R.exe (the processes that run R "
     "code when started by Rscript).",
     "Without it the offline evidence would not cover the process that actually runs the R code.", "A04,Q07", "",
     TODO + "; docs/v1.5.0/KIT_FQ150_NOTES.md (finding 2)"),
    ("OWN-150-08", "2026-12-12", "Permanent Fixtures v0.17.0 public archive",
     "The carried PF055_085 files that contain the owner's e-mail are published as a sanitized public derivative, "
     "verified against the private originals (the private v0.17.0 archive keeps the carried bytes, append-only).",
     "Alternative not taken: publish the carried bytes unchanged (privacy) or drop the files (breaks append-only "
     "lineage). Implementation finding (fix workstream): the files contain the owner's account name in repository "
     "URLs, not an e-mail address (the kit's scan matched the address's local part); the derivative replaces that "
     "account name (public 6889fd97…, private 6ab3de15…); owner confirmed the sanitized public copy on 2026-12-12 after "
     "this finding.", "Q08", "V150-PF-01",
     TODO + "; docs/v1.5.0/KIT_PF017_NOTES.md section 7; docs/v1.5.0/WS_FIX_NOTES.md item 2"),    ("OWN-150-09", "2026-12-12", "Performance qualification deferred",
     "The matched performance run against v1.4.0 and the new-workload calibration / timing (idle-machine window) are "
     "deferred for v1.5.0; every other qualification stage is run. Performance (G4) is recorded as DEFERRED_OWNER_APPROVED, "
     "not PASS.",
     "Owner decision in session: 'skip the performance review for now, but do the others'. The runner as delivered had no "
     "deferral mechanism (seal / Q1 / Q2 refused with perf unbound); runner 1.0.0-F150.1 adds a predeclared disposition "
     "that refuses any PERF / PERFCAL round and labels every Q1 / Q2 / OFFLINE session. The acceptance kit's own "
     "measurements (cases 60, 61, A3, B1) remain the only timing evidence; the perf code, contract and driver are kept "
     "for a later run.", "G4,ATA-G5", "", TODO),    ("OWN-150-10", "2026-12-12", "PF102 (V15-PF17) pmm slope cells: document",
     "The 500-replicate calibration met its predeclared criteria / expectations in 4 of 6 MI cells; the two regression-slope "
     "cells under pmm (coverage 0.900 / 0.926, bias -0.029 / -0.024) miss the bands. Documented as known limitation "
     "V150-PF17-01 (P4) with the numbers in the release notes; no application change, default method unchanged.",
     "A diagnostic rerun of the same replicates with norm meets every band (engine, pooling and experiment correct; a pmm "
     "property, mice's own default). Alternatives not taken: an in-app caution line, or norm as the default.",
     "PF17_500,G1", "V150-PF17-01", "docs/v1.5.0/pf17/PF17_RESULTS.md"),
    ("OWN-150-11", "2026-12-12", "Educational R code NOT_AVAILABLE list approved",
     "The INT-150-11 list of routes whose concise educational code is NOT_AVAILABLE (reason shown, exact full "
     "reproducibility code available) is approved as-is for v1.5.0.",
     "Raised by the G5 review (part A, F1) as a material inability needing owner approval; the routes may be added in a "
     "later release.", "R01,R02,R04", "", "INT-150-11; docs/v1.5.0/WS_RCODE_NOTES.md section 6"),    ("OWN-150-12", "2026-12-13", "Offline firewall check deferred; publish without further approval",
     "The elevated offline (temporary firewall block) round is deferred to the next version and recorded as "
     "DEFERRED_OWNER_APPROVED, not PASS; Q1 / Q2 carry network-monitor evidence (monitored, not disconnected). Publication "
     "proceeds without further owner approval once all remaining checks pass.",
     "Owner in session: 'release without the admin check step ... If it requires an offline check, we can do that next "
     "version'. Supersedes the offline part of OWN-150-01 / OWN-150-07 for v1.5.0 only.", "G4,ATA-G5,G6", "", TODO),
]

INTEGRATOR_DEFAULTS = [   # proposed defaults, OPEN for owner ratification
    ("INT-150-01", "Welch complete-data df for MI (MI-R01, MI-R11)",
     "nu_com = the minimum per-imputation Welch df (declared, conservative).",
     "Alternative: the mean of the per-imputation Welch df.", "M08,M09", N.format("POOL") + " open issue 1"),
    ("INT-150-02", "prop_one under MI (MI-R10)",
     "Pooled on the logit Wald scale and labelled as such (the production single-data route uses the score test / Wilson).",
     "Alternative: refuse prop_one under MI.", "M09", N.format("POOL") + " open issue 2"),
    ("INT-150-03", "Logistic convergence control under MI (MI-R04)",
     "The production glm default control (epsilon 1e-8) is kept and disclosed: its covariance is about 1e-4 relative "
     "from the fully converged MLE; the frozen inherited analysis is not changed.",
     "Alternative: tighter convergence for pooled fits only (would differ from the single-data route).", "M09",
     N.format("POOL") + " open issue 6"),
    ("INT-150-04", "D3 joint test",
     "D3 is not implemented: D1 covers the joint tests of every enabled route; D2 only for statistic-only analyses; "
     "no LRT / D2 / D3 for quasi or Gamma (mi.metric.lrt_quasi).", "Alternative: implement and verify D3.", "M10",
     N.format("POOL") + " (M08 / open issue 4)"),
    ("INT-150-05", "Adaptive precision default floor",
     "The default keeps the 3-decimal floor (at least 4 significant digits and 3 decimals) because it is the accepted "
     "ATA display contract (qa/ata_adapter/controller/display.py precise_enough).",
     "Alternative: relax the floor (requires an ATA display-contract change).", "A11", N.format("PREC") + " section 5"),
    ("INT-150-06", "Export format",
     "Exports keep the v1.4 text format (V15-PREC01 golden, byte-identical) unless the user opts in.",
     "Alternative: exports follow the display policy by default.", "A11", N.format("PREC") + " sections 1, 5"),
    ("INT-150-07", "Project file format 3",
     "Format 3 is written only when a project holds imputation sets; every other project stays format 2 "
     "(byte-compatible); v1.4 refuses a format-3 file ('newer version') instead of dropping the sets on its next save.",
     "Alternative: always write format 2 and accept silent loss of the sets in older versions (not recommended).",
     "M06,A05", N.format("MI") + " section 9 item 1"),
    ("INT-150-08", "Short MI educational code status",
     "The concise MI educational code (mice(m =, seed =)) is labelled EQUIVALENT_ESTIMAND_DIFFERENT_METHOD: its draws "
     "differ from the app's per-chain streams (not exact for the draws); its section 'Pool StatExplore's own "
     "imputations' reproduces the app's pooled estimates / SE / df; exact replay = the full reproduction code.",
     "Alternative: show only the exact reproduction code for MI.", "R02,R04,M13",
     N.format("MI") + " section 9 item 2; " + N.format("MIGUI") + " section 2.3"),
    ("INT-150-09", "MI random-number design",
     "One chain per imputation on L'Ecuyer-CMRG streams (independent, extendable, replayable) instead of one "
     "mice(m, seed) call; an extension uses the next unused streams.",
     "Alternative: a single mice(m, seed) call (not extendable without changing earlier draws).", "M05,M06",
     N.format("MI") + " section 2.4, section 9 item 2"),
    ("INT-150-10", "Word / PDF exports and the display policy",
     "Word / PDF / report exports follow the display policy only when the user opts in (setting 'Use in Word / PDF / "
     "report exports'); default = v1.4 text profile.", "Alternative: follow the display policy by default.", "A11",
     N.format("PREC") + " section 5 item 2"),
]

RCODE_NOT_AVAILABLE = (
    "mixed.mblogit (PQL multinomial mixed model); nlme with an uncorrelated slope or a nested cluster; mixed models with "
    "locally numbered ids (id_policy = local); forced-exact pairwise Wilcoxon; ordinal one-sample sign / signed-rank "
    "(category-position reference); categorical-coded survey weight / FPC columns; eda.eda_plot; Screening / AMD "
    "validation / comparisons (multi-fit pipelines); MI: Welch t, interactions / polynomial terms, per-target donors "
    "and the conditional MI routes (exact reproduction code available)")

OTHER_DECISIONS = [   # id, date, kind, topic, decision, alternatives, reqs, defects, evidence, status
    ("INT-150-11", DATE, "OWNER_REVIEW_LIST", "Educational R code NOT_AVAILABLE routes",
     "Routes without a concise faithful workflow show NOT_AVAILABLE with the reason and a pointer to the exact "
     "Full reproducibility code: " + RCODE_NOT_AVAILABLE + ".",
     "Each listed route is a material inability of the concise view only (exact code stays available); the owner may "
     "ask for any of them to be implemented.", "R01,R02,R04", "",
     N.format("RCODE") + " section 6; " + N.format("MIGUI") + " section 2.3", "APPROVED (OWN-150-11)"),
    ("INT-150-12", DATE, "RECORD", "Historical test binding of the v1.4.0 records",
     "Five inherited tests that rebuild the published v1.4.0 registers run only on the v1.4.0 build / records tree "
     "(computed skip V140_BUILD_ONLY); on v1.5.0 a new test asserts the generator's fail-closed refusal. Evidence: "
     "pinned worktree of records commit ceca7f1, 20 passed.",
     "Alternative: rebind the v1.4.0 records to the v1.5 source (would falsify the v1.4.0 records).", "Q03", "",
     "docs/v1.5.0/HISTORICAL_TEST_BINDING.md", "RECORDED"),
    ("INT-150-13", DATE, "INTEGRATOR_DEFAULT", "README-dependent v1.4.0 record tests after the version change",
     "The README current-version line becomes '**Current version: 1.5.0**'. The v1.4.0 / beta.3 record tests that read "
     "README.md accept a later stable successor whose README keeps the '1.4.0 final corrections' and beta.3 history "
     "entries (successor-aware, like the beta.3 record when 1.4.0 replaced it: SUCCESSOR_README); every other assertion "
     "is unchanged.",
     "Alternative: keep the README at 1.4.0 (would misstate the version shipped in the 1.5.0 portable).", "Q03", "",
     "tests/test_f140_docs.py, tests/test_b3_docs.py, docs/v1.4.0-beta.3/make_registers.py", "PROPOSED_PENDING_OWNER_RATIFICATION"),
    ("INT-150-14", DATE, "INTEGRATOR_DEFAULT", "PF102 / V15-PF17 calibration design selection",
     "The pinned design.json (500 replicates, m = 10, 3 DGPs including the misspecified-interaction adverse control) is "
     "the PF102 design. Handoff 09 asks for 'selected justified DGPs' with adverse bias from 'misspecified/missing "
     "interaction or leakage': the misspecified-interaction DGP covers the first; leakage is evidenced in PF097 "
     "(V15-PF12, mice ignore= held-out perturbation experiment); MI-R04 / MI-R05 have no calibration DGP and rely on "
     "their oracle cases (V15-PF07). The design was pinned (7cea45e) before any 500-replicate result.",
     "Alternative: a new design version with a leakage variant and logistic / Poisson DGPs before the long run (never an "
     "edit of the pinned design.json).", "M08,M09,M11", "V150-PF-02",
     "docs/v1.5.0/WS_FIX_NOTES.md items 1.1, 1.3; tests/fixtures/v150/V15-PF17/design.json; handoff 09",
     "PROPOSED_PENDING_OWNER_RATIFICATION"),
    ("INT-150-15", DATE, "INTEGRATOR_DEFAULT", "Performance design for the new MI / education workloads",
     "Scaling grid plus one large-n run; calibration 3 + 1 and timing 5 + 1 repetitions; at most 2.5 h per session; "
     "absolute ceilings: Cancel <= 5 s, UI stall p95 <= 250 ms, peak commit <= 4 GB. Inherited benchmarks unchanged at "
     "1 warm-up + 10 interleaved pairs with their thresholds. Predeclared before any result (handoff 11 section 5).",
     "Alternative: the inherited 1 + 10 pair design for the new workloads (no v1.4 predecessor to pair with).",
     "Q06,A06", "", "handoff 11 section 5; docs/v1.5.0/KIT_FQ150_NOTES.md (PERF new workloads)",
     "PROPOSED_PENDING_OWNER_RATIFICATION"),
    ("INH-150-01", "2026-12-11", "INHERITED_OWNER_DECISION", "Deferred v1.8 scope",
     "Installed operation, installer / upgrade / rollback / uninstall, physical display scaling, accessibility and "
     "clean-machine / VM qualification stay deferred to v1.8 (handoff 01 section 2, 11 section 1); deferred, never PASS.",
     "", "A04,Q07", "", "handoff 01 section 2; handoff 11 sections 1, 6", "APPROVED"),
    ("INH-150-02", "2026-12-11", "INHERITED_OWNER_DECISION", "v1.4 waivers are build-specific",
     "The v1.4.0 timeout / real-display / monitor-only waivers do not apply to v1.5.0; any new material exception needs "
     "a new explicit owner approval before publication.", "", "Q02,Q07,Q08", "",
     "handoff 02 (additional directions); handoff 11 section 1", "APPROVED"),
]

# ---- requirement rows (07) ------------------------------------------------------------------------------------------
Q12 = ("Q1", "Q2")
REQ = {   # id -> dev_status, implementation_path, tests, evidence, stages, decisions, notes
    "A01": ("implemented+tested", "baseline verified by the integrator (tasks/todo.md Phase 0): v1.4.0 tag -> fa919a9, "
            "published manifest and assets match handoff 01 section 2",
            t(KIT, "test_KIT150_contract_identity_inherited_345_unchanged")
            + t("tests/test_f140_docs.py", "test_f140_docs_generator_refuses_a_non_build_tree"),
            "E:\\sx_v150_work\\base\\ (v1.4.0 assets, hashes); docs/v1.5.0/HISTORICAL_TEST_BINDING.md",
            ("BUILD", "Q1", "Q2"), "INT-150-12", "candidate identity binding (BINDING_F150) PENDING:BUILD"),
    "A02": ("implemented+tested", "gui/main_window.py (19 sections: + Missing Data & Imputation, + Teaching Studio 2.0; "
            "inherited Teaching Studio and five R views kept)",
            t("tests/test_gui.py", "test_sidebar_sections") + t(TG, "test_T01_main_window_has_studio_and_keeps_inherited_page")
            + t(RG, "test_R01_three_modes_educational_default_exact_views_retained"),
            N.format("TEACH") + "; " + N.format("RCODE") + "; " + N.format("MIGUI"), Q12 + ("KIT_FROZEN",), "", ""),
    "A03": ("implemented+tested", "core/registry.py (mi_capability, mi_pool operation, UI_REFUSALS, refusal_id); "
            "mi/records.py (sx-mi-pooled-result/1.0); typed records unchanged (schema 0.11)",
            t(G_GUI, "test_A08_registry_mi_pool_operation_matches_the_route_registry")
            + t(MI_PLAN, "test_M07_every_capability_id_has_reason_and_registry_lookup")
            + t(PREF, "test_MI_R22_every_route_registered_and_every_production_key_decided")
            + t(PREC_, "test_M13_seal_verify_and_tamper_detection")
            + t(A07, "test_A07_od01_genuine_v140_records_get_a_read_time_notice_and_stay_unchanged"),
            N.format("MIGUI") + " section 2.2; " + N.format("POOL") + " (M13)", Q12 + ("ATA_CONFIGURED",), "", ""),
    "A04": ("implemented+tested", "pyproject.toml / packaging/statexplore.spec (teaching library data shipped); mice "
            "3.20.0 the only new R package (r/packages.lock.json unchanged, ATA pin)",
            t(KIT, "test_KIT150_runtime_data_files_ship_in_wheel_and_frozen_build")
            + t(RS, "test_R05_tested_package_versions_match_the_pinned_library")
            + t(RA, "test_R05_missing_package_gives_install_instructions_not_a_fallback"),
            "docs/v1.5.0/WS_KIT_NOTES.md section 2; docs/v1.5.0/KIT_FQ150_NOTES.md (offline stage)",
            ("BUILD", "Q1", "OFFLINE"), "OWN-150-12; INH-150-01",
            "actual disconnected launch / run / export DEFERRED_OWNER_APPROVED (OWN-150-12); Q1 / Q2 network monitor: 0 "
            "application connections"),
    "A05": ("implemented+tested", "mi/store.py (atomic save, trust root), core/project.py (format 3), export/edu_data.py "
            "and export/bundle.py (staged, consent), mi/engine.py (data-folder placeholder)",
            t(MI_STORE, "test_M06_pf16_atomic_write_failure_keeps_previous_file",
              "test_M06_export_requires_explicit_consent_and_keeps_ids")
            + t(G_PERS, "test_M06_format3_migration_on_copy_autosave_recovery_and_reopen")
            + t(G_GUI, "test_M06_export_needs_explicit_consent_and_original_rows_only_when_opted_in")
            + t(RG, "test_R06_export_default_is_code_only_and_consent_adds_separate_data")
            + t(MI_ENG, "test_M06_reproduction_script_replays_the_set_in_plain_rscript"),
            N.format("MI") + " section 2.5; " + N.format("MIGUI") + "; " + N.format("RCODE"), Q12,
            "OWN-150-03; INT-150-07", ""),
    "A06": ("implemented+tested", "mi/engine.py (progress, cancel, journal), mi/defaults.py ResourceLimits, "
            "teaching_library/simulate.py (work budget, cancel), export/edu_data.py (MAX_CELLS, cancel)",
            t(MI_ENG, "test_M07_cancel_yields_explicitly_incomplete_set_not_poolable",
              "test_M07_crash_journal_recovers_as_incomplete")
            + t(MI_STORE, "test_M06_size_limits_checked", "test_M06_pf16_decompression_bound")
            + t(G_GUI, "test_M07_cancel_gives_explicitly_incomplete_set_and_pooling_is_refused")
            + t(TS, "test_T05_sim_cancel_returns_nothing")
            + t(RA, "test_R06_V15_PF15_no_consent_large_export_and_cancellation") + t(FIX_STATE),
            N.format("MI") + " section 3 (predeclared limits); " + N.format("FIX") + " item 4 (no R start after close)",
            Q12 + ("PERF",), "OWN-150-09; INT-150-15",
            "resource limits and cancellation implemented and tested; the MI / teaching performance budgets stay uncalibrated "
            "because the timing round is DEFERRED_OWNER_APPROVED (OWN-150-09)"),
    "A07": ("implemented+tested", "analysis/model_terms.py design_map; core/effects.py TERM_EFFECTS; "
            "core/typed_adapters.py; core/typed_result.py verify_stored (read-time notice); analysis/interpret.py; "
            "analysis/reporting.py", t(A07),
            "red " + SCR.format("carry") + "red_out\\a07_red_v140.txt (8 failed on v1.4.0); green green_out\\a07_green.txt "
            "(8 passed); kit C15.a07.basis_wording, C15.a07.historical_notice; PF104 golden",
            Q12 + ("KIT_FROZEN",), "", "lm_hierarchical records no design: its coefficients read 'not verified' (honest)"),
    "A08": ("implemented+tested", "visible 'Unavailable: <reason> [UI-...]' lines, ids declared once in "
            "core/registry.UI_REFUSALS; GUI pages and widgets (carry A08 list); MI workspace RefusalNote lines",
            t(A08) + t(FIX_A08) + t(G_GUI, "test_A08_M05_refusals_are_visible_with_ids",
                       "test_A08_keyboard_reaches_refusals_and_actions_have_accessible_names"),
            "red " + SCR.format("carry") + "red_out\\a08_red_v140.txt (11 failed / 1 passed positive control); green "
            "green_out\\a08_green.txt (12 passed); kit C15.a08.*",
            Q12 + ("KIT_FROZEN", "REAL_DISPLAY"), "",
            "the two remaining tooltip-only sites are corrected (V150-A08-01: UI-STUDIO-FAVOURITE, UI-TEACH-BACKEND)"),
    "A09": ("decided", "gui/pages/studio.py (every requested drawing ends visibly; redraw_log), acceptance/cases_a7.py "
            "(timeout diagnostics only; threshold 300 s unchanged)", t(A09),
            "red " + SCR.format("carry") + "red_out\\a09_red_v140.txt (4 failed); green green_out\\a09_green.txt "
            "(4 passed); fuzz / injection / loaded traces " + SCR.format("carry") + "a09\\traces\\",
            Q12 + ("KIT_FROZEN",), "OWN-150-05",
            "root cause of the single v1.4.0 occurrence NOT established; silent-loss mechanisms fixed; P4 monitoring"),
    "A10": ("implemented+tested", "acceptance/native_dialogs.py (separate UI Automation process), acceptance/native_suite.py "
            "(case N1, real display only), packaging/acceptance_kit/Run_Acceptance.ps1 (-RealDisplay, -NativeDialogs)",
            t(A10) + t(KIT, "test_KIT150_N1_offscreen_is_blocked_never_a_pass",
                       "test_KIT150_full_run_with_an_in_process_widget_dialog_fails"),
            "red: real display v1.4.0 0xC0000005 (" + SCR.format("carry") + "a10\\kitreal_red_b3.txt); green: N1 9/9 on "
            "the real display from source (carry run); offscreen 3 passed + 1 declared skip (opt-in real-display test)",
            ("KIT_FROZEN", "REAL_DISPLAY"), "OWN-150-06",
            "real-display B2 / B3 kit re-run and full -RealDisplay kit PENDING:REAL_DISPLAY"),
    "A11": ("implemented+tested", "core/numfmt.py (one authority), gui/result_view.py, gui/models.py, "
            "gui/widgets/precision.py, analysis/reporting.py, export/exporters.py (v1.4 profile unless opted in), "
            "gui/pages/dataset_explorer.py (missing %)",
            t(PP) + t(PG) + t(PV) + t(PD) + t(G_EXPL) + t(FIX_EXPL),
            "docs/v1.5.0/PRECISION_POLICY.md; V15-PREC01 golden (PF103); red " + SCR.format("prec")
            + "red_defects_v140.txt (6 failed on v1.4.0); migui red tests/fixtures/v150/migui/red_v140_explorer.txt; kit P15.*; ATA-219",
            Q12 + ("KIT_FROZEN", "ATA_CONFIGURED"), "INT-150-05; INT-150-06; INT-150-10",
            "pages that compose their own HTML update on their next display, not live (prec known open)"),
    "M01": ("implemented+tested", "mi/missingness.py; GUI Overview / Patterns tabs (gui/pages/missing_data.py)",
            t(MI_MISS, "test_M01_*") + t(MI_PRE, "test_M01_predeclared_cell_state_codes_and_precedence")
            + t(G_PLAN, "test_M01_M04_declared_codes_structural_rules_and_plan_editors"),
            "V15-PF01 (PF086) expected.json; PF042 accepted masks / counts", Q12, "", ""),
    "M02": ("implemented+tested", "mi/missingness.py (overview, patterns, comparisons, heatmap payload); GUI tabs",
            t(MI_MISS, "test_M02_*") + t(G_GUI, "test_M01_M13_full_flow_missingness_plan_run_pooled_code_and_persistence"),
            "V15-PF01; Welch vs scipy, Holm family", Q12, "", ""),
    "M03": ("implemented+tested", "mi/mcar.py (Little's test, ML EM convention, typed refusals); GUI Diagnostics / MCAR",
            t(MI_MCAR) + t(MI_PRE, "test_M03_predeclared_mcar_convention_and_tolerances"),
            "V15-PF02 (PF087): norm::em.norm + Little d2 in R (reference library) and fixed-parameter formula; kit "
            "M15.mcar.*", Q12 + ("KIT_FROZEN",), "", ""),
    "M04": ("implemented+tested", "mi/plan.py (recommend / assess / confirm), mi/engine.py; GUI Imputation Plan "
            "(confirmation required)",
            t(MI_PLAN, "test_M04_*") + t(MI_ENG, "test_M04_*") + t(MI_PRE, "test_M04_predeclared_pmm_and_flag_thresholds")
            + t(G_PLAN, "test_M01_M04_declared_codes_structural_rules_and_plan_editors"),
            "V15-PF03 / PF04 / PF05 (PF088-PF090) native mice 3.20.0 replay, bit-identical hex; kit G15.k01",
            Q12 + ("KIT_FROZEN",), "", ""),
    "M05": ("implemented+tested", "mi/plan.py (adaptive m, MC-error rule, budget), mi/engine.py extend (new streams)",
            t(MI_PLAN, "test_M05_*") + t(MI_MC) + t(MI_ENG, "test_M05_pf13_extension_uses_new_independent_streams_and_keeps_parent")
            + t(MI_PRE, "test_M05_*") + t(G_GUI, "test_A08_M05_refusals_are_visible_with_ids")
            + t(G_PLAN, "test_M05_extend_set_on_new_streams_and_MI_R17_prediction_grid"),
            "V15-PF13 (PF098) rule table and designed MC experiment (ratio 0.873 within [0.4813, 1.7383])",
            Q12, "INT-150-09", ""),
    "M06": ("implemented+tested", "mi/store.py, core/project.py (format 3 only with sets), GUI Imputation Sets",
            t(MI_STORE) + t(MI_ENG, "test_M06_reproduction_script_replays_the_set_in_plain_rscript")
            + t(G_GUI, "test_M06_*") + t(G_PERS) + t(G_STORE),
            "V15-PF16 storage list (PF101); kit M15.set.save_reopen, G15.k05, G15.k06", Q12 + ("KIT_FROZEN",),
            "OWN-150-03; INT-150-07; INT-150-09", ""),
    "M07": ("implemented+tested", "mi/diagnostics.py, mi/engine.py (failure accounting, cancel / crash = incomplete)",
            t(MI_DIAG) + t(MI_ENG, "test_M07_*") + t(G_GUI, "test_M07_cancel_gives_explicitly_incomplete_set_and_pooling_is_refused"),
            "real mice runs; kit G15.k03", Q12 + ("KIT_FROZEN",), "", ""),
    "M08": ("implemented+tested", "mi/pooling.py (scalar / vector Rubin, Barnard-Rubin df as mice 3.20.0, D1, D2, log p)",
            t(P06) + t(PREC_, "test_M08_*"),
            "V15-PF06 (PF091) mice / mitml / exact rational / 100-digit mpmath; PF043 anchors; kit M15.pool.pf06_rubin; ATA-216",
            Q12 + ("KIT_FROZEN", "ATA_CONFIGURED", "PF17_500"), "INT-150-01", ""),
    "M09": ("implemented+tested", "mi/routes.py, mi/route_capabilities.py (route matrix 08)",
            t(PCORE) + t(PCOND) + t(PREF),
            "V15-PF07 / PF08 (PF092 / PF093) native R + numpy / scipy oracles; mi_route_matrix_v1.5.0.csv; ATA-217",
            Q12 + ("KIT_FROZEN", "ATA_CONFIGURED", "PF17_500"), "OWN-150-04; INT-150-01; INT-150-02; INT-150-03",
            "MI-R12/R13/R14/R20 refused (owner decision); MI-R09 / R10 / R17 partial configurations"),
    "M10": ("implemented+tested", "mi/pooling.py (contrasts from the same Q_i / U_i, D1, D2), mi/routes.py (term tests), "
            "MI-R17 predictions",
            t(P06, "test_M08_M10_rubin_vector_contrasts_and_D1", "test_M10_D2_matches_mice_D2_chisq")
            + t(PCORE, "test_MI_R03_contrasts_and_D1_joint_tests_match_mitml") + t(PPRED),
            "V15-PF06, PF11 (PF096) native predict + algebra; mitml .D1", Q12, "INT-150-04",
            "custom contrasts / joint tests not editable in the GUI (API exists): V150-MIGUI-02"),
    "M11": ("implemented+tested", "mi/mnar.py (delta-adjusted mnar.norm / mnar.logreg), mi/sensitivity.py "
            "(prespecified plan, tipping, complete-case, alternative plan), GUI Sensitivity",
            t(MI_MNAR) + t(PSENS) + t(G_SENS),
            "V15-PF10 / PF10a (PF095, PF095-a) native mnar.norm / mnar.logreg + algebra; kit G15.k09",
            Q12 + ("KIT_FROZEN", "PF17_500"), "", ""),
    "M12": ("refused-with-reason", "mi/amd_mi.py (mi.route.r18.refused, mi.route.r19.refused); v1.4 AMD validation "
            "deferrals unchanged", t(PREF, "test_MI_R18_R19_amd_refusals_and_ignore_evidence"),
            "V15-PF12 (PF097): mice 3.20.0 ignore= leaks for polr / polyreg (adversarial held-out perturbation); kit "
            "M15.refused.r18_r19", Q12 + ("KIT_FROZEN",), "",
            "OD09 allows AMD+MI only with a verified methodology; none verified -> reasoned conditional refusal"),
    "M13": ("implemented+tested", "mi/records.py (sx-mi-pooled-result/1.0, seal / verify / display), mi/results.py "
            "(AnalysisResult kind mi_pooled), GUI Pooled Analyses",
            t(PREC_, "test_M13_*") + t(PCORE, "test_M13_pooled_record_carries_per_imputation_and_variance_components")
            + t(G_GUI, "test_M01_M13_full_flow_missingness_plan_run_pooled_code_and_persistence",
                "test_M06_delete_set_with_dependent_result_keeps_result_viewable_and_marks_replay_unavailable"),
            "kit M15.record.sealed, G15.k07", Q12 + ("KIT_FROZEN",), "INT-150-08", ""),
    "T01": ("implemented+tested", "gui/pages/teaching_studio.py, gui/teach_link.py (Learn about this on every result "
            "surface), teaching_library/render.py routes_for_result (MI kinds)",
            t(TG, "test_T01_*") + t(G_GUI, "test_M01_M13_full_flow_missingness_plan_run_pooled_code_and_persistence")
            + t(G_SENS), N.format("TEACH") + "; " + N.format("MIGUI") + " section 2.4", Q12 + ("REAL_DISPLAY",), "", ""),
    "T02": ("implemented+tested", "teaching_library (126 lessons, 469 production routes, 0 uncovered)",
            t(TL, "test_T02_*") + t(KITC, "test_KIT150_red_uncovered_route_fails_coverage"),
            "method_coverage_v1.5.0.csv (97 rows); kit T15.coverage_complete", Q12 + ("KIT_FROZEN",), "", ""),
    "T03": ("implemented+tested", "teaching_library lessons (four levels, shared facts)", t(TL, "test_T03_*") + t(TG, "test_T03_level_switch_keeps_facts"),
            "V15-PF14 (PF099) lesson R checks in native R (rel 1e-9)", Q12, "", ""),
    "T04": ("implemented+tested", "teaching_library search / browse / glossary / formula; Teaching Studio 2.0 sidebar",
            t(TL, "test_T04_*") + t(TG, "test_T04_*"), N.format("TEACH"), Q12, "", ""),
    "T05": ("implemented+tested", "teaching_library/simulate.py (SIM01-SIM11, seeded, cancel, budget)",
            t(TS) + t(TG, "test_T05_*"), "V15-PF14 sim_reference.R / .json; kit T15.sim_seed_replay",
            Q12 + ("KIT_FROZEN", "REAL_DISPLAY"), "", ""),
    "T06": ("implemented+tested", "teaching_library/datasets.py (12 synthetic datasets), examples.py (73 worked examples)",
            t(TE) + t(TG, "test_T06_*"), "V15-PF14 examples_reference.R (native R, rel 1e-7; documented exceptions "
            "ex.C42 / ex.C49 rel 1e-5); kit T15.sandbox_no_mutation", Q12 + ("KIT_FROZEN",), "", ""),
    "T07": ("implemented+tested", "teaching_library/exercises.py (220 exercises)", t(TL, "test_T07_*") + t(TG, "test_T07_*"),
            N.format("TEACH"), Q12, "", ""),
    "T08": ("implemented+tested", "teaching_library/render.py result_report (APA 7 / clinical / general)",
            t(TL, "test_T08_*"), N.format("TEACH"), Q12, "", ""),
    "T09": ("implemented+tested", "teaching_library manifest (schema sx-teaching-library/2), overlay_rev1.json, Markdown export",
            t(TL, "test_T09_*") + t(TG, "test_T09_copy_and_export_same_bytes")
            + t(KITC, "test_KIT150_red_teaching_pins_fail_their_checks"),
            "kit T15.library_loads", Q12 + ("KIT_FROZEN", "AI_REVIEW"), "",
            "citations flagged for spot-check by the reviewer (WS_TEACH_NOTES.md section 5 item 6)"),
    "R01": ("implemented+tested", "export/edu_code.py, export/edu_code_routes/ (route table), gui/edu_code_panel.py "
            "(three tabs; five exact views kept)",
            t(RS, "test_R01_*") + t(RG, "test_R01_three_modes_educational_default_exact_views_retained"),
            "kit R15.routes_complete, R15.window_default_tab", Q12 + ("KIT_FROZEN",), "INT-150-11", ""),
    "R02": ("implemented+tested", "export/edu_code_routes/record.py (immutable record only), export/edu_data.py, "
            "mi/edu_binding.py + export/edu_code_routes/mi.py (MI binding)",
            t(RA, "test_R02_*") + t(RR, "test_R04_V15_PF15_route_agrees_in_fresh_R") + t(G_PF15),
            "V15-PF15 (PF100) fresh Rscript --vanilla with the pinned library", Q12 + ("KIT_FROZEN",),
            "INT-150-08; INT-150-11", "PF15 coverage gaps listed in WS_RCODE_NOTES.md section 6"),
    "R03": ("implemented+tested", "brief line explanations, Explanation button",
            t(RS, "test_R03_templates_and_routes_explain_major_lines_briefly"), N.format("RCODE"), Q12, "", ""),
    "R04": ("implemented+tested", "EduCode status invariants (EXACT_EQUIVALENT / EQUIVALENT_ESTIMAND_DIFFERENT_METHOD "
            "with differences / NOT_AVAILABLE / ILLUSTRATIVE_TEMPLATE)",
            t(RR) + t(G_PF15) + t(RS, "test_R01_status_invariants_of_EduCode"),
            "73 PF15 route cases + 11 design configurations in fresh R; 6 MI cases (MI-R01a..R05); kit R15.fresh_r_agreement, "
            "G15.k08; ATA-218", Q12 + ("KIT_FROZEN", "ATA_CONFIGURED"), "INT-150-08; INT-150-11", ""),
    "R05": ("implemented+tested", "export/edu_code_routes/static.py (static scan), rsafe.py (safe names), writer.py",
            t(RS, "test_R05_*") + t(RA, "test_R05_*"), "82 templates run in fresh R", Q12, "", ""),
    "R06": ("implemented+tested", "no Run / Console control; copy / save visible bytes; consent default code only",
            t(RG, "test_R06_*") + t(TG, "test_R06_code_tab_copy_save_no_run_button")
            + t(RA, "test_R06_V15_PF15_no_consent_large_export_and_cancellation"),
            "kit R15.no_execution_control", Q12 + ("KIT_FROZEN", "REAL_DISPLAY"), "", ""),
    "Q01": ("implemented+tested", "fresh-context AI review agent (separate role and workspace): part A, Q1 review, final "
            "verdict GO", [DOCS_T], "review/G5_partA_report.md; G5_partB_prep.md; Q1_review_241076d.md; G5_final.md (Evidence ZIP)", ("AI_REVIEW",), "OD18", "no independent human certification is claimed"),
    "Q02": ("implemented+tested", "this register set: every scope id mapped; deviations carry decision ids "
            "(decision_register_v1.5.0.csv)", [DOCS_T], "decision_register_v1.5.0.csv",
            ("AI_REVIEW",), "OD26; OWN-150-04", "every refusal of a conditional route is reasoned; no mandatory reduction "
            "without an owner decision"),
    "Q03": ("implemented+tested", "kit SX-ACC-1.5.0-1 (396 = 345 inherited unchanged + 51), ATA 0.10.0 / ATA-CONTRACT-1.9.0 "
            "(1.8.0 byte-identical + ATA-216..219), Permanent Fixtures v0.17.0 (append-only), historical binding",
            t(KIT) + t(KITC) + t(PF017),
            "docs/v1.5.0/WS_KIT_NOTES.md; KIT_ATA_NOTES.md; KIT_PF017_NOTES.md; HISTORICAL_TEST_BINDING.md; full "
            "cumulative source suite PENDING (integrator run)", ("FULL_SUITE",) + Q12 + ("KIT_FROZEN", "ATA_CONFIGURED", "ATA_PILOT"),
            "INT-150-12; INT-150-13", ""),
    "Q04": ("implemented+tested", "qualification runner 1.0.0-F150.2 bound and sealed to the build (self-tests 16/16, "
            "176/176, 77/77; verify --final VERIFY OK)", [],
            "docs/v1.5.0/KIT_FQ150_NOTES.md", ("BUILD", "Q1"), "", ""),
    "Q05": ("implemented+tested", "qualification runner 1.0.0-F150.2 Q2 roster (26 stages, Q1 archive pinned)", [],
            "docs/v1.5.0/KIT_FQ150_NOTES.md", ("Q2",), "", ""),
    "Q06": ("decided", "PERF round prepared (corrected v1.4 harness, 1 warm-up + 10 interleaved pairs; 11 new MI / teaching "
            "workloads) but deferred by the owner; runner 1.0.0-F150.2 refuses PERF / PERFCAL", [], "docs/v1.5.0/KIT_FQ150_NOTES.md",
            ("PERF",), "OWN-150-09; INT-150-15",
            "DEFERRED_OWNER_APPROVED, not PASS; Q2-POWER-ENV (matched_power environment anchor, Q1 / Q2) dispositioned as "
            "an environment-identity deviation by the G5 reviewer (all 10 designs reproduce their pins)"),
    "Q07": ("not started", "real-display kit + N1 + operator steps (manual_acceptance_v1.5.0.md); OFFLINE firewall stage",
            t(A10, "test_A10_real_display_native_dialogs_accept_and_cancel"), "docs/v1.5.0/manual_acceptance_v1.5.0.md",
            ("REAL_DISPLAY", "OFFLINE"), "OWN-150-06; OWN-150-12; INH-150-01",
            "real-display kit and N1 automated inside Q1 / Q2 (no physical session); OFFLINE firewall stage "
            "DEFERRED_OWNER_APPROVED (OWN-150-12), network monitor only"),
    "Q08": ("implemented+tested", "Final_Acceptance_Record_v1.5.0.md, Final_Release_Acceptance_Checklist_v1.5.0.md, "
            "RELEASE_NOTES_v1.5.0.md; release v1.5.0 published and verified", [DOCS_T], "public download verification (records)", ("AI_REVIEW", "PUBLICATION"),
            "OD18; OD26; OWN-150-08", "delegated authorization, not an owner signature"),
}
REQ_DEV_NOTE = {   # the pinned fixtures, by requirement, are listed in the evidence field; this documents the vocabulary
    "decided": "owner decision recorded; the implementation part is implemented+tested",
    "not started": "a qualification activity on the frozen candidate; nothing has run",
}

# ---- MI route matrix rows (08) --------------------------------------------------------------------------------------
EDU_MI = "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD (concise mice code; draws differ, pooling of the app's own imputations " \
         "reproduces the pooled record: V15-PF15 MI cases)"
EDU_MI_NA = "NOT_AVAILABLE (concise view); exact reproduction code in Code & Audit; general MI templates (ILLUSTRATIVE_TEMPLATE)"
CORE = t(PCORE, "test_MI_R01_R05_core_routes_per_imputation_fits_match_native", "test_MI_R01_R05_core_routes_pooled_match_mice")
ROUTES = {   # id -> implementation_status (dev), eligible configuration, estimator / pooling reference, tests, evidence,
             #       disposition, educational code, decisions
    "MI-R01": ("implemented+tested", "t_one_sample (mu), t_independent, t_welch", "t.test Q and stderr^2; nu_com n-1 / n-2 / "
               "minimum per-imputation Welch df (declared); Rubin + Barnard-Rubin", CORE + t(G_PF15),
               "V15-PF07 (PF092) native plain R + numpy, mice pool.scalar", "SUPPORTED",
               EDU_MI + "; Welch t: NOT_AVAILABLE", "INT-150-01; INT-150-08"),
    "MI-R02": ("implemented+tested", "t_paired (pair rows)", "paired t.test; nu_com n-1", CORE + t(G_PF15), "V15-PF07",
               "SUPPORTED", EDU_MI, "INT-150-08"),
    "MI-R03": ("implemented+tested", "lm (no ns() / predict_at), ancova (common slopes, intercept excluded), contrasts, D1 "
               "joint / term tests (marginality)", "coef / vcov, nu_com n-p; D1 Reiter",
               CORE + t(PCORE, "test_MI_R03_contrasts_and_D1_joint_tests_match_mitml", "test_MI_R03_ancova_intercept_not_pooled",
                        "test_MI_R03_R05_adverse_inputs_refused_before_fitting")
               + t(PCOND, "test_MI_R03_alias_in_one_imputation_withholds_pool")
               + t(PREC_, "test_MI_R03_assembly_withholds_incompatible_fits", "test_MI_R03_failed_and_nonfinite_fits") + t(G_PF15),
               "V15-PF07 + mitml .D1", "SUPPORTED", EDU_MI + "; interactions / polynomial terms: NOT_AVAILABLE", "INT-150-08"),
    "MI-R04": ("implemented+tested", "logistic (event / reference as production)", "glm binomial, nu_com Inf; OR = exp(bounds); "
               "separation / non-convergence withholds the pool",
               CORE + t(PCORE, "test_MI_R04_R05_ratio_scale_and_declared_df", "test_MI_R04_separation_in_one_imputation_withholds_pool")
               + t(G_PF15), "V15-PF07; glm default epsilon => vcov about 1e-4 relative vs the converged MLE (disclosed)",
               "SUPPORTED", EDU_MI, "INT-150-03; INT-150-08"),
    "MI-R05": ("implemented+tested", "glm_poisson with / without exposure (offset once, verified; exposure never imputed)",
               "nu_com Inf; IRR / count ratio",
               CORE + t(PCORE, "test_MI_R04_R05_ratio_scale_and_declared_df", "test_MI_R05_failed_fit_withholds_pool",
                        "test_MI_R05_offset_twice_and_m1_refused") + t(G_PF15),
               "V15-PF07", "SUPPORTED", EDU_MI, "INT-150-08"),
    "MI-R06": ("implemented+tested", "glm_nb2 (cov | theta), glm_quasipoisson / glm_gamma (Pearson phi, t on residual df)",
               "theta / phi per imputation only (not pooled); D1 only",
               t(PCOND, "test_MI_R06_R11_conditional_routes_match_native", "test_MI_R06_quasi_gamma_dispersion_theta_reported_not_pooled"),
               "V15-PF08 (PF093) + scipy NB2 ML / IRLS", "SUPPORTED", EDU_MI_NA, "INT-150-04"),
    "MI-R07": ("implemented+tested", "lm_robust HC0-HC5 (production sandwich)", "nu_com residual df; contrasts / D1 from the "
               "HC covariance", t(PCOND, "test_MI_R06_R11_conditional_routes_match_native",
                                   "test_MI_R07_robust_contrast_and_joint_use_hc_covariance"),
               "V15-PF08 + sandwich + numpy", "SUPPORTED; lm_hierarchical refused (mi.route.r22.refused)", EDU_MI_NA, ""),
    "MI-R08": ("implemented+tested", "ordinal_reg (clm thresholds + betas), multinom_reg (rule 2, category-major)",
               "nu_com Inf; an absent category withholds the pool",
               t(PCOND, "test_MI_R06_R11_conditional_routes_match_native", "test_MI_R08_category_specific_terms_and_thresholds"),
               "V15-PF08 + polr + numpy Newton", "SUPPORTED", EDU_MI_NA, ""),
    "MI-R09": ("implemented+tested", "anova_oneway, anova_factorial (Type III / ss_type 3) only",
               "D1 per term (sum coding), emmeans equal-weight marginal means + pairs, Holm",
               t(PCOND, "test_MI_R09_anova_term_tests_and_marginal_means", "test_MI_R09_R10_unverified_options_refused_with_capability"),
               "V15-PF08 + emmeans + mitml",
               "PARTIAL: listed configurations SUPPORTED; RM / mixed / Welch ANOVA, Tukey, SS I / II refused with capability ids",
               EDU_MI_NA, ""),
    "MI-R10": ("implemented+tested", "cor_pair Pearson (Fisher z), prop_one (logit Wald, labelled), assoc_table Pearson "
               "chi-square (D2)", "tanh / plogis bounds; D2 truncated at 0",
               t(PCOND, "test_MI_R10_chisq_D2_matches_mice", "test_MI_R09_R10_unverified_options_refused_with_capability",
                 "test_MI_R06_R11_conditional_routes_match_native"),
               "V15-PF08 + mice D2.chisq",
               "PARTIAL: listed configurations SUPPORTED; rank / exact / partial / matrix / 2x2 refused with capability ids",
               EDU_MI_NA, "INT-150-02"),
    "MI-R11": ("implemented+tested", "equivalence_tost, noninferiority (all designs; Welch minimum df)",
               "TOST / NI from the pooled estimate, T and Barnard-Rubin df; 1-2alpha CI",
               t(PCOND, "test_MI_R11_tost_and_noninferiority_from_pooled_effect"), "V15-PF08", "SUPPORTED", EDU_MI_NA,
               "INT-150-01"),
    "MI-R12": ("refused-with-reason", "none (mi.route.r12.refused)", "none",
               t(PREF, "test_MI_R12_R14_R20_design_aware_routes_refused_with_reason"), "V15-PF09 (PF094) refusal contract",
               "REFUSED_WITH_REASON: no verified design-aware imputation contract (owner decision)", "NOT_AVAILABLE",
               "OWN-150-04"),
    "MI-R13": ("refused-with-reason", "none (mi.route.r13.refused)", "none",
               t(PREF, "test_MI_R12_R14_R20_design_aware_routes_refused_with_reason"), "V15-PF09",
               "REFUSED_WITH_REASON: as MI-R12; GEE vs GLMM never relabelled (owner decision)", "NOT_AVAILABLE", "OWN-150-04"),
    "MI-R14": ("refused-with-reason", "none (mi.route.r14.refused)", "none",
               t(PREF, "test_MI_R12_R14_R20_design_aware_routes_refused_with_reason"), "V15-PF09",
               "REFUSED_WITH_REASON: weights / strata / PSU need design-aware imputation (owner decision)", "NOT_AVAILABLE",
               "OWN-150-04"),
    "MI-R15": ("refused-with-reason", "none", "none", t(PREF, "test_MI_R22_every_route_registered_and_every_production_key_decided"),
               "route record (mi/route_capabilities.py)", "REFUSED_WITH_REASON: MI + bootstrap nesting unverified",
               "NOT_AVAILABLE", ""),
    "MI-R16": ("refused-with-reason", "none", "none", t(PREF, "test_MI_R22_every_route_registered_and_every_production_key_decided"),
               "route record", "REFUSED_WITH_REASON: no pooling contract; no v1.6 expansion", "NOT_AVAILABLE", ""),
    "MI-R17": ("implemented+tested", "lm, lm_robust, logistic, glm_* at explicit data-independent grids (exposure as offset)",
               "x0'beta pooled on the link scale with x0'U_i x0; inverse link of the bounds",
               t(PPRED) + t(G_PLAN, "test_M05_extend_set_on_new_streams_and_MI_R17_prediction_grid"),
               "V15-PF11 (PF096) native predict + PF07 algebra",
               "PARTIAL: listed configurations SUPPORTED; AME / standardized margins, prediction intervals, data-dependent "
               "grids refused", EDU_MI_NA, ""),
    "MI-R18": ("refused-with-reason", "none (mi.route.r18.refused)", "none",
               t(PREF, "test_MI_R18_R19_amd_refusals_and_ignore_evidence"), "amd_mi feasibility record",
               "REFUSED_WITH_REASON: no verified pooled selection methodology (OD09)", "NOT_AVAILABLE", ""),
    "MI-R19": ("refused-with-reason", "none (mi.route.r19.refused)", "none",
               t(PREF, "test_MI_R18_R19_amd_refusals_and_ignore_evidence"),
               "V15-PF12 (PF097) ignore= experiment: polr / polyreg leak held-out information",
               "REFUSED_WITH_REASON: leakage cannot be excluded with mice 3.20.0 (OD09)", "NOT_AVAILABLE", ""),
    "MI-R20": ("refused-with-reason", "none (mi.route.r20.refused); keys never imputed (mi.plan.role_key_target); "
               "single-level FCS on clustered data flagged (mi.plan.single_level_fcs)", "none",
               t(PREF, "test_MI_R12_R14_R20_design_aware_routes_refused_with_reason")
               + t(MI_MNAR, "test_M11_unsupported_types_multilevel_bounds_and_unknown_target_refused"),
               "V15-PF09", "REFUSED_WITH_REASON: no verified multilevel / survey imputation engine (owner decision)",
               "NOT_AVAILABLE", "OWN-150-04"),
    "MI-R21": ("implemented+tested", "continuous target: mnar.norm (delta in outcome units); binary target: mnar.logreg (delta "
               "on the log-odds of the second declared category); single-level data, no bounds; delta grids on any "
               "implemented route", "mice 3.20.0 mice.impute.mnar.norm / mnar.logreg; per-scenario Rubin pooling, tipping, "
               "complete-case comparator, plan comparison",
               t(MI_MNAR) + t(PSENS) + t(G_SENS), "V15-PF10 / PF10a (PF095 / PF095-a) native + algebra",
               "SUPPORTED (MANDATORY_VERIFIED_SENSITIVITY met for continuous and binary); ordinal / nominal / multilevel "
               "MNAR refused with ids", EDU_MI_NA + "; general MNAR template (MI11)", ""),
    "MI-R22": ("refused-with-reason", "every other production builder key (UNSUPPORTED_KEYS): mi.route.r22.refused + reason",
               "none", t(PREF, "test_MI_R22_every_route_registered_and_every_production_key_decided")
               + t(PCORE, "test_MI_R22_unsupported_key_refused_with_capability")
               + t(G_GUI, "test_A08_registry_mi_pool_operation_matches_the_route_registry"),
               "kit M15.refused.r22, G15.k10", "REFUSED_WITH_REASON (per key, visible in the Pooled Analyses tab)",
               "NOT_AVAILABLE", ""),
}
ROUTE_STAGES = ("Q1", "Q2", "KIT_FROZEN", "ATA_CONFIGURED")
ROUTE_PF17 = {"MI-R03", "MI-R04", "MI-R05"}   # PF102 (V15-PF17) consuming routes (KIT_PF017_NOTES.md)

# ---- method coverage (06): educational code status per method (export/edu_code_routes ROUTES and
#      edu_code.template_for_method of this tree; tests/test_v150_docs.py re-derives it from the live code) ------------
EDU_CODE = {}
for _m in [f"C{i:02d}" for i in range(1, 57)] + [f"P{i:02d}" for i in range(1, 13)] + [f"MI{i:02d}" for i in range(1, 16)]:
    EDU_CODE[_m] = "EXACT_EQUIVALENT"
for _m in ("C48", "C49"):
    EDU_CODE[_m] = "EXACT_EQUIVALENT; NOT_AVAILABLE for some configurations"
for _m in [f"MI{i:02d}" for i in range(1, 16)]:
    EDU_CODE[_m] = "ILLUSTRATIVE_TEMPLATE"
for _m in ("X01", "X03", "X04", "X11"):
    EDU_CODE[_m] = "ILLUSTRATIVE_TEMPLATE"
for _m in ("X02", "X05", "X06", "X07", "X08", "X09", "X10", "X12", "X13", "X14"):
    EDU_CODE[_m] = "NOT_AVAILABLE"
EDU_CODE["X02"] = "NOT_AVAILABLE (comparisons); EXACT_EQUIVALENT for likert_sensitivity"
EDU_CODE["X11"] = "ILLUSTRATIVE_TEMPLATE; analysis code NOT_AVAILABLE (eda.eda_plot)"
for _m in ("MI03", "MI04", "MI05", "MI06", "MI07", "MI08", "MI09"):
    EDU_CODE[_m] = "ILLUSTRATIVE_TEMPLATE; analysis-specific for MI-R01..R05: EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
MI_METHOD = {   # MI method rows: implementation tests (mi / pool / migui) and disposition
    "MI01": (t(MI_MISS) + t(G_GUI, "test_M01_M13_full_flow_missingness_plan_run_pooled_code_and_persistence"), "mi.missingness", "supported"),
    "MI02": (t(MI_MCAR), "mi.mcar", "supported"),
    "MI03": (t(MI_ENG, "test_M04_pf03_*") + t(MI_MNAR, "test_M11_continuous_delta_native_replay_exact_shift_and_zero_equals_norm"),
             "mi.plan pmm (+ norm alternative)", "supported"),
    "MI04": (t(MI_ENG, "test_M04_pf04_*"), "mi.plan logreg", "supported"),
    "MI05": (t(MI_ENG, "test_M04_pf04_*"), "mi.plan polyreg", "supported"),
    "MI06": (t(MI_ENG, "test_M04_pf04_*"), "mi.plan polr", "supported"),
    "MI07": (t(MI_ENG, "test_M04_pf05_*"), "mi.plan passive / structural / bounds", "supported"),
    "MI08": (t(P06), "mi.pooling", "supported"),
    "MI09": (t(PCORE) + t(PCOND), "mi.routes (route matrix 08)", "supported (route-specific eligibility, see 08)"),
    "MI10": (t(MI_DIAG) + t(PSENS, "test_M11_complete_case_comparator_is_a_different_sample", "test_M11_alternative_plan_comparison"),
             "mi.diagnostics; mi.sensitivity complete case / alternative plan", "supported"),
    "MI11": (t(MI_MNAR) + t(PSENS, "test_MI_R21_*"), "mi.mnar; mi.sensitivity delta", "supported"),
    "MI12": (t(PREF, "test_MI_R12_R14_R20_design_aware_routes_refused_with_reason"), "mi.route.r12/r13/r14/r20 (refused)",
             "conditional: routes refused with reason (owner decision OWN-150-04); lesson stays conditional"),
    "MI13": (t(PREF, "test_MI_R18_R19_amd_refusals_and_ignore_evidence"), "mi.route.r18/r19 (refused)",
             "conditional: routes refused with reason (OD09, V15-PF12); lesson stays conditional"),
    "MI14": (t(PPRED), "mi.routes MI-R17 predictions", "supported (MI-R17 configurations)"),
    "MI15": (t(MI_STORE) + t(G_PERS), "mi.store", "supported"),
}

# ---- defects -------------------------------------------------------------------------------------------------------
CARRIED = {   # v1.4.0 register id -> (v1.5 status, v1.5 severity, correction, tests, red, green, decisions, notes)
    "F140-OD-01": ("CORRECTED_PENDING_VERIFICATION", "P3 (v1.4.0 owner-approved residual)",
                   "A07: typed coefficient wording from the fit's verified design columns (analysis/model_terms.py "
                   "design_map, core/effects.py TERM_EFFECTS); read-time notice on stored v1.4 records; numbers / layout "
                   "/ schema unchanged", t(A07), SCR.format("carry") + "red_out\\a07_red_v140.txt (8 failed on v1.4.0)",
                   SCR.format("carry") + "green_out\\a07_green.txt (8 passed); kit C15.a07.*", "", ""),
    "F140-AUD-T01": ("CORRECTED_PENDING_VERIFICATION", "P3 (v1.4.0 owner-approved residual)",
                     "A08: visible 'Unavailable: <reason> [UI-...]' line next to the control, keyboard reachable, "
                     "accessible, cleared on switch; ids declared once in core/registry.UI_REFUSALS", t(A08),
                     SCR.format("carry") + "red_out\\a08_red_v140.txt (11 failed / 1 passed positive control)",
                     SCR.format("carry") + "green_out\\a08_green.txt (12 passed); kit C15.a08.*", "",
                     "the two remaining tooltip-only sites: V150-A08-01 (corrected)"),
    "F140-QUAL-01": ("ACCEPTED_DECISION", "P4 (monitoring; reclassified from P3 by the owner, 2026-12-12)",
                     "A09: the silent-loss mechanisms are fixed (stale versions / render replies and reply-handler "
                     "errors now end visibly; DROPPED_STATUS); redraw_log in the kit's A7 timeout diagnostics; threshold "
                     "300 s unchanged. Root cause of the single v1.4.0 occurrence NOT established.", t(A09),
                     SCR.format("carry") + "red_out\\a09_red_v140.txt (4 failed on v1.4.0); deterministic injected "
                     "reproduction inj_meta (a09\\traces\\)", SCR.format("carry") + "green_out\\a09_green.txt (4 passed); "
                     "fuzz 12/12 and loaded 10/10 without timeout", "OWN-150-05",
                     "monitor every frozen A7 run in KIT_FROZEN / Q1 / Q2; a recurrence is investigated with the redraw log"),
    "F140-QUAL-04": ("CORRECTED_PENDING_VERIFICATION", "P4 (v1.4.0 owner-approved residual; acceptance-kit harness)",
                     "A10: native dialogs operated from a separate UI Automation process (acceptance/native_dialogs.py); "
                     "case N1 (9 checks, real display only, BLOCKED offscreen); a full run with any in-process widget "
                     "dialog fails", t(A10) + t(KIT, "test_KIT150_N1_offscreen_is_blocked_never_a_pass",
                                           "test_KIT150_full_run_with_an_in_process_widget_dialog_fails"),
                     SCR.format("carry") + "a10\\kitreal_red_b3.txt (v1.4.0 on the real display: 0xC0000005); "
                     + SCR.format("carry") + "red_out\\a10_red_v140_offscreen.txt (3 failed)",
                     "N1 9/9 on the real display from source; offscreen 3 passed + 1 declared skip", "OWN-150-06",
                     "real-display B2 / B3 kit re-run and full -RealDisplay kit: PENDING:REAL_DISPLAY"),
}
CARRIED_UNCHANGED = ("F140-AUD-P4-3", "F140-AUD-P4-4", "F140-AUD-P4-6", "BETA3-RB-05", "M-01")

NEW_DEFECTS = [   # id, severity, origin, summary, correction, tests, red, green, status, decisions, notes
    ("V150-PREC-01", "P3 (proposed)", "workstream prec (inherited v1.4.0 behaviour)",
     "Result frames showed a small p value as 0.000.", "core/numfmt.py through gui/models.py (p never 0)",
     t(PD, "test_A11_frame_p_column_never_zero"), SCR.format("prec") + "red_defects_v140.txt (6 failed on v1.4.0)",
     "tests/test_v150_prec_defects.py 6 passed", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-PREC-02", "P3 (proposed)", "workstream prec (inherited v1.4.0 behaviour)",
     "Result frames showed a small nonzero estimate as 0.000.", "core/numfmt.py adaptive digits",
     t(PD, "test_A11_frame_small_estimate_never_zero"), SCR.format("prec") + "red_defects_v140.txt",
     "tests/test_v150_prec_defects.py", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-PREC-03", "P3 (proposed)", "workstream prec (inherited v1.4.0 behaviour)",
     "An infinite interval end was shown blank.", "numfmt specials (∞ / −∞)", t(PD, "test_A11_frame_infinity_not_blank"),
     SCR.format("prec") + "red_defects_v140.txt", "tests/test_v150_prec_defects.py", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-PREC-04", "P4 (proposed)", "workstream prec (inherited v1.4.0 behaviour)",
     "The data grid showed a tiny nonzero value as 0.000000.", "fixed-6 data policy, a nonzero value is never 0.000000",
     t(PD, "test_A11_data_grid_tiny_value_never_zero"), SCR.format("prec") + "red_defects_v140.txt",
     "tests/test_v150_prec_defects.py", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-PREC-05", "P3 (proposed)", "workstream prec (inherited v1.4.0 behaviour)",
     "A bounded value (R² 0.99996) was shown as 1.000 on the result page.", "bounded quantities kept on the correct side",
     t(PD, "test_A11_result_page_bounded_value_not_shown_as_one"), SCR.format("prec") + "red_defects_v140.txt",
     "tests/test_v150_prec_defects.py", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-PREC-06", "P3 (proposed)", "workstream prec (inherited v1.4.0 behaviour)",
     "An interval end was shown equal to its estimate although they differ.", "column / row expansion keeps them distinct",
     t(PD, "test_A11_result_page_interval_end_distinct_from_estimate"), SCR.format("prec") + "red_defects_v140.txt",
     "tests/test_v150_prec_defects.py", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-MIGUI-01", "P4 (proposed)", "workstream prec (open item) / migui (fix) / fix (remaining defect)",
     "Dataset Explorer showed a tiny missing percentage as 0.0%; after the migui fix a percentage below 100 (e.g. 99.95) "
     "was still shown as 100.0%.",
     "gui/pages/dataset_explorer.py through numfmt (migui fa5a46f); _pct1 uses kind 'percent' (fix workstream, "
     + N.format("FIX") + " item 5)",
     t(G_EXPL) + t(FIX_EXPL),
     "tests/fixtures/v150/migui/red_v140_explorer.txt (red on v1.4.0); " + SCR.format("fix")
     + "red\\fix_explorer_on_4da4a0a.txt (99.95 -> 100.0 red on v1.4.0 and on 4da4a0a)",
     "tests/test_v150_migui_explorer.py 2 passed; tests/test_v150_fix_explorer.py 2 passed",
     "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-MI-01", "P2 (proposed; privacy, found before release)", "workstream migui review of the merged mi code",
     "Imputation set manifests recorded the setup script with the real local work folder path (inputs.setup_script); "
     "project files with sets would embed a local (possibly profile) path.",
     "mi/engine.py records engine.DATA_DIR_PLACEHOLDER (e96978c, merged 1ec148b)",
     t(MI_ENG, "test_M06_reproduction_script_replays_the_set_in_plain_rscript"),
     "not preserved as a separate red file (" + N.format("MIGUI") + " section 7 item 1 describes the defect)",
     "mi test run 100 passed (owner-permitted run, " + TODO + ")", "CORRECTED_PENDING_VERIFICATION", "OWN-150-03", ""),
    ("V150-MI-02", "P2 (proposed; new v1.5 code, found before release)", "workstream migui",
     "Imputation sets whose visit order was not alphabetical could not be read back (mi.store.integrity on journal "
     "write, atomic save read-back and every project reopen).",
     "mi/store.py _assemble compares names / counts as sets and restores the visit order from the layout",
     t(G_STORE), "tests/fixtures/v150/migui/red_mi_d79018e_store.txt (red on the mi code d79018e)",
     "tests/test_v150_migui_store.py 1 passed", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-MIGUI-03", "P3 (proposed; new v1.5 code, found before release)", "workstream migui (regression run)",
     "The MI workspace Export button passed Qt's clicked(bool) into export_set(folder).",
     "gui/pages/missing_data.py (connection fixed)", t("tests/test_a7_studio.py") + t(G_GUI, "test_M06_*"),
     "not preserved as a separate red file (found by tests/test_a7_studio.py during regression, " + N.format("MIGUI")
     + " section 4)", "test_a7_studio 26 passed", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-KIT-01", "P4 (proposed; kit harness, found before release)", "workstream kit",
     "Case G15 K08 probe reader: JSON scalar-unboxing bug.", "acceptance/cases_g15.py K08 reader",
     t(KITC, "test_KIT150_G15_mi_workspace_case_passes_on_this_tree"),
     "first run of the case (docs/v1.5.0/WS_KIT_NOTES.md section 3)", "tests/test_v150_kit_cases.py 10 passed",
     "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-TEACH-01", "P3 (proposed; new v1.5 page, found before release)", "workstream teach (regression)",
     "The new Teaching Studio 2.0 page raised the main window minimum height to 861 px (geometry test at 6 screen sizes).",
     "Studio tabs / sidebar scrollable", t("tests/test_a6_gui.py"), "first run of tests/test_a6_gui.py on the teach branch "
     "(" + N.format("TEACH") + " section 8)", "test_a6_gui 22 passed", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-A08-01", "P4 (proposed)", "workstream carry (A08 audit) / fix (correction)",
     "Two refusal reasons were tooltip-only (inherited from v1.4.0): Studio favourite button on a recent plot; Teaching "
     "Studio flexplot backend item.",
     "visible RefusalNote lines with ids UI-STUDIO-FAVOURITE / UI-TEACH-BACKEND declared in core/registry.UI_REFUSALS "
     "(gui/pages/studio.py, gui/pages/teaching.py; " + N.format("FIX") + " item 3)", t(FIX_A08),
     SCR.format("fix") + "red\\fix_gui_v140.txt (studio / teaching / registry tests fail on v1.4.0; positive control "
     "passes)", "tests/test_v150_fix_a08.py 4 passed", "CORRECTED_PENDING_VERIFICATION", "",
     "same class as F140-AUD-T01"),
    ("V150-KIT-RD-01", "P3 (proposed; kit harness, found by the first real-display kit run)", "integrator (real-display kit run on ff2bbc3)",
     "The kit's native-dialog driver searched for the dialog window only one level below the application's top-level "
     "windows; a file dialog opened from another modal dialog (the code window's 'Save reproducibility bundle' folder "
     "dialog, check B3.iso01) is nested one level deeper in the UI Automation tree, was never found, and the run stalled "
     "with the dialog open.",
     "acceptance/native_dialogs.py finds the dialog among all top-level windows of the process (Win32 EnumWindows, any "
     "owner) (2b784e5)",
     t("tests/test_v150_carry_a10.py", "test_A10_real_display_native_dialogs_accept_and_cancel"),
     "real-display kit run rd1 on ff2bbc3 stalled at B3.iso01.positive_saves (driver log: no #32770 window within 30 s); "
     "reproduced standalone before the fix", "real-display test (SX_REAL_DISPLAY=1) passed with the nested case; full "
     "real-display kit 396 / 396 on 01b0cc5", "CORRECTED_PENDING_VERIFICATION", "", "test code of the frozen kit"),
    ("V150-KIT-RD-02", "P3 (proposed; kit harness, found by the second real-display kit run)", "integrator (real-display kit run on 2b784e5)",
     "With a preset file name (the code window's Save as .R offers 'analysis.R') the native Save dialog ignored a path set "
     "by WM_SETTEXT and saved into the process working folder; the next save raised 'Confirm Save As', the driver's "
     "second Save press raised it again, and the driver could not cancel that task dialog, so the run stalled.",
     "acceptance/native_dialogs.py types the path (WM_CHAR to the box only), answers a task dialog with its own No "
     "(TDM_CLICK_BUTTON), presses Save once (second press only for folder pickers) (01b0cc5)",
     t("tests/test_v150_carry_a10.py", "test_A10_real_display_native_dialogs_accept_and_cancel"),
     "real-display kit run rd2 on 2b784e5 stalled at B3.iso01.switch_refused (driver logs); preset-name and Confirm Save "
     "As behaviour reproduced standalone before the fix", "real-display test passed with the preset-name and Confirm "
     "Save As cases; real-display kit B2 31 / 31, B3 23 / 23, full 396 / 396 on 01b0cc5",
     "CORRECTED_PENDING_VERIFICATION", "", "test code of the frozen kit; a stray file written by run rd1 was removed"),
    ("V150-ATA-CFG-01", "P4 (proposed; adapter test suite, found by the first configured qualification run)",
     "integrator (configured ATA suite on 01b0cc5)",
     "Five environment-gated adapter tests (skipped in the source suite) still expected the v1.4 runtime rule "
     "(CANDIDATE_INVENTORY_1.4.0-alpha.7, 8844 files) or reached a check that ATA-CONTRACT-1.9.0 now refuses earlier: "
     "test_x16 RealRuntime / CurrentArchive16 (2), test_v090 Legacy080, test_xver01 (which also left out the x19 contract "
     "files). The configured run was REJECTED (416 passed, 5 failed).",
     "tests point at runtime.RULE_CURRENT and its pins; the relabelling controls assert each safeguard in turn (contract "
     "identity, manifest fields, plan / runtime rule); no controller file changed (controller digest unchanged)",
     t("qa/ata_adapter/tests/test_x16.py") + t("qa/ata_adapter/tests/test_v090.py") + t("qa/ata_adapter/tests/test_xver.py"),
     "configured qualification run on 01b0cc5: REJECTED, 416 passed / 5 failed (recon.txt)",
     "configured qualification run on the corrected tree: ACCOUNTED, 421 passed, RECONCILED", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-PF17-01", "P4 (known method limitation; owner decision OWN-150-10)", "integrator (V15-PF17 500-replicate run)",
     "Under the default continuous method pmm, regression slopes are attenuated when missingness concentrates in one "
     "tail of a predictor (n = 200): DGP 1 slope coverage 0.900, bias -0.0286; DGP 2 slope bias -0.0243 (predeclared "
     "bands: coverage 0.921-0.979, |bias| <= 3 MC SE); interactions stay attenuated even with the passive product term "
     "(DGP 3, n = 300: coverage 0.856, bias -0.057).",
     "documented (release notes section 4; docs/v1.5.0/pf17/PF17_RESULTS.md); no application change",
     t(FIX_PF102), "evidence is the PF102 run itself, not a unit test: pf17.jsonl 54a8761d... (summary f682794a...)",
     "diagnostic with norm on the same replicates meets every band (diag_norm_summary.json 86d80f29...)",
     "ACCEPTED_DECISION", "OWN-150-10", "pmm is mice's default; engine verified by the norm control and the native replay"),
    ("V150-REV-05", "P4 (G5 review part A, F5)", "fresh-context reviewer",
     "A p value within rounding of a user-chosen alpha (equivalence / non-inferiority, alpha 0.001-0.25) can display as "
     "alpha itself (p = 0.0249996 shows 0.0250); core/numfmt.fmt_p is not passed the user alpha.",
     "documented (release notes section 4); decisions use the unrounded value; exact values on request",
     t("tests/test_v150_prec_policy.py"), "reviewer probe (G5 part A report, probe_numfmt.py; not shipped)",
     "not corrected in v1.5.0", "ACCEPTED_DECISION", "", "candidate for v1.5.x"),
    ("V150-REV-06", "P4 (G5 review part A, F6)", "fresh-context reviewer",
     "Plan-only MI educational code (no application binding) is labelled EXACT_EQUIVALENT although its random draws "
     "differ from the application's; reachable only through a legacy key that production never writes.",
     "documented; not reachable from production records", t("tests/test_v150_rcode_routes.py"), "reviewer reading of "
     "export/edu_code_routes/mi.py", "not corrected in v1.5.0", "ACCEPTED_DECISION", "", "candidate for v1.5.x"),
    ("V150-REV-09", "P4 (G5 review part A, F9)", "fresh-context reviewer",
     "Requirement T08 ('incl MI') has no test on an MI pooled record, and pooled MI reports do not restate m, the "
     "imputation method or the pooling rule.", "documented (release notes section 4); recorded in the set and plan",
     t("tests/test_v150_docs.py"), "reviewer traceability check", "not corrected in v1.5.0", "ACCEPTED_DECISION", "",
     "candidate for v1.5.x"),
    ("V150-REV-07", "P3 (G5 review part A, F7; would have failed Q1)", "fresh-context reviewer",
     "tests/test_a6_ata.py candidate-runtime test still expected the alpha.6 rule (8844 files); hidden because the suite "
     "of record did not set the ATA candidate environment that the qualification runner sets.",
     "test verifies the alpha.6 refusal and the current 1.5.0 rule; the suite of record now sets ATA_CANDIDATE_PORTABLE_DIR "
     "and ATA_PORTABLE_ZIP as Q1 does", t("tests/test_a6_ata.py", "test_ext_a5_07_candidate_runtime_red_under_old_rule_green_under_new"),
     "failed under the candidate environment on c73b639 (RuntimeInventoryError: rlib/mice/...)",
     "passed under the candidate environment; suite of record with the environment", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-Q1-01", "P3 (found by Q1 on fead1af; test harness)", "qualification runner Q1 (v150_rcode, v150_migui)",
     "The v1.5 educational-code test harness pinned the fresh R process to the repo's r/library and stripped every R_* "
     "variable; a clean source checkout (the source ZIP, as Q1 runs it) has no r/library, so 184 tests could not load "
     "jsonlite / mice / afex / survey and failed (application not involved: ATA-218 runs the exported code in a separate "
     "R process with the portable library and passed).",
     "tests/v150_rcode_harness.py uses STATEXPLORE_R_LIB (the application's convention, set by the runner to the frozen "
     "portable's rlib) when set, else the repo library; test_R05 reads package versions from the same library",
     t("tests/test_v150_rcode_routes.py") + t("tests/test_v150_migui_pf15.py") + t("tests/test_v150_rcode_static.py"),
     "Q1 on fead1af: v150_rcode 178 failed / 35 passed, v150_migui 6 failed (SX_F150_Q1_20261213_133606_271a0a6c.zip, "
     "kept as the unsuccessful predecessor run)", "clean source extract without r/library, runner environment: 221 passed",
     "CORRECTED_PENDING_VERIFICATION", "", "process: suites of record now also run from a clean source extract"),
    ("V150-TEST-01", "P4 (proposed; inherited v1.4.0 defect)", "workstream carry (regression) / fix (root cause)",
     "tests/test_a7_studio.py::test_ext_a6_01_save_button_click_and_shortcut_open_the_name_dialog_and_save failed when "
     "run after tests/test_a7_acceptance.py in one process; reproduces on v1.4.0. Root cause: the R warm-up completion "
     "of a closed MainWindow was delivered after AppState.cleanup() to deleted widgets (and a warm-up finishing after "
     "cleanup could leave an unowned R process).",
     "gui/state.py: cleanup() marks the state closed; completions of a closed state are dropped; r_session() refuses "
     "to start R after close (" + N.format("FIX") + " item 4); no test reordered or skipped",
     t(FIX_STATE) + t("tests/test_a7_studio.py", "test_ext_a6_01_save_button_click_and_shortcut_open_the_name_dialog_and_save"),
     SCR.format("fix") + "red\\i4_v140_pair.txt (pair 1 failed / 34 passed on v1.4.0); test_v150_fix_state.py red on "
     "v1.4.0 except the positive control", "tests/test_v150_fix_state.py 4 passed; pair test_a7_acceptance + "
     "test_a7_studio 35 passed (" + SCR.format("fix") + "i4\\pair_after_fix.txt)", "CORRECTED_PENDING_VERIFICATION", "",
     "an application lifecycle defect, not only test ordering"),
    ("V150-PF-01", "P2 (proposed; privacy of a public asset)", "workstream kit (PF v0.17.0 privacy scan) / fix (derivative)",
     "Two carried v0.16.0 Permanent Fixtures files (PF055_085 planning document and its copy in a nested candidate ZIP) "
     "contain the owner's account name in repository URLs (2 occurrences each); they contain no e-mail address. The "
     "earlier 'e-mail' wording came from the kit's privacy scan, which matched the account name as the local part of "
     "the owner's address. The account name is already public in the repository.",
     "public sanitized derivative StatExplore_Permanent_Fixtures_v0.17.0.public-1.zip (SHA-256 6889fd97…, pin "
     "tools/pf017/expected_public_zip.sha256), verified against the private archive (6ab3de15…; tools/make_public_fixtures.py "
     "--verify); equal-length placeholders, 988 of 993 members byte-identical (" + N.format("FIX") + " item 2)",
     t(FIX_PUBLIC) + t(PF017, "test_PF017_new_files_have_no_private_paths"),
     "kit privacy scan of the v0.17.0 archive (2 hits in carried files, docs/v1.5.0/KIT_PF017_NOTES.md section 7)",
     "tests/test_v150_fix_public.py 5 passed (real archives verified); independent scan of the public tree: 0 occurrences",
     "CORRECTED_PENDING_VERIFICATION", "OWN-150-08",
     "publish only the public ZIP; owner confirmation of sanitizing the account name in URLs suggested (WS_FIX_NOTES 7.2)"),
    ("V150-PF-02", "P3 (proposed; documentation)", "workstream kit (PF v0.17.0) / fix (correction)",
     "V15-PF17 (PF102) design texts disagreed: README (R = 2000, DGPs D1-D5, m = 20) vs design.json (R = 500, 3 DGPs, m = 10).",
     "design.json (pinned first, read by the runner) is authoritative and unchanged; README rewritten from it with a "
     "design-history paragraph; PF102 metadata routes MI-R01 / MI-R03 (" + N.format("FIX") + " item 1)",
     t(FIX_PF102) + t(PF017, "test_PF017_sources_match_pin_and_every_file_is_mapped"),
     "docs/v1.5.0/KIT_PF017_NOTES.md section 9 (the disagreement)", "tests/test_v150_fix_pf102.py 2 passed",
     "CORRECTED_PENDING_VERIFICATION", "INT-150-14", "design scope (no leakage / logistic / Poisson DGP): INT-150-14"),
    ("V150-PF-03", "P3 (proposed; release asset identity)", "docs workstream (run of tests/test_v150_kit_pf017.py on 4da4a0a) / fix",
     "The Permanent Fixtures v0.17.0 source pin predated the migui fixtures: tests/fixtures/v150/V15-PF15/mi_cases.json, "
     "migui/red_mi_d79018e_store.txt and migui/red_v140_explorer.txt were unpinned (1 failed, 3 dependent errors).",
     "mi_cases.json mapped to PF100 (generator tests/v150_migui_data.py as a supplement); the red_*.txt run outputs "
     "excluded through cases.json excluded_sources; re-pinned and rebuilt as v0.17.0 (never published), private "
     "SHA-256 6ab3de15… (" + N.format("FIX") + " item 1)", t(PF017),
     SCR.format("fix") + "kit_before.txt (SystemExit 'source inputs differ from the v0.17.0 pin' on 4da4a0a)",
     "tests/test_v150_kit_pf017.py 10 passed", "CORRECTED_PENDING_VERIFICATION", "", ""),
    ("V150-TEACH-OBS-01", "P4 (proposed; observations outside teaching scope)", "workstream teach (authoring review)",
     "viz/predict.py docstring says 'No prediction intervals' although an opt-in PI exists; unreachable 'bar' branch in "
     "eda.py; screening.py comment names a non-existent SURVEY_CONFIG.", "not changed", [], "", "", "OPEN", "",
     "code comments only; no behaviour change claimed"),
    ("V150-MIGUI-02", "P4 (proposed; known gap)", "workstream migui",
     "Custom linear contrasts / joint tests (MIAnalysisSpec.contrasts / joint_tests) are not editable in the GUI (the "
     "route term tests are shown; the API exists).", "not changed", [], "", "", "OPEN", "", "M10 GUI part"),
]
OPEN_STATES = ("OPEN",)
CLOSED_STATES = ("CLOSED", "ACCEPTED_DECISION", "CORRECTED_PENDING_VERIFICATION")

# ---- gates ---------------------------------------------------------------------------------------------------------
GATES = [   # gate, scope (handoff 11 section 7), developer-side evidence so far, stages, decisions
    ("G0", "Exact build, baseline, ancestry, immutable source / portable / fixture / runtime identity, provenance and pin "
     "verification", "v1.4.0 baseline verified (tasks/todo.md Phase 0); PF v0.16.0 SHA verified; v0.17.0 archive "
     "reproducible (KIT_PF017_NOTES.md)", ("BUILD", "Q1", "Q2"), ""),
    ("G1", "Scientific estimand, native independent oracle, pooling / df / scale, power / effect / precision, teaching / "
     "math / educational R and applicable new methods", "V15-PF01..PF16 pinned before implementation; developer tests "
     "against native R / independent formulas (workstream notes)", ("Q1", "Q2", "KIT_FROZEN", "ATA_CONFIGURED", "PF17_500"),
     "INT-150-01; INT-150-02; INT-150-03; INT-150-04"),
    ("G2", "Integration, typed results, registry, plots, education, UI and sample / plan / fit ownership, privacy / consent, "
     "supported / refused routes", "developer GUI tests (offscreen, real widgets); kit cases from source",
     ("Q1", "Q2", "KIT_FROZEN"), "OWN-150-03; OWN-150-04"),
    ("G3", "Inherited and new regression, history and replay, Q1 / Q2 complete, adverse controls, migration, no stale / "
     "partial masquerade", "workstream regression runs; historical binding (HISTORICAL_TEST_BINDING.md); full cumulative "
     "source suite run by the integrator", ("Q1", "Q2", "KIT_FROZEN"), "INT-150-12; INT-150-13"),
    ("G4", "Portable Windows, performance, resource / cancel, offline evidence and explicitly deferred physical / install "
     "scope", "runner 1.0.0-F150.2: PERF and OFFLINE refused under the owner dispositions (DEFERRED_OWNER_APPROVED, not "
     "PASS); real-display kit and N1 inside Q1; acceptance-kit measurements (cases 60, 61, A3, B1) are the only timing "
     "evidence", ("PERF", "OFFLINE", "REAL_DISPLAY"),
     "OWN-150-09; OWN-150-12; OWN-150-06; INH-150-01"),
    ("G5", "Fresh-context technical source and raw evidence review, traceability complete, no unapproved exception or fake "
     "independence", "registers generated by docs/v1.5.0/make_registers.py", ("AI_REVIEW",), "INH-150-02"),
    ("G6", "Conditional delegated acceptance and publication authority, actual native / physical evidence, final record and "
     "all mandatory decisions", "Final_Acceptance_Record_v1.5.0.md (delegated authorization; no owner signature)",
     ("REAL_DISPLAY", "AI_REVIEW", "PUBLICATION"), "OD18; OD26"),
    ("ATA-G0", "Accepted baseline and versioned adapter / runtime / fixtures / contract identities",
     "adapter 0.10.0, ATA-CONTRACT-1.9.0 (1.8.0 byte-identical + ATA-216..219); runtime inventory pin BOUND "
     "(INVENTORY_BOUND_150 = True, CANDIDATE_INVENTORY_1.5.0 51e78a39..., reproduced by the real build)", ("BUILD", "ATA_CONFIGURED"), ""),
    ("ATA-G1", "Actual reference case contracts, mapping, sample / estimand / oracle and verified gap dispositions",
     "ATA-216..219 references from V15-PF06 / PF07 / PF15 / V15-PREC01", ("ATA_CONFIGURED",), ""),
    ("ATA-G2", "Controller / worker / extraction / comparison unit + adverse evidence, genuine failures and no mock "
     "substitution", "adapter unit suite 204 passed / 217 env-gated skips; 132 passed / 27 skipped with evidence variables",
     ("ATA_CONFIGURED", "Q2"), ""),
    ("ATA-G3", "Fresh actual R / app A1 on exact frozen candidate, case-level expected and observed values",
     "source pilot only (41 CONTRACT_PASS + 2 REFUSAL_PASS on a scratch src with version 1.5.0); not the candidate",
     ("ATA_CONFIGURED", "Q1"), ""),
    ("ATA-G4", "A2 workflows, inherited and new NC / W traceability and required integrated routes",
     "kit cases 55-61 inherited unchanged; G15 MI workspace case", ("KIT_FROZEN", "ATA_CONFIGURED"), ""),
    ("ATA-G5", "A3 Windows GUI / native and A4 performance / portable / offline, permitted deferrals disclosed",
     "source pilot A3 32 GUI_PASS (offscreen source); N1 native suite on the real display from source",
     ("REAL_DISPLAY", "PERF", "OFFLINE", "ATA_CONFIGURED"), "INH-150-01"),
    ("ATA-G6", "Versioned handoff and complete evidence, review, delegated authorization, no overwritten baseline",
     "v1.4.0 records immutable (HISTORICAL_TEST_BINDING.md)", ("AI_REVIEW", "PUBLICATION"), "OD18"),
]


# ---- test reference checking -------------------------------------------------------------------------------------
_DEFS: dict[str, set[str] | None] = {}


def defs(path: str) -> set[str] | None:
    """Test function names of a test file (module level and `Class::name` inside test classes), or None."""
    if path not in _DEFS:
        p = ROOT / path
        if not p.is_file():
            _DEFS[path] = None
        else:
            tree = ast.parse(p.read_text(encoding="utf-8"))
            out = set()
            for n in tree.body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
                    out.add(n.name)
                elif isinstance(n, ast.ClassDef):   # pytest Test* classes and unittest.TestCase classes (qa/)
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


# ---- JUnit import (sanitize_junit approach) --------------------------------------------------------------------------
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


NOT_ADDRESSES = {"G@fit.params"}   # R slot access quoted in WS_FIX_NOTES.md (code, not an address)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
USERPATH = re.compile(r"(?i)(?:[A-Z]:[\\/]+Users[\\/]+(?!<user>)[^\\/\s\"'<>]+|/home/[A-Za-z]|/mnt/[a-z]/Users/)")


def privacy_problems(text: str, name: str) -> list[str]:
    out = []
    for m in EMAIL.finditer(text):
        if not m.group(0).endswith(("@example.org", "@example.com", ".invalid")) and m.group(0) not in NOT_ADDRESSES:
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
        p = pathlib.Path(f)
        try:
            data = p.read_bytes()
            cases = list(ET.fromstring(data).iter("testcase"))
        except (OSError, ET.ParseError) as e:
            raise SystemExit(f"junit refused: {p.name} cannot be read as JUnit XML ({type(e).__name__})")
        if not cases:
            raise SystemExit(f"junit refused: {p.name} has no testcase")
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
            nodes[nid] = (p.stem, out, why)
            c[out] += 1
        summ.append({"file": p.name, "sha256": hashlib.sha256(data).hexdigest(), "testcases": len(cases),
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
    stage is PENDING; FAIL when a cited test failed; REVIEW_REQUIRED otherwise (skips, missing results, no JUnit)."""
    if any(QUAL[s] == PENDING for s in stages):
        return "NOT_RUN"
    if any(_deferred(s) for s in stages):   # an owner-approved deferral is never promoted to PASS
        return "DEFERRED_OWNER_APPROVED"
    txt, ok = outcome(refs, junit)
    if ok:
        return "PASS"
    m = re.search(r"/ (\d+) failed", txt)
    return "FAIL" if m and int(m.group(1)) else "REVIEW_REQUIRED"


# ---- capability register (v1.4.0 carried + live v1.5 ids) ---------------------------------------------------------
V140 = ROOT / "docs" / "v1.4.0"
CAP_TESTS = {   # live id family -> the tests that pin the family (every id is checked by tests/test_v150_docs.py)
    "UI_REFUSAL": t(A08, "test_A08_ids_are_declared_once_in_the_registry_and_used_from_there"),
    "UI_REFUSAL_MI": t(A08, "test_A08_ids_are_declared_once_in_the_registry_and_used_from_there")
    + t(G_GUI, "test_A08_M05_refusals_are_visible_with_ids"),
    "MI_CAPABILITY": t(MI_PLAN, "test_M07_every_capability_id_has_reason_and_registry_lookup"),
    "MI_ROUTE": t(PREF, "test_MI_R22_every_route_registered_and_every_production_key_decided"),
    "MI_ROUTE_REFUSAL": t(PREF, "test_MI_R22_every_route_registered_and_every_production_key_decided",
                          "test_MI_R12_R14_R20_design_aware_routes_refused_with_reason",
                          "test_MI_R18_R19_amd_refusals_and_ignore_evidence"),
    "MI_METRIC_REFUSAL": t(PCOND, "test_MI_R09_R10_unverified_options_refused_with_capability")
    + t(PCORE, "test_MI_R05_offset_twice_and_m1_refused"),
    "MI_POOL": t(G_GUI, "test_A08_registry_mi_pool_operation_matches_the_route_registry")
    + t(PREF, "test_MI_R22_every_route_registered_and_every_production_key_decided"),
    "EDU_CODE_NOT_AVAILABLE": t(RS, "test_R01_every_production_builder_key_has_a_route_with_a_status",
                                "test_R01_status_invariants_of_EduCode"),
}
CAP_NEW = [   # id, capability, status, implementation, tests
    ("V150-C-01", "Missing Data & Imputation workspace (9 tabs, real widgets)", "IMPLEMENTED",
     "gui/pages/missing_data.py on statexplore.mi", t(G_GUI) + t(G_PLAN) + t(G_SENS) + t(G_PERS)),
    ("V150-C-02", "Missingness overview, patterns, Little's MCAR test", "IMPLEMENTED", "mi/missingness.py, mi/mcar.py",
     t(MI_MISS) + t(MI_MCAR)),
    ("V150-C-03", "Confirmed MICE plan, adaptive m, engine on independent streams, imputation sets", "IMPLEMENTED",
     "mi/plan.py, mi/engine.py, mi/store.py, mi/diagnostics.py", t(MI_PLAN) + t(MI_ENG) + t(MI_STORE) + t(MI_DIAG)),
    ("V150-C-04", "Rubin / Barnard-Rubin pooling, D1 / D2, pooled routes and predictions, sealed records", "IMPLEMENTED",
     "mi/pooling.py, mi/routes.py, mi/records.py", t(P06) + t(PCORE) + t(PCOND) + t(PPRED) + t(PREC_)),
    ("V150-C-05", "MI sensitivity: complete case, alternative plan, delta-adjusted MNAR, tipping", "IMPLEMENTED",
     "mi/mnar.py, mi/sensitivity.py", t(MI_MNAR) + t(PSENS)),
    ("V150-C-06", "AMD + MI selection / validation", "REFUSAL (capability identifier mi.route.r18.refused / "
     "mi.route.r19.refused)", "mi/amd_mi.py", t(PREF, "test_MI_R18_R19_amd_refusals_and_ignore_evidence")),
    ("V150-C-07", "Teaching Studio 2.0 (versioned library, four levels, simulations, examples, exercises, reporting)",
     "IMPLEMENTED", "teaching_library/, gui/pages/teaching_studio.py, gui/teach_link.py", t(TL) + t(TS) + t(TE) + t(TG)),
    ("V150-C-08", "Educational R code (three modes, copy / export only, statuses)", "IMPLEMENTED",
     "export/edu_code.py, export/edu_code_routes/, export/edu_data.py, gui/edu_code_panel.py", t(RS) + t(RR) + t(RA) + t(RG)),
    ("V150-C-09", "Adaptive numerical display precision, exact view and copy", "IMPLEMENTED",
     "core/numfmt.py, gui/widgets/precision.py", t(PP) + t(PG) + t(PV) + t(PD)),
    ("V150-C-10", "Typed coefficient wording from verified design metadata (F140-OD-01)", "IMPLEMENTED",
     "analysis/model_terms.py design_map, core/effects.py TERM_EFFECTS", t(A07)),
    ("V150-C-11", "Visible refusal reasons with stable ids (F140-AUD-T01)", "IMPLEMENTED",
     "core/registry.py UI_REFUSALS, gui/widgets/refusal_note.py", t(A08)),
    ("V150-C-12", "Acceptance kit SX-ACC-1.5.0-1 with native dialogs case N1 (F140-QUAL-04)", "IMPLEMENTED",
     "acceptance/ (cases_v150, cases_g15, native_dialogs, native_suite)", t(KIT) + t(KITC) + t(A10)),
    ("V150-C-13", "Project file format 3 (only with imputation sets)", "IMPLEMENTED", "core/project.py",
     t(MI_STORE, "test_M06_project_persistence_format3_reopen_verify_delete_and_replay",
       "test_M06_old_project_opens_unchanged_and_foreign_set_refused") + t(G_PERS)),
]
CAP_V150 = ["v150_kind", "v150_status", "v150_tests", "v150_note", "qualification_pending", "source_suite_outcome"]
REFS = re.compile(r"(?:tests|qa/[\w/]+/tests)/[\w/]+\.py(?:::[\w*]+(?:\[[^\]\s;,]*\])?)?")


def read(path: pathlib.Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def live_capabilities() -> list[tuple[str, str, str, str, str]]:
    """(id, family, capability text, status, implementation) of every v1.5 capability / refusal id, read from the live
    code (the application's registries; needs the application environment)."""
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
    old = read(V140 / "capability_register_v1.4.0.csv")
    fields = list(old[0].keys()) + CAP_V150
    rows = []
    for r in old:
        refs = [x for x in REFS.findall(r["tests"]) if ref_problem(x) is None]
        lost = [x for x in REFS.findall(r["tests"]) if ref_problem(x) is not None]
        rows.append({**r, "v150_kind": "CARRIED_V140", "v150_status": qual_status(("FULL_SUITE",), refs, junit),
                     "v150_tests": J(refs), "v150_note": "carried from v1.4.0 unchanged; verified by the inherited suite "
                     "in the run of record" + (f"; cited test no longer present: {J(lost)}" if lost else ""),
                     "qualification_pending": pending(("FULL_SUITE",)), "source_suite_outcome": outcome(refs, junit)[0]})
    have = {r["id"] for r in rows}
    stages = ("FULL_SUITE", "Q1", "Q2")
    for (i, cap, st, impl, tests) in CAP_NEW:
        rows.append({"id": i, "capability": cap, "status": st, "implementation": impl, "tests": J(tests),
                     "notes": "new in v1.5.0", "beta3_note": "", "f140_note": "", "v150_kind": "NEW_V150",
                     "v150_status": qual_status(stages, tests, junit), "v150_tests": J(tests), "v150_note": "",
                     "qualification_pending": pending(stages), "source_suite_outcome": outcome(tests, junit)[0]})
    for (i, fam, txt, st, impl) in live_capabilities():
        if i in have:
            raise SystemExit(f"capability id {i} is both a v1.4.0 row and a live v1.5 id")
        have.add(i)
        tests = CAP_TESTS[fam]
        rows.append({"id": i, "capability": txt, "status": st, "implementation": impl, "tests": J(tests),
                     "notes": "v1.5.0 id from the live code", "beta3_note": "", "f140_note": "", "v150_kind": fam,
                     "v150_status": qual_status(stages, tests, junit), "v150_tests": J(tests), "v150_note": "",
                     "qualification_pending": pending(stages), "source_suite_outcome": outcome(tests, junit)[0]})
    return fields, rows


# ---- Rev4 crosswalks (v1.4.0 carried + v1.5 columns) ----------------------------------------------------------------
XW_FILES = ["rev4_capability_crosswalk.csv", "rev4_acceptance_groups_crosswalk.csv",
            "rev4_decision_execution_crosswalk.csv", "rev4_inherited_gaps_crosswalk.csv", "nc_ata_w_crosswalk.csv"]
XW_V150 = ["v150_status", "v150_disposition", "v150_carried_tests", "v150_links", "v150_verification", "v150_reason",
           "qualification_pending", "source_suite_outcome"]
XW_TEST_COLS = ("exact_tests", "b2_new_tests", "b3_new_tests", "f140_new_tests")
METHOD_IDS = {f"C{i:02d}" for i in range(1, 57)} | {f"P{i:02d}" for i in range(1, 13)} | {f"X{i:02d}" for i in range(1, 15)}


def build_crosswalks(junit) -> dict[str, tuple[list[str], list[dict]]]:
    out = {}
    for name in XW_FILES:
        old = read(V140 / "rev4" / name)
        fields = list(old[0].keys()) + XW_V150
        rows = []
        for r in old:
            refs = list(dict.fromkeys(p for k in XW_TEST_COLS for p in split(r[k]) if p.startswith(("tests/", "qa/"))))
            d = r["f140_disposition"]
            link = f"method_coverage_v1.5.0.csv {r['rev4_id']} (lesson, educational code, examples)" \
                if name == "rev4_capability_crosswalk.csv" and r["rev4_id"] in METHOD_IDS else ""
            if d == "NOT_IN_V1_4_SCOPE":
                st, disp, pend = "NOT_APPLICABLE", "NOT_IN_V1_5_SCOPE (carried; not part of the v1.5.0 handoff scope)", \
                    "none"
                ver, why = "not verified in v1.5.0 (out of scope)", "handoff 01 sections 1, 7; 12 roadmap"
            else:
                st = qual_status(("FULL_SUITE",), refs, junit)
                disp = ("CARRIED_COVERED_V140" if d == "COVERED" else f"CARRIED_{d}_V140") + \
                    " (re-verification by the inherited suite in the run of record)"
                pend = pending(("FULL_SUITE",))
                ver = "PENDING:FULL_SUITE" if QUAL["FULL_SUITE"] == PENDING else f"run of record: {outcome(refs, junit)[0]}"
                why = "inherited requirement; carried tests unchanged" + ("; v1.4.0 owner-approved decision kept"
                                                                          if d == "ACCEPTED_DECISION" else "")
            rows.append({**r, "v150_status": st, "v150_disposition": disp, "v150_carried_tests": J(refs),
                         "v150_links": link, "v150_verification": ver, "v150_reason": why,
                         "qualification_pending": pend, "source_suite_outcome": outcome(refs, junit)[0]})
        out["rev4/" + name] = (fields, rows)
    return out


# ---- run register ----------------------------------------------------------------------------------------------------
RUN_FIELDS = ("run_id", "tree_or_commit", "started", "finished", "operator", "evidence_path", "evidence_sha256",
              "raw_result")
RUN_STAGES = ["FULL_SUITE", "KIT_FROZEN", "ATA_CONFIGURED", "ATA_PILOT", "Q1", "Q2", "PERF", "OFFLINE", "REAL_DISPLAY",
              "PF17_500", "AI_REVIEW"]
RUNS = {s: dict.fromkeys(RUN_FIELDS, PENDING) for s in RUN_STAGES}   # the integrator fills these from the evidence
_R = lambda rid, tree, st, fi, ev, sha, raw, op="developer operator agent (non-interactive, --operator-agent where applicable)": dict(zip(RUN_FIELDS, (rid, tree, st, fi, op, ev, sha, raw)))
RUNS.update({   # filled by the integrator from the evidence (Evidence ZIP paths)
    "FULL_SUITE": _R("full9", "241076d", "2026-12-13 13:58", "2026-12-13 15:08", "suite_of_record/full9_g1..8.xml",
                     "eca45b2ac9ee735322814e333df10fb51f176f60c61b18968739569eedf32031",
                     "6159 tests, 0 failed, 247 declared skips (ATA candidate environment set)"),
    "KIT_FROZEN": _R("Q1 frozen_acceptance", "241076d", "2026-12-13 16:02", "2026-12-13 18:17",
                     "qualification/SX_F150_Q1_20261213_181743_7a06b326.zip", "6aa0a13f65eb6411d95c8142153a3ab7bd4ff28bd58fc2d268d790ca5a56b27b",
                     "396 / 396, 12 measurements, 16 native dialogs, 0 widget dialogs"),
    "ATA_CONFIGURED": _R("out_q", "241076d", "2026-12-13 15:09", "2026-12-13 16:00", "ata_configured/recon.json",
                         "4c4c37c145c69450657618658e7b322ecae0326a3929299f16c23c60be2943fe",
                         "ACCOUNTED (QUALIFICATION RUN), 421 / 421, 15 subtests, RECONCILED"),
    "ATA_PILOT": _R("ATA_Pilot_20261213_140409_8fbc0cae", "241076d", "2026-12-13 14:04", "2026-12-13 14:10",
                    "ata_pilots/frozen/ATA_Pilot_20261213_140409_8fbc0cae.zip",
                    "8931e665d4cfc508387afddc4ef9fade2b390bc6a6469934f73205a63a2a2949",
                    "41 CONTRACT_PASS + 2 REFUSAL_PASS, 32 GUI_PASS, anchors 55 / 55"),
    "Q1": _R("7a06b326", "241076d", "2026-12-13 16:02", "2026-12-13 18:17",
             "qualification/SX_F150_Q1_20261213_181743_7a06b326.zip", "6aa0a13f65eb6411d95c8142153a3ab7bd4ff28bd58fc2d268d790ca5a56b27b",
             "35 stages: 27 PASS_WITHIN_SCOPE, 8 REVIEW_REQUIRED (dispositioned, reviewer GO); predecessor 271a0a6c on fead1af "
             "failed v150_rcode / v150_migui (V150-Q1-01; its interrupted suite_g8 attempt logged one F in "
             "tests/test_v134_gui.py::test_resume_after_real_restart_two_processes during WinError 1455 commit exhaustion, "
             "environment-induced: passes alone, whole-group retry 449 / 449, passes in this Q1)"),
    "PERF": _R("not run", "241076d", "-", "-", "-", "-", "DEFERRED_OWNER_APPROVED (OWN-150-09)", op="-"),
    "OFFLINE": _R("not run", "241076d", "-", "-", "network/netmon_Q1.csv, netmon_Q2.csv (monitor only)", "-",
                  "DEFERRED_OWNER_APPROVED (OWN-150-12); monitor: 0 application connections", op="-"),
    "REAL_DISPLAY": _R("Q1 frozen_acceptance + native_dialogs", "241076d", "2026-12-13 16:02", "2026-12-13 18:17",
                       "qualification/SX_F150_Q1_20261213_181743_7a06b326.zip",
                       "6aa0a13f65eb6411d95c8142153a3ab7bd4ff28bd58fc2d268d790ca5a56b27b",
                       "kit -RealDisplay 396 / 396; N1 9 / 9; earlier stalled runs rd1 / rd2 kept (V150-KIT-RD-01 / -02)"),
    "Q2": _R("2906b10d", "241076d", "2026-12-13 18:20", "2026-12-13 19:29",
             "qualification/SX_F150_Q2_20261213_192959_2906b10d.zip", "eda2d9ab88b8a8ab3dd211396b773ad5c6e719ae758fdb7c82c4a2f377abfd07",
             "26 stages: 20 PASS_WITHIN_SCOPE, 6 REVIEW_REQUIRED (dispositioned, reviewer GO); Q1 pinned unchanged"),
    "AI_REVIEW": _R("G5", "241076d", "2026-12-12 23:35", "2026-12-13 19:45", "review/G5_partA_report.md; review/G5_final.md",
                    "7f82b636c6631950e3f984986938069bb3fb8e0c1a5f8aa5b8a3d6795e71ffdd",
                    "GO (developer-side fresh-context AI reviewer; not independent)", op="fresh-context AI review agent"),
    "PF17_500": _R("pf17", "integration tree (src = candidate src_digest ac6b466d)", "2026-12-12 20:40", "2026-12-12 21:45",
                   "pf102/raw/pf17.jsonl", "54a8761d34662ba527342e008423029abdf16958e7fa44986892f8b7018ca972",
                   "2000 results, 0 failed; PASS_WITH_EXPLICIT_APPROVED_DEVIATION (OWN-150-10)"),
})
RUN_SCOPE = {
    "FULL_SUITE": "full cumulative source suite of record on the build tree (pinned collect-only roster; JUnit per group)",
    "KIT_FROZEN": "SX-ACC-1.5.0-1 (396 checks) on the frozen portable, real display (-RealDisplay), 0 widget dialogs",
    "ATA_CONFIGURED": "configured ATA suite, adapter 0.10.0 / ATA-CONTRACT-1.9.0, qualification mode",
    "ATA_PILOT": "frozen ATA pilot against the portable candidate (39 inherited + ATA-216..219)",
    "Q1": "runner 1.0.0-F150.2 Q1 (35 stages)", "Q2": "runner 1.0.0-F150.2 Q2 (26 stages), Q1 archive pinned",
    "PERF": "matched performance v1.4.0 vs v1.5.0 (owner idle window), 1 warm-up + 10 interleaved pairs",
    "OFFLINE": "offline run with the temporary firewall block (exe, Rscript, Rterm, R.exe)",
    "REAL_DISPLAY": "real-display kit and N1 native dialogs, automated by the UI Automation driver (OWN-150-06); no physical session",
    "PF17_500": "V15-PF17 (PF102) 500-replicate MI calibration run",
    "AI_REVIEW": "fresh-context AI review agent (G5): source, contracts, raw evidence",
}


def build_runs() -> list[dict]:
    rows = []
    for s in RUN_STAGES:
        r = RUNS[s]
        filled = all(v != PENDING for v in r.values())
        rows.append({"run_key": s, "scope": RUN_SCOPE[s], **r,
                     "status": "NOT_RUN" if not filled else "REVIEW_REQUIRED",
                     "qualification_pending": "none" if filled else f"PENDING:{s}",
                     "notes": "fill RUNS in make_registers.py from the run's evidence, then regenerate"})
    return rows


# ---- builders ------------------------------------------------------------------------------------------------------
def handoff_07() -> list[tuple[str, ...]]:
    """(id, area, requirement, basis, section, gate, positive, negative) of handoff matrix 07 (unchanged text)."""
    return HANDOFF_07


def build_trace(junit, defects) -> list[dict]:
    rows = []
    for (rid, area, req, basis, sec, gate, pos, neg) in handoff_07():
        dev, impl, tests, ev, stages, dec, note = REQ[rid]
        so, _ = outcome(tests, junit)
        rows.append({"requirement_id": rid, "area": area, "requirement": req, "owner_decisions_or_basis": basis,
                     "contract_section": sec, "gate": gate, "positive_acceptance": pos, "negative_acceptance": neg,
                     "status": qual_status(stages, tests, junit), "implementation_path": impl,
                     "test_node_ids": J(tests), "evidence_hash_or_path": ev, "reviewer_disposition": REVIEWER,
                     "owner_exception_id": dec, "dev_status": dev, "qualification_pending": pending(stages),
                     "source_suite_outcome": so, "notes": note})
    op = [d for d in defects if d["status"] in OPEN_STATES]
    grade = {d["id"]: (re.match(r"\s*P([0-4])\b", d["severity"]) or [None, None])[1] for d in op}
    o02 = sorted(i for i, g in grade.items() if g in ("0", "1", "2"))
    o3 = sorted(i for i, g in grade.items() if g == "3")
    unk = sorted(i for i, g in grade.items() if g is None)
    pend = sorted({s for s in QUAL if QUAL[s] == PENDING})
    gaps = [r["requirement_id"] for r in rows if r["dev_status"] in ("known open", "coverage gap", "needs owner decision")]
    blocked = bool(o02 or o3 or unk or pend or gaps)
    rows.append({"requirement_id": "REL-G1", "area": "Release gate",
                 "requirement": "Zero unresolved P0-P2, no unapproved residual P3, no unresolved mandatory scope, every "
                                "qualification stage evidenced (handoff 11 sections 7-8)",
                 "owner_decisions_or_basis": "OD18, OD26", "contract_section": "11 §7-8", "gate": "G5/G6",
                 "positive_acceptance": "derived from defect_register_v1.5.0.csv and QUAL",
                 "negative_acceptance": "any open P0-P3, unknown severity, requirement gap or PENDING stage blocks",
                 "status": "BLOCKED" if blocked else "REVIEW_REQUIRED", "implementation_path": "docs/v1.5.0/make_registers.py",
                 "test_node_ids": DOCS_T, "evidence_hash_or_path": "defect_register_v1.5.0.csv",
                 "reviewer_disposition": REVIEWER, "owner_exception_id": "",
                 "dev_status": "implemented+tested", "qualification_pending": J(f"PENDING:{s}" for s in pend) or "none",
                 "source_suite_outcome": outcome([DOCS_T], junit)[0],
                 "notes": f"open P0-P2: {len(o02)} {o02}; open (unapproved) P3: {len(o3)} {o3}; open with an "
                          f"unrecognised severity: {len(unk)} {unk}; open P4: "
                          f"{sum(1 for i, g in grade.items() if g == '4')}; requirement gaps: {len(gaps)} {gaps}; "
                          f"stages pending: {len(pend)}"})
    return rows


def build_routes(junit) -> list[dict]:
    rows = []
    for (rid, fam, prio, contract, adverse) in HANDOFF_08:
        st, conf, ref, tests, ev, disp, edu, dec = ROUTES[rid]
        stages = ROUTE_STAGES + (("PF17_500",) if rid in ROUTE_PF17 else ())
        rows.append({"route_id": rid, "route_family": fam, "scope_priority": prio, "candidate_contract_to_verify": contract,
                     "adverse_controls": adverse, "implementation_status": st, "eligible_configuration": conf,
                     "estimator_and_pooling_reference": ref, "actual_tests": J(tests), "evidence": ev, "disposition": disp,
                     "qualification_status": qual_status(stages, tests, junit), "qualification_pending": pending(stages),
                     "educational_code": edu, "decision_ids": dec, "source_suite_outcome": outcome(tests, junit)[0]})
    return rows


def build_methods(junit) -> list[dict]:
    src = list(csv.DictReader(TEACH06.open(encoding="utf-8-sig", newline="")))
    rows = []
    for r in src:
        m = r["method_id"]
        tests = r["test_ids"].split()
        ids, disp = r["actual_registry_ids_and_options"], r["disposition"]
        if m in MI_METHOD:
            extra, impl, d = MI_METHOD[m]
            tests += extra
            ids = f"{ids} {impl}".strip()
            disp = f"{d}; lesson version 2 (supported) per WS_MIGUI_NOTES.md section 2.4" if d.startswith("supported") \
                else d
        stages = ("Q1", "Q2", "KIT_FROZEN")
        rows.append({**{k: r[k] for k in ("method_id", "title", "scope_basis", "four_level_lesson",
                                          "educational_code_template_and_analysis", "simulation_exercise_mapping",
                                          "report_styles")},
                     "status": qual_status(stages, tests, junit), "actual_registry_ids_and_options": ids,
                     "lesson_ids": r["lesson_ids"], "test_ids": J(tests), "reference_evidence": r["reference_evidence"],
                     "disposition": disp, "dev_status": "implemented+tested" if not m.startswith(("MI12", "MI13"))
                     else "refused-with-reason", "teach_dev_status": r["status"], "edu_code_actual": EDU_CODE[m],
                     "qualification_pending": pending(stages), "source_suite_outcome": outcome(tests, junit)[0]})
    return rows


def build_defects(junit) -> list[dict]:
    old = {r["id"]: r for r in csv.DictReader(V140_DEFECTS.open(encoding="utf-8", newline=""))}
    rows = []
    for i, (st, sev, corr, tests, red, green, dec, note) in CARRIED.items():
        o = old[i]
        rows.append({"id": i, "severity": sev, "origin": "carried from defect_register_v1.4.0.csv (v1.4.0 severity "
                     f"{o['severity']}, status {o['status']})", "summary": o["summary"], "correction": corr,
                     "regression_tests": J(tests), "red_evidence": red, "green_evidence": green, "status": st,
                     "decision_ids": dec, "qualification_pending": pending(Q12 + ("KIT_FROZEN",)),
                     "source_suite_outcome": outcome(tests, junit)[0], "notes": note})
    for i in CARRIED_UNCHANGED:
        o = old[i]
        rows.append({"id": i, "severity": o["severity"], "origin": "carried from defect_register_v1.4.0.csv "
                     "(owner-accepted 2026-12-11)", "summary": o["summary"], "correction": o["correction"],
                     "regression_tests": "", "red_evidence": "", "green_evidence": "", "status": o["status"],
                     "decision_ids": "", "qualification_pending": "none",
                     "source_suite_outcome": "no test cited", "notes": "carried unchanged; not touched in v1.5.0 "
                     "(WS_CARRY_NOTES.md: remaining P4 observations carried)"})
    for (i, sev, origin, summ, corr, tests, red, green, st, dec, note) in NEW_DEFECTS:
        rows.append({"id": i, "severity": sev, "origin": origin, "summary": summ, "correction": corr,
                     "regression_tests": J(tests), "red_evidence": red, "green_evidence": green, "status": st,
                     "decision_ids": dec, "qualification_pending": pending(Q12) if st != "OPEN" else "fix or disposition first",
                     "source_suite_outcome": outcome(tests, junit)[0], "notes": note})
    return rows


def build_decisions() -> list[dict]:
    rows = []
    for (i, topic, choice, reqs) in OD:
        rows.append({"decision_id": i, "date": "2026-12-11", "kind": "OWNER_DECISION (handoff 02)", "topic": topic,
                     "decision": choice, "alternatives_and_impact": "", "requirement_ids": reqs, "defect_ids": "",
                     "evidence": "handoff 02_Owner_Decision_Register.md / Owner_Decisions.csv", "status": "APPROVED"})
    for (i, d, topic, dec, alt, reqs, dfs, ev) in OWNER_DECISIONS:
        rows.append({"decision_id": i, "date": d, "kind": "OWNER_DECISION", "topic": topic, "decision": dec,
                     "alternatives_and_impact": alt, "requirement_ids": reqs, "defect_ids": dfs, "evidence": ev,
                     "status": "APPROVED"})
    for (i, topic, dec, alt, reqs, ev) in INTEGRATOR_DEFAULTS:
        rows.append({"decision_id": i, "date": DATE, "kind": "INTEGRATOR_DEFAULT", "topic": topic, "decision": dec,
                     "alternatives_and_impact": alt, "requirement_ids": reqs, "defect_ids": "", "evidence": ev,
                     "status": "PROPOSED_PENDING_OWNER_RATIFICATION"})
    for (i, d, kind, topic, dec, alt, reqs, dfs, ev, st) in OTHER_DECISIONS:
        rows.append({"decision_id": i, "date": d, "kind": kind, "topic": topic, "decision": dec,
                     "alternatives_and_impact": alt, "requirement_ids": reqs, "defect_ids": dfs, "evidence": ev,
                     "status": st})
    return rows


def build_gates() -> list[dict]:
    rows = []
    for (g, scope, dev, stages, dec) in GATES:
        rows.append({"gate": g, "candidate_commit": CANDIDATE_COMMIT, "artifact_sha256": PORTABLE_SHA256,
                     "test_roster_hash": TEST_ROSTER_SHA256,
                     "evidence": J(f"{s}: {QUAL[s]}" for s in stages) if all(QUAL[s] != PENDING for s in stages)
                     else pending(stages),
                     "raw_status": "NOT_RUN" if any(QUAL[s] == PENDING for s in stages) else
                     ("DEFERRED_OWNER_APPROVED (part)" if any(_deferred(s) for s in stages) else "REVIEW_REQUIRED"),
                     "approved_deviation_id": dec, "reviewer_disposition": REVIEWER, "scope": scope,
                     "developer_side_evidence": dev, "qualification_pending": pending(stages)})
    return rows


def build_tests(junit, summ, trace, defects) -> list[dict]:
    rows = []
    for r in trace:
        refs = split(r["test_node_ids"])
        rid = r["requirement_id"]
        stages = REQ[rid][4] if rid in REQ else tuple(QUAL)
        rows.append({"id": rid, "register": "requirements_traceability", "scope": r["requirement"],
                     "candidate_commit": CANDIDATE_COMMIT, "exact_test_ids": r["test_node_ids"],
                     "independent_reference": r["evidence_hash_or_path"], "red_evidence": "",
                     "source_suite_outcome": outcome(refs, junit)[0],
                     "Q1_status": "NOT_RUN" if QUAL["Q1"] == PENDING else "see Q1 evidence", "Q1_evidence": QUAL["Q1"],
                     "Q2_status": "NOT_RUN" if QUAL["Q2"] == PENDING else "see Q2 evidence", "Q2_evidence": QUAL["Q2"],
                     "physical_status": "NOT_RUN" if QUAL["REAL_DISPLAY"] == PENDING else "see real-display evidence",
                     "physical_evidence": QUAL["REAL_DISPLAY"], "qualification_pending": pending(stages),
                     "disposition": r["status"], "reviewer": REVIEWER})
    for d in defects:
        if not d["regression_tests"]:
            continue
        refs = split(d["regression_tests"])
        rows.append({"id": d["id"], "register": "defect_register", "scope": d["summary"],
                     "candidate_commit": CANDIDATE_COMMIT, "exact_test_ids": d["regression_tests"],
                     "independent_reference": "", "red_evidence": d["red_evidence"],
                     "source_suite_outcome": outcome(refs, junit)[0],
                     "Q1_status": "NOT_RUN" if QUAL["Q1"] == PENDING else "see Q1 evidence", "Q1_evidence": QUAL["Q1"],
                     "Q2_status": "NOT_RUN" if QUAL["Q2"] == PENDING else "see Q2 evidence", "Q2_evidence": QUAL["Q2"],
                     "physical_status": "NOT_RUN" if QUAL["REAL_DISPLAY"] == PENDING else "see real-display evidence",
                     "physical_evidence": QUAL["REAL_DISPLAY"], "qualification_pending": d["qualification_pending"],
                     "disposition": d["status"], "reviewer": REVIEWER})
    for s in summ:
        rows.append({"id": "JUNIT:" + s["file"], "register": "junit_import", "scope": "source suite JUnit file",
                     "candidate_commit": CANDIDATE_COMMIT, "exact_test_ids": "", "independent_reference": "sha256 " + s["sha256"],
                     "red_evidence": "", "source_suite_outcome": f"{s['testcases']} testcases: {s['passed']} passed, "
                     f"{s['skipped']} skipped, {s['xfailed']} xfailed, {s['failed']} failed, {s['error']} errors",
                     "Q1_status": "", "Q1_evidence": "", "Q2_status": "", "Q2_evidence": "", "physical_status": "",
                     "physical_evidence": "", "qualification_pending": "", "disposition": "imported (developer-side "
                     "source run unless it is the Q1 / Q2 evidence)", "reviewer": REVIEWER})
    return rows


# ---- handoff matrix text (07 / 08 kept unchanged; 06 comes from the teach workstream's filled copy) ---------------
HANDOFF_07 = [
    ("A01", "Architecture", "Pin exact v1.4 baseline and full inventory", "inherited or approved additional recommendation", "01 §2", "G0/ATA-G0", "Public source/portable digest, runtime manifests and registry reconcile", "Wrong hash/tag/old Alpha name rejected"),
    ("A02", "Architecture", "One consolidated release; retain existing workflows", "inherited or approved additional recommendation", "01 §1", "G2/G6", "All existing pages and exact code views accessible", "No deleted or silently substituted method; no public partial release"),
    ("A03", "Architecture", "Versioned registry and typed result identity", "inherited or approved additional recommendation", "01 §5", "G2/G3", "Registry-to-production dispatch and schema migration validated", "Tampered identity, stale context and missing binding refuse"),
    ("A04", "Architecture", "Offline portable and dependency governance", "inherited or approved additional recommendation", "01 §2,11", "G4", "Bundled R/packages/license inventory and actual offline launch/run/export", "Missing dependency controlled; no automatic install/connection"),
    ("A05", "Architecture", "Atomic persistence, privacy and explicit consent", "inherited or approved additional recommendation", "01 §5,10", "G2/G3", "Roundtrip, restore backups, staged exports with manifest", "Power loss, disk full, denied consent, killed export, wrong project no leak"),
    ("A06", "Architecture", "Bounded progress and cancellation", "inherited or approved additional recommendation", "01 §5", "G2/G4", "Large plan shows estimates and counts; cancel leaves coherent partial state", "Nonfinite size/budget, overflow, disk limit, orphan workers refused"),
    ("A07", "Carry-forward", "F140-OD-01 basis estimands", "inherited or approved additional recommendation", "01 §3", "G1/G2", "Spline/poly/factor/interaction correct wording in typed result/report/code", "Misleading labels with colon/log(x), historical record immutable"),
    ("A08", "Carry-forward", "F140-AUD-T01 visible reasons", "inherited or approved additional recommendation", "01 §3", "G2", "Disabled control visible reason and stable ID across affected pages", "Switch result/project clears reason; keyboard no stale action"),
    ("A09", "Carry-forward", "F140-QUAL-01 investigate and fix or explicit owner disposition", "inherited or approved additional recommendation", "01 §3", "G3/G4", "Deterministic race reproduction if possible, repeated reopen/save and cleanup", "Preserve original failure, unchanged threshold, stressed scheduling"),
    ("A10", "Carry-forward", "F140-QUAL-04 native dialog harness", "inherited or approved additional recommendation", "01 §3", "G3/ATA-G5", "Real display import/open/save/export/cancel; all required mapped routes", "No in-process native-dialog crash or hidden skipped checks"),
    ("A11", "Precision", "Central adaptive formatter and raw view", "inherited or approved additional recommendation", "01 §4", "G1/G2", "Small/large values, close endpoints, signed effects, exact display copy", "No nonzero p rendered zero; no rounding affects inference, sorting or replay"),
    ("M01", "MI", "Missingness types, exact masks, denominator and row identity", "inherited or approved additional recommendation", "03 §1", "G1/G2", "PF042 exact masks and observed/missing counts; typed sentinel/structural cases", "No observed mutation or structural imputation, invalid code guard"),
    ("M02", "MI", "Diagnostic patterns and comparison", "inherited or approved additional recommendation", "03 §1", "G1/G2", "Exact pattern counts/plots and observed vs missing group statistics", "All/none missing, denominator zero, no mechanism certainty"),
    ("M03", "MI", "Little MCAR appropriate model", "inherited or approved additional recommendation", "03 §1", "G1", "Native reference and independent statistic/df under valid continuous data", "Singular/sparse/inappropriate type, convergence failures typed"),
    ("M04", "MI", "Confirmed MICE plan with four core variable types", "OD11", "03 §2", "G1/G2", "Native PMM/logreg/polyreg/polr; observed preserved; passive/constraints", "All missing, separation, cycle, role keys, infeasible donor/refusal"),
    ("M05", "MI", "Adaptive m and iteration recommendation with override", "OD12", "03 §2", "G1/G4", "Document m rationale, MC error, seed extension, budget, explicit confirmation", "m=1, invalid iterations, duplicate RNG, no silent truncation"),
    ("M06", "MI", "Separate lossless sets, immutable original, export/delete", "OD13,OD23", "03 §2", "G2/G3", "Hashes, restore/compressed manifest, explicit consent and deletion lineage", "Corruption/decompression cap, stale project, deleted set replay refused"),
    ("M07", "MI", "Diagnostics and safe failure accounting", "OD23", "03 §2", "G1/G2", "Chain trace, observed vs imputed plots, events and count ledger", "Failed/cancelled/nonconverged set never silently eligible"),
    ("M08", "MI", "Scalar/vector pooling and inference", "OD08,OD24", "03 §3", "G1", "PF043 and independent formulas, within/between/total variance, df/FMI, t/CI/p", "m=1, zero/near-zero variance, nonfinite, inconsistent labels/cov, failed fit"),
    ("M09", "MI", "Core and all defensible eligible model routes", "OD08,OD17", "03 §3", "G1/G2", "Every route matrix row evaluated; real R fit + independent pool; correct df/scale", "Unsupported metric/design and incompatible estimands refused"),
    ("M10", "MI", "Method-specific joint tests, effects, predictions", "OD17", "03 §3", "G1/G2", "D1/D2/D3 where valid; same-covariance contrast and pooled plot verification", "No average p/AIC/SE, no stacked data, invalid joint or cross-scale CI"),
    ("M11", "MI", "Complete-case and alternative plan plus verified MNAR sensitivity", "OD14", "03 §4", "G1/G2", "Known delta, zero reference where valid, observed cells immutable, scenario comparison", "Wrong sign/nonfinite/unsupported delta; no tune-for-significance"),
    ("M12", "MI", "Conditional AMD/MI selection and validation", "OD09", "03 §5", "G1/G2/G3", "Explicit verified route or reasoned conditional refusal; split first/train-only impute", "Perturb held-out outcomes; donor/cluster/time leakage; budget partial"),
    ("M13", "MI", "Pooled default, individual estimates, reports and replay", "OD24", "03 §3", "G2/G3", "Per-imputation status/cov, pooled tables, exact replay and report agree", "No pretending failed/missing fit complete; wrong set/consent refused"),
    ("T01", "Teaching", "Standalone and result-linked learning", "OD01,OD10,OD19", "04 §1", "G2", "Open with no data; from each actual supported result correct lesson", "No stale result after switch; unsupported method clearly labelled"),
    ("T02", "Teaching", "Complete versioned method inventory", "OD01,OD25", "04 §2", "G2/G5", "Every actual route maps lesson, code, example, reporting and tests", "Unmapped supported route fails coverage test"),
    ("T03", "Teaching", "Four levels with shared statistical facts", "OD04", "04 §2", "G1/G2", "All levels render correct hypotheses/scale/CI/limitations", "No fabricated causality, per-unit basis error, nonsignificance equivalence"),
    ("T04", "Teaching", "Contextual navigation, glossary, method and formula education", "OD10", "04 §1–2", "G2", "Search aliases, compare methods, direct lesson and back link", "No lowest-p automatic recommendation; old result uses old data"),
    ("T05", "Teaching", "Seeded interactive simulations", "OD05", "04 §3", "G1/G2/G4", "SIM01–11 actual controls, independent reference and MC uncertainty", "Invalid params, cancel and project mutation guards"),
    ("T06", "Teaching", "Synthetic nursing, clinical, general learning datasets", "OD06", "04 §4", "G2/G3", "Generation seed/dictionary, example verified actual fits and code", "No real patient data, no active project overwrite, invalid example explains"),
    ("T07", "Teaching", "Optional quizzes and worked exercises", "OD20", "04 §4", "G2", "Correct feedback, reset and reproducible numeric answers", "Invalid answers not treated correct; no misleading interpretation"),
    ("T08", "Teaching", "APA 7, clinical and general report examples", "OD07,OD22", "04 §5", "G1/G2", "Tables and paragraphs consistent with result at every style, incl MI", "No made-up effect, denominator or unsupported clinical conclusion"),
    ("T09", "Teaching", "Versioned content correctness, export and privacy", "OD25", "04 §5–6", "G2/G5", "Manifest, reviewed references, copy/export same text, preserved historical", "No sensitive data by default, stale or unreviewed content blocks"),
    ("R01", "R education", "Three educational/exact modes retaining other code views", "OD02", "05 §1", "G2", "Template and concise primary actual workflow, exact available", "No loss of full reproducibility or hundreds-line orchestration default"),
    ("R02", "R education", "Runnable practical workflow with actual spec", "OD02,OD15", "05 §2", "G1/G2", "Setup/fit/results/diagnostics/plot in ordinary R; proper names and sample", "Wrong factors, aliases, offsets, filters, no data precondition refused"),
    ("R03", "R education", "Brief code explanations", "OD03", "05 §1", "G2", "Major functions/formula parts and package notes correct", "No long line-by-line burden or false inference"),
    ("R04", "R education", "Numerical equivalence and simplification disclosure", "OD15", "05 §2–3", "G1/G3", "Compare independent output, status and exact recorded quantities", "Alternative method cannot be labelled exact; tamper check"),
    ("R05", "R education", "Standard R/RStudio packages, safe code and minimal dependencies", "OD16", "05 §2", "G2/G3", "Fresh ordinary R executes without app; relative paths and Unicode", "No unsafe eval, internal helper reliance, network or auto-install"),
    ("R06", "R education", "Copy/export only, no internal execution", "OD21", "05 §1", "G2/G3", "Actual UI copy/save and existing separate Console intact", "No execute button/action or automatic code run, no default row export"),
    ("Q01", "Qualification", "Developer operator + separate AI review agent", "OD18", "11", "G5", "Fresh review report, raw evidence and responsibilities documented", "No mislabel of independent human audit"),
    ("Q02", "Qualification", "No silent mandatory reductions", "OD26", "11", "G5/G6", "All scope IDs mapped, approved decision IDs for deviations", "Unapproved waiver, skipped test as PASS blocks release"),
    ("Q03", "Qualification", "Full inherited regression and PF", "inherited or approved additional recommendation", "09,10", "G1/G3", "Pinned roster, inherited 345 and ATA equivalent/extended coverage", "No weakened tolerances or dropped checks, historical fail retained"),
    ("Q04", "Qualification", "Q1 broad exact candidate", "inherited or approved additional recommendation", "11", "G0–G3", "Complete stages, hashes, native/independent oracle and all new routes", "Wrong binary/stale runner, empty worker evidence rejects"),
    ("Q05", "Qualification", "Q2 complementary exact candidate", "inherited or approved additional recommendation", "11", "G3", "Fresh run, history, recovery, adverse, cancellation, reruns", "Tamper, partial, wrong archive, cross-project and leakage guards"),
    ("Q06", "Qualification", "Matched performance on stable baseline", "inherited or approved additional recommendation", "11", "G4", "Same workloads/environment, 10 paired repetitions as protocol; MI-specific budget", "Loaded runs distinguished; >20% investigated; no threshold relaxation"),
    ("Q07", "Qualification", "Real display, offline and portable evidence", "inherited or approved additional recommendation", "11", "G4/ATA-G5", "Required physical/faithful automated routes, disconnect or explicit new waiver", "Native dialog omissions not pass; monitored-only disclosed"),
    ("Q08", "Qualification", "Acceptance and exact immutable publication", "OD18,OD26", "11", "G6/ATA-G6", "Zero open P0–P2/no unapproved P3, all gates, verified public artifact", "New scope waiver or rebuild invalidates authorization"),
]
HANDOFF_08 = [
    ("MI-R01", "Mean and independent mean difference", "MANDATORY_CORE", "Common target; scalar estimate and variance; Student/Welch design-specific df", "Group and sample preserved; compare native within fit and Rubin formula"),
    ("MI-R02", "Paired mean/difference", "MANDATORY_CORE", "Pair-level imputation compatibility, within-pair difference and covariance", "No broken pairs or independent treatment"),
    ("MI-R03", "OLS / ANCOVA / fixed contrasts", "MANDATORY_CORE", "Common design, coefficient vector and full covariance, residual df", "Same levels/contrasts; interactions, basis compatibility"),
    ("MI-R04", "Binary logistic", "MANDATORY_CORE", "Log-odds coefficients; valid covariance; transform pooled bounds", "Separation, rare events, reference/event"),
    ("MI-R05", "Poisson with/without exposure", "MANDATORY_CORE", "Log-rate/mean scale, offset once, covariance, df", "Positive finite exposure, count eligibility"),
    ("MI-R06", "NB2, quasi-Poisson, Gamma", "CONDITIONAL_EVALUATE", "Family-specific covariance/dispersion/df; no quasi likelihood", "Boundary, positive outcomes, scale, fit failure"),
    ("MI-R07", "Robust covariance / hierarchical contrasts", "CONDITIONAL_EVALUATE", "Within covariance actual HC variant and df; joint test validated", "No conventional covariance substitution"),
    ("MI-R08", "Ordinal logistic / multinomial", "CONDITIONAL_EVALUATE", "Canonical category-specific coefficients and covariance, common levels", "Nonestimable thresholds/category absence, rule2 MLE"),
    ("MI-R09", "ANOVA, RM/mixed ANOVA and post-hoc", "CONDITIONAL_EVALUATE", "Pool estimands/contrasts; validated joint methods; correct paired structure", "No mean F/p; sphericity and df contract"),
    ("MI-R10", "Correlation, proportion, 2x2 and rank methods", "CONDITIONAL_EVALUATE", "Estimator-specific transforms/variance, exact-test pooling only validated method", "Zero cells/ties/bounds, no average exact p"),
    ("MI-R11", "Equivalence / noninferiority", "CONDITIONAL_EVALUATE", "Pool relevant effect/variance, correct margins and component tests", "No equivalence based on ordinary nonsignificance"),
    ("MI-R12", "Linear mixed / longitudinal / MMRM", "CONDITIONAL_EVALUATE", "Congenial design-aware imputation; fixed-effects covariance/df; variance components separate", "Within-between cluster, time order, new groups, convergence"),
    ("MI-R13", "GLMM / CLMM / GEE / multilevel categorical", "CONDITIONAL_EVALUATE", "Appropriate clustered imputation and target, fixed effects/covariance/df; conditional vs marginal", "No independent FCS pretending cluster valid; random effects/variance unsupported without contract"),
    ("MI-R14", "Survey descriptives and regression", "CONDITIONAL_EVALUATE", "Design-aware imputation, strata/PSU/weights/FPC, design covariance and df", "Domain and replicate design, no unweighted substitution"),
    ("MI-R15", "Mediation and nonlinear effect sizes", "CONDITIONAL_EVALUATE", "Indirect effect/variance or verified MI+bootstrap nesting, causal limitations", "No product of pooled coefficients as generic indirect estimator"),
    ("MI-R16", "Reliability / EDA / existing measurement", "CONDITIONAL_EVALUATE", "Appropriate estimator-specific pooling or descriptive individual view", "No MI as permission for v1.6 expansion"),
    ("MI-R17", "Prediction, standardized margins, contrasts/slopes", "CONDITIONAL_EVALUATE", "Within-imputation target and covariance, common grid/scale, valid pooling", "No average CI or coefficient-only full survey margin claim"),
    ("MI-R18", "AMD inference/selection", "CONDITIONAL_EVALUATE", "Prespecified coherent selection and pooled tests/metrics; post-selection caveat", "No per-imputation winner pooling; no average p/AIC"),
    ("MI-R19", "Holdout/CV/bootstrap/forecast validation", "CONDITIONAL_EVALUATE", "Split original first; actual training-only imputation, selection and fitting; score eligible true outcomes", "Perturb heldout outcomes, groups, donors, future; verify no leakage"),
    ("MI-R20", "Advanced multilevel / survey imputation", "CONDITIONAL_EVALUATE", "Verified imputation engine and design contract, structural/key policies", "No generic imputation of IDs, weights, all missing groups"),
    ("MI-R21", "MNAR continuous and binary routes", "MANDATORY_VERIFIED_SENSITIVITY", "At least verified meaningful MNAR method; evaluate continuous and binary; exact delta scale", "Observed values retained, alternatives and limits disclosed; unmet mandatory scope escalate"),
    ("MI-R22", "All remaining production configurations", "CONDITIONAL_EVALUATE", "Expand matrix per actual route; define estimator, design, covariance and df, validation plan", "No unsupported result advertised; reason/alternative/approval if mandatory reduction"),
]

OUTPUTS = {
    "requirements_traceability_v1.5.0.csv": ["requirement_id", "area", "requirement", "owner_decisions_or_basis",
                                             "contract_section", "gate", "positive_acceptance", "negative_acceptance",
                                             "status", "implementation_path", "test_node_ids", "evidence_hash_or_path",
                                             "reviewer_disposition", "owner_exception_id", "dev_status",
                                             "qualification_pending", "source_suite_outcome", "notes"],
    "method_coverage_v1.5.0.csv": ["method_id", "title", "scope_basis", "four_level_lesson",
                                   "educational_code_template_and_analysis", "simulation_exercise_mapping", "report_styles",
                                   "status", "actual_registry_ids_and_options", "lesson_ids", "test_ids",
                                   "reference_evidence", "disposition", "dev_status", "teach_dev_status", "edu_code_actual",
                                   "qualification_pending", "source_suite_outcome"],
    "mi_route_matrix_v1.5.0.csv": ["route_id", "route_family", "scope_priority", "candidate_contract_to_verify",
                                   "adverse_controls", "implementation_status", "eligible_configuration",
                                   "estimator_and_pooling_reference", "actual_tests", "evidence", "disposition",
                                   "qualification_status", "qualification_pending", "educational_code", "decision_ids",
                                   "source_suite_outcome"],
    "defect_register_v1.5.0.csv": ["id", "severity", "origin", "summary", "correction", "regression_tests",
                                   "red_evidence", "green_evidence", "status", "decision_ids", "qualification_pending",
                                   "source_suite_outcome", "notes"],
    "decision_register_v1.5.0.csv": ["decision_id", "date", "kind", "topic", "decision", "alternatives_and_impact",
                                     "requirement_ids", "defect_ids", "evidence", "status"],
    "Gate_Register_v1.5.0.csv": ["gate", "candidate_commit", "artifact_sha256", "test_roster_hash", "evidence",
                                 "raw_status", "approved_deviation_id", "reviewer_disposition", "scope",
                                 "developer_side_evidence", "qualification_pending"],
    "Test_Register_v1.5.0.csv": ["id", "register", "scope", "candidate_commit", "exact_test_ids",
                                 "independent_reference", "red_evidence", "source_suite_outcome", "Q1_status",
                                 "Q1_evidence", "Q2_status", "Q2_evidence", "physical_status", "physical_evidence",
                                 "qualification_pending", "disposition", "reviewer"],
}
OUTPUTS["Run_Register_v1.5.0.csv"] = ["run_key", "scope", *RUN_FIELDS, "status", "qualification_pending", "notes"]
STATUS_KEYS = {"requirements_traceability_v1.5.0.csv": ("status",), "method_coverage_v1.5.0.csv": ("status",),
               "mi_route_matrix_v1.5.0.csv": ("qualification_status",), "Gate_Register_v1.5.0.csv": ("raw_status",),
               "capability_register_v1.5.0.csv": ("v150_status",), "Run_Register_v1.5.0.csv": ("status",),
               **{"rev4/" + n: ("v150_status",) for n in XW_FILES}}
TEST_FIELDS = {"capability_register_v1.5.0.csv": "v150_tests", **{"rev4/" + n: "v150_carried_tests" for n in XW_FILES},
               "requirements_traceability_v1.5.0.csv": "test_node_ids", "method_coverage_v1.5.0.csv": "test_ids",
               "mi_route_matrix_v1.5.0.csv": "actual_tests", "defect_register_v1.5.0.csv": "regression_tests",
               "Test_Register_v1.5.0.csv": "exact_test_ids"}


def render(fields: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fields, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def build(junit=None, summ=(), collected=None) -> dict[str, str]:
    """name -> CSV text; refuses (SystemExit) on a missing test reference, a status outside the vocabulary or a
    privacy hit. Nothing is written here."""
    defects = build_defects(junit)
    trace = build_trace(junit, defects)
    cap_fields, caps = build_capability_register(junit)
    xws = build_crosswalks(junit)
    fields = {**OUTPUTS, "capability_register_v1.5.0.csv": cap_fields, **{n: f for n, (f, _) in xws.items()}}
    tables = {
        "requirements_traceability_v1.5.0.csv": trace,
        "method_coverage_v1.5.0.csv": build_methods(junit),
        "mi_route_matrix_v1.5.0.csv": build_routes(junit),
        "defect_register_v1.5.0.csv": defects,
        "decision_register_v1.5.0.csv": build_decisions(),
        "Gate_Register_v1.5.0.csv": build_gates(),
        "Test_Register_v1.5.0.csv": build_tests(junit, list(summ), trace, defects),
        "capability_register_v1.5.0.csv": caps,
        "Run_Register_v1.5.0.csv": build_runs(),
        **{n: rows for n, (_, rows) in xws.items()},
    }
    problems = []
    for name, rows in tables.items():
        f = TEST_FIELDS.get(name)
        for r in rows:
            for ref in (split(r[f]) if f else []):
                p = ref_problem(ref, collected)
                if p:
                    problems.append(f"{name} {next(iter(r.values()))}: {p}")
            for k in STATUS_KEYS.get(name, ()):
                if r[k].split(" ", 1)[0] not in STATUS_VOCAB:
                    problems.append(f"{name} {next(iter(r.values()))}: status {r[k]!r} outside the handoff vocabulary")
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
    od = pathlib.Path(a.out)
    for name, text in {**out, **extra}.items():
        p = od / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="")
        print(p.relative_to(od) if p.is_relative_to(od) else p, text.count("\n") - 1, "rows")


if __name__ == "__main__":
    sys.exit(main())
