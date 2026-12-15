"""v1.6.0 known estimator properties (owner decision OWN-160-18, 2026-12-15): four predeclared calibration checks that
missed their band because of a known finite-sample property of the ESTIMATOR (not an implementation defect). The routes
ship; each property is disclosed - with the same text - in the result notes of the affected route, in its lesson, and in
docs/v1.6.0/KNOWN_ESTIMATOR_PROPERTIES.md (raw evidence paths). No tolerance was changed.

Single authority: the disclosure texts live here; result builders append `note(pid)`, the lessons carry the same text
(tests/test_v160_ifix_round3.py checks both, and that the document lists every id).
"""
from __future__ import annotations

from typing import Any

LEAD = "Known estimator property (P4, OWN-160-18)"

PROPERTIES: dict[str, dict[str, Any]] = {
    "P4-R08-ALPHA-BIAS": {
        "route": "R08 (rel_alpha point estimate)", "lessons": ("method.R01",),
        "text": "sample alpha slightly underestimates population alpha in small samples (Feldt 1965: E[alpha-hat] = "
                "1 - (1 - alpha)(n - 1)/(n - 3)); in the v1.6.0 calibration (population alpha 0.813) the mean bias "
                "was -0.004 at n = 100 and -0.002 at n = 300, as that formula predicts, and the bootstrap and Feldt "
                "intervals covered at the nominal 95 %."},
    "P4-PF112-C2-PHI": {
        "route": "F02 / F07 (fa_efa oblique factor correlations)", "lessons": ("method.F07",),
        "text": "rotated factor correlations (Phi) are slightly attenuated in finite samples: in the v1.6.0 "
                "calibration (ML extraction, oblique quartimin rotation, n = 500) the mean factor correlations were "
                "0.006 to 0.011 below the population values, and the attenuation shrank at n = 2000; Phi is reported "
                "without an interval."},
    "P4-P02-GEE-NULL": {
        "route": "P02 (simulation power, GEE analysis)", "lessons": ("method.P01",),
        "text": "the GEE robust (sandwich) Wald test is anti-conservative with few clusters: in the v1.6.0 "
                "calibration (binary outcome, 50 clusters, R = 1000) its Type I error was 0.071 at the nominal 0.05 "
                "(3.05 MCSE above), so the simulated power of a GEE analysis includes this excess rejection rate."},
    "P4-I03-RANDOM-SLOPE": {
        "route": "I03 / I04 (two-level imputation + pooled LMM with a random slope)", "lessons": ("mi.MI18",),
        "text": "with a random slope in the two-level imputation (2l.lmer) and in the analysis model, the v1.6.0 "
                "calibration (40 clusters of 8, R = 500) gave 95 % interval coverage 0.919 for the level-2 "
                "covariate's coefficient (band lower limit 0.920) with negligible bias, so pooled intervals of such "
                "models may slightly undercover."},
}


def note(pid: str) -> str:
    """The disclosure sentence of one property (result notes and lessons use exactly this text)."""
    return f"{LEAD}: {PROPERTIES[pid]['text']}"


def append_table_note(result: Any, table_prefix: str, pid: str) -> Any:
    """Append the disclosure to the notes of the result's table whose name starts with `table_prefix` (no table: the
    result is unchanged). Returns the result (AnalysisSpec.finalize hook)."""
    txt = note(pid)
    for t in getattr(result, "tables", None) or []:
        if t.name.startswith(table_prefix) and txt not in (t.notes or ""):
            t.notes = ((t.notes or "").rstrip() + " " + txt).strip()
            break
    return result
