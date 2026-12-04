"""Statistical Screening (Alpha.4 C-04 / C-05): one outcome, one predictor per test, a prospectively declared family.

What this is: an exploratory list of UNADJUSTED one-predictor associations with an outcome, each test on its own
(or a common) complete-case sample, with a multiplicity adjustment over a family the user defined before the run. What
it is not: a variable-selection procedure. Nothing is selected, rejected or fitted jointly here; a significant
unadjusted association is not an independent effect, a non-significant one does not rule a confounder out, and
subject knowledge (not screening p-values) decides what enters a multivariable model. The user may hand an explicit
list of predictors to Automated Model Discovery together with the provenance of this run.

Flow: `plan()` (pure Python) classifies every outcome-predictor pair by measurement level, offers the compatible
methods (registry operation "screening"), applies the user's per-pair-type method choice and refuses what screening
cannot do (paired / repeated designs, identifiers, dates, free text, constants, too many categories) with a reason.
`build()` writes ONE R script that computes every planned test inside its own tryCatch (per-test n, missing, effect,
CI where standard, statistic, df, p and the natural-log p computed directly from the distribution tail). `run()` parses
the rows and adjusts the family in log space (analysis.multiplicity), storing the counts planned / evaluated / valid /
failed, the denominator policy and every exclusion.

Alpha.5 corrections (schema sx-screening/2):
- EXT-A4-05 hypothesis identity: every planned test carries an exact identity (outcome, predictor, method, pair type,
  EFFECTIVE event, reference and comparison categories, EFFECTIVE sidedness, design and its declaration, rank scores,
  declared outcome kind) and a `hypothesis_id` digest of it. The family id is derived from the ordered hypothesis ids,
  the adjustment, the denominator policy, the sample policy and the design, so two runs that test different hypotheses
  (another event, reference, direction or design) never share a family id. The run identity binds the family to the
  analysed data view and the exact script. The readable `key` (screen:outcome~predictor:method) is kept for display,
  ordering of exact ties and compatibility with sx-screening/1 records.
- EXT-A4-06 complete records: R rows are checked before any adjustment. A duplicated or unknown result row rejects the
  run (no adjustment at all); a row whose method-specific fields are missing or inconsistent (wrong statistic for the
  method, missing df, effect outside its range, n that does not add up, p that does not follow from the statistic) is
  a FAILED test with the reason "incomplete or inconsistent result". Policy for partially failed families: failed and
  refused hypotheses are never given p = 1 and never silently dropped; they are listed as exclusions, the family records
  m, m_planned, m_valid and `complete` (all planned hypotheses valid), and an incomplete family makes the result a
  WARNING. Stored records are re-validated (`validate_record`) before display-dependent actions (transfer).
- REQ-02 count outcomes (declared by the user: outcome_kind = "count") with unadjusted Poisson / NB2 / quasi-Poisson
  one-predictor regressions (alpha.3 W1.05 conventions and IRLS control), and design-adjusted SURVEY screening
  (design = "survey" with an analysis.survey.SurveyDesign): svyglm Wald t / F on the design df, Rao-Scott F and the
  design-based rank test (survey::svyranktest; REQ-04), per-test domains by subset() of the full design.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

from ..core.dataset import Dataset
from ..core.schema import AnalysisResult, Status, Table
from ..core.variables import Measure, Role, Storage
from ..rbridge.codegen import alias, factor_label, r_num, r_str, r_vec
from . import multiplicity as M
from .session import RSession

SCREENING_SCHEMA = "sx-screening/2"
LEGACY_SCHEMAS = ("sx-screening/1",)          # alpha.4: identity without event / reference / sidedness / design
IDENTITY_VERSION = 2                          # hypothesis / family / run identity rules (EXT-A4-05)
MAX_LEVELS = 20

METHODS: dict[str, str] = {
    "pearson": "Pearson correlation (t test, df = n - 2)",
    "spearman": "Spearman rank correlation (asymptotic t approximation)",
    "kendall": "Kendall tau-b (asymptotic normal, tie-corrected)",
    "welch": "Welch t-test (unequal variances)",
    "student": "Student t-test (pooled variance)",
    "mann_whitney": "Mann-Whitney / Wilcoxon rank-sum (asymptotic normal, tie-corrected, no continuity correction)",
    "anova_welch": "Welch one-way ANOVA (unequal variances)",
    "anova": "One-way ANOVA (F test, equal variances)",
    "kruskal": "Kruskal-Wallis (chi-square approximation)",
    "chisq": "Pearson chi-square test of independence (no continuity correction)",
    "fisher": "Fisher's exact test",
    "logistic": "Unadjusted binary logistic regression (one predictor)",
    # REQ-02: count outcomes (declared), alpha.3 GLM conventions (analysis.glm)
    "poisson": "Unadjusted Poisson regression (log link; Wald z / likelihood-ratio)",
    "nb2": "Unadjusted negative binomial NB2 regression (log link; Wald z / likelihood-ratio, theta re-estimated)",
    "quasipoisson": "Unadjusted quasi-Poisson regression (log link; Pearson-scaled Wald t / deviance F, no likelihood)",
    # REQ-02 / REQ-04: design-based survey screening (survey package; analysis.survey design)
    "svy_slope": "Survey-weighted linear regression slope (svyglm; design-based Wald t on the design df)",
    "svy_meandiff": "Survey-weighted difference of two population means (svyglm; design-based Wald t)",
    "svy_wald": "Survey-weighted comparison of population means across 3+ groups (svyglm; design-based Wald F)",
    "svy_logistic": "Survey-weighted logistic regression (svyglm quasibinomial; design-based Wald t / F)",
    "svy_quasipoisson": "Survey-weighted log-linear count regression (svyglm quasipoisson; design-based Wald t / F)",
    "svy_chisq": "Design-adjusted test of independence (survey::svychisq, Rao-Scott second-order F)",
    "svy_rank": "Design-based rank test (survey::svyranktest, Lumley-Scott; 2 groups: t, 3+ groups: F)",
}
# screening method -> the production analysis (capability registry key) whose test it is ('' = Survey workspace method:
# outside the capability registry, verified per configuration in SURVEY_CONFIG)
METHOD_KEYS: dict[str, str] = {
    "pearson": "cor_pair", "spearman": "cor_pair", "kendall": "cor_pair", "welch": "t_welch",
    "student": "t_independent", "mann_whitney": "mann_whitney", "anova_welch": "anova_welch", "anova": "anova_oneway",
    "kruskal": "kruskal_wallis", "chisq": "assoc_table", "fisher": "assoc_table", "logistic": "logistic",
    "poisson": "glm_poisson", "nb2": "glm_nb2", "quasipoisson": "glm_quasipoisson",
}
SURVEY_METHODS = ("svy_slope", "svy_meandiff", "svy_wald", "svy_logistic", "svy_quasipoisson", "svy_chisq", "svy_rank")
PAIR_TYPES: dict[str, tuple[str, tuple[str, ...]]] = {
    # pair type: (description, compatible methods - the first is the suggestion)
    "cont_cont": ("continuous outcome, continuous predictor", ("pearson", "spearman", "kendall")),
    "cont_bin": ("continuous outcome, two-group predictor", ("welch", "student", "mann_whitney")),
    "cont_cat": ("continuous outcome, predictor with 3+ groups", ("anova_welch", "anova", "kruskal")),
    "bin_cont": ("binary outcome, continuous predictor", ("logistic", "welch", "mann_whitney")),
    "bin_cat": ("binary outcome, categorical predictor", ("chisq", "fisher", "logistic")),
    "cat_cont": ("outcome with 3+ categories, continuous predictor", ("anova_welch", "anova", "kruskal")),
    "cat_cat": ("outcome with 3+ categories, categorical predictor", ("chisq", "fisher")),
    "count_cont": ("count outcome, continuous predictor", ("poisson", "nb2", "quasipoisson")),
    "count_bin": ("count outcome, two-group predictor", ("poisson", "nb2", "quasipoisson")),
    "count_cat": ("count outcome, predictor with 3+ groups", ("poisson", "nb2", "quasipoisson")),
}
# design = "survey": the design-based methods per pair type (first = suggestion). Only these configurations are offered;
# a pair type without an entry is refused with SURVEY_REFUSED's reason.
SURVEY_PAIR_TYPES: dict[str, tuple[str, ...]] = {
    "cont_cont": ("svy_slope",),
    "cont_bin": ("svy_meandiff", "svy_rank"),
    "cont_cat": ("svy_wald", "svy_rank"),
    "bin_cont": ("svy_logistic", "svy_meandiff", "svy_rank"),
    "bin_cat": ("svy_chisq", "svy_logistic"),
    "cat_cont": ("svy_wald", "svy_rank"),
    "cat_cat": ("svy_chisq",),
    "count_cont": ("svy_quasipoisson",),
    "count_bin": ("svy_quasipoisson",),
    "count_cat": ("svy_quasipoisson",),
}
RANK_SCORES = {"wilcoxon": "Wilcoxon (Kruskal-Wallis) rank scores", "vanderWaerden": "van der Waerden normal scores",
               "median": "median scores (above / below the population median)"}
DESIGNS = {"independent": "independent rows (ordinary tests)",
           "survey": "complex survey design declared by the user (design-based tests on the design df)"}
COUNT_KINDS = {"": "from the measurement level", "count": "count of events (whole numbers >= 0), declared by the user"}
DIRECTIONAL = {"pearson", "spearman", "kendall", "welch", "student", "mann_whitney", "logistic", "poisson", "nb2",
               "quasipoisson", "svy_slope", "svy_meandiff", "svy_logistic", "svy_quasipoisson", "svy_rank"}
# methods whose test is a 1-df test only for a numeric or two-category predictor (3+ categories: omnibus, two-sided)
ONE_DF_UNLESS_MULTI = {"logistic", "poisson", "nb2", "quasipoisson", "svy_logistic", "svy_quasipoisson", "svy_rank"}
SAMPLE_POLICIES = {
    "per_test": "Available complete cases per test (outcome and that predictor); n differs between tests",
    "common": "Common sample: rows complete on the outcome and EVERY evaluated predictor; one n for all tests",
}
DENOMINATOR_POLICIES = {
    "valid": "m = number of tests with a valid p-value (failed / refused tests excluded and disclosed)",
    "planned": "m = number of planned hypotheses (conservative: failed / refused tests still count in m, "
               "their p-values are never set to 1)",
}
INCOMPLETE_POLICY = (
    "Failed and refused hypotheses are never given p = 1 and never dropped silently: each is listed with its reason. "
    "A test enters the adjustment only with a complete, valid method-specific result (statistic, df where the method "
    "has one, effect in range, n, and a p-value that follows from the statistic). With the 'valid' denominator the "
    "adjustment covers the valid tests only (m = valid count) and the family is marked INCOMPLETE; with 'planned', m "
    "counts every planned hypothesis. Duplicated or unknown result rows reject the whole run (nothing is adjusted).")
ALTERNATIVES = {"two.sided": "two-sided", "greater": "greater (positive association)",
                "less": "less (negative association)"}
CAUTION = ("Exploratory screening: every p-value is an UNADJUSTED one-predictor association. It is not an independent "
           "effect, it can be produced or hidden by confounding, and screening never decides on its own which "
           "variables belong in a model: confounders are chosen from subject knowledge, not from these p-values. "
           "Nothing is selected automatically and no causal conclusion follows.")
ABOUT = (
    "<p><b>About screening.</b> Screening runs one simple test per predictor: is this predictor, on its own, "
    "associated with the outcome? Each row is a separate unadjusted test (a correlation, a two- or k-group comparison, "
    "a table test, or an unadjusted logistic regression), chosen from the measurement levels of the two variables; "
    "you confirm the method for each kind of pair.</p>"
    "<p><b>Why a family and an adjustment.</b> Running many tests makes some small p-values likely by chance. Before "
    "the run you declare the family (here: every planned test of this outcome) and an adjustment. Benjamini-Hochberg "
    "(default) controls the expected share of false findings among the flagged ones; Benjamini-Yekutieli does so "
    "under any dependence; Holm and Bonferroni control the chance of any false finding. The family is fixed in "
    "advance: never redefine it after seeing which tests were significant.</p>"
    "<p><b>Samples.</b> By default each test uses the rows complete on the outcome and that predictor, so n can differ "
    "between rows. The common-sample option uses only rows complete on all of them; samples are never mixed "
    "silently.</p>"
    "<p><b>What screening cannot tell you.</b> An unadjusted association may vanish, reverse or appear once other "
    "variables are accounted for (confounding, Simpson's paradox). Confounders belong in a model because of what is "
    "known about the subject, even if their screening p-value is large. Use the list as a starting point for a "
    "model you specify on subject grounds, not as a selection rule.</p>")


class ScreeningError(ValueError):
    """The screening request cannot be run (reason in the message)."""


@dataclass
class ScreeningSpec:
    outcome: str
    predictors: list[str]                                   # user order (the stable order of the family)
    methods: dict[str, str] = field(default_factory=dict)  # pair type -> method; missing = the suggestion
    event: Any = None                                       # binary outcome: the event category (code)
    references: dict[str, Any] = field(default_factory=dict)   # categorical predictor -> reference category (code)
    alternative: str = "two.sided"
    conf: float = 0.95
    sample_policy: str = "per_test"
    adjust: str = M.DEFAULT_METHOD
    denominator: str = "valid"
    family_name: str = ""
    objective: str = "exploratory screening of unadjusted one-predictor associations"
    design: str = "independent"                             # independent | survey ("paired" / "repeated" are refused)
    survey: dict[str, Any] | None = None                    # design = "survey": analysis.survey.SurveyDesign.to_dict()
    outcome_kind: str = ""                                  # "" (measurement level) | "count" (declared by the user)
    rank_scores: str = "wilcoxon"                           # svy_rank: survey::svyranktest scores

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ScreeningSpec":
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class PlannedTest:
    predictor: str
    key: str                     # readable hypothesis key (display, tie order, sx-screening/1 compatibility)
    pair_type: str = ""
    method: str = ""
    allowed: tuple[str, ...] = ()
    reason: str = ""             # why this method / pair type
    refusal: str = ""            # non-empty: not evaluated
    reference: Any = None        # code of the reference category (directional group comparisons, logistic)
    comparison: Any = None       # code of the comparison category
    alternative: str = "two.sided"
    estimand: str = ""
    event: Any = None            # EFFECTIVE event code (None: the test does not depend on the event category)
    design: str = "independent"
    identity: dict[str, Any] = field(default_factory=dict)   # EXT-A4-05: the exact hypothesis (see hypothesis_identity)
    hypothesis_id: str = ""

    @property
    def evaluated(self) -> bool:
        return not self.refusal


# ---- identities (EXT-A4-05) ---------------------------------------------------------------------------------------

def _digest(x: Any) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def design_identity(spec: ScreeningSpec) -> dict[str, Any]:
    """The declared design as part of every hypothesis: 'independent', or the full survey declaration."""
    if spec.design == "survey":
        from .survey import SurveyDesign

        return {"design": "survey", "survey": SurveyDesign.from_dict(spec.survey or {}).to_dict()}
    return {"design": spec.design}


def hypothesis_key(outcome: str, predictor: str, method: str) -> str:
    return f"screen:{outcome}~{predictor}:{method or 'refused'}"


def hypothesis_identity(spec: ScreeningSpec, t: PlannedTest) -> dict[str, Any]:
    """Everything that makes the tested null hypothesis (and its direction) what it is. Refused hypotheses keep the
    planned method ('' if none) so the family still lists them exactly."""
    return {"v": IDENTITY_VERSION, "outcome": spec.outcome, "outcome_kind": spec.outcome_kind or "",
            "predictor": t.predictor, "pair_type": t.pair_type, "method": t.method,
            "event": t.event, "reference": t.reference, "comparison": t.comparison,
            "alternative": t.alternative, "rank_scores": spec.rank_scores if t.method == "svy_rank" else None,
            **design_identity(spec)}


def _set_identity(spec: ScreeningSpec, t: PlannedTest) -> PlannedTest:
    t.design = spec.design
    t.identity = hypothesis_identity(spec, t)
    t.hypothesis_id = "h2-" + _digest(t.identity)[:20]
    return t


def _observed_levels(ds: Dataset, name: str) -> list[Any]:
    col = ds.analysis_frame([name])[name].dropna()
    seen = set(col.unique().tolist())
    return [c for c in ds.levels(name) if c in seen]


def classify(ds: Dataset, name: str, declared: str = "") -> tuple[str, str]:
    """('continuous' | 'binary' | 'categorical' | 'count', '') or ('', refusal reason). 'count' only when the user
    declared the variable a count (never inferred from integer values)."""
    v = ds.var(name)
    if v.storage is Storage.DATETIME:
        return "", "date/time variable: screening has no test for it (derive a numeric time first)"
    if v.role is Role.ID:
        return "", "identifier (ID role): not a predictor or outcome"
    if v.role is Role.EXCLUDED:
        return "", "excluded variable (role)"
    if declared == "count":
        if v.storage is not Storage.NUMERIC or v.is_categorical:
            return "", "declared as a count, but it is not a numeric (non-categorical) variable"
        col = ds.analysis_frame([name])[name].dropna()
        bad = int(((col < 0) | (col != col.round())).sum()) if len(col) else 0
        if bad:
            return "", (f"declared as a count, but {bad} value(s) are not whole numbers >= 0 (values are never rounded "
                        "or shifted)")
        if len(col) and (col == 0).all():
            return "", "every count is 0: no count model is estimable"
        if col.nunique() < 2:
            return "", "constant in the analysed rows"
        return "count", ""
    if declared:
        return "", f"unknown declared outcome kind {declared!r}"
    if v.is_categorical:
        k = len(_observed_levels(ds, name))
        if k < 2:
            return "", "fewer than two observed categories (constant)"
        if k > MAX_LEVELS:
            return "", f"{k} categories: more than {MAX_LEVELS}, too many for a screening test"
        return ("binary" if k == 2 else "categorical"), ""
    if v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC:
        col = ds.analysis_frame([name])[name].dropna()
        if col.nunique() < 2:
            return "", "constant in the analysed rows"
        return "continuous", ""
    return "", "free text (not numeric and not categorical)"


def _pair_type(yk: str, xk: str) -> str:
    y = {"continuous": "cont", "binary": "bin", "categorical": "cat", "count": "count"}[yk]
    x = {"continuous": "cont", "binary": "bin", "categorical": "cat", "count": "cont"}[xk]
    if y == "cont":
        return {"cont": "cont_cont", "bin": "cont_bin", "cat": "cont_cat"}[x]
    if y == "count":
        return {"cont": "count_cont", "bin": "count_bin", "cat": "count_cat"}[x]
    if y == "bin":
        return "bin_cont" if x == "cont" else "bin_cat"
    return "cat_cont" if x == "cont" else "cat_cat"


def compatible_methods(pair_type: str, design: str = "independent") -> tuple[str, ...]:
    """The eligible methods for a pair type and design. Independent rows: the registry-eligible methods (fail closed:
    a method whose production analysis lost the 'screening' operation is not offered). Survey: the verified
    design-based configurations (SURVEY_PAIR_TYPES)."""
    if design == "survey":
        return SURVEY_PAIR_TYPES.get(pair_type, ())
    from ..core.registry import allows

    return tuple(m for m in PAIR_TYPES[pair_type][1] if allows(METHOD_KEYS[m], "screening"))


def repeated_rows(ds: Dataset) -> str:
    """A refusal reason when rows repeat participants (ID role with duplicated values), else ''."""
    ids = [v.name for v in ds.variables.values() if v.role is Role.ID]
    for n in ids:
        col = ds.analysis_frame([n])[n].dropna()
        if col.duplicated().any():
            return (f"rows repeat participants ({ds.var(n).display_name} has duplicated values): screening tests "
                    "assume independent rows. Paired or repeated-measures screening is not available; use one row "
                    "per participant (filter one wave) or Mixed & Longitudinal Models.")
    return ""


def _survey_design(ds: Dataset, spec: ScreeningSpec) -> list[str]:
    """Validate the declared survey design (analysis.survey.check_design: the same refusals as the Survey workspace,
    e.g. JKn / Fay replicate weights, pooled waves). Returns the design warnings."""
    from .survey import SurveyDesign, SurveyInputError, check_design

    if not isinstance(spec.survey, dict):
        raise ScreeningError("Survey screening needs the declared survey design (weights, PSU, strata, FPC or "
                             "replicate weights).")
    d = SurveyDesign.from_dict(spec.survey)
    try:
        warns = check_design(ds, d)
    except SurveyInputError as e:
        raise ScreeningError(f"Survey design: {e}") from None
    used = set(d.variables())
    clash = [n for n in [spec.outcome, *spec.predictors] if n in used]
    if clash:
        raise ScreeningError(f"{ds.var(clash[0]).display_name} is a design variable (weight / PSU / strata / FPC / "
                             "replicate weight); it cannot also be the outcome or a predictor.")
    return warns


def plan(ds: Dataset, spec: ScreeningSpec) -> list[PlannedTest]:
    """One PlannedTest per predictor, in the user's order. Raises ScreeningError for a run that cannot be planned
    at all (unknown variables, paired / repeated designs, invalid options)."""
    if spec.design not in DESIGNS:
        raise ScreeningError(f"{spec.design} designs are not available in screening: every test assumes independent "
                             "rows (or a declared complex survey design). Use the Analysis Builder (paired tests) or "
                             "Mixed & Longitudinal Models.")
    if not spec.outcome or spec.outcome not in ds.variables:
        raise ScreeningError("Choose an outcome.")
    if not spec.predictors:
        raise ScreeningError("Choose at least one predictor.")
    if len(set(spec.predictors)) != len(spec.predictors):
        raise ScreeningError("A predictor is listed twice.")
    for n in spec.predictors:
        if n not in ds.variables:
            raise ScreeningError(f"Unknown variable {n!r}.")
    if spec.alternative not in ALTERNATIVES:
        raise ScreeningError(f"Unknown alternative {spec.alternative!r}.")
    if not (0.5 <= float(spec.conf) < 1):
        raise ScreeningError("The confidence level must be in [0.5, 1).")
    if spec.sample_policy not in SAMPLE_POLICIES:
        raise ScreeningError(f"Unknown sample policy {spec.sample_policy!r}.")
    if spec.adjust not in M.METHODS:
        raise ScreeningError(f"Unknown adjustment {spec.adjust!r}.")
    if spec.denominator not in DENOMINATOR_POLICIES:
        raise ScreeningError(f"Unknown denominator policy {spec.denominator!r}.")
    if spec.outcome_kind not in COUNT_KINDS:
        raise ScreeningError(f"Unknown outcome kind {spec.outcome_kind!r}.")
    if spec.rank_scores not in RANK_SCORES:
        raise ScreeningError(f"Unknown rank scores {spec.rank_scores!r}.")
    survey = spec.design == "survey"
    if survey:
        _survey_design(ds, spec)            # repeated rows: check_design's pooled-waves rule applies
    else:
        if spec.survey:
            raise ScreeningError("A survey design was declared but the design is 'independent': choose the survey "
                                 "design explicitly (a declared design is never ignored).")
        rep = repeated_rows(ds)
        if rep:
            raise ScreeningError(rep)
    yk, yref = classify(ds, spec.outcome, spec.outcome_kind)
    if yref:
        raise ScreeningError(f"Outcome {ds.var(spec.outcome).display_name}: {yref}.")
    for pt, m in spec.methods.items():
        offered = SURVEY_PAIR_TYPES.get(pt, ()) if survey else PAIR_TYPES.get(pt, ("", ()))[1]
        if pt not in PAIR_TYPES or m not in offered:
            raise ScreeningError(f"{m!r} is not a compatible method for {pt!r}"
                                 + (" with a survey design." if survey else "."))
    y_levels = _observed_levels(ds, spec.outcome) if yk in ("binary", "categorical") else []
    if yk == "binary" and spec.event is not None and spec.event not in y_levels:
        raise ScreeningError("The event category is not an observed category of the outcome.")
    out: list[PlannedTest] = []

    def done(t: PlannedTest) -> None:
        out.append(_set_identity(spec, t))

    for n in spec.predictors:
        if n == spec.outcome:
            done(PlannedTest(n, hypothesis_key(spec.outcome, n, ""), refusal="the outcome itself"))
            continue
        xk, xref = classify(ds, n)
        if xref:
            done(PlannedTest(n, hypothesis_key(spec.outcome, n, ""), refusal=xref))
            continue
        pt = _pair_type(yk, xk)
        allowed = compatible_methods(pt, spec.design)
        if not allowed:
            done(PlannedTest(n, hypothesis_key(spec.outcome, n, ""), pair_type=pt,
                             refusal=("no design-based screening method is available for this pair type" if survey else
                                      "no method for this pair type is available in the capability registry")))
            continue
        method = spec.methods.get(pt) or allowed[0]
        if method not in allowed:
            done(PlannedTest(n, hypothesis_key(spec.outcome, n, method), pair_type=pt, method=method,
                             refusal=f"{method} is not available for screening in the capability registry"))
            continue
        t = PlannedTest(n, hypothesis_key(spec.outcome, n, method), pair_type=pt, method=method, allowed=allowed,
                        reason=f"{PAIR_TYPES[pt][0]}: {'suggested' if method == allowed[0] else 'chosen'} "
                               f"{METHODS[method]}")
        x_multi = xk == "categorical"
        group_multi = method == "svy_rank" and pt in ("cont_cat", "cat_cont")
        t.alternative = spec.alternative if method in DIRECTIONAL and not (
            method in ONE_DF_UNLESS_MULTI and (x_multi or group_multi)) else "two.sided"
        yn, xn = ds.var(spec.outcome).display_name, ds.var(n).display_name
        lab = lambda var, c: ds.level_label(var, c)  # noqa: E731
        needs_event = pt in ("bin_cont",) or (pt == "bin_cat" and method in ("logistic", "svy_logistic"))
        if needs_event:
            if spec.event is None:
                t.refusal = "choose the event category of the binary outcome"
                done(t)
                continue
            other = [c for c in y_levels if c != spec.event][0]
            t.event = spec.event
        if pt == "bin_cont" and method in ("welch", "mann_whitney", "svy_meandiff", "svy_rank"):
            t.comparison, t.reference = spec.event, other
        if xk == "binary" and (pt in ("cont_bin", "count_bin") or method in ("logistic", "svy_logistic")):
            levels = _observed_levels(ds, n)
            ref = spec.references.get(n)
            if ref is None:
                v = ds.var(n)
                ref = v.reference_level if v.reference_level in levels else levels[0]
            if ref not in levels:
                t.refusal = "the reference category is not an observed category"
                done(t)
                continue
            t.reference, t.comparison = ref, [c for c in levels if c != ref][0]
        if xk == "categorical" and method in ("logistic", "svy_logistic", "poisson", "nb2", "quasipoisson",
                                              "svy_quasipoisson", "svy_wald", "svy_rank"):
            levels = _observed_levels(ds, n)
            ref = spec.references.get(n)
            if ref is None:
                v = ds.var(n)
                ref = v.reference_level if v.reference_level in levels else levels[0]
            if ref not in levels:
                t.refusal = "the reference category is not an observed category"
                done(t)
                continue
            t.reference = ref
        t.estimand = _estimand(ds, spec, t, xk, yn, xn, lab)
        done(t)
    return out


def _estimand(ds: Dataset, spec: ScreeningSpec, t: PlannedTest, xk: str, yn: str, xn: str, lab: Any) -> str:
    method, pt, n = t.method, t.pair_type, t.predictor
    pop = "population " if method in SURVEY_METHODS else ""
    if method in ("pearson", "spearman", "kendall"):
        return {"pearson": "Pearson r", "spearman": "Spearman rho", "kendall": "Kendall tau-b"}[method] + \
            f" of {yn} and {xn}"
    if method in ("welch", "student", "mann_whitney", "svy_meandiff") or (method == "svy_rank" and t.comparison
                                                                          is not None):
        gv, vv = (spec.outcome, n) if pt == "bin_cont" else (n, spec.outcome)
        gn, vn = ds.var(gv).display_name, ds.var(vv).display_name
        if method == "mann_whitney":
            return (f"P({vn} in {gn}={lab(gv, t.comparison)} > {vn} in {gn}={lab(gv, t.reference)}) "
                    "+ 0.5 P(tie)")
        if method == "svy_rank":
            return (f"difference in population mean {RANK_SCORES[spec.rank_scores].split(' (')[0]} of {vn} "
                    f"(design-weighted ranks), {gn}={lab(gv, t.comparison)} minus {gn}={lab(gv, t.reference)}")
        return (f"{pop}mean {vn} in {gn}={lab(gv, t.comparison)} minus {pop}mean {vn} in "
                f"{gn}={lab(gv, t.reference)}")
    if method in ("anova", "anova_welch", "kruskal", "svy_wald", "svy_rank"):
        gv, vv = (n, spec.outcome) if pt == "cont_cat" else (spec.outcome, n)
        what = {"kruskal": "distribution of", "svy_rank": "population mean rank scores of"}.get(method, f"{pop}mean")
        return (f"equality of {what} {ds.var(vv).display_name} across the categories of {ds.var(gv).display_name} "
                "(omnibus)")
    if method in ("chisq", "fisher", "svy_chisq"):
        return f"{pop}independence of {yn} and {xn} (omnibus)"
    if method == "svy_slope":
        return f"population least-squares slope of {yn} on {xn} (per one unit of {xn})"
    if method in ("poisson", "nb2", "quasipoisson", "svy_quasipoisson"):
        what = f"{pop}ratio of expected counts of {yn} (no exposure: not an incidence rate ratio)"
        if xk == "continuous":
            return f"{what} per one-unit increase of {xn}"
        if xk == "binary":
            return f"{what}, {xn}={lab(n, t.comparison)} vs {lab(n, t.reference)}"
        test = "deviance F test" if method == "quasipoisson" else (
            "design-based Wald F" if method == "svy_quasipoisson" else "likelihood-ratio test")
        return f"no association of {xn} with the log expected count of {yn} ({test}, reference {lab(n, t.reference)})"
    ev = lab(spec.outcome, spec.event)
    if xk == "continuous":
        return f"{pop}odds ratio of {yn}={ev} per one-unit increase of {xn}"
    if xk == "binary":
        return f"{pop}odds ratio of {yn}={ev}, {xn}={lab(n, t.comparison)} vs {lab(n, t.reference)}"
    test = "design-based Wald F" if method == "svy_logistic" else "likelihood-ratio test"
    return f"no association of {xn} with the log-odds of {yn}={ev} ({test}, reference {lab(n, t.reference)})"


def plan_identity(tests: list[PlannedTest]) -> list[str]:
    """The ordered hypothesis ids of a plan (a confirmed plan is run only if this is unchanged)."""
    return [t.hypothesis_id for t in tests]


def family_id(spec: ScreeningSpec, tests: list[PlannedTest]) -> str:
    """EXT-A4-05: derived from the exact ordered hypotheses (ids include event, reference, comparison, sidedness and
    design) plus the adjustment, denominator, sample policy and design. Never from the readable keys alone."""
    body = {"v": IDENTITY_VERSION, "outcome": spec.outcome, "hypotheses": plan_identity(tests),
            "adjust": spec.adjust, "denominator": spec.denominator, "sample": spec.sample_policy,
            "alternative": spec.alternative, **design_identity(spec)}
    return "fam-v2-" + _digest(body)[:20]


def legacy_family_id(spec: ScreeningSpec, tests: list[PlannedTest]) -> str:
    """The alpha.4 (sx-screening/1) family id: readable keys only (kept to re-verify stored legacy records)."""
    body = json.dumps({"outcome": spec.outcome, "keys": [t.key for t in tests], "adjust": spec.adjust,
                       "denominator": spec.denominator, "sample": spec.sample_policy, "alternative": spec.alternative},
                      sort_keys=True)
    return "fam-" + hashlib.sha256(body.encode()).hexdigest()[:12]


# ---- R code ------------------------------------------------------------------------------------------------------

SCREENING_R = r"""# ---- StatExplore: screening helpers (natural-log p from the distribution tail, never log(0)) ----
sx_sc_tail <- function(stat, df, alt, dist) {
  lo <- function(q) if (dist == "t") stats::pt(q, df, log.p = TRUE) else stats::pnorm(q, log.p = TRUE)
  up <- function(q) if (dist == "t") stats::pt(q, df, lower.tail = FALSE, log.p = TRUE) else
    stats::pnorm(q, lower.tail = FALSE, log.p = TRUE)
  switch(alt, two.sided = min(0, log(2) + lo(-abs(stat))), greater = up(stat), less = lo(stat))
}
sx_sc_num <- function(x) { x <- suppressWarnings(as.numeric(x)); if (length(x) != 1 || !is.finite(x)) NA_real_ else x }
sx_sc_new <- function(i) list(key = sx_sc_keys[i], predictor = sx_sc_preds[i], method = sx_sc_methods[i],
  n = NA_real_, n_missing = NA_real_, n_base = NA_real_, alternative = "two.sided", effect_name = "", effect = NA_real_,
  ci_low = NA_real_, ci_high = NA_real_, ci_method = "", statistic_name = "", statistic = NA_real_,
  df1 = NA_real_, df2 = NA_real_, p = NA_real_, log_p = NA_real_, diagnostics = "", failure = "")
sx_sc_groups <- function(g, comp, ref) {
  if (!(comp %in% levels(g)) || !(ref %in% levels(g))) stop("a compared category has no rows in the analysed sample")
  list(comp = comp, ref = ref)
}
sx_sc_test <- function(i, r) {
  m <- sx_sc_methods[i]; pt <- sx_sc_types[i]; alt <- sx_sc_alts[i]; r$alternative <- alt
  x <- sx_sc_base[[sx_sc_preds[i]]]; y <- sx_sc_base[[sx_sc_y]]
  keep <- if (sx_sc_common) sx_sc_cc else (!is.na(x) & !is.na(y))
  r$n_base <- nrow(sx_sc_base)
  if (sx_sc_survey) return(sx_sv_test(i, r, x, y, keep))
  x <- x[keep]; y <- y[keep]
  if (is.factor(x)) x <- droplevels(x)
  if (is.factor(y)) y <- droplevels(y)
  r$n <- length(y); r$n_missing <- nrow(sx_sc_base) - length(y)
  if (r$n < 3) { r$failure <- "fewer than 3 complete rows"; return(r) }
  if (m %in% c("pearson", "spearman", "kendall")) {
    if (stats::sd(x) == 0 || stats::sd(y) == 0) { r$failure <- "a variable is constant in the analysed rows"; return(r) }
    ct <- stats::cor.test(x, y, method = m, alternative = alt, conf.level = sx_sc_conf, exact = FALSE)
    est <- unname(ct$estimate); r$effect <- est
    r$effect_name <- c(pearson = "r", spearman = "rho", kendall = "tau_b")[[m]]
    if (m == "kendall") {
      r$statistic_name <- "z"; r$statistic <- unname(ct$statistic); r$log_p <- sx_sc_tail(r$statistic, NA, alt, "z")
    } else {
      r$statistic_name <- if (m == "pearson") "t" else "t (asymptotic)"; r$df1 <- r$n - 2
      r$statistic <- if (m == "pearson") unname(ct$statistic) else est * sqrt((r$n - 2) / (1 - est^2))
      r$log_p <- sx_sc_tail(r$statistic, r$df1, alt, "t")
    }
    if (m == "pearson") { r$ci_low <- ct$conf.int[1]; r$ci_high <- ct$conf.int[2]
      r$ci_method <- "Fisher z transformation" }
    else r$ci_method <- "none (no standard interval for this coefficient)"
    if (m != "pearson") r$diagnostics <- if (anyDuplicated(x) || anyDuplicated(y)) "ties present (average ranks)" else "no ties"
  } else if (m %in% c("welch", "student", "mann_whitney")) {
    if (pt == "bin_cont") { g <- y; v <- x } else { g <- x; v <- y }
    if (nlevels(g) != 2) { r$failure <- "the grouping variable does not have exactly 2 categories in the analysed rows"; return(r) }
    gg <- sx_sc_groups(g, sx_sc_comp[i], sx_sc_ref[i])
    a <- v[g == gg$comp]; b <- v[g == gg$ref]
    r$diagnostics <- sprintf("n %s = %d, n %s = %d; SD %s = %.4g, SD %s = %.4g", gg$comp, length(a), gg$ref, length(b),
                             gg$comp, stats::sd(a), gg$ref, stats::sd(b))
    if (length(a) < 2 || length(b) < 2) { r$failure <- "each group needs at least 2 rows"; return(r) }
    if (m == "mann_whitney") {
      wt <- stats::wilcox.test(a, b, alternative = alt, exact = FALSE, correct = FALSE)
      n1 <- length(a); n2 <- length(b); W <- unname(wt$statistic); nt <- table(rank(c(a, b)))
      s <- sqrt((n1 * n2 / 12) * ((n1 + n2 + 1) - sum(nt^3 - nt) / ((n1 + n2) * (n1 + n2 - 1))))
      if (!is.finite(s) || s == 0) { r$failure <- "all values tied: no rank information"; return(r) }
      r$statistic_name <- "z"; r$statistic <- (W - n1 * n2 / 2) / s; r$log_p <- sx_sc_tail(r$statistic, NA, alt, "z")
      r$effect_name <- "P(comparison > reference) + 0.5 P(tie)"; r$effect <- W / (n1 * n2)
      r$ci_method <- "none (no interval in screening)"
      r$diagnostics <- paste0(r$diagnostics, sprintf("; W = %.17g", W))
    } else {
      tt <- stats::t.test(a, b, alternative = alt, var.equal = (m == "student"), conf.level = sx_sc_conf)
      r$statistic_name <- "t"; r$statistic <- unname(tt$statistic); r$df1 <- unname(tt$parameter)
      r$log_p <- sx_sc_tail(r$statistic, r$df1, alt, "t")
      r$effect_name <- "mean difference"; r$effect <- mean(a) - mean(b)
      r$ci_low <- sx_sc_num(tt$conf.int[1]); r$ci_high <- sx_sc_num(tt$conf.int[2])
      r$ci_method <- if (m == "student") "Student t interval" else "Welch t interval"
    }
  } else if (m %in% c("anova", "anova_welch", "kruskal")) {
    if (pt == "cont_cat") { g <- x; v <- y } else { g <- y; v <- x }
    tab <- table(g)
    r$diagnostics <- paste0("group sizes: ", paste(names(tab), as.integer(tab), sep = " = ", collapse = ", "))
    if (nlevels(g) < 2) { r$failure <- "fewer than 2 categories in the analysed rows"; return(r) }
    if (m != "kruskal" && any(tab < 2)) { r$failure <- "a category has fewer than 2 rows"; return(r) }
    if (m == "kruskal") {
      kt <- stats::kruskal.test(v, g)
      r$statistic_name <- "chi-square (H)"; r$statistic <- unname(kt$statistic); r$df1 <- unname(kt$parameter)
      r$log_p <- stats::pchisq(r$statistic, r$df1, lower.tail = FALSE, log.p = TRUE)
      r$ci_method <- "none"
    } else {
      ow <- stats::oneway.test(v ~ g, var.equal = (m == "anova"))
      r$statistic_name <- "F"; r$statistic <- unname(ow$statistic)
      r$df1 <- unname(ow$parameter[1]); r$df2 <- unname(ow$parameter[2])
      r$log_p <- stats::pf(r$statistic, r$df1, r$df2, lower.tail = FALSE, log.p = TRUE)
      mu <- mean(v); sst <- sum((v - mu)^2); ssb <- sum(tapply(v, g, function(z) length(z) * (mean(z) - mu)^2))
      r$effect_name <- "eta squared (sample, descriptive)"; r$effect <- if (sst > 0) ssb / sst else NA_real_
      r$ci_method <- "none"
    }
  } else if (m %in% c("chisq", "fisher")) {
    tab <- table(x, y)
    if (nrow(tab) < 2 || ncol(tab) < 2) { r$failure <- "fewer than 2 categories in the analysed rows"; return(r) }
    ch <- suppressWarnings(stats::chisq.test(tab, correct = FALSE))
    ex <- ch$expected
    r$diagnostics <- sprintf("%d x %d table; minimum expected count %.3g; %d of %d cells expected < 5", nrow(tab),
                             ncol(tab), min(ex), sum(ex < 5), length(ex))
    r$effect_name <- "Cramer's V"; r$effect <- sqrt(unname(ch$statistic) / (r$n * (min(dim(tab)) - 1)))
    r$ci_method <- "none"
    if (m == "chisq") {
      if (min(ex) < 1 || mean(ex < 5) > 0.2) r$diagnostics <- paste0(r$diagnostics,
        "; chi-square approximation doubtful (consider Fisher's exact test)")
      r$statistic_name <- "chi-square"; r$statistic <- unname(ch$statistic); r$df1 <- unname(ch$parameter)
      r$log_p <- stats::pchisq(r$statistic, r$df1, lower.tail = FALSE, log.p = TRUE)
    } else {
      ft <- stats::fisher.test(tab, workspace = 2e7)
      r$statistic_name <- "none (exact)"
      if (ft$p.value > 0) r$log_p <- min(0, log(ft$p.value)) else {
        r$failure <- "the exact p-value underflowed (no log tail exists for Fisher's test): use the chi-square test"
      }
    }
  } else if (m == "logistic") {
    ev <- as.integer(y == sx_sc_event)
    if (length(unique(ev)) < 2) { r$failure <- "the outcome has only one category in the analysed rows"; return(r) }
    multi <- FALSE
    if (is.factor(x)) {
      if (nlevels(x) == 2) x <- factor(x, levels = c(sx_sc_ref[i], sx_sc_comp[i]))
      else { x <- stats::relevel(x, ref = sx_sc_ref[i]); multi <- TRUE }
      if (anyNA(x)) stop("a compared category has no rows in the analysed sample")
    }
    fit <- stats::glm(ev ~ x, family = stats::binomial())
    r$diagnostics <- sprintf("events = %d, non-events = %d; converged = %s", sum(ev), sum(1 - ev), fit$converged)
    if (!fit$converged) { r$failure <- "the logistic fit did not converge"; return(r) }
    if (multi) {
      r$statistic_name <- "LR chi-square"; r$statistic <- fit$null.deviance - fit$deviance
      r$df1 <- fit$df.null - fit$df.residual
      r$log_p <- stats::pchisq(r$statistic, r$df1, lower.tail = FALSE, log.p = TRUE)
      r$ci_method <- "none (multi-category predictor: omnibus likelihood-ratio test)"
    } else {
      co <- summary(fit)$coefficients
      if (nrow(co) < 2) { r$failure <- "the predictor coefficient is not estimable"; return(r) }
      b <- co[2, 1]; se <- co[2, 2]
      r$statistic_name <- "z (Wald)"; r$statistic <- b / se; r$log_p <- sx_sc_tail(r$statistic, NA, alt, "z")
      r$effect_name <- "odds ratio"; r$effect <- exp(b)
      if (alt == "two.sided") { z <- stats::qnorm(1 - (1 - sx_sc_conf) / 2)
        r$ci_low <- exp(b - z * se); r$ci_high <- exp(b + z * se) }
      else { z <- stats::qnorm(sx_sc_conf)
        if (alt == "greater") r$ci_low <- exp(b - z * se) else r$ci_high <- exp(b + z * se) }
      r$ci_method <- if (alt == "two.sided") "Wald (log-odds scale, exponentiated)" else "one-sided Wald bound"
    }
  } else if (m %in% c("poisson", "nb2", "quasipoisson")) {
    r <- sx_sc_count(i, r, x, y, m, alt)
  }
  r
}
# ---- count outcomes (REQ-02): alpha.3 W1.05 conventions (analysis.glm): log link, declared IRLS control, exact
# infinite-estimate refusal for one predictor, NB2 boundary refusal, quasi-Poisson Pearson scale ----
sx_sc_count <- function(i, r, x, y, m, alt) {
  if (!is.numeric(y) || any(!is.finite(y)) || any(y < 0) || any(y != round(y))) {
    r$failure <- "counts must be finite whole numbers >= 0 (values are never rounded or shifted)"; return(r) }
  if (all(y == 0)) { r$failure <- "every count is 0: not estimable"; return(r) }
  multi <- FALSE
  if (is.factor(x)) {
    if (nlevels(x) == 2) x <- factor(x, levels = c(sx_sc_ref[i], sx_sc_comp[i]))
    else { x <- stats::relevel(x, ref = sx_sc_ref[i]); multi <- TRUE }
    if (anyNA(x)) stop("a compared category has no rows in the analysed sample")
    z0 <- tapply(y, x, function(v) all(v == 0))
    if (any(z0)) { r$failure <- paste0("not estimable: category ", paste(names(z0)[z0], collapse = ", "),
      " has only zero counts (infinite estimate: the fitted mean goes to 0)"); return(r) }
  } else {
    xp <- unique(x[y > 0]); xz <- x[y == 0]
    if (length(xp) == 1 && length(xz) && any(xz != xp) && (all(xz <= xp) || all(xz >= xp))) {
      r$failure <- "not estimable: the predictor separates the zero counts from the positive ones (infinite estimate)"
      return(r) }
  }
  ctl <- stats::glm.control(epsilon = 1e-11, maxit = 200)
  fitf <- function(f) switch(m,
    poisson = stats::glm(f, family = stats::poisson(link = "log"), control = ctl),
    quasipoisson = stats::glm(f, family = stats::quasipoisson(link = "log"), control = ctl),
    nb2 = MASS::glm.nb(f, link = log, control = stats::glm.control(maxit = 25)))
  fit <- fitf(y ~ x)
  r$diagnostics <- sprintf("events total = %.17g, zero counts = %d; converged = %s", sum(y), sum(y == 0), fit$converged)
  if (!isTRUE(fit$converged)) { r$failure <- "the count model did not converge"; return(r) }
  if (any(is.na(stats::coef(fit)))) { r$failure <- "the predictor coefficient is not estimable (aliased)"; return(r) }
  df <- stats::df.residual(fit)
  pear <- sum(stats::residuals(fit, type = "pearson")^2)
  if (m == "nb2") {
    pois <- stats::glm(y ~ x, family = stats::poisson(link = "log"), control = ctl)
    gain <- as.numeric(stats::logLik(fit)) - as.numeric(stats::logLik(pois))
    if (!is.finite(fit$SE.theta) || !(gain > 1e-6)) { r$failure <- paste0("not estimable as NB2: theta diverges (the ",
      "NB2 likelihood is at its Poisson boundary); use Poisson"); return(r) }
    r$diagnostics <- paste0(r$diagnostics, sprintf("; theta = %.6g (SE %.3g)", fit$theta, fit$SE.theta))
  }
  if (m == "quasipoisson") {
    if (df < 1 || !(pear > 1e-10 * sum(y))) { r$failure <- "the Pearson dispersion is undefined (no residual df or an exact fit)"; return(r) }
    phi <- pear / df
    r$diagnostics <- paste0(r$diagnostics, sprintf("; Pearson dispersion phi = %.6g", phi))
  } else r$diagnostics <- paste0(r$diagnostics, sprintf("; Pearson X2 / df = %.4g (descriptive)", pear / df))
  if (multi) {
    fit0 <- fitf(y ~ 1)
    q <- stats::df.residual(fit0) - df
    if (m == "quasipoisson") {
      r$statistic_name <- "F (deviance)"; r$statistic <- (stats::deviance(fit0) - stats::deviance(fit)) / q / phi
      r$df1 <- q; r$df2 <- df
      r$log_p <- stats::pf(r$statistic, q, df, lower.tail = FALSE, log.p = TRUE)
    } else {
      if (m == "nb2" && !is.finite(fit0$SE.theta)) { r$failure <- "the reduced NB2 model's theta is at its boundary"; return(r) }
      r$statistic_name <- "LR chi-square"
      r$statistic <- 2 * (as.numeric(stats::logLik(fit)) - as.numeric(stats::logLik(fit0))); r$df1 <- q
      r$log_p <- stats::pchisq(r$statistic, q, lower.tail = FALSE, log.p = TRUE)
    }
    r$ci_method <- "none (multi-category predictor: omnibus test)"
    return(r)
  }
  s <- if (m == "quasipoisson") summary(fit, dispersion = phi) else summary(fit)
  b <- s$coefficients[2, 1]; se <- s$coefficients[2, 2]
  r$effect_name <- "count ratio (exp B; no exposure)"; r$effect <- exp(b)
  if (m == "quasipoisson") {
    r$statistic_name <- "t (Wald, Pearson scale)"; r$df1 <- df; r$statistic <- b / se
    r$log_p <- sx_sc_tail(r$statistic, df, alt, "t")
    crit2 <- stats::qt(1 - (1 - sx_sc_conf) / 2, df); crit1 <- stats::qt(sx_sc_conf, df)
  } else {
    r$statistic_name <- "z (Wald)"; r$statistic <- b / se; r$log_p <- sx_sc_tail(r$statistic, NA, alt, "z")
    crit2 <- stats::qnorm(1 - (1 - sx_sc_conf) / 2); crit1 <- stats::qnorm(sx_sc_conf)
  }
  if (alt == "two.sided") { r$ci_low <- exp(b - crit2 * se); r$ci_high <- exp(b + crit2 * se) }
  else if (alt == "greater") r$ci_low <- exp(b - crit1 * se) else r$ci_high <- exp(b + crit1 * se)
  r$ci_method <- paste0(if (alt == "two.sided") "Wald" else "one-sided Wald bound", " (log scale, exponentiated)")
  r
}
# ---- survey designs (REQ-02 / REQ-04): design-based tests on per-test domains (subset() of the full design) ----
sx_sv_test <- function(i, r, x, y, keep) {
  m <- sx_sc_methods[i]; pt <- sx_sc_types[i]; alt <- sx_sc_alts[i]
  r$n <- sum(keep); r$n_missing <- nrow(sx_sc_base) - r$n
  if (r$n < 3) { r$failure <- "fewer than 3 complete rows"; return(r) }
  grp <- function(g, ref, comp) {          # group factor on the design rows: reference first, domain levels only
    lv <- levels(droplevels(g[keep]))
    if (!is.na(comp)) { if (!(comp %in% lv) || !(ref %in% lv)) stop("a compared category has no rows in the analysed sample")
      lv <- c(ref, comp) } else if (!is.na(ref) && ref %in% lv) lv <- c(ref, setdiff(lv, ref))
    factor(as.character(g), levels = lv)
  }
  resp <- y; pred <- x; ev <- NA
  if (m %in% c("svy_meandiff", "svy_rank", "svy_wald") && pt %in% c("bin_cont", "cat_cont")) { resp <- x; pred <- y }
  if (m %in% c("svy_logistic")) { resp <- as.integer(as.character(y) == sx_sc_event) }
  if (is.factor(pred)) pred <- grp(pred, sx_sc_ref[i], sx_sc_comp[i])
  if (m == "svy_chisq") { resp <- factor(as.character(y), levels = levels(droplevels(y[keep])))
    pred <- factor(as.character(x), levels = levels(droplevels(x[keep]))) }
  des <- stats::update(sx_sv_des, sx_r = resp, sx_p = pred)
  sub <- subset(des, keep)
  r$diagnostics <- sprintf("design df = %.6g; sum of weights in the domain = %.6g", survey::degf(sub),
                           sum(stats::weights(sub, "sampling")))
  if (is.factor(pred) && m != "svy_chisq") {
    tab <- table(pred[keep])
    r$diagnostics <- paste0(r$diagnostics, "; group sizes: ", paste(names(tab), as.integer(tab), sep = " = ", collapse = ", "))
    if (nlevels(pred) < 2 || any(tab < 2)) { r$failure <- "each group needs at least 2 rows in the analysed sample"; return(r) }
  }
  if (m == "svy_chisq") {
    ch <- survey::svychisq(~ sx_r + sx_p, sub, statistic = "F")
    r$statistic_name <- "F (Rao-Scott)"; r$statistic <- unname(ch$statistic)
    r$df1 <- unname(ch$parameter[1]); r$df2 <- unname(ch$parameter[2])
    r$log_p <- stats::pf(r$statistic, r$df1, r$df2, lower.tail = FALSE, log.p = TRUE)
    r$ci_method <- "none"
    return(r)
  }
  if (m == "svy_rank") {
    rt <- survey::svyranktest(sx_r ~ sx_p, sub, test = sx_sc_scores)
    if (nlevels(droplevels(pred[keep])) == 2) {
      r$statistic_name <- "t (design-based rank)"; r$statistic <- unname(rt$statistic); r$df1 <- unname(rt$parameter)
      r$log_p <- sx_sc_tail(r$statistic, r$df1, alt, "t")
      r$effect_name <- "difference in mean rank score (comparison - reference)"; r$effect <- unname(rt$estimate)
    } else {   # survey's k-group object stores Chisq in $parameter and its df in $statistic; p = pf(Chisq / df, df, ddf)
      r$statistic_name <- "F (design-based rank)"; r$df1 <- unname(rt$statistic); r$df2 <- unname(rt$ddf)
      r$statistic <- as.numeric(rt$parameter) / r$df1
      r$log_p <- stats::pf(r$statistic, r$df1, r$df2, lower.tail = FALSE, log.p = TRUE)
    }
    r$ci_method <- "none (no interval for the design-based rank test)"
    r$diagnostics <- paste0(r$diagnostics, "; ", rt$method, " (", sx_sc_scores, " scores)")
    return(r)
  }
  fam <- switch(m, svy_logistic = stats::quasibinomial(), svy_quasipoisson = stats::quasipoisson(), stats::gaussian())
  if (m == "svy_quasipoisson" && (any(resp[keep] < 0) || any(resp[keep] != round(resp[keep])))) {
    r$failure <- "counts must be whole numbers >= 0"; return(r) }
  fit <- survey::svyglm(sx_r ~ sx_p, design = sub, family = fam)
  if (any(is.na(stats::coef(fit)))) { r$failure <- "a coefficient is not estimable (aliased)"; return(r) }
  if (is.factor(pred) && nlevels(pred) > 2) {
    w <- survey::regTermTest(fit, ~ sx_p)
    r$statistic_name <- "F (design-based Wald)"; r$statistic <- as.numeric(w$Ftest); r$df1 <- unname(w$df)
    r$df2 <- unname(w$ddf)
    r$log_p <- stats::pf(r$statistic, r$df1, r$df2, lower.tail = FALSE, log.p = TRUE)
    r$ci_method <- "none (multi-category predictor: omnibus design-based Wald F)"
    return(r)
  }
  co <- summary(fit)$coefficients
  b <- co[2, 1]; se <- co[2, 2]; df <- stats::df.residual(fit)
  r$statistic_name <- "t (design-based Wald)"; r$statistic <- b / se; r$df1 <- df
  r$log_p <- sx_sc_tail(r$statistic, df, alt, "t")
  expo <- m %in% c("svy_logistic", "svy_quasipoisson")
  r$effect_name <- switch(m, svy_slope = "slope", svy_meandiff = "mean difference (comparison - reference)",
    svy_logistic = "odds ratio", svy_quasipoisson = "count ratio (exp B; no exposure)")
  r$effect <- if (expo) exp(b) else b
  tr <- if (expo) exp else identity
  if (alt == "two.sided") { cr <- stats::qt(1 - (1 - sx_sc_conf) / 2, df); r$ci_low <- tr(b - cr * se); r$ci_high <- tr(b + cr * se) }
  else { cr <- stats::qt(sx_sc_conf, df); if (alt == "greater") r$ci_low <- tr(b - cr * se) else r$ci_high <- tr(b + cr * se) }
  r$ci_method <- paste0(if (alt == "two.sided") "design-based Wald t interval" else "one-sided design-based Wald t bound",
                        " on the svyglm residual df", if (expo) " (log scale, exponentiated)" else "")
  r
}
sx_sc_one <- function(i) {
  warns <- character()
  r <- sx_sc_new(i)
  r <- tryCatch(withCallingHandlers(sx_sc_test(i, r), warning = function(w) {
      warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning") }),
    error = function(e) { r$failure <- paste0("R error: ", conditionMessage(e)); r })
  if (length(warns)) r$diagnostics <- paste(c(if (nzchar(r$diagnostics)) r$diagnostics,
                                              paste0("R warning: ", unique(warns))), collapse = "; ")
  if (!nzchar(r$failure) && is.na(r$log_p)) r$failure <- "no p-value could be computed"
  if (!is.na(r$log_p) && !is.finite(r$log_p)) {
    r$failure <- "p is exactly 0 (perfect separation / no finite statistic)"; r$log_p <- NA_real_ }
  if (nzchar(r$failure)) { r$log_p <- NA_real_ }
  r$p <- exp(r$log_p)
  for (k in c("effect", "ci_low", "ci_high", "statistic", "df1", "df2")) r[[k]] <- sx_sc_num(r[[k]])
  as.data.frame(r, stringsAsFactors = FALSE)
}
"""


def _survey_lines(ds: Dataset, spec: ScreeningSpec) -> list[str]:
    """The full design on every row with complete design information (analysis.survey conventions); each test then
    analyses its domain with subset() of this design, so domain standard errors keep the design's PSUs and strata."""
    from .survey import SurveyDesign

    d = SurveyDesign.from_dict(spec.survey or {})
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    L = [f"options(survey.lonely.psu = {r_str(d.lonely_psu)})  # explicit policy for strata with a single PSU",
         f"sx_sv_dv <- {r_vec([a(n) for n in d.variables()])}",
         "sx_sc_base <- dat[stats::complete.cases(dat[, sx_sv_dv, drop = FALSE]), , drop = FALSE]  # rows with design information"]
    if d.weight:
        L.append(f"if (any(sx_sc_base${a(d.weight)} < 0)) stop(\"Negative sampling weights.\")")
    if d.replicate_weights:
        L.append(f"sx_sv_des <- survey::svrepdesign(data = sx_sc_base, repweights = sx_sc_base[, "
                 f"{r_vec([a(r) for r in d.replicate_weights])}], weights = "
                 f"{('~' + a(d.weight)) if d.weight else 'NULL'}, type = {r_str(d.replicate_type)}, combined.weights = TRUE)")
    else:
        L.append(f"sx_sv_des <- survey::svydesign(ids = ~{a(d.psu) if d.psu else '1'}, strata = "
                 f"{('~' + a(d.strata)) if d.strata else 'NULL'}, weights = {('~' + a(d.weight)) if d.weight else 'NULL'}, "
                 f"fpc = {('~' + a(d.fpc)) if d.fpc else 'NULL'}, nest = {'TRUE' if d.nest else 'FALSE'}, data = sx_sc_base)")
    return L


def build(ds: Dataset, spec: ScreeningSpec, tests: list[PlannedTest]) -> str:
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    ev = [t for t in tests if t.evaluated]
    if not ev:
        raise ScreeningError("No test can be evaluated: every predictor was refused (see the reasons).")
    lab = lambda var, code: (None if code is None else factor_label(ds, var, code))  # noqa: E731

    def group_var(t: PlannedTest) -> str:
        return spec.outcome if t.pair_type == "bin_cont" else t.predictor

    survey = spec.design == "survey"
    L = [SCREENING_R,
         f"sx_sc_y <- {r_str(a(spec.outcome))}",
         f"sx_sc_preds <- {r_vec([a(t.predictor) for t in ev])}",
         f"sx_sc_keys <- {r_vec([t.key for t in ev])}",
         f"sx_sc_methods <- {r_vec([t.method for t in ev])}",
         f"sx_sc_types <- {r_vec([t.pair_type for t in ev])}",
         f"sx_sc_alts <- {r_vec([t.alternative for t in ev])}",
         f"sx_sc_ref <- c({', '.join(r_str(lab(group_var(t), t.reference)) if t.reference is not None else 'NA_character_' for t in ev)})",
         f"sx_sc_comp <- c({', '.join(r_str(lab(group_var(t), t.comparison)) if t.comparison is not None else 'NA_character_' for t in ev)})",
         f"sx_sc_event <- {r_str(lab(spec.outcome, spec.event)) if spec.event is not None else 'NA_character_'}",
         f"sx_sc_conf <- {r_num(spec.conf)}",
         f"sx_sc_common <- {'TRUE' if spec.sample_policy == 'common' else 'FALSE'}",
         f"sx_sc_survey <- {'TRUE' if survey else 'FALSE'}",
         f"sx_sc_scores <- {r_str(spec.rank_scores)}"]
    L += _survey_lines(ds, spec) if survey else ["sx_sc_base <- dat"]
    L += ["sx_sc_cc <- stats::complete.cases(sx_sc_base[, c(sx_sc_y, sx_sc_preds), drop = FALSE])  # common sample",
          "sx_sc_out <- do.call(rbind, lapply(seq_along(sx_sc_preds), sx_sc_one))",
          "sx_result <- list(tables = list(sx_table(\"Screening tests (raw)\", sx_sc_out)), n_rows = nrow(dat),",
          "  n_base = nrow(sx_sc_base), n_common = sum(sx_sc_cc))"]
    return "\n".join(L) + "\n"


def packages(spec: ScreeningSpec, tests: list[PlannedTest]) -> list[str]:
    used = {t.method for t in tests if t.evaluated}
    return ["stats"] + (["MASS"] if "nb2" in used else []) + (["survey"] if spec.design == "survey" else [])


# ---- run and post-processing ---------------------------------------------------------------------------------------

def _f(v: Any) -> float | None:
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if math.isfinite(f) else None


def _row_dicts(raw: dict[str, Any]) -> list[dict[str, Any]]:
    from .framework import _as_list

    tabs = _as_list(raw.get("tables"))
    t = tabs[0]
    cols = [str(c) for c in _as_list(t.get("columns"))]
    data = {c: _as_list((t.get("data") or {}).get(c)) for c in cols}
    n = max((len(v) for v in data.values()), default=0)
    return [{c: (data[c][i] if i < len(data[c]) else None) for c in cols} for i in range(n)]


# ---- EXT-A4-06: method-specific completeness of a result row -----------------------------------------------------
# method -> {statistic name: (distribution, needs df1, needs df2)}; the p-value must follow from the statistic
_STAT_RULES: dict[str, dict[str, tuple[str, bool, bool]]] = {
    "pearson": {"t": ("t", True, False)}, "spearman": {"t (asymptotic)": ("t", True, False)},
    "kendall": {"z": ("z", False, False)}, "welch": {"t": ("t", True, False)}, "student": {"t": ("t", True, False)},
    "mann_whitney": {"z": ("z", False, False)}, "anova": {"F": ("F", True, True)},
    "anova_welch": {"F": ("F", True, True)}, "kruskal": {"chi-square (H)": ("chisq", True, False)},
    "chisq": {"chi-square": ("chisq", True, False)}, "fisher": {"none (exact)": ("", False, False)},
    "logistic": {"z (Wald)": ("z", False, False), "LR chi-square": ("chisq", True, False)},
    "poisson": {"z (Wald)": ("z", False, False), "LR chi-square": ("chisq", True, False)},
    "nb2": {"z (Wald)": ("z", False, False), "LR chi-square": ("chisq", True, False)},
    "quasipoisson": {"t (Wald, Pearson scale)": ("t", True, False), "F (deviance)": ("F", True, True)},
    "svy_slope": {"t (design-based Wald)": ("t", True, False)},
    "svy_meandiff": {"t (design-based Wald)": ("t", True, False)},
    "svy_wald": {"F (design-based Wald)": ("F", True, True), "t (design-based Wald)": ("t", True, False)},
    "svy_logistic": {"t (design-based Wald)": ("t", True, False), "F (design-based Wald)": ("F", True, True)},
    "svy_quasipoisson": {"t (design-based Wald)": ("t", True, False), "F (design-based Wald)": ("F", True, True)},
    "svy_chisq": {"F (Rao-Scott)": ("F", True, True)},
    "svy_rank": {"t (design-based rank)": ("t", True, False), "F (design-based rank)": ("F", True, True)},
}
_EFFECT_RANGE = {"pearson": (-1.0, 1.0), "spearman": (-1.0, 1.0), "kendall": (-1.0, 1.0), "mann_whitney": (0.0, 1.0),
                 "chisq": (0.0, 1.0), "fisher": (0.0, 1.0), "anova": (0.0, 1.0), "anova_welch": (0.0, 1.0)}
_RATIO_EFFECTS = {"odds ratio", "count ratio (exp B; no exposure)"}


def _tail_log_p(dist: str, stat: float, df1: float | None, df2: float | None, alt: str) -> float | None:
    """Independent (SciPy) natural-log p from the statistic; None when SciPy cannot represent it (the R value, computed
    on the log scale, is then kept unverified by this check)."""
    from scipy import stats as st

    with np.errstate(all="ignore"):
        if dist in ("t", "z"):
            d = st.t(df1) if dist == "t" else st.norm()
            if alt == "two.sided":
                v = math.log(2) + float(d.logsf(abs(stat)))
            elif alt == "greater":
                v = float(d.logsf(stat))
            else:
                v = float(d.logcdf(stat))
            v = min(0.0, v)
        elif dist == "F":
            v = float(st.f(df1, df2).logsf(stat))
        elif dist == "chisq":
            v = float(st.chi2(df1).logsf(stat))
        else:
            return None
    return v if math.isfinite(v) and v > -700 else None


def row_problem(t: PlannedTest, r: dict[str, Any], n_base: float | None = None) -> str:
    """'' when the R row is a complete, valid result of the planned test; else what is missing or inconsistent."""
    if r.get("method") != t.method:
        return f"method {r.get('method')!r} instead of {t.method!r}"
    if (r.get("alternative") or "two.sided") != t.alternative:
        return f"alternative {r.get('alternative')!r} instead of {t.alternative!r}"
    n, nm, nb = _f(r.get("n")), _f(r.get("n_missing")), _f(r.get("n_base"))
    if n is None or n != int(n) or n < 3 or nm is None or nm != int(nm) or nm < 0:
        return "n / n_missing missing or not whole numbers (n >= 3 required)"
    if nb is not None and n + nm != nb or n_base is not None and nb is not None and nb != n_base:
        return f"n ({n:g}) + n_missing ({nm:g}) does not equal the rows analysed ({nb if nb is not None else n_base})"
    rules = _STAT_RULES.get(t.method, {})
    name = r.get("statistic_name") or ""
    if name not in rules:
        return f"statistic {name!r} is not a {t.method} statistic"
    dist, need1, need2 = rules[name]
    stat, df1, df2 = _f(r.get("statistic")), _f(r.get("df1")), _f(r.get("df2"))
    if dist and stat is None:
        return "the test statistic is missing"
    if need1 and (df1 is None or df1 <= 0) or need2 and (df2 is None or df2 <= 0):
        return "a degrees-of-freedom value is missing"
    if dist in ("F", "chisq") and stat is not None and stat < 0:
        return "a negative F / chi-square statistic"
    lp = _f(r.get("log_p"))
    if lp is None or lp > 0:
        return "the log p-value is missing or above 0"
    p = r.get("p")
    if p is not None and _f(p) is not None and abs(float(p) - math.exp(lp)) > 1e-12 * max(1.0, math.exp(lp)):
        return "p does not equal exp(log p)"
    eff, en = _f(r.get("effect")), r.get("effect_name") or ""
    rng = _EFFECT_RANGE.get(t.method)
    if rng and eff is not None and not (rng[0] - 1e-12 <= eff <= rng[1] + 1e-12):
        return f"effect {eff:g} outside [{rng[0]:g}, {rng[1]:g}]"
    if en in _RATIO_EFFECTS and (eff is None or eff <= 0):
        return "a ratio effect is missing or not positive"
    lo, hi = _f(r.get("ci_low")), _f(r.get("ci_high"))
    if lo is not None and hi is not None and lo > hi:
        return "the interval bounds are reversed"
    if dist:
        ref = _tail_log_p(dist, stat, df1, df2, t.alternative)
        if ref is not None and abs(ref - lp) > 1e-7 * max(1.0, abs(ref)):
            return f"log p ({lp:.10g}) does not follow from the {name} statistic ({ref:.10g})"
    return ""


def finalize(ds: Dataset, spec: ScreeningSpec, tests: list[PlannedTest], rows: list[dict[str, Any]],
             n_rows: int | None = None, n_common: int | None = None, n_base: int | None = None,
             provenance: dict[str, Any] | None = None) -> dict[str, Any]:
    """The screening record: per-hypothesis rows (in the user's order) with raw / adjusted p and log p, the family
    (id, members, m, policy, assumptions), counts and exclusions. Adjustment in log space (multiplicity).

    EXT-A4-06: raises ScreeningError (nothing is adjusted) when R returned a duplicated or unknown result row; a row
    whose method-specific result is incomplete or inconsistent is a failed test."""
    planned_keys = {t.key for t in tests if t.evaluated}
    seen: dict[str, dict[str, Any]] = {}
    for r in rows:
        k = r.get("key")
        if k in seen:
            raise ScreeningError(f"duplicate result rows for hypothesis {k}: the run is rejected and nothing is adjusted")
        if k not in planned_keys:
            raise ScreeningError(f"a result row for an unplanned hypothesis ({k}): the run is rejected")
        seen[k] = r
    by_key = seen
    hyp: list[dict[str, Any]] = []
    for t in tests:
        base = {"key": t.key, "hypothesis_id": t.hypothesis_id, "identity": dict(t.identity),
                "predictor": t.predictor, "predictor_label": ds.var(t.predictor).display_name,
                "pair_type": t.pair_type, "method": t.method, "method_label": METHODS.get(t.method, ""),
                "production_key": METHOD_KEYS.get(t.method, ""), "estimand": t.estimand, "reason": t.reason,
                "reference": t.reference, "comparison": t.comparison, "event": t.event, "design": t.design}
        if not t.evaluated:
            hyp.append({**base, "status": "refused", "failure": t.refusal, "alternative": t.alternative})
            continue
        r = by_key.get(t.key) or {"failure": "no result returned by R"}
        lp = _f(r.get("log_p"))
        failure = str(r.get("failure") or "")
        if not failure and t.key in by_key:
            prob = row_problem(t, r, n_base)
            if prob:
                failure = f"incomplete or inconsistent result: {prob}"
        status = "valid" if lp is not None and not failure else "failed"
        hyp.append({**base, "status": status, "failure": failure if status == "failed" else "",
                    "alternative": t.alternative,
                    "n": _f(r.get("n")), "n_missing": _f(r.get("n_missing")),
                    "effect_name": r.get("effect_name") or "", "effect": _f(r.get("effect")),
                    "ci_low": _f(r.get("ci_low")), "ci_high": _f(r.get("ci_high")), "ci_method": r.get("ci_method") or "",
                    "conf": spec.conf if (_f(r.get("ci_low")) is not None or _f(r.get("ci_high")) is not None) else None,
                    "statistic_name": r.get("statistic_name") or "", "statistic": _f(r.get("statistic")),
                    "df1": _f(r.get("df1")), "df2": _f(r.get("df2")),
                    "log_p": lp if status == "valid" else None,
                    "p": math.exp(lp) if status == "valid" else None,
                    "diagnostics": r.get("diagnostics") or ""})
    planned = len(hyp)
    evaluated = sum(h["status"] != "refused" for h in hyp)
    valid = [h for h in hyp if h["status"] == "valid"]
    m = len(valid) if spec.denominator == "valid" else planned
    lps = [h["log_p"] for h in valid]
    adj = M.adjust_log(lps, spec.adjust, m=m, keys=[h["key"] for h in valid]) if valid else []
    for h, a_ in zip(valid, adj):
        h["log_p_adj"] = float(a_)
        h["p_adj"] = math.exp(float(a_))
        h["log10_p"] = h["log_p"] / math.log(10)
        h["log10_p_adj"] = float(a_) / math.log(10)
    for h in hyp:
        if h["status"] != "valid":
            h.update({"log_p_adj": None, "p_adj": None, "log10_p": None, "log10_p_adj": None})
    fam_name = spec.family_name or f"Screening of {ds.var(spec.outcome).display_name}"
    complete = len(valid) == planned
    family = {"id": family_id(spec, tests), "identity_version": IDENTITY_VERSION, "name": fam_name,
              "objective": spec.objective,
              "definition": "all planned one-predictor tests of this outcome in this run, defined before the run "
                            "(outcome / objective / method grouping, never by significance); each member is one exact "
                            "hypothesis (event, reference, direction and design included)",
              "members": [h["key"] for h in hyp], "member_ids": [h["hypothesis_id"] for h in hyp],
              "design": design_identity(spec), "adjustment": spec.adjust,
              "adjustment_label": M.METHODS[spec.adjust], "assumption": M.ASSUMPTIONS[spec.adjust],
              "denominator_policy": spec.denominator, "denominator_text": DENOMINATOR_POLICIES[spec.denominator],
              "m": m, "m_planned": planned, "m_valid": len(valid), "complete": complete,
              "incomplete_policy": INCOMPLETE_POLICY,
              "scope": "adjusted p-values are valid only within this family; they do not carry over to other "
                       "families or to models fitted later",
              "computed": "natural-log scale (exact below the double range), ties ordered by hypothesis key"}
    counts = {"planned": planned, "evaluated": evaluated, "valid": len(valid),
              "failed": evaluated - len(valid), "refused": planned - evaluated}
    exclusions = [{"key": h["key"], "predictor": h["predictor"], "status": h["status"], "reason": h["failure"]}
                  for h in hyp if h["status"] != "valid"]
    prov = provenance or {}
    run_body = {"v": IDENTITY_VERSION, "family_id": family["id"], "spec": spec.to_dict(),
                "view_id": prov.get("view_id"), "identity_schema": prov.get("identity_schema"),
                "script_sha256": prov.get("script_sha256")}
    run_ident = {"id": "srun-" + _digest(run_body)[:20], "view_id": prov.get("view_id"),
                 "identity_schema": prov.get("identity_schema"), "script_sha256": prov.get("script_sha256"),
                 "bound": bool(prov.get("view_id") and prov.get("script_sha256"))}
    return {"schema": SCREENING_SCHEMA, "outcome": spec.outcome, "spec": spec.to_dict(), "hypotheses": hyp,
            "family": family, "counts": counts, "exclusions": exclusions, "run": run_ident,
            "sample": {"policy": spec.sample_policy, "text": SAMPLE_POLICIES[spec.sample_policy],
                       "n_rows": n_rows, "n_common": n_common, "n_design": n_base if spec.design == "survey" else None},
            "caution": CAUTION}


def validate_record(rec: Any) -> list[str]:
    """EXT-A4-06: problems of a STORED screening record ([] = consistent). Checks the schema, duplicated / missing
    hypotheses, family membership and size, the counts, every valid row's p / log p, and recomputes the adjustment.
    For sx-screening/2 the hypothesis ids and the family id are recomputed from the stored identities. An
    sx-screening/1 record (alpha.4) is accepted as LEGACY: its family id does not include event, reference, sidedness or
    design (see `legacy_note`)."""
    out: list[str] = []
    if not isinstance(rec, dict):
        return ["not a screening record"]
    schema = rec.get("schema")
    if schema not in (SCREENING_SCHEMA, *LEGACY_SCHEMAS):
        return [f"unknown screening schema {schema!r}"]
    hyp, fam, counts = rec.get("hypotheses"), rec.get("family"), rec.get("counts")
    if not isinstance(hyp, list) or not hyp or not isinstance(fam, dict) or not isinstance(counts, dict):
        return ["incomplete record (hypotheses, family or counts missing)"]
    if any(not isinstance(h, dict) for h in hyp):
        return ["a hypothesis entry is not an object"]
    keys = [h.get("key") for h in hyp]
    if len(set(keys)) != len(keys) or None in keys:
        out.append("duplicate or missing hypothesis keys")
    if fam.get("members") != keys:
        out.append("the family members differ from the hypotheses")
    statuses = [h.get("status") for h in hyp]
    if any(x not in ("valid", "failed", "refused") for x in statuses):
        out.append("a hypothesis has no valid status")
    valid = [h for h in hyp if h.get("status") == "valid"]
    want = {"planned": len(hyp), "evaluated": sum(x != "refused" for x in statuses), "valid": len(valid),
            "failed": sum(x == "failed" for x in statuses), "refused": sum(x == "refused" for x in statuses)}
    if {k: counts.get(k) for k in want} != want:
        out.append("the counts do not match the hypotheses")
    spec = rec.get("spec") or {}
    m = fam.get("m")
    m_want = len(valid) if fam.get("denominator_policy", spec.get("denominator")) == "valid" else len(hyp)
    if m != m_want:
        out.append(f"family size m = {m} does not follow from the denominator policy ({m_want})")
    lps = []
    for h in valid:
        lp = _f(h.get("log_p"))
        if lp is None or lp > 0 or _f(h.get("p")) is None or abs(h["p"] - math.exp(lp)) > 1e-12 * max(1, math.exp(lp)):
            out.append(f"{h.get('key')}: incomplete p / log p")
            return out
        lps.append(lp)
    for h in hyp:
        if h.get("status") != "valid" and (h.get("p_adj") is not None or h.get("log_p_adj") is not None):
            out.append(f"{h.get('key')}: an excluded hypothesis carries an adjusted p-value")
    adj_method = fam.get("adjustment")
    if adj_method not in M.METHODS:
        out.append("unknown adjustment method")
    elif lps and isinstance(m, int) and m >= len(lps):
        want_adj = M.adjust_log(lps, adj_method, m=m, keys=[h["key"] for h in valid])
        for h, w in zip(valid, want_adj):
            got = _f(h.get("log_p_adj"))
            if got is None or abs(got - float(w)) > 1e-9 * max(1.0, abs(float(w))):
                out.append(f"{h.get('key')}: the adjusted p-value does not follow from the family")
                break
    if schema == SCREENING_SCHEMA:
        ids = [h.get("hypothesis_id") for h in hyp]
        if len(set(ids)) != len(ids) or None in ids:
            out.append("duplicate or missing hypothesis ids")
        for h in hyp:
            if h.get("hypothesis_id") != "h2-" + _digest(h.get("identity"))[:20]:
                out.append(f"{h.get('key')}: the hypothesis id does not match its identity")
                break
        if fam.get("member_ids") != ids:
            out.append("the family member ids differ from the hypotheses")
        try:
            s2 = ScreeningSpec.from_dict(spec)
            body = {"v": IDENTITY_VERSION, "outcome": s2.outcome, "hypotheses": ids, "adjust": s2.adjust,
                    "denominator": s2.denominator, "sample": s2.sample_policy, "alternative": s2.alternative,
                    **design_identity(s2)}
            if fam.get("id") != "fam-v2-" + _digest(body)[:20] or adj_method != s2.adjust:
                out.append("the family id does not match its hypotheses and settings")
        except (TypeError, ValueError):
            out.append("the stored specification is unreadable")
    return out


def legacy_note(rec: dict[str, Any]) -> str:
    if rec.get("schema") in LEGACY_SCHEMAS:
        return ("Recorded by StatExplore 1.4.0-alpha.4 (sx-screening/1): its family id is built from the readable "
                "hypothesis keys only, so the event category, reference category, sidedness and design are not part of "
                "the stored identity (EXT-A4-05). The results stay viewable as history.")
    return ""


def display_table(rec: dict[str, Any]) -> Table:
    cols = ["predictor", "method", "status", "n", "n_missing", "effect_name", "effect", "ci_low", "ci_high",
            "statistic_name", "statistic", "df1", "df2", "p", "log10_p", "p_adj", "log10_p_adj", "alternative",
            "diagnostics", "failure_reason", "hypothesis_key", "hypothesis_id"]
    rows = [[h["predictor_label"], h["method"], h["status"], h.get("n"), h.get("n_missing"), h.get("effect_name", ""),
             h.get("effect"), h.get("ci_low"), h.get("ci_high"), h.get("statistic_name", ""), h.get("statistic"),
             h.get("df1"), h.get("df2"), h.get("p"), h.get("log10_p"), h.get("p_adj"), h.get("log10_p_adj"),
             h.get("alternative", ""), h.get("diagnostics", ""), h.get("failure", ""), h["key"],
             h.get("hypothesis_id", "")]
            for h in rec["hypotheses"]]
    f = rec["family"]
    inc = "" if f.get("complete", True) else (f" INCOMPLETE family: {f.get('m_valid')} of {f.get('m_planned')} planned "
                                              "hypotheses have a valid result.")
    return Table("Screening tests", cols, rows, notes=(
        f"Family {f['name']} ({f['id']}): {f['adjustment_label']}, m = {f['m']} ({f['denominator_text']}).{inc} "
        f"Adjusted p-values computed on the log scale. {CAUTION}"))


def family_table(rec: dict[str, Any]) -> Table:
    f, c = rec["family"], rec["counts"]
    design = f.get("design") or {"design": "independent"}
    rows = [
        ["family", f"{f['name']} ({f['id']})"], ["definition", f["definition"]], ["objective", f["objective"]],
        ["design", DESIGNS.get(design.get("design"), design.get("design"))],
        ["adjustment", f["adjustment_label"]], ["assumption", f["assumption"]],
        ["denominator policy", f["denominator_text"]], ["m", f["m"]],
        ["complete family", "yes" if f.get("complete", True) else
         f"no ({f.get('m_valid')} of {f.get('m_planned')} planned hypotheses valid)"],
        ["failed / refused tests", f.get("incomplete_policy", INCOMPLETE_POLICY)], ["scope", f["scope"]],
        ["planned", c["planned"]], ["evaluated", c["evaluated"]], ["valid", c["valid"]], ["failed", c["failed"]],
        ["refused", c["refused"]], ["sample policy", rec["sample"]["text"]],
        ["rows in the analysed data", rec["sample"]["n_rows"]]]
    if rec["sample"].get("n_design") is not None:
        rows.append(["rows with complete design information", rec["sample"]["n_design"]])
    rows += [["rows in the common sample", rec["sample"]["n_common"]],
             ["run identity", (rec.get("run") or {}).get("id", "")],
             ["excluded hypotheses", "; ".join(f"{e['predictor']} ({e['status']}: {e['reason']})"
                                               for e in rec["exclusions"]) or "none"]]
    return Table("Family and multiplicity", ["item", "value"], rows)


def run(session: RSession, ds: Dataset, spec: ScreeningSpec) -> tuple[AnalysisResult, dict[str, bytes]]:
    tests = plan(ds, spec)
    warns = _survey_design(ds, spec) if spec.design == "survey" else []
    body = build(ds, spec, tests)
    title = f"Statistical screening: {ds.var(spec.outcome).display_name} ({len(tests)} predictors)" + (
        " - survey design" if spec.design == "survey" else "")
    result, raw = session.run(ds, kind="screening", title=title, body=body, packages=packages(spec, tests),
                              inputs={"screening": spec.to_dict(), "variables": {"outcome": [spec.outcome],
                                                                                 "predictors": list(spec.predictors)},
                                      "filters": [f.describe() for f in ds.filters]})
    result.missing_data = SAMPLE_POLICIES[spec.sample_policy] + "." + (
        " Survey design: rows without complete design information are excluded; each test analyses its domain with "
        "subset() of the full design." if spec.design == "survey" else "")
    for w in warns:
        result.messages.append(f"Survey design check: {w}")
    if raw is None:
        return result, {}
    try:
        rec = finalize(ds, spec, tests, _row_dicts(raw), n_rows=raw.get("n_rows"), n_common=raw.get("n_common"),
                       n_base=raw.get("n_base"), provenance=result.values.get("analysis_provenance"))
    except ScreeningError as e:
        result.status = Status.FAILED
        result.messages.append(f"Screening rejected: {e}")
        return result, {}
    result.values["screening"] = rec
    result.tables = [display_table(rec), family_table(rec)]
    result.n_used = int(raw.get("n_common")) if spec.sample_policy == "common" else None
    result.messages.insert(0, CAUTION)
    c = rec["counts"]
    if c["failed"] or c["refused"] or warns:
        if c["failed"] or c["refused"]:
            result.messages.append(f"{c['failed']} test(s) failed and {c['refused']} were refused; they are excluded "
                                   "from the adjustment and listed with their reasons (family m = "
                                   f"{rec['family']['m']}, {rec['family']['denominator_policy']} denominator).")
        if result.status is Status.OK:
            result.status = Status.WARNING
    return result, {}


def transfer_payload(result: AnalysisResult, predictors: list[str]) -> dict[str, Any]:
    """The candidate list handed to Automated Model Discovery: the user's explicit choice plus provenance. Nothing is
    fitted and nothing is chosen for the user. The stored record is re-validated first (EXT-A4-06)."""
    rec = result.values.get("screening") or {}
    problems = validate_record(rec)
    if problems:
        raise ScreeningError("This screening record is not consistent and cannot be transferred: " + "; ".join(problems))
    known = {h["predictor"]: h for h in rec.get("hypotheses", [])}
    bad = [p for p in predictors if p not in known]
    if bad:
        raise ScreeningError(f"not part of this screening run: {', '.join(bad)}")
    if not predictors:
        raise ScreeningError("Choose at least one predictor to transfer.")
    return {"kind": "screening_candidates", "outcome": rec.get("outcome"), "candidates": list(predictors),
            "provenance": {"screening_result_id": result.id, "family_id": rec["family"]["id"],
                           "family_name": rec["family"]["name"], "adjustment": rec["family"]["adjustment"],
                           "sample_policy": rec["sample"]["policy"], "schema": rec.get("schema"),
                           "run_id": (rec.get("run") or {}).get("id"), "legacy_identity": legacy_note(rec),
                           "design": (rec["family"].get("design") or {"design": "independent"}).get("design"),
                           "hypotheses": [{k: known[p].get(k) for k in ("key", "hypothesis_id", "method", "status",
                                                                        "p", "log10_p", "p_adj", "log10_p_adj")}
                                          for p in predictors],
                           "chosen_by": "user (explicit selection)",
                           "note": "Candidate list from an unadjusted screening run; not a fitted model. Confounders "
                                   "and required covariates are chosen on subject grounds in Discovery."}}
