"""MI route registry and pooled analyses on completed datasets (v1.5.0 M09 / M10 / M13; handoff matrix 08).

One fixed, prespecified production analysis (an `analysis.builders` spec with its variables and options) is fitted
SEPARATELY in every completed dataset by the SAME production R body: the body is built ONCE from the original dataset
(same formula, coding, reference / event levels, terms, contrasts, covariance convention), then evaluated per
completed dataset in its own R environment. From each fit the route extracts the estimate vector Q_i, its
complete-data covariance U_i (the covariance the production analysis itself uses: classical, HC robust or Pearson-
scaled) and the complete-data df; every fit is verified (status, convergence, separation, aliasing, analysed sample
ids, factor levels, coefficient names). Pooling is Rubin's rules (statexplore.mi.pooling). A failed fit, a different
sample or coding, or incompatible coefficients WITHHOLD the pooled result for that analysis (reported per imputation;
never zero-filled, never pooled over the successful subset).

Inputs (interface with the `mi` workstream's ImputationSet): `completed` = the m completed data frames, columns named
by the dataset's variable names, values in the dataset's raw code space (numeric codes / strings as in Dataset.raw;
pandas Categorical columns are accepted and read through their category values), index = the original row ids of
the frozen analysis view (identical in every frame); `identity` = the plan / set identity (manifest) recorded in the
result. The route verifies that observed cells are unchanged, imputed categories are valid codes, design variables
(exposure) are identical to the original, and every analysis variable is complete.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from ..core import numfmt
from . import pooling as P
from .route_capabilities import METRIC_REFUSALS, ROUTE_IDS, ROUTE_REFUSAL_IDS

RESULT_SCHEMA = "sx-mi-pooled-result/1.0"
# v1.6.0 (I07): a record that carries custom contrasts / joint tests / margin decisions (statexplore.mi.contrasts) is a
# new layout: schema 1.1, read by this version, refused ("preserved, not interpreted") by a v1.5.1 reader. Records
# without them keep schema 1.0 and are byte-identical to v1.5.1 output.
RESULT_SCHEMA_V11 = "sx-mi-pooled-result/1.1"
# v1.5.1 (SX151-FIX2-F7): a new routes version so a stored pooled number is attributable to the rules that produced it
# (one-sided alternatives, the Reiter-domain refusal, Bonferroni / none adjustments, the df overflow limits); records
# carrying v1.5.0-pool-1 are StatExplore 1.5.0 records (read-time notices: records.historical_notices)
ROUTES_VERSION = "v1.5.1-pool-2"


# ===================================================================================================== registry

@dataclass(frozen=True)
class Route:
    route_id: str
    family: str
    priority: str                       # MANDATORY_CORE | CONDITIONAL_EVALUATE | MANDATORY_VERIFIED_SENSITIVITY
    status: str                         # implemented | partial | refused | sensitivity
    production_keys: tuple[str, ...] = ()
    estimand: str = ""
    extraction: str = ""
    df_convention: str = ""
    designs: str = "independent rows, unweighted, single-level (one row per unit)"
    imputation_requirements: str = ""
    refusal: str = ""
    alternatives: str = ""
    fixtures: tuple[str, ...] = ()

    @property
    def capability_id(self) -> str:
        if self.status == "refused":
            return ROUTE_REFUSAL_IDS.get(self.route_id, ROUTE_IDS[self.route_id] + ".refused")
        return ROUTE_IDS[self.route_id]


_CONGENIAL = ("the imputation model must include the analysis outcome and every analysis predictor (and their "
              "interactions / nonlinear terms) so it is at least as general as the analysis model; categorical "
              "imputations must stay within the variable's declared categories")
_DESIGN_REFUSAL = ("needs a design-aware imputation contract (clusters / repeated times / strata, PSUs and weights "
                   "preserved; new versus existing clusters) and design-based complete-data variances with their own "
                   "df: the v1.5.0 imputation engine is single-level FCS, so pooled inference would rest on an "
                   "uncongenial imputation model")

ROUTES: Mapping[str, Route] = {r.route_id: r for r in [
    Route("MI-R01", "Mean and independent mean difference", "MANDATORY_CORE", "implemented",
          ("t_one_sample", "t_independent", "t_welch"),
          estimand="population mean (one sample, null = the test value mu); difference of the two group means in the "
                   "t.test level order (first level minus second)",
          extraction="t.test of the production body: Q = estimate, U = stderr^2 (Student: pooled-variance SE; Welch: "
                     "v1/n1 + v2/n2)",
          df_convention="nu_com = n - 1 (one sample), n1 + n2 - 2 (Student); Welch: min over imputations of the "
                        "Welch-Satterthwaite df (declared conservative convention: the complete-data df is itself "
                        "estimated per completed dataset)",
          imputation_requirements=_CONGENIAL + "; group membership observed (never imputed)",
          fixtures=("V15-PF07 C01-C03",)),
    Route("MI-R02", "Paired mean difference", "MANDATORY_CORE", "implemented", ("t_paired",),
          estimand="mean of the within-pair differences (first minus second)",
          extraction="paired t.test of the production body on pair rows (one row per pair, both members in that row: "
                     "pairs cannot be broken by row-wise imputation); Q = mean difference, U = stderr^2",
          df_convention="nu_com = n_pairs - 1",
          imputation_requirements=_CONGENIAL + "; both measurements imputed jointly within the pair row",
          fixtures=("V15-PF07 C04",)),
    Route("MI-R03", "OLS / ANCOVA / fixed contrasts", "MANDATORY_CORE", "implemented", ("lm", "ancova"),
          estimand="coefficient vector of the fixed linear model (treatment coding, the dataset's reference levels); "
                   "linear contrasts L'beta; ANCOVA: the production common-slopes model (covariates mean-centred per "
                   "completed dataset: level differences and slopes are invariant to the centring constant, the "
                   "intercept is not and is excluded)",
          extraction="coef(sx_fit) / vcov(sx_fit) (lm); ANCOVA sx_h0 = lm(y ~ factors + covariates)",
          df_convention="nu_com = residual df n - p (identical in every completed dataset)",
          imputation_requirements=_CONGENIAL, fixtures=("V15-PF07 C05-C06",)),
    Route("MI-R04", "Binary logistic", "MANDATORY_CORE", "implemented", ("logistic",),
          estimand="log-odds coefficients of the modelled event (the production event / reference coding); odds "
                   "ratios = exp(pooled estimate and pooled Wald bounds)",
          extraction="coef(sx_fit) / vcov(sx_fit) of stats::glm(binomial) (production control); separation "
                     "(detectseparation) or non-convergence in any imputation withholds the pooled result",
          df_convention="nu_com = infinite (complete-data inference is Wald z): df = Rubin (1987) (m-1)/lambda^2",
          imputation_requirements=_CONGENIAL + "; the binary outcome imputed by a binary model (logreg)",
          fixtures=("V15-PF07 C07, AD3, AD4",)),
    Route("MI-R05", "Poisson with / without exposure", "MANDATORY_CORE", "implemented", ("glm_poisson",),
          estimand="log-rate (with exposure: offset log(exposure) once, coefficient fixed at 1) or log-mean "
                   "coefficients; rate / count ratios = exp(pooled bounds)",
          extraction="coef / covariance of the production glm (dispersion 1)",
          df_convention="nu_com = infinite (Wald z)",
          imputation_requirements=_CONGENIAL + "; exposure is a design variable: never imputed, must be observed and "
                                               "identical in every completed dataset; counts imputed as whole numbers",
          fixtures=("V15-PF07 C08-C09, AD1, AD5, AD7",)),
    Route("MI-R06", "NB2, quasi-Poisson, Gamma", "CONDITIONAL_EVALUATE", "implemented",
          ("glm_nb2", "glm_quasipoisson", "glm_gamma"),
          estimand="log-link coefficients of the production model; ratios = exp(pooled bounds)",
          extraction="production covariance: NB2 conditional on the estimated theta (MASS), quasi-Poisson / Gamma "
                     "scaled by the Pearson dispersion phi = X2 / df_resid of each completed dataset",
          df_convention="NB2: nu_com infinite (z); quasi-Poisson / Gamma: nu_com = residual df (t on the Pearson "
                        "scale). theta / phi are not pooled (reported per imputation). No LRT / D2 / D3 for quasi or "
                        "Gamma (D1 Wald only)",
          imputation_requirements=_CONGENIAL + "; positive (Gamma) / whole-number (counts) imputations",
          fixtures=("V15-PF08 G1-G3",)),
    Route("MI-R07", "Robust covariance / hierarchical contrasts", "CONDITIONAL_EVALUATE", "implemented",
          ("lm_robust",),
          estimand="OLS coefficients with the production HC covariance (HC0-HC5 as chosen); contrasts / D1 from the "
                   "same HC covariances",
          extraction="coef(sx_fit) with sx_V (the production HC sandwich); classical covariance never substituted",
          df_convention="nu_com = residual df (the production t reference, a labelled finite-sample approximation)",
          imputation_requirements=_CONGENIAL, fixtures=("V15-PF08 H1",),
          refusal="lm_hierarchical (blockwise R-squared change) is refused: R-squared change is not Rubin-poolable; "
                  "use lm with a D1 joint test of the added block's terms"),
    Route("MI-R08", "Ordinal logistic / multinomial", "CONDITIONAL_EVALUATE", "implemented",
          ("ordinal_reg", "multinom_reg"),
          estimand="cumulative-logit thresholds and location coefficients (ordinal::clm); baseline-category "
                   "coefficients per non-reference category (multinomial rule 2); every imputation must observe "
                   "every outcome category (else thresholds / categories are absent: withheld)",
          extraction="coef / vcov(sx_fit) (clm); sx_cf / sx_V (multinomial, category-major order)",
          df_convention="nu_com infinite (Wald z)", imputation_requirements=_CONGENIAL + "; outcome imputed by "
                                                                                        "polr / polyreg",
          fixtures=("V15-PF08 O1, N1",)),
    Route("MI-R09", "ANOVA, RM/mixed ANOVA and post-hoc", "CONDITIONAL_EVALUATE", "partial",
          ("anova_oneway", "anova_factorial"),
          estimand="between-subjects factorial model (sum-to-zero coding): every factor term tested by the pooled D1 "
                   "Wald test of its coefficients (= Type III); equally weighted marginal means of each factor and "
                   "their pairwise differences pooled as linear contrasts (unadjusted and Holm-adjusted over the "
                   "pooled p values of the family). Never a mean F or averaged p",
          extraction="the production sx_lm0 (lm, contr.sum); L vectors of the marginal means built from the "
                     "original coding (identical in every completed dataset, verified)",
          df_convention="nu_com = residual df; D1 with Reiter (2007) df",
          imputation_requirements=_CONGENIAL,
          refusal="repeated-measures / mixed-design ANOVA (anova_rm, anova_mixed: sphericity-corrected F with "
                  "within-subject error strata has no verified MI contract) and Welch ANOVA (heteroscedastic "
                  "omnibus F) are refused; Tukey / studentized-range post-hoc needs a pooled range distribution "
                  "and is refused (Holm / Bonferroni over pooled contrasts are offered)",
          fixtures=("V15-PF08 A1",)),
    Route("MI-R10", "Correlation, proportion, 2x2 and rank methods", "CONDITIONAL_EVALUATE", "partial",
          ("cor_pair", "prop_one", "assoc_table"),
          estimand="Pearson r on the Fisher z scale (U = 1/(n - 3)), back-transformed bounds; one proportion on the "
                   "logit scale (U = 1/(n p (1 - p))), back-transformed; r x c independence by D2 of the "
                   "per-imputation Pearson chi-square statistics (k = (r-1)(c-1))",
          extraction="cor.test / table counts of the production body",
          df_convention="nu_com infinite (Fisher z / logit Wald); D2 per Li, Meng, Raghunathan & Rubin (1991)",
          imputation_requirements=_CONGENIAL,
          refusal="rank methods (Spearman, Kendall, Mann-Whitney, Wilcoxon, Kruskal-Wallis, Friedman, sign, KS, "
                  "Dunn), exact tests (Fisher, exact binomial, McNemar exact, Cochran's Q) and partial / matrix "
                  "correlations are refused: no verified pooling of rank estimators or exact p values (averaging p "
                  "values is invalid). A proportion of 0 or 1 in any completed dataset is not estimable on the logit "
                  "scale (withheld)",
          fixtures=("V15-PF08 R1, P1, X1",)),
    Route("MI-R11", "Equivalence / noninferiority", "CONDITIONAL_EVALUATE", "implemented",
          ("equivalence_tost", "noninferiority"),
          estimand="the design's mean difference (independent or paired, as the production analysis), pooled by "
                   "Rubin's rules; TOST / noninferiority component tests computed from the pooled estimate, total "
                   "variance and Barnard-Rubin df against the predeclared raw-unit margins; 1 - 2 alpha pooled CI",
          extraction="the matching MI-R01 / R02 per-imputation estimate and variance",
          df_convention="as MI-R01 / R02", imputation_requirements=_CONGENIAL,
          fixtures=("V15-PF08 E1",)),
    Route("MI-R12", "Linear mixed / longitudinal / MMRM", "CONDITIONAL_EVALUATE", "refused",
          refusal="Refused: " + _DESIGN_REFUSAL + ". The fixed-effects df of the production mixed models "
                  "(Satterthwaite / Kenward-Roger per coefficient, nlme containment) is not a single complete-data df, "
                  "and variance components have no Rubin pooling rule.",
          alternatives="complete-case / available-case mixed model (likelihood-based under MAR for the outcome); "
                       "export the completed sets for external design-aware analysis"),
    Route("MI-R13", "GLMM / CLMM / GEE / multilevel categorical", "CONDITIONAL_EVALUATE", "refused",
          refusal="Refused: " + _DESIGN_REFUSAL + ". Conditional (GLMM / CLMM) and population-averaged (GEE) targets "
                  "differ and are never relabelled; no verified clustered imputation in the v1.5.0 engine.",
          alternatives="original-data GLMM / CLMM / GEE"),
    Route("MI-R14", "Survey descriptives and regression", "CONDITIONAL_EVALUATE", "refused",
          refusal="Refused: " + _DESIGN_REFUSAL + ". Design-based variances (strata / PSU / FPC / replicate weights) "
                  "and domain estimation need weights-aware imputation; never an unweighted substitution.",
          alternatives="original-data survey analysis with its own missing-data handling"),
    Route("MI-R15", "Mediation and nonlinear effect sizes", "CONDITIONAL_EVALUATE", "refused",
          refusal="Refused: the production mediation uses a bootstrap interval of the indirect effect; MI + bootstrap "
                  "nesting (bootstrap within each completed dataset vs imputation within bootstrap draws) has no "
                  "verified contract here, and a product of pooled coefficients is not a valid generic indirect "
                  "estimator. Nonlinear effect sizes (d, g, eta^2, omega^2, R^2) are likewise not pooled.",
          alternatives="pool the a and b paths as ordinary MI-R03 coefficients (labelled as such, no indirect-effect CI)"),
    Route("MI-R16", "Reliability / EDA / existing measurement", "CONDITIONAL_EVALUATE", "refused",
          refusal="Refused: reliability coefficients (alpha) and EDA summaries have no Rubin pooling contract in the "
                  "approved scope; MI is not a permission for v1.6 measurement expansion. Descriptive per-imputation "
                  "views only.",
          alternatives="per-imputation descriptive view (labelled, no pooled CI)"),
    Route("MI-R17", "Prediction, standardized margins, contrasts/slopes", "CONDITIONAL_EVALUATE", "partial",
          ("lm", "logistic", "glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma", "lm_robust"),
          estimand="linear predictor x0'beta at an EXPLICIT, data-independent grid of predictor values (and any "
                   "linear contrast / slope L'beta), pooled on the link scale with within-imputation variance "
                   "x0'U_i x0; mean-response bounds = inverse link of the pooled link-scale bounds",
          extraction="the per-imputation coefficient vector and covariance of the route; the grid's design rows are "
                     "built once from the original coding and verified identical in every completed dataset",
          df_convention="as the underlying route",
          refusal="standardized / average marginal effects (averaging over the imputed covariate distribution), "
                  "prediction intervals for new observations, grids at data-dependent values (means / quantiles of "
                  "completed data) and survey margins are refused; a mean of predicted probabilities is never given "
                  "an interval",
          fixtures=("V15-PF11",)),
    Route("MI-R18", "AMD inference/selection", "CONDITIONAL_EVALUATE", "refused",
          refusal="Refused (feasibility record in statexplore.mi.amd_mi): no verified MI selection methodology is "
                  "implemented; per-imputation winners and averaged AIC / p values are invalid.",
          alternatives="fixed prespecified model with MI (MI-R03 - R08); AMD on the original data (complete cases)"),
    Route("MI-R19", "Holdout/CV/bootstrap/forecast validation", "CONDITIONAL_EVALUATE", "refused",
          refusal="Refused (feasibility record in statexplore.mi.amd_mi): leakage-free training-only imputation of "
                  "held-out units is not provided by the v1.5.0 imputation engine (mice ignore= is not supported by "
                  "every method), so no MI validation pipeline is offered.",
          alternatives="original-data AMD validation (existing v1.4 contract and deferrals unchanged)"),
    Route("MI-R20", "Advanced multilevel / survey imputation", "CONDITIONAL_EVALUATE", "refused",
          refusal="Refused: no verified multilevel / survey imputation engine and design contract in v1.5.0 (IDs, "
                  "weights and design keys are never imputed).",
          alternatives="MI-R12 - R14 alternatives"),
    Route("MI-R21", "MNAR continuous and binary routes", "MANDATORY_VERIFIED_SENSITIVITY", "sensitivity",
          estimand="pooled estimate of any implemented route under each prespecified delta scenario (shift of the "
                   "imputed values: continuous additive delta, binary log-odds delta) - comparison side in "
                   "statexplore.mi.sensitivity; the delta imputations come from the mi workstream",
          fixtures=("V15-PF10",)),
    Route("MI-R22", "All remaining production configurations", "CONDITIONAL_EVALUATE", "refused",
          refusal="Every other production analysis key is refused for MI pooling with this id (see "
                  "UNSUPPORTED_KEYS for the per-key reason)."),
]}

# conditional routes are enabled only once their reference fixture is pinned (V15-PF08)
_ENABLED = {"MI-R01", "MI-R02", "MI-R03", "MI-R04", "MI-R05", "MI-R06", "MI-R07", "MI-R08", "MI-R09", "MI-R10",
            "MI-R11"}
# production key -> route
_KEY_ROUTE = {k: r.route_id for r in ROUTES.values() if r.status in ("implemented", "partial")
              and r.route_id in _ENABLED for k in r.production_keys if r.route_id != "MI-R17"}

UNSUPPORTED_KEYS: Mapping[str, str] = {
    "cor_partial": "partial correlation (not in the verified MI routes; Fisher-z pooling of partial r not pinned)",
    "cor_matrix": "correlation matrix (multiple estimands with adjusted p values: not pooled)",
    "anova_welch": "Welch ANOVA (heteroscedastic omnibus F: no verified MI contract)",
    "anova_rm": "repeated-measures ANOVA (within-subject error strata, sphericity corrections)",
    "anova_mixed": "mixed-design ANOVA (within-subject error strata, sphericity corrections)",
    "lm_hierarchical": "hierarchical regression (R-squared change is not Rubin-poolable; use lm + D1 of the block)",
    "likert_sensitivity": "Likert sensitivity comparison (two models compared descriptively)",
    "assoc_2x2": "2 x 2 effect measures (Fisher exact / zero-cell conventions: not pinned for MI)",
    "mediation": "mediation (bootstrap indirect effect; MI-R15)",
    "alpha": "Cronbach's alpha (MI-R16)",
    "boot_mean": "bootstrap interval (MI + bootstrap nesting not verified)",
    "boot_paired": "bootstrap interval (MI + bootstrap nesting not verified)",
    "boot_two_group": "bootstrap interval (MI + bootstrap nesting not verified)",
    "binom_exact": "exact binomial test (exact p values are not pooled)",
    "prop_two": "two proportions (score / exact intervals: not pinned for MI)",
    "gof_chisq": "goodness of fit (not pinned for MI)",
    "mcnemar": "McNemar (paired binary; exact / asymptotic variants not pinned for MI)",
    "cochran_q": "Cochran's Q (not pinned for MI)",
    "sign_one_sample": "rank / sign method", "sign_paired": "rank / sign method",
    "wilcoxon_one_sample": "rank method", "wilcoxon_paired": "rank method", "mann_whitney": "rank method",
    "kruskal_wallis": "rank method", "friedman": "rank method", "ks_two_sample": "rank / distribution method",
    "dunn": "rank post-hoc", "pairwise_wilcoxon": "rank post-hoc",
}


def route_for(production_key: str) -> Route | None:
    rid = _KEY_ROUTE.get(production_key)
    return ROUTES[rid] if rid else None


def mi_pool_allowed(production_key: str) -> bool:
    return production_key in _KEY_ROUTE


def refusal_text(production_key: str) -> tuple[str, str]:
    """(capability id, human reason) of an MI pooling refusal for a production key; ('', '') when allowed."""
    if production_key in _KEY_ROUTE:
        return "", ""
    if production_key in UNSUPPORTED_KEYS:
        return (ROUTES["MI-R22"].capability_id, f"Pooled multiple-imputation analysis is not available for "
                f"{UNSUPPORTED_KEYS[production_key]}. Alternatives: a supported fixed model, or the complete-case "
                "analysis (labelled as such).")
    return (ROUTES["MI-R22"].capability_id, f"Pooled multiple-imputation analysis is not available for analysis "
            f"{production_key!r} (no verified MI route).")


# key -> what the route reads from the production body environment
_EXTRACT = {
    "t_one_sample": ("ttest", "mean"), "t_independent": ("ttest", "difference"), "t_welch": ("ttest", "difference"),
    "t_paired": ("ttest", "mean_difference"),
    "lm": ("coef", "sx_fit"), "ancova": ("coef", "sx_h0"), "lm_robust": ("coef_V", "sx_fit"),
    "logistic": ("coef", "sx_fit"), "glm_poisson": ("coef_V", "sx_fit"), "glm_nb2": ("coef_V", "sx_fit"),
    "glm_quasipoisson": ("coef_V", "sx_fit"), "glm_gamma": ("coef_V", "sx_fit"),
    "anova_oneway": ("coef", "sx_lm0"), "anova_factorial": ("coef", "sx_lm0"),
    "ordinal_reg": ("clm", "sx_fit"), "multinom_reg": ("multinom", "sx_fit"),
    "cor_pair": ("cor", "sx_ct"), "prop_one": ("prop", ""), "assoc_table": ("chisq", ""),
    "equivalence_tost": ("margin", ""), "noninferiority": ("margin", ""),
}
_DF_RULE = {"t_welch": "min"}


def _df_rule(spec: "MIAnalysisSpec") -> str:
    if spec.production_key in ("equivalence_tost", "noninferiority") and spec.options.get("design") == "welch":
        return "min"
    return _DF_RULE.get(spec.production_key, "common")
_INFINITE_DF = {"logistic", "glm_poisson", "glm_nb2", "ordinal_reg", "multinom_reg", "cor_pair", "prop_one",
                "assoc_table"}
# v1.5.1 (SX150-AUD-007): routes whose production analysis takes the `alternative` option (framework.ALTERNATIVE);
# the selected alternative is carried into the pooled (and complete-case) p value AND interval
_ALT_KEYS = ("t_one_sample", "t_independent", "t_welch", "t_paired", "prop_one")
# v1.5.1 (SX150-AUD-008): MI-R01 contract "group membership observed (never imputed)"; MI-R11 uses the MI-R01
# per-imputation estimate of its (Welch) two-group design, so the same restriction applies to its group
_GROUP_OBSERVED = ("t_independent", "t_welch", "equivalence_tost", "noninferiority")
# v1.5.1 (SX150-AUD-014): post-hoc adjustments verified for the pooled pairwise marginal-mean contrasts (MI-R09):
# Holm and Bonferroni over the family of a factor's pooled pairwise p values (as R p.adjust), or none. Tukey needs a
# pooled studentized-range distribution and is refused (route refusal text). The GUI offers exactly these choices.
MI_ADJUST = ("holm", "bonferroni", "none")
MI_OPTION_CHOICES: Mapping[tuple[str, str], tuple[str, ...]] = {
    ("anova_oneway", "adjust"): MI_ADJUST, ("anova_factorial", "adjust"): MI_ADJUST}


def mi_option_choices(production_key: str, option_key: str, choices: Sequence[Any]) -> list[Any]:
    """The choices of a production option that the MI route accepts (GUI option lists; anything else is refused by
    `prepare` with a typed refusal). `choices` are the production (value, label) pairs."""
    allowed = MI_OPTION_CHOICES.get((production_key, option_key))
    if allowed is None:
        return list(choices)
    return [c for c in choices if (c[0] if isinstance(c, (tuple, list)) else c) in allowed]
_SCALE = {"logistic": ("log-odds", "odds_ratio"), "glm_poisson": ("log", None), "glm_nb2": ("log", None),
          "glm_quasipoisson": ("log", None), "glm_gamma": ("log", "mean_ratio"),
          "ordinal_reg": ("cumulative log-odds", "odds_ratio"), "multinom_reg": ("baseline-category log-odds", "RRR"),
          "cor_pair": ("Fisher z", "r"), "prop_one": ("logit", "proportion")}
_APPLICABLE_METRIC_REFUSALS = {
    "lm": ("mi.metric.r_squared", "mi.metric.omnibus_f_average", "mi.metric.information_criteria",
           "mi.metric.standardized_beta", "mi.metric.assumption_tests", "mi.plot.diagnostic"),
    "ancova": ("mi.metric.omnibus_f_average", "mi.metric.assumption_tests", "mi.plot.diagnostic"),
    "anova_oneway": ("mi.metric.omnibus_f_average", "mi.metric.assumption_tests", "mi.metric.effect_size_nct"),
    "anova_factorial": ("mi.metric.omnibus_f_average", "mi.metric.assumption_tests"),
    "logistic": ("mi.metric.profile_ci", "mi.metric.information_criteria", "mi.metric.r_squared",
                 "mi.metric.assumption_tests"),
    "glm_poisson": ("mi.metric.information_criteria", "mi.metric.dispersion_theta"),
    "glm_nb2": ("mi.metric.information_criteria", "mi.metric.dispersion_theta"),
    "glm_quasipoisson": ("mi.metric.lrt_quasi", "mi.metric.dispersion_theta"),
    "glm_gamma": ("mi.metric.lrt_quasi", "mi.metric.dispersion_theta"),
    "lm_robust": ("mi.metric.r_squared", "mi.metric.omnibus_f_average"),
    "ordinal_reg": ("mi.metric.information_criteria", "mi.metric.assumption_tests"),
    "multinom_reg": ("mi.metric.information_criteria",),
    "t_independent": ("mi.metric.effect_size_nct", "mi.metric.assumption_tests"),
    "t_welch": ("mi.metric.effect_size_nct", "mi.metric.assumption_tests"),
    "t_one_sample": ("mi.metric.effect_size_nct",), "t_paired": ("mi.metric.effect_size_nct",),
}


# ===================================================================================================== spec / result

@dataclass
class MIAnalysisSpec:
    """The fixed, prespecified analysis: production key + variables + options (exactly what run_analysis takes),
    plus optional named linear contrasts {name: {term: weight}} and joint tests {name: [terms]} over the pooled
    coefficient names, and an explicit prediction grid for MI-R17 ([{variable: value}] rows)."""
    production_key: str
    variables: dict[str, list[str]]
    options: dict[str, Any] = field(default_factory=dict)
    contrasts: dict[str, dict[str, float]] = field(default_factory=dict)
    joint_tests: dict[str, list[str]] = field(default_factory=dict)
    prediction_grid: list[dict[str, Any]] = field(default_factory=list)
    level: float = 0.95
    rhs_override: str = ""          # internal (tests / AMD transfer); refused when it re-states an offset
    # v1.6.0 (I07): structured custom contrasts / joint tests / family adjustment (statexplore.mi.contrasts); omitted
    # from to_dict() when empty, so a v1.5.1-style spec serializes byte-identically
    contrast_specs: list[dict[str, Any]] = field(default_factory=list)
    joint_specs: list[dict[str, Any]] = field(default_factory=list)
    contrast_adjust: str = ""

    def has_custom(self) -> bool:
        return bool(self.contrast_specs or self.joint_specs or self.contrast_adjust)

    def to_dict(self) -> dict[str, Any]:
        d = {"production_key": self.production_key, "variables": {k: list(v) for k, v in self.variables.items()},
             "options": dict(self.options), "contrasts": copy.deepcopy(self.contrasts),
             "joint_tests": copy.deepcopy(self.joint_tests), "prediction_grid": copy.deepcopy(self.prediction_grid),
             "level": self.level}
        if self.has_custom():
            d["custom"] = {"contrasts": copy.deepcopy(self.contrast_specs), "joint_tests": copy.deepcopy(self.joint_specs),
                           "adjust": self.contrast_adjust or "holm"}
        return d


@dataclass
class SetIdentity:
    """Identity of the ImputationSet the completed datasets come from (manifest fields of the mi workstream)."""
    set_id: str = ""
    plan_id: str = ""
    plan_hash: str = ""
    method_summary: str = ""
    seed: Any = None
    m_planned: int | None = None
    is_complete: bool = True
    completed_hashes: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"set_id": self.set_id, "plan_id": self.plan_id, "plan_hash": self.plan_hash,
                "method_summary": self.method_summary, "seed": self.seed, "m_planned": self.m_planned,
                "is_complete": self.is_complete, "completed_hashes": list(self.completed_hashes),
                "extra": copy.deepcopy(self.extra)}


class RouteRefusal(Exception):
    def __init__(self, status: str, reason: str, message: str, capability_id: str = "") -> None:
        super().__init__(message)
        self.status, self.reason, self.message, self.capability_id = status, reason, message, capability_id


def _refused(status: str, reason: str, message: str, capability_id: str = "", **extra: Any) -> dict[str, Any]:
    rec = {"schema": RESULT_SCHEMA, "status": status, "reason": reason, "message": message,
           "capability_id": capability_id, "pooling_version": P.POOLING_VERSION, "routes_version": ROUTES_VERSION}
    rec.update(extra)
    return rec


# ===================================================================================================== input checks

def _code_values(s: pd.Series) -> pd.Series:
    if isinstance(s.dtype, pd.CategoricalDtype):
        return s.astype(object)
    return s


def frame_hash(frame: pd.DataFrame) -> str:
    """Content hash of a completed frame's analysis columns (row ids, column names, values as repr)."""
    h = hashlib.sha256()
    h.update(json.dumps([str(i) for i in frame.index]).encode())
    for c in frame.columns:
        h.update(json.dumps([c, [None if (isinstance(v, float) and math.isnan(v)) else repr(v)
                                 for v in frame[c].tolist()]]).encode())
    return h.hexdigest()


def check_completed(ds: Any, names: Sequence[str], completed: Sequence[pd.DataFrame], *,
                    design_vars: Sequence[str] = (), group_vars: Sequence[str] = ()) -> list[pd.DataFrame]:
    """Validate the completed frames against the original dataset view; return the analysis columns (code space).
    `group_vars`: group-membership variables the route requires to be OBSERVED (never imputed; MI-R01 contract)."""
    if len(completed) < 2:
        raise RouteRefusal("refused", "m_lt_2", P.REASONS["m_lt_2"])
    view = ds.analysis_frame(list(names))
    for n in group_vars:
        if n in view.columns and bool(view[n].isna().any()):
            k = int(view[n].isna().sum())
            raise RouteRefusal("refused", "group_imputed", f"{ds.var(n).display_name} defines the compared groups and "
                               f"has {k} missing value(s) in the analysis view: "
                               + METRIC_REFUSALS["mi.option.group_imputed"], "mi.option.group_imputed")
    out = []
    for i, f in enumerate(completed, start=1):
        missing_cols = [n for n in names if n not in f.columns]
        if missing_cols:
            raise RouteRefusal("refused", "missing_columns", f"Completed dataset {i} lacks the analysis variable(s) "
                               f"{', '.join(missing_cols)}.")
        sub = pd.DataFrame({n: _code_values(f[n]) for n in names}, index=f.index)
        if list(sub.index) != list(view.index):
            raise RouteRefusal("refused", "row_ids", f"Completed dataset {i} does not have the rows of the current "
                               "analysis view (row ids differ: the filter / view changed since imputation, or rows "
                               "were dropped).")
        na = [n for n in names if sub[n].isna().any()]
        if na:
            raise RouteRefusal("refused", "incomplete_completed_data", f"Completed dataset {i} still has missing "
                               f"values in {', '.join(na)}: the analysed sample would differ between imputations.")
        for n in names:
            v = ds.var(n)
            orig = view[n]
            seen = orig.notna()
            a = sub[n][seen]
            b = orig[seen]
            same = (a.astype(object) == b.astype(object)) if v.is_categorical or v.storage.value == "string" else (
                pd.to_numeric(a, errors="coerce").to_numpy() == pd.to_numeric(b, errors="coerce").to_numpy())
            if not bool(np.all(same)):
                raise RouteRefusal("refused", "observed_changed", f"Completed dataset {i} changes OBSERVED values of "
                                   f"{v.display_name}: an imputation may only fill missing cells.")
            if n in design_vars and not bool(seen.all()):
                raise RouteRefusal("refused", "design_variable_missing", f"{v.display_name} is a design variable "
                                   "(exposure) and has missing values in the analysis view: it is never imputed. "
                                   "Filter those rows explicitly.")
            if v.is_categorical:
                allowed = set(ds.levels(n))
                bad = [x for x in sub[n][~seen].tolist() if x not in allowed]
                if bad:
                    raise RouteRefusal("refused", "invalid_category", f"Completed dataset {i} imputes "
                                       f"{v.display_name} = {bad[0]!r}, which is not one of its categories.")
        out.append(sub)
    return out


# ===================================================================================================== R script

def _coding_lines(ds: Any, names: Sequence[str]) -> list[str]:
    """The categorical coding of the ORIGINAL dataset (identical to the production load script's coding lines),
    applied to every completed dataset."""
    from ..rbridge.codegen import alias, level_labels, r_str, r_vec

    lines = []
    for n in names:
        v = ds.var(n)
        if not v.is_categorical:
            continue
        levels = ds.levels(n)
        labels = level_labels(ds, n, levels)
        a = alias(v.alias)
        lines.append(f"  dat${a} <- factor(dat${a}, levels = {r_vec(levels)}, labels = {r_vec(labels)})")
        if v.reference_level is not None and v.reference_level in levels:
            lines.append(f"  dat${a} <- stats::relevel(dat${a}, ref = {r_str(labels[levels.index(v.reference_level)])})")
    return lines


_EXTRACT_R = r"""
sx_mi_num <- function(x) { x <- as.numeric(x); if (length(x) == 1 && is.infinite(x)) "Inf" else x }
sx_mi_mat <- function(V) lapply(seq_len(nrow(V)), function(i) I(unname(as.numeric(V[i, ]))))
sx_mi_levels <- function(d) { f <- names(d)[vapply(d, is.factor, logical(1))]
  stats::setNames(lapply(f, function(v) I(levels(d[[v]]))), f) }
sx_mi_groups <- function(fit) {
  out <- tryCatch({ mm <- stats::model.matrix(fit); asg <- attr(mm, "assign"); lab <- attr(stats::terms(fit), "term.labels")
    g <- lapply(seq_along(lab), function(j) I(colnames(mm)[asg == j])); stats::setNames(g, lab) }, error = function(e) NULL)
  out }
sx_mi_extract <- function(e, kind, obj, df_inf) {
  d <- e$sx_d
  base <- list(rows = I(rownames(d)), n = nrow(d), levels = sx_mi_levels(d), checks = I(as.character(e$sx_result$checks)))
  if (kind == "ttest") {
    tt <- e$sx_tt; est <- unname(if (length(tt$estimate) == 2) tt$estimate[1] - tt$estimate[2] else tt$estimate[1])
    return(c(base, list(est = I(est), V = sx_mi_mat(matrix(tt$stderr^2, 1, 1)), df_com = unname(tt$parameter))))
  }
  if (kind == "cor") {
    r <- unname(e$sx_ct$estimate); n <- nrow(d)
    return(c(base, list(est = I(if (abs(r) < 1 - 1e-12) atanh(r) else NA_real_), r = r,
                        V = sx_mi_mat(matrix(1 / (n - 3), 1, 1)), df_com = "Inf")))
  }
  if (kind == "prop") {
    k <- e$sx_k; n <- e$sx_n
    return(c(base, list(est = I(if (k > 0 && k < n) stats::qlogis(k / n) else NA_real_), k = k,
                        V = sx_mi_mat(matrix(if (k > 0 && k < n) n / (k * (n - k)) else NA_real_, 1, 1)), df_com = "Inf")))
  }
  if (kind == "chisq") {
    tab <- e$sx_tab; ch <- suppressWarnings(stats::chisq.test(tab, correct = FALSE))
    return(c(base, list(stat = unname(ch$statistic), stat_df = (nrow(tab) - 1) * (ncol(tab) - 1),
                        dims = I(c(nrow(tab), ncol(tab))), min_expected = min(ch$expected))))
  }
  if (kind == "margin") {
    return(c(base, list(est = I(e$sx_est), V = sx_mi_mat(matrix(e$sx_se^2, 1, 1)), df_com = e$sx_df)))
  }
  fit <- get(obj, envir = e)
  aux <- list(theta = if (!is.null(fit$theta)) fit$theta else NULL,
              dispersion = if (exists("sx_scale", envir = e, inherits = FALSE)) e$sx_scale else NULL)
  if (kind == "clm") {
    b <- stats::coef(fit); V <- stats::vcov(fit)[names(b), names(b), drop = FALSE]
    return(c(base, list(terms = I(names(b)), est = I(unname(b)), V = sx_mi_mat(V), df_com = "Inf",
      converged = identical(as.integer(fit$convergence$code), 0L))))
  }
  if (kind == "multinom") {
    cf <- e$sx_cf; V <- e$sx_V
    nm <- as.vector(t(outer(rownames(cf), colnames(cf), paste, sep = ":")))
    return(c(base, list(terms = I(nm), est = I(as.vector(t(cf))), V = sx_mi_mat(V), df_com = "Inf",
      converged = isTRUE(fit$convergence == 0))))
  }
  b <- stats::coef(fit)
  V <- if (kind == "coef_V") e$sx_V else stats::vcov(fit)
  V <- V[names(b), names(b), drop = FALSE]
  out <- c(base, list(terms = I(names(b)), est = I(unname(b)), V = sx_mi_mat(V),
    df_com = if (df_inf) "Inf" else stats::df.residual(fit), groups = sx_mi_groups(fit),
    converged = if (is.null(fit$converged)) TRUE else isTRUE(fit$converged),
    separation = if (exists("sx_sep", envir = e, inherits = FALSE)) isTRUE(e$sx_sep$outcome) else FALSE,
    n_offsets = length(attr(stats::terms(fit), "offset")), aux = aux))
  if (isTRUE(sx_mi_emm)) out$emm <- tryCatch({
    fs <- names(fit$contrasts)
    stats::setNames(lapply(fs, function(f) { em <- suppressMessages(emmeans::emmeans(fit, f))
      L <- em@linfct; list(levels = I(as.character(em@grid[[f]])), coef = I(colnames(L)), L = sx_mi_mat(L)) }), fs)
  }, error = function(err) list(error = conditionMessage(err)))
  out
}
"""


PRED_KEYS = ("lm", "lm_robust", "logistic", "glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma")
_LINK = {"lm": "identity", "lm_robust": "identity", "logistic": "logit"}   # every glm_* key: log


def grid_lines(ds: Any, spec: "MIAnalysisSpec") -> list[str]:
    """R code of the explicit prediction grid (MI-R17) with the ORIGINAL coding; NULL when no grid."""
    from ..rbridge.codegen import alias, level_labels, r_num, r_str, r_vec

    if not spec.prediction_grid:
        return ["sx_mi_grid <- NULL"]
    cols = sorted({k for row in spec.prediction_grid for k in row})
    L = ["sx_mi_grid <- data.frame("]
    parts = []
    for n in cols:
        v = ds.var(n)
        a = alias(v.alias)
        vals = [row[n] for row in spec.prediction_grid]
        if v.is_categorical:
            levels = ds.levels(n)
            labels = level_labels(ds, n, levels)
            parts.append(f"  {a} = factor({r_vec(vals)}, levels = {r_vec(levels)}, labels = {r_vec(labels)})")
        else:
            parts.append(f"  {a} = c({', '.join(r_num(x) for x in vals)})")
    L.append(",\n".join(parts))
    L.append(")")
    for n in cols:
        v = ds.var(n)
        if v.is_categorical and v.reference_level is not None and v.reference_level in ds.levels(n):
            labels = level_labels(ds, n, ds.levels(n))
            L.append(f"sx_mi_grid${alias(v.alias)} <- stats::relevel(sx_mi_grid${alias(v.alias)}, "
                     f"ref = {r_str(labels[ds.levels(n).index(v.reference_level)])})")
    L += [
        "sx_mi_pred <- function(fit) {",
        "  tt <- stats::delete.response(stats::terms(fit))",
        "  mf <- stats::model.frame(tt, sx_mi_grid, xlev = fit$xlevels)",
        "  X <- stats::model.matrix(tt, mf, contrasts.arg = fit$contrasts)",
        "  off <- stats::model.offset(mf)",
        "  list(X = sx_mi_mat(X), coef = I(colnames(X)), offset = if (is.null(off)) NULL else I(as.numeric(off))) }",
    ]
    return L


def build_script(ds: Any, spec: MIAnalysisSpec, body: str, names: Sequence[str], csv_path: str, m: int,
                 extract: tuple[str, str], df_inf: bool, df_rule: str) -> str:
    from ..rbridge.codegen import R_HELPERS, alias, r_str, r_vec_lines

    variables = list(ds.variables.values())
    colclasses = ["integer", "character"] + [
        "numeric" if ds.var(n).storage.value == "numeric" else "character" for n in names]
    cols = ["sx_imp", "sx_rowid"] + [alias(ds.var(n).alias) for n in names]
    kind, obj = extract
    L = [
        R_HELPERS,
        "# ---- StatExplore v1.5: pooled multiple-imputation analysis (route replay) ----",
        f"# production analysis: {spec.production_key}; the SAME production body is evaluated in each completed dataset",
        "sx_names <- c(", *r_vec_lines([v.display_name for v in variables], [v.alias for v in variables]), ")",
        f"sx_mi_all <- utils::read.csv({r_str(csv_path)}, na.strings = \"\", fileEncoding = \"UTF-8\",",
        "  check.names = FALSE, colClasses = c(", *[f"    {c} = {r_str(cc)}" + ("," if i < len(cols) - 1 else "")
                                                   for i, (c, cc) in enumerate(zip(cols, colclasses))], "  ))",
        "sx_mi_body <- quote({",
        body.rstrip("\n"),
        "})",
        _EXTRACT_R,
        f"sx_mi_emm <- {'TRUE' if spec.production_key in ('anova_oneway', 'anova_factorial') else 'FALSE'}",
        *grid_lines(ds, spec),
        "sx_mi_fits <- list()",
        f"for (sx_mi_i in seq_len({int(m)})) {{",
        "  dat <- sx_mi_all[sx_mi_all$sx_imp == sx_mi_i, -(1:2), drop = FALSE]",
        "  rownames(dat) <- sx_mi_all$sx_rowid[sx_mi_all$sx_imp == sx_mi_i]",
        *_coding_lines(ds, names),
        "  sx_mi_e <- new.env(parent = environment())",
        "  assign(\"dat\", dat, envir = sx_mi_e)",
        "  sx_mi_w <- character()",
        "  sx_mi_r <- withCallingHandlers(tryCatch({",
        "    eval(sx_mi_body, envir = sx_mi_e)",
        f"    sx_mi_x <- c(list(status = \"ok\"), sx_mi_extract(sx_mi_e, {r_str(kind)}, {r_str(obj)}, {'TRUE' if df_inf else 'FALSE'}))",
        f"    if (!is.null(sx_mi_grid)) sx_mi_x$pred <- sx_mi_pred(get({r_str(obj or 'sx_fit')}, envir = sx_mi_e))",
        "    sx_mi_x",
        "  }, error = function(e) list(status = \"failed\", error = conditionMessage(e))),",
        "  warning = function(w) { sx_mi_w <<- c(sx_mi_w, conditionMessage(w)); invokeRestart(\"muffleWarning\") })",
        "  sx_mi_r$warnings <- I(unique(sx_mi_w))",
        "  sx_mi_fits[[sx_mi_i]] <- sx_mi_r",
        "}",
        "# native cross-check of the scalar pooling (mice 3.20.0 pool.scalar), per coefficient",
        "sx_mi_native <- tryCatch({",
        "  ok <- all(vapply(sx_mi_fits, function(f) identical(f$status, \"ok\") && !is.null(f$est), logical(1)))",
        "  if (!ok) NULL else {",
        "    Q <- do.call(rbind, lapply(sx_mi_fits, function(f) as.numeric(f$est)))",
        "    U <- do.call(rbind, lapply(sx_mi_fits, function(f) vapply(seq_along(f$V), function(j) f$V[[j]][j], 0)))",
        "    dfs <- vapply(sx_mi_fits, function(f) if (identical(f$df_com, \"Inf\")) Inf else as.numeric(f$df_com), 0)",
        f"    dfc <- {'min(dfs)' if df_rule == 'min' else 'dfs[1]'}",
        "    if (any(!is.finite(Q)) || any(!is.finite(U)) || (!identical(" + repr(df_rule) + ", \"min\") && length(unique(dfs)) != 1)) NULL else",
        "    lapply(seq_len(ncol(Q)), function(j) { p <- mice::pool.scalar(Q[, j], U[, j], dfcom = dfc)",
        "      list(qbar = p$qbar, t = p$t, df = sx_mi_num(p$df), fmi = p$fmi) })",
        "  }}, error = function(e) list(error = conditionMessage(e)))",
        "sx_result <- list(fits = sx_mi_fits, native = sx_mi_native, mice_version = as.character(utils::packageVersion(\"mice\")))",
    ]
    return "\n".join(L) + "\n"


# ===================================================================================================== running

def _write_long(frames: Sequence[pd.DataFrame], ds: Any, names: Sequence[str], path: Path) -> None:
    from ..rbridge.codegen import alias

    parts = []
    for i, f in enumerate(frames, start=1):
        g = pd.DataFrame({"sx_imp": i, "sx_rowid": [str(x) for x in f.index]})
        for n in names:
            col = f[n].tolist()
            num = ds.var(n).storage.value == "numeric"
            g[alias(ds.var(n).alias)] = ["" if x is None or (isinstance(x, float) and math.isnan(x)) else
                                         repr(float(x)) if num and isinstance(x, (int, float, np.integer, np.floating))
                                         and not isinstance(x, bool) else x for x in col]
        parts.append(g)
    pd.concat(parts, ignore_index=True).to_csv(path, index=False, na_rep="", encoding="utf-8", lineterminator="\n")


def _used_names(ds: Any, spec_obj: Any, variables: Mapping[str, list[str]]) -> list[str]:
    out: list[str] = []
    for slot in spec_obj.slots:
        for n in variables.get(slot.key, []):
            if n not in out:
                out.append(n)
    return out


def prepare(ds: Any, spec: MIAnalysisSpec, completed: Sequence[pd.DataFrame] | None) -> dict[str, Any]:
    """Everything up to (not including) R: eligibility, validation, body, data. Raises RouteRefusal.
    completed None = the complete-case comparator (the original view with its missing values)."""
    from ..analysis.builders import SPECS
    from ..analysis.framework import AnalysisInputError, Ctx, validate

    key = spec.production_key
    route = route_for(key)
    if route is None:
        cap, why = refusal_text(key)
        raise RouteRefusal("refused", "route_refused", why, cap)
    spec_obj = next((s for s in SPECS if s.key == key), None)
    if spec_obj is None:
        raise RouteRefusal("refused", "unknown_analysis", f"Unknown analysis {key!r}.", ROUTES["MI-R22"].capability_id)
    opts = dict(spec.options)
    if key == "lm" and spec.variables.get("nonlinear") and opts.get("nl_type", "poly") != "poly":
        raise RouteRefusal("refused", "data_dependent_basis", METRIC_REFUSALS["mi.option.data_dependent_basis"],
                           "mi.option.data_dependent_basis")
    if key == "lm" and str(opts.get("predict_at", "") or "").strip():
        raise RouteRefusal("refused", "prediction_table", METRIC_REFUSALS["mi.option.prediction_table"],
                           "mi.option.prediction_table")
    if key == "anova_factorial" and str(opts.get("ss_type", "3")) != "3":
        raise RouteRefusal("refused", "ss_type", METRIC_REFUSALS["mi.option.ss_type"], "mi.option.ss_type")
    if key in ("anova_oneway", "anova_factorial") and str(opts.get("adjust", "holm")) not in MI_ADJUST:
        if str(opts.get("adjust")).strip().lower() == "tukey":
            raise RouteRefusal("refused", "posthoc_adjust", METRIC_REFUSALS["mi.option.posthoc_tukey"]
                               + f" (selected: {opts.get('adjust')!r})", "mi.option.posthoc_tukey")
        # v1.5.1 (G5-N4): any other value is not a production choice at all: an invalid option, not a Tukey refusal
        raise RouteRefusal("invalid", "posthoc_adjust", f"Unknown post-hoc adjustment {opts.get('adjust')!r}: pooled "
                           "ANOVA (MI-R09) accepts Holm, Bonferroni or none (adjust = 'holm', 'bonferroni' or "
                           "'none').")
    if key == "assoc_table" and opts.get("test", "fisher") != "chisq":
        raise RouteRefusal("refused", "test", METRIC_REFUSALS["mi.option.exact_test"], "mi.option.exact_test")
    if key == "cor_pair" and opts.get("method", "pearson") != "pearson":
        raise RouteRefusal("refused", "method", METRIC_REFUSALS["mi.option.method"], "mi.option.method")
    if key in ("glm_poisson", "glm_nb2", "glm_quasipoisson") and spec.variables.get("exposure") and \
            "offset(" in (spec.rhs_override or ""):
        raise RouteRefusal("refused", "offset_twice", METRIC_REFUSALS["mi.option.offset_twice"],
                           "mi.option.offset_twice")
    names = _used_names(ds, spec_obj, spec.variables)
    if spec.prediction_grid:
        check_grid(ds, spec, names)
    design_vars = list(spec.variables.get("exposure", []))
    if completed is None:
        frames = [ds.analysis_frame(list(names))]
        ds_c = ds
    else:
        group_vars = list(spec.variables.get("group", [])) if key in _GROUP_OBSERVED else []
        frames = check_completed(ds, names, completed, design_vars=design_vars, group_vars=group_vars)
        # data-dependent validation on the first completed dataset (complete data), metadata of the original
        ds_c = completed_dataset(ds, frames[0], names)
    try:
        clean = validate(spec_obj, ds_c, spec.variables, opts)
    except AnalysisInputError as e:
        raise RouteRefusal("invalid", "analysis_input", str(e)) from None
    if spec.rhs_override:
        clean["rhs"] = spec.rhs_override
    ctx = Ctx(ds=ds, vars={k: list(v) for k, v in spec.variables.items()}, opts=clean, plot_paths=[])
    body = spec_obj.build(ctx)
    return {"route": route, "spec_obj": spec_obj, "names": names, "frames": frames, "clean": clean, "body": body}


def completed_dataset(ds: Any, frame: pd.DataFrame, names: Sequence[str]) -> Any:
    """A Dataset holding one completed frame (analysis columns) with the ORIGINAL variable metadata."""
    from ..core.dataset import Dataset

    metas = [copy.deepcopy(ds.var(n)) for n in names]
    raw = pd.DataFrame({n: frame[n].to_numpy() for n in names}, index=frame.index)
    out = Dataset(raw, metas, ds.source)
    return out


def run(worker: Any, ds: Any, spec: MIAnalysisSpec, completed: Sequence[pd.DataFrame],
        identity: SetIdentity | None = None, *, workdir: str | Path | None = None, timeout: float = 600.0
        ) -> dict[str, Any]:
    """Fit the fixed analysis in every completed dataset and pool. Returns the typed pooled-result record (dict)."""
    identity = identity or SetIdentity()
    if spec.has_custom():                       # v1.6.0 I07: the structured contrast spec is validated before any fit
        from ..core.refusals import Refused
        from . import contrasts as C

        try:
            C.normalize(spec.contrast_specs, spec.joint_specs, spec.contrast_adjust, spec.level)
        except Refused as r:
            rec = _refused("refused", r.rid, r.text(), r.rid, spec=spec.to_dict(), identity=identity.to_dict(),
                           m=len(completed))
            rec["schema"] = RESULT_SCHEMA_V11
            return rec
    rec = _run(worker, ds, spec, completed, identity, workdir=workdir, timeout=timeout)
    if spec.has_custom():
        rec["schema"] = RESULT_SCHEMA_V11
    return rec


def _run(worker: Any, ds: Any, spec: MIAnalysisSpec, completed: Sequence[pd.DataFrame], identity: SetIdentity, *,
         workdir: str | Path | None, timeout: float) -> dict[str, Any]:
    try:
        prep = prepare(ds, spec, completed)
    except RouteRefusal as r:
        return _refused(r.status, r.reason, r.message, r.capability_id, spec=spec.to_dict(),
                        identity=identity.to_dict(), m=len(completed))
    if not identity.is_complete:
        return _refused("refused", "incomplete_set", "The imputation set is not complete (cancelled or failed "
                        "imputations): no pooled analysis.", spec=spec.to_dict(), identity=identity.to_dict(),
                        m=len(completed))
    key = spec.production_key
    route = prep["route"]
    names = prep["names"]
    frames = prep["frames"]
    tmp = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="sx_mi_"))
    tmp.mkdir(parents=True, exist_ok=True)
    csv_path = tmp / "sx_mi_completed.csv"
    _write_long(frames, ds, names, csv_path)
    df_inf = key in _INFINITE_DF
    script = build_script(ds, spec, prep["body"], names, csv_path.as_posix(), len(frames), _EXTRACT[key], df_inf,
                          _df_rule(spec))
    from ..rbridge.worker import RScriptError

    try:
        resp = worker.run(script, packages=list(prep["spec_obj"].packages) + ["mice"], timeout=timeout,
                          isolate=True)
    except RScriptError as e:
        return _refused("failed", "r_error", f"R error: {e}", spec=spec.to_dict(), identity=identity.to_dict(),
                        m=len(frames), script=script)
    raw = resp.result
    rec = assemble(ds, spec, route, raw, identity, len(frames), df_rule=_df_rule(spec))
    rec["script"] = script
    rec["engine"] = {"r_warnings": list(resp.warnings), "versions": resp.versions,
                     "mice": raw.get("mice_version")}
    rec["data_hashes"] = [frame_hash(f) for f in frames]
    rec["sample_flow"] = sample_flow(ds, names, frames)
    return rec


def sample_flow(ds: Any, names: Sequence[str], frames: Sequence[pd.DataFrame]) -> dict[str, Any]:
    view = ds.analysis_frame(list(names))
    cc = int(view.dropna().shape[0])
    return {"rows_in_view": int(len(view)), "complete_cases_original": cc,
            "rows_with_imputed_values": int(len(view) - cc),
            "missing_cells": {ds.var(n).display_name: int(view[n].isna().sum()) for n in names},
            "analysed_per_imputation": [int(len(f)) for f in frames],
            "note": "Every completed dataset analyses all rows of the frozen view; the complete-case comparator "
                    "(statexplore.mi.sensitivity) analyses only the complete cases (a different sample)."}


# ===================================================================================================== assembly

def _as_list(x: Any) -> list[Any]:
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _df(x: Any) -> float:
    if x == "Inf" or x is None:
        return math.inf
    return float(x)


def _rename_map(ds: Any) -> dict[str, str]:
    from ..analysis.framework import _alias_map

    return _alias_map(ds)


def _display(ds: Any, text: str) -> str:
    from ..analysis.framework import _rename

    return _rename(text, _rename_map(ds))


def _fnum(x: Any) -> float | None:
    """A number from the R worker's JSON, or None. The worker serializes R NA / NaN as JSON null (jsonlite na = "null")
    and infinities as "Inf" / "-Inf" where the extractor spells them out; anything else non-numeric is None."""
    if x is None or isinstance(x, bool):
        return None
    if x == "Inf":
        return math.inf
    if x == "-Inf":
        return -math.inf
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def _finite(x: Any) -> bool:
    v = _fnum(x)
    return v is not None and math.isfinite(v)


def _nonestimable_parts(f: dict[str, Any], kind: str) -> list[str]:
    """What a fit that R reported as 'ok' could NOT estimate (R NA / null / non-finite values, missing df, malformed
    covariance): empty when every pooled input is a finite number (SX150-AUD-009)."""
    if kind == "chisq":
        return [] if _finite(f.get("stat")) else ["chi-square statistic"]
    out = []
    est = _as_list(f.get("est"))
    if not est or not all(_finite(x) for x in est):
        out.append("estimate")
    V = _as_list(f.get("V"))
    if len(V) != len(est) or not all(isinstance(r, list) and len(r) == len(est) and all(_finite(y) for y in r)
                                     for r in V):
        out.append("variance")
    if _fnum(f.get("df_com")) is None:
        out.append("complete-data df")
    return out


def _per_imp_record(ds: Any, i: int, f: dict[str, Any], terms: list[str]) -> dict[str, Any]:
    rec = {"imputation": i, "status": f.get("status"), "error": _display(ds, f.get("error", "") or ""),
           "warnings": [_display(ds, str(w)) for w in _as_list(f.get("warnings"))],
           "checks": [_display(ds, str(c)) for c in _as_list(f.get("checks"))]}
    if f.get("status") == "ok":
        est = [_fnum(x) for x in _as_list(f.get("est"))]
        V = [[_fnum(y) for y in _as_list(r)] for r in _as_list(f.get("V"))]

        def se(j: int) -> float | None:
            try:
                v = V[j][j]
            except IndexError:
                return None
            return math.sqrt(v) if v is not None and 0 <= v < math.inf else None

        rec.update({"n": f.get("n"), "df_com": f.get("df_com"),
                    "estimates": dict(zip([_display(ds, t) for t in terms], est)),
                    "se": dict(zip([_display(ds, t) for t in terms], [se(j) for j in range(len(terms))])),
                    "converged": f.get("converged", True), "separation": bool(f.get("separation", False))})
        aux = f.get("aux") or {}
        if isinstance(aux, dict) and any(v is not None for v in aux.values()):
            rec["auxiliary"] = {k: v for k, v in aux.items() if v is not None}   # theta / dispersion: not pooled
        if f.get("stat") is not None:
            rec.update({"statistic": f.get("stat"), "statistic_df": f.get("stat_df"),
                        "min_expected": f.get("min_expected")})
    return rec


def assemble(ds: Any, spec: MIAnalysisSpec, route: Route, raw: dict[str, Any], identity: SetIdentity, m: int,
             *, df_rule: str = "common") -> dict[str, Any]:
    key = spec.production_key
    fits = _as_list(raw.get("fits"))
    kind = _EXTRACT[key][0]
    base = {"schema": RESULT_SCHEMA, "route_id": route.route_id, "capability_id": route.capability_id,
            "production_key": key, "estimand": route.estimand, "df_convention": route.df_convention,
            "spec": spec.to_dict(), "identity": identity.to_dict(), "m": m, "level": spec.level,
            "pooling_version": P.POOLING_VERSION, "pooling_reference": P.REFERENCE, "routes_version": ROUTES_VERSION,
            "metric_refusals": [{"capability_id": c, "reason": METRIC_REFUSALS[c]}
                                for c in _APPLICABLE_METRIC_REFUSALS.get(key, ())],
            "notes": []}
    fixed_names = {"ttest": [_EXTRACT[key][1]], "cor": ["r"], "prop": ["proportion"], "margin": ["difference"],
                   "chisq": []}
    terms_of = (lambda f: list(fixed_names[kind])) if kind in fixed_names else (
        lambda f: [str(t) for t in _as_list(f.get("terms"))])
    per = [_per_imp_record(ds, i, f, terms_of(f) if f.get("status") == "ok" else []) for i, f in
           enumerate(fits, start=1)]
    base["per_imputation"] = per
    failed = [p for p in per if p["status"] != "ok"]
    if len(fits) != m:
        base.update(status="failed", reason="fit_count", message=f"{len(fits)} fits returned for {m} completed "
                    "datasets.")
        return base
    if failed:
        base.update(status="failed", reason="fit_failed", failed_imputations=[p["imputation"] for p in failed],
                    message="The analysis failed in completed dataset(s) "
                            + ", ".join(f"{p['imputation']} ({p['error']})" for p in failed)
                            + ". The pooled result is withheld (no pooling over the successful subset).")
        return base
    sep = [p["imputation"] for p in per if p.get("separation")]
    if sep:
        base.update(status="nonestimable", reason="separation", affected_imputations=sep,
                    message="Separation (infinite maximum-likelihood estimates) in completed dataset(s) "
                            + ", ".join(map(str, sep)) + ": the pooled logistic result is withheld.")
        return base
    nonconv = [p["imputation"] for p in per if p.get("converged") is False]
    if nonconv:
        base.update(status="nonestimable", reason="not_converged", affected_imputations=nonconv,
                    message="The model did not converge in completed dataset(s) " + ", ".join(map(str, nonconv))
                            + ": the pooled result is withheld.")
        return base
    rows0 = _as_list(fits[0].get("rows"))
    for i, f in enumerate(fits[1:], start=2):
        if _as_list(f.get("rows")) != rows0:
            base.update(status="refused", reason="different_sample", message=f"Completed dataset {i} analysed a "
                        "different set of rows than completed dataset 1: pooling needs the same sample.")
            return base
        if (f.get("levels") or {}) != (fits[0].get("levels") or {}):
            base.update(status="refused", reason="incompatible_coding", message=f"Completed dataset {i} has "
                        "different factor levels (a category absent after imputation): the coefficients are not the "
                        "same parameters.")
            return base
    bad = {i: parts for i, parts in ((i, _nonestimable_parts(f, kind)) for i, f in enumerate(fits, start=1)) if parts}
    if bad:
        for p in per:
            if p["imputation"] in bad:
                p["nonestimable"] = list(bad[p["imputation"]])
        base.update(status="nonestimable", reason="nonfinite", affected_imputations=sorted(bad),
                    message="Not estimable in completed dataset(s) " + "; ".join(
                        f"{i} ({', '.join(parts)} not available from R: NA or not finite)" for i, parts in
                        sorted(bad.items())) + ". Typical causes: a proportion of 0 or 1 (logit scale), |r| = 1 "
                        "(Fisher z), an aliased coefficient. The pooled result is withheld (no pooling over the "
                        "remaining imputations).")
        return base
    if kind == "chisq":
        return _assemble_d2(base, fits)
    tlists = [terms_of(f) for f in fits]
    if any(t != tlists[0] for t in tlists[1:]):
        base.update(status="refused", reason="incompatible_terms", message="The completed-data fits estimate "
                    "different coefficient sets (aliasing / absent categories); pooling withheld.")
        return base
    if kind == "coef" or kind == "coef_V":
        offs = {f.get("n_offsets") for f in fits}
        want = 1 if spec.variables.get("exposure") else 0
        if offs != {want}:
            base.update(status="refused", reason="offset_twice" if max(o or 0 for o in offs) > 1 else "offset",
                        message="The fitted model does not contain exactly the declared offset (exposure once).",
                        capability_id="mi.option.offset_twice")
            return base
    terms_r = tlists[0]
    Q = [[float(_fnum(x)) for x in _as_list(f.get("est"))] for f in fits]           # all finite (checked above)
    U = [[[float(_fnum(y)) for y in _as_list(r)] for r in _as_list(f.get("V"))] for f in fits]
    dfs = [_df(f.get("df_com")) for f in fits]
    if df_rule == "min":
        dfc = min(dfs)
        base["notes"].append(f"Complete-data df: the minimum of the per-imputation Welch df ({', '.join(f'{d:.6g}' for d in dfs)}).")
    else:
        if len(set(dfs)) != 1:
            base.update(status="refused", reason="different_dfcom", message="The complete-data df differ between "
                        f"completed datasets ({dfs}): not the same analysis.")
            return base
        dfc = dfs[0]
    base["df_com"] = P._inf(dfc)
    keep = list(range(len(terms_r)))
    if key == "ancova":
        base["notes"].append("ANCOVA post-hoc pairwise comparisons of adjusted means (the production analysis' adjust = "
                             f"{spec.options.get('adjust', 'holm')!r} option) are not pooled by this route and are not "
                             "shown; pooled named contrasts of the coefficients are the supported comparisons.")
        keep = [j for j, t in enumerate(terms_r) if t != "(Intercept)"]
        base["notes"].append("ANCOVA: covariates are mean-centred in each completed dataset (production model); the "
                             "intercept depends on that centring constant and is not pooled. Level differences and "
                             "slopes do not depend on it.")
    Qk = [[q[j] for j in keep] for q in Q]
    Uk = [[[u[a][b] for b in keep] for a in keep] for u in U]
    tk = [terms_r[j] for j in keep]
    vp = P.pool_vector(Qk, Uk, dfc, tk, level=spec.level)
    if vp.status not in ("ok", "nonestimable"):
        base.update(status=vp.status, reason=vp.reason, message=P.REASONS.get(vp.reason, vp.reason),
                    notes=base["notes"] + vp.notes)
        return base
    null = 0.0
    if key == "t_one_sample":
        null = float(prep_null(spec))
    elif key == "prop_one":
        p0 = float(spec.options.get("p0", 0.5))
        null = math.log(p0 / (1.0 - p0))
        base["notes"].append("One proportion pooled on the logit scale (Wald variance n / (k (n - k)) per completed "
                             "dataset); the test is logit(p) = logit(p0); bounds back-transformed. The production "
                             "score test / Wilson interval are per-imputation quantities and are not pooled.")
    alt = alternative_of(spec)
    if key in _ALT_KEYS:
        base["alternative"] = alt
        if alt != "two.sided":
            base["notes"].append(_alternative_note(spec, alt))
    scale, ratio = _SCALE.get(key, ("identity", None))
    if key in ("glm_poisson", "glm_nb2", "glm_quasipoisson"):
        from ..analysis.glm import ratio_column
        ratio = ratio_column(key.split("_", 1)[1] if key != "glm_quasipoisson" else "quasipoisson",
                             bool(spec.variables.get("exposure")))
    terms_out = []
    for j, t in enumerate(tk):
        s = one_sided(P.pool_scalar(vp.Q[:, j], vp.U[:, j, j], dfc, null=null, alternative=alt, level=spec.level),
                      alt) if (null or alt != "two.sided") else vp.scalars[j]
        entry = {"term": _display(ds, t), "term_r": t, **s.to_dict()}
        if key in _ALT_KEYS:
            entry["interval"] = interval_label(alt, spec.level)
        if ratio and s.ok:
            entry["ratio"] = _transform(scale, ratio, s)
        terms_out.append(entry)
    base["scale"] = scale
    base["ratio_name"] = ratio
    base["terms"] = terms_out
    base["covariance"] = {"terms": [_display(ds, t) for t in tk], "ubar": vp.to_dict()["ubar"],
                          "B": vp.to_dict()["B"], "T": vp.to_dict()["T"]}
    # native cross-check (mice::pool.scalar in the same R run)
    native = raw.get("native")
    if isinstance(native, list) and native:
        bad = []
        for j in keep:
            nv = native[j]
            s = vp.scalars[keep.index(j)]
            if not s.ok:
                continue
            for k_, mine in (("qbar", s.qbar), ("t", s.t), ("fmi", s.fmi), ("df", s.df)):
                theirs = _df(nv.get(k_)) if k_ == "df" else float(nv.get(k_))
                if math.isinf(mine) or math.isinf(theirs):
                    if mine != theirs:
                        bad.append((terms_r[j], k_, mine, theirs))
                elif abs(mine - theirs) > 1e-9 * max(abs(mine), abs(theirs), 1e-300) + (1e-12 if k_ == "qbar" else 0):
                    if not (k_ in ("df", "fmi") and s.lambda_ is not None and s.lambda_ > 1 - 1e-6):
                        bad.append((terms_r[j], k_, mine, theirs))
        if bad:
            base.update(status="failed", reason="pooling_crosscheck", message="The pooled values disagree with the "
                        f"native mice::pool.scalar check: {bad[:3]}; result withheld (defect).")
            return base
        base["native_crosscheck"] = "mice::pool.scalar agrees (qbar, t, df, fmi; relative 1e-9)"
    else:
        base["native_crosscheck"] = "not run"
    # contrasts and joint tests requested by the spec (names in display or R form)
    lookup = {**{t: i for i, t in enumerate(tk)}, **{_display(ds, t): i for i, t in enumerate(tk)}}
    cons = []
    for name, weights in spec.contrasts.items():
        L = np.zeros(len(tk))
        unknown = [t for t in weights if t not in lookup]
        if unknown:
            cons.append({"name": name, "status": "refused", "reason": "unknown_terms", "terms": unknown})
            continue
        for t, w in weights.items():
            L[lookup[t]] += float(w)
        s = P.contrast(vp, L)
        entry = {"name": name, "weights": {(_display(ds, tk[i])): float(L[i]) for i in range(len(tk)) if L[i]},
                 **s.to_dict()}
        if ratio and s.ok:
            entry["ratio"] = _transform(scale, ratio, s)
        cons.append(entry)
    base["contrasts"] = cons
    joints = []
    for name, tl in spec.joint_tests.items():
        rnames = [tk[lookup[t]] if t in lookup else t for t in tl]
        joints.append({"name": name, **P.joint(vp, names=rnames).to_dict()})
    base["joint_tests"] = joints
    base["term_tests"] = term_tests(ds, key, fits[0].get("groups"), vp)
    if spec.has_custom():                       # v1.6.0 I07 custom contrasts / joint tests / margin decisions
        base["custom"] = _custom_block(ds, spec, kind, vp, tk, fits[0], scale, ratio)
    if key in ("anova_oneway", "anova_factorial"):
        emm = marginal_means(ds, fits, vp, spec.level, adjust=str(spec.options.get("adjust", "holm")))
        if isinstance(emm, str):
            base.update(status="refused", reason="incompatible_contrasts", message=emm)
            return base
        base["marginal_means"] = emm
    if kind == "margin":
        base["margin_test"] = margin_test(spec, vp.scalars[0])
        if base["margin_test"].get("status") == "invalid":     # SX151-MI-C2: a typed invalid result, never "ok"
            mt = base["margin_test"]
            base.update(status="invalid", reason=mt["reason"], message=mt.get("message", ""))
            return base
    if spec.prediction_grid:
        preds = predictions(ds, spec, fits, vp)
        if isinstance(preds, str):
            base.update(status="refused", reason="prediction_grid", message=preds)
            return base
        base["predictions"] = preds
    status = "ok" if vp.ok else "nonestimable"
    warn = [p["imputation"] for p in per if p["warnings"] or p["checks"]]
    if status == "ok" and warn:
        status = "warning"
        base["notes"].append("Warnings / checks in completed dataset(s) " + ", ".join(map(str, warn))
                             + " (see per-imputation records).")
    base.update(status=status, reason=vp.reason, message="" if vp.ok else "; ".join(vp.notes))
    if key == "glm_poisson" and spec.variables.get("exposure"):
        base["notes"].append("Exposure entered once as offset(log(exposure)) (coefficient fixed at 1), verified in "
                             "every completed-data fit.")
    return base


def _custom_block(ds: Any, spec: MIAnalysisSpec, kind: str, vp: P.VectorPool, tk: list[str], fit0: dict[str, Any],
                  scale: str, ratio: str | None) -> dict[str, Any]:
    """v1.6.0 I07: statexplore.mi.contrasts on the route's pooled vector (already validated in run())."""
    from . import contrasts as C

    cs, js, adj = C.normalize(spec.contrast_specs, spec.joint_specs, spec.contrast_adjust, spec.level)
    if kind not in ("coef", "coef_V", "clm", "multinom"):
        from ..core.refusals import lookup

        d = lookup("i07.contrast.route")
        return {"version": C.CUSTOM_VERSION, "status": "refused", "capability_id": d.rid, "reason": d.reason,
                "alternative": d.alternative}
    disp = [_display(ds, t) for t in tk]
    levels = {str(k): [str(x) for x in _as_list(v)] for k, v in (fit0.get("levels") or {}).items()}
    amap = {v.alias: v.name for v in ds.variables.values()}
    ident = C.term_identities(spec.production_key, tk, disp, fit0.get("groups"), levels, amap)
    for e in ident:
        e["model_term"] = _display(ds, e["model_term"])
    tr = (lambda s: _transform(scale, ratio, s)) if ratio else None
    out = C.compute(spec.production_key, vp, tk, disp, cs, js, adj, spec.level, transform=tr, identities=ident)
    out["status"] = "ok"
    out["scale"] = scale
    return out


def prep_null(spec: MIAnalysisSpec) -> float:
    return float(spec.options.get("mu", 0.0) or 0.0)


def alternative_of(spec: MIAnalysisSpec) -> str:
    """The production analysis' selected alternative hypothesis (routes in _ALT_KEYS), else two-sided."""
    if spec.production_key not in _ALT_KEYS:
        return "two.sided"
    alt = str(spec.options.get("alternative", "two.sided") or "two.sided")
    if alt not in P.ALTERNATIVES:
        raise RouteRefusal("invalid", "alternative", P.REASONS["alternative"])
    return alt


def interval_label(alternative: str, level: float) -> str:
    pct = numfmt.fmt_level(level)
    if alternative == "greater":
        return f"one-sided {pct} lower confidence bound [L, Inf) (alternative 'greater')"
    if alternative == "less":
        return f"one-sided {pct} upper confidence bound (-Inf, U] (alternative 'less')"
    return f"two-sided {pct} confidence interval"


def _alternative_note(spec: MIAnalysisSpec, alt: str) -> str:
    key = spec.production_key
    sign = ">" if alt == "greater" else "<"
    target = {"t_one_sample": f"mean {sign} {numfmt.fmt_param(spec.options.get('mu', 0.0) or 0.0)}",
              "t_independent": f"difference of the group means (first level minus second) {sign} 0",
              "t_welch": f"difference of the group means (first level minus second) {sign} 0",
              "t_paired": f"mean of the within-pair differences (first minus second) {sign} 0",
              "prop_one": f"proportion {sign} p0 = {numfmt.fmt_param(spec.options.get('p0', 0.5))} (logit(p) {sign} logit(p0))"}[key]
    return (f"Alternative hypothesis as selected: {alt} (H1: {target}). The pooled p value is one-sided (t reference "
            "with the pooled Barnard-Rubin df) and the interval is the matching " + interval_label(alt, spec.level)
            + ", the convention of the production test (R t.test / prop.test conf.int).")


def one_sided(s: P.ScalarPool, alternative: str) -> P.ScalarPool:
    """The pooled interval that matches a one-sided alternative (SX150-AUD-007): the one-sided `level` confidence
    bound qbar -/+ t_{level, df} SE with the other end unbounded, the convention of R t.test(alternative =) for the
    production analysis. The p value already follows the alternative (pooling.pool_scalar)."""
    if not s.ok or alternative == "two.sided":
        return s
    crit = P.t_quantile(s.level, s.df)
    if alternative == "greater":
        s.ci_low, s.ci_high = s.qbar - crit * s.se, math.inf
    else:
        s.ci_low, s.ci_high = -math.inf, s.qbar + crit * s.se
    s.notes.append(interval_label(alternative, s.level) + " (one-sided test).")
    return s


_EXP_MAX = math.log(float(np.finfo(float).max))     # 709.78271289338397: exp() of anything larger overflows binary64


def _exp(x: float) -> tuple[Any, bool]:
    """exp(x) with the true binary64 representability limit (SX150-AUD-012): ("Inf", True) only when exp(x) itself
    overflows (x > log(max double) ~ 709.7827), ("Inf", False) for an unbounded (+inf) input, else (value, False)."""
    if x == math.inf:
        return "Inf", False
    try:
        return math.exp(x), False
    except OverflowError:
        return "Inf", True


def _overflow_note(fields: Sequence[str], scale: str) -> dict[str, Any]:
    return {"overflow": list(fields),
            "overflow_note": f"{', '.join(fields)} exceed(s) the largest double-precision number (about 1.8e308; "
                             f"exp of a value above {numfmt.fmt_param(_EXP_MAX)}) and is shown as Inf; the value on the {scale} scale "
                             "is exact and kept in the record. An 'Inf' bound of an unbounded interval is not an "
                             "overflow."}


def _transform(scale: str, ratio: str, s: P.ScalarPool) -> dict[str, Any]:
    """Back-transform the pooled estimate and the pooled bounds (never an average of transformed per-imputation
    estimates): exp for log scales, tanh for Fisher z, inverse logit for logit."""
    over: list[str] = []

    def f(x: float, name: str) -> Any:
        if scale == "Fisher z":
            return math.tanh(x) if math.isfinite(x) else math.copysign(1.0, x)
        if scale == "logit":
            if math.isinf(x):
                return 0.0 if x < 0 else 1.0
            return 1.0 / (1.0 + math.exp(-x)) if x >= 0 else math.exp(x) / (1.0 + math.exp(x))
        if x == -math.inf:
            return 0.0
        v, overflow = _exp(x)
        if overflow:
            over.append(name)
        return v

    lo = s.ci_low if s.ci_low is not None else -math.inf
    hi = s.ci_high if s.ci_high is not None else math.inf
    out = {"name": ratio, "estimate": f(s.qbar, "estimate"), "ci_low": f(lo, "ci_low"), "ci_high": f(hi, "ci_high"),
           "method": f"inverse of the {scale} scale applied to the pooled estimate and the pooled bounds"}
    if over:
        out.update(_overflow_note(over, scale))
    return out


def term_tests(ds: Any, key: str, groups: Any, vp: P.VectorPool) -> list[dict[str, Any]]:
    """Pooled D1 Wald test of each model term's coefficients (multi-df factors / interactions). Terms contained in a
    higher-order term are skipped under treatment coding (marginality), all terms under sum-to-zero coding (ANOVA
    keys: Type III, as the production analysis)."""
    if not isinstance(groups, dict) or not groups:
        return []
    labels = list(groups)
    sum_coding = key in ("anova_oneway", "anova_factorial")
    out = []
    for lab in labels:
        cols = [str(c) for c in _as_list(groups[lab])]
        if not cols or any(c not in vp.terms for c in cols):
            continue
        parts = set(lab.split(":"))
        contained = any(parts < set(o.split(":")) for o in labels if o != lab)
        if contained and not sum_coding:
            out.append({"term": _display(ds, lab), "status": "refused", "reason": "marginality",
                        "message": "Contained in a higher-order term: not tested on its own (marginality)."})
            continue
        t = P.joint(vp, names=cols)
        out.append({"term": _display(ds, lab), "coefficients": [_display(ds, c) for c in cols], **t.to_dict()})
    return out


def _assemble_d2(base: dict[str, Any], fits: list[dict[str, Any]]) -> dict[str, Any]:
    """r x c independence: D2 of the per-imputation Pearson chi-square statistics (common k required)."""
    try:
        ks = {int(f.get("stat_df")) for f in fits}
    except (TypeError, ValueError, OverflowError):   # NA / missing df from a fit: typed, never a crash
        base.update(status="invalid", reason="nonfinite", message=P.REASONS["nonfinite"])
        return base
    dims = {tuple(_as_list(f.get("dims"))) for f in fits}
    if len(ks) != 1 or len(dims) != 1:
        base.update(status="refused", reason="incompatible_terms", message="The completed datasets do not have the "
                    "same observed categories (table dimensions / df differ): the chi-square statistics are not "
                    "comparable.")
        return base
    k = ks.pop()
    t = P.d2([f.get("stat") for f in fits], k)       # d2 converts: NA / missing statistic -> typed (SX151-POOL-R2-6)
    base["joint_tests"] = [{"name": "independence (D2 of Pearson chi-square)", **t.to_dict()}]
    base["terms"] = []
    base["scale"] = "chi-square statistics"
    base["notes"].append("D2 (Li, Meng, Raghunathan & Rubin 1991) as mice 3.20.0 D2.chisq, F truncated at 0; less "
                         "accurate than D1 / D3, used because the analysis has no estimate vector. Exact (Fisher) and "
                         "continuity-corrected tests are not pooled.")
    small = [i + 1 for i, f in enumerate(fits) if (f.get("min_expected") or 0) < 5]
    if small:
        base["notes"].append("Expected counts below 5 in completed dataset(s) " + ", ".join(map(str, small))
                             + ": the chi-square approximation may be poor.")
    base.update(status="ok" if t.ok else t.status, reason=t.reason, message="" if t.ok else P.REASONS.get(t.reason, ""))
    return base


_ADJUST_TEXT = {"holm": "Holm over the pooled pairwise p values of this factor",
                "bonferroni": "Bonferroni over the pooled pairwise p values of this factor",
                "none": "none (unadjusted pooled pairwise p values, as selected)"}


def marginal_means(ds: Any, fits: list[dict[str, Any]], vp: P.VectorPool, level: float, *, adjust: str = "holm"
                   ) -> list[dict[str, Any]] | str:
    """Equal-weight marginal means of each factor (emmeans linfct of the production sum-to-zero model) and their
    pairwise differences, pooled as linear contrasts of the same per-imputation coefficients. The L matrices must be
    identical in every completed dataset (same coding); the SELECTED adjustment (Holm / Bonferroni over each factor's
    pooled pairwise p values, or none; SX150-AUD-014) - never a substituted one."""
    if adjust not in MI_ADJUST:
        return f"Post-hoc adjustment {adjust!r} is not available for pooled marginal-mean contrasts."
    first = fits[0].get("emm")
    if not isinstance(first, dict) or "error" in first:
        return "Marginal means could not be formed in completed dataset 1: " + str((first or {}).get("error", ""))
    for i, f in enumerate(fits[1:], start=2):
        if f.get("emm") != first:
            return f"Completed dataset {i} has different marginal-mean contrasts (coding / levels differ)."
    out = []
    for fac, spec_ in first.items():
        coef = [str(c) for c in _as_list(spec_["coef"])]
        if sorted(coef) != sorted(vp.terms):
            return "The marginal-mean contrasts do not match the pooled coefficients."
        order = [coef.index(t) for t in vp.terms]
        levels = [str(x) for x in _as_list(spec_["levels"])]
        Ls = [np.asarray([float(x) for x in _as_list(r)])[order] for r in _as_list(spec_["L"])]
        means = []
        for lev, L in zip(levels, Ls):
            means.append({**P.contrast(vp, L, level=level).to_dict(), "category": lev})
        pairs = []
        for a in range(len(levels)):
            for b in range(a + 1, len(levels)):
                pairs.append({"contrast": f"{levels[a]} - {levels[b]}",
                              **P.contrast(vp, Ls[a] - Ls[b], level=level).to_dict()})
        ps = [p_["p"] for p_ in pairs]
        if adjust != "none" and all(p is not None for p in ps):
            for p_, adj in zip(pairs, holm(ps) if adjust == "holm" else bonferroni(ps)):
                p_["p_" + adjust] = adj
                p_["p_adjusted"] = adj
        out.append({"factor": _display(ds, fac), "weights": "equal (emmeans default)", "means": means,
                    "pairwise": pairs, "adjustment": _ADJUST_TEXT[adjust], "adjust": adjust})
    return out


def bonferroni(ps: Sequence[float]) -> list[float]:
    """Bonferroni adjusted p values (as R p.adjust(method = "bonferroni")): min(1, n p)."""
    n = len(ps)
    return [min(1.0, n * p) for p in ps]


def holm(ps: Sequence[float]) -> list[float]:
    """Holm step-down adjusted p values (as R p.adjust(method = "holm"))."""
    n = len(ps)
    order = sorted(range(n), key=lambda i: ps[i])
    adj = [0.0] * n
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (n - rank) * ps[i]))
        adj[i] = run
    return adj


REL_TOL = 1e-9    # precision-aware decision boundary relative to alpha (as analysis.margin)


def _margin_opt(spec: MIAnalysisSpec, key: str) -> Any:
    """A margin-route option as the production analysis applies it (v1.5.1 SX151-FIX2-AF2): the stated value, else
    the production Option default that prepare()'s validation gave the R fit (lower / upper / margin 0.0, alpha 0.05,
    direction 'unstated'), so the pooled margin test never reads a different value than the per-imputation fits nor
    raises a KeyError for an omitted option."""
    v = spec.options.get(key)
    if v is not None:
        return v
    from ..analysis.builders import SPECS

    spec_obj = next((x for x in SPECS if x.key == spec.production_key), None)
    opt = next((o for o in (spec_obj.options if spec_obj else []) if o.key == key), None)
    return None if opt is None else opt.default


def _margin_invalid(spec: MIAnalysisSpec) -> dict[str, Any] | None:
    """The same refusals production prepare() gives (analysis/margin.py validation) for the options the pooled margin
    test reads, as a typed invalid result: an unknown production key, a non-numeric option, alpha outside the Option
    range, an unstated noninferiority direction, a zero noninferiority margin, or equivalence bounds not in order."""
    vals = {k: _margin_opt(spec, k) for k in ("alpha", "lower", "upper", "margin", "direction")}
    if vals["alpha"] is None:
        return {"status": "invalid", "reason": "analysis_input",
                "message": f"Unknown margin analysis {spec.production_key!r}: no pooled margin test."}
    try:
        alpha = float(vals["alpha"])
        num = {k: float(vals[k]) for k in (("lower", "upper") if spec.production_key == "equivalence_tost"
                                            else ("margin",))}
    except (TypeError, ValueError):
        return {"status": "invalid", "reason": "analysis_input",
                "message": "The margin test options must be numbers."}
    from ..analysis.margin import ALPHA

    if not (math.isfinite(alpha) and ALPHA.min <= alpha <= ALPHA.max) or not all(math.isfinite(v)
                                                                                  for v in num.values()):
        return {"status": "invalid", "reason": "analysis_input",
                "message": f"The margin test needs alpha in [{ALPHA.min:g}, {ALPHA.max:g}] (the analysis' own range) "
                           "and finite margins."}
    if spec.production_key == "equivalence_tost":
        if not num["lower"] < num["upper"]:
            return {"status": "invalid", "reason": "invalid_margin",
                    "message": "Invalid margin (invalid_margin): the lower equivalence margin must be below the upper "
                               "margin; bounds are never reordered or mirrored automatically."}
        return None
    if vals["direction"] not in ("higher_better", "lower_better"):
        return {"status": "invalid", "reason": "direction",
                "message": "State which direction is better before running a noninferiority test (no default)."}
    if num["margin"] == 0:
        return {"status": "invalid", "reason": "invalid_margin",
                "message": "Invalid margin (invalid_margin): a noninferiority margin of 0 is a one-sided superiority "
                           "test against 0. Enter the prespecified margin in outcome units."}
    return None


def margin_test(spec: MIAnalysisSpec, s: P.ScalarPool) -> dict[str, Any]:
    """TOST / noninferiority computed from the POOLED estimate, total variance and Barnard-Rubin df (component tests
    of the pooled effect; never a mean of per-imputation p values)."""
    if not s.ok:
        return {"status": s.status, "reason": s.reason}
    bad = _margin_invalid(spec)
    if bad is not None:
        return bad
    alpha = float(_margin_opt(spec, "alpha"))

    def decide(lp: float) -> str:
        p = math.exp(lp)
        if abs(p - alpha) <= REL_TOL * alpha:
            return "boundary"
        return "reject" if p < alpha else "not_rejected"

    crit = P.t_quantile(1.0 - alpha, s.df)
    ci = (s.qbar - crit * s.se, s.qbar + crit * s.se)
    if spec.production_key == "equivalence_tost":
        lo, hi = float(_margin_opt(spec, "lower")), float(_margin_opt(spec, "upper"))
        lpl = P.log_p_t((s.qbar - lo) / s.se, s.df, "greater")
        lpu = P.log_p_t((s.qbar - hi) / s.se, s.df, "less")
        dl, du = decide(lpl), decide(lpu)
        eq = dl == "reject" and du == "reject"
        return {"status": "ok", "test": "TOST", "lower_margin": lo, "upper_margin": hi, "alpha": alpha,
                "log_p_lower": lpl, "log_p_upper": lpu, "p_lower": math.exp(lpl), "p_upper": math.exp(lpu),
                "p_tost": math.exp(max(lpl, lpu)), "ci_level": 1 - 2 * alpha, "ci_low": P._inf(ci[0]),
                "ci_high": P._inf(ci[1]), "lower_test": dl, "upper_test": du, "equivalent": eq,
                "decision": "equivalence demonstrated (both one-sided pooled tests reject)" if eq else
                "equivalence not demonstrated"}
    margin = float(_margin_opt(spec, "margin"))
    direction = _margin_opt(spec, "direction")
    higher = direction == "higher_better"
    lp = P.log_p_t((s.qbar - margin) / s.se, s.df, "greater" if higher else "less")
    d = decide(lp)
    bound = ci[0] if higher else ci[1]
    return {"status": "ok", "test": "noninferiority", "margin": margin, "direction": "higher_better" if higher else
            "lower_better", "alpha": alpha, "log_p": lp, "p": math.exp(lp), "bound_level": 1 - alpha,
            "decision_bound": P._inf(bound), "noninferior": d == "reject", "result": d,
            "decision": "noninferiority demonstrated" if d == "reject" else
            "noninferiority not demonstrated (not evidence of inferiority)"}


def complete_case(worker: Any, ds: Any, spec: MIAnalysisSpec, *, workdir: str | Path | None = None,
                  timeout: float = 600.0) -> dict[str, Any]:
    """Complete-case comparator (M11): the SAME production body and extraction on the original analysis view, whose
    complete-case step (sx_complete) keeps only the rows complete on the analysis variables - a DIFFERENT sample from
    the pooled analysis (reported with both sizes). Single-fit inference: t on the complete-data df, or z."""
    try:
        prep = prepare(ds, spec, None)
    except RouteRefusal as r:
        return _refused(r.status, r.reason, r.message, r.capability_id, spec=spec.to_dict(), kind="complete_case")
    key = spec.production_key
    names, frames = prep["names"], prep["frames"]
    tmp = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="sx_cc_"))
    tmp.mkdir(parents=True, exist_ok=True)
    csv_path = tmp / "sx_cc_view.csv"
    _write_long(frames, ds, names, csv_path)
    script = build_script(ds, spec, prep["body"], names, csv_path.as_posix(), 1, _EXTRACT[key], key in _INFINITE_DF,
                          _df_rule(spec))
    from ..rbridge.worker import RScriptError

    try:
        resp = worker.run(script, packages=list(prep["spec_obj"].packages), timeout=timeout, isolate=True)
    except RScriptError as e:
        return _refused("failed", "r_error", f"R error: {e}", spec=spec.to_dict(), kind="complete_case", script=script)
    f = _as_list(resp.result.get("fits"))[0]
    rec: dict[str, Any] = {"schema": RESULT_SCHEMA, "kind": "complete_case", "production_key": key,
                           "spec": spec.to_dict(), "script": script, "level": spec.level,
                           "sample": {"rows_in_view": int(len(frames[0])),
                                      "complete_cases": int(frames[0].dropna().shape[0])},
                           "label": "Complete-case analysis: only rows complete on every analysis variable; a "
                                    "different (possibly selected) sample from the multiple-imputation analysis, not "
                                    "the same population without qualification."}
    if f.get("status") != "ok":
        rec.update(status="failed", reason="fit_failed", message=_display(ds, str(f.get("error", ""))))
        return rec
    kind = _EXTRACT[key][0]
    names_ = {"ttest": [_EXTRACT[key][1]], "cor": ["r"], "prop": ["proportion"], "margin": ["difference"]}.get(
        kind) or [str(t) for t in _as_list(f.get("terms"))]
    est = [v if (v := _fnum(x)) is not None else math.nan for x in _as_list(f.get("est"))]
    V = [[v if (v := _fnum(y)) is not None else math.nan for y in _as_list(r)] for r in _as_list(f.get("V"))]
    if _fnum(f.get("df_com")) is None:
        rec.update(status="nonestimable", reason="nonfinite", message="The complete-data df is not available from R "
                   "(NA): no complete-case inference.")
        return rec
    dfc = _df(f.get("df_com"))
    alt = alternative_of(spec)
    null = prep_null(spec) if key == "t_one_sample" else 0.0
    if key == "prop_one":
        p0 = float(spec.options.get("p0", 0.5))
        null = math.log(p0 / (1 - p0))
    scale, ratio = _SCALE.get(key, ("identity", None))
    crit = P.t_quantile(1 - (1 - spec.level) / 2 if alt == "two.sided" else spec.level, dfc)
    terms = []
    for j, t in enumerate(names_):
        if not (j < len(est) and j < len(V) and j < len(V[j]) and math.isfinite(est[j]) and math.isfinite(V[j][j])
                and V[j][j] > 0):
            terms.append({"term": _display(ds, t), "term_r": t, "status": "nonestimable", "reason": "nonfinite"})
            continue
        se = math.sqrt(V[j][j])
        stat = (est[j] - null) / se
        lp = P.log_p_t(stat, dfc, alt)
        lo = est[j] - crit * se if alt != "less" else -math.inf
        hi = est[j] + crit * se if alt != "greater" else math.inf
        e = {"term": _display(ds, t), "term_r": t, "status": "ok", "estimate": est[j], "se": se, "df": P._inf(dfc),
             "stat": stat, "log_p": lp, "p": math.exp(lp), "ci_low": lo, "ci_high": hi}
        if key in _ALT_KEYS:
            e.update(alternative=alt, null=null, interval=interval_label(alt, spec.level))
        if ratio:
            e["ratio"] = _transform(scale, ratio, P.ScalarPool(status="ok", qbar=est[j], ci_low=e["ci_low"],
                                                                ci_high=e["ci_high"]))
        terms.append(e)
    rec.update(status="ok", n=f.get("n"), df_com=P._inf(dfc), terms=terms, scale=scale,
               warnings=[_display(ds, str(w)) for w in _as_list(f.get("warnings"))])
    if key in _ALT_KEYS:
        rec["alternative"] = alt
    rec["sample"]["analysed"] = f.get("n")
    if spec.has_custom() and kind in ("coef", "coef_V", "clm", "multinom"):
        # v1.6.0 I07: the same custom contrasts on the complete cases (single-fit t / z; a different sample)
        from . import contrasts as C

        rec["schema"] = RESULT_SCHEMA_V11
        try:
            cs, _js, adj = C.normalize(spec.contrast_specs, spec.joint_specs, spec.contrast_adjust, spec.level)
        except Exception as e:  # noqa: BLE001 - validated before the pooled run; a refusal is recorded, never raised
            rec["custom_contrasts"] = [{"status": "refused", "reason": str(e)}]
            return rec
        keep = [j for j, t in enumerate(names_) if not (key == "ancova" and t == "(Intercept)")]
        Vm = np.asarray([[V[a][b] for b in keep] for a in keep], dtype=float)
        rec["custom_contrasts"] = C.complete_case([est[j] for j in keep], Vm, dfc, [names_[j] for j in keep],
                                                  [_display(ds, names_[j]) for j in keep], cs, adj, spec.level)
    elif spec.has_custom():
        rec["schema"] = RESULT_SCHEMA_V11
    return rec


def check_grid(ds: Any, spec: MIAnalysisSpec, names: Sequence[str]) -> None:
    """MI-R17 grid validation (before R): only coefficient routes; every model predictor (and the exposure) given an
    explicit finite value / valid category in every row; nothing data-dependent (no 'mean', no missing value)."""
    if spec.production_key not in PRED_KEYS:
        raise RouteRefusal("refused", "prediction_route", "Pooled predictions (MI-R17) are available only for linear, "
                           "logistic and log-link count / Gamma regressions; not for this analysis.",
                           "mi.plot.pooled_prediction_band")
    preds = [n for slot in ("predictors", "nonlinear", "exposure") for n in spec.variables.get(slot, [])]
    for i, row in enumerate(spec.prediction_grid, start=1):
        missing = [n for n in preds if n not in row]
        if missing:
            raise RouteRefusal("refused", "prediction_grid", f"Prediction grid row {i} gives no value for "
                               f"{', '.join(missing)}: every predictor needs an explicit value (no data-dependent "
                               "defaults such as means of completed data).")
        for n, x in row.items():
            if n not in preds:
                raise RouteRefusal("refused", "prediction_grid", f"Prediction grid row {i}: {n} is not a predictor.")
            v = ds.var(n)
            if v.is_categorical:
                if x not in ds.levels(n):
                    raise RouteRefusal("refused", "prediction_grid", f"Prediction grid row {i}: {x!r} is not a "
                                       f"category of {v.display_name} (stale grid?).")
            elif not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(float(x)):
                raise RouteRefusal("refused", "prediction_grid", f"Prediction grid row {i}: {n} must be a finite "
                                   "number.")
            elif n in spec.variables.get("exposure", []) and not float(x) > 0:
                raise RouteRefusal("refused", "prediction_grid", f"Prediction grid row {i}: the exposure must be > 0.")


def predictions(ds: Any, spec: MIAnalysisSpec, fits: list[dict[str, Any]], vp: P.VectorPool
                ) -> list[dict[str, Any]] | str:
    """Pooled linear predictor x0'beta per grid row from the SAME per-imputation coefficients and covariances
    (within-imputation variance x0'U_i x0), on the link scale; the offset log(exposure) is added as a constant; bounds
    on the response scale are the inverse link of the pooled link-scale bounds."""
    first = fits[0].get("pred")
    for i, f in enumerate(fits[1:], start=2):
        if f.get("pred") != first:
            return f"Completed dataset {i} builds different design rows for the prediction grid (coding differs)."
    if not isinstance(first, dict):
        return "The prediction grid could not be evaluated."
    coef = [str(c) for c in _as_list(first["coef"])]
    if sorted(coef) != sorted(vp.terms):
        return "The prediction design columns do not match the pooled coefficients."
    order = [coef.index(t) for t in vp.terms]
    X = [[float(x) for x in _as_list(r)] for r in _as_list(first["X"])]
    off = [float(x) for x in _as_list(first.get("offset"))] if first.get("offset") is not None else [0.0] * len(X)
    link = _LINK.get(spec.production_key, "log")
    inv = {"identity": (lambda x: x), "logit": (lambda x: 1.0 / (1.0 + math.exp(-x)) if x >= 0 else
                                                math.exp(x) / (1.0 + math.exp(x))),
           "log": (lambda x: _exp(x))}[link]
    out = []
    for row, x, o in zip(spec.prediction_grid, X, off):
        s = P.contrast(vp, np.asarray(x)[order])
        rec = {"values": dict(row), "link": link, "offset": o, **s.to_dict()}
        if s.ok:
            lo = s.ci_low + o
            hi = s.ci_high + o
            rec["link_estimate"] = s.qbar + o
            over: list[str] = []

            def resp(v: float, name: str) -> Any:
                # unbounded link-scale ends: identity -> -inf / inf, logit -> 0 / 1 (a probability), log -> 0 / Inf
                if v == -math.inf:
                    return -math.inf if link == "identity" else 0.0
                if v == math.inf:
                    return 1.0 if link == "logit" else math.inf
                r = inv(v)
                if link == "log":
                    r, overflow = r
                    if overflow:
                        over.append(name)
                return r

            rec["response"] = {"estimate": resp(s.qbar + o, "estimate"), "ci_low": resp(lo, "ci_low"),
                               "ci_high": resp(hi, "ci_high"),
                               "method": "inverse link of the pooled link-scale estimate and bounds (never an "
                                         "average of per-imputation predicted values or intervals)"}
            if over:
                rec["response"].update(_overflow_note(over, "log (link)"))
        out.append(rec)
    return out
