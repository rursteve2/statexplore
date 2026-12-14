"""Central capability registry (W1.01, ARCH-01, PDS-27) -- PROVISIONAL (directive SX-REV4-W0W1-01, track 2).

One record per production analysis key. A record states what the method is (design, roles and scales, estimator and
engine, inference, interval, null / alternatives, effect definitions, sample policy), which operations it is eligible
for, and its FEATURE status, which is distinct from a result's EXECUTION status (core/typed_result.py).

The t-tests (C01-C04), the W1.02 inherited analyses (C05-C12, C15-C18, C40-C42: TYPED_EXISTING) and the Alpha.3 new
analyses (NEW_KEYS) carry explicit configurations (with declared variants: SS type, adjusted-mean weights, correlation
method); every other key of analysis.builders.SPECS is registered as RETAINED_LEGACY with no advertised operation
beyond the existing ordinary analysis. Effect definitions come from the W1.06 library (core.effects). Unknown keys and unknown configurations fail closed (RegistryError). Production keys stay the method IDs used
by results, projects and exports; capability IDs are separate and never shown as UI labels.

Feature status follows the Milestone A draft (section 2.1): nothing here is VERIFIED_SUPPORTED until the formal W1 gate
(capability contract, independent oracle, Fable and external review); C01-C04 are IMPLEMENTED_UNVERIFIED.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

# W1.06: the effect library owns effect definitions (and the feature-status vocabulary they share with this registry)
from .effects import EFFECTS as _E  # noqa: F401
from .effects import LEGACY_D_G_CI, NCT_EXACT, EffectDef, FeatureStatus  # noqa: F401  (re-exported)

REGISTRY_VERSION = "alpha5-dev-5"   # alpha.5: count screening (REQ-02), GLM AMD destinations (REQ-01)

# Single-level AMD (discovery) family -> the production analysis a candidate is opened / transferred into. This is the
# ONLY copy of the mapping: discovery.detail (full analysis) and analysis.models (comparison-set transfer) read it here,
# and the parity tests check it against discovery.space.FAMILIES and analysis.comparison.FAMILY_LABELS.
AMD_DESTINATIONS: Mapping[str, str] = MappingProxyType(
    {"gaussian": "lm", "binomial": "logistic", "ordinal": "ordinal_reg", "multinomial": "multinom_reg",
     # alpha.5 REQ-01: single-level GLM discovery families open / transfer into the alpha.3 GLM analyses
     "poisson": "glm_poisson", "nb2": "glm_nb2", "quasipoisson": "glm_quasipoisson", "gamma": "glm_gamma"})


# AMD validation (C-08) scope. This is the ONLY copy: discovery.validate (refusals, feasibility, record notes), the
# validation panel and the Validation & Uncertainty workspace read it here, and the parity tests check them against it.
# Eligible search families (discovery run.family): single-level Gaussian / binary / count / Gamma / ordinal / multinomial,
# Gaussian longitudinal (lme4 / nlme; mmrm structures excepted) and GEE.
AMD_VALIDATION_FAMILIES = frozenset({"gaussian", "binomial", "lmm", "gee", "poisson", "nb2", "quasipoisson", "gamma",
                                     "ordinal", "multinomial"})
# Owner decision 42A-02 (approved v1.4 scope amendment, 2026-12-08): AMD validation of these configurations is DEFERRED
# from v1.4 - a scope decision, not a verified result and not pass evidence. Refused before any split or fit with these
# stable capability ids; a future contract must first define the estimand, new vs existing groups, marginalization,
# design weights / sampling, aggregation and uncertainty.
AMD_VALIDATION_DEFERRAL = "owner scope decision 42A-02"
AMD_VALIDATION_DEFERRED: Mapping[str, str] = MappingProxyType({
    "amd.validation.family.glmm": "binary logistic mixed models (GLMM, lme4::glmer)",
    "amd.validation.family.clmm": "ordinal cumulative-logit mixed models (CLMM, ordinal::clmm)",
    "amd.validation.mmrm": "marginal mmrm models (MMRM, mmrm::mmrm; a workflow A structure, or a workflow B comparison "
                           "that can select or fix an mmrm structure)",
    "amd.validation.survey": "survey-design-aware validation (design-based splits, design weights and weighted "
                             "held-out metrics)",
})


def amd_validation_deferred_text(capability_id: str) -> str:
    """The stable user-facing refusal of a deferred AMD validation configuration (42A-02; fail closed)."""
    what = AMD_VALIDATION_DEFERRED.get(capability_id)
    if what is None:
        raise RegistryError(f"{capability_id!r} is not a deferred AMD validation configuration")
    return (f"AMD validation of {what} is deferred from v1.4 ({AMD_VALIDATION_DEFERRAL}): it is not qualified in this "
            "release. This is a scope deferral, not a verified result and not a failed test; nothing is split or "
            "fitted, and no other model or target is validated in its place.")


# BETA1-AUD-05 (beta.2): estimands an otherwise ELIGIBLE AMD validation does not produce. The validation itself runs
# (class-probability metrics, selection frequency / stability over bootstrap draws, partitions, replay); only the named
# estimand is unavailable - explicitly, with this stable id, never as an empty table, a zero or a vacuous replay pass.
# Not a deferral of a configuration (refusals() never returns it) and not a verified or failed result.
AMD_VALIDATION_UNAVAILABLE_ESTIMANDS: Mapping[str, str] = MappingProxyType({
    "amd.validation.estimand.multinomial_coefficients":
        "category-specific bootstrap coefficient summaries of multinomial searches (nnet::multinom estimates one "
        "coefficient per non-reference outcome category and design column)",
})
# AMD search family -> its unavailable bootstrap coefficient-estimand capability (absent = per-coefficient summaries
# of the primary test are produced)
AMD_VALIDATION_COEF_UNAVAILABLE: Mapping[str, str] = MappingProxyType(
    {"multinomial": "amd.validation.estimand.multinomial_coefficients"})


def amd_validation_unavailable_text(capability_id: str) -> str:
    """The stable user-facing statement of an unavailable AMD validation estimand (BETA1-AUD-05; fail closed)."""
    what = AMD_VALIDATION_UNAVAILABLE_ESTIMANDS.get(capability_id)
    if what is None:
        raise RegistryError(f"{capability_id!r} is not an unavailable AMD validation estimand")
    return (f"Bootstrap coefficient estimands are UNAVAILABLE in this release for {what}: no coefficient is recorded "
            "for any bootstrap draw, so there is no per-coefficient row, sign stability or percentile, and nothing of "
            "it is replayed. Selection frequency and stability over the draws, the class-probability metrics and the "
            "reproduction of everything else are unaffected. An unavailable estimand is not a failed draw, not an "
            "empty valid draw, not missing data and never an estimate of zero.")


OPERATIONS = ("ordinary", "amd", "screening", "diagnostics", "comparison", "code", "plot", "prediction", "mi_pool")
# v1.5.0 (migui): "mi_pool" = a pooled multiple-imputation analysis of this production analysis (statexplore.mi.routes;
# route ids / refusal ids in statexplore.mi.route_capabilities). Derived from the MI route registry, never declared here.


class RegistryError(LookupError):
    """Unknown capability or configuration: refused, never guessed."""


@dataclass(frozen=True)
class Capability:
    capability_id: str
    production_key: str
    feature_status: FeatureStatus
    family: str
    design: str = ""
    roles: Mapping[str, str] = field(default_factory=dict)      # slot -> measurement scale
    estimator: str = ""
    engine: str = ""
    inference: str = ""                                          # distribution and df rule
    interval: str = ""
    null_value: float | None = None
    alternatives: tuple[str, ...] = ()
    estimand: str = ""
    orientation: str = ""
    effects: tuple[EffectDef, ...] = ()
    sample_policy: str = ""
    packages: tuple[str, ...] = ()
    operations: Mapping[str, bool] = field(default_factory=dict)
    limitations: tuple[str, ...] = ()
    reference_candidates: tuple[str, ...] = ()
    contract_id: str = ""
    evidence_ids: tuple[str, ...] = ()
    config_version: int = 1      # bumped only when the STATISTICAL configuration changes (estimand, CI, df, sample ...)
    # W1.02: declared configuration variants of one production analysis, chosen by an option whose values change the
    # estimand (SS type, marginal-mean weights, correlation method): option -> value -> field overrides. `configured`
    # applies them and records the choice in `variant`; an undeclared value is refused (fail closed).
    variants: Mapping[str, Mapping[Any, Mapping[str, Any]]] = field(default_factory=dict)
    variant: str = ""

    @property
    def config_id(self) -> str:
        """Identity of the statistical configuration. Deliberately independent of REGISTRY_VERSION: registry metadata
        (operations, wording, evidence) can change without changing what a stored test means."""
        return f"{self.capability_id}:{self.production_key}:cfg{self.config_version}" + (
            f":{self.variant}" if self.variant else "")


def _ops(**on: bool) -> Mapping[str, bool]:
    bad = set(on) - set(OPERATIONS)
    if bad:
        raise RegistryError(f"unknown operation(s) {sorted(bad)}")
    return MappingProxyType({k: bool(on.get(k, False)) for k in OPERATIONS})


_COMPLETE = "complete cases of the assigned variables (>= 3 required); excluded rows counted in n_excluded"
_T_ALTS = ("two.sided", "less", "greater")
_UNVERIFIED = FeatureStatus.IMPLEMENTED_UNVERIFIED
# W0-D14: d / g intervals are the exact noncentral-t inversion (analysis.builders._NCT_R); results computed before the
# correction are read by core.typed_result under configuration 1 (effects.historical_def: LEGACY_D_G_CI, unsupported).
_D_ONE, _G_ONE = _E["smd.d.one_sample"], _E["smd.g.one_sample"]

_T = {
    "t_one_sample": Capability(
        "C01", "t_one_sample", _UNVERIFIED, "t-tests", design="one sample",
        roles={"dependent": "continuous"}, estimator="sample mean", engine="R stats::t.test",
        inference="Student t, df = n - 1", interval="t interval for the mean (level conf; one-sided alternatives give one-sided bounds)",
        null_value=None, alternatives=_T_ALTS, estimand="population mean (tested against the test value mu)",
        orientation="mean (null = mu)", effects=(_D_ONE, _G_ONE), sample_policy=_COMPLETE, packages=(),
        operations=_ops(ordinary=True, code=True), contract_id="CON-C01", reference_candidates=("PF011",),
        limitations=("null value is the user's test value mu (option), not 0; the hypothesis estimate and CI are the raw "
                     "mean, and difference_from_null carries mean - mu with its CI (W1-AUD-02)",),
        config_version=2),
    "t_independent": Capability(
        "C02", "t_independent", _UNVERIFIED, "t-tests", design="two independent groups",
        roles={"dependent": "continuous", "group": "categorical (exactly 2 levels)"}, estimator="difference of group means",
        engine="R stats::t.test(var.equal = TRUE)", inference="Student t, df = n1 + n2 - 2 (pooled variance)",
        interval="t interval for the mean difference", null_value=0.0, alternatives=_T_ALTS,
        estimand="mean(level 1) - mean(level 2), factor level order", orientation="first level minus second level",
        effects=(_E["smd.d.pooled"], _E["smd.g.pooled"]),
        sample_policy=_COMPLETE, packages=("car",), operations=_ops(ordinary=True, code=True),
        contract_id="CON-C02", reference_candidates=("PF011_pooled", "PF018:student"), config_version=2),
    "t_welch": Capability(
        "C03", "t_welch", _UNVERIFIED, "t-tests", design="two independent groups",
        roles={"dependent": "continuous", "group": "categorical (exactly 2 levels)"}, estimator="difference of group means",
        engine="R stats::t.test(var.equal = FALSE)", inference="Welch t, Welch-Satterthwaite df",
        interval="Welch t interval for the mean difference", null_value=0.0, alternatives=_T_ALTS,
        estimand="mean(level 1) - mean(level 2), factor level order", orientation="first level minus second level",
        effects=(_E["smd.d.unpooled"], _E["smd.g.unpooled"]),
        sample_policy=_COMPLETE, packages=("car",), operations=_ops(ordinary=True, code=True), config_version=2,
        contract_id="CON-C03", reference_candidates=("PF001B", "PF018:welch"),
        limitations=("Milestone A C03: the unpooled d / g interval must not reuse the pooled noncentral-t interval; its "
                     "method is not yet established, so the interval is typed PROPOSED (not verified)",)),
    "t_paired": Capability(
        "C04", "t_paired", _UNVERIFIED, "t-tests", design="paired (two columns, wide)",
        roles={"first": "continuous", "second": "continuous"}, estimator="mean of paired differences",
        engine="R stats::t.test(paired = TRUE)", inference="Student t on differences, df = n_pairs - 1",
        interval="t interval for the mean difference", null_value=0.0, alternatives=_T_ALTS,
        estimand="mean(first - second) over complete pairs", orientation="first minus second",
        effects=(_E["smd.dz.paired"],),
        sample_policy="complete pairs only (>= 3)", packages=(), operations=_ops(ordinary=True, code=True),
        contract_id="CON-C04", reference_candidates=("PF011_paired", "PF026", "PF037"),
        limitations=("no g_z (optional in Milestone A, not implemented)",)),
}


# W1.05 ordinary GLMs (C43-C46, owner decision A-05). Ordinary support only: no AMD eligibility (amd=False by the
# surface rule, the keys are not AMD destinations).
_GLM_COMMON = dict(design="independent observations, unweighted, fixed effects",
                   interval="Wald interval est +- crit * SE (log scale), exponentiated for ratios", null_value=0.0,
                   alternatives=("two.sided",), sample_policy="complete cases of outcome and predictors; missing exposure "
                   "on an otherwise complete row refused", operations=_ops(ordinary=True, code=True, prediction=True),
                   reference_candidates=("PF009", "PF028"))
# the separation pre-check (analysis.glm._preflight) runs for every count family, not only Poisson (B2-HIST-D02)
_ZERO_COUNT_REFUSAL = "an all-zero count level / cell is refused (infinite estimate)"
_T.update({
    "glm_poisson": Capability(
        "C43", "glm_poisson", _UNVERIFIED, "Regression", estimator="maximum likelihood (IRLS)",
        limitations=("log link only; no zero-inflation / hurdle / mixed counts; Pearson dispersion is a diagnostic, "
                     "never an automatic correction", _ZERO_COUNT_REFUSAL), roles={"dependent": "count (integer >= 0)",
                                                                  "predictors": "any", "exposure": "positive (optional)"},
        engine="R stats::glm(family = poisson(link = \"log\"), control epsilon 1e-11, maxit 200)",
        inference="Wald z, dispersion 1", estimand="log expected count (rate with exposure); exp(B) = rate / count ratio",
        orientation="per unit / vs reference level", effects=(_E["ratio.rate_ratio.glm"],), contract_id="CON-C43", **_GLM_COMMON),
    "glm_nb2": Capability(
        "C44", "glm_nb2", _UNVERIFIED, "Regression", estimator="maximum likelihood, theta estimated (MASS::glm.nb)",
        limitations=("theta at the Poisson boundary is refused: no finite SE of theta, or an NB2 log-likelihood not above "
                     "the Poisson one by more than 1e-6; no Poisson-vs-NB2 boundary test",
                     "log link only", _ZERO_COUNT_REFUSAL), roles={"dependent": "count (integer >= 0)", "predictors": "any",
                                                              "exposure": "positive (optional)"},
        engine="R MASS::glm.nb(link = log, MASS default control; Poisson boundary refused)",
        inference="Wald z, covariance conditional on estimated theta; nested LRT refits theta",
        estimand="log expected count (rate with exposure); theta, alpha = 1 / theta", orientation="per unit / vs reference level",
        effects=(_E["ratio.rate_ratio.glm"],), contract_id="CON-C44", packages=("MASS",), **_GLM_COMMON),
    "glm_quasipoisson": Capability(
        "C45", "glm_quasipoisson", _UNVERIFIED, "Regression", estimator="quasi-likelihood (IRLS), Pearson scale", roles={"dependent": "count (integer >= 0)",
                                                                       "predictors": "any", "exposure": "positive (optional)"},
        engine="R stats::glm(family = quasipoisson(link = \"log\"), control epsilon 1e-11, maxit 200)",
        inference="Wald t on residual df, Pearson scale; nested deviance F", estimand="log expected count; exp(B) ratio",
        orientation="per unit / vs reference level", effects=(_E["ratio.rate_ratio.glm"],), contract_id="CON-C45",
        limitations=("no likelihood: logLik / AIC / BIC / LRT unavailable (typed, not 0)", "log link only",
                     _ZERO_COUNT_REFUSAL), **_GLM_COMMON),
    "glm_gamma": Capability(
        "C46", "glm_gamma", _UNVERIFIED, "Regression", estimator="maximum quasi-likelihood (IRLS), Pearson scale", roles={"dependent": "positive continuous", "predictors": "any"},
        engine="R stats::glm(family = Gamma(link = \"log\"), control epsilon 1e-11, maxit 200)",
        inference="Wald t on residual df, Pearson scale; nested deviance F (approximate)",
        estimand="log expected mean; exp(B) = mean ratio (not an incidence rate ratio)", orientation="per unit / vs reference level",
        effects=(_E["ratio.mean_ratio.gamma"],), contract_id="CON-C46",
        limitations=("Gamma likelihood comparison not in the approved scope (A-05): logLik / AIC / BIC / LRT unavailable",),
        **{**_GLM_COMMON, "sample_policy": "complete cases of outcome and predictors (Gamma takes no exposure)"}),
})


# W1.04 robust and bootstrap inference (C13 / C14, owner decisions A-03 / A-04)
_BOOT = dict(design="independent units (rows / participants); no cluster, block or survey bootstrap", estimator="nonparametric bootstrap of the stated estimand", engine="base R sample.int, set.seed "
             "(Mersenne-Twister / Inversion / Rejection)", inference="bootstrap distribution, B = 5000 default, seed 1",
             null_value=None, alternatives=("two.sided",), operations=_ops(ordinary=True, code=True),
             reference_candidates=("PF017", "PF011", "PF002"),
             limitations=("three estimands only (mean, paired mean difference, two-group mean difference)",
                          "BCa only for the one-sample / paired mean; refused when z0 or the acceleration is undefined",
                          "draw indices reproducible from the seed (not stored); work bound B x n <= 2e8"))
_T.update({
    "lm_robust": Capability(
        "C13", "lm_robust", _UNVERIFIED, "Regression", design="independent observations, unweighted OLS",
        roles={"dependent": "continuous", "predictors": "any"}, estimator="OLS (stats::lm), unchanged",
        engine="R stats::lm + HC sandwich in base R (sandwich::vcovHC conventions)",
        inference="t on residual df with HC covariance (HC3 default; HC0-HC5)", interval="Wald t interval",
        null_value=0.0, alternatives=("two.sided",), estimand="OLS coefficients and level contrasts",
        orientation="coefficients: per unit / level minus reference; contrasts: every pair of levels (later minus earlier)",
        sample_policy=_COMPLETE, operations=_ops(ordinary=True, code=True),
        contract_id="CON-C13", reference_candidates=("PF010",),
        limitations=("no robust joint F / Wald test", "HC2-HC5 refused at unit leverage; rank-deficient designs refused",
                     "no cluster / survey / GLM robust covariance"),
        # the covariance type changes every SE, t, p and interval: a declared configuration variant (typed records, W1.01)
        variants={"hc_type": {t: MappingProxyType(dict(inference=f"t on the residual df with the {t} heteroskedasticity-"
                                                                  "consistent covariance"))
                              for t in ("HC3", "HC0", "HC1", "HC2", "HC4", "HC4m", "HC5")}}),
    "boot_mean": Capability("C14", "boot_mean", _UNVERIFIED, "Bootstrap", roles={"dependent": "continuous"},
                            estimand="population mean", orientation="mean", interval="percentile, basic, BCa",
                            sample_policy="complete values; rows resampled", contract_id="CON-C14", **_BOOT),
    "boot_paired": Capability("C14", "boot_paired", _UNVERIFIED, "Bootstrap", roles={"first": "continuous", "second": "continuous"},
                              estimand="mean of paired differences", orientation="first minus second",
                              interval="percentile, basic, BCa", sample_policy="complete pairs; participants resampled",
                              contract_id="CON-C14", **_BOOT),
    "boot_two_group": Capability("C14", "boot_two_group", _UNVERIFIED, "Bootstrap",
                                 roles={"dependent": "continuous", "group": "categorical (2 levels)"},
                                 estimand="difference of two independent means", orientation="first level minus second",
                                 interval="percentile, basic (BCa unavailable)",
                                 sample_policy="complete cases; resampling within groups (sizes preserved)",
                                 contract_id="CON-C14", **_BOOT),
})


# W1.03 equivalence / noninferiority (C38-C39, owner decision A-02): raw-unit margins, three explicit designs.
_MARGIN_SPEC_GAPS = ("no separate specification timestamp (the result's run time is when the margin was applied) and no "
                     "plot of the interval against the margins yet (ALPHA3-AUD3 AUD3-06)")
_MARGIN_COMMON = dict(
    family="Equivalence / noninferiority",
    design="one sample vs reference value | paired (complete pairs) | two independent groups (Welch); explicit option",
    roles={"dependent": "continuous (one-sample, Welch)", "group": "categorical (Welch; first / second group chosen)",
           "first": "continuous (paired)", "second": "continuous (paired)"},
    estimator="mean difference d (mean - reference; mean(first - second); mean(first group) - mean(second group))",
    engine="R base formulas (pt / qt, direct log tails), cross-checked against shifted native stats::t.test",
    inference="Student t, df = n - 1 (one-sample, paired) or Welch-Satterthwaite (independent)",
    sample_policy="complete cases of the design's variables; n >= 2 (each group >= 2) else insufficient_n; SE = 0 -> zero_se",
    operations=_ops(ordinary=True, code=True), reference_candidates=("PF005", "PF027", "PF037"))
_T.update({
    "equivalence_tost": Capability(
        "C38", "equivalence_tost", _UNVERIFIED, interval="two-sided (1 - 2 alpha) t interval, limits = one-sided "
        "(1 - alpha) bounds; equivalence iff strictly inside (L, U)", null_value=None, alternatives=("two.sided",),
        estimand="mean difference d vs raw-unit margins L < U (asymmetric allowed)",
        orientation="mean - reference | first - second | first group - second group", contract_id="CON-C38",
        limitations=("raw outcome-unit margins only: no standardized, proportion or ratio equivalence",
                     "decision strict p < alpha with a 1e-9 relative boundary band reported as 'boundary' (not equivalent)",
                     "L >= U refused before R (invalid_margin); never reordered", _MARGIN_SPEC_GAPS), **_MARGIN_COMMON),
    "noninferiority": Capability(
        "C39", "noninferiority", _UNVERIFIED, interval="one-sided (1 - alpha) bound on the decision side; two-sided "
        "(1 - 2 alpha) CI descriptive only", null_value=None, alternatives=("greater", "less"),
        estimand="mean difference d vs a raw-unit margin M in the user-stated beneficial direction",
        orientation="higher_better: H0 d <= M; lower_better: H0 d >= M", contract_id="CON-C39",
        # AUD13-05: the beneficial direction is part of the configuration (it decides the hypothesis' side)
        variants={"direction": {"higher_better": MappingProxyType(dict(alternatives=("greater",))),
                                "lower_better": MappingProxyType(dict(alternatives=("less",))),
                                "unstated": MappingProxyType({})}},
        limitations=("margin 0 refused (that is a superiority test)", "failure to demonstrate noninferiority is not "
                     "evidence of inferiority", "the direction must be stated (no default)", _MARGIN_SPEC_GAPS),
        **_MARGIN_COMMON),
})


# W1.03 categorical tests (C19-C22, C25-C26, owner decision A-02). Row-level data only (frequency tables expanded).
_CAT = dict(family="Categorical and proportions", operations=_ops(ordinary=True, code=True), packages=("stats",))
_ROWS = "complete cases; row-level data (one row per case), never weights as counts"
_T.update({
    "prop_one": Capability(
        "C19", "prop_one", _UNVERIFIED, design="one sample of a categorical outcome", roles={"outcome": "categorical"},
        estimator="sample proportion k / n of the chosen event category", engine="R stats::prop.test(k, n, p0)",
        inference="score chi-square (1 df), signed root for one-sided alternatives; continuity correction explicit "
                  "option, default off", interval="Wilson score (continuity-corrected Wilson when the correction is on)",
        null_value=None, alternatives=_T_ALTS, estimand="P(event)", orientation="event category chosen by the user",
        sample_policy=_ROWS, contract_id="CON-C19", reference_candidates=("PF022", "PF002"),
        limitations=("small-count warning offers the exact binomial test but never substitutes it",), **_CAT),
    "binom_exact": Capability(
        "C21", "binom_exact", _UNVERIFIED, design="one sample of a categorical outcome", roles={"outcome": "categorical"},
        estimator="sample proportion k / n", engine="R stats::binom.test(k, n, p0)",
        inference="exact binomial; two-sided = sum of probabilities <= P(observed) (relative tolerance 1e-7)",
        interval="Clopper-Pearson exact", null_value=None, alternatives=_T_ALTS, estimand="P(event)",
        orientation="event category chosen by the user", sample_policy=_ROWS, contract_id="CON-C21",
        reference_candidates=("PF022", "PF002"),
        limitations=("log10_p is log10 of the exact p (no closed-form log tail): NA when p underflows",
                     "an unobserved event category can be chosen only when it is a labelled category of the variable"),
        **_CAT),
    "prop_two": Capability(
        "C20", "prop_two", _UNVERIFIED, design="two independent groups", roles={"outcome": "categorical",
                                                                                "group": "categorical (two chosen)"},
        estimator="p1 - p2, p1 / p2, odds ratio", engine="R stats::prop.test(c(e1, e2), c(n1, n2)) + base formulas",
        inference="pooled-null score chi-square (1 df); continuity correction explicit option, default off",
        interval="RD: Wald unpooled and Newcombe hybrid score (separately labelled); RR Katz log; OR Woolf log",
        effects=(_E["diff.risk_difference"], _E["ratio.risk_ratio"], _E["ratio.odds_ratio.woolf"]),
        null_value=0.0, alternatives=_T_ALTS, estimand="P(event | group 1) - P(event | group 2)",
        orientation="first group minus / over second group", sample_policy=_ROWS, contract_id="CON-C20",
        reference_candidates=("PF022",),
        limitations=("zero cells: RR / OR typed unavailable (no automatic 0.5 correction)",), **_CAT),
    "gof_chisq": Capability(
        "C22", "gof_chisq", _UNVERIFIED, design="one categorical variable", roles={"variable": "categorical"},
        estimator="observed category counts", engine="R stats::chisq.test(counts, p = prespecified)",
        inference="Pearson chi-square, df = k - 1", interval="none", null_value=None, alternatives=("two.sided",),
        estimand="category distribution vs prespecified probabilities", orientation="category order",
        effects=(_E["assoc.cohen_w"],),
        sample_policy=_ROWS, contract_id="CON-C22", reference_candidates=("PF022",),
        limitations=("no estimated-parameter df adjustment, no structural zeros (probabilities must be > 0 and sum to 1)",),
        **_CAT),
    "mcnemar": Capability(
        "C25", "mcnemar", _UNVERIFIED, design="paired binary (two columns, wide)",
        roles={"first": "categorical (binary)", "second": "categorical (same two categories)"},
        estimator="discordant counts b (event first only), c (event second only)",
        engine="R stats::binom.test(b, b + c) (exact, default) or base chi-square (asymptotic)",
        inference="exact binomial on discordants (default); asymptotic chi-square 1 df, continuity option off by default",
        interval="unavailable (no verified paired effect interval)", null_value=None, alternatives=("two.sided",),
        estimand="P(event, first) - P(event, second)", orientation="first minus second",
        effects=(_E["diff.paired_risk_difference"], _E["ratio.matched_or"]),
        sample_policy="complete pairs", contract_id="CON-C25", reference_candidates=("PF002",),
        limitations=("b + c = 0: descriptive only, status no_informative_pairs", "paired RD / matched OR intervals not "
                     "provided"), **_CAT),
    "cochran_q": Capability(
        "C26", "cochran_q", _UNVERIFIED, design="k >= 3 matched binary conditions (wide), complete blocks",
        roles={"conditions": "categorical (binary, same categories)"}, estimator="condition event proportions",
        engine="R base direct Q formula; optional pairwise stats::binom.test (exact McNemar)",
        inference="chi-square, df = k - 1 (asymptotic); pairwise exact McNemar, Holm default / BH / Bonferroni / none",
        interval="none", null_value=None, alternatives=("two.sided",), estimand="equality of k matched proportions",
        orientation="condition order as selected", sample_policy="complete blocks", contract_id="CON-C26",
        reference_candidates=("PF022",),
        limitations=("no varying block: status no_informative_blocks (descriptive only)",), **_CAT),
})


# W1.03 rank and distribution tests (C28-C37, owner decision A-02). Exact = permutation distribution (DP over doubled
# average ranks; conditional on ties when forced), asymptotic = tie-corrected normal / chi-square without continuity
# correction; auto is exact only for untied small samples; a forced exact beyond the enumeration limits is refused.
_RANK = dict(family="Nonparametric", operations=_ops(ordinary=True, code=True), packages=("stats",),
             reference_candidates=("PF002", "PF011", "PF012", "PF023"))
_EXACT_ASYM = ("exact permutation (auto when untied and n < 50; forced exact with ties = conditional on the tied ranks, "
               "<= 200 nonzero differences / <= 100 observations) or asymptotic normal, tie-corrected, no continuity "
               "correction; two-sided exact = doubled smaller inclusive tail")
_MRB = _E["rank.matched_rank_biserial"]
_T.update({
    "sign_one_sample": Capability(
        "C28", "sign_one_sample", _UNVERIFIED, design="one sample",
        roles={"dependent": "continuous or ordinal (ordinal: reference mapped to its category position)"},
        estimator="#positive among nonzero differences x - reference", engine="R stats::binom.test(#pos, #nonzero, 0.5)",
        effects=(_E["prob.positive_sign"],),
        inference="exact binomial", interval="Clopper-Pearson for P(difference > 0 | difference != 0)",
        alternatives=_T_ALTS, estimand="P(x > reference | x != reference)", orientation="x minus reference",
        sample_policy="complete cases; zeros excluded and counted; all zero -> no_nonzero_differences",
        contract_id="CON-C28", **_RANK),
    "sign_paired": Capability(
        "C29", "sign_paired", _UNVERIFIED, design="paired (two columns)", roles={"first": "continuous or ordinal",
                                                                                 "second": "continuous or ordinal"},
        estimator="#positive among nonzero differences first - second", engine="R stats::binom.test(#pos, #nonzero, 0.5)",
        effects=(_E["prob.positive_sign"],),
        inference="exact binomial", interval="Clopper-Pearson for P(first > second | first != second)",
        alternatives=_T_ALTS, estimand="P(first > second | different)", orientation="first minus second",
        sample_policy="complete pairs; zeros excluded and counted; all zero -> no_nonzero_differences",
        contract_id="CON-C29", **_RANK),
    "wilcoxon_one_sample": Capability(
        "C30", "wilcoxon_one_sample", _UNVERIFIED, design="one sample", roles={"dependent": "continuous (ordinal refused)"},
        estimator="V = sum of positive ranks of x - reference (zeros dropped)", engine="R base (DP exact / normal)",
        inference=_EXACT_ASYM, interval="none (no Hodges-Lehmann interval)", alternatives=_T_ALTS,
        estimand="symmetry of x - reference about 0", orientation="x minus reference", effects=(_MRB,),
        sample_policy="complete cases; zeros dropped and counted; all zero refused", contract_id="CON-C30", **_RANK),
    "wilcoxon_paired": Capability(
        "C31", "wilcoxon_paired", _UNVERIFIED, design="paired (two columns)", roles={"first": "continuous (ordinal refused)",
                                                                                     "second": "continuous (ordinal refused)"},
        estimator="V = sum of positive ranks of first - second (zeros dropped)", engine="R base (DP exact / normal)",
        inference=_EXACT_ASYM, interval="none", alternatives=_T_ALTS, estimand="symmetry of first - second about 0",
        orientation="first minus second", effects=(_MRB,),
        sample_policy="complete pairs; zeros dropped and counted; all zero refused", contract_id="CON-C31", **_RANK),
    "mann_whitney": Capability(
        "C32", "mann_whitney", _UNVERIFIED, design="two independent groups",
        roles={"dependent": "continuous or ordinal", "group": "categorical (two chosen)"},
        estimator="U for the first group (ties 1/2)", engine="R base (DP exact / normal)", inference=_EXACT_ASYM,
        interval="none", alternatives=_T_ALTS, estimand="P(first > second) + 0.5 P(first = second)",
        orientation="first group vs second group",
        effects=(_E["rank.prob_superiority"], _E["rank.rank_biserial"]),
        sample_policy=_COMPLETE.replace(" (>= 3 required)", ""), contract_id="CON-C32",
        limitations=("distributional test; a location / median claim needs equal shapes",), **_RANK),
    "kruskal_wallis": Capability(
        "C33", "kruskal_wallis", _UNVERIFIED, design="k >= 2 independent groups",
        roles={"dependent": "continuous or ordinal", "group": "categorical"}, estimator="H (global tie correction)",
        engine="R stats::kruskal.test", inference="chi-square, df = k - 1 (asymptotic)", interval="none",
        alternatives=("two.sided",), estimand="identical distributions across groups", orientation="group order",
        effects=(_E["rank.epsilon2_kw"],),
        sample_policy="complete cases", contract_id="CON-C33", **_RANK),
    "friedman": Capability(
        "C34", "friedman", _UNVERIFIED, design="k >= 3 related conditions (wide), complete blocks",
        roles={"conditions": "continuous or ordinal"}, estimator="Friedman Q (within-block ranks, tie-corrected)",
        engine="R stats::friedman.test", inference="chi-square, df = k - 1 (asymptotic)", interval="none",
        alternatives=("two.sided",), estimand="identical within-block distributions", orientation="condition order",
        effects=(_E["rank.kendall_w"],),
        sample_policy="complete blocks; all blocks tied -> all_blocks_tied", contract_id="CON-C34", **_RANK),
    "ks_two_sample": Capability(
        "C35", "ks_two_sample", _UNVERIFIED, design="two independent groups",
        roles={"dependent": "continuous or ordinal", "group": "categorical (two chosen)"},
        estimator="D = sup |F1 - F2|", engine="R stats::ks.test",
        inference="exact (continuous null; untied only) or asymptotic Kolmogorov limit; ties: exact refused, asymptotic "
                  "flagged conservative", interval="none", alternatives=("two.sided",),
        estimand="equality of the two distributions", orientation="nondirectional (two-sided)",
        sample_policy="complete cases", contract_id="CON-C35",
        limitations=("two-sided only", "no exact tied / discrete KS method"), **_RANK),
    "dunn": Capability(
        "C36", "dunn", _UNVERIFIED, design="k >= 2 independent groups",
        roles={"dependent": "continuous or ordinal", "group": "categorical"},
        estimator="difference of pooled mean ranks (all groups ranked together)", engine="R base formulas",
        inference="z with tie-corrected pooled variance, two-sided normal, no continuity correction; Holm default, BH / "
                  "Bonferroni / none; adjustment on the log scale", interval="none", alternatives=("two.sided",),
        estimand="pairwise mean-rank differences", orientation="earlier group minus later group (group order)",
        sample_policy="complete cases", contract_id="CON-C36", **_RANK),
    "pairwise_wilcoxon": Capability(
        "C37", "pairwise_wilcoxon", _UNVERIFIED,
        design="independent groups (re-ranked per pair) | 3+ related conditions (signed rank per pair, complete blocks)",
        roles={"dependent": "continuous or ordinal (independent)", "group": "categorical (independent)",
               "conditions": "continuous (paired; ordinal refused)"},
        estimator="U for the earlier group | V of later minus earlier", engine="R base (DP exact / normal)",
        inference=_EXACT_ASYM + "; Holm default, BH / Bonferroni / none", interval="none", alternatives=("two.sided",),
        estimand="pairwise stochastic ordering / symmetry of paired differences",
        orientation="independent: earlier vs later group; paired: later minus earlier condition",
        sample_policy="independent: complete cases; paired: blocks complete on every condition (one family sample)",
        contract_id="CON-C37", limitations=("pairwise deletion for the paired family is not offered",),
        effects=(_E["rank.rank_biserial"], _E["rank.matched_rank_biserial"]), **_RANK),
})


# W1.02 inherited ordinary analyses now carrying an explicit configuration and typed record (C05-C12, C15-C17,
# C40-C42; owner decision A-01). Defaults preserved (Type III sum contrasts, GG, Holm, Welch pairwise for Welch ANOVA);
# nothing is switched automatically. Every refusal / nonestimable state is reported, never a zero or fake p.
_ANOVA_EFFECTS = (_E["var.partial_eta2"], _E["var.generalized_eta2"], _E["diff.emm_pairwise"])
_ANOVA_SAMPLE = ("complete cases of the outcome and factors (>= 3); every factor cell must be observed (an empty cell "
                 "is not estimable and refused)")
_POSTHOC = ("C10 pairwise emmeans contrasts on the fitted model: earlier minus later level; p adjustment Holm (default), "
            "Tukey, Bonferroni or none, family = all pairs of one factor; the interval adjustment emmeans applied is "
            "stated per table (simultaneous or unadjusted)")
_NONEST = ("zero residual variance (perfect fit): not estimable, refused before any F / p (never p = 0)",)
_SS = {
    "3": dict(estimand="Type III: each term adjusted for every other term incl. higher-order interactions, sum-to-zero "
                       "contrasts (conditional on the declared coding)", inference="F = MS_term / MSE (Type III SS)"),
    "2": dict(estimand="Type II: each term adjusted for all terms that do not contain it (marginality); main effects "
                       "are hard to interpret when an interaction is present", inference="F = MS_term / MSE (Type II SS)"),
    "1": dict(estimand="Type I: sequential, each term adjusted only for the terms before it in the factor order "
                       "(order-sensitive in unbalanced designs)", inference="F = MS_term / MSE (Type I sequential SS)"),
}
_COR_VARIANTS = {
    "pearson": dict(capability_id="C15", contract_id="CON-C15", effects=(_E["cor.pearson"],),
                    estimand="Pearson correlation of complete pairs", inference="t = r sqrt((n - 2) / (1 - r^2)), df = n - 2",
                    interval="Fisher-z interval (none at |r| = 1)"),
    "spearman": dict(capability_id="C16", contract_id="CON-C16", effects=(_E["cor.spearman"],),
                     estimand="Spearman rank correlation (average ranks)",
                     inference="exact AS 89 (n <= 9, no ties), Edgeworth (10-1290, no ties), asymptotic t otherwise; the "
                               "route used is recorded per result (p_method)", interval="none (no validated rank interval)"),
    "kendall": dict(capability_id="C18", contract_id="CON-C18", effects=(_E["cor.kendall_tau_b"],),
                    estimand="Kendall tau-b", inference="exact permutation (no ties, n < 50) or asymptotic normal with "
                    "tie-corrected variance, no continuity correction", interval="none"),
}
_LOGIT_COMMON = dict(design="independent observations, unweighted", null_value=0.0, alternatives=("two.sided",),
                     sample_policy="complete cases of the outcome and predictors (>= 3)")
_T.update({
    "anova_oneway": Capability(
        "C05", "anova_oneway", _UNVERIFIED, "ANOVA", design="k >= 2 independent groups, one factor",
        roles={"dependent": "continuous", "factors": "categorical"}, estimator="group means; one-way sums of squares",
        engine="R afex::aov_car(type = 3) (identical to every SS type for one factor) + stats::aov sums of squares",
        inference="F = MS_effect / MSE, df = (k - 1, N - k)", interval="emmeans t intervals for means and contrasts",
        null_value=0.0, alternatives=("two.sided",), estimand="all k group means equal (omnibus F)",
        orientation="pairwise: earlier minus later level (factor order)",
        effects=(_E["var.eta2.oneway"], _E["var.omega2.oneway"]) + _ANOVA_EFFECTS, sample_policy=_ANOVA_SAMPLE,
        packages=("afex", "emmeans", "car"), contract_id="CON-C05",
        reference_candidates=("PF026:anova.effects", "PF026:eta.ncf", "PF037:effectsize_anova", "PF021"),
        limitations=(_POSTHOC,) + _NONEST + ("omnibus F and pairwise contrasts are separate hypotheses",)),
    "anova_welch": Capability(
        "C06", "anova_welch", _UNVERIFIED, "ANOVA", design="k >= 2 independent groups, unequal variances allowed",
        roles={"dependent": "continuous", "factor": "categorical"}, estimator="group means and variances",
        engine="R stats::oneway.test(var.equal = FALSE); pairwise stats::t.test(var.equal = FALSE)",
        inference="Welch F with fractional df2 (preserved, never rounded); pairwise Welch t, Holm default",
        interval="per-comparison Welch t intervals (unadjusted, labelled)", null_value=0.0, alternatives=("two.sided",),
        estimand="all k group means equal, variances not assumed equal",
        orientation="pairwise: first minus second group (group order)",
        effects=(_E["var.eta2.welch_approx"], _E["diff.welch_pairwise"]),
        sample_policy="complete cases; every group needs >= 2 observations and a nonzero variance (Welch weights n / s^2)",
        packages=("effectsize",), contract_id="CON-C06", reference_candidates=("PF021:welch",),
        limitations=("a group with zero variance or a single observation makes the Welch weights undefined: not "
                     "estimable, refused", "no ordinary omega^2 from the Welch F; the eta^2 is effectsize's "
                     "approximation (retained, labelled)", "Tukey is not offered (it assumes a common variance)")),
    "anova_factorial": Capability(
        "C07", "anova_factorial", _UNVERIFIED, "ANOVA", design="2-5 crossed between-subject factors, full hierarchy",
        roles={"dependent": "continuous", "factors": "categorical (2-5)"}, estimator="cell means; full-factorial OLS",
        engine="R afex::aov_car(type = 3 | 2) (sum-to-zero contrasts); Type I: stats::anova(lm) sequential",
        inference=_SS["3"]["inference"], interval="emmeans t intervals for marginal means and contrasts",
        null_value=0.0, alternatives=("two.sided",), estimand=_SS["3"]["estimand"],
        orientation="pairwise: earlier minus later level; Type I term order = factor order",
        effects=_ANOVA_EFFECTS, sample_policy=_ANOVA_SAMPLE, packages=("afex", "emmeans", "car"), contract_id="CON-C07",
        reference_candidates=("PF021:balanced", "PF021:unbalanced", "PF033:car_balanced", "PF033:car_unbalanced"),
        variants={"ss_type": {k: MappingProxyType(v) for k, v in _SS.items()}},
        limitations=(_POSTHOC,) + _NONEST + (
            "Type III default; Type II / Type I only on explicit choice (owner decision A-01); estimands differ in "
            "unbalanced designs", "generalized eta^2 treats every factor as manipulated (none observed)")),
    "ancova": Capability(
        "C08", "ancova", _UNVERIFIED, "ANOVA", design="1-2 between-subject factors + 1-3 continuous covariates",
        roles={"dependent": "continuous", "factors": "categorical", "covariates": "continuous"},
        estimator="OLS with factors (full factorial) + additive covariates", engine="R afex::aov_car(type = 3, "
        "factorize = FALSE); covariates mean-centred on the analysed rows; emmeans at the covariate means",
        inference="Type III F (sum-to-zero contrasts), same fit for adjusted means and contrasts",
        interval="emmeans t intervals (same-fit covariance)", null_value=0.0, alternatives=("two.sided",),
        estimand="adjusted group means at the covariate means (equal weights over other factors)",
        orientation="pairwise: earlier minus later level", effects=_ANOVA_EFFECTS,
        sample_policy="one complete-case sample for the ANOVA, the adjusted means and the slopes test",
        packages=("afex", "emmeans"), contract_id="CON-C08",
        reference_candidates=("PF032:emmeans_equal_and_proportional", "PF006"),
        variants={"emm_weights": {
            "equal": MappingProxyType(dict(estimand="adjusted group means at the covariate means; EQUAL weights over the "
                                                    "levels of the other factor")),
            "proportional": MappingProxyType(dict(estimand="adjusted group means at the covariate means; weights "
                                                           "PROPORTIONAL to the observed level frequencies of the "
                                                           "other factor"))}},
        limitations=(_POSTHOC,) + _NONEST + (
            "homogeneity of slopes is tested separately (all factor x covariate interactions) and never switches the "
            "model", "adjusted means are model predictions at the covariate means, not observed data")),
    "anova_rm": Capability(
        "C09", "anova_rm", _UNVERIFIED, "ANOVA", design="1-2 within-subject factors, long format, complete participants",
        roles={"dependent": "continuous", "id": "any", "within": "categorical"},
        estimator="univariate repeated-measures ANOVA (participant x condition cells)",
        engine="R afex::aov_ez(type = 3, correction = GG); car univariate tests for GG / HF",
        inference="F on the within-subject error stratum; Greenhouse-Geisser corrected df / p primary (default); "
                  "uncorrected and Huynh-Feldt reported", interval="emmeans t intervals", null_value=0.0,
        alternatives=("two.sided",), estimand="equal condition means (within-subject effects)",
        orientation="pairwise: earlier minus later level", effects=_ANOVA_EFFECTS,
        sample_policy="participants with every within-subject cell (afex); n counts participants, not rows",
        packages=("afex", "emmeans"), contract_id="CON-C09", reference_candidates=("PF021:rm", "PF033:afex_rm"),
        limitations=(_POSTHOC, "two-level within factors need no sphericity correction (epsilon = 1, not listed)",
                     "Mauchly is reported only where defined; a non-significant Mauchly does not prove sphericity")),
    "anova_mixed": Capability(
        "C09", "anova_mixed", _UNVERIFIED, "ANOVA", design="1-2 within- and 1-2 between-subject factors, long format",
        roles={"dependent": "continuous", "id": "any", "within": "categorical", "between": "categorical"},
        estimator="univariate mixed-design ANOVA (split plot)", engine="R afex::aov_ez(type = 3, correction = GG)",
        inference="between effects on the between-subject error; within and within x between effects on the within "
                  "stratum with GG correction (primary), uncorrected and HF reported", interval="emmeans t intervals",
        null_value=0.0, alternatives=("two.sided",), estimand="equal means for each between / within term",
        orientation="pairwise: earlier minus later level", effects=_ANOVA_EFFECTS,
        sample_policy="participants with every within-subject cell (afex); n counts participants",
        packages=("afex", "emmeans"), contract_id="CON-C09", reference_candidates=("PF021:rm", "PF033:afex_rm"),
        limitations=(_POSTHOC, "GG / HF apply only to within-subject terms, never to between-subject effects")),
    "lm": Capability(
        "C11", "lm", _UNVERIFIED, "Regression", design="independent observations, unweighted OLS",
        roles={"dependent": "continuous", "predictors": "any", "nonlinear": "continuous (optional)"},
        estimator="ordinary least squares (stats::lm), treatment (dummy) coding", engine="R stats::lm",
        inference="Wald t on the residual df n - p; term tests by nested F (drop1, marginality)",
        interval="coefficient t intervals; mean-response confidence interval and new-observation prediction interval "
                 "at user-declared points (distinct quantities, optional)", null_value=0.0, alternatives=("two.sided",),
        estimand="OLS coefficients: change in the mean outcome per unit / vs the reference level",
        orientation="per unit increase / level minus reference level",
        effects=(_E["coef.ols"], _E["coef.std_beta"], _E["var.r2"], _E["var.adj_r2"]),
        sample_policy="complete cases of the outcome and predictors (>= 3)", packages=("effectsize", "emmeans", "lmtest", "car", "ggplot2"),
        contract_id="CON-C11", reference_candidates=("PF020:ols", "PF010", "PF018"),
        limitations=("aliased (rank-deficient) designs are refused: not estimable",) + _NONEST + (
            "the prediction interval assumes independent, homoskedastic Gaussian errors; predictions outside the "
            "observed range are extrapolations (flagged)", "standardized coefficients come from a separate refit")),
    "lm_hierarchical": Capability(
        "C12", "lm_hierarchical", _UNVERIFIED, "Regression", design="nested OLS blocks on one complete-case sample",
        roles={"dependent": "continuous", "block1": "any", "block2": "any", "block3": "any (optional)"},
        estimator="OLS per cumulative block", engine="R stats::lm + stats::anova (consecutive pairs)",
        inference="F-change of each step vs the previous step on the step's residual df", interval="final-model coefficient t intervals",
        null_value=0.0, alternatives=("two.sided",), estimand="increment in explained variance of each added block",
        orientation="each step vs the previous step", effects=(_E["var.delta_r2"], _E["var.partial_r2_step"],
                                                               _E["f2.incremental"], _E["coef.ols"]),
        sample_policy="every step on the same complete cases of all blocks (>= 3)", packages=(), contract_id="CON-C12",
        reference_candidates=("PF018:nested",),
        limitations=("steps are nested by construction (cumulative blocks); no non-nested comparison",
                     "a step that adds only aliased columns is refused (not estimable)") + _NONEST),
    "cor_pair": Capability(
        "C15", "cor_pair", _UNVERIFIED, "Correlation", design="paired observations of two variables (complete pairs)",
        roles={"x": "continuous or ordinal", "y": "continuous or ordinal"}, estimator="correlation coefficient",
        engine="R stats::cor.test", inference=_COR_VARIANTS["pearson"]["inference"],
        interval=_COR_VARIANTS["pearson"]["interval"], null_value=0.0, alternatives=("two.sided",),
        estimand=_COR_VARIANTS["pearson"]["estimand"], orientation="x with y (symmetric)",
        effects=(_E["cor.pearson"],), sample_policy="complete pairs (>= 3)", packages=(), contract_id="CON-C15",
        reference_candidates=("PF023:pearson", "PF023:spearman", "PF023:kendall"),
        variants={"method": {k: MappingProxyType(v) for k, v in _COR_VARIANTS.items()}},
        limitations=("|r| = 1: the test is degenerate; no interval, warning status",
                     "a constant variable is refused before R (correlation undefined)")),
    "cor_partial": Capability(
        "C17", "cor_partial", _UNVERIFIED, "Correlation", design="x, y and k control variables on common complete rows",
        roles={"x": "continuous or ordinal", "y": "continuous or ordinal", "controls": "continuous or ordinal (1-5)"},
        estimator="partial correlation (ppcor)", engine="R ppcor::pcor.test",
        inference="t = r sqrt((n - 2 - k) / (1 - r^2)), df = n - 2 - k (k = control columns, full rank required)",
        interval="Fisher z with n - 3 - k (Pearson only; none at |r| = 1 or n - 3 - k <= 0)", null_value=0.0,
        alternatives=("two.sided",), estimand="correlation of x and y with the controls held fixed",
        orientation="x with y (symmetric)", effects=(_E["cor.partial_pearson"],),
        sample_policy="common complete rows of x, y and every control (>= 3)", packages=("ppcor",),
        contract_id="CON-C17", reference_candidates=("PF023:partial",),
        variants={"method": {
            "pearson": MappingProxyType(dict(effects=(_E["cor.partial_pearson"],))),
            "spearman": MappingProxyType(dict(effects=(_E["cor.partial_spearman"],),
                                              estimand="partial correlation of the ranks (every variable ranked)",
                                              interval="none (no validated partial Spearman interval)"))}},
        limitations=("collinear (rank-deficient) controls are refused: the df would be wrong",
                     "n - 2 - k <= 0 is refused (no df for the test)")),
    "logistic": Capability(
        "C40", "logistic", _UNVERIFIED, "Regression", roles={"dependent": "binary", "predictors": "any"},
        estimator="maximum likelihood (stats::glm binomial, logit link)", engine="R stats::glm(family = binomial()); "
        "detectseparation::detect_separation", inference="Wald z per coefficient; likelihood-ratio term tests (drop1)",
        interval="profile-likelihood intervals for B (Wald if profiling fails, labelled), exponentiated for the OR",
        estimand="log odds of the modelled event (explicit event category; the other category is the reference)",
        orientation="per unit / level vs reference level; > 0 = event more likely",
        effects=(_E["ratio.or.logistic"], _E["pseudo_r2.mcfadden"], _E["pseudo_r2.tjur"]),
        packages=("detectseparation", "ggplot2"), contract_id="CON-C40",
        reference_candidates=("PF024:binary", "PF020:logit", "PF040:complete_and_nonseparated"),
        limitations=("separation (infinite estimates) is flagged: the separated terms are not estimable, no automatic "
                     "bias reduction", "aliased designs are refused", "an odds ratio is not a risk ratio"),
        **_LOGIT_COMMON),
    "ordinal_reg": Capability(
        "C41", "ordinal_reg", _UNVERIFIED, "Regression", roles={"dependent": "ordinal (3+ categories)", "predictors": "any"},
        estimator="maximum likelihood cumulative logit (proportional odds)", engine="R ordinal::clm(link = \"logit\")",
        inference="Wald z per coefficient; likelihood-ratio term tests", interval="Wald intervals on the log-odds scale, exponentiated",
        estimand="logit P(Y <= j) = theta_j - x'B: B > 0 shifts responses to HIGHER categories",
        orientation="per unit / level vs reference level; > 0 = higher categories more likely",
        effects=(_E["ratio.cumulative_or"], _E["pseudo_r2.mcfadden"]), packages=("ordinal",), contract_id="CON-C41",
        reference_candidates=("PF024:ordinal",),
        limitations=("the proportional-odds check is a diagnostic; it never switches the model",
                     "category probabilities are model predictions that sum to 1 at every grid point"),
        **_LOGIT_COMMON),
    "multinom_reg": Capability(
        "C42", "multinom_reg", _UNVERIFIED, "Regression", roles={"dependent": "categorical (3+)", "predictors": "any"},
        estimator="maximum likelihood baseline-category logit", engine="R nnet::multinom, then Newton-Raphson to the maximum likelihood (fitting rule 2, B2-STAT-D03)",
        inference="Wald z per category coefficient (Hessian); Type II likelihood-ratio term tests (car::Anova's "
                  "definition, every reduced model fitted by rule 2)",
        interval="Wald intervals on the log scale, exponentiated (RRR)",
        estimand="log odds of each category vs the explicit reference category",
        orientation="category vs reference category, per unit / level vs reference level",
        effects=(_E["ratio.rrr.multinomial"], _E["pseudo_r2.mcfadden"]), packages=("nnet", "lpSolveAPI"),
        contract_id="CON-C42", reference_candidates=("PF024:multi",),
        limitations=("a singular information matrix is refused: not estimable (sparse categories; also a separated "
                     "fit whose information is numerically singular, otherwise separation is flagged as below)",
                     "non-convergence is flagged, never presented as a converged fit",
                     "converged = stationary at the maximum (Newton decrement <= 1e-6 SE); otherwise flagged "
                     "[multinom.fit.not_at_mle]",
                     "complete / quasi-complete separation (no finite maximum; linear-programming certificate "
                     "re-verified before it is reported) is flagged [multinom.fit.separation], never presented as "
                     "converged; a check that cannot be completed (including contradicting solver answers) is "
                     "flagged [multinom.fit.not_at_mle] unless the information bound proves the maximum exists; a fit "
                     "whose information has collapsed to the rounding level is never presented as converged",
                     "numerical resolution of the separation check: categories that overlap by about 1e-9 SD or less "
                     "are treated as separated (flagged [multinom.fit.separation] although a finite maximum exists "
                     "in exact arithmetic); overlaps of about 1e-8 to 1e-7 SD may be flagged [multinom.fit.not_at_mle] "
                     "instead of converged (rounding tolerance 1e-9 of the certificate and the design basis)"),
        **_LOGIT_COMMON),
})
_T.update({
    "cor_matrix": Capability(
        "C15", "cor_matrix", _UNVERIFIED, "Correlation", design="pairwise correlations of 2-15 variables (pairwise deletion)",
        roles={"variables": "continuous or ordinal (2-15)"}, estimator="correlation per pair on that pair's complete rows",
        engine="R psych::corr.test(use = \"pairwise\")", inference="t on n_pair - 2 df per pair; family adjustment over all "
        "pairs (Holm default, BH, Bonferroni, none)", interval="Fisher z, fixed 95 % (Pearson only, n_pair > 3)",
        null_value=0.0, alternatives=("two.sided",), estimand="Pearson correlation of each pair",
        orientation="variable_1 with variable_2 (symmetric)", effects=(_E["cor.pearson"],),
        sample_policy="pairwise deletion: every pair has its own complete rows and n", packages=("psych",),
        contract_id="CON-C15", reference_candidates=("PF013:pairwise",),
        variants={"method": {
            "pearson": MappingProxyType(dict(capability_id="C15", contract_id="CON-C15", effects=(_E["cor.pearson"],))),
            "spearman": MappingProxyType(dict(capability_id="C16", contract_id="CON-C16", effects=(_E["cor.spearman"],),
                                              estimand="Spearman correlation of each pair (average ranks)",
                                              interval="none (no validated rank interval)"))}},
        limitations=("the interval level is fixed at 95 % (no confidence option)", "pairs differ in their rows: n per pair",
                     "psych's Spearman p uses the t approximation")),
    # inherited comparison of a Gaussian and an ordinal fit of the same Likert outcome: not a Milestone A capability
    # (feature status stays RETAINED_LEGACY, its legacy capability ID is kept); typed so that its two estimates are
    # never presented as one estimand
    "likert_sensitivity": Capability(
        "", "likert_sensitivity", FeatureStatus.RETAINED_LEGACY, "Regression",
        design="one numeric ordinal outcome fitted twice: Gaussian (codes) and cumulative logit",
        roles={"dependent": "ordinal (numeric codes)", "predictors": "any"},
        estimator="stats::lm on the codes and ordinal::clm on the ordered categories", engine="R stats::lm + ordinal::clm",
        inference="Wald t (Gaussian) and Wald z (ordinal) per term; agreement of direction and significance",
        interval="none reported by the comparison table", null_value=0.0, alternatives=("two.sided",),
        estimand="two different estimands per term: mean code change (Gaussian) and cumulative log odds (ordinal)",
        orientation="per unit / vs reference level", effects=(_E["coef.ols"], _E["ratio.cumulative_or"]),
        sample_policy="complete cases of the outcome and predictors", packages=("ordinal", "stats"),
        limitations=("the two coefficients are on different scales and are never compared by size",
                     "AIC values of the two fits are not comparable")),
})

# Beta.2 (directive section 6, A-02 / C23 / C24 / C27): Rev4 Milestone A section 2.2 ("Preserve existing tables/history
# and build canonical typed records behind them") and A2 (C23-24, C27 "existing ... enhancements"). The inherited
# association analyses keep their RETAINED_LEGACY feature status, their builders and their tables unchanged; a read-only
# adapter (core.typed_adapters._assoc_table / _assoc_2x2) types the values of those tables. No stored record migrates.
_ASSOC = dict(family="Categorical Association", operations=_ops(ordinary=True, code=True), packages=("stats",),
              sample_policy="complete cases on both variables; categories with no observations omitted (C23 / C24); "
                            "rows outside the chosen categories excluded and counted (C27)")
_T.update({
    "assoc_table": Capability(
        "C23", "assoc_table", FeatureStatus.RETAINED_LEGACY, design="two categorical variables, r x c table of "
        "observed categories", roles={"row": "categorical", "col": "categorical"}, estimator="observed cell counts",
        engine="R stats::chisq.test(tab, correct = Yates only when chosen and the table is 2 x 2)",
        inference="Pearson chi-square, df = (r - 1)(c - 1), no continuity correction",
        interval="none (Cramer's V and phi are reported without an interval)", null_value=None,
        alternatives=("two.sided",), estimand="independence of the row and column variables",
        orientation="row categories x column categories in category order (phi sign follows it)",
        effects=(_E["assoc.cramer_v"], _E["assoc.phi"]), contract_id="CON-C23",
        reference_candidates=("PF002:chi_square_sparse", "PF011:PF011_2x2", "PF022"),
        limitations=("phi only for a 2 x 2 table", "sparse expected counts are warned about, never switched to "
                     "another test automatically"),
        variants={"test": {
            "chisq": MappingProxyType({}),
            "chisq_yates": MappingProxyType(dict(
                inference="chi-square with Yates continuity correction (user-selected; applied to a 2 x 2 table only, "
                          "Pearson otherwise); Cramer's V from the uncorrected chi-square")),
            "fisher": MappingProxyType(dict(
                capability_id="C24", contract_id="CON-C24", engine="R stats::fisher.test(tab, workspace = 2e7)",
                inference="Fisher's exact conditional test, two-sided by probability ordering (fixed margins); the "
                          "Pearson chi-square is reported alongside", reference_candidates=("PF002", "PF022:fisher.*"),
                limitations=("an exact test that exceeds the workspace is refused with a pointer to the Monte Carlo "
                             "option; never switched automatically",))),
            "fisher_mc": MappingProxyType(dict(
                capability_id="C24", contract_id="CON-C24",
                engine="R stats::fisher.test(tab, simulate.p.value = TRUE, B = 1e5) after set.seed(seed)",
                inference="Monte Carlo p of Fisher's test (100,000 tables, user seed) for tables larger than 2 x 2; "
                          "a 2 x 2 table is never simulated (exact p, labelled exact)",
                reference_candidates=("PF002", "PF022:fisher.*"),
                limitations=("Monte Carlo p is approximate (simulation error) and reproducible only with the same "
                             "seed", "2 x 2 tables: exact p, the seed is not used")))}},
        **_ASSOC),
    "assoc_2x2": Capability(
        "C27", "assoc_2x2", FeatureStatus.RETAINED_LEGACY, design="2 x 2 table: exposure / group x binary outcome",
        roles={"outcome": "categorical (event and reference chosen)", "group": "categorical (exposed and comparison "
                                                                              "chosen)"},
        estimator="a, b = exposed event / reference; c, d = comparison event / reference",
        engine="R base formulas + stats::fisher.test (conditional OR, exact p) / stats::chisq.test",
        inference="Fisher's exact test (default), Pearson chi-square or Yates-corrected chi-square (user-selected)",
        interval="OR Woolf log Wald; RR Katz log Wald; RD Newcombe hybrid score (Wilson); conditional OR exact",
        null_value=None, alternatives=("two.sided",),
        estimand="association of the chosen exposure with the chosen event (unadjusted)",
        orientation="exposed vs comparison group, event vs reference category (RD = exposed - comparison)",
        effects=(_E["ratio.odds_ratio.woolf"], _E["ratio.odds_ratio.conditional"], _E["ratio.risk_ratio"],
                 _E["diff.risk_difference"], _E["assoc.phi"]), contract_id="CON-C27",
        reference_candidates=("PF011:PF011_2x2", "PF022:rd.* / rr.* / fisher.*", "PF002"),
        limitations=("unadjusted measures; case-control sampling does not identify risks",
                     "a zero cell makes the sample OR / RR 0 or infinite: typed nonestimable unless the explicit "
                     "Haldane-Anscombe option is chosen (never applied silently)"),
        variants={"zero_cells": {
            "none": MappingProxyType({}),
            "haldane": MappingProxyType(dict(
                estimator="0.5 added to every cell when a cell is zero (Haldane-Anscombe, user-selected) for the "
                          "sample OR, RR and their intervals; RD, phi and the conditional OR use the observed counts"))}},
        **_ASSOC),
})


# v1.6.0 workstream B (rel): reliability routes R01-R08 (binding CONTRACTS.md section 2). Implemented, not verified
# before the formal gate; refusals are typed (analysis.route_refusals, ids in analysis.reliability.REL_REFUSALS).
_REL = dict(design="one sample of respondents x items (wide)", sample_policy="listwise complete cases on all items "
            "(and the declared cluster); pairwise deletion refused (r01.alpha.pairwise)", null_value=None,
            alternatives=("two.sided",), operations=_ops(ordinary=True, code=True))
_REL_BOOT = ("respondent (or declared-cluster) bootstrap, B = 2000 default, L'Ecuyer-CMRG stream from the recorded "
             "seed, index matrix SHA-256 stored; BCa (jackknife acceleration) or percentile; > 5 % invalid replicates "
             "withhold the interval (r08.ci.unstable_bootstrap); Wald refused (r08.ci.unverified_method)")
_T.update({
    "rel_alpha": Capability(
        "R01", "rel_alpha", _UNVERIFIED, "Reliability", roles={"items": "item scores (>= 2)", "cluster": "optional"},
        estimator="raw alpha k/(k-1)[1 - sum s_j^2 / s_X^2]; standardized alpha k rbar / (1 + (k-1) rbar); item-rest r "
                  "and alpha if deleted on the same sample (R04)", engine="R stats (direct formulas)",
        inference="none (coefficient)", interval=_REL_BOOT + "; Feldt (1965) F interval on request",
        estimand="internal-consistency reliability of the unit-weighted sum score under essential tau-equivalence",
        packages=(), contract_id="CON-R01", reference_candidates=("PF045", "PF107"),
        limitations=("negative alpha reported as computed", "constant item: standardized alpha refused "
                     "(r01.alpha.std.constant_item)", "zero total variance refused"), **_REL),
    "rel_omega": Capability(
        "R02", "rel_omega", _UNVERIFIED, "Reliability", roles={"items": "item scores (>= 3)", "cluster": "optional"},
        estimator="one-factor ML (stats::factanal on the correlation matrix, 10 deterministic starts, objective-"
                  "selected); omega_t = (sum lambda)^2 / 1'S1 primary, model-implied secondary; standardized, weighted",
        engine="R stats::factanal", inference="none (coefficient); fit chi-square / RMSEA as diagnostics",
        interval=_REL_BOOT, estimand="reliability of the unit-weighted sum score under the congeneric one-factor model",
        packages=(), contract_id="CON-R02", reference_candidates=("PF045", "PF108"),
        limitations=("Heywood refused (r02.omega.heywood)", "k < 3 refused", "correlated errors refused (CFA v1.8)",
                     "ordinal items need explicit interval treatment (r02.omega.ordinal_unconfirmed)"), **_REL),
    "rel_omega_h": Capability(
        "R03", "rel_omega_h", _UNVERIFIED, "Reliability", roles={"items": "item scores (>= 3 per group factor)"},
        estimator="exploratory Schmid-Leiman (psych::omega fm = ml, oblimin) or exploratory bifactor (bifactorT on ML "
                  "extraction); omega_h = (sum g)^2 / 1'R1, omega_t, ECV, omega_hs", engine="R psych / GPArotation",
        inference="none", interval="none (not verified)", estimand="general-factor saturation, conditional on the "
        "exploratory hierarchical / bifactor solution (OWN-160-07)", packages=("psych", "GPArotation"),
        contract_id="CON-R03", reference_candidates=("PF108",),
        limitations=("confirmatory bifactor refused (r03.omega_h.cfa_bifactor)", "2 group factors refused",
                     "inadmissible solutions refused", "VERIFY route: ships only if its predeclared calibration "
                     "passes (OWN-160-09)"), **_REL),
    "rel_split_half": Capability(
        "R05", "rel_split_half", _UNVERIFIED, "Reliability", roles={"items": "item scores (>= 2)", "cluster": "optional"},
        estimator="one declared split; Spearman-Brown 2r/(1+r) (equal halves), Flanagan-Rulon for any split",
        engine="R stats (direct formulas)", inference="none", interval=_REL_BOOT, estimand="split-half reliability of "
        "the declared split", packages=(), contract_id="CON-R05", reference_candidates=("PF045", "PF107"),
        limitations=("max-split search refused", "Spearman-Brown on unequal halves refused"), **_REL),
    "rel_kr": Capability(
        "R07", "rel_kr", _UNVERIFIED, "Reliability", roles={"items": "0/1 items (>= 2)"},
        estimator="KR-20 (n - 1 variances, = raw alpha); KR-21 with population moments (restrictive)",
        engine="R stats (direct formulas)", inference="none", interval="Feldt F interval for KR-20 on request",
        estimand="internal consistency of a 0/1-scored test", packages=(), contract_id="CON-R07",
        reference_candidates=("PF107",), limitations=("non-0/1 items refused", "KR-21 warned under unequal "
                                                       "difficulty"), **_REL),
    "rel_ordinal": Capability(
        "R06", "rel_ordinal", _UNVERIFIED, "Reliability", roles={"items": "ordinal / binary items (<= 8 categories)"},
        estimator="two-step polychoric / tetrachoric (psych, correct = 0, no smoothing); ordinal alpha and latent "
                  "omega (MINRES) on the latent-response scale; Green-Yang observed-score omega",
        engine="R psych + mvtnorm", inference="none", interval=_REL_BOOT + " (re-estimated polychoric matrix)",
        estimand="latent-response reliability (labelled) and observed sum-score reliability (Green-Yang)",
        packages=("psych", "mvtnorm"), contract_id="CON-R06", reference_candidates=("PF108",),
        limitations=("empty bivariate cells / unobserved categories refused", "non-PD refused",
                     "latent coefficient as observed-score reliability refused", "VERIFY route (OWN-160-09)"), **_REL),
    "rel_compare": Capability(
        "R08", "rel_compare", _UNVERIFIED, "Reliability", roles={"items": "item scores", "cluster": "optional"},
        estimator="difference of a coefficient (raw alpha or omega total) between two item sets on identical "
                  "respondents", engine="R stats", inference="none", interval=_REL_BOOT + " (paired: same resamples)",
        estimand="paired difference in reliability between two scale versions", packages=(), contract_id="CON-R08",
        reference_candidates=("PF107",), limitations=("different-sample comparison refused as paired",), **_REL),
})
REL_KEYS = frozenset({"rel_alpha", "rel_omega", "rel_omega_h", "rel_split_half", "rel_kr", "rel_ordinal",
                      "rel_compare"})


# Inherited (alpha.2) analyses typed in W1.02: IMPLEMENTED_UNVERIFIED like C01-C04 (never VERIFIED before the W1.10 gate)
TYPED_EXISTING = frozenset({"t_one_sample", "t_independent", "t_welch", "t_paired", "anova_oneway", "anova_welch",
                            "anova_factorial", "ancova", "anova_rm", "anova_mixed", "lm", "lm_hierarchical",
                            "cor_pair", "cor_partial", "logistic", "ordinal_reg", "multinom_reg",
                            "cor_matrix", "likert_sensitivity"})


# Production analyses that are NEW in Alpha.3 (not inherited from the accepted alpha.2 baseline): their records are
# IMPLEMENTED_UNVERIFIED until the formal W1.10 gate; every other unconfigured key stays RETAINED_LEGACY.
NEW_KEYS = frozenset({"glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma",
                      "lm_robust", "boot_mean", "boot_paired", "boot_two_group",
                      "equivalence_tost", "noninferiority",
                      "prop_one", "binom_exact", "prop_two", "gof_chisq", "mcnemar", "cochran_q",
                      "sign_one_sample", "sign_paired", "wilcoxon_one_sample", "wilcoxon_paired", "mann_whitney",
                      "kruskal_wallis", "friedman", "ks_two_sample", "dunn", "pairwise_wilcoxon"}) | REL_KEYS


# The production analyses whose ordinary result carries a model-prediction table (predicted means / probabilities /
# fitted means with intervals at a grid or at user-declared points). The `prediction` operation is derived from this
# builder fact, like `plot` from n_plots: before beta.2 `_surfaces` never set it, so the AUD2-09 correction (GLM
# prediction = True) was overwritten by False for every analysis (B2-HIST-D03).
PREDICTION_KEYS = frozenset({"glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma",   # "Predicted means"
                             "lm",                                                          # "Predictions: ..." (predict_at)
                             "logistic",                                                    # "Predicted probabilities"
                             "ordinal_reg", "multinom_reg",                                 # "Predicted category probabilities"
                             "likert_sensitivity"})                                         # "Predictions"


# Alpha.4 C-04: the production analyses whose one-predictor test the Statistical Screening workspace runs
# (analysis.screening.METHOD_KEYS maps each screening method to one of these; the page refuses any other).
SCREENING_KEYS = frozenset({"cor_pair", "t_welch", "t_independent", "mann_whitney", "anova_oneway", "anova_welch",
                            "kruskal_wallis", "assoc_table", "logistic",
                            # Alpha.5 REQ-02: one-predictor count regressions of a declared count outcome
                            "glm_poisson", "glm_nb2", "glm_quasipoisson"})


def _surfaces(spec: Any) -> Mapping[str, bool]:
    """The operations an existing production analysis actually has (parity, Architecture contract section 3):
    ordinary run; recorded-code export (exporters write a reproduction bundle for every ordinary result, subject to
    historical.resolve); standard plots exactly when the builder allocates plot files (n_plots); AMD when a single-level
    discovery family opens / transfers its candidates into it; screening when the Statistical Screening workspace runs its
    one-predictor test (SCREENING_KEYS). An available operation is NOT a verified one: feature
    status says that."""
    from statexplore.analysis.approaches import GROUPS     # B-03: Compare approaches exists for registered members

    members = {a.key for g in GROUPS for a in g.members}
    return _ops(ordinary=True, code=True, plot=spec.n_plots > 0, amd=spec.key in AMD_DESTINATIONS.values(),
                comparison=spec.key in members, screening=spec.key in SCREENING_KEYS,
                prediction=spec.key in PREDICTION_KEYS, mi_pool=_mi_pool_allowed(spec.key))


def _mi_pool_allowed(key: str) -> bool:
    from statexplore.mi.routes import mi_pool_allowed     # the MI route registry is the single authority

    return mi_pool_allowed(key)


def _build() -> Mapping[str, Capability]:
    from dataclasses import replace

    from statexplore.analysis.builders import SPECS
    out: dict[str, Capability] = {}
    for i, spec in enumerate(SPECS):
        if spec.key in out:
            raise RegistryError(f"duplicate production key {spec.key}")
        typed = _T.get(spec.key)
        if typed is not None:   # a declared variant must be exactly the builder's own option domain (parity)
            opts = {o.key: o for o in spec.options}
            for k, table in typed.variants.items():
                if k not in opts or sorted(map(str, table)) != sorted(str(c[0]) for c in opts[k].choices or []):
                    raise RegistryError(f"{spec.key}: variant option {k!r} does not match the analysis's choices")
        if typed is not None and typed.operations.get("prediction") and spec.key not in PREDICTION_KEYS:
            # a declared operation is never silently overwritten by the derived surfaces (B2-HIST-D03)
            raise RegistryError(f"{spec.key}: declares a prediction operation the builder does not have")
        if typed is not None and not typed.capability_id:   # a typed legacy analysis keeps its legacy capability ID
            typed = replace(typed, capability_id=f"L{i + 1:03d}")
        out[spec.key] = replace(typed, operations=_surfaces(spec)) if typed else Capability(
            f"L{i + 1:03d}", spec.key, FeatureStatus.RETAINED_LEGACY, spec.family,
            roles={s.key: s.kind for s in spec.slots}, packages=tuple(spec.packages),
            operations=_surfaces(spec), sample_policy=spec.missing_data or "",
            limitations=("retained legacy behaviour; no configuration, estimand or effect contract in the registry yet",))
    missing = (set(_T) | set(AMD_DESTINATIONS.values())) - set(out)
    if missing:
        raise RegistryError(f"registry records without a production analysis: {sorted(missing)}")
    return MappingProxyType(out)


_REGISTRY: Mapping[str, Capability] | None = None


def registry() -> Mapping[str, Capability]:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = _build()
    return _REGISTRY


def capability(production_key: str) -> Capability:
    try:
        return registry()[production_key]
    except KeyError:
        raise RegistryError(f"unknown analysis {production_key!r}: not in the capability registry") from None


def allows(production_key: str, operation: str) -> bool:
    """Whether `operation` is available for a registered analysis (unknown key or operation: RegistryError)."""
    if operation not in OPERATIONS:
        raise RegistryError(f"unknown operation {operation!r}")
    return bool(capability(production_key).operations[operation])


def require(production_key: str, operation: str) -> Capability:
    if not allows(production_key, operation):
        raise RegistryError(f"{production_key}: operation {operation!r} is not available in the capability registry")
    return capability(production_key)


def refusal(production_key: str, operation: str) -> str:
    """The ONE eligibility check every surface consults (W1-AUD-06): "" when `operation` is available, otherwise the
    reason it is not. Kinds outside the registry (mixed models, survey, comparisons, descriptives ...) are not governed
    by it yet and keep their existing behaviour ("")."""
    if operation == "mi_pool" and production_key in registry():
        cid, why = mi_pool_refusal(production_key)
        return f"{why} [{cid}]" if cid else ""
    try:
        ok = allows(production_key, operation)
    except RegistryError as e:
        if operation not in OPERATIONS:
            raise
        return "" if "unknown analysis" in str(e) else str(e)
    return "" if ok else f"'{operation}' is not an available operation for '{production_key}' in the capability registry"


def compatible_approaches(production_key: str, options: Mapping[str, Any] | None = None) -> list[Any]:
    """B-03: the other registered approaches to the same question for this analysis and configuration (fail closed:
    an unknown key raises; an analysis without a comparison operation has none)."""
    from statexplore.analysis.approaches import compatible

    if not allows(production_key, "comparison"):
        return []
    return compatible(production_key, options)


def amd_destination(family: str) -> str:
    """The production analysis an AMD candidate of a single-level `family` is opened in (fail closed)."""
    key = AMD_DESTINATIONS.get(family)
    if key is None:
        raise RegistryError(f"discovery family {family!r} has no registered single-level destination")
    require(key, "amd")
    return key


def configured(production_key: str, options: Mapping[str, Any]) -> Capability:
    """The capability of an explicit configuration; refuses one the record does not declare (fail closed).

    The admissible option domains are the production analysis's own Option definitions (the same ones
    framework.validate enforces before a fit), intersected with what the record declares: the registry can never
    accept a configuration the builder would refuse, or the reverse (parity)."""
    from statexplore.analysis.builders import BY_KEY

    cap = capability(production_key)
    if cap.feature_status is FeatureStatus.RETAINED_LEGACY and production_key not in _T:
        raise RegistryError(f"{production_key}: retained legacy analysis has no typed configuration yet")
    spec_opts = {o.key: o for o in BY_KEY[production_key].options}
    unknown = set(options) - set(spec_opts)
    if unknown:
        raise RegistryError(f"{production_key}: undeclared option(s) {sorted(unknown)}")
    alt_opt = spec_opts.get("alternative")
    if alt_opt:
        alt = options.get("alternative", alt_opt.default)
    else:   # C39 states its side through the beneficial direction (no default: unstated is refused)
        alt = {"higher_better": "greater", "lower_better": "less"}.get(options.get("direction"), "two.sided") \
            if "direction" in spec_opts else "two.sided"
    if alt not in cap.alternatives or alt_opt and alt not in [c[0] for c in alt_opt.choices or []]:
        raise RegistryError(f"{production_key}: alternative {alt!r} is not a declared configuration")
    if "conf" in spec_opts:
        conf_opt = spec_opts["conf"]
        conf = options.get("conf", conf_opt.default)
        if type(conf) not in (int, float) or not math.isfinite(conf) or not conf_opt.min <= conf <= conf_opt.max:
            raise RegistryError(f"{production_key}: confidence level {conf!r} outside [{conf_opt.min}, {conf_opt.max}]")
    if "mu" in spec_opts:
        mu = options.get("mu", spec_opts["mu"].default)
        if type(mu) not in (int, float) or not math.isfinite(mu):
            raise RegistryError(f"{production_key}: test value {mu!r} is not a finite number")
    for k, o in spec_opts.items():        # every choice the builder would refuse is refused here too (parity)
        if o.kind == "choice" and k in options and options[k] not in [c[0] for c in o.choices or []]:
            raise RegistryError(f"{production_key}: {k} = {options[k]!r} is not a declared choice")
    parts, over = [], {}
    for k, table in cap.variants.items():
        val = options.get(k, spec_opts[k].default)
        if val not in table:
            raise RegistryError(f"{production_key}: {k} = {val!r} is not a declared configuration variant")
        over.update(table[val])
        parts.append(f"{k}={val}")
    if parts:
        from dataclasses import replace

        cap = replace(cap, variant=",".join(parts), **over)
    return cap


# ---- v1.5.0 A08 (F140-AUD-T01): stable ids of GUI refusals ----------------------------------------------------------
# Every control that is disabled because something is refused / unavailable shows a visible line "Unavailable: <reason>
# [<ID>]" next to it (gui/widgets/refusal_note.py). The ids are declared ONLY here (id -> what is refused); pages never
# invent their own. The human reason shown with an id is the specific one of the moment (often a registry / route text,
# e.g. refusal() above); the id stays stable across wordings. Studio prediction refusals keep their PRED-* ids
# (viz.predict) and the AMD validation deferrals their amd.validation.* ids (AMD_VALIDATION_DEFERRED).
UI_REFUSALS: Mapping[str, str] = MappingProxyType({
    "UI-RESULT-EMPTY": "result action: no result is shown yet",
    "UI-RESULT-TABLES": "result action: the result has no tables",
    "UI-RESULT-PLOTS": "result action: no standard plots from stored plot data for this result",
    "UI-RESULT-COMPARE": "result action: approach comparison is not available for this result",
    "UI-CODE-VIEW": "code window: the selected code view does not apply to this result",
    "UI-CODE-BUNDLE": "code window: the capability registry does not offer a reproducibility bundle for this analysis",
    "UI-CODE-BUNDLE-VIEW": "code window: a bundle holds the exact script or its visualization, not the selected view",
    "UI-MIXED-COMPARE": "mixed models: the mixed vs GEE approach comparison is refused for this fit",
    "UI-STUDIO-ROUTE": "survey / validation: no Visualization Studio route for this result",
    "UI-STUDIO-SNAPSHOT": "Visualization Studio: export / save refused, the drawn plot is out of date",
    "UI-STUDIO-NO-PROJECT": "Visualization Studio: save refused, no project is open",
    "UI-SCREEN-SEND": "screening: the stored record cannot be sent to Automated Model Discovery",
    "UI-VAL-TARGET": "AMD validation: a prediction target is not available for this search",
    "UI-DISC-STRUCTURE": "AMD: a covariance / random-effect structure is not offered with a higher-level cluster",
    "UI-DISC-WORKFLOW-B": "AMD: search settings not used by workflow B (the fixed part is locked)",
    "UI-VIEW-OPTIONS": "main window: this page has no separate list / options pane",
    "UI-R-START": "main window: R could not be started",
    # v1.5.0 Missing Data & Imputation workspace (migui); MI capability ids (statexplore.mi.capabilities /
    # mi.route_capabilities) are shown with their own ids (see refusal_id)
    "UI-MI-NO-DATA": "missing data workspace: no dataset is open",
    "UI-MI-NO-VIEW": "missing data workspace: no frozen analysis view yet (choose variables and freeze the view)",
    "UI-MI-NO-PLAN": "missing data workspace: no recommended / confirmed imputation plan yet",
    "UI-MI-UNCONFIRMED": "missing data workspace: the plan shown has not been confirmed by the user",
    "UI-MI-RUNNING": "missing data workspace: an imputation run or pooled analysis is in progress",
    "UI-MI-NO-SET": "missing data workspace: no imputation set is selected",
    "UI-MI-NO-RESULT": "missing data workspace: no pooled / sensitivity result is shown",
    "UI-MI-NO-ANALYSIS": "missing data workspace: the analysis and its variables are not fully specified",
    "UI-MI-SENS-UNLOCKED": "missing data workspace: the sensitivity scenario set is not locked (prespecified) yet",
    # v1.5.0 A08 follow-up (fix workstream): the two sites that still explained a refusal by tooltip only
    "UI-STUDIO-FAVOURITE": "Visualization Studio: a recent (unsaved) plot cannot be marked as a favourite",
    "UI-TEACH-BACKEND": "Teaching interaction plots: the flexplot backend is not installed",
})


def refusal_id(ref_id: str) -> str:
    """What a visible refusal id refuses: a GUI id (UI_REFUSALS) or a v1.5 MI capability id (mi.capabilities, MI route
    / metric ids of mi.route_capabilities). RegistryError for anything else (fail closed)."""
    if ref_id in UI_REFUSALS:
        return UI_REFUSALS[ref_id]
    from statexplore.mi.capabilities import MI_CAPABILITIES
    from statexplore.mi.route_capabilities import METRIC_REFUSALS, ROUTE_IDS, ROUTE_REFUSAL_IDS

    if ref_id in MI_CAPABILITIES:
        return MI_CAPABILITIES[ref_id].reason
    if ref_id in METRIC_REFUSALS:
        return METRIC_REFUSALS[ref_id]
    if ref_id in set(ROUTE_IDS.values()) | set(ROUTE_REFUSAL_IDS.values()):
        return f"MI route capability {ref_id}"
    raise RegistryError(f"unknown refusal id {ref_id!r}: not a GUI refusal (UI_REFUSALS) or an MI capability id")


def ui_refusal(ref_id: str) -> str:
    """What the GUI refusal id `ref_id` refuses (A08); RegistryError for an id not declared in UI_REFUSALS."""
    try:
        return UI_REFUSALS[ref_id]
    except KeyError:
        raise RegistryError(f"unknown GUI refusal id {ref_id!r}: not declared in registry.UI_REFUSALS") from None


# v1.5.0 (workstream mi): the missing-data / MI capability ids (refusals, blocking flags, unavailable states) are
# defined in statexplore.mi.capabilities; this is the registry's single lookup for them (fail closed).
def mi_capability(capability_id: str) -> Any:
    """The MI capability record of `capability_id` (statexplore.mi.capabilities.MICapability); unknown id: RegistryError."""
    from statexplore.mi.capabilities import MI_CAPABILITIES

    cap = MI_CAPABILITIES.get(capability_id)
    if cap is None:
        raise RegistryError(f"unknown MI capability id {capability_id!r}")
    return cap


def mi_pool_refusal(production_key: str) -> tuple[str, str]:
    """v1.5.0 (migui): (MI capability id, human reason) why a pooled MI analysis of `production_key` is refused, or
    ("", "") when it is available. Text and ids come from statexplore.mi.routes / mi.route_capabilities (fail closed:
    an unknown analysis raises RegistryError)."""
    capability(production_key)
    from statexplore.mi.routes import refusal_text

    return refusal_text(production_key)
