"""Survey-weighted analysis (v1.1 §13) with the `survey` package.

The design is always declared by the user (weights, PSUs, strata, FPC, or replicate weights);
StatExplore only *suggests* candidate columns from their labels and never invents design
variables. The design is built on every row with valid design information and analyses use
`subset()` of the design, so domain (subpopulation) standard errors are correct.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from ..core.dataset import Dataset
from ..core.schema import AnalysisResult, Status
from ..core.variables import Measure, Role, Storage
from ..rbridge.codegen import alias, r_str, r_vec
from .session import RSession

LONELY_PSU = {
    "fail": "Stop with an error (survey default) — no hidden adjustment",
    "adjust": "Centre the single PSU at the grand mean (conservative)",
    "average": "Use the average variance of the other strata",
    "certainty": "Treat single-PSU strata as certainty units (no variance contribution)",
    "remove": "Ignore single-PSU strata in the variance",
}
REP_TYPES = {"JK1": "Jackknife (JK1)", "JKn": "Stratified jackknife (JKn)", "BRR": "Balanced repeated replication",
             "Fay": "Fay's BRR", "bootstrap": "Bootstrap"}
KINDS = {
    "mean": "Weighted means (continuous variables)",
    "proportion": "Weighted proportions / frequency table (categorical)",
    "crosstab": "Survey-adjusted cross-tabulation + Rao-Scott chi-square",
    "linear": "Survey-weighted linear regression (svyglm)",
    "logistic": "Survey-weighted logistic regression (svyglm, quasibinomial)",
    "rank": "Design-based rank test of an outcome across groups (svyranktest, Lumley-Scott)",
}
# REQ-04 / C56: the design-based rank test (survey::svyranktest; Lumley & Scott 2013). Eligible configurations: a
# Taylor-linearisation design (svydesign: weights / PSU / strata / FPC, nest, lonely-PSU policy) or a replicate design of
# an accepted type (JK1, BRR, bootstrap; JKn / Fay are refused by check_design as everywhere), one outcome that is
# continuous or ordinal with a defined order (numeric codes or an explicit category order), one grouping variable with
# 2..20 observed categories, the domain = rows complete on both (subset() of the full design). Scores: Wilcoxon
# (= Kruskal-Wallis), van der Waerden, median. 2 groups: design-based t on degf(design) - 1, estimate = difference in
# mean rank score (comparison - reference); 3+ groups: F = Chisq / (k - 1) on (k - 1, degf - k + 1). Two-sided only
# (survey reports no one-sided test or CI). Refused (with the reason): nominal or text outcomes without an order, a
# continuous grouping variable, paired / repeated designs (no design-based paired rank test), calibrated / PPS designs
# (not built by StatExplore), JKn / Fay replicates, pooled waves without confirmation. Never an ordinary rank test on
# weighted rows labelled design-adjusted.
RANK_SCORES = {"wilcoxon": "Wilcoxon (Kruskal-Wallis) rank scores", "vanderWaerden": "van der Waerden normal scores",
               "median": "median scores"}
RANK_UNSUPPORTED = (
    "Not supported for the design-based rank test: nominal outcomes, text ordinal outcomes without an explicit "
    "category order, continuous grouping variables, paired or repeated-measures designs (no design-based paired rank "
    "test exists here), calibrated / PPS designs, JKn and Fay replicate weights, one-sided alternatives and intervals.")


# REQ-04 (alpha.6): stable capability identifiers of the explicit refusals of the design-based rank route (the message
# text may be reworded; the identifier is the stable key for GUI, teaching, records and the capability register)
RANK_CAPABILITIES = {
    "survey.rank.eligible": "design-based rank test (svyranktest): Taylor or JK1 / BRR / bootstrap replicate design, "
                            "continuous or ordered outcome, 2..20 independent groups, full-design domain",
    "survey.rank.scores": "unknown rank scores (Wilcoxon / Kruskal-Wallis, van der Waerden, median are eligible)",
    "survey.rank.outcome_missing": "no outcome chosen",
    "survey.rank.groups_count": "not exactly one grouping variable",
    "survey.rank.continuous_group": "continuous grouping variable (the test compares groups)",
    "survey.rank.group_levels": "fewer than 2 or more than 20 observed groups",
    "survey.rank.unordered_outcome": "nominal outcome, or text ordinal outcome without an explicit category order",
    "survey.rank.paired": "paired / repeated-measures comparison (no design-based paired rank test)",
    "survey.rank.one_sided_or_interval": "one-sided alternative or confidence interval (svyranktest reports neither)",
    "survey.design.replicate_jkn": "JKn replicate weights (replicate scales are not collected)",
    "survey.design.replicate_fay": "Fay replicate weights (Fay's rho is not collected)",
    "survey.design.calibrated_pps": "calibrated / PPS designs (not built by StatExplore)",
}


class SurveyInputError(ValueError):
    def __init__(self, msg: str, capability: str = ""):
        super().__init__(msg)
        self.capability = capability


@dataclass
class SurveyDesign:
    weight: str | None = None
    psu: str | None = None
    strata: str | None = None
    fpc: str | None = None
    nest: bool = True
    lonely_psu: str = "fail"
    replicate_weights: list[str] = field(default_factory=list)   # advanced: replicate-weight columns
    replicate_type: str = "JK1"
    pooled_waves_ack: bool = False    # user confirms the weight is valid for rows pooled across waves

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SurveyDesign":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})

    def variables(self) -> list[str]:
        return [v for v in (self.weight, self.psu, self.strata, self.fpc) if v] + list(self.replicate_weights)


# ---- design suggestions (labels only; never assumed) ---------------------------------------------

_W = re.compile(r"(sampl\w*|survey|analysis|design|person[- ]level|household|respondent|final|cross-?sectional|"
                r"longitudinal|expansion|base)\W+(\w+\W+)?weight|\bweight\b\W*\((sampl|survey)|\bwgt\b|\bwtresp\b", re.I)
_PSU = re.compile(r"\b(psu|secu|primary sampling unit|sampling error comput\w* unit|cluster)\b", re.I)
_STRATA = re.compile(r"\b(strat(a|um|ification)|sampling error stratum|vstrat)\b", re.I)


def suggest_design(ds: Dataset) -> dict[str, list[str]]:
    """Candidate design columns found from names and labels. A 'Weight' column holding body
    weight is not a sampling weight: labels must say so."""
    out: dict[str, list[str]] = {"weight": [], "psu": [], "strata": []}
    for v in ds.variables.values():
        text = f"{v.name} {v.label}"
        if v.storage is Storage.NUMERIC and _W.search(text):
            out["weight"].append(v.name)
        if _PSU.search(text):
            out["psu"].append(v.name)
        if _STRATA.search(text):
            out["strata"].append(v.name)
    return out


def explain_design(ds: Dataset, d: SurveyDesign) -> list[str]:
    """Which design features can and cannot be modelled with the declared variables (§13.1)."""
    lines = []
    if d.replicate_weights:
        lines.append(f"Replicate-weight design ({REP_TYPES.get(d.replicate_type, d.replicate_type)}, "
                     f"{len(d.replicate_weights)} replicates): variances from the replicates.")
    if d.weight:
        lines.append(f"Sampling weight: {ds.var(d.weight).display_name} — estimates are weighted.")
    else:
        lines.append("No sampling weight: every row counts equally (an unweighted design-based analysis).")
    if d.psu:
        lines.append(f"Clustering: PSUs = {ds.var(d.psu).display_name} — standard errors account for clustering.")
    else:
        lines.append("No PSU/cluster variable: rows are treated as independently sampled; if the survey used "
                     "cluster sampling, standard errors will be too small.")
    if d.strata:
        lines.append(f"Stratification: {ds.var(d.strata).display_name}. Single-PSU strata policy: "
                     f"{LONELY_PSU[d.lonely_psu]}.")
    else:
        lines.append("No strata variable: stratification (which usually reduces variance) cannot be modelled.")
    if d.fpc and d.replicate_weights:      # BETA2-AUD-02: never described as applied (check_design refuses the run)
        lines.append(f"Finite population correction from {ds.var(d.fpc).display_name}: NOT applied - a finite "
                     "population correction cannot be combined with replicate weights here, so this design is refused.")
    elif d.fpc:
        lines.append(f"Finite population correction from {ds.var(d.fpc).display_name}.")
    sugg = suggest_design(ds)
    if not any(sugg.values()) and not d.weight:
        lines.append("No variable in this dataset is labelled as a sampling weight, PSU or stratum. A column named "
                     "'Weight' that measures body weight is not a survey weight. Design-based inference is only "
                     "possible if the data provider supplies the design variables.")
    return lines


def check_design(ds: Dataset, d: SurveyDesign) -> list[str]:
    """Raise SurveyInputError for an unusable design; return warnings."""
    warnings: list[str] = []
    for role, name in (("weight", d.weight), ("PSU", d.psu), ("strata", d.strata), ("FPC", d.fpc)):
        if name and name not in ds.variables:
            raise SurveyInputError(f"Unknown {role} variable {name!r}.")
    if d.lonely_psu not in LONELY_PSU:
        raise SurveyInputError("Choose a policy for strata with a single PSU.")
    if not d.weight and not d.psu and not d.strata and not d.replicate_weights:
        raise SurveyInputError("Declare at least a sampling weight, PSU or strata (or replicate weights).")
    if d.weight:
        v = ds.var(d.weight)
        if v.storage is not Storage.NUMERIC:
            raise SurveyInputError(f"{v.display_name} is not numeric; weights must be numbers.")
        w = ds.analysis_frame([d.weight])[d.weight]
        neg = int((w < 0).sum())
        if neg:
            raise SurveyInputError(f"{v.display_name} has {neg} negative values; sampling weights cannot be negative.")
        if int(w.isna().sum()):
            warnings.append(f"{int(w.isna().sum()):,} rows have a missing weight and are excluded from the design.")
        if int((w == 0).sum()):
            warnings.append(f"{int((w == 0).sum()):,} rows have weight 0: they are in the design but do not "
                            "contribute to estimates.")
    for r in d.replicate_weights:
        if ds.var(r).storage is not Storage.NUMERIC:
            raise SurveyInputError(f"Replicate weight {ds.var(r).display_name} is not numeric.")
    if d.replicate_type not in REP_TYPES:
        raise SurveyInputError("Unknown replication method.")
    if d.replicate_weights and d.replicate_type in ("JKn", "Fay"):
        # W0 DEC-04: survey::svrepdesign needs the replicate scales (JKn: rscales) or Fay's rho, which StatExplore does
        # not collect; the design could only fail in R. Refused here, before anything runs.
        need = "the replicate scales (rscales) of each replicate" if d.replicate_type == "JKn" else "Fay's rho"
        raise SurveyInputError(f"{REP_TYPES[d.replicate_type]} replicate weights need {need}, which StatExplore cannot "
                               "take yet. Use the design variables (PSU, strata, weights) or another replication method.",
                               capability="survey.design.replicate_jkn" if d.replicate_type == "JKn"
                               else "survey.design.replicate_fay")
    if d.replicate_weights and d.fpc:
        # BETA2-AUD-02: survey::svrepdesign takes the variance from the replicates and is never given the FPC, so a
        # declared FPC would be reported as applied but silently ignored. Refused (no new FPC-with-replicates estimation).
        raise SurveyInputError(f"A finite population correction ({ds.var(d.fpc).display_name}) cannot be combined with "
                               "replicate weights: the variance comes from the replicates and StatExplore does not apply "
                               "an FPC to them, so it would be silently ignored. Remove the FPC, or declare the design "
                               "variables (PSU, strata, weights) with the FPC instead of replicate weights.",
                               capability="survey.design.fpc_replicate")
    # longitudinal data: a cross-sectional weight is not automatically valid for pooled waves
    ids = [v.name for v in ds.variables.values() if v.role is Role.ID]
    if ids and d.psu != ids[0]:
        f = ds.analysis_frame([ids[0]])
        if f[ids[0]].duplicated().any() and not d.pooled_waves_ack:
            raise SurveyInputError(
                f"Rows repeat participants ({ds.var(ids[0]).display_name}): this looks like longitudinal data. A single "
                "cross-sectional weight is not automatically valid across waves. Filter to one wave (Dataset Explorer ▸ "
                "Derived & Filters), or set the participant ID as the PSU and confirm that the weight is appropriate "
                "for the pooled rows.")
    if d.fpc:
        _check_fpc(ds, d)
    if d.strata and d.psu:
        f = ds.analysis_frame([d.strata, d.psu]).dropna()
        per = f.groupby(d.strata)[d.psu].nunique()
        single = int((per == 1).sum())
        if single:
            msg = f"{single} strata contain a single PSU; policy: {LONELY_PSU[d.lonely_psu]}."
            if d.lonely_psu == "fail":
                raise SurveyInputError(msg + " Choose an explicit policy for single-PSU strata.")
            warnings.append(msg)
    return warnings


# BETA2-AUD-09: two FPC values of one stratum are the same value when they agree to a relative 1e-12. Rationale: the
# smallest genuine difference survey supports is one population unit, i.e. a relative 1/N >= 1e-10 (survey warns above
# a population of ten billion), for counts and for fractions n/N alike; the noise between two renderings of one value
# (binary rounding of a decimal fraction, a quotient computed differently, text written with 15 significant digits) is
# below 1e-14. 1e-12 lies two orders of magnitude from each, so a genuinely different FPC is always refused and
# representation noise never is.
FPC_REL_TOL = 1e-12


def _check_fpc(ds: Dataset, d: SurveyDesign) -> None:
    """B2-STAT-D04: a finite population correction must be one number per stratum (the whole sample without strata),
    either population counts (all >= 1) or sampling fractions (all <= 1), as survey::svydesign defines it. An
    inconsistent declaration is refused before R runs; survey would otherwise only warn ('fpc varies within strata')
    and silently use one of the values. BETA2-AUD-09: checked on exactly the rows the design uses (complete on every
    design variable, as the generated R code selects them), with FPC_REL_TOL for equal values."""
    v = ds.var(d.fpc)
    if v.storage is not Storage.NUMERIC:
        raise SurveyInputError(f"{v.display_name} is not numeric; a finite population correction must be population "
                               "counts or sampling fractions.", capability="survey.design.fpc_invalid")
    f = ds.analysis_frame(d.variables()).dropna()          # the design rows (R: complete.cases of sx_dv)
    x = f[d.fpc].astype(float)
    if len(x) == 0:
        return
    if bool((x <= 0).any()):
        raise SurveyInputError(f"{v.display_name} has {int((x <= 0).sum())} values <= 0: a finite population "
                               "correction is a population count (>= 1) or a sampling fraction (0 < f <= 1).",
                               capability="survey.design.fpc_invalid")
    if bool((x > 1).any()) and bool((x < 1).any()):
        raise SurveyInputError(f"{v.display_name} mixes sampling fractions (< 1) and population counts (> 1); use one "
                               "convention for every row.", capability="survey.design.fpc_invalid")

    def varies(s) -> bool:
        lo, hi = float(s.min()), float(s.max())
        return hi - lo > FPC_REL_TOL * max(abs(lo), abs(hi))
    per = {k: varies(g) for k, g in x.groupby(f[d.strata])} if d.strata else {"all": varies(x)}
    bad = [f"{k:g}" if isinstance(k, float) else str(k) for k, n in per.items() if n]
    if bad:
        where = f"stratum {', '.join(bad[:5])}" if d.strata else "the sample (no strata declared)"
        raise SurveyInputError(f"{v.display_name} varies within {where}: the finite population correction must be one "
                               "value per stratum (the population count or sampling fraction of that stratum).",
                               capability="survey.design.fpc_invalid")


def _fpc_noise_only(ds: Dataset, d: SurveyDesign) -> bool:
    """BETA2-RA-02: True when the declared FPC is not exactly constant within a stratum of the design rows (those
    differences are representation noise: anything larger is refused by _check_fpc). False for ordinary designs and
    for anything _check_fpc would refuse or cannot read."""
    if not d.fpc or d.replicate_weights or d.fpc not in ds.variables or ds.var(d.fpc).storage is not Storage.NUMERIC:
        return False
    try:
        f = ds.analysis_frame(d.variables()).dropna()
        x = f[d.fpc].astype(float)
        n = x.groupby(f[d.strata]).nunique() if d.strata else [x.nunique()]
        return bool(len(x)) and any(int(k) > 1 for k in n)
    except Exception:       # noqa: BLE001 - the R code is then the ordinary one; check_design reports the problem
        return False


def _numeric_codes(ds: Dataset, name: str, col: str, frame: str = "sx_dd") -> list[str]:
    """B2-STAT-D04: a numeric design column (weight, FPC, replicate weight) that is declared categorical arrives in R
    as a factor of its labels; restore its numeric values from the explicit code <-> label map (never factor
    indexes)."""
    v = ds.var(name)
    if not v.is_categorical or v.storage is not Storage.NUMERIC:
        return []
    from .eda import category_codes

    codes, labels = category_codes(ds, name)
    return [f"{frame}${col} <- {r_vec([float(c) for c in codes])}[match(as.character({frame}${col}), {r_vec(labels)})]"
            f"  # numeric design values of a categorical column"]


# ---- R code ----------------------------------------------------------------------------------------

def design_r_lines(ds: Dataset, d: SurveyDesign, frame: str = "sx_dd", design: str = "sx_des", dv: str = "sx_dv",
                   prepare: list[str] | tuple[str, ...] = ()) -> list[str]:
    """The R lines that build the declared design object `design` from `dat`: the explicit single-PSU policy, the rows
    with complete design information (`frame`), the numeric values of categorical-coded weight / FPC / replicate-weight
    columns (B2-STAT-D04, `_numeric_codes`), the negative-weight stop, the caller's `prepare` lines, then svydesign /
    svrepdesign. BETA2-AUD-01: the one producer for every route (Survey workspace and survey Screening), so a design
    means the same thing everywhere."""
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    L = [
        f"options(survey.lonely.psu = {r_str(d.lonely_psu)})  # explicit policy for strata with a single PSU",
        f"{dv} <- {r_vec([a(n) for n in d.variables()])}",
        f"{frame} <- dat[stats::complete.cases(dat[, {dv}, drop = FALSE]), , drop = FALSE]  # rows with design information",
    ]
    for n in [x for x in (d.weight, d.fpc) if x] + list(d.replicate_weights):
        L += _numeric_codes(ds, n, a(n), frame)
    if _fpc_noise_only(ds, d):
        # BETA2-RA-02: the FPC passed _check_fpc (one value per stratum within FPC_REL_TOL) but its stored values differ
        # by representation noise; survey would warn "fpc varies within strata". The stratum's first design row's value
        # is used for every row of the stratum (written only for such data: ordinary designs keep their exact code).
        f = f"{frame}${a(d.fpc)}"
        L.append(f"{f} <- stats::ave({f}, {frame}${a(d.strata)}, FUN = function(v) rep(v[1], length(v)))"
                 if d.strata else f"{f} <- rep({f}[1], length({f}))")
        L[-1] += "  # one FPC per stratum (values equal within the documented tolerance)"
    if d.weight:
        L.append(f"if (any({frame}${a(d.weight)} < 0)) stop(\"Negative sampling weights.\")")
    L += list(prepare)
    if d.replicate_weights:
        L.append(f"{design} <- survey::svrepdesign(data = {frame}, repweights = {frame}[, {r_vec([a(r) for r in d.replicate_weights])}],"
                 f" weights = {('~' + a(d.weight)) if d.weight else 'NULL'}, type = {r_str(d.replicate_type)}, combined.weights = TRUE)")
    else:
        L.append(f"{design} <- survey::svydesign(ids = ~{a(d.psu) if d.psu else '1'}, strata = "
                 f"{('~' + a(d.strata)) if d.strata else 'NULL'}, weights = {('~' + a(d.weight)) if d.weight else 'NULL'}, "
                 f"fpc = {('~' + a(d.fpc)) if d.fpc else 'NULL'}, nest = {'TRUE' if d.nest else 'FALSE'}, data = {frame})")
    return L


def _design_lines(ds: Dataset, d: SurveyDesign, used: list[str]) -> list[str]:
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    L = design_r_lines(ds, d, prepare=[
        f"for (v in {r_vec([a(n) for n in used])}) if (is.factor(sx_dd[[v]])) sx_dd[[v]] <- droplevels(sx_dd[[v]])"])
    L += [
        f"sx_used <- {r_vec([a(n) for n in used])}",
        "sx_keep <- stats::complete.cases(sx_dd[, sx_used, drop = FALSE])",
        "sx_sub <- subset(sx_des, sx_keep)  # domain analysis: the full design is kept for the variance",
        "sx_info <- data.frame(rows_in_design = nrow(sx_dd), rows_analysed = sum(sx_keep),",
        "  sum_of_weights = sum(stats::weights(sx_sub, \"sampling\")),",
        "  PSUs = if (inherits(sx_sub, \"svyrep.design\")) NA_real_ else length(unique(sx_sub$cluster[[1]])),",
        "  strata = if (inherits(sx_sub, \"svyrep.design\")) NA_real_ else length(unique(sx_sub$strata[[1]])),",
        "  design_df = survey::degf(sx_sub))",
    ]
    return L


def check_rank(ds: Dataset, variables: list[str], outcome: str | None, scores: str = "wilcoxon") -> str:
    """REQ-04: the grouping variable of an eligible design-based rank test (SurveyInputError with the reason)."""
    if scores not in RANK_SCORES:
        raise SurveyInputError(f"Unknown rank scores {scores!r}.", capability="survey.rank.scores")
    if not outcome:
        raise SurveyInputError("Choose the outcome whose distribution is compared.",
                               capability="survey.rank.outcome_missing")
    groups = [n for n in variables if n != outcome]
    if len(groups) != 1:
        raise SurveyInputError("Choose exactly one grouping variable (besides the outcome).",
                               capability="survey.rank.groups_count")
    g, yv = ds.var(groups[0]), ds.var(outcome)
    if not g.is_categorical:
        raise SurveyInputError(f"{g.display_name} is not categorical: the rank test compares groups. "
                               + RANK_UNSUPPORTED, capability="survey.rank.continuous_group")
    k = ds.analysis_frame([groups[0]])[groups[0]].dropna().nunique()
    if not 2 <= k <= 20:
        raise SurveyInputError(f"{g.display_name} has {k} observed categories (2 to 20 are supported).",
                               capability="survey.rank.group_levels")
    if yv.measure is Measure.CONTINUOUS and yv.storage is Storage.NUMERIC:
        return groups[0]
    if yv.measure is Measure.ORDINAL and (yv.storage is Storage.NUMERIC or yv.category_order):
        return groups[0]
    raise SurveyInputError(f"{yv.display_name} is {yv.measure.value}"
                           + (" text without an explicit category order" if yv.measure is Measure.ORDINAL else "")
                           + ": the rank test needs a continuous outcome or an ordinal one with a defined order. "
                           + RANK_UNSUPPORTED, capability="survey.rank.unordered_outcome")


def build(ds: Dataset, d: SurveyDesign, kind: str, variables: list[str], outcome: str | None = None,
          conf: float = 0.95, rank_scores: str = "wilcoxon") -> str:
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    if kind not in KINDS:
        raise SurveyInputError("Unknown survey analysis.")
    used = list(dict.fromkeys(([outcome] if outcome else []) + variables))
    if not used:
        raise SurveyInputError("Choose variables.")
    group = check_rank(ds, variables, outcome, rank_scores) if kind == "rank" else None
    L = _design_lines(ds, d, used)
    z = f"stats::qnorm(1 - (1 - {conf!r}) / 2)"
    info_note = ("rows_analysed = raw (unweighted) sample size; sum_of_weights estimates the population size only if "
                 "the weights are expansion weights; design_df = degrees of freedom of the design (PSUs - strata).")
    if kind == "mean":
        bad = [ds.var(n).display_name for n in variables if ds.var(n).is_categorical]
        if bad:
            raise SurveyInputError(f"Means are for continuous variables: {', '.join(bad)} is categorical "
                                   "(use proportions).")
        L += [
            "sx_rows <- lapply(sx_used, function(v) {",
            "  # design effect relative to simple random sampling WITH replacement (owner decision W0-Q03): it does not assume",
            "  # that the weights are unscaled inverse sampling probabilities (deff = TRUE would use sum(weights) as N)",
            "  m <- survey::svymean(stats::as.formula(paste0(\"~\", v)), sx_sub, deff = \"replace\")",
            "  se <- unname(survey::SE(m)); est <- unname(stats::coef(m))",
            "  data.frame(variable = sx_names[[v]], n = sum(!is.na(sx_dd[sx_keep, v])), mean = est, se = se,",
            f"    ci_low = est - {z} * se, ci_high = est + {z} * se, design_effect = unname(survey::deff(m)),",
            "    deff_reference = \"SRS with replacement\") })",
            "sx_tabs <- list(sx_table(\"Weighted means\", do.call(rbind, sx_rows), notes = paste0(\"Design-based (Taylor \",",
            "  \"linearization or replicate) standard errors. design_effect = design variance relative to simple random \",",
            "  \"sampling WITH replacement of the same size (survey::svymean deff = 'replace'); it does not change the mean, \",",
            "  \"SE or CI. The without-replacement convention is not reported: it needs weights that are unscaled inverse \",",
            "  \"sampling probabilities.\")))",
        ]
    elif kind == "proportion":
        if not all(ds.var(n).is_categorical for n in variables):
            raise SurveyInputError("Proportions are for categorical variables.")
        L += ["sx_tabs <- list()", "for (v in sx_used) {",
              "  m <- survey::svymean(stats::as.formula(paste0(\"~\", v)), sx_sub)",
              "  tt <- survey::svytable(stats::as.formula(paste0(\"~\", v)), sx_sub)",
              "  raw <- table(sx_dd[sx_keep, v])  # all categories of the design rows (zeros kept)",
              "  est <- unname(stats::coef(m)); se <- unname(survey::SE(m))",
              "  sx_tabs[[length(sx_tabs) + 1]] <- sx_table(paste0(\"Weighted proportions: \", sx_names[[v]]), data.frame(",
              "    category = levels(sx_dd[[v]]), raw_n = as.numeric(raw),",
              "    weighted_count = as.numeric(tt), proportion = est, se = se,",
              f"    ci_low = pmax(0, est - {z} * se), ci_high = pmin(1, est + {z} * se)),",
              "    notes = \"raw_n = unweighted rows; weighted_count = sum of weights (not the number of independent observations); Wald CIs.\")",
              "}"]
    elif kind == "rank":
        y, g = a(outcome), a(group)
        L += [
            f"sx_ry <- sx_dd${y}; if (is.factor(sx_ry)) sx_ry <- as.integer(sx_ry)  # ordinal: declared category order",
            f"sx_rg <- droplevels(factor(sx_dd${g}))",
            "sx_sub <- subset(stats::update(sx_des, sx_ry = sx_ry, sx_rg = sx_rg), sx_keep)  # same domain, full design",
            f"sx_rt <- survey::svyranktest(sx_ry ~ sx_rg, sx_sub, test = {r_str(rank_scores)})",
            "sx_lv <- levels(droplevels(sx_rg[sx_keep]))",
            "if (length(sx_lv) == 2) {",
            "  sx_lp <- log(2) + stats::pt(abs(unname(sx_rt$statistic)), unname(sx_rt$parameter), lower.tail = FALSE, log.p = TRUE)",
            "  sx_rtab <- data.frame(test = sx_rt$method, scores = " + r_str(rank_scores) + ", reference = sx_lv[1],",
            "    comparison = sx_lv[2], estimate = unname(sx_rt$estimate), t = unname(sx_rt$statistic),",
            "    df = unname(sx_rt$parameter), p = exp(sx_lp), log10_p = sx_lp / log(10))",
            "  sx_rnote <- paste0(\"estimate = difference in mean rank score (comparison - reference) on the \",",
            "    \"design-weighted population ranks; design-based t on degf(design) - 1. Two-sided; no interval.\")",
            "} else {",
            "  sx_F <- as.numeric(sx_rt$parameter) / as.numeric(sx_rt$statistic)",
            "  sx_lp <- stats::pf(sx_F, as.numeric(sx_rt$statistic), sx_rt$ddf, lower.tail = FALSE, log.p = TRUE)",
            "  sx_rtab <- data.frame(test = sx_rt$method, scores = " + r_str(rank_scores) + ", groups = length(sx_lv),",
            "    chisq = as.numeric(sx_rt$parameter), F = sx_F, df1 = as.numeric(sx_rt$statistic), df2 = sx_rt$ddf,",
            "    p = exp(sx_lp), log10_p = sx_lp / log(10))",
            "  sx_rnote <- paste0(\"F = Chisq / (k - 1) on (k - 1, degf(design) - (k - 1)) degrees of freedom \",",
            "    \"(survey's k-group rank test). Two-sided.\")",
            "}",
            # REQ-04 (alpha.6): the typed result record (method, scores, direction, design t / F with their df, the
            # design df and the domain sample per group) for teaching, Studio and qualification
            "sx_rn <- table(factor(as.character(sx_rg[sx_keep]), levels = sx_lv))",
            "sx_rank <- list(method = sx_rt$method, scores = " + r_str(rank_scores) + ", k = length(sx_lv),",
            "  levels = I(sx_lv), group_n = I(as.numeric(sx_rn)), domain_rows = sum(sx_keep), rows_in_design = nrow(sx_dd),",
            "  degf_design = survey::degf(sx_sub), p = exp(sx_lp), log10_p = sx_lp / log(10))",
            "if (length(sx_lv) == 2) sx_rank <- c(sx_rank, list(reference = sx_lv[1], comparison = sx_lv[2],",
            "  estimate = unname(sx_rt$estimate), t = unname(sx_rt$statistic), df = unname(sx_rt$parameter))) else",
            "  sx_rank <- c(sx_rank, list(chisq = as.numeric(sx_rt$parameter), F = sx_F, df1 = as.numeric(sx_rt$statistic),",
            "    df2 = as.numeric(sx_rt$ddf)))",
            "sx_tabs <- list(sx_table(\"Design-based rank test\", sx_rtab, notes = paste0(sx_rnote, \" \", "
            + r_str("Lumley & Scott design-based rank test (survey::svyranktest): ranks are estimated population ranks "
                    "from the sampling weights and the variance comes from the design; it is not an ordinary rank test "
                    "on weighted rows.") + ")))",
        ]
    elif kind == "crosstab":
        if len(variables) != 2 or not all(ds.var(n).is_categorical for n in variables):
            raise SurveyInputError("Choose exactly two categorical variables.")
        r, c = a(variables[0]), a(variables[1])
        L += [
            f"sx_f <- ~ {r} + {c}",
            "sx_wt <- survey::svytable(sx_f, sx_sub)",
            "sx_obs <- as.data.frame.matrix(sx_wt)",
            f"sx_rawt <- as.data.frame.matrix(table(droplevels(sx_dd[sx_keep, \"{r}\"]), droplevels(sx_dd[sx_keep, \"{c}\"])))",
            "sx_rowp <- as.data.frame.matrix(100 * prop.table(sx_wt, 1))",
            "sx_chi <- survey::svychisq(sx_f, sx_sub, statistic = \"F\")",
            "sx_tabs <- list(",
            "  sx_table(\"Weighted counts\", sx_obs, row_names = rownames(sx_obs), notes = \"Sums of weights, not numbers of respondents.\"),",
            "  sx_table(\"Raw (unweighted) counts\", sx_rawt, row_names = rownames(sx_rawt)),",
            "  sx_table(\"Weighted row percentages\", sx_rowp, row_names = rownames(sx_rowp)),",
            "  sx_table(\"Design-adjusted test of independence\", data.frame(test = \"Rao-Scott second-order (F)\",",
            "    F = unname(sx_chi$statistic), df1 = unname(sx_chi$parameter[1]), df2 = unname(sx_chi$parameter[2]),",
            "    p = sx_chi$p.value), notes = \"Pearson chi-square corrected for the survey design (survey::svychisq).\"))",
        ]
    else:
        if not outcome:
            raise SurveyInputError("Choose an outcome.")
        preds = [n for n in variables if n != outcome]
        if not preds:
            raise SurveyInputError("Choose at least one predictor.")
        yv = ds.var(outcome)
        if kind == "linear" and not (yv.measure is Measure.CONTINUOUS and yv.storage is Storage.NUMERIC):
            raise SurveyInputError(f"{yv.display_name} is not continuous.")
        k = ds.analysis_frame([outcome])[outcome].dropna().nunique()
        if kind == "logistic" and k != 2:
            raise SurveyInputError(f"Logistic regression needs exactly two outcome values; {yv.display_name} has {k}.")
        y = a(outcome)
        rhs = " + ".join(a(p) for p in preds)
        if kind == "logistic":
            L += [f"sx_lv <- if (is.factor(sx_dd${y})) levels(droplevels(sx_dd${y}[sx_keep])) else sort(unique(sx_dd${y}[sx_keep]))",
                  f"sx_sub <- stats::update(sx_sub, sx_event = as.integer({y} == sx_lv[2]))",
                  f"sx_fit <- survey::svyglm(sx_event ~ {rhs}, design = sx_sub, family = stats::quasibinomial())"]
        else:
            L.append(f"sx_fit <- survey::svyglm({y} ~ {rhs}, design = sx_sub)")
        L += [
            "sx_co <- as.data.frame(summary(sx_fit)$coefficients)",
            "sx_ci <- stats::confint(sx_fit, level = " + repr(conf) + ")",
            "sx_tab <- data.frame(term = rownames(sx_co), estimate = sx_co[[1]], se = sx_co[[2]], t = sx_co[[3]], p = sx_co[[4]],",
            "  ci_low = sx_ci[, 1], ci_high = sx_ci[, 2])",
        ]
        if kind == "logistic":
            L.append("sx_tab$odds_ratio <- exp(sx_tab$estimate); sx_tab$or_ci_low <- exp(sx_tab$ci_low); sx_tab$or_ci_high <- exp(sx_tab$ci_high)")
        note = ("Design-based standard errors; t tests on the design degrees of freedom. "
                + ("Event = second category (\" , sx_lv[2], \"). " if kind == "logistic" else ""))
        L += [
            f"sx_tabs <- list(sx_table(\"Survey-weighted coefficients\", sx_tab, notes = paste0(\"{note}\", "
            "\"Survey-weighted estimates describe the population the weights represent; they are not a substitute for "
            "modelling repeated measurements (see Mixed & Longitudinal Models), and vice versa.\")))",
            "sx_terms <- do.call(rbind, lapply(attr(stats::terms(sx_fit), \"term.labels\"), function(tl) {",
            "  w <- survey::regTermTest(sx_fit, stats::as.formula(paste0(\"~\", tl)))",
            "  data.frame(term = tl, F = as.numeric(w$Ftest), df1 = w$df, df2 = w$ddf, p = as.numeric(w$p)) }))",
            "sx_tabs[[2]] <- sx_table(\"Term tests (design-based Wald F)\", sx_terms)",
        ]
    L += [
        f"sx_tabs <- c(list(sx_table(\"Survey design\", sx_info, notes = {r_str(info_note)})), sx_tabs)",
        "sx_result <- list(tables = sx_tabs, n_used = sum(sx_keep), n_excluded = nrow(dat) - sum(sx_keep))",
    ]
    if kind == "rank":
        L.append("sx_result$rank <- sx_rank")
    return "\n".join(L) + "\n"


def run(session: RSession, ds: Dataset, d: SurveyDesign, kind: str, variables: list[str],
        outcome: str | None = None, conf: float = 0.95, rank_scores: str = "wilcoxon"
        ) -> tuple[AnalysisResult, dict[str, bytes]]:
    from .framework import _alias_map, _as_list, _parse_table

    warnings = check_design(ds, d)
    from .sample_identity import parse as sample_identity, r_lines as sample_identity_r

    body = build(ds, d, kind, variables, outcome, conf, rank_scores) + sample_identity_r("survey")
    if kind in ("linear", "logistic"):          # REQ-10 (alpha.7): stored prediction basis, same run (never fatal)
        from .pred_basis import survey_r

        body += survey_r(conf)
    result, raw = session.run(ds, kind="survey", title=f"Survey analysis: {KINDS[kind]}", body=body,
                              packages=["survey"], inputs={"design": d.to_dict(), "analysis": kind,
                                                           "variables": variables, "outcome": outcome,
                                                           **({"rank_scores": rank_scores} if kind == "rank" else {}),
                                                           "filters": [f.describe() for f in ds.filters]})
    result.missing_data = "Domain analysis: rows missing the analysed variables are excluded via subset() of the full design."
    result.values["design"] = explain_design(ds, d)
    for w in warnings:
        result.messages.append(f"Check: {w}")
        if result.status is Status.OK:
            result.status = Status.WARNING
    if raw is not None:
        names = _alias_map(ds)
        for t in _as_list(raw.get("tables")):
            result.tables.append(_parse_table(t, names))
        result.n_used = raw.get("n_used")
        if sample_identity(raw) is not None:     # EXT-A4-07 / REQ-11: analysed rows and n
            result.values["sample_identity"] = sample_identity(raw)
        result.values["n_excluded"] = raw.get("n_excluded")
        if raw.get("pred_basis") is not None:   # REQ-10 (alpha.7): the stored prediction basis (aliases kept)
            from . import pred_basis as PB

            result.values["pred_basis"] = PB.bind(PB.parse(raw["pred_basis"], names), result)
        result.values["notes"] = explain_design(ds, d)
        if kind == "rank":
            result.values["rank_test"] = rank_record(raw.get("rank"), d, ds, rank_scores)
    return result, {}


def _one(x: Any) -> Any:
    return x[0] if isinstance(x, list) and len(x) == 1 else x


def rank_record(raw: Any, d: SurveyDesign, ds: Dataset, scores: str) -> dict[str, Any]:
    """REQ-04: the typed record of one design-based rank test (survey::svyranktest), as returned by R. Two groups:
    estimate = difference in mean rank score (comparison - reference), design t on df = degf(design) - 1. Three or
    more: F = Chisq / (k - 1) on (k - 1, degf(design) - k + 1). Two-sided; no interval under the current contract."""
    if not isinstance(raw, dict):
        return {}
    r = {k: _one(v) for k, v in raw.items()}
    levels = [str(x) for x in (raw.get("levels") if isinstance(raw.get("levels"), list) else [raw.get("levels")])]
    gn = raw.get("group_n") if isinstance(raw.get("group_n"), list) else [raw.get("group_n")]
    k = int(r["k"])
    out: dict[str, Any] = {
        "schema": 1, "capability": "survey.rank.eligible", "engine": "survey::svyranktest",
        "method": r.get("method"), "scores": scores, "scores_label": RANK_SCORES[scores], "k": k,
        "levels": levels, "group_n": {lv: int(n) for lv, n in zip(levels, gn)},
        "domain": {"rows_analysed": int(r["domain_rows"]), "rows_in_design": int(r["rows_in_design"]),
                   "definition": "rows complete on the outcome and the grouping variable; subset() of the full design "
                                 "(design variance over all PSUs / replicates)"},
        "design": {"type": "replicate" if d.replicate_weights else "taylor",
                   "replicate_type": d.replicate_type if d.replicate_weights else None,
                   "replicates": len(d.replicate_weights), "weight": d.weight, "psu": d.psu, "strata": d.strata,
                   "fpc": d.fpc, "nest": d.nest, "lonely_psu": d.lonely_psu},
        "degf_design": float(r["degf_design"]), "p": float(r["p"]), "log10_p": float(r["log10_p"]),
        "alternative": "two-sided", "interval": None,
        "interval_reason": "survey::svyranktest reports no confidence interval (current contract)",
    }
    if k == 2:
        out.update(reference=str(r["reference"]), comparison=str(r["comparison"]),
                   direction="comparison minus reference", estimate=float(r["estimate"]),
                   estimand="difference in mean rank score (comparison - reference) on design-weighted population ranks",
                   statistic="t", t=float(r["t"]), df=float(r["df"]), df_rule="degf(design) - 1")
    else:
        out.update(statistic="F", chisq=float(r["chisq"]), F=float(r["F"]), df1=float(r["df1"]), df2=float(r["df2"]),
                   F_rule="Chisq / (k - 1)", df_rule="(k - 1, degf(design) - k + 1)")
    return out
