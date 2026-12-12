"""Standardized effect library (W1.06; Milestone A section 7 / D06 / X03; owner decision A-06).

One catalogue entry per approved effect, grouped by effect / estimand (not by software label). Each entry states its
explicit definition, the hypothesis or estimand it answers, its signed direction (or that it is nondirectional), null,
scale, denominator, bias correction and confidence-interval method / scale / status. An interval whose method is not
established for a configuration is never invented: the entry carries the reason (A annex section 7).

`typed_effect` turns one estimate (and interval) from a result table into the typed effect record used by
core.typed_result. It enforces the library's invariants and refuses (EffectError) what would misrepresent an effect:

  - a negative unbiased estimate (omega^2, epsilon^2) is kept as computed and labelled, never truncated at 0;
  - ratio effects (null 1) carry their interval on the log scale it was computed on, endpoints exponentiated; a ratio
    estimate <= 0 or an interval that does not contain the estimate is refused;
  - a correlation interval from Fisher's z carries its z-scale endpoints;
  - an unavailable interval always carries a reason; no universal small / medium / large label is attached.

Historical effects (computed by earlier versions with other conventions) are read through the versioned adapter
`HISTORICAL`: a result keeps the effect definitions it was computed with (never relabelled as the current method).

This module has no dependency on the registry (the registry imports the catalogue from here).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping

from statexplore.core import typed_math as tm

EFFECT_LIBRARY_VERSION = 1


class FeatureStatus(str, Enum):
    PROPOSED = "proposed"
    IMPLEMENTED_UNVERIFIED = "implemented_unverified"
    VERIFIED_SUPPORTED = "verified_supported"
    UNSUPPORTED = "unsupported"
    RETAINED_LEGACY = "retained_legacy"


_CI_OFFERED = (FeatureStatus.IMPLEMENTED_UNVERIFIED, FeatureStatus.VERIFIED_SUPPORTED, FeatureStatus.RETAINED_LEGACY)
CI_SCALES = ("direct", "log", "fisher_z", "noncentral_t", "noncentral_f", "none")


class EffectError(ValueError):
    """An effect value that the library cannot type without misrepresenting it."""


@dataclass(frozen=True)
class EffectDef:
    measure: str              # label exactly as the builder writes it in its result table
    estimand: str             # explicit definition (what is estimated)
    denominator: str
    orientation: str          # signed direction ("first minus second") or "nondirectional"
    ci_method: str
    ci_status: FeatureStatus  # an interval whose method is not yet established is never advertised as verified
    effect_id: str = ""
    hypothesis: str = ""      # the hypothesis / contrast / estimand the effect belongs to
    signed: bool = True
    null: float = 0.0         # ratio effects: 1
    scale: str = ""           # standardized mean difference | proportion of variance | correlation | ratio | ...
    correction: str = "none"
    ci_scale: str = "direct"  # the scale the interval is computed on (endpoints transformed back)
    ci_reason: str = ""       # why no interval (required when the interval is not offered)
    bounds: tuple[float | None, float | None] = (None, None)   # parameter space
    negative_estimate_possible: bool = False   # unbiased estimators (omega^2, epsilon^2) can be < 0
    limitations: tuple[str, ...] = ()
    version: int = 1

    def __post_init__(self) -> None:
        if self.ci_scale not in CI_SCALES:
            raise EffectError(f"{self.effect_id}: unknown interval scale {self.ci_scale!r}")
        if self.ci_status not in _CI_OFFERED and not self.ci_reason and self.effect_id:
            raise EffectError(f"{self.effect_id}: an interval that is not offered needs a reason")
        if self.scale == "ratio" and self.null != 1.0:
            raise EffectError(f"{self.effect_id}: a ratio effect has null 1")


_U = FeatureStatus.IMPLEMENTED_UNVERIFIED
_NO_CI = FeatureStatus.UNSUPPORTED
NCT_EXACT = "exact noncentral-t inversion (numerically integrated CDF), d limits = ncp limits x sqrt(1/n terms); g = d x J"
LEGACY_D_G_CI = ("effectsize 1.0.3 optim() inversion of qt(ncp = ) (results before W0-D14): inaccurate when a bound's "
                 "noncentrality exceeds about 37.6")
_HEDGES = "Hedges' exact gamma-ratio correction J(df) = Gamma(df/2) / (sqrt(df/2) Gamma((df-1)/2)); undefined for df <= 1"
_NO_THRESHOLDS = "no small / medium / large label: magnitude must be judged in context, not by a universal threshold"
_SMD = "standardized mean difference"
_VAR = "proportion of variance"


def _e(effect_id: str, measure: str, estimand: str, denominator: str, orientation: str, ci_method: str,
       ci_status: FeatureStatus, **kw: Any) -> EffectDef:
    return EffectDef(measure, estimand, denominator, orientation, ci_method, ci_status, effect_id=effect_id, **kw)


_LIST = [
    # ---- C01-C04 standardized mean differences (W0-D14 exact noncentral-t intervals)
    _e("smd.d.one_sample", "Cohen's d", "(mean - test value) / SD", "sample SD", "mean minus test value",
       NCT_EXACT + " (df = n - 1)", _U, hypothesis="population mean vs test value mu", scale=_SMD,
       ci_scale="noncentral_t"),
    _e("smd.g.one_sample", "Hedges' g", "d x J(n - 1), J = exact gamma-ratio correction", "sample SD",
       "mean minus test value", NCT_EXACT + " (df = n - 1)", _U, hypothesis="population mean vs test value mu",
       scale=_SMD, correction=_HEDGES, ci_scale="noncentral_t"),
    _e("smd.d.pooled", "Cohen's d", "mean difference / pooled SD", "pooled SD", "first minus second level",
       NCT_EXACT + " (Student t, df = n1 + n2 - 2)", _U, hypothesis="mean(level 1) - mean(level 2), equal variances",
       scale=_SMD, ci_scale="noncentral_t"),
    _e("smd.g.pooled", "Hedges' g", "d x J(n1 + n2 - 2), J = exact gamma-ratio correction", "pooled SD",
       "first minus second level", NCT_EXACT + " (Student t, df = n1 + n2 - 2)", _U,
       hypothesis="mean(level 1) - mean(level 2), equal variances", scale=_SMD, correction=_HEDGES,
       ci_scale="noncentral_t"),
    # C03: the Welch standardized effect is its own estimand (unpooled RMS SD), never the pooled d re-labelled; its
    # interval method is not established (A annex C03), so the interval is PROPOSED, with the reason
    _e("smd.d.unpooled", "Cohen's d", "mean difference / unpooled (average) SD", "sqrt((s1^2 + s2^2) / 2)",
       "first minus second level", NCT_EXACT + " (Welch t and Welch df; effectsize convention)",
       FeatureStatus.PROPOSED, hypothesis="mean(level 1) - mean(level 2), unequal variances (Welch)", scale=_SMD,
       ci_scale="noncentral_t",
       ci_reason="the unpooled d interval is not an established method (A annex C03): shown, typed proposed"),
    _e("smd.g.unpooled", "Hedges' g", "unpooled d x J(Welch df)", "sqrt((s1^2 + s2^2) / 2)",
       "first minus second level", NCT_EXACT + " (Welch t and Welch df; effectsize convention)",
       FeatureStatus.PROPOSED, hypothesis="mean(level 1) - mean(level 2), unequal variances (Welch)", scale=_SMD,
       correction=_HEDGES + " at the Welch df", ci_scale="noncentral_t",
       ci_reason="the unpooled g interval is not an established method (A annex C03): shown, typed proposed"),
    _e("smd.dz.paired", "Cohen's d_z", "mean(d) / sd(d), d = first - second", "SD of the paired differences",
       "first minus second", "exact noncentral-t inversion (owner decision W0-Q01)", _U,
       hypothesis="mean of paired differences (complete pairs)", scale=_SMD, ci_scale="noncentral_t",
       limitations=("d_z standardizes by the SD of the differences: it is not comparable with an independent-groups d",)),
    # ---- C05 one-way ANOVA (PF026 / PF037 anchors)
    _e("var.eta2.oneway", "eta squared", "SS_effect / SS_total", "SS_total", "nondirectional", "noncentral F "
       "inversion of the observed F (two-sided, level conf): lambda bounds -> lambda / (lambda + N) (PF026 convention)",
       _U, hypothesis="omnibus one-way F (all group means equal)", signed=False, scale=_VAR, ci_scale="noncentral_f",
       bounds=(0.0, 1.0), limitations=(_NO_THRESHOLDS, "eta squared is positively biased in small samples")),
    _e("var.omega2.oneway", "omega squared", "(SS_effect - df_effect x MSE) / (SS_total + MSE)", "SS_total + MSE",
       "nondirectional", "none", _NO_CI, hypothesis="omnibus one-way F (all group means equal)", signed=False,
       scale=_VAR, correction="bias-corrected (omega)", ci_scale="none", negative_estimate_possible=True,
       bounds=(0.0, 1.0), ci_reason="no omega squared interval convention is anchored in the approved references",
       limitations=(_NO_THRESHOLDS,)),
    # ---- C06 Welch ANOVA: the inherited effectsize eta^2 from the Welch F (approximate; retained, labelled)
    _e("var.eta2.welch_approx", "eta squared (approximation)", "effectsize::effectsize(oneway.test) eta^2 from the "
       "Welch F and its df (F df1 / (F df1 + df2))", "derived from the Welch F, not sums of squares",
       "nondirectional", "effectsize noncentral F interval (one-sided default of effectsize; retained as computed)",
       FeatureStatus.RETAINED_LEGACY, hypothesis="Welch omnibus F (all group means equal, unequal variances)",
       signed=False, scale=_VAR, ci_scale="noncentral_f", bounds=(0.0, 1.0),
       limitations=("approximate F-derived effect, not an ordinary eta^2; no omega^2 is derived from a Welch F (A annex "
                    "C06)", _NO_THRESHOLDS)),
    # ---- C07 / C08 / C09 ANOVA term effects (afex): bound to the term's tested hypothesis (SS type, error stratum)
    _e("var.partial_eta2", "partial eta squared", "SS_term / (SS_term + SS_error) of the term's tested hypothesis",
       "SS_term + SS_error (the term's error stratum)", "nondirectional", "none", _NO_CI,
       hypothesis="the ANOVA term test as computed (SS type and error stratum of the result)", signed=False,
       scale=_VAR, ci_scale="none", bounds=(0.0, 1.0),
       ci_reason="no partial eta squared interval convention is anchored in the approved references",
       limitations=("partial eta squared is not total variance explained and not a change in R2", _NO_THRESHOLDS)),
    _e("var.generalized_eta2", "generalized eta squared", "SS_term / (SS_term + sum of SS of every error stratum and "
       "of measured (observed) factors); afex ges with every factor treated as manipulated (observed = none)",
       "SS_term + all error SS", "nondirectional", "none", _NO_CI,
       hypothesis="the ANOVA term test as computed", signed=False, scale=_VAR, ci_scale="none", bounds=(0.0, 1.0),
       ci_reason="no generalized eta squared interval convention is anchored in the approved references",
       limitations=("valid only when no factor is a measured (observed) variable: StatExplore declares none",
                    _NO_THRESHOLDS)),
    # ---- C06 / C10 raw contrasts
    _e("diff.emm_pairwise", "estimated marginal mean difference", "EMM(earlier level) - EMM(later level) from the "
       "fitted ANOVA model", "none (raw units)", "earlier level minus later level (factor order)",
       "emmeans t interval on the model df; adjusted ('simultaneous') or unadjusted exactly as the table notes state",
       _U, hypothesis="pairwise contrast of estimated marginal means", scale="raw mean difference"),
    _e("diff.welch_pairwise", "Welch mean difference", "mean(first group) - mean(second group)", "none (raw units)",
       "first minus second group", "Welch t interval per comparison (unadjusted)", _U,
       hypothesis="pairwise Welch t test of two original groups", scale="raw mean difference"),
    # ---- C11 / C12 regression
    _e("coef.ols", "regression coefficient", "OLS coefficient B (change in the mean outcome per unit / vs the "
       "reference level, other terms fixed)", "none (outcome units per predictor unit)",
       "per unit increase / level minus reference level", "t interval on the residual df (stats::confint)", _U,
       hypothesis="H0: B = 0 (Wald t)", scale="raw coefficient"),
    _e("coef.conditional_slope", "conditional slope", "slope of the focal predictor at a value / level of the moderator "
       "(emmeans::emtrends on the fitted interaction model), other predictors at their means / averaged over levels",
       "none (outcome units per predictor unit)", "per unit increase at the stated moderator value",
       "emmeans t interval on the residual df, unadjusted per moderator value", _U,
       hypothesis="H0: conditional slope = 0 (t, unadjusted)", scale="raw coefficient"),
    _e("coef.std_beta", "standardized coefficient (refit)", "coefficient of the model refitted on z-scored "
       "variables (effectsize::standardize_parameters, method refit)", "SD of outcome / SD of predictor",
       "per SD increase", "none", _NO_CI, hypothesis="same terms as the original fit, on standardized variables",
       scale="standardized coefficient", ci_scale="none",
       ci_reason="the refit interval is not reported (only the estimate is shown)",
       limitations=("a different fit identity from the original model (refit on standardized data)",
                    "with interactions or factors the standardized coefficients are not simple per-SD effects")),
    _e("var.r2", "R2", "1 - RSS / TSS of the fitted OLS model", "TSS", "nondirectional", "none", _NO_CI,
       hypothesis="overall F test of the model", signed=False, scale=_VAR, ci_scale="none", bounds=(0.0, 1.0),
       ci_reason="no R2 interval convention is anchored in the approved references", limitations=(_NO_THRESHOLDS,)),
    _e("var.adj_r2", "adjusted R2", "1 - (1 - R2)(n - 1) / (n - p - 1)", "TSS / (n - 1)", "nondirectional", "none",
       _NO_CI, hypothesis="overall F test of the model", signed=False, scale=_VAR, ci_scale="none",
       negative_estimate_possible=True, bounds=(0.0, 1.0),
       ci_reason="no adjusted R2 interval convention is anchored in the approved references"),
    _e("var.delta_r2", "R2 change", "R2(step) - R2(previous step), same rows", "TSS", "nondirectional", "none",
       _NO_CI, hypothesis="F-change of the added block (nested, same sample)", signed=False, scale=_VAR,
       ci_scale="none", bounds=(0.0, 1.0), ci_reason="no R2-change interval convention is anchored"),
    _e("var.partial_r2_step", "partial R2 of the added block", "(RSS_previous - RSS_step) / RSS_previous",
       "RSS of the previous step", "nondirectional", "none", _NO_CI,
       hypothesis="F-change of the added block (nested, same sample)", signed=False, scale=_VAR, ci_scale="none",
       bounds=(0.0, 1.0), ci_reason="no partial R2 interval convention is anchored",
       limitations=("not the change in R2 (different denominator)",)),
    _e("f2.incremental", "incremental f2", "(R2_step - R2_previous) / (1 - R2_step)", "1 - R2 of the step",
       "nondirectional", "none", _NO_CI, hypothesis="F-change of the added block (nested, same sample)",
       signed=False, scale="signal-to-noise ratio", ci_scale="none", bounds=(0.0, None),
       ci_reason="no f2 interval convention is anchored",
       limitations=("incremental for the added block; equals the global f2 = R2 / (1 - R2) only for the first step",)),
    # ---- C15-C18 correlations
    _e("cor.pearson", "Pearson r", "Pearson product-moment correlation of complete pairs", "SD(x) SD(y)",
       "positive = both increase together", "Fisher z: tanh(atanh(r) +- z_crit / sqrt(n - 3)) (stats::cor.test)",
       _U, hypothesis="H0: rho = 0 (t on n - 2 df)", scale="correlation", ci_scale="fisher_z", bounds=(-1.0, 1.0),
       limitations=("no interval at |r| = 1 (Fisher z is infinite)",)),
    _e("cor.spearman", "Spearman rho", "Pearson correlation of the average ranks", "SD of the ranks",
       "positive = monotone increasing", "none", _NO_CI, hypothesis="H0: no monotone association",
       scale="rank correlation", ci_scale="none", bounds=(-1.0, 1.0),
       ci_reason="no validated rank-correlation interval (A annex C16): a Pearson interval is not relabelled"),
    _e("cor.kendall_tau_b", "Kendall tau-b", "(concordant - discordant) / sqrt((n0 - n1)(n0 - n2)), tie-corrected",
       "tie-corrected pair counts", "positive = concordant pairs dominate", "none", _NO_CI,
       hypothesis="H0: no monotone association", scale="rank correlation", ci_scale="none", bounds=(-1.0, 1.0),
       ci_reason="no validated Kendall tau-b interval (A annex C18)"),
    _e("cor.partial_pearson", "partial Pearson r", "correlation of the residuals of x and y on the k control "
       "variables (common complete rows)", "residual SDs", "positive = both increase together, controls fixed",
       "Fisher z with n - 3 - k: tanh(atanh(r) +- z_crit / sqrt(n - 3 - k))", _U,
       hypothesis="H0: partial rho = 0 (t on n - 2 - k df)", scale="correlation", ci_scale="fisher_z",
       bounds=(-1.0, 1.0), limitations=("no interval when n - 3 - k <= 0 or |r| = 1",)),
    _e("cor.partial_spearman", "partial Spearman rho", "partial correlation of the ranks (ppcor: every variable "
       "ranked, then the Pearson partial correlation of the ranks)", "residual SDs of the ranks",
       "positive = monotone increasing, controls fixed", "none", _NO_CI,
       hypothesis="H0: partial rank correlation = 0", scale="rank correlation", ci_scale="none", bounds=(-1.0, 1.0),
       ci_reason="no validated partial Spearman interval (A annex C17)"),
    # ---- C40-C42 logit-family ratios (null 1; intervals computed on the log scale, endpoints exponentiated)
    _e("ratio.or.logistic", "odds ratio", "exp(B): odds of the modelled event per unit / vs the reference level",
       "odds of the event at the reference", "> 1: the event is more likely", "profile likelihood on the log-odds "
       "scale (stats::confint), Wald if profiling fails (labelled per result); endpoints exponentiated", _U, null=1.0,
       hypothesis="H0: B = 0 (Wald z); OR = 1", scale="ratio", ci_scale="log", bounds=(0.0, None),
       limitations=("an odds ratio is not a risk ratio", "separated (infinite) terms are not estimable")),
    _e("ratio.cumulative_or", "cumulative odds ratio", "exp(B) of the cumulative logit model logit P(Y <= j) = "
       "theta_j - x'B (ordinal::clm)", "cumulative odds at the reference", "> 1: higher categories more likely",
       "Wald on the log-odds scale, endpoints exponentiated", _U, null=1.0, hypothesis="H0: B = 0 (Wald z)",
       scale="ratio", ci_scale="log", bounds=(0.0, None),
       limitations=("one ratio for every cut-point only under proportional odds",)),
    _e("ratio.rrr.multinomial", "relative risk ratio", "exp(B): odds of a category vs the reference category per unit "
       "/ vs the reference level (nnet::multinom)", "odds of the reference category",
       "> 1: the category becomes more likely than the reference", "Wald on the log scale (Hessian), endpoints "
       "exponentiated", _U, null=1.0, hypothesis="H0: B = 0 for that category (Wald z)", scale="ratio",
       ci_scale="log", bounds=(0.0, None),
       limitations=("category-specific; not a ratio of marginal event probabilities",)),
    _e("pseudo_r2.mcfadden", "McFadden R2", "1 - logLik(model) / logLik(intercept-only)", "null log-likelihood",
       "nondirectional", "none", _NO_CI, hypothesis="likelihood-ratio test of the model", signed=False,
       scale="pseudo-R2", ci_scale="none", bounds=(0.0, 1.0), ci_reason="no pseudo-R2 interval is offered",
       limitations=("a pseudo-R2 is not an ordinary R2",)),
    _e("pseudo_r2.tjur", "Tjur R2", "mean fitted P(event | event) - mean fitted P(event | no event)",
       "none (probability difference)", "nondirectional", "none", _NO_CI,
       hypothesis="discrimination of the binary model", signed=False, scale="pseudo-R2", ci_scale="none",
       bounds=(-1.0, 1.0), ci_reason="no pseudo-R2 interval is offered", limitations=("binary outcomes only",)),
    # ---- 2 x 2 / two-proportion effects (C20, C27 assoc_2x2; inherited conventions; PF022 / PF026 anchors). Catalogued
    # with their definitions; their typed result adapters belong to W1.03 / W1.08 and are not built here.
    _e("diff.risk_difference", "risk difference", "P(event | exposed / first) - P(event | comparison / second)",
       "none (probability scale)", "exposed (first) minus comparison (second)", "Wald (unpooled) and Newcombe hybrid "
       "score, separately labelled", _U, hypothesis="equal event probabilities", scale="probability difference",
       bounds=(-1.0, 1.0)),
    _e("ratio.risk_ratio", "risk ratio", "P(event | exposed) / P(event | comparison)", "P(event | comparison)",
       "> 1: the event is more likely when exposed", "Katz log interval: exp(log RR +- z sqrt(1/a - 1/n1 + 1/c - 1/n2))",
       _U, null=1.0, hypothesis="equal event probabilities", scale="ratio", ci_scale="log", bounds=(0.0, None),
       limitations=("a zero cell makes it undefined: typed unavailable, no automatic 0.5 correction",)),
    _e("ratio.odds_ratio.woolf", "odds ratio (cross-product)", "ad / bc", "odds of the event in the comparison group",
       "> 1: higher odds when exposed", "Woolf log interval: exp(log OR +- z sqrt(1/a + 1/b + 1/c + 1/d))", _U,
       null=1.0, hypothesis="independence of exposure and event", scale="ratio", ci_scale="log", bounds=(0.0, None),
       limitations=("a zero cell makes it undefined unless the explicit Haldane-Anscombe option is chosen",)),
    _e("ratio.odds_ratio.conditional", "odds ratio (conditional MLE, Fisher)", "conditional maximum-likelihood odds "
       "ratio of the noncentral hypergeometric distribution (stats::fisher.test)", "noncentral hypergeometric",
       "> 1: higher odds when exposed", "exact conditional interval (stats::fisher.test), inverted on the log-odds "
       "scale", _U, null=1.0, hypothesis="independence (conditional on the margins)", scale="ratio", ci_scale="log",
       bounds=(0.0, None), limitations=("not the cross-product odds ratio",)),
    _e("assoc.phi", "phi", "(ad - bc) / sqrt(row and column margin products)", "sqrt of the margin products",
       "sign follows the table orientation", "none", _NO_CI, hypothesis="independence (2 x 2)",
       scale="association", ci_scale="none", bounds=(-1.0, 1.0), ci_reason="no phi interval is offered"),
    _e("assoc.cramer_v", "Cramer's V", "sqrt(X2 / (n (min(r, c) - 1)))", "n (min(r, c) - 1)", "nondirectional",
       "none", _NO_CI, signed=False, hypothesis="independence (r x c)", scale="association", ci_scale="none",
       bounds=(0.0, 1.0), ci_reason="no Cramer's V interval is offered"),
    # ---- C43-C46 GLM ratios (W1.05; log link): Wald interval on the log scale, exponentiated
    _e("ratio.rate_ratio.glm", "rate / count ratio", "exp(B) of a log-link count model (rate ratio with an exposure "
       "offset)", "expected count (rate) at the reference", "> 1: higher expected count / rate",
       "Wald on the log scale (z for Poisson / NB2, t on the residual df for quasi-Poisson), exponentiated", _U,
       null=1.0, hypothesis="H0: B = 0", scale="ratio", ci_scale="log", bounds=(0.0, None)),
    _e("ratio.mean_ratio.gamma", "mean ratio", "exp(B) of the Gamma log-link model", "expected mean at the reference",
       "> 1: higher expected mean", "Wald t on the residual df (Pearson scale), log scale, exponentiated", _U,
       null=1.0, hypothesis="H0: B = 0", scale="ratio", ci_scale="log", bounds=(0.0, None),
       limitations=("not an incidence rate ratio",)),
    # ---- C25 McNemar (A annex: paired RD = (b - c) / n, matched OR = b / c where valid; no verified intervals)
    _e("diff.paired_risk_difference", "Paired risk difference", "(b - c) / n = P(event, first) - P(event, second), "
       "b = event at the first measurement only", "n complete pairs", "first minus second", "none", _NO_CI,
       hypothesis="P(event, first) = P(event, second) (McNemar)", scale="probability difference", ci_scale="none",
       bounds=(-1.0, 1.0), ci_reason="no verified interval for the paired risk difference (A annex C25)"),
    _e("ratio.matched_or", "Matched odds ratio", "b / c (conditional odds ratio of the discordant pairs)", "c",
       "> 1: the event is more frequent at the first measurement", "none", _NO_CI, null=1.0,
       hypothesis="P(event, first) = P(event, second) (McNemar)", scale="ratio", ci_scale="none", bounds=(0.0, None),
       ci_reason="no verified interval for the matched odds ratio (A annex C25)",
       limitations=("undefined when c = 0 (typed not estimable)",)),
    # ---- C28 / C29 sign tests (A annex: positive-sign probability among nonzero differences, exact CI)
    _e("prob.positive_sign", "Positive-sign probability", "#positive / #nonzero differences", "number of nonzero "
       "differences", "> 0.5: differences tend to be positive", "Clopper-Pearson exact (stats::binom.test), sides as "
       "the test's alternative", _U, null=0.5, hypothesis="P(difference > 0 | difference != 0) = 0.5",
       scale="probability", bounds=(0.0, 1.0),
       limitations=("not a median difference without further assumptions", "zero differences are excluded (counted)")),
    # ---- W1.03 categorical / rank effects (catalogued here; definitions unchanged from the W1.03 registry)
    _e("assoc.cohen_w", "Cohen's w", "sqrt(X2 / n)", "n", "nondirectional", "none", _U, signed=False,
       hypothesis="goodness of fit vs prespecified probabilities", scale="association", ci_scale="none",
       bounds=(0.0, None)),
    _e("rank.matched_rank_biserial", "Matched rank-biserial correlation", "(W+ - W-) / (W+ + W-) over nonzero "
       "differences", "W+ + W-", "positive = differences tend to be positive", "unavailable (no verified interval)",
       FeatureStatus.PROPOSED, hypothesis="symmetry of the paired / one-sample differences about 0",
       scale="rank correlation", ci_scale="none", bounds=(-1.0, 1.0),
       ci_reason="no verified interval for the matched rank-biserial correlation"),
    _e("rank.prob_superiority", "Probability of superiority", "U / (n1 n2)", "n1 n2", "first vs second",
       "unavailable", FeatureStatus.PROPOSED, hypothesis="P(first > second) + 0.5 P(first = second)",
       scale="probability", ci_scale="none", null=0.5, bounds=(0.0, 1.0),
       ci_reason="no verified interval for the probability of superiority"),
    _e("rank.rank_biserial", "Rank-biserial correlation (= Cliff's delta)", "2 U / (n1 n2) - 1", "n1 n2",
       "first vs second", "unavailable", FeatureStatus.PROPOSED, hypothesis="stochastic ordering of two groups",
       scale="rank correlation", ci_scale="none", bounds=(-1.0, 1.0),
       ci_reason="no verified interval for the rank-biserial correlation"),
    _e("rank.epsilon2_kw", "epsilon squared", "(H - k + 1) / (n - k), untruncated", "n - k", "nondirectional",
       "none", _U, signed=False, hypothesis="Kruskal-Wallis H (identical distributions)", scale=_VAR,
       ci_scale="none", negative_estimate_possible=True, bounds=(0.0, 1.0)),
    _e("rank.kendall_w", "Kendall's W", "Q / (n (k - 1))", "n (k - 1)", "nondirectional", "none", _U, signed=False,
       hypothesis="Friedman Q (identical within-block distributions)", scale="concordance", ci_scale="none",
       bounds=(0.0, 1.0)),
]

EFFECTS: Mapping[str, EffectDef] = MappingProxyType({e.effect_id: e for e in _LIST})
if len(EFFECTS) != len(_LIST):
    raise EffectError("duplicate effect id in the library")


def effect(effect_id: str) -> EffectDef:
    try:
        return EFFECTS[effect_id]
    except KeyError:
        raise EffectError(f"unknown effect {effect_id!r}") from None


# ---- v1.5 (A07, F140-OD-01): coefficient effects described by the VERIFIED role of their design column -----------------
# The library definition of a per-coefficient effect is generic ("per unit / vs the reference level"). A typed record
# states, for each coefficient row, what that coefficient actually is - a per-unit slope, a contrast against a named
# reference level, a full-indicator level, a per-unit change of a transformed column, a basis column that has no
# per-unit reading, an interaction, a conditional (simple) effect of a term involved in an interaction, the intercept -
# from the fit's own design metadata (analysis.model_terms.coefficient_columns), never from the row label. When that
# metadata is missing or does not reproduce R's design columns, the record says the structure is not verified and makes
# no per-unit claim. Only description texts change (estimand / orientation / denominator / scale): every number,
# interval, effect id and record layout is unchanged (typed-record facts; schema 0.11).
TERM_EFFECTS: Mapping[str, tuple[str, str, str]] = MappingProxyType({
    # effect id: (lead, per-unit quantity, contrast quantity)
    "coef.ols": ("OLS coefficient B", "change in the mean outcome", "difference in the mean outcome"),
    "ratio.or.logistic": ("odds ratio exp(B)", "multiplicative change in the odds of the modelled event",
                          "odds ratio of the modelled event"),
    "ratio.cumulative_or": ("cumulative odds ratio exp(B)", "multiplicative change in the odds of a higher outcome "
                            "category", "cumulative odds ratio (higher vs lower outcome categories)"),
    "ratio.rrr.multinomial": ("relative risk ratio exp(B)", "multiplicative change in the odds of the category vs the "
                              "reference category", "relative risk ratio (category vs the reference category)"),
    "ratio.rate_ratio.glm": ("rate / count ratio exp(B)", "multiplicative change in the expected count (rate)",
                             "ratio of the expected counts (rates)"),
    "ratio.mean_ratio.gamma": ("mean ratio exp(B)", "multiplicative change in the expected mean",
                               "ratio of the expected means"),
})
UNVERIFIED_TERMS = ("not stated (term structure not verified)")


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _part_text(p: dict[str, Any]) -> str:
    role, nm = p["role"], p["name"]
    if role == "linear":
        return f"{nm} (per unit)"
    if role == "factor_contrast":
        return f"{nm} (level {p['level']} vs the reference level {p['reference']})"
    if role == "factor_indicator":
        return f"{nm} (indicator of level {p['level']})"
    if role == "transformed":
        return f"{nm} (per unit of the transformed column)"
    return f"{nm} (basis column {p['column']} of {p['columns']})"


def term_wording(effect_id: str, info: dict[str, Any]) -> dict[str, str]:
    """The description fields of one coefficient effect from its verified design-column role (see TERM_EFFECTS).
    `info`: {"verified": bool, "reason": str (when not verified), "role", "label", "parts": [{"role", "name", "level",
    "reference", "column", "columns"}], "conditional_on": [display names], "conditional_at": ["x = 0", "g at its
    reference level a" ...]}."""
    base = effect(effect_id)
    lead, per_unit, contrast = TERM_EFFECTS[effect_id]
    ratio = base.scale == "ratio"
    label = info.get("label") or "this coefficient"
    if not info.get("verified"):
        return {"estimand": f"{lead} of {label}. The model's term structure is not verified for this result "
                            f"({info.get('reason') or 'not recorded'}): this record does not state whether it is a "
                            "per-unit slope, a contrast against a reference level, an interaction or a basis / "
                            "transformed-column coefficient",
                "orientation": UNVERIFIED_TERMS}
    role, parts = info["role"], info.get("parts") or []
    others = [x for x in info.get("conditional_on") or [] if x]
    at = [x for x in info.get("conditional_at") or [] if x] or ([f"{_join(others)} at 0 / the reference level"]
                                                                 if others else [])
    cond = (f"; the model contains an interaction with {_join(others)}, so this is the conditional (simple) effect "
            f"when {_join(at)}, not an overall effect") if others else ""
    keep = f"; {base.orientation}" if ratio else ""
    if role == "intercept":
        return {"estimand": "OLS intercept: the mean outcome when every other design column is 0 (numeric predictors "
                            "and transformed / basis columns at 0, factors at their reference levels); not an effect",
                "orientation": "none (model constant)", "denominator": "none (outcome units)"}
    if role == "interaction":
        basis = any(p["role"] == "basis" for p in parts)
        out = {"estimand": f"{lead} of the interaction {label}: how the effect of one component changes with the "
                           f"other(s) ({' by '.join(_part_text(p) for p in parts)}), other terms fixed; not an overall "
                           "effect" + ("; it involves a basis column, so it is not a per-unit change" if basis else "")
                           + cond,
               "orientation": "interaction: difference in slopes / contrasts" + keep}
        if basis:
            out["scale"] = "basis coefficient" + (" (exp scale)" if ratio else "")
        return out
    p = parts[0]
    nm = p["name"]
    if role == "linear":
        out = {"estimand": f"{lead} of {nm}: {per_unit} per unit increase of {nm}, other terms fixed{cond}",
               "orientation": f"per unit increase of {nm}{keep}"}
        if not ratio:
            out["denominator"] = f"none (outcome units per unit of {nm})"
        return out
    if role == "factor_contrast":
        out = {"estimand": f"{lead} of {label}: {contrast} between level {p['level']} and the reference level "
                           f"{p['reference']} of {nm}, other terms fixed{cond}",
               "orientation": f"level {p['level']} vs the reference level {p['reference']}{keep}"}
        if not ratio:
            out["denominator"] = "none (outcome units)"
        return out
    if role == "factor_indicator":
        return {"estimand": f"{lead} of {label}: coefficient of the indicator of level {p['level']} of {nm} (full "
                            f"indicator coding in this term: no reference level){cond}",
                "orientation": f"indicator of level {p['level']} (no reference level){keep}"}
    if role == "transformed":
        out = {"estimand": f"{lead} of the transformed column {nm}: {per_unit} per unit increase of {nm} itself, not "
                           f"per unit of the original variable, other terms fixed{cond}",
               "orientation": f"per unit increase of {nm}{keep}"}
        if not ratio:
            out["denominator"] = f"none (outcome units per unit of {nm})"
        return out
    return {"estimand": f"{lead} of {label}: design column {p['column']} of {p['columns']} of {nm} (a basis / coded "
                        "column): not an effect per unit of the original variable and not interpretable on its own; "
                        "the term's columns describe the relationship only jointly (predictions, slopes, the term "
                        f"test){cond}",
            "orientation": "none (a basis column has no per-unit direction of its own)",
            "denominator": "none (basis-column units)", "scale": "basis coefficient" + (" (exp scale)" if ratio else "")}


_CONDITIONAL = "conditional (simple) effect"


def term_note(rec: dict[str, Any], stored_estimand: str, schema: str) -> str:
    """F140-OD-01 read-time disclosure for a STORED record whose coefficient description differs from the one derived
    now ("" when the stored generic text is merely less specific: a plain per-unit slope or a level-vs-reference
    contrast that is not conditional on an interaction). The stored record is not modified."""
    est, ori = str(rec.get("estimand") or ""), str(rec.get("orientation") or "")
    if stored_estimand == est:
        return ""
    if ori == UNVERIFIED_TERMS:
        return (f"Read-time notice (F140-OD-01): the stored typed record ({schema}) described this coefficient with "
                f"the generic text '{stored_estimand}'; this result's term structure cannot be verified, so no per-unit "
                "or reference-level reading is stated. Numbers are unchanged.")
    plain = _CONDITIONAL not in est and (
        (ori.startswith("per unit increase of ") and " transformed column " not in est) or ori.startswith("level "))
    if plain:
        return ""
    return (f"Read-time correction (F140-OD-01): the stored typed record ({schema}) described this coefficient with "
            f"the generic text '{stored_estimand}', which this result's own term structure contradicts; the "
            "description shown is derived from the fit's design metadata. Numbers are unchanged.")


# Versioned adapter for HISTORICAL effects. A result is read under the effect version it was COMPUTED with (decided by
# core.typed_result from the stored table layout); an older version's effects keep their own definition and are never
# relabelled as the current method. (production key, version) -> the effect ids that version reports; a version not
# listed has no typed effect adapter.
HISTORICAL: Mapping[tuple[str, int], tuple[str, ...]] = MappingProxyType({
    # C01-C03 before W0-D14 (no ci_method column): d / g intervals from effectsize's approximate inversion
    ("t_one_sample", 1): ("smd.d.one_sample", "smd.g.one_sample"),
    ("t_independent", 1): ("smd.d.pooled", "smd.g.pooled"),
    ("t_welch", 1): ("smd.d.unpooled", "smd.g.unpooled"),
    # C05 before Alpha.3 (no eta2 / omega2 columns): only the afex partial / generalized eta^2 of the ANOVA table
    ("anova_oneway", 1): ("var.partial_eta2", "var.generalized_eta2"),
    # C06 before Alpha.3: the effectsize Welch eta^2 approximation only (no pairwise Welch family)
    ("anova_welch", 1): ("var.eta2.welch_approx",),
})


def historical_def(effect_id: str, production_key: str, version: int) -> EffectDef:
    """The definition of `effect_id` as computed by `version` of `production_key` (fail closed)."""
    from dataclasses import replace

    if (production_key, version) not in HISTORICAL or effect_id not in HISTORICAL[production_key, version]:
        raise EffectError(f"{production_key} version {version}: no historical definition of {effect_id!r}")
    e = effect(effect_id)
    if production_key in ("t_one_sample", "t_independent", "t_welch") and version == 1:
        return replace(e, ci_method=LEGACY_D_G_CI, ci_status=FeatureStatus.UNSUPPORTED, version=0,
                       ci_reason="computed before W0-D14 by effectsize's approximate inversion (inaccurate when a "
                                 "bound's noncentrality exceeds about 37.6); shown as computed, not relabelled")
    return e


def _finite(v: Any, what: str) -> float | None:
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise EffectError(f"{what}: not a number ({type(v).__name__})")
    if not math.isfinite(v):
        raise EffectError(f"{what}: not finite")
    return float(v)


def _tol(x: float) -> float:
    return 1e-9 * max(1.0, abs(x))


def typed_effect(defn: EffectDef, estimate: Any, low: Any = None, high: Any = None, *, level: float,
                 sides: str = "two.sided", method_label: Any = None, reason: str = "",
                 hypothesis: str = "", ci_reason: str = "") -> dict[str, Any]:
    """The typed record of one effect value. `reason`: why the estimate is missing (nonestimable); `ci_reason`: why
    an interval the library normally offers is missing for THIS result (e.g. |r| = 1, n - 3 - k <= 0)."""
    est = _finite(estimate, f"{defn.measure} estimate")
    lo, hi = _finite(low, f"{defn.measure} ci_low"), _finite(high, f"{defn.measure} ci_high")
    rec: dict[str, Any] = {
        "effect_id": defn.effect_id, "measure": defn.measure, "estimand": defn.estimand,
        "hypothesis": hypothesis or defn.hypothesis, "denominator": defn.denominator, "orientation": defn.orientation,
        "signed": defn.signed, "null": defn.null, "scale": defn.scale, "correction": defn.correction,
        "library_version": EFFECT_LIBRARY_VERSION, "definition_version": defn.version,
        "estimate": est, "status": "ok", "notes": [],
    }
    if est is None:
        rec.update(status="nonestimable", reason=reason or "not estimable for this result")
    else:
        lb, ub = defn.bounds
        if ub is not None and est > ub + _tol(ub):
            raise EffectError(f"{defn.measure} = {est} exceeds its upper bound {ub}")
        if lb is not None and est < lb - _tol(lb):
            if not defn.negative_estimate_possible:
                raise EffectError(f"{defn.measure} = {est} is below its lower bound {lb}")
            rec["notes"].append(f"negative estimate retained as computed (unbiased estimator; the population value is "
                                f">= {lb:g}); not truncated")
        if defn.scale == "ratio" and est <= 0:
            raise EffectError(f"{defn.measure}: a ratio estimate must be > 0 (got {est})")
    ci: dict[str, Any] = {"low": lo, "high": hi, "level": level, "sides": sides, "method": defn.ci_method,
                          "scale": defn.ci_scale, "status": defn.ci_status.value, "method_label": method_label}
    offered = defn.ci_status in _CI_OFFERED or defn.ci_status is FeatureStatus.PROPOSED
    if not offered and (lo is not None or hi is not None):
        # an interval computed by an older version with a method now typed unsupported (W0-D14 history): shown as
        # computed, with its status and reason, never relabelled as the current method
        ci["reason"] = defn.ci_reason
    elif not offered or est is None or (lo is None and hi is None):
        why = (defn.ci_reason if not offered else reason if est is None else
               ci_reason or (defn.ci_reason or "no interval returned for this result"))
        ci.update(low=None, high=None, status="unavailable", reason=why)
    else:
        if lo is None or hi is None:
            raise EffectError(f"{defn.measure}: two-sided interval with a missing bound")
        if lo > hi + _tol(hi):
            raise EffectError(f"{defn.measure}: interval bounds reversed [{lo}, {hi}]")
        if defn.ci_scale == "noncentral_f":
            # the interval is for the population value lambda / (lambda + N); the sample eta^2 is positively biased and
            # need not lie inside it (e.g. [0, 0] at a tiny F): bounds are checked against the parameter space only
            lb, ub = defn.bounds
            if lb is not None and lo < lb - _tol(lb) or ub is not None and hi > ub + _tol(ub):
                raise EffectError(f"{defn.measure}: interval [{lo}, {hi}] outside the parameter space")
            if not lo - _tol(lo) <= est <= hi + _tol(hi):
                rec["notes"].append("the noncentral-F interval is for the population value; the positively biased "
                                    "sample estimate lies outside it")
        elif not (lo - _tol(lo) <= est <= hi + _tol(hi)):
            raise EffectError(f"{defn.measure}: interval [{lo}, {hi}] does not contain the estimate {est}")
        if defn.ci_scale == "log":           # ratio: the interval lives on the log scale; endpoints exponentiated
            if lo <= 0:
                raise EffectError(f"{defn.measure}: ratio interval bound <= 0")
            ci["transformed"] = {"scale": "log", "estimate": tm.log(est), "low": tm.log(lo), "high": tm.log(hi)}
        elif defn.ci_scale == "fisher_z":
            if not (-1 < lo and hi < 1 and -1 < est < 1):
                raise EffectError(f"{defn.measure}: Fisher z needs |r| < 1")
            ci["transformed"] = {"scale": "Fisher z (atanh)", "estimate": tm.atanh(est), "low": tm.atanh(lo),
                                 "high": tm.atanh(hi)}
        if defn.ci_status is FeatureStatus.PROPOSED:
            ci["reason"] = defn.ci_reason
    rec["ci"] = ci
    return rec
