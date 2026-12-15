"""v1.6.0 workstream G: worked examples of the multilevel mediation / moderation routes (M01-M05), registered into
teaching_library.examples. Both use the Analysis Builder specs (surface "registry"): ex.M01 = "mlmed_mediation" (1-1-1,
fixed paths, independent Monte Carlo interval with a declared seed), ex.M05 = "mlmed_moderation" (cross-level
interaction with a random slope, simple slopes at declared moderator values). examples.run_example runs them through
framework.run_analysis, which applies the specs' finalize hook (labelled tables).

Expected values: tests/fixtures/v160/PF127_med_teaching/examples_reference.R (independent native R: decomposition by
ave(), separate lmerTest REML equations at a tighter optimum, Monte Carlo draws regenerated from the declared seed,
contest1D simple slopes -> examples_expected.json there), appended to the package file data/examples_expected.json.
Checked cells: "Level-specific indirect estimates" rows by quantity id, "Path coefficients" rows by position (M
equation (Intercept), xw, xb; then Y equation (Intercept), mw, mb, xw, xb), "Conditional effects of X (simple slopes)"
rows by position (one per declared W value, then the difference last vs first)."""
from __future__ import annotations

IND, PATH, COND = "Level-specific indirect estimates", "Path coefficients", "Conditional effects of X (simple slopes)"
M01_SEED = 160603
M05_W_VALUES = "-1, 0, 1"

CHECKS: dict[str, list[tuple]] = {
    "ex.M01": [(PATH, 1, "estimate", "a_w"), (PATH, 1, "se", "se_a_w", "se"), (PATH, 1, "df", "df_a_w", "df"),
               (PATH, 2, "estimate", "a_b"), (PATH, 2, "se", "se_a_b", "se"), (PATH, 2, "df", "df_a_b", "df"),
               (PATH, 4, "estimate", "b_w"), (PATH, 4, "se", "se_b_w", "se"), (PATH, 4, "df", "df_b_w", "df"),
               (PATH, 5, "estimate", "b_b"), (PATH, 5, "se", "se_b_b", "se"), (PATH, 5, "df", "df_b_b", "df"),
               (PATH, 6, "estimate", "cprime_w"), (PATH, 7, "estimate", "cprime_b"),
               (IND, ("quantity", "ind.within"), "estimate", "ind_within"),
               (IND, ("quantity", "ind.between"), "estimate", "ind_between"),
               (IND, ("quantity", "ind.within"), "ci_low", "ind_within_lo"),
               (IND, ("quantity", "ind.within"), "ci_high", "ind_within_hi"),
               (IND, ("quantity", "ind.between"), "ci_low", "ind_between_lo"),
               (IND, ("quantity", "ind.between"), "ci_high", "ind_between_hi")],
    "ex.M05": [(COND, 0, "estimate", "slope_lo"), (COND, 0, "se", "se_slope_lo", "se"),
               (COND, 0, "df", "df_slope_lo", "df"),
               (COND, 1, "estimate", "slope_mid"), (COND, 1, "se", "se_slope_mid", "se"),
               (COND, 1, "df", "df_slope_mid", "df"),
               (COND, 2, "estimate", "slope_hi"), (COND, 2, "se", "se_slope_hi", "se"),
               (COND, 2, "df", "df_slope_hi", "df"),
               (COND, 3, "estimate", "slope_diff"), (COND, 3, "se", "se_slope_diff", "se"),
               (COND, 3, "df", "df_slope_diff", "df")],
}
_WHY = ("the app fits with the package-default optimizer (lme4 nloptwrap) and stops at its tolerance; the reference "
        "drives the same REML likelihood to a tighter optimum (bobyqa rhoend 1e-12), so estimates, SE, Satterthwaite "
        "df and the Monte Carlo percentiles (same seed and draw order, draws scaled by each fit's own covariance) agree "
        "to the PAR tier of the binding contract (CONTRACTS.md 0.1, relative 1e-4)")
TOLERANCE = {"ex.M01": (1e-4, _WHY), "ex.M05": (1e-4, _WHY)}

M01_OPTIONS = {"design": "111", "paths": "fixed", "interval": "mc_independent", "R": 20000, "seed": M01_SEED,
               "stage": "none", "estimand": "product", "decomposition": "within_between", "order": "x_m_y",
               "identification": "none", "note": "", "conf": 0.95}
M05_OPTIONS = {"family": "gaussian", "inference": "satterthwaite", "random_slope": True, "w_level": "auto",
               "w_values": M05_W_VALUES, "identification": "none", "note": "", "conf": 0.95}


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    add("ex.M01", "method.M01", "Workload, stress and exhaustion of nurses in wards: 1-1-1 multilevel mediation",
        "ds.ward_strain", "registry", "mlmed_mediation",
        v(outcome="exhaustion", predictor="workload", mediator="stress", cluster="ward"), dict(M01_OPTIONS),
        steps("Analysis Builder > Multilevel mediation (or the Multilevel Mediation & Moderation workspace, which also "
              "draws the path diagram).",
              "Outcome Y exhaustion, predictor X workload, mediator M stress, cluster ward. Design 1-1-1 (all three "
              "vary within wards; the route checks this on the analysed rows).",
              "Paths fixed; interval: independent Monte Carlo (separate fixed-path equations), R = 20000 draws, seed "
              f"{M01_SEED}. Measurement order declared X before M before Y; no identification assumptions declared.",
              "Run; read the path coefficients of both equations (xw / mw: within-ward components, xb / mb: ward "
              "means), then the level-specific indirect estimates a_w b_w and a_b b_b with their intervals, the "
              "Monte Carlo record (draws, seed, order) and the assumptions table."),
        "Two separate indirect associations: within a ward, nurses with a heavier workload than their colleagues "
        "report more stress and, at the same stress level, more exhaustion (a_w b_w); between wards, the ward mean "
        "workload, ward mean stress and exhaustion form a much weaker and imprecise pattern (a_b b_b). The two "
        "products answer different questions and are never multiplied across levels. Cross-sectional synthetic data "
        "and no declared identification assumptions: an indirect association, not a causal mediated effect.")
    add("ex.M05", "method.M05", "Overtime x ward leadership support: cross-level moderation of exhaustion",
        "ds.overtime_support", "registry", "mlmed_moderation",
        v(outcome="exhaustion", predictor="overtime_w", moderator="support", cluster="ward"), dict(M05_OPTIONS),
        steps("Analysis Builder > Multilevel moderation (or the Multilevel Mediation & Moderation workspace).",
              "Outcome exhaustion, focal predictor X overtime_w (overtime centred within the ward: the D04 within "
              "component, so the interaction is a pure within-ward x ward-level product), moderator W support "
              "(constant within each ward: detected as level 2), cluster ward.",
              "Gaussian LMM, REML, Satterthwaite df; random slope of overtime_w per ward; W values -1, 0, 1.",
              "Run; read the moderation type (cross-level), then the conditional effects of X at W = -1, 0, 1 "
              "(L b with SE sqrt(L V L')) and the difference between the slopes at W = 1 and W = -1."),
        "The association of extra overtime (relative to ward colleagues) with exhaustion is weaker in wards with more "
        "leadership support: the conditional slope falls from about 0.50 at W = -1 to about 0.22 at W = 1. The "
        "overtime_w coefficient alone is the slope at W = 0 only. Wards were not randomised to support levels: an "
        "association that varies with W, not a causal buffering effect.")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)
