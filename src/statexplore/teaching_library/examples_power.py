"""v1.6.0 workstream H: worked examples for power planning (registered into teaching_library.examples).

ex.SP01 (lesson method.P01): the planning ICC from a pilot - random-intercept model of ds.pilot_wards through the
Analysis Builder spec "mixed_structured" (REML). ex.SP04 (lesson method.P04): the planning alpha from a pilot -
Cronbach's alpha of ds.pilot_scale (registry key "alpha").

Expected values: tests/fixtures/v160/PF127_power_teaching/examples_reference.R (independent native R: the balanced
one-way ANOVA (REML) closed forms for the ward and residual variances and the grand mean; the alpha formula
k / (k - 1) (1 - sum var_i / var_total)) -> examples_expected.json there, appended to data/examples_expected.json.
"""
from __future__ import annotations

FX, VC = "Fixed effects", "Random effects (variance components)"
CHECKS: dict[str, list[tuple]] = {
    "ex.SP01": [(FX, 0, "estimate", "intercept"), (VC, 0, "variance_or_cov", "var_ward"),
                (VC, 1, "variance_or_cov", "sigma2")],
    "ex.SP04": [("Reliability", 0, "raw_alpha", "alpha")],
}
TOLERANCE = {"ex.SP01": (1e-4, "lme4 stops at its optimiser tolerance; the reference is the exact REML solution of the "
                                "balanced one-way design (ANOVA estimators, interior), so values agree to the PAR tier "
                                "(CONTRACTS.md 0.1, relative 1e-4)")}


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    add("ex.SP01", "method.P01", "Pilot ICC for planning a cluster-randomized trial", "ds.pilot_wards", "registry",
        "mixed_structured", v(outcome="mobility"),
        {"formula": "1 + (1 | ward)", "crossed": "", "family": "gaussian", "link": "", "method": "REML",
         "inference": "satterthwaite", "approximation": "laplace", "nagq": 15},
        steps("Open ds.pilot_wards as a sandbox project.",
              "Analysis Builder > Structured mixed model: outcome mobility; model terms 1 + (1 | ward); REML.",
              "Fit; read the ward variance and the residual variance: ICC = var_ward / (var_ward + residual).",
              "Use the pilot ICC as ONE planning value: simulate the planned trial (Simulation Power workspace) over "
              "a range of ICC values, because a 12-ward pilot estimates the ICC imprecisely."),
        "How much of the variation in mobility lies between wards in the pilot, as the planning input for the "
        "refitted power simulation of a ward-randomized trial. The pilot does not estimate a treatment effect and its "
        "ICC is not the true ICC.")
    add("ex.SP04", "method.P04", "Pilot alpha for planning a precise reliability study", "ds.pilot_scale", "registry",
        "alpha", v(items=[f"item{i}" for i in range(1, 7)]), {},
        steps("Open ds.pilot_scale as a sandbox project.", "Analysis Builder > Psychometrics > Cronbach's alpha; items "
              "item1..item6.", "Run; read raw alpha.",
              "Research Design > Simulation Power > reliability planning: the n for a Feldt interval of the planned "
              "width at that alpha (and at a lower, conservative value)."),
        "Cronbach's alpha of the pilot items as the planning value for the main study's sample size; the pilot alpha "
        "has its own uncertainty and is not the scale's reliability in the target population.")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)
