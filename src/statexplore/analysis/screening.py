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
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from typing import Any

from ..core.dataset import Dataset
from ..core.schema import AnalysisResult, Status, Table
from ..core.variables import Measure, Role, Storage
from ..rbridge.codegen import alias, factor_label, r_num, r_str, r_vec
from . import multiplicity as M
from .session import RSession

SCREENING_SCHEMA = "sx-screening/1"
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
}
# screening method -> the production analysis (capability registry key) whose test it is
METHOD_KEYS: dict[str, str] = {
    "pearson": "cor_pair", "spearman": "cor_pair", "kendall": "cor_pair", "welch": "t_welch",
    "student": "t_independent", "mann_whitney": "mann_whitney", "anova_welch": "anova_welch", "anova": "anova_oneway",
    "kruskal": "kruskal_wallis", "chisq": "assoc_table", "fisher": "assoc_table", "logistic": "logistic",
}
PAIR_TYPES: dict[str, tuple[str, tuple[str, ...]]] = {
    # pair type: (description, compatible methods - the first is the suggestion)
    "cont_cont": ("continuous outcome, continuous predictor", ("pearson", "spearman", "kendall")),
    "cont_bin": ("continuous outcome, two-group predictor", ("welch", "student", "mann_whitney")),
    "cont_cat": ("continuous outcome, predictor with 3+ groups", ("anova_welch", "anova", "kruskal")),
    "bin_cont": ("binary outcome, continuous predictor", ("logistic", "welch", "mann_whitney")),
    "bin_cat": ("binary outcome, categorical predictor", ("chisq", "fisher", "logistic")),
    "cat_cont": ("outcome with 3+ categories, continuous predictor", ("anova_welch", "anova", "kruskal")),
    "cat_cat": ("outcome with 3+ categories, categorical predictor", ("chisq", "fisher")),
}
DIRECTIONAL = {"pearson", "spearman", "kendall", "welch", "student", "mann_whitney", "logistic"}
SAMPLE_POLICIES = {
    "per_test": "Available complete cases per test (outcome and that predictor); n differs between tests",
    "common": "Common sample: rows complete on the outcome and EVERY evaluated predictor; one n for all tests",
}
DENOMINATOR_POLICIES = {
    "valid": "m = number of tests with a valid p-value (failed / refused tests excluded and disclosed)",
    "planned": "m = number of planned hypotheses (conservative: failed / refused tests still count in m, "
               "their p-values are never set to 1)",
}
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
    design: str = "independent"                             # "paired" / "repeated" are refused

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ScreeningSpec":
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class PlannedTest:
    predictor: str
    key: str                     # stable hypothesis key
    pair_type: str = ""
    method: str = ""
    allowed: tuple[str, ...] = ()
    reason: str = ""             # why this method / pair type
    refusal: str = ""            # non-empty: not evaluated
    reference: Any = None        # code of the reference category (directional group comparisons, logistic)
    comparison: Any = None       # code of the comparison category
    alternative: str = "two.sided"
    estimand: str = ""

    @property
    def evaluated(self) -> bool:
        return not self.refusal


# ---- classification and planning (pure Python) ------------------------------------------------------------------

def hypothesis_key(outcome: str, predictor: str, method: str) -> str:
    return f"screen:{outcome}~{predictor}:{method or 'refused'}"


def _observed_levels(ds: Dataset, name: str) -> list[Any]:
    col = ds.analysis_frame([name])[name].dropna()
    seen = set(col.unique().tolist())
    return [c for c in ds.levels(name) if c in seen]


def classify(ds: Dataset, name: str) -> tuple[str, str]:
    """('continuous' | 'binary' | 'categorical', '') or ('', refusal reason)."""
    v = ds.var(name)
    if v.storage is Storage.DATETIME:
        return "", "date/time variable: screening has no test for it (derive a numeric time first)"
    if v.role is Role.ID:
        return "", "identifier (ID role): not a predictor or outcome"
    if v.role is Role.EXCLUDED:
        return "", "excluded variable (role)"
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
    y = {"continuous": "cont", "binary": "bin", "categorical": "cat"}[yk]
    x = {"continuous": "cont", "binary": "bin", "categorical": "cat"}[xk]
    if y == "cont":
        return {"cont": "cont_cont", "bin": "cont_bin", "cat": "cont_cat"}[x]
    if y == "bin":
        return "bin_cont" if x == "cont" else "bin_cat"
    return "cat_cont" if x == "cont" else "cat_cat"


def compatible_methods(pair_type: str) -> tuple[str, ...]:
    """The registry-eligible methods for a pair type (fail closed: a method whose production analysis lost the
    'screening' operation is not offered)."""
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


def plan(ds: Dataset, spec: ScreeningSpec) -> list[PlannedTest]:
    """One PlannedTest per predictor, in the user's order. Raises ScreeningError for a run that cannot be planned
    at all (unknown variables, paired / repeated designs, invalid options)."""
    if spec.design != "independent":
        raise ScreeningError(f"{spec.design} designs are not available in screening: every test assumes independent "
                             "rows. Use the Analysis Builder (paired tests) or Mixed & Longitudinal Models.")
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
    rep = repeated_rows(ds)
    if rep:
        raise ScreeningError(rep)
    yk, yref = classify(ds, spec.outcome)
    if yref:
        raise ScreeningError(f"Outcome {ds.var(spec.outcome).display_name}: {yref}.")
    for pt, m in spec.methods.items():
        if pt not in PAIR_TYPES or m not in PAIR_TYPES[pt][1]:
            raise ScreeningError(f"{m!r} is not a compatible method for {pt!r}.")
    y_levels = _observed_levels(ds, spec.outcome) if yk != "continuous" else []
    if yk == "binary" and spec.event is not None and spec.event not in y_levels:
        raise ScreeningError("The event category is not an observed category of the outcome.")
    out: list[PlannedTest] = []
    for n in spec.predictors:
        if n == spec.outcome:
            out.append(PlannedTest(n, hypothesis_key(spec.outcome, n, ""), refusal="the outcome itself"))
            continue
        xk, xref = classify(ds, n)
        if xref:
            out.append(PlannedTest(n, hypothesis_key(spec.outcome, n, ""), refusal=xref))
            continue
        pt = _pair_type(yk, xk)
        allowed = compatible_methods(pt)
        if not allowed:
            out.append(PlannedTest(n, hypothesis_key(spec.outcome, n, ""), pair_type=pt,
                                   refusal="no method for this pair type is available in the capability registry"))
            continue
        method = spec.methods.get(pt) or allowed[0]
        if method not in allowed:
            out.append(PlannedTest(n, hypothesis_key(spec.outcome, n, method), pair_type=pt, method=method,
                                   refusal=f"{method} is not available for screening in the capability registry"))
            continue
        t = PlannedTest(n, hypothesis_key(spec.outcome, n, method), pair_type=pt, method=method, allowed=allowed,
                        reason=f"{PAIR_TYPES[pt][0]}: {'suggested' if method == allowed[0] else 'chosen'} "
                               f"{METHODS[method]}")
        t.alternative = spec.alternative if method in DIRECTIONAL and not (
            method == "logistic" and xk == "categorical") else "two.sided"
        yn, xn = ds.var(spec.outcome).display_name, ds.var(n).display_name
        lab = lambda var, c: ds.level_label(var, c)  # noqa: E731
        needs_event = pt in ("bin_cont",) or (pt == "bin_cat" and method == "logistic")
        if needs_event:
            if spec.event is None:
                t.refusal = "choose the event category of the binary outcome"
                out.append(t)
                continue
            other = [c for c in y_levels if c != spec.event][0]
        if pt == "bin_cont" and method in ("welch", "mann_whitney"):
            t.comparison, t.reference = spec.event, other
        if xk == "binary" and (pt == "cont_bin" or method == "logistic"):
            levels = _observed_levels(ds, n)
            ref = spec.references.get(n)
            if ref is None:
                v = ds.var(n)
                ref = v.reference_level if v.reference_level in levels else levels[0]
            if ref not in levels:
                t.refusal = "the reference category is not an observed category"
                out.append(t)
                continue
            t.reference, t.comparison = ref, [c for c in levels if c != ref][0]
        if xk == "categorical" and method == "logistic":
            levels = _observed_levels(ds, n)
            ref = spec.references.get(n)
            if ref is None:
                v = ds.var(n)
                ref = v.reference_level if v.reference_level in levels else levels[0]
            t.reference = ref
        # estimands (stated per test)
        if method in ("pearson", "spearman", "kendall"):
            t.estimand = {"pearson": "Pearson r", "spearman": "Spearman rho", "kendall": "Kendall tau-b"}[method] + \
                f" of {yn} and {xn}"
        elif method in ("welch", "student", "mann_whitney"):
            gv, vv = (spec.outcome, n) if pt == "bin_cont" else (n, spec.outcome)
            what = "mean" if method != "mann_whitney" else "P(value higher) + 0.5 P(tie) of"
            gn, vn = ds.var(gv).display_name, ds.var(vv).display_name
            if method == "mann_whitney":
                t.estimand = (f"P({vn} in {gn}={lab(gv, t.comparison)} > {vn} in {gn}={lab(gv, t.reference)}) "
                              "+ 0.5 P(tie)")
            else:
                t.estimand = (f"{what} {vn} in {gn}={lab(gv, t.comparison)} minus {what} {vn} in "
                              f"{gn}={lab(gv, t.reference)}")
        elif method in ("anova", "anova_welch", "kruskal"):
            gv, vv = (n, spec.outcome) if pt == "cont_cat" else (spec.outcome, n)
            t.estimand = (f"equality of {'mean' if method != 'kruskal' else 'distribution of'} "
                          f"{ds.var(vv).display_name} across the categories of {ds.var(gv).display_name} (omnibus)")
        elif method in ("chisq", "fisher"):
            t.estimand = f"independence of {yn} and {xn} (omnibus)"
        else:
            ev = lab(spec.outcome, spec.event)
            if xk == "continuous":
                t.estimand = f"odds ratio of {yn}={ev} per one-unit increase of {xn}"
            elif xk == "binary":
                t.estimand = f"odds ratio of {yn}={ev}, {xn}={lab(n, t.comparison)} vs {lab(n, t.reference)}"
            else:
                t.estimand = (f"no association of {xn} with the log-odds of {yn}={ev} (likelihood-ratio test, "
                              f"reference {lab(n, t.reference)})")
        out.append(t)
    return out


def family_id(spec: ScreeningSpec, tests: list[PlannedTest]) -> str:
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
  n = NA_real_, n_missing = NA_real_, alternative = "two.sided", effect_name = "", effect = NA_real_,
  ci_low = NA_real_, ci_high = NA_real_, ci_method = "", statistic_name = "", statistic = NA_real_,
  df1 = NA_real_, df2 = NA_real_, p = NA_real_, log_p = NA_real_, diagnostics = "", failure = "")
sx_sc_groups <- function(g, comp, ref) {
  if (!(comp %in% levels(g)) || !(ref %in% levels(g))) stop("a compared category has no rows in the analysed sample")
  list(comp = comp, ref = ref)
}
sx_sc_test <- function(i, r) {
  m <- sx_sc_methods[i]; pt <- sx_sc_types[i]; alt <- sx_sc_alts[i]; r$alternative <- alt
  x <- dat[[sx_sc_preds[i]]]; y <- dat[[sx_sc_y]]
  keep <- if (sx_sc_common) sx_sc_cc else (!is.na(x) & !is.na(y))
  x <- x[keep]; y <- y[keep]
  if (is.factor(x)) x <- droplevels(x)
  if (is.factor(y)) y <- droplevels(y)
  r$n <- length(y); r$n_missing <- nrow(dat) - length(y)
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
  }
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


def build(ds: Dataset, spec: ScreeningSpec, tests: list[PlannedTest]) -> str:
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    ev = [t for t in tests if t.evaluated]
    if not ev:
        raise ScreeningError("No test can be evaluated: every predictor was refused (see the reasons).")
    lab = lambda var, code: (None if code is None else factor_label(ds, var, code))  # noqa: E731

    def group_var(t: PlannedTest) -> str:
        return spec.outcome if t.pair_type == "bin_cont" else t.predictor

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
         "sx_sc_cc <- stats::complete.cases(dat[, c(sx_sc_y, sx_sc_preds), drop = FALSE])  # common sample",
         "sx_sc_out <- do.call(rbind, lapply(seq_along(sx_sc_preds), sx_sc_one))",
         "sx_result <- list(tables = list(sx_table(\"Screening tests (raw)\", sx_sc_out)), n_rows = nrow(dat),",
         "  n_common = sum(sx_sc_cc))"]
    return "\n".join(L) + "\n"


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


def finalize(ds: Dataset, spec: ScreeningSpec, tests: list[PlannedTest], rows: list[dict[str, Any]],
             n_rows: int | None = None, n_common: int | None = None) -> dict[str, Any]:
    """The screening record: per-hypothesis rows (in the user's order) with raw / adjusted p and log p, the family
    (id, members, m, policy, assumptions), counts and exclusions. Adjustment in log space (multiplicity)."""
    by_key = {r["key"]: r for r in rows}
    hyp: list[dict[str, Any]] = []
    for t in tests:
        base = {"key": t.key, "predictor": t.predictor, "predictor_label": ds.var(t.predictor).display_name,
                "pair_type": t.pair_type, "method": t.method, "method_label": METHODS.get(t.method, ""),
                "production_key": METHOD_KEYS.get(t.method, ""), "estimand": t.estimand, "reason": t.reason,
                "reference": t.reference, "comparison": t.comparison}
        if not t.evaluated:
            hyp.append({**base, "status": "refused", "failure": t.refusal, "alternative": t.alternative})
            continue
        r = by_key.get(t.key) or {"failure": "no result returned by R"}
        lp = _f(r.get("log_p"))
        failure = str(r.get("failure") or "")
        status = "valid" if lp is not None and not failure else "failed"
        hyp.append({**base, "status": status, "failure": failure if status == "failed" else "",
                    "alternative": r.get("alternative") or t.alternative,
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
    family = {"id": family_id(spec, tests), "name": fam_name, "objective": spec.objective,
              "definition": "all planned one-predictor tests of this outcome in this run, defined before the run "
                            "(outcome / objective / method grouping, never by significance)",
              "members": [h["key"] for h in hyp], "adjustment": spec.adjust,
              "adjustment_label": M.METHODS[spec.adjust], "assumption": M.ASSUMPTIONS[spec.adjust],
              "denominator_policy": spec.denominator, "denominator_text": DENOMINATOR_POLICIES[spec.denominator],
              "m": m, "scope": "adjusted p-values are valid only within this family; they do not carry over to other "
                               "families or to models fitted later",
              "computed": "natural-log scale (exact below the double range), ties ordered by hypothesis key"}
    counts = {"planned": planned, "evaluated": evaluated, "valid": len(valid),
              "failed": evaluated - len(valid), "refused": planned - evaluated}
    exclusions = [{"key": h["key"], "predictor": h["predictor"], "status": h["status"], "reason": h["failure"]}
                  for h in hyp if h["status"] != "valid"]
    return {"schema": SCREENING_SCHEMA, "outcome": spec.outcome, "spec": spec.to_dict(), "hypotheses": hyp,
            "family": family, "counts": counts, "exclusions": exclusions,
            "sample": {"policy": spec.sample_policy, "text": SAMPLE_POLICIES[spec.sample_policy],
                       "n_rows": n_rows, "n_common": n_common},
            "caution": CAUTION}


def display_table(rec: dict[str, Any]) -> Table:
    cols = ["predictor", "method", "status", "n", "n_missing", "effect_name", "effect", "ci_low", "ci_high",
            "statistic_name", "statistic", "df1", "df2", "p", "log10_p", "p_adj", "log10_p_adj", "alternative",
            "diagnostics", "failure_reason", "hypothesis_key"]
    rows = [[h["predictor_label"], h["method"], h["status"], h.get("n"), h.get("n_missing"), h.get("effect_name", ""),
             h.get("effect"), h.get("ci_low"), h.get("ci_high"), h.get("statistic_name", ""), h.get("statistic"),
             h.get("df1"), h.get("df2"), h.get("p"), h.get("log10_p"), h.get("p_adj"), h.get("log10_p_adj"),
             h.get("alternative", ""), h.get("diagnostics", ""), h.get("failure", ""), h["key"]]
            for h in rec["hypotheses"]]
    f = rec["family"]
    return Table("Screening tests", cols, rows, notes=(
        f"Family {f['name']} ({f['id']}): {f['adjustment_label']}, m = {f['m']} ({f['denominator_text']}). "
        f"Adjusted p-values computed on the log scale. {CAUTION}"))


def family_table(rec: dict[str, Any]) -> Table:
    f, c = rec["family"], rec["counts"]
    return Table("Family and multiplicity", ["item", "value"], [
        ["family", f"{f['name']} ({f['id']})"], ["definition", f["definition"]], ["objective", f["objective"]],
        ["adjustment", f["adjustment_label"]], ["assumption", f["assumption"]],
        ["denominator policy", f["denominator_text"]], ["m", f["m"]], ["scope", f["scope"]],
        ["planned", c["planned"]], ["evaluated", c["evaluated"]], ["valid", c["valid"]], ["failed", c["failed"]],
        ["refused", c["refused"]], ["sample policy", rec["sample"]["text"]],
        ["rows in the analysed data", rec["sample"]["n_rows"]], ["rows in the common sample", rec["sample"]["n_common"]],
        ["excluded hypotheses", "; ".join(f"{e['predictor']} ({e['status']}: {e['reason']})"
                                          for e in rec["exclusions"]) or "none"]])


def run(session: RSession, ds: Dataset, spec: ScreeningSpec) -> tuple[AnalysisResult, dict[str, bytes]]:
    tests = plan(ds, spec)
    body = build(ds, spec, tests)
    title = f"Statistical screening: {ds.var(spec.outcome).display_name} ({len(tests)} predictors)"
    result, raw = session.run(ds, kind="screening", title=title, body=body, packages=["stats"],
                              inputs={"screening": spec.to_dict(), "variables": {"outcome": [spec.outcome],
                                                                                 "predictors": list(spec.predictors)},
                                      "filters": [f.describe() for f in ds.filters]})
    result.missing_data = SAMPLE_POLICIES[spec.sample_policy] + "."
    if raw is None:
        return result, {}
    rec = finalize(ds, spec, tests, _row_dicts(raw), n_rows=raw.get("n_rows"), n_common=raw.get("n_common"))
    result.values["screening"] = rec
    result.tables = [display_table(rec), family_table(rec)]
    result.n_used = int(raw.get("n_common")) if spec.sample_policy == "common" else None
    result.messages.insert(0, CAUTION)
    c = rec["counts"]
    if c["failed"] or c["refused"]:
        result.messages.append(f"{c['failed']} test(s) failed and {c['refused']} were refused; they are excluded from "
                               "the adjustment and listed with their reasons.")
        if result.status is Status.OK:
            result.status = Status.WARNING
    return result, {}


def transfer_payload(result: AnalysisResult, predictors: list[str]) -> dict[str, Any]:
    """The candidate list handed to Automated Model Discovery: the user's explicit choice plus provenance. Nothing is
    fitted and nothing is chosen for the user."""
    rec = result.values.get("screening") or {}
    known = {h["predictor"]: h for h in rec.get("hypotheses", [])}
    bad = [p for p in predictors if p not in known]
    if bad:
        raise ScreeningError(f"not part of this screening run: {', '.join(bad)}")
    if not predictors:
        raise ScreeningError("Choose at least one predictor to transfer.")
    return {"kind": "screening_candidates", "outcome": rec.get("outcome"), "candidates": list(predictors),
            "provenance": {"screening_result_id": result.id, "family_id": rec["family"]["id"],
                           "family_name": rec["family"]["name"], "adjustment": rec["family"]["adjustment"],
                           "sample_policy": rec["sample"]["policy"],
                           "hypotheses": [{k: known[p].get(k) for k in ("key", "method", "status", "p", "log10_p",
                                                                        "p_adj", "log10_p_adj")} for p in predictors],
                           "chosen_by": "user (explicit selection)",
                           "note": "Candidate list from an unadjusted screening run; not a fitted model. Confounders "
                                   "and required covariates are chosen on subject grounds in Discovery."}}
