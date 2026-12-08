"""Discovery search space: settings, candidate grammar, deterministic enumeration, exact counts.

Strategies (docs/formula-grammar.md):
  focal         a (focal interaction, covariate set) pair (v1.0/v1.1 grammar). Full model = the focal
                variables' complete hierarchy + covariates + required covariates; the reduced model
                drops only the focal term.
  combinations  every hierarchical set of interaction terms (up to the maximum order) on every subset
                of candidate predictors, main-effects-only models included (v1.2 default).
  factorial     the full hierarchical factorial model of every predictor subset.
  main          main-effects-only models on every predictor subset.
Each candidate carries a test plan: the typed hypotheses it tests (focal / individual interaction
term / joint interaction / main-effect term / whole model), each a nested comparison.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from itertools import combinations
from math import comb
from typing import Any, Iterator

import numpy as np
import pandas as pd

from ..core.dataset import Dataset
from ..core.variables import Measure, Storage

# Candidate grammar version (recorded with every search; a search is resumed only under its own grammar).
# 2 = v1.2-v1.3.3; 3 = v1.3.4: opt-in time-eligible interactions (V134-007), minimum candidates in the time strategy.
# 4 = v1.3.5 (AUD134-04): the minimum number of CANDIDATE predictors also applies to the single-focal-interaction
#     strategy (a focal pair has 2 candidates, a triple 3; in subset mode the subset size counts). Grammars <= 3 ignored
#     it there, so a focal search with a minimum above 2 has a different candidate list under grammar 4.
GRAMMAR_VERSION = 4

MAX_VARIABLES = 40          # outcome + candidates + required (§7)
MAX_PREDICTORS_LIMIT = 6    # hard cap on distinct predictors per model (§7.1)
LARGE_SEARCH = 1_000_000

PROFILES: dict[str, dict[str, Any]] = {
    "fast": {"max_models": 2_000, "max_minutes": 2.0, "workers": 1},
    "balanced": {"max_models": 50_000, "max_minutes": 30.0, "workers": 4},
    "thorough": {"max_models": None, "max_minutes": None, "workers": 0},  # 0 = cores - 1
}


class SearchSpaceError(ValueError):
    """A refused search configuration. `capability` (alpha.7) is a stable identifier when the refusal is a scope
    decision (EXPOSURE_CAPABILITIES), else None."""

    def __init__(self, msg: str = "", capability: str | None = None):
        super().__init__(msg)
        self.capability = capability


@dataclass
class SearchSettings:
    outcome: str
    candidates: list[str]
    required: list[str] = field(default_factory=list)
    max_predictors: int = 3
    max_order: int = 2                 # 2 = two-way; 3 = two- and three-way
    covariate_mode: str = "focal"      # "focal" | "subsets"
    alpha: float = 0.05
    correction: str = "BH"             # "BH" | "holm" | "BY" | "bonferroni" (BY / Bonferroni: alpha.5 REQ-03)
    mode: str = "C"                    # A first significant | B target count | C exhaustive | D budget
    target: int = 10
    profile: str = "balanced"
    max_models: int | None = 50_000
    max_minutes: float | None = 30.0
    workers: int = 4
    sample: str = "shared"             # "shared" | "per_model"
    max_params: int = 40
    conf: float = 0.95
    batch_size: int = 40
    participant: str | None = None     # set: linear mixed models with a random intercept per participant
    all_two_way: bool = False          # subset mode: also test each subset's model with ALL two-way terms (§10.3)
    # ---- v1.1 (§10): explicit, user-confirmed outcome model family and coding ----
    family: str = ""                   # gaussian | binomial | ordinal | multinomial ("" = v1.0 automatic choice)
    event: Any = None                  # binomial: event category code (None = second category, as in v1.0)
    reference: Any = None              # multinomial: baseline category code (None = first category)
    treatments: list[dict[str, Any]] = field(default_factory=list)   # analysis-specific encodings
    # ---- v1.2: model-structure strategies (X §3; M §7) ----
    strategy: str = "focal"            # focal | combinations | factorial | main  (v1.1 runs load as focal)
    include_main: bool = False         # add main-effects-only models (focal / factorial); keep them (combinations)
    min_predictors: int = 1            # smallest predictor subset in combinations / main / factorial
    min_obs: int = 0                   # minimum complete rows for a model to be fitted (0 = no minimum)
    # ---- v1.2: longitudinal discovery (M §8). Longitudinal <=> `participant` is set. ----
    study: str = "independent"         # independent | longitudinal (recorded for the user; `participant` decides)
    time: str | None = None            # time variable (random slopes, residual correlation, time strategy)
    time_type: str = "continuous"      # continuous | categorical  (how time enters the fixed effects)
    structure: str = "ri"              # random-effect / covariance structure locked for workflow A
    workflow: str = "fixed"            # fixed (A: fixed-effect discovery) | structure (B: structure comparison)
    structures: list[str] = field(default_factory=list)   # workflow B: structures to compare
    time_interactions: bool = False    # workflow B: locked fixed part includes time x each candidate
    # ---- v1.3.2: one optional higher-level cluster (participants nested in it; 04) ----
    cluster: str | None = None         # e.g. school / hospital; random intercept, locked in every candidate
    id_policy: str = "global"          # global: IDs unique across clusters | local: numbered within each cluster
    cluster_compare: bool = False      # workflow B, exploratory opt-in: also fit every structure without the cluster
    # ---- v1.3.4 (V134-007): time as an interaction-eligible variable (opt-in; off = the v1.3.3 grammar) ----
    time_eligible: bool = False        # combinations / factorial: time (a required main effect) joins every subset's
                                       # interaction sets; counted once among the predictors, never an optional candidate
    # ---- alpha.6 (REQ-01): exposure of a count search (Poisson / NB2 / quasi-Poisson): offset(log(exposure)) in every
    # candidate and every reduced / null model, coefficient fixed at 1; positive finite values only, never imputed ----
    exposure: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SearchSettings":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})

    def apply_profile(self, name: str) -> None:
        self.profile = name
        for k, v in PROFILES[name].items():
            setattr(self, k, v)


STRATEGIES = {
    "combinations": "All eligible interaction combinations (every hierarchical set of interactions)",
    "focal": "Single focal interaction (+ optional covariates)",
    "factorial": "Full factorial model per predictor subset",
    "main": "Main effects only",
    "time": "Time × each eligible predictor (longitudinal)",
}

# Longitudinal structures (M §8.3-8.4): key -> (label, outcome families, engine group)
STRUCTURES: dict[str, tuple[str, tuple[str, ...], str]] = {
    "ri": ("Random intercept (1 | ID) — lme4", ("gaussian",), "gaussian"),
    "rs": ("Random intercept + time slope, correlated (time | ID) — lme4", ("gaussian",), "gaussian"),
    "rs_uncorr": ("Random intercept + time slope, uncorrelated (time || ID) — lme4", ("gaussian",), "gaussian"),
    "nlme_ri": ("Random intercept, independent residuals — nlme", ("gaussian",), "gaussian"),
    "nlme_rs": ("Random intercept + time slope, independent residuals — nlme", ("gaussian",), "gaussian"),
    "ar1": ("Random intercept + AR(1) residuals over the observed-occasion index — nlme corAR1", ("gaussian",), "gaussian"),
    "car1": ("Random intercept + continuous-time AR(1) residuals (actual time differences) — nlme corCAR1", ("gaussian",), "gaussian"),
    "nlme_diag": ("Random intercept + time slope, uncorrelated, independent residuals — nlme", ("gaussian",), "gaussian"),
    "diag_ar1": ("Random intercept + uncorrelated time slope + AR(1) residuals (occasion index) — nlme", ("gaussian",),
                 "gaussian"),
    "rs_ar1": ("Random intercept + correlated time slope + AR(1) residuals (occasion index) — nlme", ("gaussian",),
               "gaussian"),
    "diag_car1": ("Random intercept + uncorrelated time slope + continuous-time AR(1) residuals — nlme", ("gaussian",),
                  "gaussian"),
    "rs_car1": ("Random intercept + correlated time slope + continuous-time AR(1) residuals — nlme", ("gaussian",),
                "gaussian"),
    "mmrm_us": ("Marginal model, unstructured covariance — mmrm (no random effects)", ("gaussian",), "gaussian"),
    "mmrm_cs": ("Marginal model, compound-symmetry covariance — mmrm (no random effects)", ("gaussian",), "gaussian"),
    "mmrm_ar1": ("Marginal model, AR(1) covariance — mmrm (no random effects)", ("gaussian",), "gaussian"),
    "glmer_ri": ("Binary logistic mixed model, random intercept — lme4::glmer", ("binomial",), "binomial"),
    "glmer_rs": ("Binary logistic mixed model, random intercept + time slope — lme4::glmer", ("binomial",), "binomial"),
    "clmm_ri": ("Ordinal cumulative-logit mixed model, random intercept — ordinal::clmm", ("ordinal",), "ordinal"),
    "clmm_rs": ("Ordinal cumulative-logit mixed model, random intercept + time slope — ordinal::clmm",
                ("ordinal",), "ordinal"),
    "gee_exch": ("GEE, exchangeable working correlation — geepack (population-average)", ("gaussian", "binomial"), "gee"),
    "gee_ar1": ("GEE, AR(1) working correlation — geepack (population-average)", ("gaussian", "binomial"), "gee"),
    "gee_ind": ("GEE, independence working correlation — geepack (population-average)", ("gaussian", "binomial"), "gee"),
}
SLOPE_STRUCTURES = {"rs", "rs_uncorr", "nlme_rs", "nlme_diag", "diag_ar1", "rs_ar1", "diag_car1", "rs_car1", "glmer_rs",
                    "clmm_rs"}
ORDERED_TIME_STRUCTURES = {"ar1", "car1", "diag_ar1", "rs_ar1", "diag_car1", "rs_car1", "mmrm_us", "mmrm_cs", "mmrm_ar1",
                           "gee_ar1"}
CAR1_STRUCTURES = {"car1", "diag_car1", "rs_car1"}
# the default 3 x 3 Gaussian table for workflow B (random x residual; 12_Feature_Compatibility_Matrix)
DEFAULT_GAUSSIAN_B = ["ri", "rs_uncorr", "rs", "ar1", "diag_ar1", "rs_ar1", "car1", "diag_car1", "rs_car1"]
LONG_FAMILIES = {"lmm": "Gaussian longitudinal model", "glmm": "Binary logistic mixed model (lme4::glmer)",
                 "clmm": "Ordinal cumulative-logit mixed model (ordinal::clmm)",
                 "gee": "GEE (geepack::geeglm, population-average)"}


def structures_for(family: str) -> list[str]:
    return [k for k, (_l, fams, _g) in STRUCTURES.items() if family in fams]
MODEL_TYPES = {"main": "Main effects only", "one": "One interaction", "multi": "Multiple interactions",
               "factorial": "Full factorial", "focal": "Single focal interaction",
               "focal_cov": "Focal interaction + covariates", "all_two_way": "All two-way interactions"}


@dataclass(frozen=True)
class Candidate:
    index: int
    focal: tuple[str, ...]          # focal kind: variable names, in candidate order
    covariates: tuple[str, ...]     # focal kind: other subset members; main/combo/factorial: the predictor subset
    required: tuple[str, ...]
    kind: str = "focal"             # focal | all_two_way | main | combo | factorial
    inter: tuple[tuple[str, ...], ...] = ()   # combo / factorial / structure: the interaction terms
    structure: str = ""                         # structure kind (workflow B): the structure compared
    clustered: bool | None = None               # workflow B: with / without the cluster variance (None = search default)

    @property
    def order(self) -> int:
        return len(self.focal)

    @property
    def variables(self) -> tuple[str, ...]:
        return self.focal + self.covariates + self.required


# ---- validation -----------------------------------------------------------------

FAMILIES = {
    "gaussian": "Gaussian linear regression (stats::lm)",
    "binomial": "Binary logistic regression (stats::glm, binomial)",
    "ordinal": "Ordinal logistic regression (ordinal::clm, cumulative logit, proportional odds)",
    "multinomial": "Multinomial logistic regression (nnet::multinom)",
    # REQ-01 (alpha.5): the alpha.3 ordinary GLMs (analysis.glm, C43-C46), log link, single-level searches only (no
    # implied mixed / longitudinal versions); alpha.6: optional exposure offset for the count families (EXPOSURE_FAMILIES)
    "poisson": "Poisson regression, log link (stats::glm; likelihood-ratio tests)",
    "nb2": "Negative binomial NB2 regression, log link (MASS::glm.nb; likelihood-ratio tests, theta re-estimated)",
    "quasipoisson": "Quasi-Poisson regression, log link (stats::glm; deviance F tests; no likelihood criteria)",
    "gamma": "Gamma regression, log link (stats::glm; deviance F tests; no likelihood criteria)",
}
GLM_FAMILIES = ("poisson", "nb2", "quasipoisson", "gamma")
QUASI_FAMILIES = ("quasipoisson", "gamma")      # no AIC / BIC / likelihood-ratio ranking (REQ-01)
EXPOSURE_FAMILIES = ("poisson", "nb2", "quasipoisson")   # REQ-01 (alpha.6): offset(log(exposure)); never Gamma
# alpha.7 (owner decision 2): stable identifiers of the refused exposure routes (no family is substituted)
EXPOSURE_CAPABILITIES = {
    "amd.exposure.count": "eligible: single-level Poisson / NB2 / quasi-Poisson search, offset(log(exposure)) exactly "
                          "once in every model, transfer and replay",
    "amd.exposure.gamma": "Gamma searches take no exposure in v1.4 (owner decision 2: no automatic Gamma exposure; a "
                          "future contract needs scientific justification and independent verification)",
    "amd.exposure.longitudinal": "longitudinal (mixed / GEE) searches take no exposure in v1.4 (owner decision 2: no "
                                 "longitudinal count-search exposure; there is no longitudinal count / Gamma AMD family)",
    "amd.exposure.family": "exposure applies to count families only (Poisson / NB2 / quasi-Poisson)",
}
GLM_CONTROL = "glm.control(epsilon = 1e-11, maxit = 200); NB2: MASS default (maxit 25)"   # = analysis.glm (F-04)
FOCAL_TESTS = {
    "gaussian": "nested-model F test",
    "lmm": "likelihood-ratio test (ML fits, same random-effect / covariance structure)",
    "glmm": "likelihood-ratio test (Laplace ML fits, same random-effect structure)",
    "clmm": "likelihood-ratio test of nested cumulative-logit mixed models (same random effects)",
    "gee": "robust (sandwich) Wald test of the dropped coefficients",
    "binomial": "likelihood-ratio (deviance) test",
    "ordinal": "likelihood-ratio test of nested cumulative-logit models",
    "multinomial": "likelihood-ratio test of nested multinomial models (joint over all outcome contrasts)",
    "poisson": "likelihood-ratio (deviance) test of nested Poisson models",
    "nb2": "likelihood-ratio test of nested NB2 models (theta re-estimated in each)",
    "quasipoisson": "deviance F test (Pearson dispersion of the larger model)",
    "gamma": "deviance F test (Pearson dispersion of the larger model)",
}


def view(ds: Dataset, s: "SearchSettings") -> Dataset:
    """The dataset as this search sees it (analysis-specific treatments applied)."""
    from ..analysis.measurement import TreatmentError, apply_treatments, as_treatments

    try:
        return apply_treatments(ds, as_treatments(s.treatments))
    except TreatmentError as e:
        raise SearchSpaceError(str(e)) from None


def suggest_family(ds: Dataset, outcome: str) -> tuple[str, str]:
    """A suggestion only (§10.1): the user must confirm the family. `ds` should be the view
    with the outcome's treatment applied."""
    v = ds.var(outcome)
    k = ds.analysis_frame([outcome])[outcome].dropna().nunique()
    if v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC:
        if k == 2:
            return "binomial", ("The outcome is numeric but has only two observed values: binary logistic "
                                "regression is usual; Gaussian is possible (linear probability model).")
        return "gaussian", "The outcome is continuous (or treated as continuous for this search)."
    if k == 2:
        return "binomial", "The outcome has exactly two categories."
    if v.measure is Measure.ORDINAL:
        return "ordinal", (f"The outcome is ordinal with {k} categories: ordinal logistic regression keeps their "
                           "order. Multinomial ignores the order; Gaussian needs 'treat as continuous'.")
    if v.is_categorical:
        return "multinomial", f"The outcome is nominal with {k} unordered categories."
    return "", "This variable cannot be an outcome."


def search_family(ds: Dataset, s: "SearchSettings") -> str:
    family = s.family or outcome_family(ds, s.outcome)
    if family not in FAMILIES:
        raise SearchSpaceError(f"Unknown outcome model family {family!r}.")
    if s.family:
        _check_family(ds, s)
    if s.participant:
        return longitudinal_family(family, s)
    return family


def longitudinal_family(family: str, s: "SearchSettings") -> str:
    """Engine family of a longitudinal search; refuses unsupported combinations with a reason."""
    if family in GLM_FAMILIES:
        raise SearchSpaceError(f"{FAMILIES[family].split(',')[0]} is available in automated discovery for independent "
                               "rows only: there is no count / Gamma mixed or GEE family. Use a single-level search.")
    if family == "multinomial":
        raise SearchSpaceError("Repeated nominal (multinomial) outcomes are not available in automated discovery: "
                               "the only engine (mclogit::mblogit, PQL) is approximate and has no valid likelihood-"
                               "ratio test. Use the Mixed & Longitudinal workspace, or choose another outcome family.")
    structs = s.structures if s.workflow == "structure" else [s.structure or "ri"]
    if not structs:
        raise SearchSpaceError("Choose at least one random-effect / covariance structure to compare.")
    groups = set()
    for st in structs:
        if st not in STRUCTURES:
            raise SearchSpaceError(f"Unknown structure {st!r}.")
        label, fams, group = STRUCTURES[st]
        if family not in fams:
            raise SearchSpaceError(f"{label} is not available for {family} outcomes.")
        groups.add(group)
    if len(groups) > 1:
        raise SearchSpaceError("Structures from different model families (e.g. GEE and mixed models) estimate "
                               "different things and cannot be ranked together. Compare them in separate runs.")
    group = groups.pop()
    if group == "gee":
        return "gee"
    return {"gaussian": "lmm", "binomial": "glmm", "ordinal": "clmm"}[family]


def _check_family(ds: Dataset, s: "SearchSettings") -> None:
    v = ds.var(s.outcome)
    levels_obs = sorted(ds.analysis_frame([s.outcome])[s.outcome].dropna().unique().tolist(), key=str)
    k = len(levels_obs)
    dn = v.display_name
    if s.family == "gaussian" and not (v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC):
        hint = (f" Tick 'Treat {dn} as continuous for this analysis' to model its numeric codes."
                if v.is_categorical and v.storage is Storage.NUMERIC else "")
        raise SearchSpaceError(f"Gaussian linear regression needs a continuous outcome; {dn} is {v.measure.value}.{hint}")
    if s.family == "binomial":
        if k != 2:
            raise SearchSpaceError(f"Binary logistic regression needs exactly two outcome values; {dn} has {k}.")
        if s.event is not None and s.event not in levels_obs:
            raise SearchSpaceError(f"The event category {s.event!r} is not a value of {dn}.")
    if s.family in ("ordinal", "multinomial"):
        if not v.is_categorical:
            raise SearchSpaceError(f"{FAMILIES[s.family].split(' (')[0]} needs a categorical outcome; {dn} is continuous.")
        if k < 3:
            raise SearchSpaceError(f"{dn} has {k} observed categories; use binary logistic regression for two.")
        if k > 15:
            raise SearchSpaceError(f"{dn} has {k} categories (limit 15 for {s.family} outcomes).")
    if s.family in GLM_FAMILIES:
        if not (v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC):
            raise SearchSpaceError(f"{FAMILIES[s.family].split(',')[0]} needs a numeric outcome; {dn} is "
                                   f"{v.measure.value}.")
        col = ds.analysis_frame([s.outcome])[s.outcome].dropna().astype(float)
        if s.family == "gamma":
            bad = int(((col <= 0) | ~np.isfinite(col)).sum())
            if bad:
                raise SearchSpaceError(f"Gamma regression needs an outcome > 0; {bad} value(s) of {dn} are not (values "
                                       "are never shifted or transformed).")
        else:
            bad = int(((col < 0) | (col != col.round()) | ~np.isfinite(col)).sum())
            if bad:
                raise SearchSpaceError(f"Count models need whole numbers >= 0; {bad} value(s) of {dn} are not (values "
                                       "are never rounded or shifted).")
            if len(col) and (col == 0).all():
                raise SearchSpaceError(f"Every value of {dn} is 0: no count model is estimable.")
    if s.family == "ordinal" and v.measure is not Measure.ORDINAL:
        raise SearchSpaceError(f"{dn} is {v.measure.value}: ordinal regression needs ordered categories. Approve an "
                               "ordinal level in Dataset Explorer ▸ Measurement Review, or choose multinomial.")
    if s.family == "multinomial" and s.reference is not None and s.reference not in ds.levels(s.outcome):
        raise SearchSpaceError(f"The reference category {s.reference!r} is not a category of {dn}.")


def _check_exposure(ds: Dataset, s: "SearchSettings") -> None:
    """REQ-01 (alpha.6): the exposure of a count search (the same rule as the Analysis Builder's count GLMs): a numeric
    variable, finite and > 0 on every row with an outcome value; a missing exposure on such a row is refused, never
    imputed or dropped silently (filter those rows explicitly)."""
    e = s.exposure
    if s.family not in EXPOSURE_FAMILIES:
        raise SearchSpaceError(f"An exposure (offset) applies to count models (Poisson, NB2, quasi-Poisson) only; "
                               f"{FAMILIES.get(s.family, str(s.family or 'this outcome family')).split(' (')[0]} "
                               "takes none.",
                               capability="amd.exposure.gamma" if s.family == "gamma" else "amd.exposure.family")
    if s.participant:
        raise SearchSpaceError("Exposure offsets are available for single-level count searches only.",
                               capability="amd.exposure.longitudinal")
    if e not in ds.variables:
        raise SearchSpaceError(f"Unknown exposure variable {e!r}.")
    if e == s.outcome or e in s.candidates or e in s.required:
        raise SearchSpaceError("The exposure cannot also be the outcome or a predictor (its coefficient is fixed at 1).")
    v = ds.var(e)
    if v.storage is not Storage.NUMERIC or v.is_categorical:
        raise SearchSpaceError(f"{v.display_name} is not a continuous numeric variable: an exposure must be a positive "
                               "number (time at risk, population, area ...).")
    f = ds.analysis_frame([s.outcome, e])
    has_y = f[s.outcome].notna()
    col = pd.to_numeric(f.loc[has_y, e], errors="coerce").astype(float)
    miss = int(col.isna().sum())
    if miss:
        raise SearchSpaceError(f"Invalid exposure: {miss} row(s) with an outcome value have no {v.display_name}. Exposure "
                               "is never imputed or dropped silently: filter those rows explicitly, or search without "
                               "exposure.")
    bad = int(((col <= 0) | ~np.isfinite(col)).sum())
    if bad:
        raise SearchSpaceError(f"Invalid exposure: {bad} value(s) of {v.display_name} are not finite and > 0.")


def outcome_family(ds: Dataset, outcome: str) -> str:
    v = ds.var(outcome)
    n_values = ds.analysis_frame([outcome])[outcome].dropna().nunique()
    if n_values == 2:
        return "binomial"
    if v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC:
        return "gaussian"
    raise SearchSpaceError(f"{v.display_name} must be continuous (linear models) or have exactly two "
                           "values (logistic models).")


def validate_settings(ds: Dataset, s: SearchSettings) -> str:
    """Raise SearchSpaceError with a user-facing reason; return the model family."""
    ds = view(ds, s)
    if s.participant and s.participant in [s.outcome] + s.candidates + s.required:
        raise SearchSpaceError("The participant ID cannot also be the outcome or a predictor.")
    if s.time and not s.participant:
        raise SearchSpaceError("A time variable needs a participant ID (Study structure: repeated measures).")
    if s.participant:
        _check_longitudinal(ds, s)
    if getattr(s, "exposure", None) and s.participant:     # owner decision 2: refused before any family resolution
        raise SearchSpaceError("Exposure offsets are available for single-level count searches only (no longitudinal "
                               "count-search exposure in v1.4).", capability="amd.exposure.longitudinal")
    family = search_family(ds, s)
    if getattr(s, "exposure", None):
        _check_exposure(ds, s)
    if s.outcome in s.candidates or s.outcome in s.required:
        raise SearchSpaceError("The outcome cannot also be a predictor.")
    overlap = set(s.candidates) & set(s.required)
    if overlap:
        raise SearchSpaceError(f"Variables cannot be both candidates and required: {sorted(overlap)}")
    if len(set(s.candidates)) != len(s.candidates) or len(set(s.required)) != len(s.required):
        raise SearchSpaceError("Duplicate variables in the selection.")
    if 1 + len(s.candidates) + len(s.required) > MAX_VARIABLES:
        raise SearchSpaceError(f"At most {MAX_VARIABLES} variables (outcome included) may be selected.")
    if s.strategy not in STRATEGIES:
        raise SearchSpaceError(f"Unknown search strategy {s.strategy!r}.")
    if s.participant and s.workflow == "structure":
        n_fixed = len(set(s.candidates) | set(s.required) | ({s.time} if s.time_interactions and s.time else set()))
        if n_fixed > MAX_PREDICTORS_LIMIT:
            raise SearchSpaceError(f"The locked fixed part has {n_fixed} distinct predictors (limit "
                                   f"{MAX_PREDICTORS_LIMIT}).")
    structure_run = bool(s.participant) and s.workflow == "structure"     # strategy does not apply
    needs_pair = s.strategy in ("focal", "factorial") and not structure_run
    # workflow B compares covariance structures for ONE locked fixed part: it needs no candidate predictor (UI-56); the
    # fixed part may be time only (time as a required covariate) or intercept only
    if not structure_run and len(s.candidates) < (2 if needs_pair else 1):
        raise SearchSpaceError(("Choose at least two candidate predictors (the focal / factorial strategies need a pair)."
                                if needs_pair else "Choose at least one candidate predictor.")
                               + (" Required covariates (including time) are not candidates: they are in every model."
                                  if s.required else ""))
    if not (1 if s.strategy in ("main", "combinations", "time") or structure_run else 2) <= s.max_predictors \
            <= MAX_PREDICTORS_LIMIT:
        raise SearchSpaceError(f"Maximum predictors per model must be between 2 and {MAX_PREDICTORS_LIMIT}.")
    if s.max_order not in (2, 3):
        raise SearchSpaceError("Interaction order must be 2 or 3.")
    if needs_pair and 2 + len(s.required) > s.max_predictors:
        raise SearchSpaceError("Required covariates leave no room for a two-way interaction "
                               "within the maximum number of predictors.")
    if len(s.required) >= s.max_predictors and s.strategy in ("main", "combinations", "time") and not structure_run:
        raise SearchSpaceError(f"The {len(s.required)} required covariate(s) fill the maximum of {s.max_predictors} "
                               "predictors per model (the maximum counts required + candidate predictors), leaving no "
                               "room for a candidate predictor. Raise the maximum or require fewer covariates.")
    if not structure_run and not 1 <= s.min_predictors <= s.max_predictors:
        raise SearchSpaceError("The minimum number of CANDIDATE predictors per model must be between 1 and the maximum "
                               "(required covariates such as time are added to every model and are not counted in the "
                               "minimum).")
    if not structure_run and s.min_predictors > min(len(s.candidates), _room(s)):
        raise SearchSpaceError(f"No model can have {s.min_predictors} candidate predictors: there are "
                               f"{len(s.candidates)} candidate(s) and room for {_room(s)} beside the "
                               f"{len(s.required)} required covariate(s). Lower the minimum number of candidate "
                               "predictors.")
    if s.covariate_mode not in ("focal", "subsets") or s.mode not in "ABCD" or s.sample not in ("shared", "per_model"):
        raise SearchSpaceError("Invalid search option.")
    if s.correction not in ("BH", "holm", "BY", "bonferroni"):
        raise SearchSpaceError(f"Unknown multiple-testing adjustment {s.correction!r}.")
    if not 0 < s.alpha < 1:
        raise SearchSpaceError("The significance threshold must be between 0 and 1.")
    from ..analysis.models import variable_problem

    for n in [s.outcome] + s.candidates + s.required:
        v = ds.var(n)
        if n != s.outcome and (v.storage is Storage.DATETIME or (not v.is_categorical and v.storage is not Storage.NUMERIC)):
            raise SearchSpaceError(f"{v.display_name} cannot be used as a predictor.")
        why = variable_problem(ds, n)
        if why:
            raise SearchSpaceError(why)
    if count_candidates(s) == 0:
        raise SearchSpaceError(empty_reason(s))
    return family


def empty_reason(s: SearchSettings) -> str:
    """Why these settings define no candidate model, and what to change (UI-50: never an unexplained 'complete')."""
    if s.participant and s.workflow == "structure":
        return "No covariance structure is selected for workflow B: tick at least one structure."
    room = _room(s)
    bits = [f"strategy '{STRATEGIES.get(s.strategy, s.strategy).split(' (')[0]}'", f"{len(s.candidates)} candidate(s)",
            f"maximum {s.max_predictors} predictors per model including {len(s.required)} required (room for {room} "
            "candidate(s))", f"minimum {s.min_predictors} candidate predictor(s)",
            f"interactions up to order {s.max_order}"]
    fixes = []
    if s.strategy in ("combinations", "factorial", "focal", "time") and room < 2:
        fixes.append("raise the maximum predictors (interactions need room for two candidates)")
    if s.strategy == "focal" and s.min_predictors > 2 and s.covariate_mode == "focal" and s.max_order < 3:
        fixes.append("choose 'Subsets' covariate adjustment or three-way interactions (in 'Focal' covariate mode a model "
                     f"has only its focal pair: 2 candidate predictors, below the minimum of {s.min_predictors})")
    if s.strategy == "combinations" and not s.include_main:
        fixes.append("tick 'include main-effects models'")
    if s.min_predictors > min(room, len(s.candidates)):
        fixes.append("lower the minimum number of candidate predictors")
    fixes.append("add candidate predictors or choose 'Main effects only'")
    return ("These settings define no candidate model, so nothing would be searched (" + "; ".join(bits)
            + "). To search: " + ", or ".join(fixes) + ".")


def _check_longitudinal(ds: Dataset, s: "SearchSettings") -> None:
    """ID / time structure checks on the analysed rows (M §8.1)."""
    pid, t = s.participant, s.time
    if t and (t in (s.outcome, pid) or t in s.candidates):
        raise SearchSpaceError("The time variable cannot also be the outcome, the participant ID or a candidate "
                               "predictor (it enters the fixed effects through the time strategy or as a required "
                               "covariate).")
    structs = set(s.structures if s.workflow == "structure" else [s.structure or "ri"])
    if getattr(s, "time_eligible", False):
        if not t or t not in s.required:
            raise SearchSpaceError("'Include time in eligible interactions' needs a time variable entered as a required "
                                   "fixed effect (its main effect is in every model).")
        if s.strategy not in ("combinations", "factorial") or s.workflow == "structure":
            raise SearchSpaceError("'Include time in eligible interactions' applies to the 'All eligible interaction "
                                   "combinations' and 'Full factorial' strategies of workflow A; the 'Time x each "
                                   "predictor' strategy already pairs time with every candidate.")
    if s.strategy == "time" and not t:
        raise SearchSpaceError("The 'Time × each predictor' strategy needs a time variable.")
    if s.strategy == "time" and t in s.required:
        raise SearchSpaceError("With 'Time × each predictor' the time variable is part of every focal interaction "
                               "(with its main effect, by hierarchy) and counts once toward the predictor limit: do not "
                               "also list it as a required covariate.")
    if s.workflow == "structure" and s.time_interactions and not t:
        raise SearchSpaceError("Time interactions need a time variable.")
    if structs & (SLOPE_STRUCTURES | ORDERED_TIME_STRUCTURES) and not t:
        raise SearchSpaceError("Random slopes and residual correlation structures need a time variable.")
    if s.workflow not in ("fixed", "structure") or s.time_type not in ("continuous", "categorical") \
            or getattr(s, "id_policy", "global") not in ("global", "local"):
        raise SearchSpaceError("Invalid longitudinal option.")
    cluster = getattr(s, "cluster", None)
    if getattr(s, "cluster_compare", False) and not (cluster and s.workflow == "structure"):
        raise SearchSpaceError("Comparing structures with and without the cluster is an exploratory option of workflow "
                               "B with a higher-level cluster selected.")
    if cluster:
        from ..analysis.covstruct import GAUSSIAN_STRUCTURES
        from ..analysis.mixed import nesting_problem

        if cluster in [s.outcome, pid] + s.candidates + s.required + ([t] if t else []):
            raise SearchSpaceError("The higher-level cluster is a grouping level, not a predictor: it cannot also be the "
                                   "outcome, the participant ID, time or a predictor.")
        bad = sorted(x for x in structs if x not in GAUSSIAN_STRUCTURES)
        if bad:
            raise SearchSpaceError("A higher-level cluster is supported for Gaussian random-intercept / random-slope "
                                   "models with independent, AR(1) or CAR(1) residuals. Not available: "
                                   + ", ".join(STRUCTURES[x][0] for x in bad if x in STRUCTURES)
                                   + ". Clustered GEE, marginal (mmrm), binary and ordinal mixed models are not part of "
                                     "this release; the cluster is never dropped silently, so remove it or choose a "
                                     "Gaussian structure.")
        why = nesting_problem(ds, pid, cluster, getattr(s, "id_policy", "global"),
                              [s.outcome] + s.candidates + s.required + ([t] if t else []))
        if why:
            raise SearchSpaceError(why)
    cols = list(dict.fromkeys([pid] + ([t] if t else [])))
    f = ds.analysis_frame(cols)
    if f[pid].isna().all():
        raise SearchSpaceError(f"{ds.var(pid).display_name} has no values.")
    n_rows, n_ids = int(f[pid].notna().sum()), int(f[pid].nunique())
    if n_ids >= n_rows:
        raise SearchSpaceError(f"{ds.var(pid).display_name} is unique in every row: there are no repeated "
                               "measurements to model. Choose 'Independent observations' or another ID.")
    if t:
        if ds.var(t).storage is not Storage.NUMERIC:
            raise SearchSpaceError(f"{ds.var(t).display_name} is not numeric: time must have numeric codes.")
        keys = [pid, t] + ([cluster] if cluster and getattr(s, "id_policy", "global") == "local" else [])
        fk = ds.analysis_frame(list(dict.fromkeys(keys))).dropna()
        if structs & ORDERED_TIME_STRUCTURES and fk.duplicated(keys).any():
            ex = fk[fk.duplicated(keys, keep=False)].head(3).itertuples(index=False, name=None)
            raise SearchSpaceError("Some participants have more than one row at the same time point (e.g. "
                                   + "; ".join(", ".join(str(v) for v in e) for e in ex) + "); residual correlation "
                                   "structures and marginal models need one row per participant per occasion.")
        if structs & CAR1_STRUCTURES and (f[t].dropna() < 0).any():
            raise SearchSpaceError("Continuous-time AR(1) needs non-negative elapsed time values.")


def longitudinal_summary(ds: Dataset, s: "SearchSettings") -> dict[str, Any]:
    """Rows, participants, waves and observed outcomes by wave on the analysed rows (M §8.1, §8.6)."""
    from ..analysis.longitudinal_preflight import preflight

    v = view(ds, s)
    rep = preflight(v, s.outcome, s.participant, s.time, s.candidates + [r for r in s.required if r != s.time],
                    cluster=getattr(s, "cluster", None))
    cl = getattr(s, "cluster", None)
    used = [s.outcome] + s.candidates + s.required + [s.participant] + ([s.time] if s.time else []) + ([cl] if cl else [])
    f = v.analysis_frame(list(dict.fromkeys(used))).dropna()
    key = [cl, s.participant] if cl else s.participant          # composite (cluster, ID) participant (V133-STAT-02)
    per = f.groupby(key).size() if len(f) else pd.Series(dtype=int)
    return {"report": rep, "rows": rep.n_records, "participants": rep.n_participants,
            "waves": len(rep.time_points), "complete_rows": len(f), "complete_participants": int(per.size),
            "participants_2plus": int((per >= 2).sum()), "participants_3plus": int((per >= 3).sum())}


# ---- enumeration ------------------------------------------------------------------

def time_eligible(s: SearchSettings) -> bool:
    """Time takes part in the interaction sets (V134-007): opt-in, longitudinal, time required (its main effect is in
    every model), combinations / factorial strategies."""
    return bool(getattr(s, "time_eligible", False) and s.participant and s.time and s.time in s.required
                and s.strategy in ("combinations", "factorial"))


def _iset_vars(s: SearchSettings, sub: tuple[str, ...]) -> tuple[str, ...]:
    return sub + ((s.time,) if time_eligible(s) else ())


def _orders(s: SearchSettings) -> list[int]:
    room = s.max_predictors - len(s.required)
    return [o for o in (2, 3) if o <= s.max_order and o <= room]


def _room(s: SearchSettings) -> int:
    return s.max_predictors - len(s.required)


def _sizes(s: SearchSettings, smallest: int = 1) -> range:
    return range(max(smallest, s.min_predictors), min(_room(s), len(s.candidates)) + 1)


def _block_counts(s: SearchSettings) -> list[tuple[str, int]]:
    from .modelspec import n_interaction_sets

    p = len(s.candidates)
    blocks: list[tuple[str, int]] = []
    if s.participant and s.workflow == "structure":
        return [("structures", len(s.structures) * (2 if _cluster_compare(s) else 1))]
    if s.strategy in ("focal", "factorial", "time") and s.include_main or s.strategy == "main":
        blocks.append(("main", sum(comb(p, k) for k in _sizes(s))))
    if s.strategy == "combinations":
        drop = 0 if s.include_main else 1
        extra = 1 if time_eligible(s) else 0
        blocks.append(("combinations", sum(comb(p, k) * (n_interaction_sets(k + extra, s.max_order) - drop)
                                           for k in _sizes(s))))
    elif s.strategy == "factorial":
        blocks.append(("factorial", sum(comb(p, k) for k in _sizes(s, 1 if time_eligible(s) else 2))))
    elif s.strategy == "focal":
        blocks.append(("focal", _count_focal(s)))
    elif s.strategy == "time":
        blocks.append(("time", _count_time(s)))
    return blocks


def _count_time(s: SearchSettings) -> int:
    p, room = len(s.candidates), _room(s)
    orders = [o for o in (2, 3) if o <= s.max_order and o <= room]
    lo = max(1, s.min_predictors)     # V134-007: the minimum counts candidate predictors (time excluded)
    if s.covariate_mode == "focal":
        return sum(comb(p, o - 1) for o in orders if o - 1 >= lo)
    return sum(comb(p, k - 1) * sum(comb(k - 1, o - 1) for o in orders if o <= k) for k in range(2, room + 1)
               if k - 1 >= lo)


def _enum_time(s: SearchSettings, idx: int, start: int) -> Iterator[Candidate]:
    """Time × predictor focal interactions (M §8.5): focal sets always contain the time variable."""
    names, req, t, room = s.candidates, tuple(s.required), s.time, _room(s)
    orders = [o for o in (2, 3) if o <= s.max_order and o <= room]
    lo = max(1, s.min_predictors)
    if s.covariate_mode == "focal":
        for o in orders:
            if o - 1 < lo:
                continue
            if idx + comb(len(names), o - 1) <= start:      # AUD134-08: skip whole blocks
                idx += comb(len(names), o - 1)
                continue
            for f in combinations(names, o - 1):
                if idx >= start:
                    yield Candidate(idx, (t,) + f, (), req)
                idx += 1
        return
    for k in range(2, room + 1):
        if k - 1 < lo:
            continue
        per = sum(comb(k - 1, o - 1) for o in orders if o <= k)
        if idx + comb(len(names), k - 1) * per <= start:
            idx += comb(len(names), k - 1) * per
            continue
        for rest in combinations(names, k - 1):
            if idx + per <= start:
                idx += per
                continue
            for o in orders:
                if o > k:
                    continue
                for f in combinations(rest, o - 1):
                    if idx >= start:
                        yield Candidate(idx, (t,) + f, tuple(x for x in rest if x not in f), req)
                    idx += 1


def _cluster_compare(s: SearchSettings) -> bool:
    return bool(getattr(s, "cluster", None) and getattr(s, "cluster_compare", False))


def _enum_structures(s: SearchSettings, idx: int, start: int) -> Iterator[Candidate]:
    """Workflow B: one locked fixed part, one candidate per random-effect / covariance structure. With the exploratory
    cluster comparison, each structure is fitted with (first) and without the cluster variance on the same rows and
    composite participants."""
    inter = tuple((s.time, x) for x in s.candidates) if s.time_interactions and s.time else ()
    modes: tuple[bool | None, ...] = (True, False) if _cluster_compare(s) else (None,)
    for st in s.structures:
        for cl in modes:
            if idx >= start:
                yield Candidate(idx, (), tuple(s.candidates), tuple(s.required), "structure", inter, st, cl)
            idx += 1


def count_candidates(s: SearchSettings) -> int:
    return sum(n for _, n in _block_counts(s))


def _focal_min(s: SearchSettings) -> int:
    """AUD134-04: smallest number of candidate predictors of a focal-strategy model (grammar 4). Required covariates are
    never counted; a focal pair has 2 candidates, a triple 3, a subset-mode model its subset size."""
    return max(1, int(s.min_predictors))


def _focal_per_subset(s: SearchSettings, size: int) -> int:
    return sum(comb(size, o) for o in _orders(s)) + (1 if s.all_two_way and size >= 3 else 0)


def _count_focal(s: SearchSettings) -> int:
    p, r = len(s.candidates), len(s.required)
    orders, lo = _orders(s), _focal_min(s)
    if s.covariate_mode == "focal":
        return sum(comb(p, o) for o in orders if o >= lo)
    return sum(comb(p, size) * _focal_per_subset(s, size) for size in range(max(2, lo), s.max_predictors - r + 1))


def enumerate_candidates(s: SearchSettings, start: int = 0) -> Iterator[Candidate]:
    """Deterministic order: the main-effects block (when included), then the strategy's block.
    Resuming from `start` skips whole blocks and subsets by their exact counts."""
    offset = 0
    for name, n in _block_counts(s):
        if start < offset + n:
            gen = {"main": _enum_main, "combinations": _enum_combinations, "factorial": _enum_factorial,
                   "focal": _enum_focal, "time": _enum_time, "structures": _enum_structures}[name]
            yield from gen(s, offset, max(start, offset))
        offset += n


def _enum_main(s: SearchSettings, idx: int, start: int) -> Iterator[Candidate]:
    names, req = s.candidates, tuple(s.required)
    for size in _sizes(s):
        n = comb(len(names), size)
        if idx + n <= start:
            idx += n
            continue
        for sub in combinations(names, size):
            if idx >= start:
                yield Candidate(idx, (), sub, req, "main")
            idx += 1


def _enum_combinations(s: SearchSettings, idx: int, start: int) -> Iterator[Candidate]:
    from .modelspec import interaction_sets, n_interaction_sets

    names, req = s.candidates, tuple(s.required)
    extra = 1 if time_eligible(s) else 0
    for size in _sizes(s):
        per = n_interaction_sets(size + extra, s.max_order) - (0 if s.include_main else 1)
        n = comb(len(names), size) * per
        if idx + n <= start:
            idx += n
            continue
        for sub in combinations(names, size):
            if idx + per <= start:
                idx += per
                continue
            for inter in interaction_sets(_iset_vars(s, sub), s.max_order):
                if not inter and not s.include_main:
                    continue
                if idx >= start:
                    yield Candidate(idx, (), sub, req, "combo" if inter else "main", inter)
                idx += 1


def _factorial_terms(sub: tuple[str, ...], max_order: int) -> tuple[tuple[str, ...], ...]:
    return tuple(c for k in range(2, min(max_order, len(sub)) + 1) for c in combinations(sub, k))


def _enum_factorial(s: SearchSettings, idx: int, start: int) -> Iterator[Candidate]:
    names, req = s.candidates, tuple(s.required)
    for size in _sizes(s, 1 if time_eligible(s) else 2):
        n = comb(len(names), size)
        if idx + n <= start:
            idx += n
            continue
        for sub in combinations(names, size):
            if idx >= start:
                yield Candidate(idx, (), sub, req, "factorial", _factorial_terms(_iset_vars(s, sub), s.max_order))
            idx += 1


def _enum_focal(s: SearchSettings, base: int, start: int) -> Iterator[Candidate]:
    """v1.1 grammar. Focal mode: all pairs, then all triples (lexicographic). Subset mode: by subset
    size, then subset (lexicographic), then focal pairs, then triples."""
    names, req = s.candidates, tuple(s.required)
    orders, lo = _orders(s), _focal_min(s)
    idx = base

    def emit(focal_idx: tuple[int, ...], subset_idx: tuple[int, ...]) -> Candidate:
        return Candidate(idx, tuple(names[i] for i in focal_idx),
                         tuple(names[i] for i in subset_idx if i not in focal_idx), req)

    if s.covariate_mode == "focal":
        for o in orders:
            if o < lo:                      # AUD134-04: fewer candidate predictors than the declared minimum
                continue
            n = comb(len(names), o)
            if idx + n <= start:            # AUD134-08: skip whole blocks by their exact counts
                idx += n
                continue
            for f in combinations(range(len(names)), o):
                if idx >= start:
                    yield emit(f, f)
                idx += 1
        return
    for size in range(max(2, lo), s.max_predictors - len(req) + 1):
        per = _focal_per_subset(s, size)
        if idx + comb(len(names), size) * per <= start:
            idx += comb(len(names), size) * per
            continue
        for subset in combinations(range(len(names)), size):
            if idx + per <= start:
                idx += per
                continue
            for o in orders:
                for f in combinations(subset, o):
                    if idx >= start:
                        yield emit(f, subset)
                    idx += 1
            if s.all_two_way and size >= 3:
                if idx >= start:
                    yield Candidate(idx, tuple(names[i] for i in subset), (), req, "all_two_way")
                idx += 1


# ---- formulas ---------------------------------------------------------------------

def hierarchy(focal: tuple[str, ...]) -> list[tuple[str, ...]]:
    """All non-empty subsets of the focal variables, lower orders first."""
    return [c for k in range(1, len(focal) + 1) for c in combinations(focal, k)]


def _mains(c: Candidate) -> list[tuple[str, ...]]:
    return [(v,) for v in c.covariates]


def model_terms(c: Candidate) -> tuple[list[tuple[str, ...]], list[tuple[str, ...]]]:
    """(full terms, reduced terms of the declared focal test) as tuples of variable names."""
    if c.kind == "structure":
        return full_terms(c), []
    if c.kind in ("main", "combo", "factorial"):
        full = full_terms(c)
        return full, candidate_tests(c)[0]["reduced"]
    if c.kind == "all_two_way":
        mains = [(v,) for v in c.focal]
        req = [(v,) for v in c.required]
        return mains + list(combinations(c.focal, 2)) + req, mains + req
    full = hierarchy(c.focal) + [(v,) for v in c.covariates + c.required]
    reduced = [t for t in full if t != c.focal]
    return full, reduced


def full_terms(c: Candidate) -> list[tuple[str, ...]]:
    if c.kind == "structure":
        mains = _mains(c) + [(v,) for v in c.required]
        extra = [(t[0],) for t in c.inter[:1] if (t[0],) not in mains]     # time main effect for time x X
        return mains + extra + list(c.inter)
    if c.kind in ("main", "combo", "factorial"):
        return _mains(c) + list(c.inter) + [(v,) for v in c.required]
    return model_terms(c)[0]


def candidate_tests(c: Candidate) -> list[dict[str, Any]]:
    """The typed hypotheses a candidate tests, the declared focal test first. Each is a nested
    comparison of the full model with `reduced` (= full minus `drop`). Main effects of variables
    in an interaction are not tested (marginality); interaction terms contained in a higher-order
    term are not dropped alone (hierarchy)."""
    full = full_terms(c)
    req = [(v,) for v in c.required]
    if c.kind == "structure":
        return []          # structures are compared with each other after the run, never by a focal p-value
    if c.kind == "focal":
        return [{"id": 0, "type": "focal_interaction", "drop": [c.focal], "reduced": model_terms(c)[1]}]
    if c.kind == "all_two_way":
        return [{"id": 0, "type": "joint_interaction", "drop": list(combinations(c.focal, 2)),
                 "reduced": model_terms(c)[1]}]
    tests: list[dict[str, Any]] = []
    inter = list(c.inter)
    mains = _mains(c)
    if inter:
        top = [t for t in inter if not any(set(t) < set(u) for u in inter)]
        if len(inter) > 1:
            tests.append({"type": "joint_interaction", "drop": inter, "reduced": mains + req})
        for t in top:
            tests.append({"type": "interaction_term", "drop": [t], "reduced": [u for u in full if u != t]})
    tests.append({"type": "overall", "drop": mains + inter, "reduced": req})
    if not inter and len(mains) > 1:
        for m in mains:
            tests.append({"type": "main_term", "drop": [m], "reduced": [u for u in full if u != m]})
    for i, t in enumerate(tests):
        t["id"] = i
    return tests


def model_type(c: Candidate) -> str:
    if c.kind == "structure":
        return "Covariance structure: " + STRUCTURES[c.structure][0].split(" — ")[0] + (
            " (without the cluster — exploratory)" if c.clustered is False else "")
    if c.kind == "focal":
        return MODEL_TYPES["focal_cov" if c.covariates else "focal"]
    if c.kind == "all_two_way":
        return MODEL_TYPES["all_two_way"]
    if c.kind == "factorial":
        return MODEL_TYPES["factorial"]
    n = len(c.inter)
    return MODEL_TYPES["main" if n == 0 else "one" if n == 1 else "multi"]


def candidate_key(c: Candidate) -> str:
    if c.kind == "structure":
        from .modelspec import canonical_key

        return f"structure:{c.structure}{'@nocluster' if c.clustered is False else ''}|{canonical_key(full_terms(c))}"
    if c.kind in ("main", "combo", "factorial"):
        from .modelspec import canonical_key

        return f"{c.kind}|{canonical_key(full_terms(c))}"
    full, _ = model_terms(c)
    terms = sorted(":".join(sorted(t)) for t in full)
    prefix = "ALL2|" if c.kind == "all_two_way" else ""
    return f"{prefix}{':'.join(sorted(c.focal))}|{'+'.join(terms)}"


def display_formula(ds: Dataset, outcome: str, c: Candidate) -> str:
    dn = lambda n: ds.var(n).display_name  # noqa: E731
    if c.kind == "structure":
        from .modelspec import display

        return display(full_terms(c), dn(outcome), dn, order=list(c.covariates) + list(c.required))
    if c.kind in ("main", "combo", "factorial"):
        from .modelspec import display

        body = display(_mains(c) + list(c.inter), dn(outcome), dn, order=list(c.covariates),
                       extra=[dn(v) for v in c.required])
        return body
    if c.kind == "all_two_way":
        parts = ["(" + " + ".join(dn(v) for v in c.focal) + ")^2"] + [dn(v) for v in c.required]
        return f"{dn(outcome)} ~ {' + '.join(parts)}"
    parts = [" * ".join(dn(v) for v in c.focal)] + [dn(v) for v in c.covariates + c.required]
    return f"{dn(outcome)} ~ {' + '.join(parts)}"


def term_label(ds: Dataset, t: tuple[str, ...]) -> str:
    return " × ".join(ds.var(v).display_name for v in t)


def test_label(ds: Dataset, c: Candidate, t: dict[str, Any]) -> str:
    """What one hypothesis tests, in words."""
    if t["type"] in ("focal_interaction", "interaction_term", "main_term"):
        return term_label(ds, t["drop"][0])
    if t["type"] == "joint_interaction":
        return "all interactions jointly: " + ", ".join(term_label(ds, d) for d in t["drop"])
    base = ", ".join(ds.var(v).display_name for v in c.required)
    return "whole model vs " + (f"required covariates only ({base})" if base else "intercept only")


def focal_label(ds: Dataset, c: Candidate) -> str:
    if c.kind == "structure":
        return STRUCTURES[c.structure][0] + (" — without the cluster (exploratory)" if c.clustered is False else "")
    if c.kind == "all_two_way":
        return "all two-way: " + ", ".join(ds.var(v).display_name for v in c.focal)
    if c.kind in ("main", "combo", "factorial"):
        if not c.inter:
            return "main effects: " + ", ".join(ds.var(v).display_name for v in c.covariates)
        if c.kind == "factorial":
            return "full factorial: " + " × ".join(ds.var(v).display_name for v in c.covariates)
        return ", ".join(term_label(ds, t) for t in c.inter)
    return " × ".join(ds.var(v).display_name for v in c.focal)


def random_part(ds: Dataset, s: SearchSettings, structure: str | None = None, clustered: bool | None = None) -> str:
    """The grouping / covariance part of a longitudinal model, in R notation with display names."""
    if not s.participant:
        return ""
    g = ds.var(s.participant).display_name
    t = ds.var(s.time).display_name if s.time else "time"
    st = structure or s.structure or "ri"
    cluster = getattr(s, "cluster", None)
    from ..analysis.covstruct import GAUSSIAN_STRUCTURES

    if st in GAUSSIAN_STRUCTURES:
        rnd, res, eng = GAUSSIAN_STRUCTURES[st]
        cl = ds.var(cluster).display_name if cluster and clustered is not False else None
        if cluster and clustered is False:      # V133-UI-04: exploratory fit without the cluster keeps composite IDs
            g = f"{ds.var(cluster).display_name}:{g} (composite participant key)"
        if eng == "lme4" and res == "independent":
            blk = {"ri": f"(1 | {g})", "diag": f"(1 + {t} || {g})", "rs": f"(1 + {t} | {g})"}[rnd]
            return (f"(1 | {cl}) + " if cl else "") + blk
        grp = f"{cl}/{g}" if cl else g
        rr = {"ri": f"~1 | {grp}", "diag": (f"list({cl} = pdDiag(~1), {g} = pdDiag(~1 + {t}))" if cl else
                                            f"list({g} = pdDiag(~1 + {t}))"),
              "rs": (f"list({cl} = pdDiag(~1), {g} = pdSymm(~1 + {t}))" if cl else f"~1 + {t} | {g}")}[rnd]
        cor = {"independent": "", "ar1": f", corAR1(~ occasion | {grp})", "car1": f", corCAR1(~ {t} | {grp})"}[res]
        return f"random = {rr}{cor}"
    return {"ri": f"(1 | {g})", "rs": f"(1 + {t} | {g})", "rs_uncorr": f"(1 + {t} || {g})",
            "nlme_ri": f"random = ~1 | {g}", "nlme_rs": f"random = ~1 + {t} | {g}",
            "ar1": f"random = ~1 | {g}, corAR1(~ occasion | {g})", "car1": f"random = ~1 | {g}, corCAR1(~ {t} | {g})",
            "mmrm_us": f"us({t} | {g})", "mmrm_cs": f"cs({t} | {g})", "mmrm_ar1": f"ar1({t} | {g})",
            "glmer_ri": f"(1 | {g})", "glmer_rs": f"(1 + {t} | {g})", "clmm_ri": f"(1 | {g})",
            "clmm_rs": f"(1 + {t} | {g})", "gee_exch": f"GEE id = {g}, exchangeable",
            "gee_ar1": f"GEE id = {g}, AR(1)", "gee_ind": f"GEE id = {g}, independence"}.get(st, "")


def shared_sample_size(ds: Dataset, s: SearchSettings) -> int:
    ds = view(ds, s)
    frame = ds.analysis_frame([s.outcome] + s.candidates + s.required)
    return int(frame.notna().all(axis=1).sum())


def dependence_warning(ds: Dataset, s: SearchSettings) -> str:
    """Repeated rows per participant (ID role) in the analysed sample violate independence."""
    from ..core.variables import Role

    ids = [v.name for v in ds.variables.values() if v.role is Role.ID]
    if not ids or s.participant:
        return ""  # mixed-model searches model the repeated measurements
    used = [s.outcome] + s.candidates + s.required
    frame = ds.analysis_frame(list(dict.fromkeys(used + ids[:1]))).dropna(subset=used)
    n_rows, n_ids = len(frame), frame[ids[0]].nunique()
    if n_ids >= n_rows:
        return ""
    return (f"The {n_rows:,} rows come from only {n_ids:,} participants ({ds.var(ids[0]).display_name}). "
            "Rows are not independent, so every p-value in this search is too small and false discoveries "
            "will be more common. Choose the participant ID under 'Repeated measures' to fit mixed models, "
            "or filter to one row per participant (e.g. one wave).")


def describe_space(ds: Dataset, s: SearchSettings) -> dict[str, Any]:
    family = validate_settings(ds, s)
    ds = view(ds, s)
    total = count_candidates(s)
    warnings = []
    if total >= LARGE_SEARCH:
        warnings.append(f"{total:,} candidate models: an exhaustive search will take a long time. "
                        "Consider fewer candidates, a smaller maximum, two-way interactions only, or the "
                        "single-focal-interaction strategy.")
    n_shared = shared_sample_size(ds, s)
    n_all = len(ds.analysis_frame([s.outcome]))
    if s.sample == "shared" and n_shared < 0.5 * n_all:
        warnings.append(f"The shared complete-case sample keeps only {n_shared:,} of {n_all:,} rows.")
    dep = dependence_warning(ds, s)
    if dep:
        warnings.append(dep)
    budget = s.max_models
    if s.mode in "CD" and budget is not None and budget < total:
        warnings.append(f"The model budget ({budget:,}) is smaller than the search space: the run "
                        "will be labelled partial.")
    if family in ("ordinal", "multinomial"):
        k = len(ds.analysis_frame([s.outcome])[s.outcome].dropna().unique())
        warnings.append(f"{FAMILIES[family].split(' (')[0]}: each model estimates "
                        + ("one coefficient per term plus " + str(k - 1) + " thresholds" if family == "ordinal" else
                           f"{k - 1} coefficients per term (one per non-reference category)")
                        + "; the parameter limit applies to the total, so fewer predictors fit.")
    return {"family": family, "total": total, "n_shared": n_shared, "n_rows": n_all, "warnings": warnings,
            "coding": coding(ds, s, family), "blocks": _block_counts(s), "fits": estimate_fits(s, total),
            # AUD134-10: an estimate is not a bound; the conservative uncached maximum is reported beside it
            "fits_bound": total * max_candidate_fits(s)}


def estimate_fits(s: SearchSettings, total: int, sample: int = 2000) -> int:
    """ESTIMATE (not a bound, AUD134-10) of R model fits: each candidate's full model plus one reduced model per planned
    test, averaged over the first `sample` candidates (early candidates are the simplest, so this can be low; reduced
    fits shared between candidates are cached, so the real number can also be lower). See `max_candidate_fits`."""
    from itertools import islice

    first = list(islice(enumerate_candidates(s), sample))
    if not first:
        return 0
    per = sum(1 + len(candidate_tests(c)) for c in first) / len(first)
    return int(round(per * total))


def candidate_fits(c: Candidate) -> int:
    """Uncached model fits of one candidate (AUD134-10): its full model plus one reduced model per planned test."""
    return 1 + len(candidate_tests(c))


def max_candidate_fits(s: SearchSettings) -> int:
    """Analytic upper bound of `candidate_fits` over every candidate the grammar can produce (no enumeration)."""
    if s.participant and s.workflow == "structure":
        return 1
    k = max(0, min(_room(s), len(s.candidates)))
    mains = 2 + k if k > 1 else 2                     # overall + one test per main effect (main-effects-only model)
    blocks = [mains] if (s.include_main or s.strategy == "main") else []
    if s.strategy in ("focal", "time"):
        blocks.append(2)                              # one focal (or joint all-two-way) test
    if s.strategy in ("combinations", "factorial"):
        v = k + (1 if time_eligible(s) else 0)
        inter = sum(comb(v, o) for o in range(2, min(s.max_order, v) + 1))
        blocks.append(1 + 1 + inter + 1)              # full + joint + every top-level term + overall
        blocks.append(mains)
    return max(blocks or [2])


def binomial_levels(ds: Dataset, s: SearchSettings) -> tuple[Any, Any]:
    """(event, reference) codes. Default event = the second category in R's level order
    (after a reference level is moved first), exactly as in v1.0."""
    v = ds.var(s.outcome)
    observed = set(ds.analysis_frame([s.outcome])[s.outcome].dropna().unique().tolist())
    if v.is_categorical:
        levels = [c for c in ds.levels(s.outcome) if c in observed]
        if v.reference_level in levels:
            levels = [v.reference_level] + [c for c in levels if c != v.reference_level]
    else:
        levels = sorted(observed)
    event = s.event if s.event is not None else levels[1]
    return event, next(c for c in levels if c != event)


def coding(ds: Dataset, s: SearchSettings, family: str) -> dict[str, Any]:
    """How the outcome and predictors are coded in this search (§10.4), recorded with the run.
    `ds` must be the search view."""
    from ..analysis.measurement import treatment_records

    v = ds.var(s.outcome)
    base = {"lmm": "gaussian", "glmm": "binomial", "clmm": "ordinal", "gee": s.family or "gaussian"}.get(family, family)
    fam_label = FAMILIES.get(base, base)
    if s.participant:
        fam_label = f"{LONG_FAMILIES.get(family, family)}; outcome: {FAMILIES.get(base, base).split(' (')[0]}"
    out: dict[str, Any] = {"family": fam_label,
                           "focal_test": ("none: the fixed part (time and any chosen interactions) is locked; "
                                          "covariance structures are compared on common rows by REML AIC / BIC and "
                                          "boundary-aware likelihood-ratio tests where nested (no focal interaction "
                                          "test)" if s.participant and s.workflow == "structure"
                                          else FOCAL_TESTS.get(family, "")),
                           "outcome": v.display_name, "outcome_level": v.measure.value,
                           "predictor_coding": "categorical predictors: treatment (dummy) contrasts against the "
                                               "reference category (first category unless one is set)",
                           "treatments": [r["description"] for r in treatment_records(ds)]}
    if getattr(s, "exposure", None) and family in EXPOSURE_FAMILIES:     # REQ-01 (alpha.6); absent otherwise
        out["exposure"] = (f"offset(log({ds.var(s.exposure).display_name})) in every model, coefficient fixed at 1: "
                           "exp(B) = rate ratio (counts per unit of exposure)")
    if s.participant:
        out["structure"] = (", ".join(STRUCTURES[x][0] for x in s.structures) if s.workflow == "structure"
                            else STRUCTURES[s.structure or "ri"][0])
        out["participant"] = ds.var(s.participant).display_name
        if getattr(s, "cluster", None):
            out["cluster"] = (f"{ds.var(s.cluster).display_name} (participants nested in it; random intercept; "
                              + ("locked in every model" if not getattr(s, "cluster_compare", False) else
                                 "exploratory: each structure also fitted without it") + ")")
            out["participant_key"] = ("(cluster, ID): IDs numbered within each cluster" if s.id_policy == "local"
                                      else "ID unique across clusters (checked: each ID in one cluster)")
        if s.time:
            out["time"] = f"{ds.var(s.time).display_name} ({s.time_type})"
        out["workflow"] = ("B: random-effect / covariance-structure comparison (fixed part locked; REML for Gaussian)"
                           if s.workflow == "structure" else "A: fixed-effect discovery (structure locked; ML fits)")
        if family == "gee":
            out["estimand"] = "population-average (marginal) effects; robust sandwich standard errors"
        elif family in ("glmm", "clmm"):
            out["estimand"] = "subject-specific (conditional on the random effects) effects"
    if base == "binomial":
        event, ref = binomial_levels(ds, s)
        out["event"] = ds.level_label(s.outcome, event)
        out["reference"] = ds.level_label(s.outcome, ref)
        out["event_source"] = "chosen by the user" if s.event is not None else "second category (default)"
    elif base == "ordinal":
        out["ordering"] = [ds.level_label(s.outcome, c) for c in ds.levels(s.outcome)]
        if v.coding_direction:
            out["direction"] = v.coding_direction
    elif family == "multinomial":
        ref = s.reference if s.reference is not None else ds.levels(s.outcome)[0]
        out["reference"] = ds.level_label(s.outcome, ref)
    if any(t.get("variable") == s.outcome for t in s.treatments):
        out["outcome_treatment"] = next(r["description"] for r in treatment_records(ds) if r["variable"] == s.outcome)
    return out
