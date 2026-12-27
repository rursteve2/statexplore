"""Builds the v1.7.1 decision, defect, traceability and closure registers from the repository records (never hand-edited),
following docs/v1.7.0/make_registers.py one version further (quoted CSV, LF).

    python docs/v1.7.1/make_registers.py [--check]

Outcomes are edited in ONE place: docs/v1.7.1/outcomes_v171.json (defect status, fix commit, tests, evidence, reviewer; the
closure tracker cells; `frozen` = the build commit after the freeze). Texts that do not change with an outcome are below.

Outputs (docs/v1.7.1/):
- decision_register_v1.7.1.csv          the tables of DECISIONS_v1.7.1.md + every v1.7.0 row unchanged (v171_note appended)
- defect_register_v1.7.1.csv            every v1.7.0 row unchanged (v171_note appended; the three P3 items taken up again are
                                        marked SUPERSEDED_BY_V171_ROW) + the v1.7.1 rows
- requirements_traceability_v1.7.1.csv  every v1.7.0 row unchanged (v171_change / v171_implementation / v171_tracker_row
                                        appended) + one row per tracker row V171-01 .. V171-12
- closure_tracker_v1.7.1.csv            the owner's tracker (columns, ids and check texts unchanged) with the recorded outcomes

A row is never closed without evidence. The build refuses: an unknown status; CORRECTED / VERIFIED without a fix commit (or, for a
verification row, "no code change"), an existing test, evidence and a reviewer entry; a tracker disposition other than PENDING
without Build, Test IDs, After, Evidence and Reviewer; any other value than OWNER_DEFERRED for V171-16; a test node that does
not exist. `--check` exits 1 when a written file differs from what the records give now.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
V170 = ROOT / "docs" / "v1.7.0"
VERSION, DATE, PENDING = "1.7.1", "2026-12-25", "PENDING"
STATUSES = {"OPEN", "CORRECTED", "CORRECTED_PENDING_REVIEW", "PARTLY_CORRECTED", "VERIFIED", "DISCLOSED", "RESTRICTION_PROPOSED", "OWNER_DECISION"}
# accepted by the owner in a decision of its own (DECISIONS_v1.7.1.md, section of 27 December 2026): still a deviation / limit / restriction, never a pass
ACCEPTED = {"OPEN_DEVIATION_ACCEPTED_BY_OWNER", "LIMIT_ACCEPTED_BY_OWNER", "RESTRICTION_ACCEPTED_BY_OWNER"}
DISPOSITIONS = {"PENDING", "PASS", "PASS_WITH_ACCEPTED_DEVIATION", "FAIL", "BLOCKED", "OWNER_DEFERRED", "RESTRICTION_PROPOSED"}
TRACKER_FIELDS = ["ID", "Check", "Build", "Test IDs", "Before", "After", "Evidence and digest", "Reviewer", "Disposition"]


def _v170():
    spec = importlib.util.spec_from_file_location("make_registers_v170_for_v171", V170 / "make_registers.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


G = _v170()                                  # q (CSV writer), _raw, node_problem: the v1.7.0 helpers unchanged
OUT = json.loads((HERE / "outcomes_v171.json").read_text(encoding="utf-8"))
H, RV = "v1.7.1 corrective handoff of 25 December 2026", "independent review of v1.7.0"

# id, kind, severity, area, summary, evidence of the finding, decision ids, origin, tracker row
DEFECTS = [
    ("AUD170-001", "AUDIT_FINDING", "P2 (provisional, handoff)", "SEM data preflight (analysis/sem/preflight.py)",
     "with full-information ML in two groups, an item without any observed value in one group gave no issue and the page showed the "
     "clean summary; a single observed value blocked. No incorrect fitted result was established. Required: coverage by group and "
     "item, unsupported free parameters refused with group and item, valid FIML rows and the pairwise-overlap control kept",
     f"{RV}; v170/test_preflight_171.py case missing_B (red before any change)", "OWN-171-01", RV, "V171-01"),
    ("AUD170-002", "AUDIT_FINDING", "P3 (provisional, handoff)", "SEM data preflight (analysis/sem/preflight.py)",
     "finite values of extreme size: a scale of 1e200 raised LinAlgError in the preflight text, 1e-200 was called not positive "
     "definite. Required: no exception, no singularity claim from units alone, a specific refusal where needed, data unchanged, genuine "
     "singularity still reported", f"{RV}; v170/test_preflight_171.py cases large and small (red before any change)", "OWN-171-01", RV, "V171-02"),
    ("R170E-P3-5", "REVIEW_FINDING", "P3", "Stop life cycle (GUI task handling)",
     "taken up again from v1.7.0 (DISCLOSED there): a Stop pressed while no R request runs is not honoured and that run's result is "
     "delivered. Required: Stop during preparation, active fit and delivery; cancelled work never becomes current",
     "docs/v1.7.0/defect_register_v1.7.0.csv row R170E-P3-5", "OWN-171-01; OWN-171-02", "independent review E of v1.7.0", "V171-03"),
    ("R170G-7-LABELS", "REVIEW_FINDING", "P3", "SEM path diagram, large models",
     "taken up again from v1.7.0 (DISCLOSED there): labels of a six-factor model with six items per factor cannot be read at the fitted "
     "view. Required: legible navigation, unclipped exports, resize, zoom, reset and a small control",
     "docs/v1.7.0/defect_register_v1.7.0.csv row R170G-7-LABELS", "OWN-171-01; OWN-171-02", "independent review G of v1.7.0", "V171-04"),
    ("R164-05", "REVIEW_FINDING", "P3", "red evidence, runner tests",
     "taken up again from v1.7.0 (DISCLOSED there): 12 of the 14 recorded red runner tests are red on 45b4b87 only because the successor "
     "module is absent. Proposed resolution: each of the 14 is classified by what the OLD code does: 6 reproduce a defect, 4 are controls that "
     "already hold on the old code, 4 are new capabilities without an old counterpart. The recorded run and the v1.7.0 rows are unchanged",
     "docs/v1.7.1/R164_05.md", "OWN-171-01; INT-171-05", "v1.6.4 milestone review of 42682db4", "V171-05"),
    ("PRE-F1",
     "REVIEW_FINDING",
     "P1 (proposed by the review)",
     "ML / MLR fits: units of the variables",
     "inherited from v1.7.0: with an outcome or indicator on a large, very small or very different scale the optimizer can stop away from the optimum. Estimates, chi-square, CFI / TLI, residual z values and the list of modification indices can be wrong without a warning, in results shown as interpretable (example: one marker item times 700, chi-square 458.52 instead of 21.45)",
     "review of group pre, F1; WS_PRE_NOTES.md, Root cause",
     "OWN-171-14; OWN-171-16",
     "inherited from v1.7.0",
     "V171-02"),
    ("PRE-F2",
     "REVIEW_FINDING",
     "P2",
     "ML / MLR standard errors: absolute step of the numerical Hessian",
     "inherited from v1.7.0: the engine differentiates with one absolute step for every parameter. Standard errors and p values were off by up to 100 % at an SD of 0.001 and by 2 to 9 % at an SD of 20,000 to 50,000, shown as interpretable",
     "review of group pre, F2",
     "OWN-171-14; OWN-171-16",
     "inherited from v1.7.0",
     "V171-02"),
    ("PRE-F3",
     "REVIEW_FINDING",
     "P2",
     "first correction of AUD170-002: limits on the SD",
     "the first correction withheld or flagged by the SD only: too lax for F1, too strict for ordinary data and blind to the mean. Replaced by the unit-free method with a check of every fit",
     "review of group pre, F3",
     "OWN-171-14",
     "introduced and replaced in this round",
     "V171-02"),
    ("PRE-F4",
     "REVIEW_FINDING",
     "P3",
     "path model with a gap in the data",
     "fitted with random instead of fixed predictors, so parameter count, log-likelihood, AIC and BIC followed another convention",
     "review of group pre, F4",
     "OWN-171-15",
     "introduced in this round",
     "V171-01"),
    ("PRE-F5",
     "REVIEW_FINDING",
     "P3",
     "SEM data preflight",
     "a pair of items observed together in very few rows gave a clean page",
     "review of group pre, F5",
     "OWN-171-01",
     "inherited from v1.7.0",
     "V171-01"),
    ("PRE-F6",
     "REVIEW_FINDING",
     "P3",
     "SEM data preflight",
     "a linear dependence between items was not reported when no row was complete",
     "review of group pre, F6",
     "OWN-171-01",
     "inherited from v1.7.0",
     "V171-02"),
    ("PRE-F7",
     "REVIEW_FINDING",
     "P4",
     "SEM data preflight",
     "a full-information group with fewer rows than items gave a clean page",
     "review of group pre, F7",
     "OWN-171-01",
     "inherited from v1.7.0",
     "V171-01"),
    ("NUM-1",
     "COMPARISON_FINDING",
     "P2",
     "WLSMV with several groups: robust CFI, TLI, NNFI and RNI",
     "inherited from v1.7.0: the engine's null-model correction is not correct for more than one group. Scaled indices, robust RMSEA and single-group fits are not affected. Restriction: the four values are withheld with a reason, and stored results show a notice",
     "independent references of v1.7.1; WS_NUM_NOTES.md; review of group num, section 3",
     "OWN-171-10; OWN-171-08; OWN-171-16",
     "inherited from v1.7.0",
     "V171-07"),
    ("NUM-2",
     "COMPARISON_FINDING",
     "P3",
     "WLSMV: optimizer end point",
     "inherited from v1.7.0: the default optimizer stopped early, so estimates under theta missed the tolerance of 1e-5 (test statistics and indices were within it). Now damped Gauss-Newton; the pin first proposed was rejected because it lost cases that converged before",
     "independent references of v1.7.1; WS_NUM_NOTES.md",
     "OWN-171-08",
     "inherited from v1.7.0",
     "V171-09"),
    ("NUM-3",
     "COMPARISON_FINDING",
     "P4",
     "RMSEA confidence limits, ML and MLR",
     "some limits miss the predeclared relative tolerance of 1e-6 (largest difference 3.4e-6) because of the engine's root search. Category OPEN_DEVIATION: not a pass and not a skip; accepted by the owner for v1.7.1",
     "independent references of v1.7.1; WS_NUM_NOTES.md",
     "OWN-171-11",
     "inherited from v1.7.0",
     "V171-08"),
    ("NUM-4",
     "COMPARISON_FINDING",
     "P4",
     "WLSMV invariance record",
     "the record of a step held the scale of the scaled-shifted test but not its shift. No wrong value",
     "WS_NUM_NOTES.md",
     "OWN-171-08",
     "inherited from v1.7.0",
     "V171-09"),
    ("NUM-5",
     "COMPARISON_FINDING",
     "P3",
     "invariance sequence with a step that does not converge",
     "inherited from v1.7.0: one step that does not converge ended the whole analysis as failed. No wrong value was shown. Now the sequence stops at that step and keeps the earlier ones",
     "WS_NUM_NOTES.md",
     "OWN-171-08",
     "inherited from v1.7.0",
     "V171-06"),
    ("NUM-6",
     "COMPARISON_FINDING",
     "P2",
     "ML / MLR models with a limit on a parameter",
     "inherited from v1.7.0 (DEV-170-01): with one group a simple limit such as l2 > 1.2 was silently ignored, and the unrestricted solution was shown as if the limit had been applied. Other inequalities and nonlinear equalities did not converge. Stored results show a notice",
     "WS_NUM_NOTES.md, NUM-6; review of group num, rounds 3 and 4",
     "OWN-171-14; OWN-171-16",
     "inherited from v1.7.0",
     "V171-08"),
    ("NUM-7",
     "COMPARISON_FINDING",
     "P4 (proposed)",
     "limit on a loading, two groups, full-information ML and MLR",
     "5 of 42 estimates miss the predeclared tolerance of 1e-6 (largest difference 2.6e-6). The solutions lie on the limit and are shown as not interpretable. Category OPEN_DEVIATION: not a pass and not a skip; accepted by the owner for v1.7.1",
     "independent references of v1.7.1; WS_NUM_NOTES.md",
     "OWN-171-18",
     "v1.7.1 comparison",
     "V171-08"),
    ("NUM-R3-1",
     "REVIEW_FINDING",
     "P3",
     "solution on an active inequality",
     "inherited from v1.7.0: a WLSMV solution on its limit, together with a nonlinear equality, was shown as interpretable with a standard error. Now never interpretable, also for stored results (R4-1)",
     "review of group num, R3-1 and R4-1",
     "OWN-171-08",
     "inherited from v1.7.0",
     "V171-09"),
    ("NUM-R2-1",
     "REVIEW_FINDING",
     "P2",
     "WLSMV models with explicit constraints (R2-1, R2-2)",
     "the new optimizer refused nonlinear constraints and gave a standard error for a parameter on its limit. Such models keep the previous optimizer, and the result says so",
     "review of group num, R2-1 and R2-2",
     "OWN-171-08",
     "introduced and closed in this round",
     "V171-09"),
    ("NUM-R2-3",
     "REVIEW_FINDING",
     "P3",
     "educational script of multigroup WLSMV fits",
     "the script printed the withheld robust indices without a caution",
     "review of group num, R2-3",
     "OWN-171-10",
     "introduced and closed in this round",
     "V171-07"),
    ("STOP-F1",
     "REVIEW_FINDING",
     "P2",
     "acceptance kit step B1 (A7-P01)",
     "the kit's stand-ins for run_r refused the new options, so the replay step failed and waited for an hour",
     "review of group stop, F1",
     "OWN-171-01",
     "introduced and closed in this round",
     "V171-03"),
    ("STOP-F2",
     "REVIEW_FINDING",
     "P3",
     "Teaching Studio, flexplot check",
     "a cancelled check was taken as \"flexplot is not installed\" and disabled it for the session",
     "review of group stop, F2",
     "OWN-171-01",
     "inherited from v1.7.0",
     "V171-03"),
    ("STOP-F3",
     "REVIEW_FINDING",
     "P3",
     "diagram exports with long names",
     "a structural path ran behind an indicator box and through a residual circle",
     "review of group stop, F3",
     "OWN-171-01",
     "inherited from v1.7.0",
     "V171-04"),
    ("STOP-F4",
     "REVIEW_FINDING",
     "P3",
     "diagram exports, page size",
     "a diagram with six factors and six items each is complete, but on a poster-size page",
     "review of group stop, F4",
     "OWN-171-13",
     "inherited from v1.7.0",
     "V171-04"),
    ("STOP-F5",
     "REVIEW_FINDING",
     "P4",
     "own Cancel buttons",
     "the Cancel of the Validation panel and of the Analysis Builder also stopped queued runs of other pages",
     "review of group stop, F5",
     "OWN-171-01",
     "introduced and closed in this round",
     "V171-03"),
    ("STOP-R2-1",
     "REVIEW_FINDING",
     "P3",
     "diagram exports, crowded models",
     "a line runs through a printed number of another path in 5 of 34 tested drawings (first review: 8). See also STOP-R4-1",
     "review of group stop, R2-1; OWN-171-17_crowded_paths.png",
     "OWN-171-17",
     "inherited from v1.7.0, reduced",
     "V171-04"),
    ("STOP-R3-1",
     "REVIEW_FINDING",
     "P3",
     "Diagram tab, view buttons",
     "at window widths of 1366 to 1536 pixels the buttons Fit view and Reset view were cut off",
     "review of group stop, R3-1",
     "OWN-171-01",
     "introduced in this round",
     "V171-04"),
    ("STOP-ORPHAN",
     "COMPARISON_FINDING",
     "not graded",
     "closing the window while a job runs",
     "a job between two R requests could start a new R process that nobody owned after the window was closed or the R path was changed",
     "WS_STOP_NOTES.md, Stop",
     "OWN-171-01",
     "inherited from v1.7.0",
     "V171-03"),
    ("REC-S1",
     "COMPARISON_FINDING",
     "not graded",
     "model diagram, small models",
     "the first correction of R170G-7-LABELS cut off a model with two factors and three items at ordinary window sizes",
     "kit check X171.diagram.small_control; WS_REC_NOTES.md",
     "OWN-171-01",
     "introduced and closed in this round",
     "V171-04"),
    ("REC-F1",
     "REVIEW_FINDING",
     "P2",
     "qualification tools: known deviations",
     "a known deviation could pass the gates as an ordinary skip, and the Q rounds did not stop on an unexpected REVIEW_REQUIRED stage",
     "review of group rec, F1 and R2-1",
     "OWN-171-11; OWN-171-18",
     "introduced and closed in this round",
     "V171-05"),
    ("REC-F2",
     "REVIEW_FINDING",
     "P3",
     "qualification tools and records (F2 to F7, R2-2 to R2-4)",
     "freeze recipe, mirrored kit control, neutral wording, copies instead of links, guards and names",
     "review of group rec, F2 to F7",
     "OWN-171-01",
     "introduced and closed in this round",
     "V171-05"),
    ("PRE-V1",
     "REVIEW_FINDING",
     "P2",
     "CFI / TLI of path models",
     "with a predictor whose SD is 1,000 or more the baseline chi-square, CFI and TLI were wrong without a message (example: CFI .98555 instead of .98422). Chi-square, estimates and standard errors were right",
     "review of group pre, round 2, v1.7.0 faults",
     "OWN-171-14; OWN-171-16",
     "inherited from v1.7.0",
     "V171-02"),
    ("PRE-V2",
     "REVIEW_FINDING",
     "P3",
     "CFI / TLI, full-information ML, very large means",
     "with every variable shifted by 100,000 SD or more the baseline chi-square and CFI were wrong without a message",
     "review of group pre, round 2, v1.7.0 faults",
     "OWN-171-14",
     "inherited from v1.7.0",
     "V171-02"),
    ("PRE-V3",
     "REVIEW_FINDING",
     "P3",
     "residual z values",
     "off by up to 1.5 when an item had a small SD (0.3 and below); exact from SD 2 to 10",
     "review of group pre, round 2, v1.7.0 faults",
     "OWN-171-14",
     "inherited from v1.7.0",
     "V171-02"),
    ("PRE-V4",
     "REVIEW_FINDING",
     "P3",
     "modification indices",
     "rows were missing from the list with an SD of 1,000; complete at 100",
     "review of group pre, round 2, v1.7.0 faults",
     "OWN-171-14",
     "inherited from v1.7.0",
     "V171-02"),
    ("PRE-R2-1",
     "REVIEW_FINDING",
     "P2",
     "full-information ML path models, predictor far from zero",
     "regression against v1.7.0 inside the accepted range: with a predictor mean of 400 to 1,000 SD the z values could be off by 6.4e-4, or the fit was reported as not interpretable. Listwise fits were exact. v1.7.0 itself was wrong when a factor is regressed on such a predictor: up to 0.04 SE at 200 to 1,000 SD and 0.67 SE at 1,900 SD, called converged",
     "review of group pre, round 2, R2-1",
     "OWN-171-14",
     "introduced in this round",
     "V171-02"),
    ("PRE-R2-2",
     "REVIEW_FINDING",
     "P3",
     "second-order factor models, very different units",
     "some such models did not converge (for example one item times 10,000). Always reported, never a wrong value. v1.7.0 could show a wrong solution as interpretable",
     "review of group pre, round 2, R2-2",
     "OWN-171-14",
     "inherited from v1.7.0, reduced",
     "V171-02"),
    ("PRE-R2-3",
     "REVIEW_FINDING",
     "P4",
     "notice on stored results, SD of 2 to 30",
     "the notice was a false alarm for ordinary scales such as 0 to 10 and 0 to 100",
     "review of group pre, round 2, R2-3",
     "OWN-171-14",
     "introduced in this round",
     "V171-02"),
    ("PRE-R2-4",
     "REVIEW_FINDING",
     "P4",
     "second local maximum",
     "that the check of a fit cannot detect a second local maximum was stated only in the protocol; now also in the result and in the script",
     "review of group pre, round 2, R2-4",
     "OWN-171-14",
     "introduced in this round",
     "V171-02"),
    ("PRE-R2-5",
     "REVIEW_FINDING",
     "P4",
     "SEM data preflight, possible linear dependence",
     "the warning also appeared for two honest items correlated .97",
     "review of group pre, round 2, R2-5",
     "OWN-171-01",
     "introduced in this round",
     "V171-02"),
    ("PRE-R2-6",
     "REVIEW_FINDING",
     "P4",
     "engine warning on variances",
     "a warning of the engine about variances that differ by a factor of 1,000 was still passed on although it no longer matters; now only in the record",
     "review of group pre, round 2, R2-6",
     "OWN-171-14",
     "introduced in this round",
     "V171-02"),
    ("PRE-R3-1",
     "REVIEW_FINDING",
     "P1",
     "robust CFI, TLI and RMSEA with an equality between different units",
     "a fault of this development round, never released: with full-information ML and a linear equality whose coefficients differ by 1e12 or more, the robust CFI, TLI and RMSEA were wrong and shown as interpretable; estimates, standard errors and chi-square were right. Robust CFI at a ratio of 1e12: 0.4679 instead of 0.9865 at 97cd91a0; 4e-7 off in its parent 4056296d (0.9772 at 1e18); v1.7.0 stops with an error at 1e12 and was not run at 1e18; at 1e10 v1.7.0 is right but called \"not identified\"",
     "review of group pre, round 3, R3-1; WS_PRE_NOTES.md, Round 3",
     "OWN-171-14",
     "introduced and closed in this round",
     "V171-07"),
    ("PRE-R3-2",
     "REVIEW_FINDING",
     "P3",
     "factor regressed on a predictor far from zero",
     "a correct result was withheld for a predictor mean of about 1,800 SD and more. Corrected for one group. Not corrected for two groups with equal loadings and equal intercepts: see PRE-R4-1",
     "review of group pre, R3-2 and round 4, section 2",
     "OWN-171-14; OWN-171-19",
     "introduced in this round",
     "V171-02"),
    ("PRE-R3-3",
     "REVIEW_FINDING",
     "P3",
     "tests of the equality corrections",
     "two tests passed without the correction that they were written for. Both are replaced",
     "review of group pre, round 3, R3-3",
     "OWN-171-14",
     "introduced and closed in this round",
     "V171-02"),
    ("PRE-R3-4",
     "REVIEW_FINDING",
     "P4",
     "notes of group pre, comparison with v1.7.0",
     "the row of the second-order grid read like a score of v1.7.0, although 340 of its fits were stopped after 4 seconds. The notes now say that this is no measurement of v1.7.0",
     "review of group pre, round 3, R3-4",
     "OWN-171-14",
     "introduced and closed in this round",
     "V171-02"),
    ("PRE-R3-5",
     "REVIEW_FINDING",
     "P4",
     "constraint that fixes one parameter",
     "a constraint such as l2 == 0.8 gives \"not interpretable: zero or undefined sampling variance\", and the message names neither the reason nor the way out. v1.7.0 does the same. Way out: write the value as a fixed loading, 0.8*a2",
     "review of group pre, R3-5, confirmed in round 4",
     "OWN-171-19",
     "inherited from v1.7.0",
     "V171-08"),
    ("PRE-R4-1",
     "REVIEW_FINDING",
     "P3",
     "factor regressed on a predictor far from zero, equal loadings and equal intercepts",
     "two groups, full-information ML and MLR: a correct result is withheld as \"nearly singular\" when the mean of the predictor is about 1,300 SD or more from zero. Never a wrong value. Way out: center the predictor; the message says so",
     "review of group pre, round 4, R4-1",
     "OWN-171-19",
     "v1.7.1",
     "V171-02"),
    ("PRE-R4-2",
     "REVIEW_FINDING",
     "P3",
     "nested comparison of models with very different units",
     "the comparison (for example scalar against metric) is refused when the SDs of the variables differ by a factor of roughly 1e5 to 1e6, because the engine cannot run its nesting check. Never a wrong value. In v1.7.0 the same comparison showed a wrong value with factors of 30 and 1/30 (10.2308 instead of 9.759989, p .0367 instead of .0447) and gave no result at 1,000. The text no longer says that the models are not nested (sem.nested.nesting_unverified); the cause is open. Way out: bring the variables to similar units and fit both models again",
     "review of group pre, round 4, R4-2 (section 6)",
     "OWN-171-19",
     "cause inherited from the engine",
     "V171-06"),
    ("PRE-R4-3",
     "REVIEW_FINDING",
     "P3",
     "limit on a parameter together with a linear equality, mixed units",
     "two groups, full-information ML: when the coefficients of the equality differ by 1e6 the result is accepted 3e-4 standard errors from the maximum (chi-square 30.71207 instead of 30.71239), inside the check of 0.001 but outside the accuracy of 1e-6. At 1e12 it is reported as not at the maximum, at 1e18 as not converged. Way out: bring the variables to similar units",
     "review of group pre, round 4, R4-3",
     "OWN-171-19",
     "v1.7.1",
     "V171-08"),
    ("NUM-R2-4",
     "REVIEW_FINDING",
     "P4",
     "other optimizer not stated",
     "the result did not say that an iteration limit or a constraint changes the optimizer",
     "review of group num, R2-4",
     "OWN-171-08",
     "introduced in this round",
     "V171-09"),
    ("NUM-R2-5",
     "REVIEW_FINDING",
     "P4",
     "WLSMV without a finite solution",
     "the reason shown was \"not identified\", which was not the cause",
     "review of group num, R2-5",
     "OWN-171-08",
     "introduced in this round",
     "V171-09"),
    ("NUM-R3-2",
     "REVIEW_FINDING",
     "P4",
     "test of the educational script",
     "the test would not have noticed a return of the withheld indices",
     "review of group num, R3-2",
     "OWN-171-10",
     "introduced in this round",
     "V171-07"),
    ("NUM-R3-3",
     "REVIEW_FINDING",
     "P4",
     "stopped invariance sequence",
     "a second message named a step behind the stop",
     "review of group num, R3-3",
     "OWN-171-08",
     "introduced in this round",
     "V171-06"),
    ("NUM-R4-1",
     "REVIEW_FINDING",
     "P3",
     "stored WLSMV results on an active inequality",
     "a result stored by v1.7.0 as interpretable was still read that way. Now not interpretable, with a notice; tested on a project that v1.7.0 wrote",
     "review of group num, R4-1",
     "OWN-171-14",
     "inherited from v1.7.0",
     "V171-09"),
    ("NUM-R4-2",
     "REVIEW_FINDING",
     "P4",
     "damaged stored records",
     "an incomplete record could stop the check of stored results. Now a neutral notice; the cause goes to the log only",
     "review of group num, R4-2; review of group rec, R3-4",
     "OWN-171-14",
     "introduced in this round",
     "V171-09"),
    ("NUM-R4-3",
     "REVIEW_FINDING",
     "P4",
     "constrained ML / MLR models: references",
     "the references covered complete data and one group only. 25 further cases with MLR, full information and two groups; NUM-7 was found by them",
     "review of group num, R4-3",
     "OWN-171-18",
     "introduced in this round",
     "V171-08"),
    ("NUM-R4-4",
     "REVIEW_FINDING",
     "P4",
     "impact statement of NUM-6",
     "the statement \"silently ignored\" holds for one group; the probed case with two groups did not converge",
     "review of group num, R4-4",
     "OWN-171-16",
     "introduced in this round",
     "V171-08"),
    ("STOP-F6",
     "REVIEW_FINDING",
     "P4",
     "diagram label measurements",
     "label heights were measured with one font only, not with the Windows interface font",
     "review of group stop, F6",
     "OWN-171-01",
     "introduced in this round",
     "V171-04"),
    ("STOP-R2-2",
     "REVIEW_FINDING",
     "P4",
     "Cancel of the Validation panel",
     "without a run of its own it would cancel every run (not reachable from the interface)",
     "review of group stop, R2-2",
     "OWN-171-01",
     "introduced in this round",
     "V171-03"),
    ("STOP-R4-1",
     "REVIEW_FINDING",
     "P4",
     "description of OWN-171-17",
     "an arc between two residuals also crosses the residual values of its own two ends; the count of 5 of 34 drawings leaves this out",
     "review of group stop, round 4, R4-1",
     "OWN-171-17",
     "introduced in this round",
     "V171-04"),
    ("REC-R2-1",
     "REVIEW_FINDING",
     "P3",
     "qualification tools: expected failures raised at run time",
     "an expected failure raised in a test body and declared as an ordinary skip was accepted as a skip",
     "review of group rec, R2-1",
     "OWN-171-11; OWN-171-18",
     "introduced in this round",
     "V171-05"),
    ("REC-R2-4",
     "REVIEW_FINDING",
     "P4",
     "qualification tools, details",
     "skipped test ids in the review gate, exact red control of Stop, text of the kit README",
     "review of group rec, R2-4",
     "OWN-171-01",
     "introduced in this round",
     "V171-05"),
    ("REC-R3",
     "REVIEW_FINDING",
     "P2 (record)",
     "records of the integration (R3-1 to R3-4)",
     "findings of the second review of group pre and several P4 findings were missing from the register, and the public text claimed more than was shown about units",
     "review of group rec, round 3",
     "OWN-171-01",
     "introduced in this round",
     "V171-05"),
    ("CR-1",
     "REVIEW_FINDING",
     "P3 (proposed)",
     "chi-square with equal regressions and group means of a predictor far apart",
     "two groups, a factor regressed on a predictor, regressions equal across groups: the chi-square is slightly too high and shown as interpretable when the group means of the predictor are about 900 to 1,900 SD apart. Largest measured error 5.0e-4 (3.5e-5 relative; tolerance 1e-6), with full-information ML; 2.2e-5 (1.6e-6) listwise; the scaled MLR statistic moves by the same relative amount. Estimates, standard errors and the log-likelihood of the model are right. Right within the tolerance at 600 SD apart, with close group means, and in path models without a factor. Cause not established",
     "completion review, CR-1 (reference: the equivalent model with the predictor at zero, plain lavaan and an independent SciPy calculation)",
     "OWN-171-21",
     "found by the completion review",
     "V171-02"),
    ("CR-P4",
     "REVIEW_FINDING",
     "P4",
     "records and wording (CR-2 to CR-6)",
     "packed README, network-monitor row, the word skips, exceptions of the evidence sanitizer, input at the computer during the first Q2",
     "completion review, CR-2 to CR-6",
     "OWN-171-20",
     "found by the completion review",
     "-"),          # tests written after the build: in no tracker row, because the suite of record cannot hold them
    ("V171-06", "VERIFICATION_GAP", "coverage", "multigroup FIML invariance", "independent comparison missing in v1.7.0 (same-engine replay only)",
     f"{RV}, item 3", "OWN-171-01; OWN-171-08", RV, "V171-06"),
    ("V171-07", "VERIFICATION_GAP", "coverage", "robust fit indices", "independent comparison missing in v1.7.0", f"{RV}, item 3",
     "OWN-171-01; OWN-171-08", RV, "V171-07"),
    ("V171-08", "VERIFICATION_GAP", "coverage", "MLR scaled test with FIML", "independent comparison missing in v1.7.0", f"{RV}, item 3",
     "OWN-171-01; OWN-171-08", RV, "V171-08"),
    ("V171-09", "VERIFICATION_GAP", "coverage", "ordinal threshold comparisons", "independent comparison missing in v1.7.0", f"{RV}, item 3",
     "OWN-171-01; OWN-171-08", RV, "V171-09"),
    ("V171-10", "VERIFICATION_GAP", "coverage", "strict ordinal invariance, theta parameterization", "untested in v1.7.0", f"{RV}, item 3",
     "OWN-171-01; OWN-171-08", RV, "V171-10"),
]
SUPERSEDED = {"R170E-P3-5", "R170G-7-LABELS", "R164-05"}

# tracker row -> (family, scope, gate, implementation paths, fixed test nodes beyond the outcomes file)
TR = {
    "V171-01": ("V171-AUD", "AUD170-001: coverage per group and item; unconstrained and constrained models; fit, diagnostics, narrative, exports and "
                            "replay; one, many and no observed values; overlap control", "G1", "src/statexplore/analysis/sem/preflight.py",
                ["tests/test_v171_kit_cases.py::test_KIT171_X171_case_passes_on_this_tree"]),
    "V171-02": ("V171-AUD", "AUD170-002: extreme finite magnitudes and genuine singularity, recovery", "G1", "src/statexplore/analysis/sem/preflight.py",
                ["tests/test_v171_kit_cases.py::test_KIT171_X171_case_passes_on_this_tree"]),
    "V171-03": ("V171-GUI", "R170E-P3-5: Stop in preparation, active fit and delivery; previous result kept; later fits", "G2", "src/statexplore/gui",
                ["tests/test_v171_kit_cases.py::test_KIT171_X171_case_passes_on_this_tree"]),
    "V171-04": ("V171-GUI", "R170G-7-LABELS: 6 x 6 navigation and unclipped exports, resize, zoom, reset, small control", "G2",
                "src/statexplore/viz/sem_diagram.py", ["tests/test_v171_kit_cases.py::test_KIT171_X171_case_passes_on_this_tree"]),
    "V171-05": ("V171-REC", "R164-05: runner history, classification of the 14 checks and behaviour of the old code", "G3", "tools/fq171/r164_05_matrix.py", []),
    "V171-06": ("V171-NUM", "multigroup FIML invariance vs an independent reference", "G1", "src/statexplore/analysis/sem/invariance.py", []),
    "V171-07": ("V171-NUM", "robust fit indices vs an independent reference", "G1", "src/statexplore/analysis/sem/fit_blocks.py", []),
    "V171-08": ("V171-NUM", "MLR scaled test with FIML vs an independent reference", "G1", "src/statexplore/analysis/sem/estimators.py", []),
    "V171-09": ("V171-NUM", "ordinal threshold comparisons vs an independent reference", "G1", "src/statexplore/analysis/sem/invariance.py", []),
    "V171-10": ("V171-NUM", "strict ordinal invariance under theta", "G1", "src/statexplore/analysis/sem/invariance.py", []),
    "V171-11": ("V171-REC", "Q1 and Q2 original-to-public ledger and post-build tooling of v1.7.0 (private ledger; tool committed)", "G3",
                "tools/provenance171/q_ledger.py", ["tests/test_v171_rec_ledger.py::test_V171_11_*"]),
    "V171-12": ("V171-REC", "AUD163-001 and AUD163-002 regressions rerun", "G1", "src/statexplore/core/structure.py",
                ["tests/test_v164_aud163.py::test_AUD163_001_*", "tests/test_v164_aud163.py::test_AUD163_002_*"]),
}


def _nodes(nodes, where) -> list[str]:
    bad = [p for p in (G.node_problem(x) for x in nodes) if p]
    if bad:
        raise SystemExit(f"{where}: {bad}")
    return nodes


def decisions() -> list[list[str]]:
    rows = G._raw(V170 / "decision_register_v1.7.0.csv")
    carried = {r[0] for r in rows[1:]}
    out = [rows[0] + ["v171_note"]]
    text = (HERE / "DECISIONS_v1.7.1.md").read_text(encoding="utf-8")
    kinds = {"OWN": ("OWNER_DECISION", "DECIDED"), "INT": ("INTEGRATOR_DECISION", "PROPOSED_PENDING_OWNER_RATIFICATION"),
             "PER": ("OWNER_QUESTION", "OPEN_PENDING_OWNER")}
    asked = text.split("\n## Proposed to the owner", 1)[1].split("\n## ", 1)[0]     # only a row outside this section is an owner decision
    later = set(re.findall(r"^\| (OWN-171-\d{2}) \|", text.split("\n## Owner decisions of 27 December 2026", 1)[1].split("\n## ", 1)[0], re.M))
    for did, body in re.findall(r"^\| (OWN-171-\d{2}|INT-171-\d{2}|PERF171-C\d) \| (.*) \|$", text, re.M):
        if did in carried or did in {r[0] for r in out}:
            raise SystemExit(f"{did}: a v1.7.1 row may not reuse a decision id")
        kind, status = ("OWNER_DECISION_REQUESTED", "PROPOSED / PENDING_OWNER") if f"| {did} |" in asked else kinds[did[:3]]
        out.append([did, "2026-12-27" if did in later else DATE, kind, body.strip(), status, "docs/v1.7.1/DECISIONS_v1.7.1.md", VERSION, PENDING, "-", "-", "NEW_V171"])
    notes = {"OWN-170-09": "; applied to the v1.7.0 build only (OWN-171-03)", "OWN-170-10": "; continues (OWN-171-05)"}
    for r in rows[1:]:
        # the v1.7.0 generator wrote its own 29 rows without the v163_note cell (9 of 10 cells); the published file is not
        # rewritten: here the missing cell is filled with "-" so that every row has the header's length
        fill = "" if len(r) == len(rows[0]) else "; empty v163_note cell filled"
        r = r if not fill else r[:-1] + ["-", r[-1]]
        still = "; still open, not ratified (OWN-171-02)" if "PENDING_OWNER" in r[4] else ""
        out.append(r + ["carried from v1.7.0 unchanged" + notes.get(r[0], "") + still + fill])
    return out


def accepted_ids() -> set[str]:
    """The decisions in which the owner accepted a deviation, a limit or a restriction."""
    return {r[0] for r in decisions()[1:] if r[4] == "DECIDED" and re.search(r"Accepted by the owner on \d{4}-\d{2}-\d{2} for v1\.7\.1:", r[3])}


def defects(out_data=None) -> list[list[str]]:
    accepted = accepted_ids()
    o = (out_data or OUT)["defects"]
    if set(o) != {d[0] for d in DEFECTS}:
        raise SystemExit(f"outcomes_v171.json defects differ from the register rows: {sorted(set(o) ^ {d[0] for d in DEFECTS})}")
    rows = G._raw(V170 / "defect_register_v1.7.0.csv")
    out = [rows[0] + ["v171_note"]]
    for r in rows[1:]:
        out.append(r + ["carried from v1.7.0 unchanged" + ("; SUPERSEDED_BY_V171_ROW" if r[0] in SUPERSEDED else "")])
    for did, kind, sev, area, summary, ev, dec, origin, _t in DEFECTS:
        x = o[did]
        if x["status"] not in STATUSES | ACCEPTED:
            raise SystemExit(f"{did}: status {x['status']!r}")
        if x["status"] in ACCEPTED and not accepted & set(dec.split("; ")):
            raise SystemExit(f"{did}: {x['status']} without a decision in which the owner accepted it ({dec})")
        if x["status"] in ("CORRECTED", "CORRECTED_PENDING_REVIEW", "PARTLY_CORRECTED", "VERIFIED") and (
                "-" in (x["fix_commit"], x["evidence"], x["reviewer"]) or (x["tests"] == ["-"] and not x.get("text_only"))):
            raise SystemExit(f"{did}: {x['status']} needs a fix commit, tests, evidence and a reviewer entry")
        if x["status"] == "RESTRICTION_PROPOSED" and x["evidence"] == "-":
            raise SystemExit(f"{did}: a proposed restriction names its written proposal as evidence")
        _nodes(x["tests"], did)
        out.append([did, kind, sev, area, summary, ev + ("" if x["evidence"] == "-" else "; outcome: " + x["evidence"]), dec, x["status"], origin,
                    PENDING, "v1.7.1", x["fix_commit"], "; ".join(x["tests"]), "-", "NEW_V171; reviewer: " + x["reviewer"]])
    return out


def traceability() -> list[list[str]]:
    rows = G._raw(V170 / "requirements_traceability_v1.7.0.csv")
    head = rows[0]
    out = [head + ["v171_change", "v171_implementation", "v171_tracker_row"]]
    out += [r + ["UNCHANGED (v1.7.0 row)", "-", "-"] for r in rows[1:]]
    ids = {r[0] for r in rows[1:]}
    for tid, (fam, scope, gate, impl, fixed) in TR.items():
        if tid in ids or not (ROOT / impl).exists():
            raise SystemExit(f"{tid}: duplicate route id or missing implementation path {impl}")
        d = [x[0] for x in DEFECTS if x[8] == tid]
        nodes = _nodes(fixed + [t for k in d for t in OUT["defects"][k]["tests"] if t != "-"], tid) or ["-"]
        row = dict.fromkeys(head, "-") | {"route_id": tid, "family_id": fam, "scope": scope, "planned_disposition": "IMPLEMENT",
                                         "refusal_or_flag_id": "; ".join(OUT["new_refusal_ids"]) if tid in ("V171-01", "V171-02") else "",
                                         "workstream": "v1.7.1 " + fam, "test_node_ids": "; ".join(nodes), "gate": gate, "qualification_pending": PENDING}
        out.append([row[c] for c in head] + ["NEW_V171", impl, tid])
    return out


def tracker(out_data=None) -> list[list[str]]:
    rows = G._raw(HERE / "closure_tracker_owner_template.csv")
    if rows[0] != TRACKER_FIELDS:
        raise SystemExit("the owner's tracker template changed")
    t = (out_data or OUT)["tracker"]
    unknown = set(t) - {r[0] for r in rows[1:]}
    if unknown:
        raise SystemExit(f"unknown tracker rows {sorted(unknown)}")
    out = [rows[0]]
    keys = {"build": 2, "test_ids": 3, "before": 4, "after": 5, "evidence": 6, "reviewer": 7, "disposition": 8}
    for r in rows[1:]:
        r = list(r)
        for k, v in t.get(r[0], {}).items():
            r[keys[k]] = v
        d = r[8]
        if d not in DISPOSITIONS or (r[0] == "V171-16") != (d == "OWNER_DEFERRED"):
            raise SystemExit(f"{r[0]}: disposition {d!r}")
        if d not in ("PENDING", "OWNER_DEFERRED") and not all(r[i] for i in (2, 3, 5, 6, 7)):
            raise SystemExit(f"{r[0]}: {d} needs Build, Test IDs, After, Evidence and digest, Reviewer")
        out.append(r)
    return out


def gates(out_data=None) -> list[list[str]]:
    """Gate_Register (layout of v1.6.3, needed by tools/trace161; v1.7.0 had none): what was run on the frozen build. It never says PASS: the
    verdict is the reviewer's and the owner's."""
    o = out_data or OUT
    out = [["gate", "scope", "candidate_commit", "artifact_sha256", "evidence", "raw_status", "reviewer_disposition", "qualification_pending"]]
    for g, x in o["gates"].items():
        s = x["raw_status"]
        if s not in ("EVIDENCE_RECORDED", "PENDING_OWNER", "NOT_RUN", "SCOPE_ONLY") or (g == "G4" and s != "PENDING_OWNER") or \
                (s == "EVIDENCE_RECORDED" and (not o["frozen"] or "sha256" not in x["evidence"])):
            raise SystemExit(f"{g}: {s} needs a frozen build and evidence with its digest; G4 stays PENDING_OWNER")
        who = {"PENDING_OWNER": "PENDING_OWNER: not yet done, never reported as a pass", "SCOPE_ONLY": "no gate: a scope statement"}
        out.append([g, x["scope"], "-" if s == "SCOPE_ONLY" else o["frozen"] or "PENDING", "-", x["evidence"], s,
                    who.get(s, "PENDING_REVIEW (completion review)"), "PENDING_OWNER:G4" if g == "G4" else "-" if s == "SCOPE_ONLY" else f"PENDING:{g}"])
    return out


FILES = {f"decision_register_v{VERSION}.csv": lambda: G.q(decisions()), f"defect_register_v{VERSION}.csv": lambda: G.q(defects()),
         f"requirements_traceability_v{VERSION}.csv": lambda: G.q(traceability()), f"closure_tracker_v{VERSION}.csv": lambda: G.q(tracker()),
         f"Gate_Register_v{VERSION}.csv": lambda: G.q(gates())}


def main(argv: list[str]) -> int:
    built = {name: fn() for name, fn in FILES.items()}
    if "--check" in argv:
        bad = [k for k, t in built.items() if not (HERE / k).is_file() or (HERE / k).read_bytes() != t.encode("utf-8")]
        print("registers up to date" if not bad else "differ: " + ", ".join(bad))
        return 1 if bad else 0
    for k, t in built.items():
        (HERE / k).write_bytes(t.encode("utf-8"))
        print(f"wrote {k}: {t.count(chr(10)) - 1} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
