"""v1.6.0 workstream E: worked examples of the structured mixed-model routes (L02 Gaussian LMM, L04 count GLMM),
registered into teaching_library.examples. ex.L02 uses the Structured Mixed Models workspace (surface "mixed": options
are the MixedSpec fields with the StructuredModel in ``structured``; examples.run_example dispatches through
analysis.mixed.run to mixed_struct); ex.L04 uses the Analysis Builder spec "mixed_structured" (surface "registry").

Expected values: tests/fixtures/v160/PF127_mixed_teaching/examples_reference.R (independent native R with a tighter
optimum -> examples_expected.json there), appended to the package file data/examples_expected.json. Checked cells are
numeric table cells of the production result (rows found by the stable column id or by position in the variance
component table, whose row order is fixed by the block order)."""
from __future__ import annotations

from typing import Any

L02_FORMULA = "pain ~ week * arm + (1 | ward) + (1 + week | ward:patient)"
L04_FORMULA = "falls ~ programme + staffing + offset(log(patient_days)) + (1 | ward)"
L02_VARS = ("ward", "patient", "arm", "week", "pain")

FX, VC, FIT = "Fixed effects", "Random effects (variance components)", "Model fit"
CHECKS: dict[str, list[tuple]] = {
    "ex.L02": [(FX, ("column_id", "col:week"), "estimate", "b_week"),
               (FX, ("column_id", "col:arm[Protocol]"), "estimate", "b_protocol"),
               (FX, ("column_id", "col:arm[Protocol]*week"), "estimate", "b_week_protocol"),
               (FX, ("column_id", "col:arm[Protocol]*week"), "se", "se_week_protocol", "se"),
               (FX, ("column_id", "col:arm[Protocol]*week"), "df", "df_week_protocol", "df"),
               (VC, 0, "variance_or_cov", "var_ward"), (VC, 1, "variance_or_cov", "var_patient"),
               (VC, 2, "variance_or_cov", "cov_patient_week"), (VC, 3, "variance_or_cov", "var_week"),
               (VC, 4, "variance_or_cov", "sigma2"), (FIT, 0, "logLik", "loglik_reml")],
    "ex.L04": [(FX, ("column_id", "col:programme[Yes]"), "estimate", "b_programme"),
               (FX, ("column_id", "col:programme[Yes]"), "se", "se_programme", "se"),
               (FX, ("column_id", "col:programme[Yes]"), "rate_ratio", "rr_programme", "ratio"),
               (FX, ("column_id", "col:staffing"), "estimate", "b_staffing"),
               (VC, 0, "variance_or_cov", "var_ward"), (FIT, 0, "logLik", "loglik")],
}
_WHY = ("the app fits with the package-default optimizer (lme4 nloptwrap / Nelder-Mead + bobyqa) and stops at its "
        "tolerance; the reference drives the same likelihood to a tighter optimum (bobyqa rhoend 1e-12), so values "
        "agree to the PAR tier of the binding contract (CONTRACTS.md 0.1, relative 1e-4)")
TOLERANCE = {"ex.L02": (1e-4, _WHY), "ex.L04": (1e-4, _WHY)}


def spec_options(formula: str, names: tuple[str, ...], **fields: Any) -> dict[str, Any]:
    """MixedSpec fields of a structured example (the StructuredModel parsed by the production formula editor)."""
    from ..analysis import model_builder as MB

    m = MB.parse_formula(formula, list(names), **fields)
    g = m.random[0].group if m.random else (m.outcome,)          # as analysis.mixed.MixedSpec.from_model
    return {"outcome": m.outcome, "id": g[-1], "method": m.method or "REML", "structured": m.to_dict()}


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    add("ex.L02", "method.L02", "Weekly pain of patients nested in wards: random slopes and REML",
        "ds.pain_wards_long", "mixed", "lmer", v(outcome="pain", time="week", group=["ward", "patient"],
                                                 predictor="arm"),
        spec_options(L02_FORMULA, L02_VARS, method="REML", inference="satterthwaite"),
        steps("Structured Mixed Models workspace (guided builder or formula editor).",
              "Formula: pain ~ week * arm + (1 | ward) + (1 + week | ward:patient). Patient numbers restart in every "
              "ward, so the nesting is declared (ward:patient); never (1 | patient) on reused numbers.",
              "Estimation REML; inference t tests with Satterthwaite df (pre-filled, shown).",
              "Fit; read the fixed effects, then the variance components (ward intercept, patient intercept, slope "
              "and their covariance, residual)."),
        "Change in pain per week in control wards, how much faster it falls with the ward protocol (week x arm), "
        "and how patients differ in their starting level and weekly change. Arm was assigned by ward, so its "
        "comparison rests on 10 wards, not on 400 ratings.")
    add("ex.L04", "method.L04", "Inpatient falls per ward-month: Poisson GLMM with patient-days as exposure",
        "ds.falls_wards", "registry", "mixed_structured", v(outcome="falls"),
        {"formula": L04_FORMULA.split("~", 1)[1].strip(), "crossed": "", "family": "poisson", "link": "",
         "method": "ML", "inference": "z", "approximation": "laplace", "nagq": 15},
        steps("Analysis Builder > Structured mixed model (formula editor); the same model can be built in the Structured "
              "Mixed Models workspace.", "Outcome falls; model terms programme + staffing + "
              "offset(log(patient_days)) + (1 | ward); family Poisson (log link); exposure patient_days entered ONCE as "
              "offset(log(patient_days)); random intercept per ward.",
              "Approximation: Laplace (ML); Wald z inference.",
              "Fit; read the rate ratios (conditional on the ward) and the ward variance on the log scale."),
        "Falls rate ratio of the prevention programme and per extra nurse hour, for a given ward (conditional, "
        "subject-specific), with the rate expressed per patient-day through the offset. Not a causal effect: "
        "wards were not randomised in this synthetic example.")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)
