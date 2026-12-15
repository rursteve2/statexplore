"""Mixed-effects and longitudinal models (§9.6, §9.7, §15).

One default engine per covariance structure, recorded with every result:
  independent residuals  -> lme4/lmerTest (Satterthwaite df)
  AR(1) / CAR(1)         -> nlme::lme (random effects + residual correlation)
  unstructured           -> mmrm (marginal model, no random effects)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from ..core.dataset import Dataset
from ..core.schema import AnalysisResult, Status
from ..core.variables import Measure, Storage
from ..rbridge.codegen import factor_label, alias, level_labels, r_num, r_str, r_vec
from .covstruct import MIXED_R_HELPERS, MIXED_RANDOM
from .session import RSession

TIME_TYPES = {"continuous": "Continuous (linear)", "quadratic": "Continuous (quadratic)",
              "categorical": "Categorical (one mean per occasion)"}
RANDOM = {"intercept": "Random intercept", "slope": "Random intercept + time slope (correlated)",
          "slope_uncorrelated": "Random intercept + time slope (uncorrelated)", "none": "None (marginal model)"}
RESIDUAL = {"independent": "Independent", "ar1": "AR(1) — observed-occasion index (gaps compressed)",
            "car1": "Continuous-time AR(1) — actual time values", "unstructured": "Unstructured (marginal, mmrm)"}
INTERACTIONS = {"none": "None", "time": "Time × each predictor", "all": "All two-way",
                "custom": "Custom (the individual terms listed below)"}
FAMILIES = {"gaussian": "Gaussian (continuous)", "binomial": "Binary logistic", "ordinal": "Ordinal logistic (cumulative logit)",
            "multinomial": "Multinomial nominal (baseline-category logit)"}
ESTIMATORS = {"mixed": "Mixed-effects model (subject-specific)", "gee": "GEE (population-average, geepack)"}
INFERENCE = {"satterthwaite": "Satterthwaite df (lmerTest; default)", "kenward_roger": "Kenward-Roger df (lmerTest + pbkrtest; REML)",
             "lrt": "Likelihood-ratio tests (ML refits)"}
GEE_CORSTR = {"exchangeable": "Exchangeable", "ar1": "AR(1) (occasion order)", "independence": "Independence",
              "unstructured": "Unstructured"}
ENGINE_TITLES = {
    "lme4": "Linear mixed model", "nlme": "Linear mixed model with residual autocorrelation",
    "mmrm": "Marginal repeated-measures model (unstructured)",
    "glmer": "Binary logistic mixed model (lme4::glmer)", "clmm": "Ordinal logistic mixed model (ordinal::clmm)",
    "mblogit": "Multinomial logistic mixed model (mclogit::mblogit, PQL)",
    "geepack": "Generalized estimating equations (geepack::geeglm)",
}
ENGINE_PACKAGES = {"lme4": ["lme4", "lmerTest", "performance"], "nlme": ["nlme", "performance"], "mmrm": ["mmrm", "car"],
                   "glmer": ["lme4", "MASS"], "clmm": ["ordinal"], "mblogit": ["mclogit"], "geepack": ["geepack"]}


class MixedInputError(ValueError):
    pass


ID_POLICIES = {"global": "Participant IDs are unique across clusters (each ID belongs to one cluster)",
               "local": "Participant IDs are numbered within each cluster (the same ID in two clusters = two people)"}


def nesting_problem(ds: Dataset, pid: str, cluster: str, policy: str, model_vars: list[str]) -> str:
    """Why participants cannot be nested in clusters on the analysed rows ('' = fine). Rows with a missing cluster are
    excluded (never a group of their own). Global policy: an ID seen in two clusters is ambiguous (a mover or reused
    numbering) and is refused; local policy: (cluster, ID) is the participant."""
    if cluster == pid:
        return "The higher-level cluster cannot also be the participant ID."
    cols = list(dict.fromkeys([pid, cluster] + [v for v in model_vars if v]))
    f = ds.analysis_frame(cols).dropna()
    if f.empty:
        return "No rows are complete on the model variables, participant ID and cluster."
    if policy == "global":
        k = f.groupby(pid)[cluster].nunique()
        bad = k[k > 1]
        if len(bad):
            ex = ", ".join(str(x) for x in bad.index[:5])
            return (f"{len(bad)} participant ID(s) occur in more than one {ds.var(cluster).display_name} (e.g. {ex}). "
                    "Either the IDs are numbered within each cluster — choose 'IDs are numbered within each cluster' "
                    "so (cluster, ID) identifies a participant — or participants move between clusters (crossed / "
                    "multiple membership), which this release does not support.")
    if f[cluster].nunique() < 2:
        return f"{ds.var(cluster).display_name} has fewer than 2 observed clusters on the analysed rows."
    return ""


STRUCTURE_SPECS = {   # discovery structure -> Mixed workspace settings (None: not available here)
    "ri": dict(random="intercept"), "rs": dict(random="slope"), "rs_uncorr": dict(random="slope_uncorrelated"),
    "nlme_ri": dict(random="intercept", force_nlme=True), "nlme_rs": dict(random="slope", force_nlme=True),
    "ar1": dict(random="intercept", residual="ar1"), "car1": dict(random="intercept", residual="car1"),
    "nlme_diag": dict(random="slope_uncorrelated", force_nlme=True),
    "diag_ar1": dict(random="slope_uncorrelated", residual="ar1"), "rs_ar1": dict(random="slope", residual="ar1"),
    "diag_car1": dict(random="slope_uncorrelated", residual="car1"), "rs_car1": dict(random="slope", residual="car1"),
    "mmrm_us": dict(random="none", residual="unstructured"), "mmrm_cs": None, "mmrm_ar1": None,
    "glmer_ri": dict(random="intercept"), "glmer_rs": dict(random="slope"),
    "clmm_ri": dict(random="intercept"), "clmm_rs": dict(random="slope"),
    # GEE has no random part (W0-D05: the MixedSpec default random = "intercept" must not ride along)
    "gee_exch": dict(estimator="gee", gee_corstr="exchangeable", random="none"),
    "gee_ar1": dict(estimator="gee", gee_corstr="ar1", random="none"),
    "gee_ind": dict(estimator="gee", gee_corstr="independence", random="none"),
}


def spec_from_discovery(run: Any, row: dict[str, Any]) -> "MixedSpec":
    """The exact model of a longitudinal discovery candidate for the Mixed workspace, built from its
    ModelDescriptor (P0-01): same formula, structure, estimator (ML for workflow A, REML for workflow B
    Gaussian structure comparisons), coding and shared sample. The refit is checked against the search's
    n / log-likelihood / AIC when it runs; a structure the workspace cannot represent is refused with a reason."""
    from ..discovery.space import STRUCTURES
    from .descriptor import TransferError, from_discovery

    s = run.settings
    try:
        d = from_discovery(run, row)
    except TransferError as e:
        raise MixedInputError(str(e)) from None
    st = d.structure
    label = STRUCTURES.get(st, (st,))[0]
    extra = STRUCTURE_SPECS.get(st)
    if extra is None:
        raise MixedInputError(f"The Mixed workspace cannot fit this candidate's structure ({label}; {d.engine}). "
                              "It was not replaced by another model: the search result stays available, and View "
                              "candidate code reproduces the exact fit.")
    if st == "mmrm_us" and s.time_type != "categorical":
        raise MixedInputError("This candidate uses an unstructured covariance over occasions with continuous time in "
                              "the fixed part; the Mixed workspace's unstructured model needs categorical time, so it "
                              "cannot refit the same model. View candidate code reproduces the exact fit.")
    terms = [list(t) for t in d.terms]
    preds = list(dict.fromkeys(v for t in terms for v in t if v != s.time))
    fam = s.family or "gaussian"
    method = "REML" if d.estimation == "REML" else "ML"
    est_text = d.estimation if fam_is_gee(d) else method      # STAT-27: GEE is not an ML fit
    cluster = getattr(s, "cluster", None)
    spec = MixedSpec(outcome=s.outcome, id=s.participant, time=s.time, time_type=s.time_type, predictors=preds,
                     cluster=cluster, id_policy=getattr(s, "id_policy", "global"),
                     cluster_random=bool(cluster) and d.clustered,
                     interactions="none", method=method, family=fam, event=s.event, reference=s.reference,
                     treatments=[dict(t) for t in s.treatments], terms=terms,
                     max_fixed=max(6, len(preds) + (1 if s.time else 0)),
                     sample_vars=[v for v in d.sample_vars if v not in [s.outcome, s.participant, s.time, cluster] + preds],
                     descriptor=d.to_dict(),
                     source=f"{d.source} (refitted here with the same formula, structure {label}, {est_text} "
                            "estimation, coding and rows)", **extra)
    # inference the model's engine supports (P1-01): term LR tests on ML lme4 fits; nlme / mmrm report their own df
    spec.inference = "lrt" if spec.engine == "lme4" and method == "ML" and fam == "gaussian" else "satterthwaite"
    spec.origin = origin_dict(spec)
    return spec


def origin_dict(s: MixedSpec) -> dict[str, Any]:
    """The immutable origin record of a model (its own spec without lineage fields)."""
    return {k: v for k, v in s.to_dict().items() if k != "origin"}


def fam_is_gee(d: Any) -> bool:
    return getattr(d, "family", "") == "gee" or str(getattr(d, "estimation", "")).startswith("GEE")


@dataclass
class MixedSpec:
    outcome: str
    id: str
    time: str | None = None
    time_type: str = "continuous"
    predictors: list[str] = field(default_factory=list)
    interactions: str = "time"
    random: str = "intercept"
    residual: str = "independent"
    cluster: str | None = None          # higher-level grouping; participants nested within clusters
    method: str = "REML"
    conf: float = 0.95
    n_trajectories: int = 40
    seed: int = 20261121
    force_nlme: bool = False            # comparisons of residual structures fit every variant in nlme
    treatments: list[dict[str, Any]] = field(default_factory=list)   # analysis-specific encodings (v1.1)
    # ---- v1.1 (§11): outcome family, estimator and inference ----
    family: str = "gaussian"            # gaussian | binomial | ordinal | multinomial
    estimator: str = "mixed"            # mixed (subject-specific) | gee (population-average, geepack)
    inference: str = "satterthwaite"    # Gaussian lme4: satterthwaite | kenward_roger | lrt
    event: Any = None                   # binomial: event category code (None = second category)
    reference: Any = None               # multinomial: baseline category code (None = first category)
    nagq: int = 1                       # GLMM: 1 = Laplace; > 1 = adaptive Gauss-Hermite (one random intercept)
    gee_corstr: str = "exchangeable"    # GEE working correlation
    # ---- v1.2: exact fixed terms (a discovery candidate refitted here); overrides `interactions` ----
    terms: list[list[str]] | None = None
    source: str = ""                    # e.g. "discovery run abc #12 (refit)"
    max_fixed: int = 6                  # complexity limit: distinct fixed-effect predictors incl. time (M §10)
    # ---- v1.3: identity of a transferred model ----
    sample_vars: list[str] = field(default_factory=list)   # extra variables defining a shared complete-case sample
    descriptor: dict[str, Any] | None = None               # origin ModelDescriptor (refit is verified against it)
    # ---- v1.3.2: participant identity within a higher-level cluster (04) ----
    id_policy: str = "global"           # global: IDs unique across clusters | local: IDs numbered within each cluster
    cluster_random: bool = True         # False: keep composite (cluster, ID) participants but no cluster variance
                                        # (an exploratory workflow-B candidate fitted without the cluster)
    # ---- v1.3.3: lineage (01 §1-2). The immutable origin spec of a transferred model; a refit whose fit-relevant
    # fields differ from it is a *modified* model (diff shown, never "verified"); equal -> verified against the origin.
    origin: dict[str, Any] | None = None
    # ---- alpha.5 (AUD19-04): ordinary polynomial time centred at the mean analysed time (numeric time only). The fixed
    # time terms become (time - c) and (time - c)^2 - an exact reparametrization of the raw polynomial (same fitted
    # values and likelihood) whose design is well conditioned; c is computed from the analysed rows and saved with the
    # result and in the script. False = raw time (every result before alpha.5, and transferred models).
    centre_time: bool = False
    # ---- v1.6.0 (L01-L05, workstream E): a structured model (analysis.model_builder.StructuredModel.to_dict()).
    # None = the inherited participant / time model above (unchanged). When set, the model is fitted by
    # analysis.mixed_struct from this structure alone (fixed terms, random blocks, family / link, approximation,
    # offset, method, inference); `outcome` / `id` mirror its outcome and first grouping factor for display only.
    # Workstreams F/G extend the structure (StructuredModel fields), not this dataclass.
    structured: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if d["structured"] is None:          # inherited specifications keep their exact stored layout
            del d["structured"]
        return d

    @property
    def model(self):
        """The StructuredModel of a v1.6.0 structured specification (None for inherited specifications)."""
        if self.structured is None:
            return None
        from .model_builder import StructuredModel
        return StructuredModel.from_dict(self.structured)

    @classmethod
    def from_model(cls, m: Any, **kw: Any) -> "MixedSpec":
        """A MixedSpec carrying a StructuredModel (L01)."""
        g = m.random[0].group if m.random else (m.outcome,)
        return cls(outcome=m.outcome, id=g[-1], method=m.method or "REML", structured=m.to_dict(), **kw)

    @property
    def engine(self) -> str:
        if self.structured is not None:
            return self.model.selected_engine()
        if self.estimator == "gee":
            return "geepack"
        if self.family != "gaussian":
            return {"binomial": "glmer", "ordinal": "clmm", "multinomial": "mblogit"}[self.family]
        if self.residual == "unstructured":
            return "mmrm"
        if self.residual in ("ar1", "car1") or self.force_nlme:
            return "nlme"
        return "lme4"


def view(ds: Dataset, s: MixedSpec) -> Dataset:
    """The dataset as this model sees it (analysis-specific treatments applied)."""
    from .measurement import TreatmentError, apply_treatments, as_treatments

    try:
        return apply_treatments(ds, as_treatments(s.treatments))
    except TreatmentError as e:
        raise MixedInputError(str(e)) from None


def _validate_family(ds: Dataset, s: MixedSpec) -> None:
    """Model-family-specific outcome and structure rules (§11), replacing v1.0's continuous-only rule."""
    v = ds.var(s.outcome)
    dn = v.display_name
    k = ds.analysis_frame([s.outcome])[s.outcome].dropna().nunique()
    if s.family not in FAMILIES or s.estimator not in ESTIMATORS or s.inference not in INFERENCE:
        raise MixedInputError("Invalid option.")
    if s.family == "gaussian":
        if not (v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC):
            hint = (f" It is {v.measure.value}: choose the ordinal or multinomial family, or tick \"Treat {dn} as "
                    "continuous for this analysis\" to model its numeric codes." if v.is_categorical else "")
            raise MixedInputError(f"A Gaussian model needs a continuous outcome.{hint}")
    elif s.family == "binomial":
        if k != 2:
            raise MixedInputError(f"Binary logistic models need exactly two outcome values; {dn} has {k}.")
        if s.event is not None and s.event not in ds.levels(s.outcome):
            raise MixedInputError(f"{s.event!r} is not a value of {dn}.")
    else:
        if not v.is_categorical or k < 3:
            raise MixedInputError(f"{FAMILIES[s.family]} models need a categorical outcome with 3+ categories.")
        if s.family == "ordinal" and v.measure is not Measure.ORDINAL:
            raise MixedInputError(f"{dn} is {v.measure.value}: ordinal models need ordered categories (approve an ordinal "
                                  "level in Dataset Explorer ▸ Measurement Review), or choose the multinomial family.")
        if s.family == "multinomial" and s.reference is not None and s.reference not in ds.levels(s.outcome):
            raise MixedInputError(f"{s.reference!r} is not a category of {dn}.")
    if s.estimator == "gee":
        if s.family not in ("gaussian", "binomial"):
            raise MixedInputError("GEE is available for continuous and binary outcomes.")
        if s.random != "none" or s.residual != "independent":   # W0-D05: never record a structure geepack ignores
            raise MixedInputError("GEE has no random effects and no residual-correlation structure (it is a "
                                  "population-average model); choose its working correlation instead.")
        if s.gee_corstr not in GEE_CORSTR:
            raise MixedInputError("Invalid working correlation.")
        if s.gee_corstr in ("ar1", "unstructured") and not s.time:
            raise MixedInputError("AR(1) and unstructured working correlations need a time variable (occasion order).")
        if s.cluster:
            raise MixedInputError("GEE here clusters on participants only; remove the higher-level cluster.")
        return
    if s.family != "gaussian":
        if s.residual != "independent":
            raise MixedInputError("Residual correlation structures (AR(1), unstructured) belong to Gaussian models. "
                                  f"{FAMILIES[s.family]} mixed models use random effects only; for serial dependence in "
                                  "a binary outcome consider GEE with an AR(1) working correlation.")
        if s.random == "none":
            raise MixedInputError("A mixed model needs at least a random intercept (or choose GEE).")
        if s.family == "multinomial" and (s.random != "intercept" or s.cluster):
            raise MixedInputError("Multinomial mixed models (mclogit::mblogit) are supported with a random intercept per "
                                  "participant only (no random slopes, no higher-level cluster).")
        if s.nagq > 1 and (s.random != "intercept" or s.cluster or s.family == "multinomial"):
            raise MixedInputError("Adaptive Gauss-Hermite quadrature (nAGQ > 1) needs a single random intercept; use "
                                  "the Laplace approximation (nAGQ = 1) for this structure.")
        if s.inference != "satterthwaite":
            raise MixedInputError("Satterthwaite / Kenward-Roger denominator df and the inference option apply to "
                                  "Gaussian lme4 models only; GLMMs report Wald z tests and likelihood-ratio term tests.")
    elif s.inference != "satterthwaite":
        if s.engine != "lme4":
            raise MixedInputError("This inference setting is implementation-specific: Kenward-Roger df (pbkrtest) and the "
                                  "automatic term-wise likelihood-ratio refits are implemented here for lme4 models with "
                                  "independent residuals. nlme and mmrm models report their own df (nlme containment, "
                                  "mmrm Satterthwaite): choose 'Satterthwaite df (default)' to fit this model. "
                                  "Likelihood-ratio tests between nested nlme ML fits remain valid (Compare structures / "
                                  "Discovery workflow A).")
        if s.inference == "kenward_roger" and s.method != "REML":
            raise MixedInputError("Kenward-Roger df are defined for REML fits: set estimation to REML.")


def validate(ds: Dataset, s: MixedSpec) -> None:
    ds = view(ds, s)
    if s.structured is not None:                 # v1.6.0 L01: the structured model's own rules (typed refusals)
        from .mixed_struct import validate as validate_structured
        validate_structured(ds, s)
        return
    _validate_family(ds, s)
    v = ds.var(s.outcome)
    names = [s.outcome, s.id] + ([s.time] if s.time else []) + ([s.cluster] if s.cluster else []) + s.predictors
    if len(set(names)) != len(names):
        raise MixedInputError("Each variable can have only one role.")
    from .framework import _require_current

    _require_current(ds, names, MixedInputError)              # v1.6.0 D01 / D04
    n_fixed = len(s.predictors) + (1 if s.time else 0)
    if n_fixed > s.max_fixed:
        raise MixedInputError(f"{n_fixed} distinct fixed-effect predictors (time included) exceed the complexity limit "
                              f"of {s.max_fixed}. Raise 'Max fixed-effect predictors' to fit a larger model.")
    from .models import variable_problem

    frame = ds.analysis_frame(list(dict.fromkeys(names))).dropna()
    if len(frame) < 10:
        raise MixedInputError(f"Only {len(frame)} rows have no missing values on these variables.")
    for n in [s.outcome] + s.predictors:
        why = variable_problem(ds, n, frame)
        if why:
            raise MixedInputError(why)
    for n in s.predictors:
        pv = ds.var(n)
        if not (pv.is_categorical or (pv.measure is Measure.CONTINUOUS and pv.storage is Storage.NUMERIC)):
            raise MixedInputError(f"{pv.display_name} cannot be used as a predictor.")
    if s.time:
        tv = ds.var(s.time)
        if s.time_type in ("continuous", "quadratic") and tv.storage is not Storage.NUMERIC:
            raise MixedInputError("Continuous time needs a numeric time variable.")
        why = text_time_problem(ds, s)
        if why:
            raise MixedInputError(why)
    if s.centre_time and not (s.time and s.time_type in ("continuous", "quadratic")):
        raise MixedInputError("Time centring applies to numeric time in a linear or quadratic time trend; with "
                              "categorical (or no) time there is no polynomial to centre.")
    needs_time = (s.random in ("slope", "slope_uncorrelated") and s.estimator != "gee") or s.residual != "independent"
    if needs_time and not s.time:
        raise MixedInputError("This random-effects or residual structure needs a time variable.")
    if s.residual == "unstructured":
        if s.random != "none":
            raise MixedInputError("Unstructured covariance is a marginal model: set random effects to 'None'.")
        if s.time_type != "categorical":
            raise MixedInputError("Unstructured covariance needs categorical time (one parameter per occasion).")
        if s.cluster:
            raise MixedInputError("Clusters are not supported with the unstructured marginal model.")
    elif s.random == "none" and s.estimator != "gee":
        raise MixedInputError("Random-effects models need at least a random intercept "
                              "(choose unstructured covariance for a marginal model).")
    if s.method not in ("REML", "ML") or s.time_type not in TIME_TYPES or s.random not in RANDOM \
            or s.residual not in RESIDUAL or s.interactions not in INTERACTIONS or s.id_policy not in ID_POLICIES:
        raise MixedInputError("Invalid option.")
    if s.cluster:
        why = nesting_problem(ds, s.id, s.cluster, s.id_policy, [s.outcome] + ([s.time] if s.time else [])
                              + s.predictors + list(s.sample_vars))
        if why:
            raise MixedInputError(why)
    if s.terms:
        allowed = set(term_mains(s)) | ({s.time} if s.time else set())
        bad = sorted({v for t in s.terms for v in t if v not in allowed})
        if bad:
            raise MixedInputError(f"The fixed terms use variables that are not in the model ({', '.join(bad)}): add them "
                                  "as predictors or remove the terms.")
        if s.time and s.time_type != "quadratic" and any(time_sq(s) in t for t in s.terms):
            raise MixedInputError("Squared-time terms need the quadratic time form.")
        if len(term_set(s.terms)) != len(s.terms):
            raise MixedInputError("A fixed term is listed twice.")
        why = hierarchy_problems(s, s.terms)
        if why:
            raise MixedInputError("Hierarchy: every interaction needs its lower-order terms (" + "; ".join(why) + "). "
                                  "Add the missing terms; a non-hierarchical model is not fitted silently.")


def fixed_terms(s: MixedSpec) -> list[list[str]]:
    """The fixed-effect terms as variable-name tuples (time quadratic = '<time>^2')."""
    if s.terms:
        return [list(t) for t in s.terms]
    base: list[list[str]] = []
    if s.time:
        base.append([s.time])
        if s.time_type == "quadratic":
            base.append([f"{s.time}^2"])
    preds = [[p] for p in s.predictors]
    out = base + preds
    if s.interactions == "time" and s.time:
        out += [[t[0], p] for t in base for p in s.predictors]
    elif s.interactions == "all":
        mains = [t[0] for t in base] + s.predictors
        # (poly(time, 2) + predictors)^2 never multiplies time by its own square
        out += [[a, b] for i, a in enumerate(mains) for b in mains[i + 1:] if not (a == s.time and b == f"{s.time}^2")]
    return out


TermSet = frozenset  # a model term as the set of its variables ('<time>^2' = squared time)


def term_set(terms: list[list[str]] | None) -> set[frozenset[str]]:
    return {frozenset(t) for t in (terms or [])}


def time_sq(s: MixedSpec) -> str:
    return f"{s.time}^2"


def term_mains(s: MixedSpec) -> list[str]:
    """The main effects a model with this time form and these predictors can contain, in display order."""
    out = ([s.time] + ([time_sq(s)] if s.time_type == "quadratic" else [])) if s.time else []
    return out + list(s.predictors)


def term_universe(s: MixedSpec, max_order: int = 3) -> list[list[str]]:
    """Every term the editor offers: main effects, then two- and three-way products (never time with its own square)."""
    from itertools import combinations

    mains = term_mains(s)
    out = [[m] for m in mains]
    for k in range(2, max_order + 1):
        for c in combinations(mains, k):
            if s.time and s.time in c and time_sq(s) in c:
                continue
            out.append(list(c))
    return out


def preset_terms(s: MixedSpec, key: str) -> list[list[str]]:
    from dataclasses import replace

    return fixed_terms(replace(s, terms=None, interactions="none" if key == "custom" else key))


def matching_preset(s: MixedSpec, terms: list[list[str]]) -> str:
    want = term_set(terms)
    for key in ("none", "time", "all"):
        if term_set(preset_terms(s, key)) == want:
            return key
    return "custom"


def hierarchy_problems(s: MixedSpec, terms: list[list[str]], name: Any = None) -> list[str]:
    """Lower-order terms an interaction (or squared time) needs but the term set lacks."""
    have = term_set(terms)
    out = []
    for t in terms:
        if len(t) > 1:
            for v in t:
                sub = frozenset(x for x in t if x != v)
                if sub not in have:
                    out.append(f"{term_label(t, name)} needs {term_label(sorted(sub), name)}")
        if s.time and time_sq(s) in t and frozenset([s.time] + [x for x in t if x != time_sq(s)]) not in have:
            out.append(f"{term_label(t, name)} needs the linear time term with the same predictors")
    return list(dict.fromkeys(out))


def term_label(t: list[str] | tuple[str, ...], name: Any = None) -> str:
    name = name or (lambda v: v)
    return " × ".join(name(v) for v in t)


def remap_time_terms(terms: list[list[str]], time: str | None, new_type: str) -> list[list[str]]:
    """The same fixed part under another time form: going to quadratic adds the squared-time copy of every time term;
    leaving it drops the squared-time terms. Linear / categorical time use the same time symbol."""
    if not time:
        return [list(t) for t in terms]
    sq = f"{time}^2"
    base = [list(t) for t in terms if sq not in t]
    if new_type != "quadratic":
        return base
    out = []
    for t in base:
        out.append(t)
        if time in t:
            out.append([sq if v == time else v for v in t])
    return out


# fields that define the fitted model (everything else - trajectories, plot seed - is presentation only)
FIT_FIELDS = ("outcome", "id", "time", "time_type", "predictors", "random", "residual", "cluster", "method", "family",
              "estimator", "inference", "event", "reference", "nagq", "gee_corstr", "treatments", "sample_vars",
              "id_policy", "cluster_random", "force_nlme", "conf", "centre_time", "structured")
FIELD_TEXT = {"time_type": "time form", "method": "estimation", "random": "random effects",
              "residual": "residual covariance", "id_policy": "participant ID policy", "cluster_random":
              "cluster random intercept", "force_nlme": "engine (nlme forced)", "nagq": "quadrature points",
              "gee_corstr": "GEE working correlation", "sample_vars": "shared-sample variables",
              "conf": "confidence level", "centre_time": "time centring", "structured": "structured model"}


def normalize_gee(s: MixedSpec) -> MixedSpec:
    """A GEE has no random part and no residual structure. Specifications saved before W0-D05 can carry the disabled
    Mixed-page values (random = "intercept" ...); geepack ignored them, so the fitted model is the normalized one.
    Used when such a stored specification is refitted or compared - the stored history itself is not rewritten."""
    if s.estimator != "gee" or (s.random == "none" and s.residual == "independent"):
        return s
    from dataclasses import replace
    return replace(s, random="none", residual="independent")


def spec_diff(origin: MixedSpec | dict[str, Any] | None, s: MixedSpec) -> list[str]:
    """Field-level differences between the origin's model and this one ([] = the same model). Terms are compared as
    sets of variable sets; the predictor list as a set (its order does not change the model)."""
    if origin is None:
        return []
    o = origin if isinstance(origin, MixedSpec) else MixedSpec(**{k: v for k, v in origin.items()
                                                                  if k in MixedSpec.__dataclass_fields__})
    o, s = normalize_gee(o), normalize_gee(s)        # pre-W0-D05 GEE specs: no spurious random / residual difference
    out = []
    for f in FIT_FIELDS:
        a, b = getattr(o, f), getattr(s, f)
        if f == "predictors" or f == "sample_vars":
            a, b = sorted(a or []), sorted(b or [])
        if f == "id_policy" and not (o.cluster or s.cluster):
            continue
        if f == "inference" and (o.engine != "lme4" and s.engine != "lme4"):
            continue
        if a != b:
            out.append(f"{FIELD_TEXT.get(f, f)}: {a!r} → {b!r}")
    ta, tb = term_set(fixed_terms(o)), term_set(fixed_terms(s))
    if ta != tb:
        add = sorted(term_label(sorted(t)) for t in tb - ta)
        rem = sorted(term_label(sorted(t)) for t in ta - tb)
        out.append("fixed terms: " + "; ".join(([f"added {', '.join(add)}"] if add else [])
                                               + ([f"removed {', '.join(rem)}"] if rem else [])))
    return out


ENGINE_CLASSES = {"lme4": ("lmerModLmerTest", "lmerMod"), "nlme": ("lme",), "mmrm": ("mmrm",), "glmer": ("glmerMod",),
                  "clmm": ("clmm",), "mblogit": ("mblogit", "mmblogit"), "geepack": ("geeglm",)}


def _as_strs(x: Any) -> list[str]:
    if x is None:
        return []
    return [str(v) for v in (x if isinstance(x, list) else [x])]


def effective_terms(ds: Dataset, s: MixedSpec, labels: list[str]) -> set[frozenset[str]]:
    """Fixed-effect term labels of the FITTED object mapped back to variables (poly(time, 2) = time + time^2)."""
    import re

    from .model_terms import split_interaction

    rev = {alias(ds.var(n).alias): n for n in ds.variables}
    out: set[frozenset[str]] = set()
    for lab in labels:
        if "|" in lab:                                   # mmrm covariance term, not a fixed effect
            continue
        parts = split_interaction(lab)        # B3-MAN-02 class: never splits '::' / ':::' or inside a call
        options: list[list[str]] = [[]]
        for p in parts:
            p = p.strip()
            if p.startswith("poly(") and s.time:
                alts = [s.time, time_sq(s)]
            elif (p in ("I(sx_time^2)", "I(sx_time ^ 2)") or re.fullmatch(r"I\(\(sx_time - [-0-9.e+]+\)\^2\)", p)) \
                    and s.time:
                alts = [time_sq(s)]
            elif re.fullmatch(r"I\(sx_time - [-0-9.e+]+\)", p) and s.time:
                alts = [s.time]
            elif p in ("sx_time", "sx_tnum") and s.time:
                alts = [s.time]
            else:
                alts = [rev.get(p, p.strip("`"))]
            options = [o + [a] for o in options for a in alts]
        out |= {frozenset(o) for o in options}
    return out


def effective_problems(ds: Dataset, s: MixedSpec, eff: dict[str, Any] | None) -> list[str]:
    """Differences between the requested model and what R actually fitted (J4). [] = the fit is the requested model.
    Fails closed: an unreadable fitted object is itself a problem."""
    import re

    if not isinstance(eff, dict):
        return ["the fitted object could not be inspected"]
    out = []
    cls = (_as_strs(eff.get("class")) or [""])[0]
    if cls not in ENGINE_CLASSES.get(s.engine, (cls,)):
        out.append(f"engine: requested {s.engine}, fitted object is {cls or 'unknown'}")
    want = term_set(fixed_terms(s))
    got = effective_terms(ds, s, _as_strs(eff.get("fixed")))
    if want != got:
        miss = sorted(term_label(sorted(t)) for t in want - got)
        extra = sorted(term_label(sorted(t)) for t in got - want)
        out.append("fixed terms: " + "; ".join(([f"missing in the fit: {', '.join(miss)}"] if miss else [])
                                               + ([f"not requested: {', '.join(extra)}"] if extra else [])))
    method = (_as_strs(eff.get("method")) or [""])[0]
    if s.family == "gaussian" and s.estimator == "mixed" and s.engine in ("lme4", "nlme") and method != s.method:
        out.append(f"estimation: requested {s.method}, fitted {method or 'unknown'}")
    if s.engine == "nlme":
        cor = (_as_strs(eff.get("correlation")) or ["none"])[0]
        want_cor = {"independent": "none", "ar1": "corAR1", "car1": "corCAR1"}[s.residual]
        pq = [int(x) for x in _as_strs(eff.get("cor_pq"))]
        if cor == "corARMA" and pq == [1, 0] and want_cor == "corAR1":
            cor = "corAR1"                                   # nlme's equivalent form of corAR1 with index gaps
        if cor != want_cor:
            out.append(f"residual covariance: requested {s.residual}, fitted {cor}")
    if s.estimator == "mixed" and s.engine != "mmrm":
        groups = {re.sub(r"\.\d+$", "", g) for g in _as_strs(eff.get("groups"))}
        if groups:
            want_g = {"sx_id"} | ({"sx_cluster"} if s.cluster and s.cluster_random else set())
            if groups != want_g:
                out.append(f"grouping: requested {sorted(want_g)}, fitted {sorted(groups)}")
        blocks = eff.get("blocks") if isinstance(eff.get("blocks"), list) else []
        pid = [b for b in blocks if isinstance(b, dict) and str(b.get("group", "")).split(".")[0] == "sx_id"]
        if pid:
            cols = sorted({c for b in pid for c in _as_strs(b.get("columns"))})
            corr = any(len(_as_strs(b.get("columns"))) > 1 and str(b.get("structure")) != "diagonal" for b in pid)
            got_r = ("intercept" if cols == ["(Intercept)"] else
                     ("slope" if corr else "slope_uncorrelated") if len(cols) == 2 else f"{cols}")
            if got_r != s.random:
                out.append(f"random effects: requested {s.random}, fitted {got_r}")
    if s.estimator == "gee":
        cs = (_as_strs(eff.get("corstr")) or [""])[0]
        if cs and cs != s.gee_corstr:
            out.append(f"GEE working correlation: requested {s.gee_corstr}, fitted {cs}")
    return out


def canonical_spec(ds: Dataset, s: MixedSpec) -> dict[str, Any]:
    """Structured, ordered description of the requested model (part of its identity; H4). Terms are compared as
    sets of variables; labels never enter."""
    fam = s.family
    est = ("GEE" if s.estimator == "gee" else s.method if fam == "gaussian" else
           "ML (Laplace)" if s.engine in ("glmer", "clmm") and s.nagq == 1 else
           f"ML (AGQ {s.nagq})" if s.engine in ("glmer", "clmm") else "PQL")
    out = {"schema": 2, "outcome": s.outcome, "family": fam, "engine": s.engine, "estimation": est,
           "fixed_terms": sorted("*".join(sorted(t)) for t in fixed_terms(s)),
           "participant": s.id, "time": s.time, "time_type": s.time_type if s.time else "",
           "random": MIXED_RANDOM.get(s.random, s.random), "residual": s.residual,
           "cluster": s.cluster, "id_policy": s.id_policy if s.cluster else "",
           "gee_corstr": s.gee_corstr if s.estimator == "gee" else "",
           "time_index": {"ar1": "global observed-occasion index", "car1": "actual time"}.get(s.residual, ""),
           "event": None if s.event is None else str(s.event),
           "reference": None if s.reference is None else str(s.reference),
           "sample_vars": sorted(s.sample_vars), "treatments": s.treatments}
    if fam == "ordinal":
        out["ordering"] = [str(c) for c in ds.levels(s.outcome)]
    if centred(s):        # only centred specifications carry the key (identities of earlier results are unchanged)
        out["time_centring"] = "mean analysed time, 6 significant digits"
    return out


def centred(s: MixedSpec) -> bool:
    """AUD19-04: is the fixed time polynomial of this specification centred?"""
    return bool(s.centre_time and s.time and s.time_type in ("continuous", "quadratic"))


# AUD19-04: the centring constant is computed from the analysed rows and written into the formula as a number, so every
# prediction from the fitted object (trajectories, plot data, refits) applies the same transformation to original time
CENTRE_R = ["sx_tc <- signif(mean(sx_d$sx_tnum), 6)   # AUD19-04: centring constant = mean analysed time (6 digits)",
            "sx_tc_txt <- sprintf(\"%.15g\", sx_tc)"]


def _formula_r(lhs: str, rhs: str, s: MixedSpec) -> list[str]:
    if not centred(s):
        return [f"sx_fixed <- {lhs} ~ {rhs}"]
    return CENTRE_R + [f"sx_fixed <- stats::as.formula(gsub(\"@TC@\", sx_tc_txt, {r_str(f'{lhs} ~ {rhs}')}, fixed = TRUE))"]


def _fixed_rhs(ds: Dataset, s: MixedSpec) -> str:
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    c = centred(s)
    if s.terms:
        sq = time_sq(s) if s.time else None
        lin, quad = ("I(sx_time - @TC@)", "I((sx_time - @TC@)^2)") if c else ("sx_time", "I(sx_time^2)")
        name = lambda n: lin if n == s.time else quad if n == sq else a(n)  # noqa: E731
        return " + ".join(":".join(name(v) for v in t) for t in s.terms)
    preds = [a(p) for p in s.predictors]
    terms: list[str] = []
    if s.time:
        t = "I(sx_time - @TC@)" if c else "sx_time"
        terms.append(t if s.time_type != "quadratic" else f"poly({t}, 2, raw = TRUE)")
    tt = terms[0] if terms else None
    if s.interactions == "all" and preds:
        body = f"({' + '.join(([tt] if tt else []) + preds)})^2"
        return body
    terms += preds
    if s.interactions == "time" and tt:
        terms += [f"{tt}:{p}" for p in preds]
    return " + ".join(terms) if terms else "1"


def build(ds: Dataset, s: MixedSpec, plot_paths: list[str], helpers: bool = True) -> str:
    ds = view(ds, s)
    validate(ds, s)
    if s.family != "gaussian" or s.estimator == "gee":
        return _centre_tail(_build_generalized(ds, s, plot_paths, helpers), s)
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    y = a(s.outcome)
    conf = r_num(s.conf)
    reml = "TRUE" if s.method == "REML" else "FALSE"
    L = _prep(ds, s, helpers) + ["sx_dg <- NULL; sx_run <- NULL"] + _formula_r(y, _fixed_rhs(ds, s), s)
    return _centre_tail(_build_gaussian(ds, s, plot_paths, L, y, conf, reml), s)


def _centre_tail(script: str, s: MixedSpec) -> str:
    """The saved transformation travels with the result (AUD19-04)."""
    if not centred(s):
        return script
    assert script.count("sx_result <- list(") == 1, "one result list per fitted model"
    return script.replace("sx_result <- list(", "sx_result <- list(time_transform = list(type = \"centred ordinary "
                          f"polynomial\", centre = sx_tc, degree = {2 if s.time_type == 'quadratic' else 1}L), ", 1)


def _prep(ds: Dataset, s: MixedSpec, helpers: bool = True) -> list[str]:
    """Shared data preparation: complete cases, participant / cluster factors, time coding, ordering."""
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    y, idv = a(s.outcome), a(s.id)
    used = [y, idv] + ([a(s.time)] if s.time else []) + ([a(s.cluster)] if s.cluster else []) + [a(p) for p in s.predictors]
    used += [a(v) for v in s.sample_vars if a(v) not in used]   # shared sample of the search this model came from
    L = ([MIXED_R_HELPERS + PLOT_SAFE] if helpers else []) + [f"sx_used <- {r_vec(used)}"]
    if s.time:
        L += [
            "# outcome availability by time point (all rows; unobserved occasions stay missing, never zero-filled)",
            f"sx_av_t <- dat${a(s.time)}; sx_av_t <- if (is.factor(sx_av_t)) sx_av_t else factor(sx_av_t)",
            f"sx_av <- data.frame(time = levels(sx_av_t), records = as.vector(table(sx_av_t)),",
            f"  observed = as.vector(tapply(!is.na(dat${y}), sx_av_t, sum)))",
            "sx_av$observed[is.na(sx_av$observed)] <- 0",
            "sx_av$missing <- sx_av$records - sx_av$observed; sx_av$percent_missing <- 100 * sx_av$missing / sx_av$records",
        ]
    L += ["sx_d <- sx_complete(dat, sx_used)"]
    if s.cluster:
        cl = a(s.cluster)
        L += [f"sx_d$sx_cluster <- factor(sx_d${cl})  # higher-level cluster (rows with a missing cluster are excluded)"]
        if s.id_policy == "global":
            L += [f"sx_moves <- tapply(as.character(sx_d${cl}), as.character(sx_d${idv}), function(z) length(unique(z)))",
                  "if (any(sx_moves > 1)) stop(\"Participant IDs occur in more than one cluster: declare IDs as numbered "
                  "within each cluster, or the design is crossed (not supported).\")"]
        L += [f"sx_d$sx_id <- sx_nested_id(sx_d$sx_cluster, sx_d${idv})  # participant = (cluster, ID) "
              + ("(IDs numbered within clusters)" if s.id_policy == "local" else "(globally unique IDs)")]
    else:
        L.append(f"sx_d$sx_id <- factor(sx_d${idv})")
    if s.time:
        t = a(s.time)
        tv = ds.var(s.time)
        if tv.is_categorical and tv.storage is Storage.NUMERIC:
            # labelled factor in R: recover the numeric codes (e.g. "Wave 3" -> 3) for continuous time
            levels = ds.levels(s.time)
            L.append(f"sx_codes <- stats::setNames({r_vec(levels)}, {r_vec(level_labels(ds, s.time, levels))})")
            num = f"unname(sx_codes[as.character(sx_d${t})])"
        elif tv.is_categorical:
            num = f"as.numeric(sx_d${t})  # string categories: occasion order"
        else:
            num = f"sx_d${t}"
        L.append(f"sx_d$sx_tnum <- {num}")
        if s.time_type == "categorical":
            L.append(f"sx_d$sx_time <- if (is.factor(sx_d${t})) droplevels(sx_d${t}) else factor(sx_d${t})")
        else:
            L.append("sx_d$sx_time <- sx_d$sx_tnum")
        L += [
            "sx_d$sx_tidx <- as.integer(factor(sx_d$sx_tnum))  # global observed-occasion index (AR(1)): ranks of the time values present",
            "sx_d <- sx_d[order(sx_d$sx_id, sx_d$sx_tnum), ]",
        ]
        if s.residual != "independent" or (s.estimator == "gee" and s.gee_corstr in ("ar1", "unstructured")):
            L += ["if (anyDuplicated(sx_d[, c(\"sx_id\", \"sx_tnum\")])) stop(\"Some participants have more than one row "
                  "at the same time point; residual correlation structures need one row per participant per occasion.\")"]
    else:
        L.append("sx_d <- sx_d[order(sx_d$sx_id), ]")
    L += [
        "sx_counts <- table(sx_d$sx_id)",
        "if (length(sx_counts) < 3) stop(\"Fewer than 3 participants with complete data.\")",
    ]
    return L


def _build_gaussian(ds: Dataset, s: MixedSpec, plot_paths: list[str], L: list[str], y: str, conf: str,
                    reml: str) -> str:
    tslope = "sx_time" if s.time_type == "continuous" else "sx_tnum"
    rtype = MIXED_RANDOM.get(s.random, "ri")
    clus = "TRUE" if s.cluster and s.cluster_random else "FALSE"
    if s.engine == "lme4":
        L += [
            "# random part from the shared structure builder (participants nested in the cluster when one is set)",
            f"sx_ff <- stats::update(sx_fixed, stats::as.formula(paste(\". ~ . +\", sx_re_lme4({r_str(rtype)}, {clus}, "
            f"{r_str(tslope)}))))",
            f"sx_run <- sx_fit_attempts(function(opt) lmerTest::lmer(sx_ff, data = sx_d, REML = {reml}), \"default\")",
            "if (is.null(sx_run$fit)) stop(sx_run$error)",
            "sx_fit <- sx_run$fit",
            *_lme4_inference(s),
            "sx_vc <- as.data.frame(lme4::VarCorr(sx_fit))",
            "sx_vc_tab <- data.frame(group = sx_vc$grp, term = ifelse(is.na(sx_vc$var1), \"(residual)\", sx_vc$var1),",
            "  with = ifelse(is.na(sx_vc$var2), \"\", sx_vc$var2), variance_or_cov = sx_vc$vcov, sd_or_corr = sx_vc$sdcor)",
            "sx_beta <- lme4::fixef(sx_fit); sx_V <- as.matrix(stats::vcov(sx_fit))",
            f"sx_df_note <- {r_str(INFERENCE_NOTES[s.inference])}",
            "sx_fitted <- stats::fitted(sx_fit); sx_resid <- stats::residuals(sx_fit)",
        ]
    elif s.engine == "nlme":
        L += [
            "# shared structure builders; nlminb (nlme default) first, optim only if nlminb fails with an optimizer error",
            f"sx_run <- sx_fit_attempts(function(opt) nlme::lme(sx_fixed, random = sx_re_nlme({r_str(rtype)}, {clus}, "
            f"{r_str(tslope)}),",
            f"  correlation = sx_cor_nlme({r_str(s.residual)}, {clus}), data = sx_d, method = {r_str(s.method)},",
            "  control = nlme::lmeControl(opt = opt, msMaxIter = 200)), c(\"nlminb\", \"optim\"))",
            "if (is.null(sx_run$fit)) stop(sx_run$error)",
            "sx_fit <- sx_run$fit",
            "sx_tt <- as.data.frame(summary(sx_fit)$tTable)",
            "sx_fx <- data.frame(term = rownames(sx_tt), estimate = sx_tt$Value, se = sx_tt$Std.Error, df = sx_tt$DF,",
            "  t = sx_tt[[\"t-value\"]], p = sx_tt[[\"p-value\"]])",
            "sx_at <- as.data.frame(stats::anova(sx_fit, type = \"marginal\"))",
            "# upper-tail F probabilities recomputed from the full-precision F (anova.lme rounds tiny p-values away)",
            "sx_terms <- data.frame(term = rownames(sx_at), F = sx_at[[\"F-value\"]], df1 = sx_at$numDF, df2 = sx_at$denDF,",
            "  sx_pf(sx_at[[\"F-value\"]], sx_at$numDF, sx_at$denDF))",
            "sx_vc_tab <- sx_vc_nlme(sx_fit)",
            "sx_phi <- if (is.null(sx_fit$modelStruct$corStruct)) NA_real_ else",
            "  unname(stats::coef(sx_fit$modelStruct$corStruct, unconstrained = FALSE))",
            "sx_beta <- nlme::fixef(sx_fit); sx_V <- as.matrix(stats::vcov(sx_fit))",
            "sx_df_note <- \"nlme containment degrees of freedom; marginal (Type III) F-tests.\"",
            "sx_fitted <- stats::fitted(sx_fit); sx_resid <- stats::residuals(sx_fit, type = \"normalized\")",
        ]
    else:
        L += [
            f"sx_fit <- mmrm::mmrm(stats::update(sx_fixed, . ~ . + us(sx_time | sx_id)), data = sx_d, reml = {reml})",
            "sx_co <- as.data.frame(coef(summary(sx_fit)))",
            "sx_fx <- data.frame(term = rownames(sx_co), estimate = sx_co$Estimate, se = sx_co[[\"Std. Error\"]],",
            "  df = sx_co$df, t = sx_co[[\"t value\"]], p = sx_co[[\"Pr(>|t|)\"]])",
            "sx_terms <- tryCatch({ a <- as.data.frame(car::Anova(sx_fit, type = \"III\"))",
            "  data.frame(term = rownames(a), F = a[[\"F Statistic\"]], df1 = a[[\"Num.Df\"]], df2 = a[[\"Denom.Df\"]], p = a[[\"Pr(>=F)\"]]) },",
            "  error = function(e) NULL)",
            "sx_cov <- mmrm::VarCorr(sx_fit)",
            "sx_vc_tab <- data.frame(occasion = rownames(sx_cov), as.data.frame(unclass(sx_cov), check.names = FALSE), check.names = FALSE)",
            "sx_run <- NULL",
            "sx_beta <- stats::coef(sx_fit); sx_V <- as.matrix(stats::vcov(sx_fit))",
            "sx_df_note <- \"Satterthwaite degrees of freedom (mmrm); Type III F-tests.\"",
            "sx_fitted <- stats::fitted(sx_fit); sx_resid <- stats::residuals(sx_fit, type = \"normalized\")",
        ]
    L += [
        "sx_crit <- stats::qt(1 - (1 - " + conf + ") / 2, pmax(sx_fx$df, 1))",
        "sx_fx$ci_low <- sx_fx$estimate - sx_crit * sx_fx$se; sx_fx$ci_high <- sx_fx$estimate + sx_crit * sx_fx$se",
        "sx_tabs <- list(sx_table(\"Fixed effects\", sx_fx, notes = paste0(sx_df_note, \" Treatment coding; time is \",",
        f"  {r_str(TIME_TYPES[s.time_type] if s.time else 'not modelled')}, \".\")))",
        "if (!is.null(sx_terms)) sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Fixed-effect term tests\", sx_terms)",
    ]
    if s.engine == "mmrm":
        L.append("sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Residual covariance (unstructured)\", sx_vc_tab, "
                 "notes = \"Marginal model: no random effects. Each occasion has its own variance and every pair of "
                 "occasions its own covariance.\")")
    else:
        L.append("sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Random effects (variance components)\", sx_vc_tab, "
                 "notes = \"Variance of participant-specific deviations; correlations between random effects where estimated.\")")
    if s.engine == "nlme" and s.residual != "independent":
        L.append("sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Residual autocorrelation\", data.frame(structure = "
                 + r_str(RESIDUAL[s.residual]) + ", phi = sx_phi), notes = \"phi = correlation between residuals one "
                 "occasion (AR1) or one time unit (CAR1) apart, after random effects. Random effects and residual "
                 "autocorrelation are different things.\")")
    # model fit + R2
    L += [
        "sx_dg <- sx_diag(sx_fit, sx_run)",
        "sx_singular <- isTRUE(sx_dg$singular)",
        "sx_r2 <- " + ("list(m = NA_real_, c = NA_real_, reason = \"not defined for a marginal model without random "
                       "effects\")" if s.engine == "mmrm" else "sx_r2_direct(sx_fit, sx_d)"),
        "sx_fit_tab <- data.frame(observations = nrow(sx_d), participants = nlevels(sx_d$sx_id),",
        "  clusters = " + ("nlevels(droplevels(sx_d$sx_cluster))" if s.cluster else "NA_real_") + ",",
        "  obs_per_participant_min = min(sx_counts[sx_counts > 0]), obs_per_participant_max = max(sx_counts),",
        f"  method = {r_str(s.method)}, logLik = as.numeric(stats::logLik(sx_fit)), parameters = sx_ic(sx_fit)$k,",
        "  AIC = sx_ic(sx_fit)$aic, BIC = sx_ic(sx_fit)$bic, BIC_n = sx_ic(sx_fit)$n_bic,",
        "  R2_marginal = sx_r2$m, R2_conditional = sx_r2$c,",
        "  singular = sx_singular, diagnostics = sx_dg$status, optimizer = sx_dg$optimizer, apVar = sx_dg$apvar)",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Model fit\", sx_fit_tab, notes = paste0(\"Marginal R2: variance explained \",",
        "  \"by the fixed effects; conditional R2: by fixed + random effects. Both by direct decomposition: var(X beta) / \",",
        "  \"(var(X beta) + mean diag(Z G Z') summed over every grouping level + residual variance); with residual \",",
        "  \"autocorrelation the residual variance is the marginal residual variance sigma^2. \",",
        "  if (nzchar(sx_r2$reason)) paste0(\"R2 unavailable: \", sx_r2$reason, \". \") else \"\", \"AIC/BIC from \", "
        + r_str(s.method) + ", \" fits; compare fixed effects only with ML fits. parameters = every likelihood \",",
        "  \"parameter (fixed + covariance); BIC = -2 logLik + log(BIC_n) x parameters, BIC_n = observations (n - p for \",",
        "  \"REML nlme, as R's BIC()). AIC/BIC basis: \", sx_ic(sx_fit)$basis, \". diagnostics: clean / warned / \",",
        "  \"near_boundary / singular (see Checks).\"))",
        "sx_gc <- sx_group_counts(sx_fit)",
        "if (!is.null(sx_gc)) sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Grouping levels\", sx_gc, notes = paste0(",
        "  \"Groups and group sizes (rows per group) at each level of the fitted model.\"" + (
            ", \" Participants are (cluster, ID) pairs: \", " + r_str("IDs numbered within each cluster; the same ID in "
                                                                       "two clusters is two participants."
                                                                       if s.id_policy == "local" else
                                                                       "IDs are unique across clusters.")
            if s.cluster else "") + "))",
        "sx_checks <- character()",
        "for (sx_f in sx_dg$flags) sx_checks <- c(sx_checks, sx_f)",
        "if (nzchar(sx_r2$reason) && !inherits(sx_fit, \"mmrm\")) sx_checks <- c(sx_checks, paste(\"R2 unavailable:\", sx_r2$reason))",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Optimizer attempts\", if (is.null(sx_run)) data.frame(optimizer = "
        "\"mmrm default\", status = \"fitted\", error = \"\", warnings = \"\") else sx_run$attempts,",
        "  notes = paste0(\"Every attempt is listed: only an optimizer failure is retried (same model, another optimizer); \",",
        "  \"a structural error is never retried and the requested model is never changed.\"))",
        f"sx_ident <- sx_identity(sx_d, sx_fixed, {r_str(y)}, c(\"sx_id\""
        + (", \"sx_cluster\"" if s.cluster and s.cluster_random else "") + "))",
        "# residual autocorrelation within participants (lags 1-3)",
        "sx_rd <- data.frame(id = sx_d$sx_id, r = as.numeric(sx_resid))",
        "sx_oidx <- if (is.null(sx_d$sx_tidx)) NULL else sx_d$sx_tidx",
        "sx_lag_pairs <- function(k, idx) {",
        "  xs <- numeric(); ys <- numeric()",
        "  for (g in split(seq_len(nrow(sx_rd)), sx_rd$id)) {",
        "    if (is.null(idx)) { if (length(g) > k) { xs <- c(xs, sx_rd$r[utils::head(g, -k)]); ys <- c(ys, sx_rd$r[utils::tail(g, -k)]) } }",
        "    else { o <- idx[g]; m <- match(o + k, o); ok <- !is.na(m); xs <- c(xs, sx_rd$r[g[ok]]); ys <- c(ys, sx_rd$r[g[m[ok]]]) }",
        "  }",
        "  c(r = if (length(xs) > 3) stats::cor(xs, ys) else NA_real_, pairs = length(xs))",
        "}",
        "sx_lr <- sapply(1:3, sx_lag_pairs, idx = NULL)",
        "sx_lagcor <- sx_lr[\"r\", ]",
        "sx_lagtab <- data.frame(lag = 1:3, successive_rows_r = sx_lagcor, successive_rows_pairs = sx_lr[\"pairs\", ])",
        "if (!is.null(sx_oidx)) { sx_li <- sapply(1:3, sx_lag_pairs, idx = sx_oidx)",
        "  sx_lagtab$occasion_index_gap_r <- sx_li[\"r\", ]; sx_lagtab$occasion_index_gap_pairs <- sx_li[\"pairs\", ] }",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Residual autocorrelation by lag\", sx_lagtab,",
        "  notes = paste0(\"Two lag definitions. successive_rows: the k-th next observed row of the same participant, \",",
        "  \"whatever the time between them. occasion_index_gap: pairs exactly k steps apart on the global observed-occasion \",",
        "  \"index (rank of the time values in the analysed rows; the index discrete AR(1) uses). Neither is in actual time \",",
        "  \"units. Residuals: \", if (inherits(sx_fit, c(\"lme\", \"mmrm\"))) \"normalized (the fitted correlation \" else \"\",",
        "  if (inherits(sx_fit, c(\"lme\", \"mmrm\"))) \"structure is already removed), \" else \"\",",
        "  \"conditional residuals. Each r is the Pearson correlation of within-participant residual pairs pooled over \",",
        "  \"participants; residuals are NOT re-centred per participant. It is an empirical diagnostic, not the model's \",",
        "  \"phi: the predicted random effects absorb part of each person's level (and, for normalized residuals, the \",",
        "  \"fitted correlation is removed), so the pooled r is usually below phi and can be negative when phi is positive. \",",
        "  \"A large positive value suggests remaining autocorrelation.\"))",
    ]
    if s.time:
        L.append("sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Outcome availability by time point\", sx_av, notes = "
                 "\"Observed = non-missing outcome. Time points with 0 observed values are structurally unobserved and "
                 "contribute no rows; one inside the observed time range stays inside that range (it is not outside "
                 "it), but no data exist there.\")")
    L += _safe_block("Trajectory plots and population-level trajectory table",
                     _trajectory(ds, s, plot_paths[:3] if s.time else []))
    L += _safe_block("Random-effect and residual-autocorrelation plots", _extra_plots(s, plot_paths[3:]))
    L.append("sx_result <- list(tables = sx_tabs, checks = sx_checks, n_used = nrow(sx_d), n_excluded = nrow(dat) - nrow(sx_d),")
    L.append("  identity = sx_ident, effective = sx_effective(sx_fit), diagnostics = sx_dg[c(\"status\", \"flags\", \"optimizer\", \"apvar\")], plot_issues = I(sx_plot_issues),")
    L += ["  notes = paste0(\"Mixed and marginal models use every available observation: participants with missing \",",
          "    \"occasions still contribute (no imputation). Likelihood-based estimates are consistent when the \",",
          "    \"missingness is ignorable given the model (missing at random given the modelled outcomes and covariates) \",",
          "    \"and the model is correctly specified; MAR is an assumption that the data cannot verify, and it does not \",",
          "    \"guarantee unbiased estimates in a finite sample.\"))"]
    return "\n".join(L) + "\n"


PLOT_SAFE = r"""# Optional plots and display tables never invalidate the fitted model: an error or warning here is recorded as a
# plot-specific note and the statistical tables above are kept.
sx_plot_issues <- character()
sx_plot_safe <- function(label, expr) {
  withCallingHandlers(tryCatch(expr, error = function(e) {
    sx_plot_issues <<- c(sx_plot_issues, paste0(label, " unavailable: ", conditionMessage(e))); NULL }),
    warning = function(w) { sx_plot_issues <<- c(sx_plot_issues, paste0(label, ": ", conditionMessage(w)))
      invokeRestart("muffleWarning") })
  invisible(NULL)
}
"""


def _safe_block(label: str, lines: list[str]) -> list[str]:
    """Wrap optional plot / display code so a failure there cannot fail the fit (STAT-38, N-09)."""
    if not lines:
        return []
    return [f"sx_plot_safe({r_str(label)}, {{"] + ["  " + ln for ln in lines] + ["})"]


# ---- generalized outcomes: GLMM (glmer / clmm / mblogit) and GEE (geepack) — v1.1 §11.4-11.7 -------

GLMM_HELPERS = r"""# Joint Wald test of each model term (all its coefficients) from a coefficient vector and covariance.
sx_wald_terms <- function(beta, V, assign, labels) {
  out <- lapply(seq_along(labels), function(j) {
    idx <- which(assign == j); idx <- idx[idx <= length(beta)]
    if (!length(idx)) return(NULL)
    b <- beta[idx]; W <- tryCatch(as.numeric(t(b) %*% solve(V[idx, idx, drop = FALSE]) %*% b), error = function(e) NA_real_)
    data.frame(term = labels[j], df = length(idx), Wald_chi2 = W, p = stats::pchisq(W, length(idx), lower.tail = FALSE))
  })
  do.call(rbind, out)
}
# Likelihood-ratio tests of droppable terms (marginality respected) by refitting without each.
sx_lr_terms <- function(fit, fixed, refit) {
  sc <- stats::drop.scope(fixed)
  do.call(rbind, lapply(sc, function(tl) {
    f0 <- stats::update(fixed, stats::as.formula(paste(". ~ . -", tl)))
    m0 <- tryCatch(refit(f0), error = function(e) NULL)
    if (is.null(m0)) return(data.frame(term = tl, df = NA_real_, LR_chi2 = NA_real_, p = NA_real_))
    lr <- 2 * (as.numeric(stats::logLik(fit)) - as.numeric(stats::logLik(m0)))
    d <- attr(stats::logLik(fit), "df") - attr(stats::logLik(m0), "df")
    data.frame(term = tl, df = d, LR_chi2 = lr, p = stats::pchisq(max(lr, 0), d, lower.tail = FALSE))
  }))
}
"""


def _outcome_lines(ds: Dataset, s: MixedSpec, y: str) -> list[str]:
    """sx_y: explicit outcome coding for the chosen family (event / ordered levels / baseline)."""
    from .eda import category_codes

    v = ds.var(s.outcome)
    if s.family == "gaussian":
        return [f"sx_d$sx_y <- sx_d${y}"]
    if s.family == "binomial":
        observed = [c for c in ds.levels(s.outcome) if c in set(ds.analysis_column(s.outcome).dropna().unique())]
        if v.is_categorical and v.reference_level in observed:
            observed = [v.reference_level] + [c for c in observed if c != v.reference_level]
        event = s.event if s.event is not None else observed[1]
        ref = next(c for c in observed if c != event)
        ev, rf = factor_label(ds, s.outcome, event), factor_label(ds, s.outcome, ref)
        cmp = f"as.character(sx_d${y}) == {r_str(ev)}" if v.is_categorical else f"sx_d${y} == {r_num(event)}"
        return [f"sx_d$sx_y <- as.integer({cmp})",
                f"sx_event <- {r_str(ev)}; sx_nonevent <- {r_str(rf)}  # modelled event vs reference"]
    _codes, labels = category_codes(ds, s.outcome)
    if s.family == "ordinal":
        return [f"sx_d$sx_y <- droplevels(factor(as.character(sx_d${y}), levels = {r_vec(labels)}, ordered = TRUE))",
                "if (nlevels(sx_d$sx_y) < 3) stop(\"Fewer than three outcome categories are observed.\")"]
    ref = s.reference if s.reference is not None else ds.levels(s.outcome)[0]
    return [f"sx_d$sx_y <- droplevels(factor(as.character(sx_d${y}), levels = {r_vec(labels)}))",
            f"sx_ref <- {r_str(factor_label(ds, s.outcome, ref))}",
            "if (!(sx_ref %in% levels(sx_d$sx_y))) stop(\"The reference category is not observed in the analysed rows.\")",
            "sx_d$sx_y <- stats::relevel(sx_d$sx_y, ref = sx_ref)",
            "if (nlevels(sx_d$sx_y) < 3) stop(\"Fewer than three outcome categories are observed.\")"]


def _build_generalized(ds: Dataset, s: MixedSpec, plot_paths: list[str], helpers: bool = True) -> str:
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    y = a(s.outcome)
    conf = r_num(s.conf)
    L = _prep(ds, s, helpers) + ["sx_dg <- NULL; sx_run <- NULL", GLMM_HELPERS] + _outcome_lines(ds, s, y) + [
        *_formula_r("sx_y", _fixed_rhs(ds, s), s),
        f"sx_z <- stats::qnorm(1 - (1 - {conf}) / 2)",
        "sx_checks <- character()",
    ]
    tslope = "sx_time" if s.time_type == "continuous" else "sx_tnum"
    grp = "sx_cluster/sx_id" if s.cluster else "sx_id"
    re = {"intercept": f"(1 | {grp})", "slope": f"(1 + {tslope} | {grp})",
          "slope_uncorrelated": f"(1 + {tslope} || {grp})", "none": ""}[s.random]
    if s.cluster and s.random not in ("intercept", "none"):
        re = "(1 | sx_cluster) + " + re.replace(grp, "sx_id")
    eng = s.engine
    if eng == "geepack":
        fam = "stats::binomial()" if s.family == "binomial" else "stats::gaussian()"
        waves = ", waves = sx_tidx" if s.time else ""
        L += [
            f"sx_fit <- geepack::geeglm(sx_fixed, id = sx_id, data = sx_d, family = {fam}, corstr = {r_str(s.gee_corstr)}{waves})",
            "sx_co <- as.data.frame(summary(sx_fit)$coefficients)",
            "sx_b <- sx_co$Estimate; sx_se <- sx_co[[\"Std.err\"]]",
            "sx_fx <- data.frame(term = rownames(sx_co), estimate = sx_b, robust_se = sx_se, Wald_chi2 = sx_co$Wald,",
            "  # upper tail from the Wald statistic: geepack's Pr(>|W|) is 1 - pchisq(), exactly 0 below ~1e-16 (W0-D02)",
            "  p = stats::pchisq(sx_co$Wald, 1, lower.tail = FALSE), ci_low = sx_b - sx_z * sx_se, ci_high = sx_b + sx_z * sx_se)",
        ]
        if s.family == "binomial":
            L += ["sx_fx$odds_ratio <- exp(sx_fx$estimate); sx_fx$or_ci_low <- exp(sx_fx$ci_low); sx_fx$or_ci_high <- exp(sx_fx$ci_high)"]
        L += [
            "sx_X <- stats::model.matrix(sx_fit)",
            "sx_terms <- sx_wald_terms(stats::coef(sx_fit), as.matrix(sx_fit$geese$vbeta), attr(sx_X, \"assign\"),",
            "  attr(stats::terms(sx_fixed), \"term.labels\"))",
            "sx_corr <- summary(sx_fit)$corr",
            "sx_qic <- tryCatch(geepack::QIC(sx_fit), error = function(e) NULL)",
            "sx_tabs <- list(",
            "  sx_table(\"Coefficients (population-average)\", sx_fx, notes = paste0(\"GEE estimates average (marginal) effects \",",
            "    \"over the population of participants, with robust (sandwich) standard errors that remain valid if the \",",
            "    \"working correlation is wrong. They answer a different question from mixed-model (subject-specific) \",",
            "    \"coefficients and are not interchangeable with them.\"" + (", \" Modelled event: \", sx_event, \".\"" if s.family == "binomial" else "") + ")),",
            "  sx_table(\"Term tests (robust Wald)\", sx_terms, notes = \"Joint Wald chi-square of each term's coefficients with the robust covariance.\"),",
            f"  sx_table(\"Working correlation\", data.frame(structure = {r_str(GEE_CORSTR[s.gee_corstr])},",
            "    parameter = if (is.null(sx_corr) || !nrow(sx_corr)) NA_character_ else rownames(sx_corr),",
            "    estimate = if (is.null(sx_corr) || !nrow(sx_corr)) NA_real_ else sx_corr$Estimate),",
            "    notes = \"Nuisance correlation used to weight observations within a participant; inference relies on the sandwich SE.\"),",
            "  sx_table(\"Model fit\", data.frame(observations = nrow(sx_d), participants = nlevels(droplevels(sx_d$sx_id)),",
            "    clusters_max_size = max(sx_counts), QIC = if (is.null(sx_qic)) NA_real_ else unname(sx_qic[[\"QIC\"]]),",
            "    scale = as.numeric(summary(sx_fit)$dispersion$Estimate[1]))))",
            "sx_beta <- stats::coef(sx_fit); sx_V <- as.matrix(sx_fit$geese$vbeta)",
            "if (nlevels(droplevels(sx_d$sx_id)) < 40) sx_checks <- c(sx_checks, paste0(\"Only \", nlevels(droplevels(sx_d$sx_id)),",
            "  \" participants: robust (sandwich) standard errors can be too small with few clusters.\"))",
        ]
        inference = "Robust (sandwich) Wald tests; population-average estimand."
    elif eng == "glmer":
        L += [
            f"sx_fit <- lme4::glmer(stats::update(sx_fixed, . ~ . + {re}), data = sx_d, family = stats::binomial(), nAGQ = {int(s.nagq)})",
            "sx_co <- as.data.frame(coef(summary(sx_fit)))",
            "sx_b <- sx_co[[1]]; sx_se <- sx_co[[2]]",
            "sx_fx <- data.frame(term = rownames(sx_co), log_odds = sx_b, se = sx_se, z = sx_co[[3]], p = sx_co[[4]],",
            "  odds_ratio = exp(sx_b), or_ci_low = exp(sx_b - sx_z * sx_se), or_ci_high = exp(sx_b + sx_z * sx_se))",
            "sx_terms <- sx_lr_terms(sx_fit, sx_fixed, function(f0) lme4::glmer(stats::update(f0, . ~ . + "
            + re + f"), data = sx_d, family = stats::binomial(), nAGQ = {int(s.nagq)}))",
            "sx_vc <- as.data.frame(lme4::VarCorr(sx_fit))",
            "sx_vc_tab <- data.frame(group = sx_vc$grp, term = sx_vc$var1, with = ifelse(is.na(sx_vc$var2), \"\", sx_vc$var2),",
            "  variance_or_cov = sx_vc$vcov, sd_or_corr = sx_vc$sdcor)",
            "sx_singular <- lme4::isSingular(sx_fit)",
            "sx_conv <- unlist(sx_fit@optinfo$conv$lme4$messages); sx_conv <- sx_conv[!grepl(\"singular\", sx_conv)]",
            "if (isTRUE(sx_singular)) sx_checks <- c(sx_checks, \"Singular fit: a random-effect variance is (near) zero or a correlation is +/-1. Simplify the random effects.\")",
            "if (length(sx_conv)) sx_checks <- c(sx_checks, paste(\"Convergence:\", sx_conv))",
            "sx_beta <- lme4::fixef(sx_fit); sx_V <- as.matrix(stats::vcov(sx_fit))",
            "sx_events <- sum(sx_d$sx_y); sx_ne <- nrow(sx_d) - sx_events",
            f"sx_tinv <- Filter(function(v) all(tapply(as.character(sx_d[[v]]), sx_d$sx_id, function(z) length(unique(z))) <= 1), "
            f"{r_vec([a(p) for p in s.predictors]) if s.predictors else 'character(0)'})  # constant within participants",
            "sx_tabs <- list(",
            "  sx_table(\"Fixed effects (log-odds and odds ratios)\", sx_fx, notes = paste0(\"Modelled event: \", sx_event,",
            "    \" (vs \", sx_nonevent, \"). Odds ratios are conditional (subject-specific): they hold the random effects \",",
            "    \"fixed. For a predictor that changes within participants they compare occasions of the same participant; \",",
            "    \"for a predictor that is constant within participants\", if (length(sx_tinv)) paste0(\" (here: \",",
            "    paste(sx_names[sx_tinv], collapse = \", \"), \")\") else \"\", \" they compare different participants with \",",
            "    \"the same random-effect value, NOT a within-person change. Neither is a population-average odds ratio, a \",",
            "    \"risk ratio or a causal effect. Wald z tests and CIs; estimation: \", " + r_str("Laplace approximation" if s.nagq == 1 else f"adaptive Gauss-Hermite quadrature ({s.nagq} points)") + ", \".\")),",
            "  sx_table(\"Term tests (likelihood-ratio)\", sx_terms, notes = \"Each term dropped in turn (marginality respected) and the model refitted.\"),",
            "  sx_table(\"Random effects (variance components, logit scale)\", sx_vc_tab),",
            "  sx_table(\"Model fit\", data.frame(observations = nrow(sx_d), participants = nlevels(droplevels(sx_d$sx_id)),",
            "    events = sx_events, non_events = sx_ne, logLik = as.numeric(stats::logLik(sx_fit)), AIC = stats::AIC(sx_fit),",
            "    BIC = stats::BIC(sx_fit), singular = sx_singular, converged = !length(sx_conv))))",
        ]
        L += _safe_block("Predicted probabilities (table and plot)", _glmm_probabilities(ds, s, plot_paths[:1]))
        inference = "Wald z tests (Laplace/AGQ likelihood); likelihood-ratio term tests. No denominator-df procedure (lmerTest does not apply to GLMMs)."
    elif eng == "clmm":
        L += [
            f"sx_fit <- ordinal::clmm(stats::update(sx_fixed, . ~ . + {re}), data = sx_d, link = \"logit\", nAGQ = {int(s.nagq)})",
            "sx_co <- as.data.frame(summary(sx_fit)$coefficients)",
            "sx_isb <- rownames(sx_co) %in% names(sx_fit$beta)",
            "sx_bb <- sx_co[sx_isb, , drop = FALSE]; sx_th <- sx_co[!sx_isb, , drop = FALSE]",
            "sx_fx <- data.frame(term = rownames(sx_bb), log_odds = sx_bb[[1]], se = sx_bb[[2]], z = sx_bb[[3]], p = sx_bb[[4]],",
            "  odds_ratio = exp(sx_bb[[1]]), or_ci_low = exp(sx_bb[[1]] - sx_z * sx_bb[[2]]), or_ci_high = exp(sx_bb[[1]] + sx_z * sx_bb[[2]]))",
            "sx_Xc <- stats::model.matrix(sx_fixed, sx_d)",
            "sx_Vc <- as.matrix(stats::vcov(sx_fit))[names(sx_fit$beta), names(sx_fit$beta), drop = FALSE]",
            "sx_terms <- sx_wald_terms(sx_fit$beta, sx_Vc, attr(sx_Xc, \"assign\")[-1], attr(stats::terms(sx_fixed), \"term.labels\"))",
            "sx_vcl <- ordinal::VarCorr(sx_fit)",
            "sx_vc_tab <- do.call(rbind, lapply(names(sx_vcl), function(g) { m <- as.matrix(sx_vcl[[g]])",
            "  data.frame(group = g, term = if (is.null(rownames(m))) \"(Intercept)\" else rownames(m), variance = diag(m),",
            "    sd = sqrt(diag(m))) }))",
            "sx_conv_ok <- identical(as.integer(sx_fit$optRes$convergence), 0L)",
            "if (!sx_conv_ok) sx_checks <- c(sx_checks, \"The optimizer reported a convergence problem.\")",
            "sx_condH <- summary(sx_fit)$condHess",
            "if (isTRUE(sx_condH > 1e4)) sx_checks <- c(sx_checks, sprintf(\"Large Hessian condition number (%.3g): estimates may be unstable.\", sx_condH))",
            "if (any(sx_vc_tab$variance < 1e-6)) sx_checks <- c(sx_checks, \"A random-effect variance is (near) zero.\")",
            "sx_small <- min(table(sx_d$sx_y))",
            "if (sx_small < 10) sx_checks <- c(sx_checks, sprintf(\"The smallest outcome category has only %d rows.\", sx_small))",
            "sx_tabs <- list(",
            "  sx_table(\"Fixed effects (cumulative logit)\", sx_fx, notes = paste0(\"Category order: \", paste(levels(sx_d$sx_y), collapse = \" < \"),",
            "    \". A positive coefficient (OR > 1) shifts responses towards higher categories, for the same participant \",",
            "    \"(conditional on the random effects). Proportional-odds model: one OR for every cut-point; the assumption is \",",
            "    \"NOT tested for this conditional (mixed) model. The nominal test of single-level ordinal regression is only a \",",
            "    \"marginal, auxiliary check: it ignores the participant dependence and is not direct evidence about the \",",
            "    \"conditional proportional-odds assumption of this model.\""
            + (", " + r_str(" Coding direction: " + ds.var(s.outcome).coding_direction + ".") if ds.var(s.outcome).coding_direction else "") + ")),",
            "  sx_table(\"Thresholds (cut-points)\", data.frame(cut = rownames(sx_th), estimate = sx_th[[1]], se = sx_th[[2]])),",
            "  sx_table(\"Term tests (joint Wald)\", sx_terms, notes = \"Joint Wald chi-square of each term's coefficients.\"),",
            "  sx_table(\"Random effects (variance components, latent logit scale)\", sx_vc_tab),",
            "  sx_table(\"Model fit\", data.frame(observations = nrow(sx_d), participants = nlevels(droplevels(sx_d$sx_id)),",
            "    categories = nlevels(sx_d$sx_y), logLik = as.numeric(stats::logLik(sx_fit)), AIC = stats::AIC(sx_fit),",
            "    BIC = stats::BIC(sx_fit), condition_hessian = sx_condH, converged = sx_conv_ok)))",
        ]
        inference = "Wald z tests and joint Wald term tests (" + ("Laplace approximation" if s.nagq == 1 else f"AGQ, {s.nagq} points") + "). Not a Gaussian model."
    else:  # mblogit
        L += [
            "sx_fit <- mclogit::mblogit(sx_fixed, random = ~ 1 | sx_id, data = sx_d, method = \"PQL\")",
            "sx_s <- summary(sx_fit)",
            "sx_co <- as.data.frame(sx_s$coefficients)",
            "sx_parts <- do.call(rbind, strsplit(rownames(sx_co), \"~\", fixed = TRUE))",
            "sx_fx <- data.frame(category = sx_parts[, 1], term = sx_parts[, 2], B = sx_co[[1]], se = sx_co[[2]], z = sx_co[[3]],",
            "  p = sx_co[[4]], RRR = exp(sx_co[[1]]), ci_low = exp(sx_co[[1]] - sx_z * sx_co[[2]]), ci_high = exp(sx_co[[1]] + sx_z * sx_co[[2]]))",
            "sx_Vb <- as.matrix(sx_s$vcov.coef)",
            "sx_tl <- attr(stats::terms(sx_fixed), \"term.labels\")",
            "sx_Xa <- attr(stats::model.matrix(sx_fixed, sx_d), \"assign\")",
            "sx_assign <- sx_Xa[match(sx_parts[, 2], colnames(stats::model.matrix(sx_fixed, sx_d)))]",
            "sx_terms <- sx_wald_terms(sx_co[[1]], sx_Vb, sx_assign, sx_tl)",
            "sx_vcm <- as.matrix(sx_fit$VarCov[[1]])",
            "sx_vc_tab <- data.frame(category_contrast = rownames(sx_vcm), variance = diag(sx_vcm), sd = sqrt(diag(sx_vcm)))",
            "if (!isTRUE(sx_fit$converged)) sx_checks <- c(sx_checks, \"The PQL algorithm did not converge.\")",
            "sx_small <- min(table(sx_d$sx_y))",
            "if (sx_small < 10) sx_checks <- c(sx_checks, sprintf(\"The smallest outcome category has only %d rows.\", sx_small))",
            "sx_tabs <- list(",
            "  sx_table(\"Fixed effects (baseline-category logits)\", sx_fx, notes = paste0(\"Each category is compared with the \",",
            "    \"reference '\", sx_ref, \"'. RRR = conditional relative risk ratio. Wald z tests and CIs.\")),",
            "  sx_table(\"Term tests (joint Wald)\", sx_terms, notes = paste0(\"Joint Wald test of each term over all outcome \",",
            "    \"contrasts. Likelihood-ratio tests are not available: PQL maximizes a quasi-likelihood.\")),",
            "  sx_table(\"Random intercepts (variance per category contrast)\", sx_vc_tab),",
            "  sx_table(\"Model fit\", data.frame(observations = nrow(sx_d), participants = nlevels(droplevels(sx_d$sx_id)),",
            "    categories = nlevels(sx_d$sx_y), deviance = sx_fit$deviance, iterations = sx_fit$iter, converged = isTRUE(sx_fit$converged),",
            "    estimation = \"PQL (penalized quasi-likelihood)\")))",
        ]
        inference = ("Approximate: penalized quasi-likelihood (PQL, mclogit::mblogit). PQL can underestimate random-effect "
                     "variances and bias fixed effects towards zero, especially with few observations per participant or "
                     "rare categories. Wald tests only.")
    if s.time:
        L.append("sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Outcome availability by time point\", sx_av, notes = "
                 "\"Observed = non-missing outcome. Time points with 0 observed values are structurally unobserved and "
                 "contribute no rows; one inside the observed time range stays inside that range (it is not outside "
                 "it), but no data exist there.\")")
    miss = ("GEE uses every available observation without weighting: ordinary (unweighted) GEE is consistent when "
            "missingness does not depend on the outcomes (MCAR, or missingness explained by the covariates in the "
            "model); under MAR that depends on observed outcomes it can be biased, and weighted GEE or multiple "
            "imputation (not done here) would need further assumptions."
            if eng == "geepack" else
            "Every available observation is used (participants with missing occasions still contribute). The "
            "likelihood-based estimates are consistent when missingness is ignorable given the model (MAR given the "
            "modelled outcomes and covariates) and the model is correct; MAR cannot be verified from the data."
            + (" PQL is an approximation, so even this holds only approximately." if eng == "mblogit" else ""))
    L += [
        f"sx_ident <- sx_identity(sx_d, sx_fixed, \"sx_y\", c(\"sx_id\"" + (", \"sx_cluster\"" if s.cluster else "")
        + "))",
        "sx_dg <- sx_diag(sx_fit, NULL)",
        f"sx_inference <- {r_str(inference)}",
        "sx_result <- list(tables = sx_tabs, checks = sx_checks, n_used = nrow(sx_d), n_excluded = nrow(dat) - nrow(sx_d),",
        "  identity = sx_ident, effective = sx_effective(sx_fit), plot_issues = I(sx_plot_issues), diagnostics = sx_dg[c(\"status\", \"flags\", \"optimizer\", \"apvar\")],",
        f"  notes = paste0(sx_inference, \" \", {r_str(miss)}))",
    ]
    if eng == "glmer":
        L += _safe_block("Random-effect plot", _extra_plots(s, plot_paths[1:2]))
    return "\n".join(L) + "\n"


def _glmm_probabilities(ds: Dataset, s: MixedSpec, paths: list[str]) -> list[str]:
    """Predicted probabilities across time (or the first predictor): conditional on a typical participant
    (random effects = 0) and population-average (averaged over simulated random effects)."""
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    xvar = "sx_time" if s.time else (a(s.predictors[0]) if s.predictors else None)
    if xvar is None:
        return []
    others = [a(p) for p in s.predictors if a(p) != xvar]
    xlab = r_str(ds.var(s.time).display_name) if s.time else f"sx_names[[{r_str(xvar)}]]"
    L = [
        "# ---- predicted probabilities (conditional vs population-average) ----",
        f"sx_xv <- sx_d${xvar}",
        "sx_grid <- if (is.factor(sx_xv)) factor(levels(sx_xv), levels = levels(sx_xv)) else seq(min(sx_xv), max(sx_xv), length.out = 40)",
        f"sx_held <- lapply(sx_d[, {r_vec(others) if others else 'character(0)'}, drop = FALSE],",
        "  function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
        f"sx_nd <- do.call(data.frame, c(list({xvar} = sx_grid), sx_held))",
    ]
    if s.time:
        L.append("sx_nd$sx_tnum <- if (is.factor(sx_nd$sx_time)) as.numeric(sx_nd$sx_time) else sx_nd$sx_time")
    L += [
        "sx_tt <- stats::delete.response(stats::terms(sx_fixed))",
        "sx_xlev <- lapply(Filter(is.factor, sx_d[, intersect(names(sx_d), all.vars(sx_tt)), drop = FALSE]), levels)",
        "sx_X <- stats::model.matrix(sx_tt, stats::model.frame(sx_tt, sx_nd, xlev = sx_xlev))[, names(sx_beta), drop = FALSE]",
        "sx_eta <- as.vector(sx_X %*% sx_beta); sx_eta_se <- sqrt(sx_pred_var(sx_X, sx_V))   # NA: ill-conditioned (AUD19-04)",
        f"set.seed({int(s.seed)})",
        "sx_tot <- matrix(0, 4000, nrow(sx_nd))",
        "for (sx_g in names(lme4::VarCorr(sx_fit))) {",
        "  sx_S <- as.matrix(lme4::VarCorr(sx_fit)[[sx_g]])",
        "  sx_B <- matrix(MASS::mvrnorm(4000, rep(0, ncol(sx_S)), sx_S), nrow = 4000)",
        "  sx_Z <- sapply(colnames(sx_S), function(cn) if (cn == \"(Intercept)\") rep(1, nrow(sx_nd)) else as.numeric(sx_nd[[cn]]))",
        "  sx_tot <- sx_tot + sx_B %*% t(matrix(sx_Z, nrow = nrow(sx_nd)))",
        "}",
        "sx_pa <- colMeans(stats::plogis(sweep(sx_tot, 2, sx_eta, \"+\")))",
        "sx_pred <- data.frame(x = sx_nd[[1]], conditional = stats::plogis(sx_eta),",
        "  ci_low = stats::plogis(sx_eta - sx_z * sx_eta_se), ci_high = stats::plogis(sx_eta + sx_z * sx_eta_se),",
        "  population_average = sx_pa)",
        f"names(sx_pred)[1] <- {r_str(xvar)}",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Predicted probabilities\", sx_pred[unique(round(seq(1, nrow(sx_pred), length.out = min(nrow(sx_pred), 8)))), ],",
        f"  notes = paste0(\"P(\", sx_event, \"). conditional = for a participant with random effects at 0 (CI from the fixed effects); \",",
        f"    \"population_average = averaged over 4,000 simulated participants (seed {int(s.seed)}). Other predictors held at their mean or first category.\",",
        "    if (anyNA(sx_eta_se)) paste0(\" \", sx_ill_ci) else \"\"))",
    ]
    if paths:
        L += [
            "sx_pl <- rbind(data.frame(x = sx_pred[[1]], p = sx_pred$conditional, type = \"Conditional (random effects = 0)\"),",
            "  data.frame(x = sx_pred[[1]], p = sx_pred$population_average, type = \"Population-average\"))",
            "sx_p <- ggplot2::ggplot(sx_pl, ggplot2::aes(x = x, y = p, colour = type, group = type)) +",
            "  (if (is.factor(sx_pl$x)) ggplot2::geom_point(size = 2.5) else NULL) + ggplot2::geom_line(linewidth = 1.1) +",
            "  (if (is.factor(sx_pred[[1]])) NULL else ggplot2::geom_ribbon(data = cbind(sx_pred, sx_xx = sx_pred[[1]]),",
            "    inherit.aes = FALSE, ggplot2::aes(x = sx_xx, ymin = ci_low, ymax = ci_high), alpha = 0.15)) +",
            "  ggplot2::coord_cartesian(ylim = c(0, 1)) +",
            f"  ggplot2::labs(title = paste0(\"Predicted probability of \", sx_event), x = {xlab},",
            "    y = \"Probability\", colour = NULL, subtitle = \"Conditional and population-average predictions differ in a logistic mixed model\") +",
            "  ggplot2::theme_minimal() + ggplot2::theme(legend.position = \"bottom\")",
            f"ggplot2::ggsave({r_str(paths[0])}, sx_p, width = 7, height = 4.8, dpi = 120)",
        ]
    return L


INFERENCE_NOTES = {
    "satterthwaite": "Inference: Satterthwaite degrees of freedom (lmerTest); Type III F-tests of fixed effects.",
    "kenward_roger": "Inference: Kenward-Roger degrees of freedom and small-sample adjusted covariance (lmerTest via "
                     "pbkrtest; REML); Type III F-tests of fixed effects.",
    "lrt": "Inference: coefficient t tests use Satterthwaite df; term tests are likelihood-ratio tests of ML refits "
           "(each term dropped in turn, marginality respected). These are model comparisons, not Type III F-tests.",
}


def _lme4_inference(s: MixedSpec) -> list[str]:
    """Coefficient table and term tests for lmerTest fits under the chosen inference method (§11.3)."""
    ddf = "\"Kenward-Roger\"" if s.inference == "kenward_roger" else "\"Satterthwaite\""
    L = [
        f"sx_co <- as.data.frame(coef(summary(sx_fit, ddf = {ddf})))",
        "sx_fx <- data.frame(term = rownames(sx_co), estimate = sx_co$Estimate, se = sx_co[[\"Std. Error\"]],",
        "  df = sx_co$df, t = sx_co[[\"t value\"]], p = sx_co[[\"Pr(>|t|)\"]])",
    ]
    if s.inference == "lrt":
        L += [
            "sx_ml <- methods::as(if (lme4::isREML(sx_fit)) stats::update(sx_fit, REML = FALSE) else sx_fit, \"lmerMod\")",
            "sx_at <- as.data.frame(stats::drop1(sx_ml, test = \"Chisq\"))[-1, , drop = FALSE]",
            "sx_terms <- data.frame(term = rownames(sx_at), df = sx_at$npar, LR_chi2 = sx_at$LRT, p = sx_at[[\"Pr(Chi)\"]])",
        ]
    else:
        L += [
            f"sx_at <- as.data.frame(stats::anova(sx_fit, type = 3, ddf = {ddf}))",
            "sx_terms <- data.frame(term = rownames(sx_at), F = sx_at[[\"F value\"]], df1 = sx_at$NumDF, df2 = sx_at$DenDF,",
            "  p = sx_at[[\"Pr(>F)\"]])",
        ]
    return L


def _extra_plots(s: MixedSpec, paths: list[str]) -> list[str]:
    """Random-effect (caterpillar) plot and residual autocorrelation plot (§15.5, §16.1)."""
    L: list[str] = []
    if len(paths) >= 1 and s.engine != "mmrm":
        L += [
            "# participant random intercepts; approximate 95% intervals from lme4 conditional variances where available",
            "sx_post_sd <- function(r) {",
            "  pv <- attr(r, \"condVar\"); if (is.null(pv)) pv <- attr(r, \"postVar\")",
            "  if (is.list(pv)) pv <- pv[[1]]   # uncorrelated (||) terms: one array per term; the first is the intercept",
            "  if (is.null(pv) || length(dim(pv)) != 3 || dim(pv)[3] != nrow(r)) return(rep(NA_real_, nrow(r)))",
            "  sqrt(pv[1, 1, ])",
            "}",
            "sx_re <- if (inherits(sx_fit, \"merMod\")) {",
            "  r <- lme4::ranef(sx_fit, condVar = TRUE)$sx_id; sdv <- sx_post_sd(r)",
            "  data.frame(id = rownames(r), value = r[[\"(Intercept)\"]], lo = r[[\"(Intercept)\"]] - 1.96 * sdv,",
            "             hi = r[[\"(Intercept)\"]] + 1.96 * sdv)",
            "} else { r <- nlme::ranef(sx_fit); r <- if (is.list(r) && !is.data.frame(r)) r[[length(r)]] else r",
            "  data.frame(id = rownames(r), value = r[[1]], lo = NA_real_, hi = NA_real_) }",
            "sx_re <- sx_re[order(sx_re$value), ]; sx_re$rank <- seq_len(nrow(sx_re))",
            "sx_has_ci <- !all(is.na(sx_re$lo))",
            "sx_p4 <- ggplot2::ggplot(sx_re, ggplot2::aes(x = rank, y = value)) +",
            "  ggplot2::geom_hline(yintercept = 0, linetype = 2) +",
            "  (if (!sx_has_ci) NULL else ggplot2::geom_errorbar(ggplot2::aes(ymin = lo, ymax = hi), colour = \"grey70\", width = 0)) +",
            "  ggplot2::geom_point(size = 0.8, colour = \"#2166ac\") +",
            "  ggplot2::labs(title = \"Random intercepts (participant deviations from the average)\",",
            "    subtitle = if (sx_has_ci) \"Sorted; bars = approximate 95% intervals (lme4 conditional variances)\" else",
            "      \"Sorted point predictions only: interval estimates are not available for this engine\",",
            "    x = \"Participants (sorted)\", y = \"Deviation\") +",
            "  ggplot2::theme_minimal()",
            f"ggplot2::ggsave({r_str(paths[0])}, sx_p4, width = 7, height = 4.5, dpi = 120)",
        ]
    if len(paths) >= 2:
        L += [
            "sx_acf <- data.frame(lag = 1:3, correlation = sx_lagcor); sx_acf <- sx_acf[!is.na(sx_acf$correlation), ]",
            "sx_p5 <- ggplot2::ggplot(sx_acf, ggplot2::aes(x = factor(lag), y = correlation)) +",
            "  ggplot2::geom_col(fill = \"#b2182b\", width = 0.5) + ggplot2::geom_hline(yintercept = 0) +",
            "  ggplot2::coord_cartesian(ylim = c(-1, 1)) +",
            "  ggplot2::labs(title = \"Residual autocorrelation within participants\", x = \"Lag (occasions apart)\",",
            "    y = \"Correlation\") + ggplot2::theme_minimal()",
            f"ggplot2::ggsave({r_str(paths[1])}, sx_p5, width = 6, height = 4, dpi = 120)",
        ]
    return L


def _trajectory(ds: Dataset, s: MixedSpec, paths: list[str]) -> list[str]:
    """Population-level trajectory (fixed effects) with CI, observed individual trajectories,
    and subject-specific (conditional) predictions for a few participants."""
    if not s.time or not paths:
        return []
    a = lambda n: alias(ds.var(n).alias)  # noqa: E731
    y = a(s.outcome)
    group = next((p for p in s.predictors if ds.var(p).is_categorical), None)
    g = a(group) if group else None
    others = [a(p) for p in s.predictors if p != group]
    cont = s.time_type != "categorical"
    L = [
        "# ---- trajectories ----",
        "sx_tv <- if (is.factor(sx_d$sx_time)) factor(levels(sx_d$sx_time), levels = levels(sx_d$sx_time)) else",
        "  seq(min(sx_d$sx_time), max(sx_d$sx_time), length.out = 50)",
        "sx_grid <- list(sx_time = sx_tv)",
    ]
    if g:
        L.append(f"sx_grid${g} <- factor(levels(sx_d${g}), levels = levels(sx_d${g}))")
    L += [
        f"sx_held <- lapply(sx_d[, {r_vec(others) if others else 'character(0)'}, drop = FALSE],",
        "  function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
        "sx_nd <- do.call(expand.grid, c(sx_grid, sx_held, list(KEEP.OUT.ATTRS = FALSE, stringsAsFactors = FALSE)))",
        "sx_nd$sx_tnum <- as.numeric(sx_nd$sx_time)",
        "sx_tt <- stats::delete.response(stats::terms(sx_fixed))",
        "sx_xlev <- lapply(Filter(is.factor, sx_d[, intersect(names(sx_d), all.vars(sx_tt)), drop = FALSE]), levels)",
        "sx_X <- stats::model.matrix(sx_tt, stats::model.frame(sx_tt, sx_nd, xlev = sx_xlev))",
        "sx_X <- sx_X[, names(sx_beta), drop = FALSE]",
        "sx_nd$predicted <- as.vector(sx_X %*% sx_beta)",
        "sx_se <- sqrt(sx_pred_var(sx_X, sx_V))   # NA where x V x' is too ill-conditioned for a reliable interval (AUD19-04)",
        f"sx_z <- stats::qnorm(1 - (1 - {r_num(s.conf)}) / 2)",
        "sx_nd$ci_low <- sx_nd$predicted - sx_z * sx_se; sx_nd$ci_high <- sx_nd$predicted + sx_z * sx_se",
        "# P1-03: predictions between or at time points without observed outcomes are model-based, not data",
        "sx_obs_t <- unique(as.numeric(sx_d$sx_tnum))",
        "sx_nd$basis <- if (is.factor(sx_d$sx_time)) \"at an observed time point\" else",
        "  ifelse(vapply(sx_nd$sx_tnum, function(x) any(abs(x - sx_obs_t) < 1e-8), TRUE),",
        "    \"at an observed time point\", \"model-based (no observed outcomes at this time)\")",
        "sx_held_txt <- if (length(sx_held)) paste(sprintf(\"%s = %s\", sx_names[names(sx_held)],",
        "  vapply(sx_held, function(v) if (is.factor(v)) as.character(v) else format(signif(v, 4)), \"\")), collapse = \"; \") else \"\"",
        "sx_tabs[[length(sx_tabs) + 1]] <- sx_table(\"Population-level trajectory\", sx_nd[, setdiff(names(sx_nd), \"sx_tnum\"), drop = FALSE],",
        "  notes = paste0(\"Fixed-effects (marginal, population-average) predictions with normal-approximation CI. \",",
        "    \"Rows marked model-based lie between observed time points or at a time with no observed outcome \",",
        "    \"(e.g. a wave missing for everyone): they are model predictions, not observed data\",",
        "    if (nzchar(sx_held_txt)) paste0(\"; other predictors held at: \", sx_held_txt) else \"\", \".\",",
        "    if (anyNA(sx_se)) paste0(\" \", sx_ill_ci) else \"\"))",
        f"set.seed({int(s.seed)})",
        f"sx_ids <- sample(levels(droplevels(sx_d$sx_id)), min({int(s.n_trajectories)}, nlevels(droplevels(sx_d$sx_id))))",
        "sx_obs <- sx_d[sx_d$sx_id %in% sx_ids, ]",
        f"sx_p <- ggplot2::ggplot() + ggplot2::geom_line(data = sx_obs, ggplot2::aes(x = sx_time, y = {y}, group = sx_id),",
        "  colour = \"grey60\", alpha = 0.45)",
    ]
    fill_g = f", fill = {g}, group = {g}" if g else ", group = 1"
    col_g = f", colour = {g}, group = {g}" if g else ", group = 1"
    if cont:
        L += [f"sx_p <- sx_p + ggplot2::geom_ribbon(data = sx_nd, ggplot2::aes(x = sx_time, ymin = ci_low, ymax = ci_high{fill_g}), alpha = 0.2, colour = NA) +",
              f"  ggplot2::geom_line(data = sx_nd, ggplot2::aes(x = sx_time, y = predicted{col_g}), linewidth = 1.3)"]
    else:
        L += [f"sx_p <- sx_p + ggplot2::geom_errorbar(data = sx_nd, ggplot2::aes(x = sx_time, ymin = ci_low, ymax = ci_high{col_g}), width = 0.15) +",
              f"  ggplot2::geom_line(data = sx_nd, ggplot2::aes(x = sx_time, y = predicted{col_g}), linewidth = 1.2) +",
              f"  ggplot2::geom_point(data = sx_nd, ggplot2::aes(x = sx_time, y = predicted{col_g}), size = 2.5)"]
    L += [
        "sx_p <- sx_p + ggplot2::labs(title = \"Population-level trajectory (fixed effects)\",",
        f"  subtitle = paste0(\"Grey: observed trajectories of \", length(sx_ids), \" randomly sampled participants (seed {int(s.seed)})\"),",
        f"  x = sx_names[[\"{a(s.time)}\"]], y = sx_names[[\"{y}\"]]"
        + (f", colour = sx_names[[\"{g}\"]], fill = sx_names[[\"{g}\"]]" if g else "") + ") +",
        "  ggplot2::theme_minimal(base_size = 12) + ggplot2::theme(legend.position = \"bottom\")",
        f"ggplot2::ggsave({r_str(paths[0])}, sx_p, width = 7.5, height = 5.2, dpi = 120)",
    ]
    if len(paths) > 1:
        L += [
            "# conditional (participant-specific) predictions for 6 participants",
            "sx_six <- head(sx_ids, 6)",
            "sx_cd <- data.frame(sx_id = sx_d$sx_id, sx_time = sx_d$sx_time, observed = sx_d[[sx_used[1]]], conditional = as.numeric(sx_fitted))",
            "sx_cd <- sx_cd[sx_cd$sx_id %in% sx_six, ]",
            "sx_p2 <- ggplot2::ggplot(sx_cd, ggplot2::aes(x = sx_time, group = sx_id)) +",
            "  ggplot2::geom_point(ggplot2::aes(y = observed), colour = \"grey30\") +",
            "  ggplot2::geom_line(ggplot2::aes(y = conditional), colour = \"#b2182b\", linewidth = 1) +",
            "  ggplot2::facet_wrap(~ sx_id) +",
            "  ggplot2::labs(title = \"Conditional (participant-specific) predictions\",",
            "    subtitle = " + r_str("Red: fitted values including each participant's random effects" if s.engine != "mmrm"
                                     else "Red: marginal fitted values (mmrm has no random effects)") + ",",
            f"    x = sx_names[[\"{a(s.time)}\"]], y = sx_names[[\"{y}\"]]) + ggplot2::theme_minimal(base_size = 11)",
            f"ggplot2::ggsave({r_str(paths[1])}, sx_p2, width = 7.5, height = 5.2, dpi = 120)",
        ]
    if len(paths) > 2:
        L += [
            "sx_p3 <- ggplot2::ggplot(data.frame(fitted = as.numeric(sx_fitted), residual = as.numeric(sx_resid)),",
            "  ggplot2::aes(fitted, residual)) + ggplot2::geom_point(alpha = 0.3) + ggplot2::geom_hline(yintercept = 0, linetype = 2) +",
            "  (if (length(unique(round(as.numeric(sx_fitted), 8))) > 20) ggplot2::geom_smooth(method = \"loess\", formula = y ~ x,",
            "    se = FALSE, colour = \"#b2182b\") else NULL) +",
            "  ggplot2::labs(title = \"Residuals vs fitted\") + ggplot2::theme_minimal()",
            f"ggplot2::ggsave({r_str(paths[2])}, sx_p3, width = 6.5, height = 4.5, dpi = 120)",
        ]
    return L


def _internal_names(ds: Dataset, s: MixedSpec) -> dict[str, str]:
    out = {"sx_id": ds.var(s.id).display_name}
    if s.time:
        out["sx_time"] = ds.var(s.time).display_name
        out["sx_tnum"] = ds.var(s.time).display_name
    if s.cluster:
        out["sx_cluster"] = ds.var(s.cluster).display_name
    return out


def text_time_problem(ds: Dataset, s: MixedSpec) -> str:
    """OWNER-DQ-02: a TEXT time variable has no numeric spacing and its default (alphabetical) level order is a display
    fallback only. Structures whose inference depends on the spacing of the occasions (random time slopes, continuous-
    time AR(1)) are refused for text time, because equal spacing would be inferred from labels; structures that depend
    on the ORDER of the occasions (AR(1) on the occasion index, nlme or GEE) need an explicitly declared category order.
    "" when the specification does not depend on either (categorical time means, random intercepts, unstructured)."""
    if not s.time:
        return ""
    v = ds.var(s.time)
    if not v.is_categorical or v.storage is Storage.NUMERIC:
        return ""
    name = v.display_name
    if s.random in ("slope", "slope_uncorrelated") and s.estimator != "gee":
        return (f"A random time slope needs the actual spacing of the occasions, but the time variable '{name}' is text: "
                "its occasion number would treat the occasions as equally spaced, which is never inferred from labels. "
                "Use a numeric time variable (e.g. months since baseline) or a random intercept.")
    if s.residual == "car1" and s.estimator != "gee":
        return (f"Continuous-time AR(1) uses the actual time values, but the time variable '{name}' is text (no "
                "spacing). Use a numeric time variable, or AR(1) on the occasion order with a declared category order.")
    if (s.residual == "ar1" and s.estimator != "gee") or (s.estimator == "gee" and s.gee_corstr == "ar1"):
        if not v.category_order:
            levels = [ds.level_label(s.time, c) for c in ds.levels(s.time)]
            return (f"AR(1) uses the order of the occasions, and the text time variable '{name}' has no declared order: "
                    "its default alphabetical order (" + " → ".join(levels[:8]) + (" → …" if len(levels) > 8 else "")
                    + ") is a display fallback and is never used for inference. Set the category order of "
                    f"'{name}' in the Dataset Explorer (the chronological order of the occasions) and fit again.")
    return ""


def text_time_order_warning(ds: Dataset, time: str | None) -> str:
    """Owner-approved alpha.4 disposition (AUD17 design question): text time levels keep their order (alphabetical
    unless the user set a category order); say so when that default order is in use."""
    if not time:
        return ""
    v = ds.var(time)
    if not v.is_categorical or v.storage is Storage.NUMERIC or v.category_order:
        return ""
    levels = [ds.level_label(time, c) for c in ds.levels(time)]
    return ("Time order: the text time variable '" + v.display_name + "' uses its default alphabetical level order ("
            + " → ".join(levels[:8]) + (" → …" if len(levels) > 8 else "") + ") for display and as the reference "
            "occasion of the time coefficients; no test of this model depends on that order and no spacing is assumed "
            "(OWNER-DQ-02). If the occasions are in a different order, set the category order in the Dataset Explorer "
            "and fit again.")


def run(session: RSession, ds: Dataset, s: MixedSpec) -> tuple[AnalysisResult, dict[str, bytes]]:
    if s.structured is not None:                 # v1.6.0 L01-L05: structured models have their own route
        from .mixed_struct import run as run_structured
        return run_structured(session, ds, s)
    from .framework import _alias_map, _as_list, _parse_table, _rename
    from .measurement import record

    from .longitudinal_preflight import preflight

    ds = view(ds, s)
    pre = preflight(ds, s.outcome, s.id, s.time, s.predictors, s)
    paths = [session.new_plot_path() for _ in range(5)]  # 3 trajectory/diagnostic + random effects + ACF
    body = build(ds, s, [p.as_posix() for p in paths])
    from .plots import mixed_payload_r, parse as parse_plot

    body += mixed_payload_r(ds, s)        # B-07: plot data from the same fitted object, same run (never fatal)
    from .pred_basis import mixed_r

    body += mixed_r(s.engine, s.family, s.conf)   # REQ-10 (alpha.7): stored prediction basis, same run (never fatal)
    pk = ENGINE_PACKAGES[s.engine] + (["pbkrtest"] if s.inference == "kenward_roger" else [])
    title = ENGINE_TITLES[s.engine]
    result, raw = session.run(ds, kind="mixed_model", title=title, body=body, packages=pk + ["ggplot2"],
                              inputs={"spec": s.to_dict(), "filters": [f.describe() for f in ds.filters]})
    result.missing_data = ("All available observations (complete on the model variables within each row). "
                           + ("Unweighted GEE: valid under MCAR or covariate-dependent missingness, not in general "
                              "under outcome-dependent MAR." if s.estimator == "gee" else
                              "Likelihood-based: valid if missingness is ignorable given the model (MAR, correct "
                              "model); an assumption, not verifiable from the data."))
    result.seed = s.seed
    if s.source and not (s.origin and spec_diff(s.origin, s)):
        result.messages.append(f"Refit: {s.source}.")
    tw = text_time_order_warning(ds, s.time)
    if tw:
        result.messages.append(tw)
    record(result, ds)
    artifacts: dict[str, bytes] = {}
    if raw is None:
        return result, artifacts
    names = _alias_map(ds)
    extra = _internal_names(ds, s)
    for t in _as_list(raw.get("tables")):
        result.tables.append(_parse_table(t, names, extra))
    result.n_used = raw.get("n_used")
    result.values["n_excluded"] = raw.get("n_excluded")
    result.values["notes"] = ["".join(str(x) for x in _as_list(raw.get("notes")))]
    if pre.analysis_range is not None and s.time:
        result.values["analysis_range"] = pre._range_text(ds)
        # P1-03: the min-max range alone can hide a wave absent for everyone
        result.values["observed_time_points"] = (pre.observed_text(ds) + (
            f" (absent for everyone inside the range: "
            f"{', '.join(ds.level_label(s.time, c) for c in pre.interior_absent)})" if pre.interior_absent else ""))
    for w in pre.warnings:
        result.messages.append(f"Check: {w}")
        if result.status is Status.OK:
            result.status = Status.WARNING
    result.values.setdefault("notes", [])
    result.values["notes"] = list(result.values["notes"]) + pre.notes
    from .interpret import brief

    eff = raw.get("effective") if isinstance(raw.get("effective"), dict) else {}   # B3-MAN-02: the fitted terms
    fixed = [x for x in _as_list(eff.get("fixed")) if isinstance(x, str)]
    # v1.4.0 audit P4-2: an unreadable fitted formula (empty list) falls back to the stored structure / labels
    result.values["interpretation"] = brief(result, terms=fixed or None)
    result.values["engine_choice"] = s.engine
    result.values["family"] = FAMILIES[s.family]
    result.values["estimator"] = ESTIMATORS[s.estimator]
    result.values["inference"] = (INFERENCE_NOTES[s.inference] if s.engine == "lme4" else
                                  result.values["notes"][0] if s.family != "gaussian" or s.estimator == "gee" else
                                  "nlme containment df" if s.engine == "nlme" else "mmrm Satterthwaite df")
    for note in _as_list(raw.get("plot_issues")):
        result.messages.append(f"Plot note: {note}")   # optional visual only: the fit and its tables stand
    if isinstance(raw.get("identity"), dict):
        from .descriptor import parse_identity

        result.values["identity"] = parse_identity(raw["identity"])
    dg = raw.get("diagnostics")
    if isinstance(dg, dict):
        result.values["diagnostics"] = {"status": str(_as_list(dg.get("status"))[0] if dg.get("status") else ""),
                                        "flags": [str(f) for f in _as_list(dg.get("flags"))],
                                        "optimizer": str(_as_list(dg.get("optimizer"))[0] if dg.get("optimizer") else ""),
                                        "apvar": str(_as_list(dg.get("apvar"))[0] if dg.get("apvar") else "")}
    result.values["model_spec"] = canonical_spec(ds, s)
    tt = raw.get("time_transform")
    if centred(s) and isinstance(tt, dict):            # AUD19-04: the saved transformation
        c = float(_as_list(tt.get("centre"))[0])
        tname = ds.var(s.time).display_name
        result.values["time_transform"] = {
            "type": "centred ordinary polynomial", "variable": tname, "centre": c,
            "degree": int(_as_list(tt.get("degree"))[0]),
            "fixed_terms": f"{tname} - {c:.15g}" + (f", ({tname} - {c:.15g})^2" if s.time_type == "quadratic" else ""),
            "note": (f"Time is centred at {c:.15g} (the mean analysed {tname}) in the fixed-effect polynomial: the "
                     f"intercept is the expected outcome at {tname} = {c:.15g} and the linear coefficient is the slope "
                     "there. This is an exact reparametrization of the raw polynomial (same fitted values, likelihood "
                     "and tests of the highest-order term); predictions use the original time scale."
                     + (" The random time slope uses the original time values." if s.random in
                        ("slope", "slope_uncorrelated") else ""))}
        result.values["notes"] = list(result.values.get("notes") or []) + [result.values["time_transform"]["note"]]
    if raw.get("plot_data") is not None:
        from .plots import bind

        pdat = parse_plot(raw["plot_data"], "mixed_model")

        def _rn(text: str) -> str:            # the same names as the result tables (AUD11-04 / AUD11-08)
            text = _rename(str(text), names)
            for k2, v2 in extra.items():
                text = text.replace(k2, v2)
            return text
        tr = pdat.get("traj") if isinstance(pdat.get("traj"), dict) else {}
        if isinstance(tr.get("X_names"), list):
            tr["X_names_raw"] = list(tr["X_names"])        # R's own column names (sx_time<level> ...), AUD14-02a
            tr["X_names"] = [_rn(x) for x in tr["X_names"]]
        if isinstance(pdat.get("held_names"), list):
            pdat["held_names"] = [_rn(x) for x in pdat["held_names"]]
        result.values["plot_data"] = bind(pdat, result)
    if raw.get("pred_basis") is not None:       # REQ-10 (alpha.7): the stored prediction basis (aliases kept)
        from . import pred_basis as PB

        result.values["pred_basis"] = PB.bind(PB.parse(raw["pred_basis"], {**_alias_map(ds), **_internal_names(ds, s)}),
                                              result)
    checks = [str(c) for c in _as_list(raw.get("checks"))]
    # an R warning that a check already reports (e.g. lme4 convergence) is shown once
    result.messages = [m for m in result.messages if not any(m.removeprefix("R warning: ") in c for c in checks)]
    for c in checks:
        result.messages.append(f"Check: {c}")
        if result.status is Status.OK:
            result.status = Status.WARNING
    for p in paths:
        if p.is_file():
            key = f"plots/{p.name}"
            artifacts[key] = p.read_bytes()
            result.plots.append(key)
    check_fitted(result, ds, s, raw.get("effective"))
    attach_lineage(result, s)
    return result, artifacts


def check_fitted(result: AnalysisResult, ds: Dataset, s: MixedSpec, eff: Any) -> None:
    """J4: compare the fitted object with the request; a mismatch fails closed (no estimates shown as a valid fit)."""
    from ..core.schema import Table

    if result.status is Status.FAILED:
        return
    result.values["effective_spec"] = eff if isinstance(eff, dict) else None
    probs = effective_problems(ds, s, eff)
    if not probs:
        result.values["fit_check"] = "fitted model = requested specification"
        return
    result.values["fit_check"] = "FITTED MODEL DIFFERS FROM THE REQUEST"
    req = canonical_spec(ds, s)
    result.tables = [Table(name="Requested vs fitted specification", columns=["difference"], rows=[[p] for p in probs],
                           notes="Requested: " + "; ".join(f"{k} = {v}" for k, v in req.items() if k != "treatments")
                                 + ". The estimates of this fit are withheld because it is not the requested model.")]
    result.plots = []
    result.messages.insert(0, "Check: the fitted model is not the requested model (" + "; ".join(probs) + "). No "
                              "results are shown for it.")
    result.status = Status.FAILED


def attach_lineage(result: AnalysisResult, s: MixedSpec) -> None:
    """Origin and identity (01 §1): an unchanged transferred model is verified against its origin; a changed one is a
    *modified* model whose lineage and field-level differences are shown, never 'verified'."""
    if not s.descriptor:
        return
    from .descriptor import ModelDescriptor, attach_check, provenance

    diff = spec_diff(s.origin, s) if s.origin else []
    result.values["spec_diff"] = diff
    if not diff or s.descriptor.get("new_analysis"):
        attach_check(result, s.descriptor)
        return
    desc = ModelDescriptor.from_dict(s.descriptor)
    result.values["origin_model"] = desc.summary()
    result.values["provenance"] = provenance(desc, result)
    result.values["identity_check"] = "modified from the origin (a new model; no identity with the origin is claimed)"
    result.messages.insert(0, f"Note: modified model derived from {desc.source}. Changes: " + "; ".join(diff) + ".")


# ---- specification comparisons (§15.3, §14; v1.3.2 family-aware, STAT-17/19/23/33/34, UI-54) -----------------

COMPARISONS = {
    "time": "Time specifications (linear / quadratic / categorical)",
    "random": "Random effects (intercept / uncorrelated slope / correlated slope)",
    "residual": "Residual structure (independent / AR(1) / CAR(1)) — REML fits in nlme",
}


def comparison_capability(base: MixedSpec, which: str) -> str:
    """'' when this comparison is valid for the model's family and estimator, else the reason it is not offered
    (capability matrix, H9). Inherently invalid comparisons are refused with the supported alternative."""
    if base.estimator == "gee":
        if which == "random":
            return ("GEE has no random effects (it is a population-average model with a working correlation): there is "
                    "no random-effects comparison. Compare working correlations with 'Residual structure' (QIC/CIC).")
        return ""
    if base.family == "multinomial":
        return ("The multinomial mixed model is fitted by penalized quasi-likelihood (PQL): there is no likelihood, so "
                "likelihood-ratio tests and AIC/BIC comparisons are not available. Use the joint Wald term tests.")
    if base.residual == "unstructured":
        return {"time": "Unstructured models need categorical time; time specifications cannot be compared.",
                "random": "The unstructured marginal model has no random effects.",
                "residual": "The unstructured marginal model has no separate residual-correlation choice."}[which]
    if which == "residual" and base.family != "gaussian":
        return (f"{FAMILIES[base.family]} mixed models have no residual-correlation structure (it belongs to Gaussian "
                "models); compare random-effects structures, or use GEE with an AR(1) working correlation.")
    if which == "residual" and base.random == "none":
        return "Choose a random-effects model to compare residual structures."
    return ""


def comparison_variants(base: MixedSpec, which: str) -> list[tuple[str, MixedSpec]]:
    from dataclasses import replace

    why = comparison_capability(base, which)
    if why:
        raise MixedInputError(why)
    gauss = base.family == "gaussian" and base.estimator != "gee"
    if which == "time":
        # V133-STAT-01: only the time form (and, for Gaussian fits, REML -> ML) changes; terms are remapped to the time
        # form, and the random part, residual correlation, cluster and ID policy are kept exactly
        def tv(t: str) -> MixedSpec:
            terms = remap_time_terms(base.terms, base.time, t) if base.terms else None
            return replace(base, time_type=t, method="ML" if gauss else base.method, terms=terms,
                           centre_time=base.centre_time and t != "categorical")   # AUD19-04: no polynomial to centre
        return [(TIME_TYPES[t], tv(t)) for t in ("continuous", "quadratic", "categorical")]
    if which == "random":
        kinds = ("intercept", "slope_uncorrelated", "slope") if gauss or base.family == "binomial" else ("intercept", "slope")
        return [(RANDOM[r], replace(base, random=r, method="REML" if gauss else base.method)) for r in kinds]
    if base.estimator == "gee":
        return [(f"GEE {GEE_CORSTR[c]}", replace(base, gee_corstr=c)) for c in ("independence", "exchangeable", "ar1")]
    return [(RESIDUAL[r], replace(base, residual=r, method="REML", force_nlme=True))
            for r in ("independent", "ar1", "car1")]


def comparison_pairs(base: MixedSpec, which: str, variants: list[tuple[str, MixedSpec]]) -> list[dict[str, Any]]:
    """Nested pairs with the hypothesis-specific reference distribution, or the reason a pair is not tested."""
    from .covstruct import Structure, contrast

    out = []
    if base.estimator == "gee":
        if which == "time":   # mean structures: robust Wald test of the quadratic term (linear nested in quadratic)
            out.append({"a": 0, "b": 1, "kind": "wald", "null": "added time-form coefficient(s) = 0",
                        "reference": "robust (sandwich) Wald chi-square", "needs_interior": False})
        return out
    if which == "time":
        for a, b in ((0, 1), (0, 2), (1, 2)):
            out.append({"a": a, "b": b, "kind": "lr", "reference": "chisq", "needs_interior": False,
                        "null": f"{variants[a][0]} describes the time trend (the extra time parameters are 0)"})
        return out
    st = lambda v: Structure(MIXED_RANDOM.get(v.random, "ri"), v.residual, bool(v.cluster))  # noqa: E731
    for a in range(len(variants)):
        for b in range(len(variants)):
            if a == b:
                continue
            c = contrast(st(variants[a][1]), st(variants[b][1]))
            if c.nested:
                out.append({"a": a, "b": b, "kind": "lr", "reference": c.reference, "null": c.null,
                            "needs_interior": c.needs_interior, "df": c.df, "assumptions": c.assumptions})
            elif a < b and c.reason and which == "residual":
                out.append({"a": a, "b": b, "kind": "none", "reason": c.reason, "reference": "", "null": "",
                            "needs_interior": False})
    return out


def compare_specs(session: RSession, ds: Dataset, base: MixedSpec, which: str) -> tuple[AnalysisResult, dict]:
    from .framework import _alias_map, _as_list, _parse_table
    from .measurement import record

    ds = view(ds, base)
    variants = comparison_variants(base, which)
    for _, v in variants:
        validate(ds, v)
    gee = base.estimator == "gee"
    L = [MIXED_R_HELPERS + PLOT_SAFE, "sx_cmp <- list()"]
    for k, (label, v) in enumerate(variants, start=1):
        L.append(f"# ---- variant {k}: {label} ----")
        L.append("sx_cmp[[" + str(k) + "]] <- tryCatch({")
        L.append(build(ds, v, [], helpers=False).replace("sx_result <- list(", "sx_unused <- list("))
        L.append("  sx_dgv <- if (!is.null(sx_dg)) sx_dg else sx_diag(sx_fit, sx_run); sx_effv <- sx_effective(sx_fit)")
        if gee:
            L.append(f"  list(label = {r_str(label)}, engine = {r_str(v.engine)}, method = \"GEE (robust SE)\",")
            L.append("    n = nrow(sx_d), rows = sx_ident$rows, fit = sx_fit, clean = sx_dgv$clean, eff = sx_effv,")
            L.append("    flags = paste(sx_dgv$flags, collapse = \"; \"), status = sx_dgv$status,")
            L.append("    QIC = if (is.null(sx_qic)) NA_real_ else unname(sx_qic[[\"QIC\"]]),")
            L.append("    QICu = if (is.null(sx_qic)) NA_real_ else unname(sx_qic[[\"QICu\"]]),")
            L.append("    CIC = if (is.null(sx_qic)) NA_real_ else unname(sx_qic[[\"CIC\"]]))")
        else:
            L.append(f"  list(label = {r_str(label)}, engine = {r_str(v.engine)}, method = {r_str(_estimation(v))},")
            L.append("    logLik = as.numeric(stats::logLik(sx_fit)), df = sx_ic(sx_fit)$k, AIC = sx_ic(sx_fit)$aic,")
            L.append("    BIC = sx_ic(sx_fit)$bic, BIC_n = sx_ic(sx_fit)$n_bic, n = nrow(sx_d), rows = sx_ident$rows, eff = sx_effv,")
            L.append("    clean = sx_dgv$clean, status = sx_dgv$status, flags = paste(sx_dgv$flags, collapse = \"; \"),")
            L.append("    boundary = isTRUE(sx_dgv$singular) || isTRUE(sx_dgv$near_boundary))")
        L.append(f"}}, error = function(e) list(label = {r_str(label)}, error = conditionMessage(e)))")
    pairs = comparison_pairs(base, which, variants)
    L += [
        "sx_ok <- vapply(sx_cmp, function(x) is.null(x$error), TRUE)",
        "sx_fitrow <- function(x) if (is.null(x$error)) data.frame(model = x$label, engine = x$engine, estimation = x$method,",
        "  status = \"fitted\", diagnostics = x$status, " + (
            "n = x$n, QIC = x$QIC, QICu = x$QICu, CIC = x$CIC" if gee else
            "n = x$n, parameters = x$df, logLik = x$logLik, AIC = x$AIC, BIC = x$BIC, BIC_n = x$BIC_n")
        + ", reason = x$flags) else",
        "  data.frame(model = x$label, engine = NA_character_, estimation = NA_character_, status = \"failed\",",
        "    diagnostics = \"failed\", " + ("n = NA_real_, QIC = NA_real_, QICu = NA_real_, CIC = NA_real_" if gee else
                                          "n = NA_real_, parameters = NA_real_, logLik = NA_real_, AIC = NA_real_, "
                                          "BIC = NA_real_, BIC_n = NA_real_") + ", reason = x$error)",
        "sx_tab <- do.call(rbind, lapply(sx_cmp, sx_fitrow))",
        "sx_rows_same <- length(unique(vapply(sx_cmp[sx_ok], function(x) x$rows, \"\"))) <= 1",
        "sx_crit <- " + ("\"QIC\"" if gee else "\"AIC\""),
        "if (sum(sx_ok) >= 2 && sx_rows_same) {",
        "  sx_tab[[paste0(\"delta_\", sx_crit)]] <- sx_tab[[sx_crit]] - min(sx_tab[[sx_crit]], na.rm = TRUE)",
        "" if gee else ("  if (length(unique(stats::na.omit(sx_tab$BIC_n))) == 1) sx_tab$delta_BIC <- sx_tab$BIC - "
                        "min(sx_tab$BIC, na.rm = TRUE)"),
        "}",
        "sx_state <- if (!any(sx_ok)) \"failed: no variant could be fitted, so nothing is compared\" else if (sum(sx_ok) == 1)",
        "  \"incomplete: only one variant was fitted, so there is no comparison and no winner\" else if (!sx_rows_same)",
        "  \"invalid: the fitted variants used different rows, so their criteria and tests are not comparable\" else if (!all(sx_ok))",
        "  \"incomplete: some variants failed; the remaining ones are compared\" else \"complete\"",
        f"sx_tabs <- list(sx_table(\"Specification comparison\", sx_tab, notes = paste0({r_str(COMPARISONS[which])}, \". \",",
        "  " + r_str(_comparison_note(base, which)) + ", \" Comparison status: \", sx_state, \".\")))",
        "sx_lrt <- list()",
    ]
    for pr in pairs:
        a, b = pr["a"] + 1, pr["b"] + 1
        la, lb = variants[pr["a"]][0], variants[pr["b"]][0]
        if pr["kind"] == "none":
            L.append(f"sx_lrt[[length(sx_lrt) + 1]] <- data.frame(smaller = {r_str(la)}, larger = {r_str(lb)}, null_hypothesis = \"\",")
            L.append("  reference = \"none (not nested)\", LR_raw = NA_real_, LR = NA_real_, df = NA_real_, p = NA_real_,")
            L.append(f"  status = \"not tested\", reason = {r_str(pr['reason'])})")
            continue
        L += [f"if (sx_ok[{a}] && sx_ok[{b}]) {{", f"  sx_A <- sx_cmp[[{a}]]; sx_B <- sx_cmp[[{b}]]"]
        if pr["kind"] == "wald":
            # W0-D06: robust Wald of the added coefficients from the larger fit's sandwich covariance, upper tail.
            # (geepack's anova() re-evaluated the stored call - `waves = sx_tidx` not found, always withheld - and its
            # p is 1 - pchisq().) The smaller model's columns must be a subset of the larger model's.
            # Nesting is decided on the model matrices, not on coefficient names (FABLE-W0-02-03-R2-02: the preset
            # quadratic is poly(sx_time, 2, raw = TRUE), whose first column IS sx_time under another name).
            L += ["  sx_w <- tryCatch({ sx_bB <- stats::coef(sx_B$fit); sx_XA <- stats::model.matrix(sx_A$fit); sx_XB <- stats::model.matrix(sx_B$fit)",
                  "    if (nrow(sx_XA) != nrow(sx_XB)) stop(\"the two fits used different rows\")",
                  "    sx_map <- vapply(seq_len(ncol(sx_XA)), function(j) { m <- which(vapply(seq_len(ncol(sx_XB)), function(k)",
                  "      isTRUE(all.equal(unname(sx_XA[, j]), unname(sx_XB[, k]), tolerance = 1e-12)), logical(1))); if (length(m) == 1) m else NA_integer_ }, integer(1))",
                  "    sx_ex <- setdiff(seq_len(ncol(sx_XB)), sx_map)",
                  "    if (anyNA(sx_map) || !length(sx_ex)) stop(\"the smaller mean model is not nested in the larger one column by column\")",
                  "    sx_V <- as.matrix(sx_B$fit$geese$vbeta)",
                  "    sx_b <- unname(sx_bB)[sx_ex]; list(W = as.numeric(crossprod(sx_b, solve(sx_V[sx_ex, sx_ex, drop = FALSE], sx_b))), df = length(sx_ex)) },",
                  "    error = function(e) conditionMessage(e))",
                  "  sx_t <- if (is.character(sx_w)) list(LR_raw = NA_real_, LR = NA_real_, df = NA_real_, p = NA_real_,",
                  "    status = \"withheld\", reason = paste(\"the robust Wald comparison could not be computed:\", sx_w)) else",
                  "    list(LR_raw = sx_w$W, LR = sx_w$W, df = sx_w$df, p = stats::pchisq(sx_w$W, sx_w$df, lower.tail = FALSE), status = \"tested\", reason = \"\")"]
        else:
            L += [f"  sx_t <- sx_lr_test(sx_A$logLik, sx_B$logLik, sx_B$df - sx_A$df, {r_str(pr['reference'])})"]
        L += [
            "  if (!identical(sx_A$rows, sx_B$rows)) sx_t <- modifyList(sx_t, list(p = NA_real_, status = \"withheld\",",
            "    reason = \"the two fits used different rows\"))",
        ]
        if pr.get("needs_interior"):
            L += ["  if (identical(sx_t$status, \"tested\") && (isTRUE(sx_A$boundary) || isTRUE(sx_B$boundary))) sx_t <- modifyList(sx_t,",
                  "    list(p = NA_real_, status = \"withheld\", reason = paste0(\"a variance is at or near zero, so the covariance \",",
                  "    \"test has no regular reference distribution (compare by AIC/BIC)\")))"]
        L += [
            "  if (identical(sx_t$status, \"tested\") && !(isTRUE(sx_A$clean) && isTRUE(sx_B$clean))) sx_t$status <- \"provisional\"",
            "  if (identical(sx_t$status, \"provisional\")) sx_t$reason <- paste(c(if (nzchar(sx_t$reason)) sx_t$reason,",
            "    \"at least one fit is flagged (see diagnostics): the p-value is provisional, not clean evidence\"), collapse = \"; \")",
            f"  sx_lrt[[length(sx_lrt) + 1]] <- data.frame(smaller = {r_str(la)}, larger = {r_str(lb)}, null_hypothesis = {r_str(pr['null'])},",
            f"    reference = {r_str(_reference_label(pr))}, LR_raw = sx_t$LR_raw, LR = sx_t$LR, df = sx_t$df, p = sx_t$p,",
            "    status = sx_t$status, reason = sx_t$reason)",
            "} else {",
            f"  sx_lrt[[length(sx_lrt) + 1]] <- data.frame(smaller = {r_str(la)}, larger = {r_str(lb)}, null_hypothesis = {r_str(pr['null'])},",
            f"    reference = {r_str(_reference_label(pr))}, LR_raw = NA_real_, LR = NA_real_, df = NA_real_, p = NA_real_,",
            "    status = \"not tested\", reason = \"at least one of the two models could not be fitted\")",
            "}",
        ]
    test_name = "Robust Wald tests" if gee else "Likelihood-ratio tests"
    L += [
        f"if (length(sx_lrt)) sx_tabs[[2]] <- sx_table({r_str(test_name)}, do.call(rbind, sx_lrt), notes = "
        + r_str(_tests_note(base, which)) + ")",
        "sx_errors <- vapply(sx_cmp[!sx_ok], function(x) paste0(x$label, \": \", x$error), \"\")",
        "sx_n <- if (any(sx_ok)) max(vapply(sx_cmp[sx_ok], function(x) x$n, 0)) else 0",
        "sx_result <- list(tables = sx_tabs, checks = sx_errors, n_used = sx_n, n_excluded = nrow(dat) - sx_n, state = sx_state,",
        "  effective = lapply(sx_cmp, function(x) if (is.null(x$error)) x$eff else NULL))",
    ]
    body = "\n".join(L) + "\n"
    pk = ["lme4", "lmerTest", "nlme", "mmrm"] + (["geepack"] if gee else ["ordinal"] if base.family == "ordinal" else [])
    result, raw = session.run(ds, kind="mixed_comparison", title=f"Compare {which} specifications", body=body,
                              packages=pk, inputs={"base": base.to_dict(), "which": which})
    record(result, ds)
    if raw is None:
        return result, {}
    names = _alias_map(ds)
    for t in _as_list(raw.get("tables")):
        result.tables.append(_parse_table(t, names, _internal_names(ds, base)))
    result.n_used = raw.get("n_used")
    state = str(_as_list(raw.get("state"))[0]) if raw.get("state") else ""
    # J5: each variant is the requested one - read back from the fitted object, shown per row, fail closed otherwise
    effs = raw.get("effective") if isinstance(raw.get("effective"), list) else []
    bad = []
    cmp_tab = next((t for t in result.tables if t.name.startswith("Specification comparison")), None)
    for k, (label, v) in enumerate(variants):
        eff = effs[k] if k < len(effs) else None
        if not isinstance(eff, dict):
            continue                                                  # failed variant: reported as failed already
        probs = effective_problems(ds, v, eff)
        if probs:
            bad.append(f"{label}: " + "; ".join(probs))
        if cmp_tab is not None and k < len(cmp_tab.rows):
            if "fitted structure" not in cmp_tab.columns:
                cmp_tab.columns = cmp_tab.columns[:3] + ["fitted structure"] + cmp_tab.columns[3:]
                cmp_tab.rows = [r[:3] + [""] + r[3:] for r in cmp_tab.rows]
            cmp_tab.rows[k][3] = fitted_text(ds, v, eff)
    if cmp_tab is not None and "fitted structure" in cmp_tab.columns:
        cmp_tab.notes = (cmp_tab.notes or "") + (" 'fitted structure' is read back from each fitted R object (engine, "
                                                 "random part, residual correlation, grouping, number of fixed terms).")
    if which == "time" and base.family == "gaussian" and base.estimator == "mixed":
        result.messages.insert(0, ("Note: fixed-effect (time form) comparisons use ML fits; your model is "
                                   f"{base.method}." if base.method != "ML" else "Note: all time forms are ML fits.")
                               + f" Kept from your model: random effects {RANDOM[base.random]}, residual "
                                 f"{RESIDUAL[base.residual]}" + (f", cluster {ds.var(base.cluster).display_name}"
                                                                 if base.cluster else "") + ", fixed terms (time terms "
                                 "follow each time form).")
    if bad:
        result.messages.insert(0, "Check: a fitted variant is not the requested model, so nothing is compared ("
                               + " | ".join(bad) + ").")
        result.tables = [t for t in result.tables if t is cmp_tab]
        result.values["comparison_state"] = "failed: fitted structure differs from the request"
        result.status = Status.FAILED
        return result, {}
    result.values["comparison_state"] = state
    if state and state != "complete":
        result.messages.insert(0, f"Check: comparison {state}.")
        result.status = Status.FAILED if state.startswith("failed") else Status.WARNING
    for c in _as_list(raw.get("checks")):
        result.messages.append(f"Check: could not fit {c}")
        if result.status is Status.OK:
            result.status = Status.WARNING
    return result, {}


def fitted_text(ds: Dataset, s: MixedSpec, eff: dict[str, Any]) -> str:
    """Short description of what R fitted (from sx_effective), for comparison rows and reports."""
    import re

    cls = (_as_strs(eff.get("class")) or ["?"])[0]
    parts = [cls]
    blocks = eff.get("blocks") if isinstance(eff.get("blocks"), list) else []
    for b in blocks:
        if isinstance(b, dict):
            g = re.sub(r"\.\d+$", "", str(b.get("group", "")))
            g = {"sx_id": "participant", "sx_cluster": "cluster"}.get(g, g)
            cols = ["1" if c == "(Intercept)" else "time" for c in _as_strs(b.get("columns"))]
            parts.append(f"{g}: {'+'.join(cols)}" + (f" ({b.get('structure')})" if len(cols) > 1 else ""))
    cor = (_as_strs(eff.get("correlation")) or ["none"])[0]
    if cls == "lme":
        parts.append("residual " + {"none": "independent", "corAR1": "AR(1)", "corCAR1": "CAR(1)",
                                    "corARMA": "AR(1) (nlme corARMA p = 1)"}.get(cor, cor))
    if eff.get("corstr"):
        parts.append(f"working {(_as_strs(eff.get('corstr')) or [''])[0]}")
    m = (_as_strs(eff.get("method")) or [""])[0]
    if m:
        parts.append(m)
    parts.append(f"{len(effective_terms(ds, s, _as_strs(eff.get('fixed'))))} fixed terms")
    return "; ".join(parts)


def _estimation(v: MixedSpec) -> str:
    if v.family == "gaussian":
        return v.method
    return "ML (Laplace)" if v.nagq == 1 else f"ML (adaptive Gauss-Hermite, {v.nagq} points)"


def _reference_label(pr: dict[str, Any]) -> str:
    if pr["kind"] == "wald":
        return pr["reference"]
    if pr["reference"] == "mixture":
        df = int(pr.get("df") or 1)
        return f"50:50 mixture of {'a point mass at 0' if df == 1 else f'chi-square({df - 1})'} and chi-square({df}) (boundary null)"
    return "chi-square(df)"


def _comparison_note(base: MixedSpec, which: str) -> str:
    if base.estimator == "gee":
        return ("GEE has no likelihood: no AIC/BIC or likelihood-ratio test. QIC compares working correlations of the "
                "same mean model; QICu compares mean models; CIC is the trace penalty. Smaller is better; they are not "
                "p-values.")
    if base.family != "gaussian":
        return ("ML fits (" + ("Laplace approximation" if base.nagq == 1 else f"adaptive Gauss-Hermite, {base.nagq} points")
                + ") of the same likelihood family; never REML, which is a Gaussian-model method.")
    if which == "time":
        return "Fixed-effect comparisons use ML fits (REML likelihoods are not comparable across fixed effects)."
    return ("REML fits with an identical fixed part and rows, so their likelihoods compare covariance structures. "
            "BIC basis: n - p for nlme REML, n for lme4 REML; delta_BIC is shown only on a common basis.")


def _tests_note(base: MixedSpec, which: str) -> str:
    if base.estimator == "gee":
        return ("Robust (sandwich) Wald test of the added mean-structure coefficients (upper tail). Working correlations are "
                "compared by QIC only: GEE has no likelihood-ratio test.")
    return ("Nested pairs on identical rows. The reference distribution follows the tested null: a variance tested at 0 "
            "lies on the boundary (50:50 chi-square mixture); a covariance or a signed AR(1) phi is interior (chi-square); "
            "a CAR(1) phi lies in [0, 1), so phi = 0 is a boundary. AR(1) and CAR(1) are not nested: compare them by "
            "AIC. LR_raw is the unclamped statistic; a negligible negative value (> -1e-6) is set to 0, a material "
            "negative value withholds the p-value. 'provisional' = at least one fit is flagged (boundary, singular, "
            "convergence or optimizer fallback); the p-value is then not clean evidence.")
