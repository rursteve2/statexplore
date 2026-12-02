"""Central capability registry (W1.01, ARCH-01, PDS-27) -- PROVISIONAL (directive SX-REV4-W0W1-01, track 2).

One record per production analysis key. A record states what the method is (design, roles and scales, estimator and
engine, inference, interval, null / alternatives, effect definitions, sample policy), which operations it is eligible
for, and its FEATURE status, which is distinct from a result's EXECUTION status (core/typed_result.py).

Only the four t-test configurations (C01-C04) carry an explicit configuration in this first slice; every other key
of analysis.builders.SPECS is registered as RETAINED_LEGACY with no advertised operation beyond the existing ordinary
analysis. Unknown keys and unknown configurations fail closed (RegistryError). Production keys stay the method IDs used
by results, projects and exports; capability IDs are separate and never shown as UI labels.

Feature status follows the Milestone A draft (section 2.1): nothing here is VERIFIED_SUPPORTED until the formal W1 gate
(capability contract, independent oracle, Fable and external review); C01-C04 are IMPLEMENTED_UNVERIFIED.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping

REGISTRY_VERSION = "alpha3-dev-3"

# Single-level AMD (discovery) family -> the production analysis a candidate is opened / transferred into. This is the
# ONLY copy of the mapping: discovery.detail (full analysis) and analysis.models (comparison-set transfer) read it here,
# and the parity tests check it against discovery.space.FAMILIES and analysis.comparison.FAMILY_LABELS.
AMD_DESTINATIONS: Mapping[str, str] = MappingProxyType(
    {"gaussian": "lm", "binomial": "logistic", "ordinal": "ordinal_reg", "multinomial": "multinom_reg"})


class FeatureStatus(str, Enum):
    PROPOSED = "proposed"
    IMPLEMENTED_UNVERIFIED = "implemented_unverified"
    VERIFIED_SUPPORTED = "verified_supported"
    UNSUPPORTED = "unsupported"
    RETAINED_LEGACY = "retained_legacy"


OPERATIONS = ("ordinary", "amd", "screening", "diagnostics", "comparison", "code", "plot", "prediction")


class RegistryError(LookupError):
    """Unknown capability or configuration: refused, never guessed."""


@dataclass(frozen=True)
class EffectDef:
    measure: str              # label as produced by the builder ("Cohen's d", "Hedges' g", "Cohen's d_z")
    estimand: str             # explicit definition
    denominator: str
    orientation: str
    ci_method: str
    ci_status: FeatureStatus  # an interval whose method is not yet established is never advertised as verified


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

    @property
    def config_id(self) -> str:
        """Identity of the statistical configuration. Deliberately independent of REGISTRY_VERSION: registry metadata
        (operations, wording, evidence) can change without changing what a stored test means."""
        return f"{self.capability_id}:{self.production_key}:cfg{self.config_version}"


def _ops(**on: bool) -> Mapping[str, bool]:
    bad = set(on) - set(OPERATIONS)
    if bad:
        raise RegistryError(f"unknown operation(s) {sorted(bad)}")
    return MappingProxyType({k: bool(on.get(k, False)) for k in OPERATIONS})


_COMPLETE = "complete cases of the assigned variables (>= 3 required); excluded rows counted in n_excluded"
_T_ALTS = ("two.sided", "less", "greater")
_UNVERIFIED = FeatureStatus.IMPLEMENTED_UNVERIFIED
# W0-D14: d / g intervals are the exact noncentral-t inversion (analysis.builders._NCT_R), keeping effectsize 1.0.3's
# estimator, standardizer, noncentrality df and Hedges J. Results computed before the correction carry no ci_method
# column; core.typed_result reads them under configuration 1 with LEGACY_D_G_CI (unsupported: inaccurate at large t).
NCT_EXACT = "exact noncentral-t inversion (numerically integrated CDF), d limits = ncp limits x sqrt(1/n terms); g = d x J"
LEGACY_D_G_CI = ("effectsize 1.0.3 optim() inversion of qt(ncp = ) (results before W0-D14): inaccurate when a bound's "
                 "noncentrality exceeds about 37.6")
_D_ONE = EffectDef("Cohen's d", "(mean - test value) / SD", "sample SD", "mean minus test value",
                   NCT_EXACT + " (df = n - 1)", _UNVERIFIED)
_G_ONE = EffectDef("Hedges' g", "d x J(n - 1), J = exact gamma-ratio correction", "sample SD", "mean minus test value",
                   NCT_EXACT + " (df = n - 1)", _UNVERIFIED)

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
        effects=(EffectDef("Cohen's d", "mean difference / pooled SD", "pooled SD", "first minus second level",
                           NCT_EXACT + " (Student t, df = n1 + n2 - 2)", _UNVERIFIED),
                 EffectDef("Hedges' g", "d x J(n1 + n2 - 2), J = exact gamma-ratio correction", "pooled SD",
                           "first minus second level", NCT_EXACT + " (Student t, df = n1 + n2 - 2)", _UNVERIFIED)),
        sample_policy=_COMPLETE, packages=("car",), operations=_ops(ordinary=True, code=True),
        contract_id="CON-C02", reference_candidates=("PF011_pooled", "PF018:student"), config_version=2),
    "t_welch": Capability(
        "C03", "t_welch", _UNVERIFIED, "t-tests", design="two independent groups",
        roles={"dependent": "continuous", "group": "categorical (exactly 2 levels)"}, estimator="difference of group means",
        engine="R stats::t.test(var.equal = FALSE)", inference="Welch t, Welch-Satterthwaite df",
        interval="Welch t interval for the mean difference", null_value=0.0, alternatives=_T_ALTS,
        estimand="mean(level 1) - mean(level 2), factor level order", orientation="first level minus second level",
        effects=(EffectDef("Cohen's d", "mean difference / unpooled (average) SD", "sqrt((s1^2 + s2^2) / 2)",
                           "first minus second level", NCT_EXACT + " (Welch t and Welch df; effectsize convention)",
                           FeatureStatus.PROPOSED),
                 EffectDef("Hedges' g", "unpooled d x J(Welch df)", "sqrt((s1^2 + s2^2) / 2)",
                           "first minus second level", NCT_EXACT + " (Welch t and Welch df; effectsize convention)",
                           FeatureStatus.PROPOSED)),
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
        effects=(EffectDef("Cohen's d_z", "mean(d) / sd(d), d = first - second", "SD of the paired differences",
                           "first minus second", "exact noncentral-t inversion (owner decision W0-Q01)", _UNVERIFIED),),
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
_T.update({
    "glm_poisson": Capability(
        "C43", "glm_poisson", _UNVERIFIED, "Regression", estimator="maximum likelihood (IRLS)",
        limitations=("log link only; no zero-inflation / hurdle / mixed counts; Pearson dispersion is a diagnostic, "
                     "never an automatic correction", "an all-zero count level / cell is refused (infinite estimate)"), roles={"dependent": "count (integer >= 0)",
                                                                  "predictors": "any", "exposure": "positive (optional)"},
        engine="R stats::glm(family = poisson(link = \"log\"), control epsilon 1e-11, maxit 200)",
        inference="Wald z, dispersion 1", estimand="log expected count (rate with exposure); exp(B) = rate / count ratio",
        orientation="per unit / vs reference level", contract_id="CON-C43", **_GLM_COMMON),
    "glm_nb2": Capability(
        "C44", "glm_nb2", _UNVERIFIED, "Regression", estimator="maximum likelihood, theta estimated (MASS::glm.nb)",
        limitations=("theta at the Poisson boundary is refused: no finite SE of theta, or an NB2 log-likelihood not above "
                     "the Poisson one by more than 1e-6; no Poisson-vs-NB2 boundary test",
                     "log link only"), roles={"dependent": "count (integer >= 0)", "predictors": "any",
                                                              "exposure": "positive (optional)"},
        engine="R MASS::glm.nb(link = log, MASS default control; Poisson boundary refused)",
        inference="Wald z, covariance conditional on estimated theta; nested LRT refits theta",
        estimand="log expected count (rate with exposure); theta, alpha = 1 / theta", orientation="per unit / vs reference level",
        contract_id="CON-C44", packages=("MASS",), **_GLM_COMMON),
    "glm_quasipoisson": Capability(
        "C45", "glm_quasipoisson", _UNVERIFIED, "Regression", estimator="quasi-likelihood (IRLS), Pearson scale", roles={"dependent": "count (integer >= 0)",
                                                                       "predictors": "any", "exposure": "positive (optional)"},
        engine="R stats::glm(family = quasipoisson(link = \"log\"), control epsilon 1e-11, maxit 200)",
        inference="Wald t on residual df, Pearson scale; nested deviance F", estimand="log expected count; exp(B) ratio",
        orientation="per unit / vs reference level", contract_id="CON-C45",
        limitations=("no likelihood: logLik / AIC / BIC / LRT unavailable (typed, not 0)",), **_GLM_COMMON),
    "glm_gamma": Capability(
        "C46", "glm_gamma", _UNVERIFIED, "Regression", estimator="maximum quasi-likelihood (IRLS), Pearson scale", roles={"dependent": "positive continuous", "predictors": "any"},
        engine="R stats::glm(family = Gamma(link = \"log\"), control epsilon 1e-11, maxit 200)",
        inference="Wald t on residual df, Pearson scale; nested deviance F (approximate)",
        estimand="log expected mean; exp(B) = mean ratio (not an incidence rate ratio)", orientation="per unit / vs reference level",
        contract_id="CON-C46",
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
                     "no cluster / survey / GLM robust covariance")),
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
        null_value=0.0, alternatives=_T_ALTS, estimand="P(event | group 1) - P(event | group 2)",
        orientation="first group minus / over second group", sample_policy=_ROWS, contract_id="CON-C20",
        reference_candidates=("PF022",),
        limitations=("zero cells: RR / OR typed unavailable (no automatic 0.5 correction)",), **_CAT),
    "gof_chisq": Capability(
        "C22", "gof_chisq", _UNVERIFIED, design="one categorical variable", roles={"variable": "categorical"},
        estimator="observed category counts", engine="R stats::chisq.test(counts, p = prespecified)",
        inference="Pearson chi-square, df = k - 1", interval="none", null_value=None, alternatives=("two.sided",),
        estimand="category distribution vs prespecified probabilities", orientation="category order",
        effects=(EffectDef("Cohen's w", "sqrt(X2 / n)", "n", "nondirectional", "none", _UNVERIFIED),),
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
_MRB = EffectDef("Matched rank-biserial correlation", "(W+ - W-) / (W+ + W-) over nonzero differences", "W+ + W-",
                 "positive = differences tend to be positive", "unavailable (no verified interval)", FeatureStatus.PROPOSED)
_T.update({
    "sign_one_sample": Capability(
        "C28", "sign_one_sample", _UNVERIFIED, design="one sample",
        roles={"dependent": "continuous or ordinal (ordinal: reference mapped to its category position)"},
        estimator="#positive among nonzero differences x - reference", engine="R stats::binom.test(#pos, #nonzero, 0.5)",
        inference="exact binomial", interval="Clopper-Pearson for P(difference > 0 | difference != 0)",
        alternatives=_T_ALTS, estimand="P(x > reference | x != reference)", orientation="x minus reference",
        sample_policy="complete cases; zeros excluded and counted; all zero -> no_nonzero_differences",
        contract_id="CON-C28", **_RANK),
    "sign_paired": Capability(
        "C29", "sign_paired", _UNVERIFIED, design="paired (two columns)", roles={"first": "continuous or ordinal",
                                                                                 "second": "continuous or ordinal"},
        estimator="#positive among nonzero differences first - second", engine="R stats::binom.test(#pos, #nonzero, 0.5)",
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
        effects=(EffectDef("Probability of superiority", "U / (n1 n2)", "n1 n2", "first vs second", "unavailable",
                           FeatureStatus.PROPOSED),
                 EffectDef("Rank-biserial correlation (= Cliff's delta)", "2 U / (n1 n2) - 1", "n1 n2",
                           "first vs second", "unavailable", FeatureStatus.PROPOSED)),
        sample_policy=_COMPLETE.replace(" (>= 3 required)", ""), contract_id="CON-C32",
        limitations=("distributional test; a location / median claim needs equal shapes",), **_RANK),
    "kruskal_wallis": Capability(
        "C33", "kruskal_wallis", _UNVERIFIED, design="k >= 2 independent groups",
        roles={"dependent": "continuous or ordinal", "group": "categorical"}, estimator="H (global tie correction)",
        engine="R stats::kruskal.test", inference="chi-square, df = k - 1 (asymptotic)", interval="none",
        alternatives=("two.sided",), estimand="identical distributions across groups", orientation="group order",
        effects=(EffectDef("epsilon squared", "(H - k + 1) / (n - k), untruncated", "n - k", "nondirectional", "none",
                           _UNVERIFIED),),
        sample_policy="complete cases", contract_id="CON-C33", **_RANK),
    "friedman": Capability(
        "C34", "friedman", _UNVERIFIED, design="k >= 3 related conditions (wide), complete blocks",
        roles={"conditions": "continuous or ordinal"}, estimator="Friedman Q (within-block ranks, tie-corrected)",
        engine="R stats::friedman.test", inference="chi-square, df = k - 1 (asymptotic)", interval="none",
        alternatives=("two.sided",), estimand="identical within-block distributions", orientation="condition order",
        effects=(EffectDef("Kendall's W", "Q / (n (k - 1))", "n (k - 1)", "nondirectional", "none", _UNVERIFIED),),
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
        contract_id="CON-C37", limitations=("pairwise deletion for the paired family is not offered",), **_RANK),
})


# Production analyses that are NEW in Alpha.3 (not inherited from the accepted alpha.2 baseline): their records are
# IMPLEMENTED_UNVERIFIED until the formal W1.10 gate; every other unconfigured key stays RETAINED_LEGACY.
NEW_KEYS = frozenset({"glm_poisson", "glm_nb2", "glm_quasipoisson", "glm_gamma",
                      "lm_robust", "boot_mean", "boot_paired", "boot_two_group",
                      "equivalence_tost", "noninferiority",
                      "prop_one", "binom_exact", "prop_two", "gof_chisq", "mcnemar", "cochran_q",
                      "sign_one_sample", "sign_paired", "wilcoxon_one_sample", "wilcoxon_paired", "mann_whitney",
                      "kruskal_wallis", "friedman", "ks_two_sample", "dunn", "pairwise_wilcoxon"})


def _surfaces(spec: Any) -> Mapping[str, bool]:
    """The operations an existing production analysis actually has (parity, Architecture contract section 3):
    ordinary run; recorded-code export (exporters write a reproduction bundle for every ordinary result, subject to
    historical.resolve); standard plots exactly when the builder allocates plot files (n_plots); AMD when a single-level
    discovery family opens / transfers its candidates into it. An available operation is NOT a verified one: feature
    status says that."""
    from statexplore.analysis.approaches import GROUPS     # B-03: Compare approaches exists for registered members

    members = {a.key for g in GROUPS for a in g.members}
    return _ops(ordinary=True, code=True, plot=spec.n_plots > 0, amd=spec.key in AMD_DESTINATIONS.values(),
                comparison=spec.key in members)


def _build() -> Mapping[str, Capability]:
    from dataclasses import replace

    from statexplore.analysis.builders import SPECS
    out: dict[str, Capability] = {}
    for i, spec in enumerate(SPECS):
        if spec.key in out:
            raise RegistryError(f"duplicate production key {spec.key}")
        typed = _T.get(spec.key)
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
    if cap.feature_status is FeatureStatus.RETAINED_LEGACY:
        raise RegistryError(f"{production_key}: retained legacy analysis has no typed configuration yet")
    spec_opts = {o.key: o for o in BY_KEY[production_key].options}
    unknown = set(options) - set(spec_opts)
    if unknown:
        raise RegistryError(f"{production_key}: undeclared option(s) {sorted(unknown)}")
    alt_opt = spec_opts.get("alternative")
    alt = options.get("alternative", alt_opt.default) if alt_opt else "two.sided"
    if alt not in cap.alternatives or alt_opt and alt not in [c[0] for c in alt_opt.choices or []]:
        raise RegistryError(f"{production_key}: alternative {alt!r} is not a declared configuration")
    conf_opt = spec_opts["conf"]
    conf = options.get("conf", conf_opt.default)
    if type(conf) not in (int, float) or not math.isfinite(conf) or not conf_opt.min <= conf <= conf_opt.max:
        raise RegistryError(f"{production_key}: confidence level {conf!r} outside [{conf_opt.min}, {conf_opt.max}]")
    if "mu" in spec_opts:
        mu = options.get("mu", spec_opts["mu"].default)
        if type(mu) not in (int, float) or not math.isfinite(mu):
            raise RegistryError(f"{production_key}: test value {mu!r} is not a finite number")
    return cap
