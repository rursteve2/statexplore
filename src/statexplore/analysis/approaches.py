"""Compatible statistical approaches (B-03): which production analyses answer the same question from the same role
assignment, what each one estimates, and which fit criteria are commensurate between them.

The list is declarative and closed: an analysis that is not a member of a group has no compatible approaches (the
Compare action is disabled with that reason), and nothing is inferred from names. Membership never implies that the
approaches estimate the same quantity -- each member states its estimand, and the comparison shows them side by side
without choosing a winner.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping


@dataclass(frozen=True)
class Approach:
    key: str                                   # production analysis key
    label: str
    estimand: str
    options: Mapping[str, Any] = field(default_factory=dict)    # fixed options that define this approach
    slots: Mapping[str, str] = field(default_factory=dict)      # canonical role -> this analysis's slot
    likelihood: str = ""      # "ml": ordinary likelihood (AIC/BIC); "quasi": none; "same_fit": same model, other SE


@dataclass(frozen=True)
class ApproachGroup:
    id: str
    label: str
    roles: tuple[str, ...]
    members: tuple[Approach, ...]
    relation: str             # how the members relate (shown with every comparison)
    level_roles: tuple[str, ...] = ()          # roles whose two categories some members take as options

    def member(self, key: str, options: Mapping[str, Any] | None = None) -> Approach | None:
        opts = options or {}
        for a in self.members:
            if a.key == key and all(opts.get(k, v) == v for k, v in a.options.items()):
                return a
        return None


def _same(*roles: str) -> Mapping[str, str]:
    return MappingProxyType({r: r for r in roles})


_TWO = ("dependent", "group")
_PAIR = ("first", "second")
GROUPS: tuple[ApproachGroup, ...] = (
    ApproachGroup(
        "two_independent", "Two independent groups, numeric outcome", _TWO, (
            Approach("t_independent", "Student t (pooled variance)", "difference in means (first minus second "
                     "group); pooled-variance SE, df = n1 + n2 - 2", slots=_same(*_TWO)),
            Approach("t_welch", "Welch t (unequal variances)", "the same difference in means; Welch SE and "
                     "Satterthwaite df", slots=_same(*_TWO)),
            Approach("mann_whitney", "Mann-Whitney U (rank based)", "a DIFFERENT estimand: stochastic superiority / "
                     "location shift on ranks, not the difference in means", slots=_same(*_TWO)),
            Approach("boot_two_group", "Bootstrap difference in means", "the difference in means with a "
                     "nonparametric bootstrap interval (seeded resampling within groups)", slots=_same(*_TWO)),
        ),
        "Student and Welch estimate the same mean difference with different SE and df; rank and bootstrap methods "
        "answer related but different questions (rank: a different estimand).", level_roles=("group",)),
    ApproachGroup(
        "paired", "Paired measurements", _PAIR, (
            Approach("t_paired", "Paired t", "mean of the paired differences (first minus second)", slots=_same(*_PAIR)),
            Approach("wilcoxon_paired", "Wilcoxon signed-rank", "a DIFFERENT estimand: symmetry of the paired "
                     "differences about 0 (pseudo-median), not their mean", slots=_same(*_PAIR)),
            Approach("sign_paired", "Sign test", "a DIFFERENT estimand: the median difference (signs only)",
                     slots=_same(*_PAIR)),
            Approach("boot_paired", "Bootstrap mean difference", "the mean paired difference with a bootstrap "
                     "interval (pairs resampled)", slots=_same(*_PAIR)),
        ), "Paired t and the bootstrap target the mean difference; the signed-rank and sign tests target other "
           "location summaries of the same differences."),
    ApproachGroup(
        "one_sample", "One sample against a test value", ("dependent",), (
            Approach("t_one_sample", "One-sample t", "mean minus the test value", slots=_same("dependent")),
            Approach("wilcoxon_one_sample", "Wilcoxon signed-rank (one sample)", "a DIFFERENT estimand: "
                     "pseudo-median minus the test value", slots=_same("dependent")),
            Approach("sign_one_sample", "Sign test (one sample)", "a DIFFERENT estimand: median minus the test "
                     "value", slots=_same("dependent")),
        ), "The t test targets the mean; the rank tests target the pseudo-median and the median."),
    ApproachGroup(
        "k_groups", "Several independent groups, numeric outcome", ("dependent", "group"), (
            Approach("anova_oneway", "One-way ANOVA (pooled variance)", "equality of group means (F test, common "
                     "variance)", slots=MappingProxyType({"dependent": "dependent", "group": "factors"})),
            Approach("anova_welch", "Welch ANOVA", "equality of group means without equal variances",
                     slots=MappingProxyType({"dependent": "dependent", "group": "factor"})),
            Approach("kruskal_wallis", "Kruskal-Wallis (rank based)", "a DIFFERENT estimand: equality of the "
                     "groups' rank distributions", slots=_same("dependent", "group")),
        ), "Classical and Welch ANOVA test the same mean hypothesis under different variance assumptions; "
           "Kruskal-Wallis tests a rank hypothesis."),
    ApproachGroup(
        "linear_model", "Linear model: classical vs robust standard errors", ("dependent", "predictors"), (
            Approach("lm", "OLS, classical SE", "OLS coefficients with model-based (homoskedastic) SE",
                     slots=_same("dependent", "predictors"), likelihood="ml"),
            Approach("lm_robust", "OLS, HC3 robust SE", "the SAME OLS coefficients with heteroskedasticity-"
                     "consistent (HC3) SE", options=MappingProxyType({"hc_type": "HC3"}),
                     slots=_same("dependent", "predictors"), likelihood="same_fit"),
        ), "Both fit the same OLS model on the same rows: coefficients are identical; only the covariance (SE, "
           "intervals, tests) differs. Information criteria cannot compare covariance estimators."),
    ApproachGroup(
        "counts", "Count outcome: Poisson, negative binomial, quasi-Poisson", ("dependent", "predictors", "exposure"), (
            Approach("glm_poisson", "Poisson (log link)", "rate ratios with Var(Y) = mu",
                     slots=_same("dependent", "predictors", "exposure"), likelihood="ml"),
            Approach("glm_nb2", "Negative binomial NB2 (log link)", "rate ratios with Var(Y) = mu + mu^2 / theta",
                     slots=_same("dependent", "predictors", "exposure"), likelihood="ml"),
            Approach("glm_quasipoisson", "Quasi-Poisson (log link)", "the Poisson rate ratios with SE scaled by the "
                     "estimated dispersion; no likelihood", slots=_same("dependent", "predictors", "exposure"),
                     likelihood="quasi"),
        ), "Poisson and quasi-Poisson share point estimates (different SE); NB2 is a different likelihood. Poisson "
           "lies on the boundary of NB2 (theta -> infinity): the usual chi-square likelihood-ratio test does not apply "
           "there, and quasi-Poisson has no AIC / BIC."),
    ApproachGroup(
        "correlation", "Correlation of two variables", ("x", "y"), (
            Approach("cor_pair", "Pearson r", "linear correlation", options=MappingProxyType({"method": "pearson"}),
                     slots=_same("x", "y")),
            Approach("cor_pair", "Spearman rho", "a DIFFERENT estimand: rank (monotone) correlation",
                     options=MappingProxyType({"method": "spearman"}), slots=_same("x", "y")),
            Approach("cor_pair", "Kendall tau-b", "a DIFFERENT estimand: concordance of pairs",
                     options=MappingProxyType({"method": "kendall"}), slots=_same("x", "y")),
        ), "Pearson, Spearman and Kendall measure different kinds of association; their values are not "
           "interchangeable."),
    ApproachGroup(
        "one_proportion", "One proportion against p0", ("outcome",), (
            Approach("prop_one", "Score (Wilson) test", "the event proportion; large-sample score test and interval",
                     slots=_same("outcome")),
            Approach("binom_exact", "Exact binomial", "the same proportion; exact (Clopper-Pearson) test and "
                     "interval", slots=_same("outcome")),
        ), "Both estimate the same proportion; the p-value and interval methods differ (approximate vs exact)."),
)


def group_of(key: str, options: Mapping[str, Any] | None = None) -> tuple[ApproachGroup, Approach] | None:
    for g in GROUPS:
        a = g.member(key, options)
        if a is not None:
            return g, a
    return None


def compatible(key: str, options: Mapping[str, Any] | None = None) -> list[Approach]:
    """The OTHER approaches registered for this analysis and configuration ([] = none)."""
    hit = group_of(key, options)
    if hit is None:
        return []
    g, me = hit
    return [a for a in g.members if a is not me]


def refusal(key: str, options: Mapping[str, Any] | None = None) -> str:
    """Why Compare approaches is unavailable for this analysis ("" = available)."""
    if group_of(key, options) is None:
        return "no compatible approaches are registered for this analysis"
    return ""


def check_registry() -> None:
    """Every member is a registered production analysis whose slots and fixed options exist (fail closed)."""
    from ..core.registry import capability
    from .builders import BY_KEY

    for g in GROUPS:
        for a in g.members:
            capability(a.key)
            spec = BY_KEY[a.key]
            slots = {s.key for s in spec.slots}
            if set(a.slots) != set(g.roles) or not set(a.slots.values()) <= slots:
                raise ValueError(f"{g.id}/{a.key}: slot map does not match the analysis")
            opts = {o.key: o for o in spec.options}
            for k, v in a.options.items():
                if k not in opts or (opts[k].choices and v not in [c[0] for c in opts[k].choices]):
                    raise ValueError(f"{g.id}/{a.key}: fixed option {k}={v!r} is not offered")


# B-03 repeated measures: the Mixed & Longitudinal results (kind "mixed_model") are not builder analyses, so they are
# registered here separately; analysis.compare_mixed fits them (refusals: compare_mixed.refusal).
REPEATED_MEASURES = ApproachGroup(
    "repeated_measures", "Repeated measures: mixed model vs GEE", ("outcome", "id", "time", "predictors"), (
        Approach("mixed_model", "Mixed model (REML, as fitted)", "CONDITIONAL (subject-specific) fixed effects; REML "
                 "likelihood not comparable across fixed effects or estimators", likelihood="reml"),
        Approach("mixed_model", "Mixed model (ML, explicit refit)", "the same conditional fixed effects estimated by "
                 "ML: the only likelihood that is compared", likelihood="ml"),
        Approach("mixed_model", "GEE (exchangeable / independence working correlation)", "a DIFFERENT estimand: "
                 "MARGINAL (population-average) effects with robust SE; no likelihood", likelihood="quasi"),
    ), "Mixed models estimate conditional (subject-specific) effects, GEE marginal (population-average) effects; with "
       "a logit link they differ in magnitude. There is no likelihood test between them, and REML fits are never "
       "compared by likelihood.")
