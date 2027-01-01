"""v1.9.0: worked examples of the time-to-event analyses (S01-S03) on ds.restraint_admissions.

EXPECTED holds literals of tests/fixtures/v190/survival/expected.json (make_reference.py: numpy and scipy from the
definitions, without R and without StatExplore). tests/test_v190_survival_teaching.py checks that they are equal."""
from __future__ import annotations

DS = "ds.restraint_admissions"
CODES = {"event": "Restraint", "censored": "Still observed", "competing": "Discharge"}

EXPECTED: dict[str, dict[str, float]] = {
    "ex.S01": {"median_elective": 23, "median_emergency": 10, "median_emergency_low": 8, "median_emergency_high": 14,
               "s30_elective": 0.39748252781965415, "s30_emergency": 0.08482042651435306, "chi2": 9.887775530411158,
               "p": 0.0016638037966658983},
    "ex.S02": {"cif_elective": 0.39578754973111574, "cif_elective_low": 0.29024806370713424,
               "cif_elective_high": 0.49932713530457473, "cif_emergency": 0.6825305271966144,
               "cif_emergency_low": 0.5737206912347952, "cif_emergency_high": 0.7690765519034927,
               "one_minus_km_emergency": 0.9151795734856469},
    "ex.S03": {"b": 0.7854086493102218, "se": 0.22129025835435648, "p": 0.00038636856898854606,
               "hr": 2.193303049401896, "hr_low": 1.4214645492231333, "hr_high": 3.384240760098281,
               "hr_age": 1.0169707839201767, "ph_p": 0.01711674979829955},
}
CHECKS: dict[str, list[tuple]] = {
    "ex.S01": [("Survival summary", ("group", "Elective"), "median", "median_elective"),
               ("Survival summary", ("group", "Emergency"), "median", "median_emergency"),
               ("Survival summary", ("group", "Emergency"), "median_ci_low", "median_emergency_low"),
               ("Survival summary", ("group", "Emergency"), "median_ci_high", "median_emergency_high"),
               ("Survival summary", ("group", "Elective"), "survival_at_last_time", "s30_elective"),
               ("Survival summary", ("group", "Emergency"), "survival_at_last_time", "s30_emergency"),
               ("Log-rank test", 0, "chi2", "chi2", "stat"), ("Log-rank test", 0, "p", "p", "p")],
    "ex.S02": [("Cumulative incidence summary", 0, "cumulative_incidence", "cif_elective"),
               ("Cumulative incidence summary", 0, "ci_low", "cif_elective_low"),
               ("Cumulative incidence summary", 0, "ci_high", "cif_elective_high"),
               ("Cumulative incidence summary", 2, "cumulative_incidence", "cif_emergency"),
               ("Cumulative incidence summary", 2, "ci_low", "cif_emergency_low"),
               ("Cumulative incidence summary", 2, "ci_high", "cif_emergency_high"),
               ("Cumulative incidence summary", 2, "one_minus_km", "one_minus_km_emergency")],
    "ex.S03": [("Coefficients", 0, "B", "b"), ("Coefficients", 0, "se", "se", "se"), ("Coefficients", 0, "p", "p", "p"),
               ("Coefficients", 0, "hazard_ratio", "hr", "ratio"), ("Coefficients", 0, "hr_ci_low", "hr_low", "ratio"),
               ("Coefficients", 0, "hr_ci_high", "hr_high", "ratio"), ("Coefficients", 1, "hazard_ratio", "hr_age", "ratio"),
               ("Proportional hazards", 0, "p", "ph_p", "p")],
}
TOLERANCE = {"ex.S03": (1e-6, "iterative fit: coxph and the independent Newton solution stop at their own limits")}


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    add("ex.S01", "method.S01", "Restraint-free time by kind of admission, with the log-rank test", DS, "registry", "surv_km",
        v(time="day", status="ending", group="admission", id="id"), {**CODES, "net_confirmed": True},
        steps("Analysis Builder > Time to event > Survival curves and log-rank test.",
              "Time: day; how the observation ended: ending; groups: admission; person or admission: id.",
              "Event: Restraint; censored: Still observed; competing event: Discharge. The program stops, because discharge "
              "prevents a first restraint on the ward.",
              "Confirm the net risk for this exercise, run, and then compare the result with the example ex.S02."),
        "The curves show an imagined ward from which nobody is discharged. The median restraint-free time is shorter after "
        "emergency admission. The observed risk needs the cumulative incidence.")
    add("ex.S02", "method.S02", "Observed risk of restraint when discharge can come first", DS, "registry", "surv_cif",
        v(time="day", status="ending", group="admission", id="id"), dict(CODES),
        steps("Analysis Builder > Time to event > Cumulative incidence with a competing event.",
              "Same variables and codes as in ex.S01.",
              "Run. Read the cumulative incidence at the last time, then the column one_minus_km next to it."),
        "The probability of a restraint within 30 days while discharge can come first. The value from 1 minus Kaplan-Meier is "
        "larger in both groups, because it treats discharged people as if they could still be restrained on the ward.")
    add("ex.S03", "method.S03", "Hazard ratio of emergency admission, adjusted for age and unit", DS, "registry", "surv_cox",
        v(time="day", status="ending", predictors=["admission", "age", "unit"], id="id"), dict(CODES),
        steps("Analysis Builder > Time to event > Cox regression (hazard ratios).",
              "Predictors: admission, age, unit. Codes as in ex.S01. Ties: Efron.",
              "Run. Read the hazard ratio with its interval, then the table and plot for proportional hazards."),
        "Cause-specific hazard ratio of a first restraint. The check of proportional hazards gives a small p value for "
        "admission, so one constant ratio may not describe the whole stay. The data were generated with a constant ratio: "
        "such a check can give a small p value by chance.")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)
