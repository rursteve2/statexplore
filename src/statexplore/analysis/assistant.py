"""Guided Analysis Assistant (Alpha.4 Milestone C-07): deterministic, offline rules over the shared capability registry.

The assistant asks only the questions the current path needs (`next_questions`), and `recommend` turns the answers into
recommendations, a clarification (contradictory or unknown answers) or an explicit "unsupported" with its reason. Every
recommendation names its target: an Analysis Builder production key (which must exist in core.registry), or a family /
kind of the Mixed or Survey workspace (which must exist in analysis.mixed / analysis.survey). Explanations come from the
registry record and the approved teaching cards (analysis.teaching_cards); nothing is invented.

What it never does: read the data, infer the design (independence, clustering, weights, causal identification) from
metadata or p-values, call any external service, run R or fit a model, or substitute another method. Opening a
recommendation only preselects the analysis after the user confirms; manual access (Analysis Builder) always remains.

The rule set is versioned (RULESET_VERSION); `record` stores the answers, the rationale and both versions.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from typing import Any, Iterator, Mapping

RULESET_VERSION = "c07-2"
# c07-2 (alpha.5): EXT-A4-11 survey comparisons ask the number of groups and the pairing (paired / one-sample-against-a-
# reference questions are refused, never answered with an unpaired or reference-free survey analysis); clustered
# one-sample questions are refused (a mixed model would drop the reference value). EXT-A4-10: no Wilcoxon signed-rank
# for ordinal outcomes (the registry refuses ordinal inputs to C30 / C31): sign tests or an ordinal mixed model instead.
# REQ-04: the design-based rank test (Survey workspace 'rank') is offered as an alternative for survey comparisons.

BUILDER = "Analysis Builder"
MIXED = "Mixed & Longitudinal Models"
SURVEY = "Survey Analysis"
PAGES = (BUILDER, MIXED, SURVEY)

MANUAL_ACCESS = ("You can always choose any analysis yourself in the Analysis Builder (or the Mixed and Survey "
                 "workspaces); the assistant only suggests.")
CAVEATS = (
    "The assistant does not look at your data: the design facts (independence, pairing, clustering, survey weights) are "
    "what you declared, and it cannot check them.",
    "It does not judge causal identification: an association or group difference is not a causal effect unless the "
    "design (e.g. randomisation) justifies it.",
    "Nothing is fitted until you assign the variables and run the analysis yourself.",
)


# ---- questions ----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Question:
    key: str
    text: str
    choices: tuple[tuple[str, str], ...]          # (value, label)
    help: str = ""
    multi: bool = False                            # several choices may be ticked (contradictions are detected)

    def label(self, value: str) -> str:
        return dict(self.choices).get(value, value)


_Q = [
    Question("objective", "What do you want to do?", (
        ("compare", "Compare groups or conditions"),
        ("relationship", "Describe a relationship between variables (association, adjusted effects)"),
        ("predict", "Predict an outcome from several variables"),
        ("describe", "Estimate a single quantity (a mean or a proportion) with its uncertainty"),
        ("change", "Analyse change over time or repeated measurements of the same units"),
        ("survey", "Produce population estimates from a complex survey"))),
    Question("survey", "Was the data collected with a complex survey design (sampling weights, PSU / clusters, strata)?",
             (("no", "No - a simple or convenience sample"), ("yes", "Yes - weights and / or PSU / strata apply"),
              ("unsure", "Not sure")),
             help="Weights stored in the data do not by themselves say that they are valid; only the study documentation "
                  "can."),
    Question("outcome", "What kind of outcome (dependent variable) do you have? For prediction: what do you predict?", (
        ("continuous", "Continuous measurement (roughly symmetric)"),
        ("skewed", "Positive and right-skewed continuous (costs, times, concentrations)"),
        ("binary", "Binary (two categories: yes / no, event / no event)"),
        ("ordinal", "Ordinal (ordered categories, e.g. a Likert item)"),
        ("nominal", "Nominal with 3 or more unordered categories"),
        ("count", "Count of events (0, 1, 2, ...)"),
        ("unknown", "I am not sure"))),
    Question("groups", "How many groups or conditions do you compare?", (
        ("one", "One group against a fixed reference value"), ("two", "Two"), ("three_plus", "Three or more"))),
    Question("dependence", "How are the groups / conditions related? (tick what applies)", (
        ("independent", "Different units in each group (independent samples)"),
        ("paired", "The same or matched units in every condition (paired / repeated)")), multi=True),
    Question("clusters", "Are observations grouped in clusters (several rows per person, pupils in schools, patients in "
             "clinics)?", (("no", "No - every row is an independent unit"), ("yes", "Yes"), ("unsure", "Not sure")),
             help="Independence is a property of the design; it cannot be read from the data."),
    Question("predictors", "Which explanatory variables are involved?", (
        ("one_numeric", "One numeric or ordinal variable"),
        ("one_categorical", "One categorical variable (groups)"),
        ("several", "Several variables (adjusted effects)"))),
    Question("occasions", "How were the repeated measurements taken?", (
        ("two", "Two occasions / conditions, every unit measured on both"),
        ("three_plus", "Three or more occasions / conditions, every unit measured on all"),
        ("unbalanced", "Varying occasions or missed visits (unbalanced)"))),
    Question("between", "Do you also compare groups of different units (e.g. treatment vs control) over these occasions?",
             (("no", "No"), ("yes", "Yes, a between-units group factor"))),
    Question("concern", "Is any of these a concern for your outcome?", (
        ("none", "No particular concern"), ("unequal_var", "Groups / residuals may have unequal variances"),
        ("non_normal", "Strong skew, outliers or very small samples"), ("unsure", "Not sure"))),
    Question("shape", "Is the distribution of the values (or of the paired differences) a concern?", (
        ("none", "No particular concern"), ("non_normal", "Strong skew, outliers or very small samples"),
        ("unsure", "Not sure"))),
    Question("dispersion", "Can the counts vary much more than their mean (overdispersion)?", (
        ("no", "No - roughly Poisson variation"), ("yes", "Yes, more variable than Poisson"), ("unsure", "Not sure"))),
    Question("missing", "How much of the outcome / explanatory data is missing?", (
        ("none", "None or very little"), ("some", "Some or substantial"), ("unsure", "Not sure"))),
]
QUESTIONS: Mapping[str, Question] = {q.key: q for q in _Q}


# ---- targets and recommendations ----------------------------------------------------------------------------------
@dataclass(frozen=True)
class Target:
    page: str
    key: str                  # BUILDER: registry production key; MIXED: mixed.FAMILIES key; SURVEY: survey.KINDS key
    estimator: str = ""       # MIXED only: mixed.ESTIMATORS key

    @property
    def production_key(self) -> str:
        return self.key if self.page == BUILDER else ""

    def as_dict(self) -> dict[str, str]:
        return {"page": self.page, "key": self.key, "estimator": self.estimator}


@dataclass(frozen=True)
class Alternative:
    target: Target
    title: str
    why: str


@dataclass(frozen=True)
class Recommendation:
    target: Target
    title: str
    capability_id: str
    when: str                                   # the condition under which this recommendation applies
    reason: str
    estimand: str
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]
    alternatives: tuple[Alternative, ...]
    feature_status: str = ""


@dataclass(frozen=True)
class Advice:
    status: str                                 # incomplete | recommend | clarify | unsupported
    reason: str = ""
    recommendations: tuple[Recommendation, ...] = ()
    questions: tuple[Question, ...] = ()        # still to answer (incomplete)
    rationale: tuple[str, ...] = ()
    caveats: tuple[str, ...] = CAVEATS
    manual: str = MANUAL_ACCESS


class AssistantError(ValueError):
    """A rule names a target outside the registry / workspaces (a programming error, never shown as advice)."""


def B(key: str) -> Target:
    return Target(BUILDER, key)


def M(family: str, estimator: str = "mixed") -> Target:
    return Target(MIXED, family, estimator)


def S(kind: str) -> Target:
    return Target(SURVEY, kind)


# Teaching-card IDs (analysis.teaching_cards) and short estimands for the workspace targets, which the capability
# registry does not govern yet (core.registry.refusal: "mixed models, survey ... keep their existing behaviour").
_WS_CARD = {(MIXED, "gaussian", "mixed"): "C48", (MIXED, "binomial", "mixed"): "C49", (MIXED, "ordinal", "mixed"): "C49",
            (MIXED, "multinomial", "mixed"): "C49", (MIXED, "gaussian", "gee"): "C50", (MIXED, "binomial", "gee"): "C50",
            (SURVEY, "mean", ""): "C53", (SURVEY, "proportion", ""): "C53", (SURVEY, "crosstab", ""): "C55",
            (SURVEY, "linear", ""): "C54", (SURVEY, "logistic", ""): "C54", (SURVEY, "rank", ""): "C56"}
_WS_ESTIMAND = {
    "mixed": "subject-specific (conditional) fixed effects given the random effects",
    "gee": "population-average (marginal) effects under a working correlation",
    "mean": "design-weighted population mean with design-based SE",
    "proportion": "design-weighted population proportions with design-based SE",
    "crosstab": "design-weighted cross-tabulation; Rao-Scott adjusted test of association",
    "linear": "design-weighted population regression coefficients (svyglm)",
    "logistic": "design-weighted population log odds ratios (svyglm, quasibinomial)",
    "rank": "difference in population mean rank scores between groups (design-based rank test, svyranktest)",
}


def validate_target(t: Target) -> None:
    """Parity: every target exists where it will be opened (registry production key, Mixed family / estimator, Survey
    kind). Fails closed."""
    if t.page == BUILDER:
        from ..core.registry import RegistryError, capability

        try:
            capability(t.key)
        except RegistryError as e:
            raise AssistantError(str(e)) from None
        if t.estimator:
            raise AssistantError(f"{t.key}: an Analysis Builder target takes no estimator")
    elif t.page == MIXED:
        from . import mixed

        if t.key not in mixed.FAMILIES or t.estimator not in mixed.ESTIMATORS:
            raise AssistantError(f"unknown Mixed workspace target {t.key!r} / {t.estimator!r}")
    elif t.page == SURVEY:
        from . import survey

        if t.key not in survey.KINDS or t.estimator:
            raise AssistantError(f"unknown Survey workspace target {t.key!r}")
    else:
        raise AssistantError(f"unknown target page {t.page!r}")


def title_of(t: Target) -> str:
    validate_target(t)
    if t.page == BUILDER:
        from .builders import BY_KEY

        return BY_KEY[t.key].label
    if t.page == MIXED:
        from . import mixed

        return f"{mixed.FAMILIES[t.key]} - {mixed.ESTIMATORS[t.estimator]}"
    from . import survey

    return survey.KINDS[t.key]


# Retained-legacy registry records have L-IDs; their approved teaching cards (the library's C numbering) are named here.
_LEGACY_CARD = {"assoc_table": "C23", "assoc_2x2": "C27"}


def card_id(t: Target) -> str:
    """The teaching card that explains `t` ('' when the library has none)."""
    if t.page == BUILDER:
        from ..core.registry import capability

        return _LEGACY_CARD.get(t.key) or capability(t.key).capability_id
    return _WS_CARD.get((t.page, t.key, t.estimator), "")


def _card(t: Target) -> dict[str, str]:
    from .teaching_cards import CARDS

    return dict(CARDS.get(card_id(t), {}))


def _explain(t: Target, when: str, reason: str, alts: list[tuple[Target, str]], extra: tuple[str, ...]) -> Recommendation:
    card = _card(t)
    assumptions = tuple(x for x in (card.get("assumptions", ""), card.get("safeguard", "")) if x)
    if t.page == BUILDER:
        from ..core.registry import capability

        cap = capability(t.key)
        estimand = cap.estimand or card.get("design", "") or "see the analysis description"
        limitations = tuple(cap.limitations) + (f"Feature status: {cap.feature_status.name.replace('_', ' ').lower()}.",)
        cid, status = cap.capability_id, cap.feature_status.name
        if cap.design:
            assumptions = (f"Design: {cap.design}.",) + assumptions
        if cap.sample_policy:
            assumptions += (f"Sample: {cap.sample_policy}.",)
    else:
        estimand = _WS_ESTIMAND[t.estimator or t.key]
        limitations = ("Workspace analysis outside the capability registry's typed contracts (existing behaviour).",)
        cid, status = card_id(t), ""
    return Recommendation(t, title_of(t), cid, when, reason, estimand, assumptions, limitations + extra,
                          tuple(Alternative(a, title_of(a), why) for a, why in alts), status)


# ---- the question path ----------------------------------------------------------------------------------------------
def _norm(answers: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in answers.items():
        if v is None or v == "" or (isinstance(v, (list, tuple, set, frozenset)) and not v):
            continue
        q = QUESTIONS.get(k)
        out[k] = frozenset(v if isinstance(v, (list, tuple, set, frozenset)) else [v]) if q is not None and q.multi \
            else v
    return out


def path(answers: Mapping[str, Any]) -> list[str]:
    """The questions the current answers make necessary, in asking order (answered or not). A question appears only
    once every question it depends on has been answered; a path that ends in a clarification or an unsupported
    combination asks nothing further."""
    a = _norm(answers)
    keys: list[str] = []

    def ask(k: str) -> bool:
        keys.append(k)
        return k in a

    if not (ask("objective") and ask("survey")):
        return keys
    if a["survey"] == "unsure" or (a["objective"] == "survey" and a["survey"] == "no"):
        return keys              # clarification first: the outcome question would not change it
    if not ask("outcome"):
        return keys
    obj, out, sv = a["objective"], a["outcome"], a["survey"]
    if out == "unknown":
        return keys
    if sv == "yes" and obj == "compare":
        # EXT-A4-11: the number of groups and the pairing decide whether a design-based comparison exists at all
        if not ask("groups"):
            return keys
        if a["groups"] != "one":
            if not ask("dependence"):
                return keys
            if len(a["dependence"]) > 1:
                return keys
    if sv == "no":
        if obj == "compare":
            if not ask("groups"):
                return keys
            g, paired = a["groups"], False
            if g != "one":
                if not ask("dependence"):
                    return keys
                if len(a["dependence"]) > 1:
                    return keys
                paired = "paired" in a["dependence"]
            if not paired:
                if not ask("clusters"):
                    return keys
                if a["clusters"] == "unsure":
                    return keys
            if paired or a["clusters"] == "no":
                if out == "continuous" and not ask("shape" if (paired or g == "one") else "concern"):
                    return keys
                if out == "count" and not paired and g != "one" and not ask("dispersion"):
                    return keys
        elif obj in ("relationship", "predict"):
            if not ask("clusters"):
                return keys
            if a["clusters"] == "unsure":
                return keys
            if a["clusters"] == "no":
                if obj == "relationship" and not ask("predictors"):
                    return keys
                if out == "continuous" and not ask("concern"):
                    return keys
                if out == "count" and not ask("dispersion"):
                    return keys
        elif obj == "describe":
            if not ask("clusters") or a["clusters"] == "unsure":
                return keys
        elif obj == "change":
            if not ask("occasions"):
                return keys
            if a["occasions"] != "unbalanced":
                if not ask("between"):
                    return keys
                if a["between"] == "no" and out in ("continuous", "skewed") and not ask("shape"):
                    return keys
    try:                         # missingness matters only when a method will be recommended
        _route({k: a[k] for k in keys}, [])
    except _Stop:
        return keys
    keys.append("missing")
    return keys


def next_questions(answers: Mapping[str, Any]) -> list[Question]:
    """Only the necessary questions still unanswered on the current path (empty: `recommend` can decide)."""
    a = _norm(answers)
    return [QUESTIONS[k] for k in path(a) if k not in a]


# ---- rules ----------------------------------------------------------------------------------------------------------
_R = tuple[list[tuple[Target, str, str]], list[tuple[Target, str]]]     # ([(target, when, reason)], [(alt, why)])


class _Stop(Exception):
    def __init__(self, status: str, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


def _unsupported(reason: str) -> _Stop:
    return _Stop("unsupported", reason + " " + MANUAL_ACCESS)


def _clarify(reason: str) -> _Stop:
    return _Stop("clarify", reason)


_NOT_NORMAL_ALTS = "Rank-based and bootstrap methods answer a different question (ranks / a resampled interval)."


def _compare(a: dict[str, Any], why: list[str]) -> _R:
    out, g = a["outcome"], a["groups"]
    dep = a.get("dependence", frozenset({"independent"}))
    paired = "paired" in dep
    why.append(f"{'paired / repeated' if paired else 'independent'} comparison of {g.replace('_', ' ')} group(s)")
    concern, shape = a.get("concern", "none"), a.get("shape", "none")
    if g == "one":
        if out == "continuous":
            if shape == "non_normal":
                return ([(B("wilcoxon_one_sample"), "skew / outliers are a concern",
                          "Signed-rank test of the location against the reference value; no normality assumption.")],
                        [(B("boot_mean"), "keeps the mean as the estimand with a bootstrap interval"),
                         (B("sign_one_sample"), "median against the value, fewest assumptions"),
                         (B("t_one_sample"), "if the mean is the quantity of interest and n is not small")])
            return ([(B("t_one_sample"), "the mean is the quantity of interest" + (
                " (normality not assessed: with n of about 30 or more the t interval is usually adequate)"
                if shape == "unsure" else ""), "Compares the sample mean with your reference value.")],
                    [(B("boot_mean"), "bootstrap interval for the mean"),
                     (B("wilcoxon_one_sample"), "location by signed ranks if skew / outliers matter")])
        if out == "skewed":
            return ([(B("boot_mean"), "the mean is the quantity of interest",
                      "Bootstrap interval for the mean without relying on normality.")],
                    [(B("wilcoxon_one_sample"), "signed-rank location test"), (B("sign_one_sample"), "median test")])
        if out == "binary":
            return ([(B("prop_one"), "large enough sample", "Score test and interval for one proportion.")],
                    [(B("binom_exact"), "small samples or proportions near 0 / 1: exact binomial")])
        if out == "ordinal":
            # EXT-A4-10: the signed-rank test needs meaningful differences; the registry refuses ordinal inputs (C30)
            return ([(B("sign_one_sample"), "ordered categories against a reference category / value",
                      "Sign test of the median; uses only the order of the categories.")],
                    [(B("gof_chisq"), "compare the whole distribution with expected proportions")])
        if out == "nominal":
            return ([(B("gof_chisq"), "you have expected proportions for the categories",
                      "Chi-square goodness of fit of observed against expected category proportions.")], [])
        raise _unsupported("A single count compared with a reference rate is not offered.")
    if paired:
        if out == "nominal":
            raise _unsupported("Paired / repeated nominal outcomes with 3+ categories have no paired test here "
                               "(no Stuart-Maxwell / marginal homogeneity test).")
        if out == "count":
            raise _unsupported("Paired / repeated count outcomes are not offered (no count mixed model or paired rate "
                               "test).")
        return _paired(out, g, shape)
    if out == "continuous":
        if g == "two":
            if concern == "non_normal":
                return ([(B("mann_whitney"), "skew / outliers / small samples are a concern",
                          "Rank-based comparison of two independent groups.")],
                        [(B("boot_two_group"), "keeps the mean difference with a bootstrap interval"),
                         (B("t_welch"), "if the mean difference is the estimand and samples are moderate")])
            if concern == "none":
                return ([(B("t_welch"), "default for two independent groups",
                          "Mean difference without assuming equal variances (costs little when they are equal).")],
                        [(B("t_independent"), "only if equal variances are justified by the design, not by a test"),
                         (B("mann_whitney"), "if skew / outliers matter (a different estimand)")])
            return ([(B("t_welch"), "variances may differ" if concern == "unequal_var" else
                      "variances unknown: Welch is the safe default",
                      "Welch t keeps the mean difference without assuming equal variances.")],
                    [(B("boot_two_group"), "bootstrap interval for the mean difference"),
                     (B("mann_whitney"), _NOT_NORMAL_ALTS)])
        if concern == "non_normal":
            return ([(B("kruskal_wallis"), "skew / outliers / small samples are a concern",
                      "Rank-based comparison of three or more independent groups.")],
                    [(B("dunn"), "pairwise follow-up after Kruskal-Wallis"),
                     (B("anova_welch"), "if group means are the estimand")])
        if concern == "none":
            return ([(B("anova_oneway"), "equal variances are plausible",
                      "One-way ANOVA of the group means with estimable follow-up contrasts.")],
                    [(B("anova_welch"), "if variances may differ"), (B("kruskal_wallis"), _NOT_NORMAL_ALTS),
                     (B("ancova"), "adjusting for continuous covariates")])
        return ([(B("anova_welch"), "variances may differ" if concern == "unequal_var" else
                  "variances unknown: Welch ANOVA is the safe default",
                  "Compares the group means without assuming equal variances.")],
                [(B("anova_oneway"), "if equal variances are justified by the design"),
                 (B("kruskal_wallis"), _NOT_NORMAL_ALTS)])
    if out == "skewed":
        return ([(B("glm_gamma"), "the mean on the original scale is of interest",
                  "Gamma regression with the group as predictor: ratio of group means.")],
                [(B("mann_whitney" if g == "two" else "kruskal_wallis"), "rank-based comparison"),
                 *([(B("boot_two_group"), "bootstrap interval for the mean difference")] if g == "two" else [])])
    if out == "binary":
        if g == "two":
            return ([(B("prop_two"), "row-level data, two independent groups",
                      "Difference (and ratio) of two independent proportions.")],
                    [(B("assoc_2x2"), "odds ratio / risk ratio / risk difference from the 2 x 2 table"),
                     (B("logistic"), "if you want to adjust for further variables")])
        return ([(B("assoc_table"), "row-level data, 3+ independent groups",
                  "Chi-square / Fisher test of association between group and outcome.")],
                [(B("logistic"), "group effects as odds ratios, with adjustment if needed")])
    if out == "ordinal":
        if g == "two":
            return ([(B("mann_whitney"), "ordered categories, two independent groups",
                      "Rank-based comparison that uses only the order of the categories.")],
                    [(B("ordinal_reg"), "cumulative odds ratio, with adjustment if needed")])
        return ([(B("kruskal_wallis"), "ordered categories, 3+ independent groups", "Rank-based comparison.")],
                [(B("dunn"), "pairwise follow-up"), (B("ordinal_reg"), "cumulative odds ratios")])
    if out == "nominal":
        return ([(B("assoc_table"), "unordered categories by group",
                  "Chi-square / Fisher test of association between group and category.")],
                [(B("multinom_reg"), "category odds ratios against a baseline, with adjustment if needed")])
    return _count(a.get("dispersion", "unsure"), "group")


def _paired(out: str, g: str, shape: str) -> _R:
    two = g == "two"
    if out == "continuous":
        if shape == "non_normal":
            if two:
                return ([(B("wilcoxon_paired"), "skew / outliers in the differences",
                          "Signed-rank test of the paired differences.")],
                        [(B("boot_paired"), "keeps the mean difference with a bootstrap interval"),
                         (B("sign_paired"), "fewest assumptions"), (B("t_paired"), "if the mean difference is the estimand")])
            return ([(B("friedman"), "skew / outliers across conditions", "Rank-based test across related conditions.")],
                    [(B("anova_rm"), "if condition means are the estimand")])
        if two:
            return ([(B("t_paired"), "mean of the paired differences" + (
                " (distribution not assessed: check the differences)" if shape == "unsure" else ""),
                      "Treats each pair as one difference.")],
                    [(B("wilcoxon_paired"), "if the differences are skewed"), (B("boot_paired"), "bootstrap interval")])
        return ([(B("anova_rm"), "every unit measured in every condition",
                  "Repeated-measures ANOVA of the condition means (sphericity corrections reported).")],
                [(B("friedman"), _NOT_NORMAL_ALTS), (M("gaussian"), "if some units miss conditions")])
    if out == "skewed":
        if two:
            return ([(B("wilcoxon_paired"), "skewed paired values", "Signed-rank test of the paired differences.")],
                    [(B("boot_paired"), "bootstrap interval for the mean difference"), (B("sign_paired"), "fewest assumptions")])
        return ([(B("friedman"), "skewed values across related conditions", "Rank-based test.")], [])
    if out == "binary":
        if two:
            return ([(B("mcnemar"), "paired binary outcome", "Tests the discordant pairs.")],
                    [(M("binomial"), "if you need adjustment or have missing occasions")])
        return ([(B("cochran_q"), "binary outcome in 3+ matched conditions", "Cochran's Q across conditions.")],
                [(M("binomial"), "if you need adjustment or have missing occasions")])
    # ordinal (EXT-A4-10): the signed-rank test needs meaningful differences between categories; the registry refuses
    # ordinal inputs to the paired signed-rank test (C31), so the sign test (direction of each change) is recommended
    if two:
        return ([(B("sign_paired"), "ordered paired values",
                  "Sign test of the direction of each paired change; uses only the order of the categories (the "
                  "signed-rank test is not offered for ordinal outcomes: differences between categories are not "
                  "defined).")],
                [(M("ordinal"), "if units miss an occasion or you need adjustment (ordinal mixed model)")])
    return ([(B("friedman"), "ordered values across related conditions", "Rank-based test.")],
            [(M("ordinal"), "if units miss conditions or you need adjustment")])


def _count(dispersion: str, what: str) -> _R:
    pois = (B("glm_poisson"), "counts vary roughly like a Poisson variable",
            f"Poisson regression with the {what} as predictor(s): rate / count ratios.")
    nb = (B("glm_nb2"), "counts are overdispersed", "Negative binomial (NB2) regression: rate ratios with extra variation.")
    alt_q = (B("glm_quasipoisson"), "Poisson estimates with a Pearson-scaled SE (no likelihood)")
    if dispersion == "no":
        return [pois], [(B("glm_nb2"), "if overdispersion turns out to matter"), alt_q]
    if dispersion == "yes":
        return [nb], [alt_q, (B("glm_poisson"), "only if the dispersion diagnostic is close to 1")]
    return [pois, nb], [alt_q]          # conditional: the user decides from the dispersion diagnostic, never automatic


def _model(a: dict[str, Any], why: list[str]) -> _R:
    out, obj = a["outcome"], a["objective"]
    pred = a.get("predictors", "several")
    concern = a.get("concern", "none")
    why.append(f"{'prediction' if obj == 'predict' else 'relationship'} model, predictors: {pred.replace('_', ' ')}")
    if out == "continuous":
        if pred == "one_numeric" and obj == "relationship":
            if concern == "non_normal":
                return ([(B("cor_pair"), "skew / outliers: choose Spearman or Kendall in the options",
                          "Rank correlation between the two variables.")], [(B("lm"), "slope with a linear model")])
            return ([(B("cor_pair"), "strength of a linear association (Pearson)",
                      "Correlation with test and interval.")],
                    [(B("lm"), "slope in outcome units"), (B("lm_robust"), "slope with HC standard errors")])
        if concern in ("unequal_var", "unsure"):
            return ([(B("lm_robust"), "residual variance may differ across predictors",
                      "OLS coefficients with heteroskedasticity-consistent (HC3) standard errors.")],
                    [(B("lm"), "if constant residual variance is plausible"),
                     (B("lm_hierarchical"), "blockwise entry of predictor sets")])
        alts = [(B("lm_robust"), "HC standard errors if residual variance may differ"),
                (B("lm_hierarchical"), "blockwise entry of predictor sets")]
        if pred == "several" and obj == "relationship":
            alts.append((B("cor_partial"), "a partial correlation adjusting for controls"))
        return ([(B("lm"), "linear model of the mean" + (" (residual skew / outliers: check diagnostics)"
                                                         if concern == "non_normal" else ""),
                  "Linear regression of the outcome on the predictors.")], alts)
    if out == "skewed":
        return ([(B("glm_gamma"), "positive outcome whose variance grows with the mean",
                  "Gamma regression (log link): ratios of means.")],
                [(B("lm_robust"), "linear model on the original scale with HC standard errors")])
    if out == "binary":
        alts = []
        if pred == "one_categorical":
            alts = [(B("prop_two"), "two groups: difference of proportions"),
                    (B("assoc_2x2"), "two groups: odds ratio / risk ratio / risk difference"),
                    (B("assoc_table"), "3+ groups: test of association")]
        return ([(B("logistic"), "binary outcome", "Binary logistic regression: odds ratios.")], alts)
    if out == "ordinal":
        alts = [(B("likert_sensitivity"), "compare the Gaussian and ordinal treatment of a Likert outcome")]
        if pred == "one_numeric":
            alts.insert(0, (B("cor_pair"), "Spearman / Kendall rank correlation"))
        return ([(B("ordinal_reg"), "ordered categories (proportional odds)",
                  "Ordinal logistic regression: cumulative odds ratios.")], alts)
    if out == "nominal":
        return ([(B("multinom_reg"), "3+ unordered categories", "Multinomial logistic regression against a baseline.")],
                [(B("assoc_table"), "one categorical predictor: test of association")] if pred == "one_categorical" else [])
    return _count(a.get("dispersion", "unsure"), "explanatory variable")


def _describe(a: dict[str, Any], why: list[str]) -> _R:
    out = a["outcome"]
    why.append("single-quantity estimate")
    if out == "continuous":
        return ([(B("t_one_sample"), "the mean with a t interval (the test value is optional context)",
                  "Mean and its confidence interval.")], [(B("boot_mean"), "bootstrap interval for the mean")])
    if out in ("skewed", "count"):
        return ([(B("boot_mean"), "the mean of a skewed / count variable",
                  "Bootstrap interval for the mean without relying on normality.")],
                [(B("t_one_sample"), "t interval for the mean with a large sample")])
    if out == "binary":
        return ([(B("prop_one"), "one proportion", "Proportion with a score interval.")],
                [(B("binom_exact"), "exact interval / test for small samples")])
    if out == "ordinal":
        return ([(B("gof_chisq"), "distribution over the ordered categories",
                  "Category proportions against expected proportions.")],
                [(B("sign_one_sample"), "median against a reference category")])
    return ([(B("gof_chisq"), "distribution over the categories", "Category proportions against expected proportions.")],
            [])


def _change(a: dict[str, Any], why: list[str]) -> _R:
    out, occ = a["outcome"], a["occasions"]
    between = a.get("between", "no") == "yes"
    why.append(f"repeated measurements: {occ.replace('_', ' ')}, between-units factor: {'yes' if between else 'no'}")
    unbal = occ == "unbalanced"
    if out == "count":
        raise _unsupported("Repeated count outcomes are not offered (no count mixed model or GEE family).")
    if out == "skewed" and (unbal or between):
        raise _unsupported("Unbalanced or between-group repeated skewed outcomes are not offered (no Gamma mixed "
                           "model).")
    if unbal or between:
        fam = {"continuous": "gaussian", "binary": "binomial", "ordinal": "ordinal", "nominal": "multinomial"}[out]
        alts: list[tuple[Target, str]] = []
        if fam in ("gaussian", "binomial"):
            alts.append((M(fam, "gee"), "population-average effects instead of subject-specific ones"))
        if out == "continuous" and between and not unbal:
            return ([(B("anova_mixed"), "every unit measured on every occasion",
                      "Mixed-design ANOVA: within (occasion) and between (group) factors.")],
                    [(M("gaussian"), "missing occasions or continuous time"), *alts])
        return ([(M(fam), "units measured repeatedly" + (" at varying occasions" if unbal else ""),
                  "Mixed-effects model with a random intercept per unit; uses every available occasion.")], alts)
    if out == "nominal":
        return ([(M("multinomial"), "repeated unordered categories", "Multinomial mixed model.")], [])
    return _paired(out, "two" if occ == "two" else "three_plus", a.get("shape", "none"))


def _survey(a: dict[str, Any], why: list[str]) -> _R:
    out, obj = a["outcome"], a["objective"]
    why.append("complex survey design declared: design-based (Survey workspace) analyses only")
    estimate = obj in ("survey", "describe")
    if obj == "change":
        raise _unsupported("Design-based analysis of change over waves is not offered (a cross-sectional weight is "
                           "not automatically valid for pooled waves).")
    if obj == "compare":
        # EXT-A4-11: pairing and a one-sample reference value are part of the question; the Survey workspace has no
        # design-based paired test and no test against a reference value, so these questions are refused instead of
        # being answered by an unpaired comparison or an estimate that ignores the reference value.
        if a.get("groups") == "one":
            raise _unsupported("A design-based test of a population mean or proportion against a reference value is "
                               "not offered (the Survey workspace estimates it with a design-based confidence "
                               "interval, but would not test your reference value). Your reference value is not "
                               "dropped silently: choose 'Estimate a single quantity' if an estimate with its interval "
                               "answers your question.")
        if "paired" in a.get("dependence", ()):
            raise _unsupported("Paired / repeated comparisons under a complex survey design are not offered: there is "
                               "no design-based paired test here, and an unpaired survey comparison would ignore the "
                               "pairing.")
    if out in ("continuous", "skewed"):
        if estimate:
            return [(S("mean"), "population mean", "Design-weighted mean with design-based standard error.")], []
        alts = [(S("rank"), "compare the distributions with design-based ranks (Lumley-Scott)")] if obj == "compare" \
            else []
        return ([(S("linear"), "group differences / relationships in the population",
                  "Survey-weighted linear regression (groups enter as a categorical predictor).")], alts)
    if out == "count":
        if estimate:
            return [(S("mean"), "population mean count", "Design-weighted mean with design-based standard error.")], []
        raise _unsupported("Survey-weighted count regression (Poisson / negative binomial with a survey design) is not "
                           "offered.")
    if out == "binary":
        if estimate:
            return [(S("proportion"), "population proportion", "Design-weighted proportion with design-based SE.")], []
        if obj == "compare":
            return ([(S("crosstab"), "outcome by group", "Survey cross-tab with Rao-Scott chi-square.")],
                    [(S("logistic"), "group odds ratios with adjustment")])
        return [(S("logistic"), "population odds ratios", "Survey-weighted logistic regression.")], []
    # ordinal / nominal
    if estimate:
        return [(S("proportion"), "population category proportions", "Design-weighted proportions.")], []
    if obj == "compare":
        alts = [(S("rank"), "ordered categories: design-based rank test (needs numeric codes or an explicit order)")] \
            if out == "ordinal" else []
        return [(S("crosstab"), "categories by group", "Survey cross-tab with Rao-Scott chi-square.")], alts
    raise _unsupported(f"Survey-weighted {out} regression is not offered.")


def _clustered(a: dict[str, Any], why: list[str]) -> _R:
    out, obj = a["outcome"], a["objective"]
    why.append("clustered observations declared: models with a random effect per cluster (Mixed workspace)")
    if obj == "describe":
        raise _unsupported("Cluster-aware single-quantity intervals are not offered here (an independent-observations "
                           "interval would be too narrow).")
    if obj == "compare" and a.get("groups") == "one":
        raise _unsupported("A cluster-aware test against a reference value is not offered: a mixed model compares "
                           "groups or estimates effects, it would not test your reference value, and an "
                           "independent-observations one-sample test would ignore the clustering.")
    fam = {"continuous": "gaussian", "binary": "binomial", "ordinal": "ordinal", "nominal": "multinomial"}.get(out)
    if fam is None:
        raise _unsupported(f"Clustered {'count' if out == 'count' else 'skewed positive'} outcomes are not offered (no "
                           "count / Gamma mixed model).")
    alts = [(M(fam, "gee"), "population-average effects with cluster-robust SE")] if fam in ("gaussian", "binomial") else []
    return ([(M(fam), "observations within clusters are correlated",
              "Mixed-effects model with a random intercept per cluster (identify the cluster as the participant / "
              "cluster variable).")], alts)


def _route(a: dict[str, Any], why: list[str]) -> _R:
    if a["survey"] == "yes":
        return _survey(a, why)
    if a.get("clusters") == "yes":
        return _clustered(a, why)
    return {"compare": _compare, "relationship": _model, "predict": _model, "describe": _describe,
            "change": _change}[a["objective"]](a, why)


# ---- decision --------------------------------------------------------------------------------------------------------
def contradictions(answers: Mapping[str, Any]) -> list[str]:
    a = _norm(answers)
    out: list[str] = []
    if len(a.get("dependence", ())) > 1:
        out.append("You marked the groups as both independent and paired. One grouping factor is either one or the "
                   "other: if each unit appears in every condition it is paired; if your design has both a between- "
                   "and a within-units factor, choose 'Analyse change over time or repeated measurements' and answer "
                   "the between-units question.")
    if a.get("objective") == "survey" and a.get("survey") == "no":
        out.append("You asked for population estimates from a complex survey but said there is no survey design. "
                   "Declare the design (weights / PSU / strata) or choose another objective.")
    return out


def _invalid(a: dict[str, Any]) -> list[str]:
    bad = []
    for k, v in a.items():
        q = QUESTIONS.get(k)
        if q is None:
            bad.append(f"unknown question {k!r}")
            continue
        allowed = {c[0] for c in q.choices}
        vals = v if q.multi else [v]
        if any(x not in allowed for x in vals):
            bad.append(f"{q.key}: {sorted(map(str, vals)) if q.multi else v!r} is not one of the offered answers")
    return bad


def recommend(answers: Mapping[str, Any]) -> Advice:
    """Deterministic decision for the answers so far. Never reads data, never fits, never calls out."""
    a = _norm(answers)
    bad = _invalid(a)
    if bad:
        return Advice("clarify", "Some answers are not valid: " + "; ".join(bad) + ".", rationale=tuple(bad))
    keys = path(a)
    rel = {k: a[k] for k in keys if k in a}
    why = [f"{QUESTIONS[k].text} -> " + (", ".join(QUESTIONS[k].label(x) for x in sorted(v)) if QUESTIONS[k].multi
                                         else QUESTIONS[k].label(v)) for k, v in rel.items()]
    ignored = sorted(set(a) - set(keys))
    if ignored:
        why.append(f"answers not needed on this path were ignored: {', '.join(ignored)}")
    con = contradictions(rel)
    if con:
        return Advice("clarify", " ".join(con), rationale=tuple(why + ["contradictory answers: no recommendation"]))
    if rel.get("outcome") == "unknown":
        return Advice("clarify", "The outcome type decides the method, and the assistant does not guess it from the data. "
                      "Check the outcome's measurement level (Dataset Explorer > Measurement Review) and answer again.",
                      rationale=tuple(why))
    if rel.get("survey") == "unsure":
        return Advice("clarify", "Whether a complex survey design applies cannot be inferred from the data (a weight "
                      "column does not prove it). Check the study documentation, then answer yes or no.",
                      rationale=tuple(why))
    if rel.get("clusters") == "unsure":
        return Advice("clarify", "Independence of the observations is a design fact that cannot be read from the data. "
                      "Check how the data were collected (repeated rows per unit? units nested in sites?) and answer.",
                      rationale=tuple(why))
    pending = [QUESTIONS[k] for k in keys if k not in rel]
    if pending:
        return Advice("incomplete", "Answer the remaining question(s).", questions=tuple(pending), rationale=tuple(why))
    try:
        prim, alts = _route(rel, why)
    except _Stop as s:
        return Advice(s.status, s.reason, rationale=tuple(why + [f"{s.status}: no recommendation"]))
    extra: tuple[str, ...] = ()
    if rel.get("missing") in ("some", "unsure"):
        extra = ("Missing data: the analysis uses complete cases of its variables (no imputation); this is unbiased "
                 "only if missingness is unrelated to the outcome given the variables used.",)
        fam = {"continuous": "gaussian", "binary": "binomial", "ordinal": "ordinal"}.get(rel["outcome"])
        repeated = rel["objective"] == "change" or "paired" in rel.get("dependence", ())
        if repeated and fam and rel["survey"] == "no" and not any(t.page == MIXED for t, _w, _r in prim) \
                and M(fam) not in [t for t, _ in alts]:
            alts = [*alts, (M(fam), "a mixed model uses every available occasion (valid under missing at random)")]
    if rel["objective"] == "predict":
        extra += ("Prediction: in-sample fit overstates accuracy; judge predictive performance on held-out data, and "
                  "do not read coefficients of a prediction model as causal effects.",)
    recs = tuple(_explain(t, when, reason, list(alts), extra) for t, when, reason in prim)
    why.append("recommended: " + ", ".join(f"{r.target.page}:{r.target.key}" for r in recs))
    head = "Recommendation" if len(recs) == 1 else "Conditional recommendations (choose by the stated condition)"
    return Advice("recommend", head, recommendations=recs, rationale=tuple(why))


def record(answers: Mapping[str, Any], advice: Advice, chosen: Target | None = None) -> dict[str, Any]:
    """A self-contained log entry: answers, rationale, outcome, the chosen target and both versions."""
    from ..core.registry import REGISTRY_VERSION

    a = _norm(answers)
    return {
        "time": _dt.datetime.now().isoformat(timespec="seconds"),
        "ruleset_version": RULESET_VERSION, "registry_version": REGISTRY_VERSION,
        "answers": {k: sorted(v) if isinstance(v, frozenset) else v for k, v in a.items()},
        "status": advice.status, "reason": advice.reason, "rationale": list(advice.rationale),
        "recommended": [r.target.as_dict() for r in advice.recommendations],
        "chosen": chosen.as_dict() if chosen else None,
    }


def iter_leaves(answers: Mapping[str, Any] | None = None) -> Iterator[dict[str, Any]]:
    """Every complete answer path of the question tree (for tests / documentation): depth-first over the first
    unanswered necessary question; a path ends when no question remains or the advice is not 'incomplete'."""
    a = dict(answers or {})
    pend = next_questions(a)
    if not pend or recommend(a).status != "incomplete":
        yield a
        return
    q = pend[0]
    opts: list[Any] = [c[0] for c in q.choices]
    if q.multi:
        opts = [[o] for o in opts]
    for v in opts:
        yield from iter_leaves({**a, q.key: v})


# ---- eligibility consistency (EXT-A4-10 / EXT-A4-11; testing interface) -------------------------------------------
# The outcome scales each target accepts are read from the registry's role text (Analysis Builder) or declared here for
# the workspaces (outside the registry). `eligibility_problems` checks one decided leaf: every recommended and
# alternative target must accept the outcome scale; paired questions get only paired-capable (or repeated-measures
# workspace) targets, independent comparisons never a paired-only test, and one-sample questions only targets that test
# against a reference value.
OUTCOMES = ("continuous", "skewed", "binary", "ordinal", "nominal", "count")
_OUTCOME_SLOTS = ("dependent", "first", "conditions", "outcome", "variable", "y", "row", "items")
_WS_SCALES = {
    (MIXED, "gaussian"): {"continuous"}, (MIXED, "binomial"): {"binary"}, (MIXED, "ordinal"): {"ordinal"},
    (MIXED, "multinomial"): {"nominal"},
    (SURVEY, "mean"): {"continuous", "skewed", "count"}, (SURVEY, "proportion"): {"binary", "ordinal", "nominal"},
    (SURVEY, "crosstab"): {"binary", "ordinal", "nominal"}, (SURVEY, "linear"): {"continuous", "skewed"},
    (SURVEY, "logistic"): {"binary"}, (SURVEY, "rank"): {"continuous", "skewed", "ordinal"},
}
ONE_SAMPLE_KEYS = frozenset({"t_one_sample", "boot_mean", "wilcoxon_one_sample", "sign_one_sample", "prop_one",
                             "binom_exact", "gof_chisq"})
PAIRED_KEYS = frozenset({"t_paired", "wilcoxon_paired", "sign_paired", "boot_paired", "mcnemar", "cochran_q",
                         "friedman", "anova_rm", "anova_mixed"})


def role_scales(text: str) -> set[str]:
    """Outcome scales accepted by a registry role description (e.g. 'continuous (ordinal refused)')."""
    t = text.lower()
    if t.startswith("any"):
        return set(OUTCOMES)
    out: set[str] = set()
    if "count" in t:
        out.add("count")
    if "positive continuous" in t:
        out |= {"continuous", "skewed"}
    elif "continuous" in t:
        out |= {"continuous", "skewed", "count"}
    if "ordinal" in t and "ordinal refused" not in t:
        out.add("ordinal")
    if "binary" in t:
        out.add("binary")
    if "categorical" in t:
        if "3+" in t:
            out |= {"nominal", "ordinal"}
        elif "binary" in t or "2 levels" in t:
            out.add("binary")
        else:
            out |= {"binary", "nominal", "ordinal"}
    return out


def target_scales(t: Target) -> set[str]:
    if t.page != BUILDER:
        return set(_WS_SCALES.get((t.page, t.key), set()))
    from ..core.registry import capability

    roles = dict(capability(t.key).roles)
    slot = next((s for s in _OUTCOME_SLOTS if s in roles), None)
    return role_scales(roles[slot]) if slot else set()


def eligibility_problems(answers: Mapping[str, Any], advice: Advice | None = None) -> list[str]:
    """Problems of a decided leaf ([] = consistent with the registry's eligibility and the stated design)."""
    a = _norm(answers)
    adv = advice or recommend(a)
    if adv.status != "recommend":
        return []
    out = a.get("outcome")
    paired = "paired" in a.get("dependence", ()) or (a.get("objective") == "change"
                                                      and a.get("occasions") in ("two", "three_plus")
                                                      and a.get("between") == "no")
    one = a.get("objective") == "compare" and a.get("groups") == "one"
    independent = a.get("objective") == "compare" and not paired and not one
    probs: list[str] = []
    for r in adv.recommendations:
        for t, role in [(r.target, "recommended"), *[(x.target, "alternative") for x in r.alternatives]]:
            name = f"{role} {t.page}:{t.key}"
            if out not in target_scales(t):
                probs.append(f"{name} does not accept a {out} outcome")
            if a.get("survey") == "yes" and t.page != SURVEY:
                probs.append(f"{name} ignores the declared survey design")
            if paired and not (t.key in PAIRED_KEYS or t.page == MIXED):
                probs.append(f"{name} is not a paired / repeated-measures analysis")
            if independent and t.key in PAIRED_KEYS:
                probs.append(f"{name} is a paired test for independent groups")
            if one and t.key not in ONE_SAMPLE_KEYS:
                probs.append(f"{name} does not test against the reference value")
    return probs
