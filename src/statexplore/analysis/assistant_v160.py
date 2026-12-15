"""Guided Assistant: v1.6.0 method families (workstream J; 02 "User experience and integration", 07 integration).

A second, separately versioned rule set next to the inherited one (analysis.assistant, rule set c07-2, whose question
tree and 614 leaves stay byte-identical). It routes a user to the v1.6.0 workspaces -- questionnaire scoring,
reliability, agreement, factor analysis, structured mixed models, longitudinal growth / covariance, multilevel
mediation / moderation, simulation power, multiple imputation and structured model discovery -- and explains each
recommendation with its estimand, assumptions and limitations from the capability registry. Like the inherited
assistant it never reads the data, fits nothing, never selects or changes anything by itself (D19: "Open in ..." only
shows the workspace after the user confirms; the user chooses variables and options there) and states what is NOT
offered (with the refusal id) instead of substituting another method.

``supplements(answers, advice)`` names v1.6.0 workspaces for inherited questions the c07-2 rules answer with
"unsupported" although a v1.6.0 route now exists (clustered / repeated counts and positive skewed outcomes: Structured
Mixed Models GLMM). It never changes the inherited advice.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from typing import Any, Iterator, Mapping

RULESET_VERSION = "v160-1"
LOG_KEY = "assistant_log"

SCALE = "Scale Development"
REL = "Reliability"
AGREE = "Agreement"
FACTOR = "Factor Analysis"
MIXED = "Structured Mixed Models"
LONG = "Longitudinal Growth & Covariance"
MLMED = "Multilevel Mediation & Moderation"
POWER = "Simulation Power"
MI = "Missing Data & Imputation"
DISCOVERY = "Structured Model Discovery"
PAGES = (SCALE, REL, AGREE, FACTOR, MIXED, LONG, MLMED, POWER, MI, DISCOVERY)

CAVEATS = (
    "The assistant does not look at your data: measurement levels, rater designs, clustering and time structure are "
    "what you declared.",
    "It never selects items, factors, raters or a model for you, and never removes or recodes anything: the workspace "
    "opens with nothing preselected and you choose the variables and options yourself.",
    "Reliability is not validity, agreement is not reliability, an indirect association is not causal mediation, and "
    "power is a property of a planned design: each recommendation states its own limitations.",
)


@dataclass(frozen=True)
class Question:
    key: str
    text: str
    choices: tuple[tuple[str, str], ...]
    help: str = ""

    def label(self, value: str) -> str:
        return dict(self.choices).get(value, value)


_Q = [
    Question("goal", "What do you want to do? (v1.6.0 methods)", (
        ("score", "Score a questionnaire (sum or mean scores, reverse-keyed items)"),
        ("reliability", "Estimate the reliability of a scale (internal consistency)"),
        ("agreement", "Assess agreement between raters or measurement methods"),
        ("structure", "Explore the structure of an item set (PCA / exploratory factor analysis)"),
        ("mixed", "Model a clustered or repeated outcome with a structured mixed model"),
        ("growth", "Model growth over time or the residual covariance of repeated measures"),
        ("mediation", "Multilevel mediation or moderation (cluster-level and within-cluster paths)"),
        ("power", "Plan a sample size: power or precision for a planned study"),
        ("missing", "Analyse incomplete data by multiple imputation"),
        ("discovery", "Compare candidate random-effect, growth or covariance structures"))),
    Question("items", "What kind of items does the scale have?", (
        ("interval", "Continuous items, or Likert items you treat as interval scores"),
        ("ordinal", "Ordinal items (few ordered categories) analysed as ordinal"),
        ("binary", "Right / wrong (0/1) items"))),
    Question("dimension", "Which structure do you assume for the items?", (
        ("one", "One common factor (unidimensional)"),
        ("general", "A general factor plus group factors (hierarchical)"),
        ("unsure", "Not sure")),
        help="The assistant does not test dimensionality; check it with a factor analysis first if unsure."),
    Question("measure", "What do the raters / methods record?", (
        ("categorical", "Categories (nominal or ordered)"),
        ("continuous", "Continuous measurements"),
        ("ranks", "Rankings of the same subjects"))),
    Question("raters", "How many raters / methods rate each subject?", (
        ("two", "Two"), ("several", "Three or more"))),
    Question("incomplete", "Are some ratings missing, or do raters differ between subjects?", (
        ("no", "No: every rater rates every subject once"), ("yes", "Yes (missing ratings / unbalanced design)"))),
    Question("replicates", "Are subjects measured more than once by the same method?", (
        ("no", "No: one measurement per subject and method"), ("yes", "Yes: repeated measurements per subject"))),
    Question("purpose", "What is the purpose of the analysis of the items?", (
        ("reduce", "Summarise the items in fewer components (data reduction)"),
        ("latent", "Find common latent factors behind the items"),
        ("number", "Decide how many components / factors to keep"))),
    Question("outcome", "What kind of outcome do you model?", (
        ("continuous", "Continuous"), ("binary", "Binary"), ("count", "Counts (with optional exposure)"),
        ("skewed", "Positive and right-skewed continuous"), ("ordinal", "Ordinal categories"))),
    Question("med_type", "Which question do you ask?", (
        ("mediation", "Does X relate to Y through a mediator M (indirect association)?"),
        ("moderation", "Does the X-Y relation depend on a moderator W (interaction)?"))),
    Question("plan_for", "What do you plan?", (
        ("model", "Power of a clustered / longitudinal model you will fit"),
        ("precision", "Precision of a reliability, ICC, kappa or limits-of-agreement estimate"))),
]
QUESTIONS: Mapping[str, Question] = {q.key: q for q in _Q}


@dataclass(frozen=True)
class Target:
    page: str                 # a registered v1.6.0 workspace (GUI_PAGES title) or the MI page
    key: str = ""             # production key in the capability registry ("" = a workspace without one key)
    route: str = ""           # teaching route of the recommendation (Teaching Studio 2.0)

    def as_dict(self) -> dict[str, str]:
        return {"page": self.page, "key": self.key, "estimator": "", "route": self.route}


@dataclass(frozen=True)
class Recommendation:
    target: Target
    title: str
    when: str
    reason: str
    estimand: str
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]
    alternatives: tuple[tuple[Target, str, str], ...] = ()      # (target, title, why)
    not_offered: tuple[str, ...] = ()                          # refused neighbours, each with its id
    feature_status: str = ""


@dataclass(frozen=True)
class Advice:
    status: str                                 # incomplete | recommend | clarify
    reason: str = ""
    recommendations: tuple[Recommendation, ...] = ()
    questions: tuple[Question, ...] = ()
    rationale: tuple[str, ...] = ()
    caveats: tuple[str, ...] = CAVEATS


class AssistantError(ValueError):
    """A rule names a target that does not exist (programming error, never shown as advice)."""


# ---- targets ------------------------------------------------------------------------------------------------------

def _registered_pages() -> set[str]:
    from .. import extensions as ext

    return {p.title for p in ext.pages()} | {MI}


def validate_target(t: Target) -> None:
    if t.page not in PAGES or t.page not in _registered_pages():
        raise AssistantError(f"unknown v1.6.0 workspace {t.page!r}")
    if t.key:
        from ..core.registry import RegistryError, capability

        try:
            capability(t.key)
        except RegistryError as e:
            raise AssistantError(str(e)) from None


def title_of(t: Target) -> str:
    validate_target(t)
    if t.key:
        from .builders import BY_KEY

        return BY_KEY[t.key].label
    return t.page


def _explain(t: Target, when: str, reason: str, alts: list[tuple[Target, str]] = (), extra: tuple[str, ...] = (),
             not_offered: tuple[str, ...] = (), estimand: str = "") -> Recommendation:
    validate_target(t)
    assumptions: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    status = ""
    if t.key:
        from ..core.registry import capability

        cap = capability(t.key)
        estimand = estimand or cap.estimand or ""
        if cap.design:
            assumptions += (f"Design: {cap.design}.",)
        if cap.sample_policy:
            assumptions += (f"Sample: {cap.sample_policy}.",)
        limitations = tuple(cap.limitations) + (f"Feature status: {cap.feature_status.name.replace('_', ' ').lower()}.",)
        status = cap.feature_status.name
    return Recommendation(t, title_of(t), when, reason, estimand or "see the workspace description",
                          assumptions, limitations + extra,
                          tuple((a, title_of(a), why) for a, why in alts), tuple(not_offered), status)


def _ref(rid: str) -> str:
    from ..core.refusals import definitions

    d = definitions().get(rid)
    return f"{d.reason} [{rid}]; supported alternative: {d.alternative}" if d else f"[{rid}]"


# ---- path ----------------------------------------------------------------------------------------------------------

def path(answers: Mapping[str, Any]) -> list[str]:
    a = {k: v for k, v in answers.items() if v not in (None, "", [])}
    keys = ["goal"]
    g = a.get("goal")
    if g is None:
        return keys
    follow = {"reliability": ["items", "dimension"], "agreement": ["measure", "raters", "incomplete"],
              "structure": ["purpose", "items"], "mixed": ["outcome"], "mediation": ["med_type"],
              "power": ["plan_for"]}.get(g, [])
    for k in follow:
        if g == "agreement" and k == "incomplete" and a.get("measure") == "ranks":
            continue
        if g == "agreement" and k == "raters" and a.get("measure") == "ranks":
            continue
        keys.append(k)
        if k not in a:
            return keys
    if g == "agreement" and a.get("measure") == "continuous" and a.get("raters") == "two":
        keys.append("replicates")
    return keys


def next_questions(answers: Mapping[str, Any]) -> list[Question]:
    return [QUESTIONS[k] for k in path(answers) if k not in answers or answers[k] in (None, "")]


# ---- rules ---------------------------------------------------------------------------------------------------------

def _rules(a: dict[str, Any]) -> list[Recommendation]:
    g = a["goal"]
    if g == "score":
        return [_explain(Target(SCALE, "", "scoring:definition"), "items are answered on the same response format",
                         "Declare a versioned scale definition (items, valid ranges, explicitly declared reverse-keyed "
                         "items, minimum answered items); preview the row-level audit and confirm before the scores are "
                         "stored as derived variables.",
                         [(Target(REL, "rel_alpha", "registry:rel_alpha"), "check the internal consistency of the items")],
                         ("Item direction is never inferred from the data; missing answers are never imputed by scoring.",),
                         (_ref("d02.score.inferred_direction"), _ref("d02.score.auto_impute")),
                         estimand="the declared sum or mean score per respondent (with its answered-item count)")]
    if g == "reliability":
        it, dim = a["items"], a["dimension"]
        if dim == "unsure":
            return [_explain(Target(FACTOR, "fa_retention", "registry:fa_retention"),
                             "the dimensionality of the item set is not known",
                             "Reliability coefficients assume a structure; examine the number of factors first "
                             "(scree, parallel analysis, MAP), then choose the coefficient.",
                             [(Target(FACTOR, "fa_efa", "registry:fa_efa"), "exploratory factor analysis of the items")])]
        if it == "binary":
            return [_explain(Target(REL, "rel_kr", "registry:rel_kr"), "0/1-scored items",
                             "KR-20 (alpha for dichotomous items); KR-21 only labelled, assuming equal difficulty.",
                             [(Target(REL, "rel_split_half", "registry:rel_split_half"), "a declared split of the test")])]
        if it == "ordinal":
            return [_explain(Target(REL, "rel_ordinal", "registry:rel_ordinal"), "ordinal items analysed as ordinal",
                             "Ordinal alpha / latent omega on the latent-response scale (labelled) and the Green-Yang "
                             "categorical omega for the observed sum score.",
                             [(Target(REL, "rel_omega", "registry:rel_omega"), "items treated as interval scores")],
                             ("A latent-response coefficient is not the reliability of the observed sum score.",),
                             (_ref("r06.latent_as_observed"),))]
        if dim == "general":
            return [_explain(Target(REL, "rel_omega_h", "registry:rel_omega_h"),
                             "a general factor plus at least three group factors",
                             "Omega hierarchical (general-factor saturation) from an exploratory Schmid-Leiman / "
                             "bifactor solution (OWN-160-07).",
                             [(Target(REL, "rel_omega", "registry:rel_omega"), "total-score reliability (omega total)")],
                             not_offered=(_ref("r03.omega_h.cfa_bifactor"),))]
        return [_explain(Target(REL, "rel_omega", "registry:rel_omega"), "a unidimensional (congeneric) item set",
                         "Omega total (congeneric one-factor model) does not assume equal loadings; alpha is shown next "
                         "to it as the tau-equivalent lower bound.",
                         [(Target(REL, "rel_alpha", "registry:rel_alpha"), "alpha with the Feldt interval and item "
                           "analysis (assumes essential tau-equivalence)"),
                          (Target(REL, "rel_split_half", "registry:rel_split_half"), "a declared split of the items")],
                         not_offered=(_ref("r02.omega.correlated_errors"),))]
    if g == "agreement":
        ms, inc = a["measure"], a.get("incomplete", "no")
        if ms == "ranks":
            return [_explain(Target(AGREE, "agree_kendall", "registry:agree_kendall"), "complete rankings",
                             "Kendall's W (tie-corrected) for the concordance of rankings.",
                             not_offered=(_ref("a04.kendall.incomplete"),))]
        if ms == "categorical":
            if inc == "yes":
                return [_explain(Target(AGREE, "agree_kripp", "registry:agree_kripp"),
                                 "categorical ratings with missing ratings or varying raters",
                                 "Krippendorff's alpha (or Gwet's AC1 / AC2) uses all pairable ratings.")]
            if a["raters"] == "two":
                return [_explain(Target(AGREE, "agree_kappa", "registry:agree_kappa"), "two raters, every subject rated",
                                 "Percent agreement and Cohen's kappa (weighted kappa for ordered categories).",
                                 [(Target(AGREE, "agree_kripp", "registry:agree_kripp"),
                                   "missing ratings or a chance model that does not depend on each rater's margins")])]
            return [_explain(Target(AGREE, "agree_multi", "registry:agree_multi"), "three or more raters",
                             "Fleiss' kappa (fixed number of ratings per subject) or Light's kappa (fully crossed): "
                             "different estimands, named separately.",
                             [(Target(AGREE, "agree_kripp", "registry:agree_kripp"), "missing ratings")])]
        if inc == "yes":
            return [_explain(Target(AGREE, "agree_icc_vc", "registry:agree_icc_vc"),
                             "continuous ratings, unbalanced or with missing ratings",
                             "Variance-component ICC (REML) of the declared design, named separately from the ANOVA ICC.",
                             not_offered=(_ref("a05.icc.unbalanced"),))]
        if a["raters"] == "two" and a.get("replicates") == "yes":
            return [_explain(Target(AGREE, "agree_ba_repeated", "registry:agree_ba_repeated"),
                             "two methods, repeated measurements per subject",
                             "Bland-Altman limits of agreement with repeated measurements (between- and within-subject "
                             "variance; interval as calibrated, OWN-160-16).")]
        if a["raters"] == "two":
            return [_explain(Target(AGREE, "agree_ba", "registry:agree_ba"), "two methods, one measurement each",
                             "Bland-Altman bias and limits of agreement with their intervals (agreement in measurement "
                             "units), with the proportional-bias diagnostic.",
                             [(Target(AGREE, "agree_icc", "registry:agree_icc"), "an ICC (relative reliability)"),
                              (Target(AGREE, "agree_ccc", "registry:agree_ccc"), "Lin's concordance correlation")])]
        return [_explain(Target(AGREE, "agree_icc", "registry:agree_icc"), "three or more raters, balanced complete table",
                         "Intraclass correlation of the declared model, type (agreement / consistency), unit and rater "
                         "universe (McGraw & Wong forms, all shown on the same data).",
                         [(Target(AGREE, "agree_sem", "registry:agree_sem"), "standard error of measurement / MDC")])]
    if g == "structure":
        pu, it = a["purpose"], a["items"]
        extra = ("Ordinal items: analyse the polychoric matrix (labelled), never silently a Pearson matrix.",) \
            if it == "ordinal" else ()
        if pu == "number":
            return [_explain(Target(FACTOR, "fa_retention", "registry:fa_retention"), "the number of factors is open",
                             "Scree, parallel analysis and Velicer's MAP side by side as evidence; nothing is selected "
                             "automatically.", extra=extra, not_offered=(_ref("f05.retention.auto_select"),))]
        if pu == "reduce":
            return [_explain(Target(FACTOR, "fa_pca", "registry:fa_pca"), "data reduction (total variance)",
                             "Principal components of the declared matrix; components are not latent factors.",
                             [(Target(FACTOR, "fa_efa", "registry:fa_efa"), "common latent factors instead")],
                             extra)]
        return [_explain(Target(FACTOR, "fa_efa", "registry:fa_efa"), "common latent factors",
                         "Exploratory factor analysis with the extraction and rotation you choose; pattern and "
                         "structure coefficients are labelled; rotations are not unique.",
                         [(Target(FACTOR, "fa_matrix", "registry:fa_matrix"), "check the matrix (KMO, Bartlett) first"),
                          (Target(FACTOR, "fa_retention", "registry:fa_retention"), "number of factors first")],
                         extra, (_ref("f09.auto_delete"),))]
    if g == "mixed":
        fam = {"continuous": "gaussian", "binary": "binomial", "count": "poisson / NB2", "skewed": "Gamma (log link)",
               "ordinal": "cumulative (CLMM)"}[a["outcome"]]
        return [_explain(Target(MIXED, "mixed_structured", "mixedstruct:family=" + {
                             "continuous": "gaussian", "binary": "binomial", "count": "poisson", "skewed": "gamma",
                             "ordinal": "ordinal"}[a["outcome"]]),
                         f"a {a['outcome']} outcome with clustering or repeated rows",
                         f"Structured mixed model ({fam} family): you build the fixed and random terms from your "
                         "variables, state ML / REML and the inference method; rank and identifiability are checked "
                         "before the fit.",
                         [(Target(DISCOVERY, "", "amd:structured_search"), "compare a declared roster of random-effect "
                           "structures on the same sample")],
                         ("Conditional (subject-specific) effects on the link scale; population-average predictions are "
                          "a different estimand.",), (_ref("l12.recommend.auto_refit"),))]
    if g == "growth":
        return [_explain(Target(LONG, "mixed_longitudinal", "long:curve"), "repeated measurements over declared times",
                         "Growth curves (linear, polynomial, piecewise, splines), within / between decomposition and "
                         "residual covariance structures, with the curve, slopes and derivatives at declared times.",
                         [(Target(MIXED, "mixed_structured", "mixedstruct:builder"), "a general structured mixed model")],
                         ("The time variable and its units are declared, never inferred from the row order.",),
                         (_ref("l07.time.undeclared"),))]
    if g == "mediation":
        if a["med_type"] == "moderation":
            return [_explain(Target(MLMED, "mlmed_moderation", "registry:mlmed_moderation"),
                             "an interaction with a level-1 or level-2 moderator",
                             "Cross-level / within-level moderation with conditional effects (simple slopes) at the "
                             "moderator values you declare.", extra=("No causal language without declared "
                                                                       "identification assumptions.",))]
        return [_explain(Target(MLMED, "mlmed_mediation", "registry:mlmed_mediation"),
                         "X, M and Y measured in clusters (1-1-1, 2-1-1, 2-2-1)",
                         "Level-specific (within / between) indirect associations with Monte Carlo intervals.",
                         extra=("An indirect association is causal mediation only under declared identification "
                                "assumptions.",), not_offered=(_ref("m04.nonlinear"), _ref("m01.conflated_levels")))]
    if g == "power":
        if a["plan_for"] == "precision":
            return [_explain(Target(POWER, "", "simpower:icc_precision"), "planning the precision of an estimate",
                             "Closed-form / simulated planning for ICC, alpha, kappa and limits-of-agreement precision, "
                             "and recruitment with attrition.", estimand="expected interval width or power of the "
                             "planned estimate under the assumed parameters")]
        return [_explain(Target(POWER, "", "simpower:refit_lmm"), "a clustered or longitudinal design you will analyse "
                         "with a mixed model or GEE", "Power by refitting the planned analysis to simulated datasets, "
                         "with Monte Carlo uncertainty and a power curve over the number of units.",
                         estimand="unconditional power of the planned analysis under the assumed design",
                         not_offered=(_ref("p01.design_effect_substitution"), _ref("p06.stop_on_power")))]
    if g == "missing":
        return [_explain(Target(MI, "", "mi:I03.two_level"), "outcome or covariates are missing (MAR plausible)",
                         "Multiple imputation in the Missing Data workspace: plan with PMM guidance, multilevel and "
                         "questionnaire-item imputation, pooled mixed models and custom pooled contrasts.",
                         estimand="the analysis model's estimand, pooled over m completed datasets by Rubin's rules",
                         not_offered=(_ref("i03.multilevel_categorical"), _ref("i04.pool.unsupported_model")))]
    if g == "discovery":
        return [_explain(Target(DISCOVERY, "", "amd:structured_search"), "a declared set of candidate structures",
                         "Deterministic roster of random-effect, growth or covariance candidates on the same sample "
                         "and likelihood, with grouped / forward validation; the selected model is transferred only "
                         "after your confirmation.", estimand="relative fit / predictive performance of the declared "
                         "candidates (exploratory, not confirmatory)",
                         not_offered=(_ref("v01.amd.incompatible_likelihood"), _ref("v04.causal_claim")))]
    raise AssistantError(f"no rule for goal {g!r}")


def recommend(answers: Mapping[str, Any]) -> Advice:
    a = {k: v for k, v in answers.items() if v not in (None, "", [])}
    bad = [k for k in a if k not in QUESTIONS] + [k for k, v in a.items() if k in QUESTIONS
                                                    and v not in {c[0] for c in QUESTIONS[k].choices}]
    if bad:
        return Advice("clarify", "Some answers are not valid: " + ", ".join(sorted(set(bad))) + ".")
    keys = path(a)
    rel = {k: a[k] for k in keys if k in a}
    why = [f"{QUESTIONS[k].text} -> {QUESTIONS[k].label(v)}" for k, v in rel.items()]
    pending = [QUESTIONS[k] for k in keys if k not in rel]
    if pending:
        return Advice("incomplete", "Answer the remaining question(s).", questions=tuple(pending),
                      rationale=tuple(why))
    recs = tuple(_rules(rel))
    why.append("recommended: " + ", ".join(f"{r.target.page}:{r.target.key or r.target.route}" for r in recs))
    return Advice("recommend", "Recommendation", recs, rationale=tuple(why))


def record(answers: Mapping[str, Any], advice: Advice, chosen: Target | None = None) -> dict[str, Any]:
    from ..core.registry import REGISTRY_VERSION

    return {"time": _dt.datetime.now().isoformat(timespec="seconds"), "ruleset_version": RULESET_VERSION,
            "registry_version": REGISTRY_VERSION, "answers": dict(answers), "status": advice.status,
            "reason": advice.reason, "rationale": list(advice.rationale),
            "recommended": [r.target.as_dict() for r in advice.recommendations],
            "chosen": chosen.as_dict() if chosen else None}


def iter_leaves(answers: Mapping[str, Any] | None = None) -> Iterator[dict[str, Any]]:
    a = dict(answers or {})
    pend = next_questions(a)
    if not pend:
        yield a
        return
    for v, _lab in pend[0].choices:
        yield from iter_leaves({**a, pend[0].key: v})


# ---- supplements for the inherited rule set ----------------------------------------------------------------------------

def supplements(answers: Mapping[str, Any], advice: Any) -> list[Recommendation]:
    """v1.6.0 routes for inherited questions the c07-2 rules leave 'unsupported' (the inherited advice is unchanged)."""
    if getattr(advice, "status", "") != "unsupported":
        return []
    a = {k: v for k, v in answers.items() if v not in (None, "", [])}
    out = a.get("outcome")
    if a.get("survey") == "yes" or out not in ("count", "skewed"):
        return []
    clustered = a.get("clusters") == "yes" or a.get("objective") == "change"
    if not clustered or (a.get("objective") == "describe") or a.get("groups") == "one":
        return []
    return _rules({"goal": "mixed", "outcome": out})
