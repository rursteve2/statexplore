"""v1.6.0 workstream F: worked examples of the longitudinal routes (L06 within-between, L07 piecewise growth, L08
residual covariance), registered into teaching_library.examples.

- ex.W06 uses the structured mixed-model workspace route (surface "mixed": options are MixedSpec fields with the
  StructuredModel - including its within-between declaration - in ``structured``). Its decomposition variables are D04
  derived variables, so the example first derives them in the NEW synthetic dataset (``DERIVE``: source, group,
  eligible rows = all rows with a value, person-weighted) exactly as the Longitudinal Growth & Covariance workspace does
  after the user's confirmation, then runs analysis.mixed.run (``run``; examples.run_example dispatches here).
- ex.W07 / ex.W08 use the Analysis Builder spec "mixed_longitudinal" (surface "registry").

Expected values: tests/fixtures/v160/PF127_long_teaching/examples_reference.R (independent native R with a tighter
optimum -> examples_expected.json there, keyed ex.L06-ex.L08 = ex.W06-ex.W08), appended to the package file
data/examples_expected.json."""
from __future__ import annotations

from typing import Any

WB_DECL = {"x": "speed", "within": "speed_within_typist", "between": "speed_mean_typist", "group": "typist",
           "param": "wb"}
DERIVE = {"ex.W06": {"x": "speed", "group": "typist", "weight": "person"}}

WB, FX, VC, FIT = "Within-between and contextual effects", "Fixed effects", "Random effects (variance components)", \
    "Model fit"
SL, CU, RC = "Growth: slopes and derivatives", "Growth: fixed curve at declared times", "Residual covariance structure"
CHECKS: dict[str, list[tuple]] = {
    "ex.W06": [(WB, ("contrast_id", "wb1.within"), "estimate", "within"),
               (WB, ("contrast_id", "wb1.between"), "estimate", "between"),
               (WB, ("contrast_id", "wb1.contextual"), "estimate", "contextual"),
               (WB, ("contrast_id", "wb1.contextual"), "se", "se_contextual", "se"),
               (WB, ("contrast_id", "wb1.contextual"), "df", "df_contextual", "df"),
               (FX, ("column_id", "col:experience"), "estimate", "b_experience"),
               (VC, 0, "variance_or_cov", "var_typist"), (VC, 1, "variance_or_cov", "sigma2"),
               (FIT, 0, "logLik", "loglik_reml")],
    "ex.W07": [(SL, ("contrast_id", "slope.p1.s1"), "estimate", "slope_before"),
               (SL, ("contrast_id", "slope.p1.s2"), "estimate", "slope_after"),
               (SL, ("contrast_id", "knot.p1.k1"), "estimate", "change_at_knot"),
               (SL, ("contrast_id", "knot.p1.k1"), "se", "se_change", "se"),
               (SL, ("contrast_id", "knot.p1.k1"), "df", "df_change", "df"),
               (CU, ("contrast_id", "curve.p1.t12.0"), "estimate", "mean_week12"),
               (CU, ("contrast_id", "curve.p1.t12.0"), "se", "se_week12", "se"),
               (FIT, 0, "logLik", "loglik_reml")],
    "ex.W08": [(FX, ("column_id", "col:gl@0.0(month)"), "estimate", "b_month"),
               (FX, ("column_id", "col:arm[Treatment]*gl@0.0(month)"), "estimate", "b_month_treatment"),
               (FX, ("column_id", "col:arm[Treatment]*gl@0.0(month)"), "se", "se_month_treatment", "se"),
               (FX, ("column_id", "col:arm[Treatment]*gl@0.0(month)"), "df", "df_month_treatment", "df"),
               (RC, 0, "estimate", "sigma2"), (RC, 1, "estimate", "rho"), (FIT, 0, "logLik", "loglik_reml")],
}
_WHY = ("the app fits with the packages' optimizers at their (or the recorded) stopping tolerances; the reference drives "
        "the same likelihood to a tighter optimum (lme4 bobyqa rhoend 1e-12, mmrm factr 1e3), so values agree to the PAR "
        "tier of the binding contract (CONTRACTS.md 0.1, relative 1e-4)")
TOLERANCE = {"ex.W06": (1e-4, _WHY), "ex.W07": (1e-4, _WHY), "ex.W08": (1e-4, _WHY)}


def wb_options() -> dict[str, Any]:
    """MixedSpec fields of ex.W06 (the StructuredModel of the within-between builder)."""
    from ..analysis import long_struct as LS

    m = LS.wb_model("errors", [WB_DECL], covariates=["experience"], subject="typist", method="REML",
                    inference="satterthwaite", level2=[("experience", "typist")])
    return {"outcome": m.outcome, "id": "typist", "method": "REML", "structured": m.to_dict()}


def run(e, session, folder):
    """ex.W06: derive the D04 within / between variables in the new synthetic dataset, then the production route."""
    from ..analysis import long_struct as LS
    from ..analysis import mixed
    from .datasets import to_dataset

    ds = to_dataset(e.dataset, folder)
    d = DERIVE[e.id]
    decl = LS.make_wb_variables(ds, d["x"], d["group"], weight=d["weight"], confirmed=True)
    if decl != WB_DECL:
        raise ValueError(f"{e.id}: derived declaration {decl} differs from the example's {WB_DECL}")
    return mixed.run(session, ds, mixed.MixedSpec(**e.options))[0]


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    add("ex.W06", "method.L06", "Typing speed and errors: within- and between-typist effects with opposite signs",
        "ds.typing_wb", "mixed", "lmer", v(outcome="errors", group="typist", predictor="speed"), wb_options(),
        steps("Longitudinal Growth & Covariance workspace > Within-between (contextual) effects.",
              "Outcome errors, subject typist; predictor to decompose: speed. Create the within / between variables "
              "(confirm): speed_within_typist = speed - the typist's mean speed, speed_mean_typist = the typist's "
              "mean speed over every row with a value (recorded in the lineage).",
              "Covariate experience (a typist-level variable: constant within typist, checked exactly). Estimation "
              "REML; Satterthwaite df (pre-filled, shown).",
              "Fit; read the within, between and contextual effects (with their SE, df and CI) in 'Within-between "
              "and contextual effects'."),
        "Within a typist, sessions typed faster than that typist's usual speed have more errors (positive within "
        "effect); typists who are faster on average make fewer errors (negative between effect). The contextual "
        "effect is their difference. A single slope of errors on speed would mix the two. Associations, not causal "
        "effects: speed was not manipulated.")
    add("ex.W07", "method.L07", "Mobility after hip surgery: piecewise growth with a knot at week 4",
        "ds.hip_mobility", "registry", "mixed_longitudinal",
        v(outcome="mobility", time="week", subject="patient"),
        {"units": "weeks", "form": "piecewise", "origin": "", "knots": "4", "random": "linear", "residual": "none",
         "method": "REML", "inference": "satterthwaite", "times": "0; 4; 12", "conf": 0.95},
        steps("Analysis Builder > Longitudinal growth / residual covariance model (the same model can be built in the "
              "Longitudinal Growth & Covariance workspace).",
              "Outcome mobility, time week (units weeks, origin 0 = surgery), subject patient; visits are irregular, "
              "and the schedule comes from the week values, never from the row order.",
              "Growth form piecewise linear with a knot at week 4 (continuous at the knot); random intercept and "
              "linear time slope per patient; independent residuals; REML; Satterthwaite df.",
              "Curve values at weeks 0, 4 and 12. Read the slope before and after the knot, the change in slope at "
              "the knot and the mean at week 12 (with its confidence interval)."),
        "Mobility improves by about 4 points per week until week 4 and by about 1 point per week afterwards; the "
        "change in slope at week 4 is the hinge coefficient. The curve is the population (fixed-effects) curve; "
        "individual patients vary around it.")
    add("ex.W08", "method.L08", "Blood pressure at monthly visits: AR(1) residual covariance (mmrm)",
        "ds.bp_visits", "registry", "mixed_longitudinal",
        v(outcome="sbp", time="month", subject="patient", by="arm"),
        {"units": "months", "form": "linear", "origin": "", "knots": "", "random": "none", "residual": "ar1",
         "method": "REML", "inference": "satterthwaite", "times": "0; 5", "conf": 0.95},
        steps("Analysis Builder > Longitudinal growth / residual covariance model.",
              "Outcome sbp, time month (months 0-5, equally spaced), subject patient, time-varying effect of arm "
              "(month x arm).",
              "Random part none; residual covariance AR(1) on the equally spaced monthly occasions (mmrm); REML; "
              "Satterthwaite df. Irregular times would be refused for AR(1) (l08.resid.ar1_irregular) with the "
              "continuous-time AR(1) as the alternative.",
              "Fit; read the month x arm coefficient and the residual covariance (sigma2 and the correlation between "
              "adjacent months), reported separately from any random-effect covariance."),
        "Systolic pressure falls by about 1 mmHg per month with placebo and about 2 mmHg per month faster with "
        "treatment (randomised arms); repeated visits of a patient are correlated, more strongly for adjacent months "
        "(AR(1)).")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)
