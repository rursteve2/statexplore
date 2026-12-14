"""Stable capability ids of the pooled-analysis (MI) side, v1.5.0 (pool workstream).

Every refusal of an MI route, configuration, metric, plot or workflow carries one of these ids plus its human text.
They are separate from the production analysis keys and are never shown as UI labels on their own.

Hook into core/registry.py (integration step; this module is self-contained so the registry stays untouched here):
  - add an operation "mi_pool" to registry.OPERATIONS and set it per production key from
    `statexplore.mi.routes.mi_pool_allowed(key)`; `registry.refusal(key, "mi_pool")` then returns
    `statexplore.mi.routes.refusal_text(key)` (the capability id + reason below);
  - expose MI_CAPABILITIES in the registry's capability listing (feature status IMPLEMENTED_UNVERIFIED until the
    v1.5 gates; refused ids are REFUSED_BY_CONTRACT).
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

# ---- route-level capability ids (one per MI route of handoff matrix 08) --------------------------------------------
ROUTE_IDS: Mapping[str, str] = MappingProxyType({f"MI-R{i:02d}": f"mi.route.r{i:02d}" for i in range(1, 23)})

# ---- refusals of metrics / plots / options of otherwise supported routes (not Rubin-poolable or not verified) -----
METRIC_REFUSALS: Mapping[str, str] = MappingProxyType({
    "mi.metric.information_criteria": "AIC / BIC / log-likelihood are not pooled: an average of per-imputation "
                                      "criteria is not a standard inference (contract 03 section 3).",
    "mi.metric.r_squared": "R-squared / adjusted R-squared / pseudo-R-squared are not pooled in this release (no "
                           "verified pooling rule for them in the approved routes).",
    "mi.metric.omnibus_f_average": "The model F (and any F, chi-square or p value) is never averaged over imputations; "
                                   "joint hypotheses are tested with the pooled D1 Wald test.",
    "mi.metric.lrt_quasi": "No likelihood-ratio test for quasi-likelihood families (quasi-Poisson) or for Gamma (not in "
                           "the approved likelihood scope): joint tests use D1 (Wald).",
    "mi.metric.profile_ci": "Profile-likelihood intervals cannot be combined by Rubin's rules; pooled intervals are "
                            "Wald intervals on the parameter scale (exponentiated for ratios).",
    "mi.metric.standardized_beta": "Standardized coefficients refit on standardized completed data change the estimand "
                                   "per imputation and are not pooled.",
    "mi.metric.effect_size_nct": "Noncentral-t effect-size intervals (Cohen's d / Hedges' g) are not pooled.",
    "mi.metric.assumption_tests": "Assumption tests (Levene, Shapiro-Wilk, Breusch-Pagan, proportional-odds checks, "
                                  "influence) are per-imputation diagnostics, not pooled inference; inspect them per "
                                  "completed dataset.",
    "mi.metric.dispersion_theta": "Dispersion / NB2 theta / thresholds of auxiliary scale are reported per imputation "
                                  "only (no verified pooling rule).",
    "mi.plot.diagnostic": "Residual / diagnostic plots are drawn per completed dataset, never pooled.",
    "mi.plot.pooled_prediction_band": "A pooled prediction band is available only for explicit prediction grids with "
                                      "valid within-imputation variances (MI-R17); averaged curves are not drawn.",
    "mi.option.data_dependent_basis": "A model term whose basis is computed from the data (natural splines with "
                                      "quantile knots) differs between completed datasets; its coefficients are not the "
                                      "same parameters and are not pooled. Use a fixed basis (raw polynomial).",
    "mi.option.prediction_table": "The analysis' own prediction table is computed per completed dataset at "
                                  "data-dependent values; use an explicit MI prediction grid (MI-R17).",
    "mi.option.method": "Only the Pearson correlation has a verified MI route (Fisher z); rank correlations are not "
                        "pooled.",
    "mi.option.offset_twice": "The exposure enters the model once as offset(log(exposure)); an explicit offset() in the "
                              "formula in addition is refused.",
    "mi.option.ss_type": "Pooled factor tests use the D1 Wald test of each term's sum-to-zero coefficients (Type III); "
                         "Type I / II sums of squares have no verified MI pooling here.",
    "mi.option.exact_test": "Exact and continuity-corrected tests are not pooled (an average of exact p values is "
                            "invalid); the r x c independence test is pooled by D2 of the per-imputation Pearson "
                            "chi-square statistics (test = Pearson chi-square without correction).",
    # v1.5.1 (SX150-AUD-014 / AUD-008)
    "mi.option.posthoc_tukey": "Tukey (studentized-range) post-hoc comparisons need a pooled range distribution that "
                               "has no verified MI rule and are refused for pooled ANOVA (MI-R09); the pooled pairwise "
                               "marginal-mean contrasts are offered with Holm or Bonferroni adjustment (over the pooled "
                               "p values of each factor) or unadjusted.",
    "mi.option.group_imputed": "Group membership must be observed (never imputed) for the pooled t test (MI-R01) and the "
                               "two-group equivalence / noninferiority test (MI-R11). Filter the rows with a missing "
                               "group explicitly, or remove the group variable from the imputation targets.",
    "mi.design.weights_clusters": "Weighted, clustered, repeated-measures or survey designs need a design-aware "
                                  "imputation and variance contract (MI-R12 - R14, R20), not available in this release.",
})

# ---- route refusals (configurations evaluated and not enabled) -------------------------------------------------------
ROUTE_REFUSAL_IDS: Mapping[str, str] = MappingProxyType({
    "MI-R12": "mi.route.r12.refused", "MI-R13": "mi.route.r13.refused", "MI-R14": "mi.route.r14.refused",
    "MI-R15": "mi.route.r15.refused", "MI-R16": "mi.route.r16.refused", "MI-R18": "mi.route.r18.refused",
    "MI-R19": "mi.route.r19.refused", "MI-R20": "mi.route.r20.refused", "MI-R22": "mi.route.r22.refused",
})


def text(capability_id: str) -> str:
    """The stable human reason of a metric / option refusal (KeyError for an unknown id: fail closed)."""
    return METRIC_REFUSALS[capability_id]
