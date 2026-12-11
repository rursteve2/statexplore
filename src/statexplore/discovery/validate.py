"""AMD validation (v1.3.3, 02 §2; V133-VAL-01): holdout, grouped K-fold CV (optionally repeated) and cluster-aware
bootstrap stability for a discovery search, with an explicit prediction target.

Design (J7):
- Splits are made in Python, BEFORE anything is fitted, from a seeded numpy PCG64 generator over the units of the target
  (rows, participants, clusters, or participants within clusters) and are saved as a manifest keyed by stable source-row
  numbers (R rownames) and composite unit keys. The same manifest is used for every candidate. Splits never depend on
  fitted performance.
- Each training part runs either the fixed candidate (conditional / post-selection assessment of a model chosen on all
  data) or the WHOLE selection pipeline (every candidate of the search fitted on the training part only, then the
  prespecified rule picks one): only the latter evaluates the search procedure honestly.
- R fits with the search's own model helpers (same formulas, structures, estimator and grouping), predicts the held-out
  rows for the declared target without using their outcomes, and returns per-row predictions; Python computes metrics
  (observation- and group-weighted), keeps failed folds with reasons and never imputes a failure.
- Bootstrap: resampled units get NEW synthetic participant (and, for new-cluster targets, cluster) IDs, so a unit drawn
  twice is two sampled units; the original IDs are kept for traceability.
"""
from __future__ import annotations

import csv
import io
import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

import numpy as np
import pandas as pd

from ..core import registry as _REG
from ..core.dataset import Dataset
from ..rbridge.codegen import r_str, r_vec

GRAMMAR = "validation-5"   # alpha.5 REQ-05: GLM families (count / Gamma metrics), metric kind, failure accounting,
# time-ordered (forecast) splits: target "forecast" + mode "time" (forward-chaining origins; training = earlier rows only)
# validation-4 = v1.3.6: execution ledger (plan / committed), exact-budget status, typed evidence schema 1
# validation-3 = v1.3.5: declared pool scopes, saved-specification fixed candidates, hard fit budget
# validation-2 = v1.3.4: a-priori pool, replayed stopping, per-sample caches, identity-keyed stability

TARGETS = {
    "rows": ("New independent observations",
             "rows are the sampling units (only for searches without repeated measures)"),
    "participant": ("New participants",
                    "all rows of a participant are in the same part; predictions use fixed effects only (the new "
                    "participant's random effects are unknown, i.e. zero)"),
    "cluster": ("New clusters (e.g. new schools)",
                "whole clusters with all their participants are held out; predictions use fixed effects only"),
    "participant_in_cluster": ("New participants in existing clusters",
                               "participants are split WITHIN each cluster, so every evaluated cluster also has training "
                               "participants; predictions use the cluster effect estimated from training participants "
                               "and a zero effect for the new participant (conditional on the cluster)"),
    # REQ-05 (alpha.5): time-ordered validation. For origins c1 < ... < cK, part k is tested on the rows with
    # c_k <= time (< c_{k+1}; the last part: every later row) and trained ONLY on rows with time < c_k (forward
    # chaining; one origin = a single forecast origin). All rows of a participant at or after the origin are test rows.
    "forecast": ("Later occasions (time-ordered forecast)",
                 "models are fitted only on rows before the forecast origin and predict the rows at or after it; a "
                 "participant seen in training keeps its estimated random effects (conditional forecast), a participant "
                 "with no earlier rows cannot be forecast and is excluded (counted); residual autocorrelation (AR / "
                 "CAR) is not used to forecast; GEE forecasts are population-average"),
}
MODES = {"holdout": "Holdout", "cv": "Grouped K-fold cross-validation", "bootstrap": "Bootstrap stability",
         "time": "Time-ordered split (forecast origins, forward chaining)"}
PIPELINES = {"pipeline": "Whole selection pipeline (search repeated inside each training part)",
             "fixed": "Fixed candidate (conditional on a model chosen on all data: post-selection, not independent)"}
RULES = {"p": "Smallest training p-value (natural-log tail) of the candidate's primary test (the search's discovery "
              "ranking); exact ties: lower candidate index",
         "aic": "Lowest training AIC (same likelihood basis for every candidate)"}
# alpha.7 (owner decision 1): single-level ordinal / multinomial. 42A-02: the one copy lives in core.registry.
SUPPORTED_FAMILIES = set(_REG.AMD_VALIDATION_FAMILIES)
CATEGORICAL_KINDS = ("ordinal", "multinomial")
# REQ-05: the held-out metrics of each outcome family (computed from the held-out predictions only; the R reproduction
# script recomputes them independently). Count families: response-scale errors plus the mean Poisson deviance (a count
# error for every count family; NB2's own deviance would depend on its estimated theta); Gamma: response-scale errors
# plus the mean Gamma deviance. Predictions are the response-scale mean (inverse link) of the training fit.
METRIC_KINDS = {"gaussian": ("RMSE", "MAE", "R2_out_of_sample"), "binary": ("log_loss", "Brier", "AUC"),
                "count": ("RMSE", "MAE", "R2_out_of_sample", "mean_poisson_deviance"),
                "gamma": ("RMSE", "MAE", "R2_out_of_sample", "mean_gamma_deviance"),
                # alpha.7 (owner decision 1, C-08): class-probability metrics, classes in their declared order
                # (ordinal: lowest first). log_loss = -mean log p(observed class) (p clipped to [1e-12, 1 - 1e-12] as
                # for binary); Brier_multiclass = mean over rows of sum over classes (p_k - 1[y = k])^2 (range 0..2);
                # accuracy = share of rows whose most probable class (ties: the lowest class) is the observed one;
                # ranked_probability_score (ordinal) = mean over rows of sum_{k<K} (F_k - 1[y <= k])^2 / (K - 1) with
                # F_k the cumulative predicted probability (range 0..1). Per-class metrics: class_performance.
                "ordinal": ("log_loss", "Brier_multiclass", "ranked_probability_score", "accuracy"),
                "multinomial": ("log_loss", "Brier_multiclass", "accuracy")}

# REQ-11: which stored blocks are per-row values and which are metrics (aggregates), for the Studio and exports. A metric
# is never drawn as if it were a row, and a per-row prediction is never summarized without its part and weighting.
RESULT_SCOPE = {
    "per_row": {"predictions": "one held-out prediction per test row (split, fold, row_id, observed, predicted, "
                               "participant, cluster)",
                "manifest": "planned fold of every analysed row in every split",
                "draws": "every drawn row of every bootstrap draw (position, source row, drawn unit)",
                "units": "every analysed row with its participant / cluster key"},
    "per_part": {"folds": "one record per planned part (status, reason, training / test sizes, selected candidate)",
                 "bootstrap": "one record per draw (status, reason, selected candidate, one coefficient)",
                 "realized": "requested vs realized test size per part",
                 "partition.parts": "exact training / test row digests per part"},
    "metric": {"performance": "held-out metrics: weighting 'fold' = one part's test rows; 'observation-weighted' = "
                              "pooled rows of a mode; unit-weighted = each participant / cluster once",
               "stability": "selection frequency and estimate percentiles over draws",
               "estimands": "sign stability and percentiles per selected coefficient over draws",
               "failure_accounting": "counts of planned / scored / failed / budget-stopped parts and draws"},
}


# REQ-05 (alpha.6): stable capability identifiers of every configuration AMD validation refuses, with the specific
# reason. Eligible: Gaussian / binary single-level, Gaussian LMM (non-mmrm), GEE, Poisson / NB2 / quasi-Poisson / Gamma
# (with or without exposure). Refused configurations are never approximated or silently replaced.
VALIDATION_CAPABILITIES = {
    "amd.validation.eligible": "eligible configuration (family metrics, training-only procedure, verified partitions)",
    # alpha.6 refusals lifted in alpha.7 (owner decision 1): single-level ordinal (ordinal::clm, logit) and multinomial
    # (nnet::multinom) searches are validated with class-probability metrics (METRIC_KINDS). The identifiers stay
    # registered for traceability of alpha.6 records; `refusals` no longer returns them.
    "amd.validation.family.ordinal": "ordinal searches (alpha.6 refusal, lifted in alpha.7: class-probability "
                                     "predictions with log loss / multiclass Brier / ranked probability score / accuracy "
                                     "and per-class metrics are implemented and verified)",
    "amd.validation.family.multinomial": "multinomial searches (alpha.6 refusal, lifted in alpha.7: class-probability "
                                         "predictions with log loss / multiclass Brier / accuracy and per-class metrics "
                                         "are implemented and verified)",
    # 42A-02 (owner scope amendment, 2026-12-08): deferred from v1.4 - the stable text is core.registry's
    # (amd_validation_deferred_text) plus the specific reason; a scope deferral, never a verified or failed result
    **{cap: _REG.amd_validation_deferred_text(cap) + " Reason: " + why for cap, why in {
        "amd.validation.family.glmm": "a marginal prediction for a new participant needs integration over the random "
                                      "effects; the inverse link of the fixed part is not that prediction",
        "amd.validation.family.clmm": "marginal class probabilities need integration over the random effects",
        "amd.validation.mmrm": "no qualified prediction contract for new participants exists for mmrm fits",
        "amd.validation.survey": "AMD searches take no verified survey design, so there is no design-aware sampling, "
                                 "weighting or design-based held-out metric (C-08: no survey validation without them)",
    }.items()},
    # BETA1-AUD-05 (beta.2): an UNAVAILABLE estimand of an eligible configuration (never returned by refusals(): the
    # validation runs; only this estimand is not produced - see coefficient_estimand_status / estimand_availability)
    **{cap: _REG.amd_validation_unavailable_text(cap) for cap in _REG.AMD_VALIDATION_UNAVAILABLE_ESTIMANDS},
    "amd.validation.rule.aic_quasi": "AIC selection rule for quasi-Poisson / Gamma (no likelihood comparison)",
    "amd.validation.rule.aic_gee": "AIC selection rule for GEE (no likelihood; QIC selection not implemented)",
    "amd.validation.rule.aic_per_model": "AIC selection rule with per-model complete cases (different training rows)",
    "amd.validation.rule.p_structure": "p rule for workflow B (structures are compared by information criteria)",
}
_FAMILY_CAPABILITY = {"ordinal": "amd.validation.family.ordinal", "multinomial": "amd.validation.family.multinomial",
                      "glmm": "amd.validation.family.glmm", "clmm": "amd.validation.family.clmm"}


def refusals(run: Any, cfg: "ValidationConfig") -> list[dict[str, str]]:
    """Every refused configuration of this run + settings: [{capability, reason}] ([] = the configuration is eligible)."""
    s = run.settings
    out = []

    def add(cap: str) -> None:
        out.append({"capability": cap, "reason": VALIDATION_CAPABILITIES[cap]})
    for cap in deferred(run, cfg):
        add(cap)
    if cfg.rule == "aic" and run.family in ("quasipoisson", "gamma"):
        add("amd.validation.rule.aic_quasi")
    if cfg.rule == "aic" and run.family == "gee":
        add("amd.validation.rule.aic_gee")
    if cfg.rule == "aic" and getattr(s, "sample", "shared") != "shared" and cfg.pipeline == "pipeline":
        add("amd.validation.rule.aic_per_model")
    if s.workflow == "structure" and cfg.rule == "p":
        add("amd.validation.rule.p_structure")
    return out


def _mmrm_structures(run: Any, cfg: "ValidationConfig | None") -> list[str]:
    """mmrm structures this validation could fit and predict: the locked workflow A structure, or (workflow B) every
    compared mmrm structure the whole pipeline could select, or the fixed candidate's own structure."""
    s = run.settings
    if not s.participant:
        return []
    if s.workflow != "structure":
        return [s.structure] if (s.structure or "").startswith("mmrm") else []
    if cfg is not None and cfg.pipeline == "fixed":
        row = next((r for r in getattr(run, "rows", []) or [] if _same_index(r.get("idx"), cfg.candidate)), None)
        st = str((row or {}).get("structure") or "")
        return [st] if st.startswith("mmrm") else []
    return [k for k in (s.structures or []) if str(k).startswith("mmrm")]


def _same_index(a: Any, b: Any) -> bool:
    try:
        return a is not None and b is not None and int(a) == int(b)
    except (TypeError, ValueError):
        return False


def declares_survey(run: Any) -> bool:
    """Whether a search declares a survey design / design weights (no shipped AMD route does: 42A-02 refuses it)."""
    s = run.settings
    return bool(getattr(s, "survey", None) or getattr(s, "design", "") == "survey" or getattr(s, "weights", None))


def deferred(run: Any, cfg: "ValidationConfig | None" = None) -> list[str]:
    """42A-02: the capability ids of the deferred configurations this validation request falls under (in a fixed
    order); [] = not deferred. Checked before anything is split or fitted."""
    out = []
    if run.family not in SUPPORTED_FAMILIES:
        out.append(_FAMILY_CAPABILITY.get(run.family, "amd.validation.family.glmm"))
    if _mmrm_structures(run, cfg):
        out.append("amd.validation.mmrm")
    if declares_survey(run):
        out.append("amd.validation.survey")
    return out


def deferral_notes(v: dict[str, Any], run: Any) -> list[str]:
    """A stored validation record whose configuration is now deferred (42A-02) is shown as recorded - its identities,
    configuration and numbers are never changed - with this note; [] otherwise. Read-only: nothing is refitted."""
    try:
        cfg = ValidationConfig.from_dict(dict(v.get("config") or {}))
        caps = deferred(run, cfg)
    except Exception:   # a historical record this version cannot interpret is still shown unchanged
        return []
    return [f"Historical record [{cap}]: produced before {_REG.AMD_VALIDATION_DEFERRAL}, when this configuration was "
            "not refused. It is shown exactly as recorded (same identities, partitions and numbers; nothing is refitted). "
            "AMD validation of this configuration is deferred from v1.4 and not qualified: this record is not "
            "evidence that it is supported." for cap in caps]


# ---- BETA1-AUD-05 (beta.2): availability of the bootstrap coefficient estimands ----------------------------------------
# Record schema 3 (beta.2) carries an explicit `coefficient_estimands` block, every bootstrap draw a `coef_status` and
# every stability row an `estimate_status`; the typed evidence is schema 2 (EVIDENCE_SCHEMA_VERSION). Records of schema
# <= 2 are never rewritten: estimand_availability() derives an honest, labelled reading of them.
# B3-MAN-04 (v1.4.0): record schema 4 = evidence schema 3 - canonical coefficient identities and SEPARATE display labels
# in every bootstrap coefficient field (draws, coefficient records, stability, estimands) and the recorded alias map
# (`coefficient_names`). Schema-3 records (beta.2 / beta.3) keep their layout and evidence schema 2.
RECORD_SCHEMA = 4
COEF_DECL_SCHEMA = 3            # the record schema that introduced the coefficient-estimand declaration (beta.2)
COEF_STATUS_SCHEMA = 1
# BETA2-AUD-08: the record schemas any version wrote (absent: the first v1.3 records; 2: v1.3.x to beta.1; 3: beta.2 /
# beta.3; 4: v1.4.0), and what schema 3 introduced - a record labelled older but carrying these is not what that schema
# wrote
KNOWN_RECORD_SCHEMAS = (2, COEF_DECL_SCHEMA, RECORD_SCHEMA)
# the typed-evidence schema each record schema declares (records of schema <= 2 have none: evidence schema 1)
EVIDENCE_OF_RECORD = {COEF_DECL_SCHEMA: 2, RECORD_SCHEMA: 3}
# per-draw bootstrap coef_status (record schema 3)
COEF_DRAW_STATUS = {"estimated": "a fitted draw with one or more coefficient records of the primary test",
                    "none": "a fitted draw whose selected candidate has no coefficient record of the primary test "
                            "(an empty valid draw)",
                    "unavailable": "a fitted draw of a search whose coefficient estimands are unavailable (nothing "
                                   "recorded; not zero)",
                    "not_fitted": "a failed or budget-stopped draw (no fit, no coefficient)"}
# per-candidate stability estimate_status (record schema 3)
STABILITY_ESTIMATE_STATUS = ("estimated", "no estimate", "not selected", "unavailable")


def coefficient_estimand_status(run: Any) -> dict[str, Any]:
    """The declared availability of this search's bootstrap coefficient estimands (stored in new records)."""
    cap = _REG.AMD_VALIDATION_COEF_UNAVAILABLE.get(getattr(run, "family", "") or "")
    if cap:
        return {"schema": COEF_STATUS_SCHEMA, "status": "unavailable", "capability": cap,
                "reason": VALIDATION_CAPABILITIES[cap]}
    return {"schema": COEF_STATUS_SCHEMA, "status": "supported", "capability": "", "reason": ""}


def _int0(x: Any) -> int:
    try:
        return int(x)
    except (TypeError, ValueError):
        return 0


def _missing(x: Any) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def estimand_availability(v: dict[str, Any]) -> dict[str, Any]:
    """Read-only reading of a validation record's bootstrap coefficient-estimand availability: status "supported",
    "unavailable" or "invalid" (a record of schema >= 3 whose declaration is missing, altered or inconsistent with its
    own draws), with the capability id, the reason and whether it was RECORDED or derived for a HISTORICAL record
    (schema <= 2, before beta.2). Never modifies the record."""
    modes = set((v.get("config") or {}).get("modes") or [])
    schema = _int0(v.get("schema"))
    kind = str(v.get("metric_kind") or "")
    want = _REG.AMD_VALIDATION_COEF_UNAVAILABLE.get(kind, "")      # categorical metric kinds equal the search family
    out: dict[str, Any] = {"bootstrap": "bootstrap" in modes, "record_schema": schema}
    blk = v.get("coefficient_estimands")
    raw = v.get("schema")
    if raw is not None and (isinstance(raw, bool) or raw not in KNOWN_RECORD_SCHEMAS):     # BETA2-AUD-08 (b)
        return {**out, "status": "invalid", "capability": want, "origin": "recorded",
                "reason": f"unknown validation record schema {raw!r} (this version reads records without a schema "
                          f"number and of schema {', '.join(map(str, KNOWN_RECORD_SCHEMAS))})"}
    if blk is None and schema < COEF_DECL_SCHEMA:
        newer = (["evidence_schema"] if "evidence_schema" in v else []) \
            + (["bootstrap coef_status"] if any("coef_status" in b for b in v.get("bootstrap") or []) else []) \
            + (["stability estimate_status"] if any("estimate_status" in r for r in v.get("stability") or []) else [])
        if newer:       # BETA2-AUD-08 (b): a schema-3 record relabelled as historical (declaration removed)
            return {**out, "status": "invalid", "capability": want, "origin": "recorded",
                    "reason": f"a record labelled schema {schema} carries fields introduced in schema {COEF_DECL_SCHEMA} "
                              f"({', '.join(newer)}) but no coefficient-estimand declaration: its schema or "
                              "declaration was altered"}
        if want:
            return {**out, "status": "unavailable", "capability": want, "origin": "historical",
                    "reason": VALIDATION_CAPABILITIES[want]}
        return {**out, "status": "supported", "capability": "", "origin": "historical", "reason": ""}
    problems = []
    if not isinstance(blk, dict):
        problems.append("the record has no coefficient-estimand declaration (required since validation record "
                        f"schema {COEF_DECL_SCHEMA})")
        blk = {}
    else:
        if schema < COEF_DECL_SCHEMA:
            problems.append(f"a coefficient-estimand declaration in a record of schema {schema} (introduced in schema "
                            f"{COEF_DECL_SCHEMA})")
        if blk.get("schema") != COEF_STATUS_SCHEMA:
            problems.append(f"unknown declaration schema {blk.get('schema')!r}")
        if schema in EVIDENCE_OF_RECORD and v.get("evidence_schema") != EVIDENCE_OF_RECORD[schema]:  # BETA2-AUD-08 (c)
            problems.append(f"typed-evidence schema {v.get('evidence_schema')!r} (a record of schema {schema} "
                            f"declares evidence schema {EVIDENCE_OF_RECORD[schema]})")
        problems += coefficient_layout_problems(v, schema)
        exp = ("unavailable", want) if want else ("supported", "")
        if (blk.get("status"), blk.get("capability") or "") != exp:
            problems.append(f"declared {blk.get('status')!r} [{blk.get('capability') or ''}] but a {kind or '?'} "
                            f"validation is {exp[0]}" + (f" [{exp[1]}]" if exp[1] else ""))
    if "bootstrap" in modes:
        bad = 0
        for b in v.get("bootstrap") or []:
            n = b.get("n_coef")
            if b.get("status") != "fitted":
                ok = b.get("coef_status") == "not_fitted"
            elif want:
                ok = b.get("coef_status") == "unavailable" and _missing(n)
            else:
                try:
                    ok = not _missing(n) and b.get("coef_status") == ("estimated" if float(n) > 0 else "none")
                except (TypeError, ValueError):
                    ok = False
            bad += not ok
        if bad:
            problems.append(f"{bad} bootstrap draw(s) with a coef_status that is missing or does not match the draw")
        if want and (v.get("estimands") or v.get("coefs")):
            problems.append("coefficient summaries are present although the estimand is unavailable")
        es = [r.get("estimate_status") for r in v.get("stability") or []]
        if any((x != "unavailable") if want else (x not in STABILITY_ESTIMATE_STATUS[:3]) for x in es):
            problems.append("a stability row's estimate_status is missing or does not match the declaration")
    if problems:
        return {**out, "status": "invalid", "capability": want, "origin": "recorded",
                "reason": "; ".join(problems)}
    return {**out, "status": blk["status"], "capability": blk.get("capability") or "", "origin": "recorded",
            "reason": blk.get("reason") or ""}


def coefficient_layout_problems(v: dict[str, Any], schema: int) -> list[str]:
    """B3-MAN-04: a record's coefficient layout must be the one its schema wrote - schema 4 carries the recorded alias
    map and a display label beside every canonical coefficient record; a record labelled schema 3 (or older) carrying
    schema-4 fields was relabelled."""
    newer = (["coefficient_names"] if "coefficient_names" in v else []) \
        + (["coefficient records with coefficient_label"] if any("coefficient_label" in c for c in v.get("coefs") or [])
           else []) \
        + (["stability coefficient_label"] if any("coefficient_label" in r for r in v.get("stability") or []) else [])
    if schema < RECORD_SCHEMA:
        return [f"a record labelled schema {schema} carries fields introduced in schema {RECORD_SCHEMA} "
                f"({', '.join(newer)})"] if newer else []
    out = []
    if not isinstance(v.get("coefficient_names"), dict):
        out.append("the record has no recorded coefficient display-name map (required since validation record schema "
                   f"{RECORD_SCHEMA})")
    if any("coefficient_label" not in c for c in v.get("coefs") or []):
        out.append("a coefficient record has no display label")
    return out


def estimand_notes(v: dict[str, Any], av: dict[str, Any] | None = None) -> list[str]:
    """User-facing statements of the record's coefficient-estimand availability ([] = supported, or no bootstrap)."""
    av = av or estimand_availability(v)
    if av["status"] == "invalid":
        return ["Bootstrap coefficient estimands: INVALID STATUS - " + av["reason"] + ". The record's coefficient "
                "summaries are not shown as estimates; this record is not evidence of a coefficient estimand."]
    if av["status"] != "unavailable" or not av["bootstrap"]:
        return []
    cap = av["capability"]
    if av["origin"] == "historical":
        return [f"Historical record [{cap}]: recorded by an earlier version (validation record schema "
                f"{av['record_schema']}) before this unavailability was disclosed. Its bootstrap draws carry no "
                "coefficient (n_coef = 0 there means 'not recorded', not zero coefficients and not an estimate), its "
                "estimand table is empty and its stored reproduction script's coefficient-identity check passed over "
                "zero records - none of this is evidence of a coefficient estimate. The record is shown exactly as "
                "recorded; nothing is refitted. " + VALIDATION_CAPABILITIES[cap]]
    return [f"[{cap}] " + (av["reason"] or VALIDATION_CAPABILITIES[cap])]


def estimand_status_records(v: dict[str, Any]) -> list[dict[str, Any]]:
    """Evidence schema 2: the one-row typed status of the bootstrap coefficient estimands (bootstrap_estimand_status.csv),
    recomputed independently by the reproduction script."""
    av = estimand_availability(v)
    fitted = [b for b in v.get("bootstrap") or [] if b.get("status") == "fitted"]
    return [{"estimand": "bootstrap coefficient estimands", "status": av["status"], "capability": av["capability"],
             "fitted_draws": len(fitted),
             "draws_with_coefficients": sum(1 for b in fitted if b.get("coef_status") == "estimated"),
             "coefficient_records": len(v.get("coefs") or [])}]


def metric_kind(run: Any) -> str:
    fam = getattr(run, "family", "")
    if fam == "binomial" or getattr(run.settings, "family", "") == "binomial":
        return "binary"
    if fam in CATEGORICAL_KINDS:
        return fam
    return {"poisson": "count", "nb2": "count", "quasipoisson": "count", "gamma": "gamma"}.get(fam, "gaussian")


class ValidationError(ValueError):
    def __init__(self, msg: str = "", capabilities: list[str] | None = None):
        super().__init__(msg)
        self.capabilities = list(capabilities or [])


@dataclass
class ValidationConfig:
    target: str = "participant"
    modes: list[str] = field(default_factory=lambda: ["holdout", "cv"])
    pipeline: str = "pipeline"
    candidate: int | None = None          # fixed mode: candidate index (row "idx")
    rule: str = "p"
    holdout_fraction: float = 0.2
    k: int = 5
    repeats: int = 1
    B: int = 200
    seed: int = 133
    max_fits: int = 20000                 # HARD budget of model-fitting invocations (AUD134-10; see `workload`)
    # AUD134-06 candidate-pool scope: "cumulative" = every declared execution budget of the search (default; = the whole
    # declared space unless the search is budget-limited, mode D), "original" = the first execution's budget only,
    # "prefix" = an explicit first `prefix_n` (restricted). "declared" is the v1.3.4 name of "original".
    pool: str = "cumulative"
    prefix_n: int | None = None
    # REQ-05 time-ordered split (target "forecast", mode "time"): the time variable (default: the search's own time
    # variable) and the forecast origins (ascending; one origin = single forecast origin, several = forward chaining)
    time_var: str | None = None
    time_cuts: list[float] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ValidationConfig":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


# ---- units and feasibility ---------------------------------------------------------------------------------------

def default_target(run: Any) -> str:
    s = run.settings
    if not s.participant:
        return "rows"
    return "cluster" if getattr(s, "cluster", None) else "participant"


def allowed_targets(run: Any) -> dict[str, str]:
    """Targets valid for this search, else the reason (row splits are never offered for repeated data)."""
    s = run.settings
    out = {}
    for t in TARGETS:
        if t == "forecast":
            out[t] = ""          # needs a numeric time variable and origins (checked in feasibility)
        elif t == "rows":
            out[t] = "" if not s.participant else "repeated measures: rows of a participant are never split at random"
        elif t == "participant":
            out[t] = "" if s.participant else "the search has no participant ID"
        else:
            out[t] = "" if s.participant and getattr(s, "cluster", None) else "the search has no higher-level cluster"
    return out


def unit_frame(ds: Dataset, run: Any) -> pd.DataFrame:
    """Every analysed row with a known unit: row_id (R rowname = source position + 1), participant key and cluster key
    as typed composite strings. Rows without an ID / cluster are not part of any model and have no unit."""
    from .space import view

    s = run.settings
    v = view(ds, s)
    cl = getattr(s, "cluster", None) if s.participant else None
    cols = [c for c in dict.fromkeys([s.outcome] + ([s.participant] if s.participant else []) + ([cl] if cl else []))]
    f = v.analysis_frame(cols)
    pos = pd.Series(np.arange(len(v.raw.index)), index=v.raw.index)
    out = pd.DataFrame({"row_id": (pos.loc[f.index].to_numpy() + 1).astype(int)})
    if cl:
        ok = f[cl].notna().to_numpy() & f[s.participant].notna().to_numpy()
        out["cluster"] = [repr(("c", x)) for x in f[cl]]
        out["participant"] = [repr(("c", c, "id", i)) for c, i in zip(f[cl], f[s.participant])]
        out = out[ok]
    elif s.participant:
        ok = f[s.participant].notna().to_numpy()
        out["participant"] = [repr(("id", i)) for i in f[s.participant]]
        out["cluster"] = ""
        out = out[ok]
    else:
        out["participant"] = out["row_id"].astype(str)
        out["cluster"] = ""
    return out.reset_index(drop=True)


def planned_parts(cfg: "ValidationConfig") -> int:
    return ((1 if "holdout" in cfg.modes else 0) + (cfg.k * cfg.repeats if "cv" in cfg.modes else 0)
            + (len(cfg.time_cuts) if "time" in cfg.modes else 0))


def time_variable(run: Any, cfg: "ValidationConfig") -> str | None:
    return cfg.time_var or (run.settings.time if run.settings.participant else None)


def time_values(ds: Dataset, run: Any, cfg: "ValidationConfig", u: pd.DataFrame) -> dict[int, float]:
    """row_id -> numeric time (NaN when missing) of every analysed row, from the search's own data view."""
    from .space import view

    tv = time_variable(run, cfg)
    v = view(ds, run.settings)
    col = pd.to_numeric(v.analysis_frame([tv])[tv], errors="coerce")
    pos = pd.Series(np.arange(len(v.raw.index)), index=v.raw.index)
    by_row = dict(zip((pos.loc[col.index].to_numpy() + 1).astype(int), col.to_numpy(float)))
    return {int(r): float(by_row.get(int(r), np.nan)) for r in u["row_id"]}


def _time_problems(ds: Dataset, run: Any, cfg: "ValidationConfig") -> list[str]:
    """Reasons a time-ordered (forecast) validation cannot run ([] = it can)."""
    from ..core.variables import Storage
    from .space import view

    s = run.settings
    out: list[str] = []
    if ("time" in cfg.modes) != (cfg.target == "forecast"):
        out.append("The time-ordered split goes with the 'Later occasions (forecast)' target only, and that target "
                   "only with the time-ordered split.")
    if cfg.target == "forecast" and set(cfg.modes) - {"time"}:
        out.append("A forecast validation uses the time-ordered split only: random holdout, K-fold and bootstrap "
                   "parts would train on later occasions (future information).")
    if cfg.target != "forecast":
        return out
    tv = time_variable(run, cfg)
    if not tv:
        out.append("Choose the time variable of the time-ordered split.")
        return out
    v = view(ds, s)
    if tv not in v.variables:
        out.append(f"Unknown time variable {tv!r}.")
        return out
    var = v.var(tv)
    if var.storage is not Storage.NUMERIC:
        out.append(f"{var.display_name} is not numeric: a time-ordered split needs a numeric time (derive one first).")
    if s.participant and tv != s.time:
        out.append("A repeated-measures search is split on its own time variable.")
    if s.participant and getattr(s, "time_type", "continuous") == "categorical":
        out.append("Time enters the models as categories: later occasions have no estimated effect, so the models "
                   "cannot forecast them. Use a continuous time search.")
    if s.participant and (s.structure or "").startswith("mmrm"):
        out.append("mmrm searches use time as categories (no forecast of later occasions).")
    cuts = [float(c) for c in cfg.time_cuts]
    if not cuts:
        out.append("Choose at least one forecast origin (time cut).")
    elif any(not math.isfinite(c) for c in cuts) or sorted(set(cuts)) != cuts:
        out.append("Forecast origins must be finite and strictly increasing.")
    return out


def _unit_col(target: str) -> str:
    return "cluster" if target == "cluster" else "participant"


def feasibility(ds: Dataset, run: Any, cfg: ValidationConfig) -> dict[str, Any]:
    """Actual group counts and every reason the configuration cannot run (checked before any split is made)."""
    s = run.settings
    problems: list[str] = []
    warnings: list[str] = []
    why = allowed_targets(run).get(cfg.target, "unknown target")
    if why:
        problems.append(f"{TARGETS.get(cfg.target, (cfg.target,))[0]}: not available ({why}).")
    for cap in deferred(run, cfg):        # 42A-02: stable refusal with its capability id (scope deferral)
        problems.append(f"[{cap}] {VALIDATION_CAPABILITIES[cap]}")
    if cfg.rule == "aic" and run.family in ("quasipoisson", "gamma"):
        problems.append("The AIC rule is not available for quasi-Poisson / Gamma searches (no likelihood / likelihood "
                        "comparison outside the approved scope): choose the p rule.")
    if s.workflow == "structure" and cfg.rule == "p":
        problems.append("Workflow B compares covariance structures by information criteria: choose the AIC rule.")
    if cfg.rule == "aic" and run.family == "gee":
        problems.append("GEE has no likelihood, so there is no AIC: choose the p-value rule (robust Wald test). QIC-based "
                        "selection inside validation is not implemented (V134-005/006).")
    if cfg.rule == "aic" and getattr(s, "sample", "shared") != "shared" and cfg.pipeline == "pipeline":
        problems.append("The AIC rule needs every candidate fitted to the same training rows; this search uses per-model "
                        "complete cases (V134-006). Use the shared sample or the p-value rule.")
    scope = pool_scope(run, cfg) if cfg.pipeline == "pipeline" else {"problems": [], "notes": [], "adaptive": False}
    problems += scope["problems"]
    if cfg.pipeline == "fixed":
        try:
            fixed_candidate(run, cfg.candidate)
        except ValidationError as e:
            problems.append(str(e))
    elif getattr(run, "grammar_problem", None) and run.grammar_problem():
        problems.append("The declared search cannot be repeated inside the training parts: " + run.grammar_problem()
                        + ". Start a new search (it uses the current grammar), or validate a fixed candidate from its "
                          "saved specification.")
    if not set(cfg.modes) <= set(MODES) or not cfg.modes:
        problems.append("Choose at least one validation mode.")
    problems += _time_problems(ds, run, cfg)
    if not 0.05 <= cfg.holdout_fraction <= 0.5:
        problems.append("The holdout fraction must be between 5% and 50%.")
    if cfg.k < 2 or cfg.repeats < 1 or cfg.B < 1:
        problems.append("K must be at least 2; repeats and bootstrap draws at least 1.")
    # BETA1-AUD-05: an unavailable estimand of an eligible configuration is stated BEFORE the run (not a refusal)
    est = coefficient_estimand_status(run)
    if est["status"] == "unavailable" and "bootstrap" in (cfg.modes or []):
        warnings.append(f"[{est['capability']}] {est['reason']}")
    info: dict[str, Any] = {"problems": problems, "warnings": warnings, "refusals": refusals(run, cfg),
                            "coefficient_estimands": est}
    if why:
        return info
    u = unit_frame(ds, run)
    if cfg.target == "forecast" and not _time_problems(ds, run, cfg):
        tv = time_values(ds, run, cfg, u)
        t = np.array([tv[int(r)] for r in u["row_id"]])
        info["time_parts"] = []
        cuts = [float(c) for c in cfg.time_cuts]
        for k, c in enumerate(cuts, start=1):
            nxt = cuts[k] if k < len(cuts) else math.inf
            n_tr, n_te = int(np.sum(t < c)), int(np.sum((t >= c) & (t < nxt)))
            info["time_parts"].append({"origin": c, "train_rows": n_tr, "test_rows": n_te})
            if n_tr < 10 or n_te < 1:
                problems.append(f"Forecast origin {c:g}: {n_tr} training row(s) before it and {n_te} test row(s) "
                                "(need at least 10 and 1).")
        if np.isnan(t).any():
            warnings.append(f"{int(np.isnan(t).sum())} analysed row(s) have no time value: they are in no part.")
        if s.participant and (s.structure or "") in ("ar1", "car1", "diag_ar1", "rs_ar1", "diag_car1", "rs_car1"):
            warnings.append("The residual autocorrelation of this structure is not used to forecast (fixed part + "
                            "the participant's estimated random effects only).")
    info["rows"] = int(len(u))
    info["participants"] = int(u["participant"].nunique())
    info["clusters"] = int(u["cluster"].replace("", np.nan).nunique()) if s.participant and getattr(s, "cluster", None) else 0
    col = _unit_col(cfg.target)
    n_units = int(u[col].nunique()) if cfg.target != "rows" else int(len(u))
    info["units"] = n_units
    if cfg.target == "participant_in_cluster":
        per = u.groupby("cluster")["participant"].nunique()
        eligible = per[per >= 2]
        info["eligible_clusters"] = int(len(eligible))
        info["ineligible_clusters"] = sorted(map(str, per[per < 2].index))
        if len(eligible) == 0:
            problems.append("No cluster has 2 or more participants: new participants within existing clusters cannot "
                            "be evaluated (a cluster needs training participants). This target is not replaced by "
                            "another.")
        elif per[per >= 2].min() < cfg.k and "cv" in cfg.modes:
            warnings.append(f"Some clusters have fewer participants than K = {cfg.k}: in some folds they contribute "
                            "training rows only.")
    min_units = {"cluster": 2 * cfg.k if "cv" in cfg.modes else 5, "participant": 2 * cfg.k if "cv" in cfg.modes else 10,
                 "rows": 2 * cfg.k, "participant_in_cluster": 2, "forecast": 2}[cfg.target]
    if n_units < min_units:
        problems.append(f"Only {n_units} units for this target (need at least {min_units} for the chosen settings).")
    if "cv" in cfg.modes and cfg.k > n_units:
        problems.append(f"K = {cfg.k} exceeds the {n_units} units of this target.")
    if cfg.target == "cluster" and n_units < 20:
        warnings.append(f"Only {n_units} clusters: held-out performance for new clusters is imprecise and training "
                        "parts estimate the cluster variance from very few groups.")
    n_cand = 1 if cfg.pipeline == "fixed" else pool_size(run, cfg)
    info["pool"] = int(n_cand)
    info["pool_label"] = pool_label(run, cfg) if cfg.pipeline == "pipeline" else "fixed candidate"
    info["pool_scope"] = scope.get("scope", "fixed") if cfg.pipeline == "pipeline" else "fixed"
    info["adaptive"] = bool(scope.get("adaptive"))
    if scope.get("notes"):
        warnings += [n[0].upper() + n[1:] + "." for n in scope["notes"]]
    # AUD134-10: the conservative bound (never the optimistic estimate) is compared with the hard budget, computed
    # WITHOUT materializing a large candidate list
    wl = workload(run, cfg)
    info["workload"] = wl
    info["fits"] = wl["bound"]
    info["fits_estimate"] = wl["estimate"]
    info["candidate_fits"] = int(n_cand * wl["samples"])
    if cfg.max_fits < 1:
        problems.append("The fit budget must be at least 1 model-fitting invocation.")
    elif wl["bound"] > cfg.max_fits:
        problems.append(f"At most {wl['bound']:,} model-fitting invocations ({n_cand:,} candidates x {wl['samples']:,} "
                        f"training parts, with their reduced models and optimizer retries; conservative bound, "
                        f"{wl['method']}) exceed the budget of {cfg.max_fits:,}: reduce K, repeats or B, restrict the "
                        "pool explicitly to the first N candidates (labelled restricted), use fixed-candidate mode, or "
                        "raise the budget.")
    return info


def stop_target(run: Any) -> int | None:
    """The search's own outcome-dependent stopping rule, replayed inside every training part (V134-004)."""
    s = run.settings
    if s.participant and s.workflow == "structure":
        return None
    return 1 if s.mode == "A" else int(s.target) if s.mode == "B" else None


POOL_SCOPES = {"cumulative": "Complete declared procedure (every execution's model budget)",
               "original": "Original execution only (its declared model budget)",
               "prefix": "Explicit first N candidates (restricted)"}


def declared_budgets(run: Any) -> list[dict[str, Any]]:
    """The model budget each execution of the search DECLARED before it ran (never what it happened to evaluate)."""
    ex = list(getattr(run, "executions", None) or [])
    if not ex:
        ex = [{"start": 0, "max_models": run.settings.max_models, "max_minutes": run.settings.max_minutes}]
    return ex


def pool_scope(run: Any, cfg: ValidationConfig) -> dict[str, Any]:
    """AUD134-06: the a-priori candidate pool of a validation, from immutable declared quantities only: the grammar's
    exact count, the declared per-execution model budgets (mode D), or an explicit prefix. Never the rows evaluated, the
    statuses, observed p-values, the stop index or the number of significant findings. {n, label, problems, notes,
    adaptive}; `n` is None when the scope cannot be specified a priori (then an explicit prefix is required)."""
    total, s = int(run.total), run.settings
    scope = "original" if cfg.pool == "declared" else cfg.pool
    out: dict[str, Any] = {"scope": scope, "n": total, "problems": [], "notes": [], "adaptive": False}
    if scope == "prefix":
        if not (cfg.prefix_n or 0) >= 1:
            out["problems"].append("Restricted pool: give the number of leading candidates (at least 1).")
            out["n"] = None
            return out
        out["n"] = max(0, min(total, int(cfg.prefix_n)))
        out["label"] = (f"RESTRICTED pool: the first {out['n']:,} of {total:,} candidates in the declared order "
                        "(outcome-independent restriction; results are conditional on it)")
        return out
    if scope not in ("original", "cumulative"):
        out["problems"].append(f"Unknown candidate-pool scope {cfg.pool!r}.")
        out["n"] = None
        return out
    ex = declared_budgets(run)
    if s.mode != "D":
        out["label"] = f"the whole declared search space ({total:,} candidates)"
        if len(ex) > 1:
            out["notes"].append(f"the search ran in {len(ex)} executions; its declared procedure is the whole space "
                                f"(mode {s.mode}), which the validation uses whatever the budgets of the executions were")
        return out
    used = ex[:1] if scope == "original" else ex
    budgets = [e.get("max_models") for e in used]
    if any(not b for b in budgets):
        out["problems"].append("This budget-limited search (mode D) has an execution without a model budget (time limit "
                               "only): a time limit cannot be replayed on training data, so the declared pool is not "
                               "defined. Give an explicit number of leading candidates (restricted pool).")
        out["n"] = None
        return out
    n = min(total, int(sum(int(b) for b in budgets)))
    out["n"] = n
    out["adaptive"] = scope == "cumulative" and len(ex) > 1
    if scope == "original":
        out["label"] = (f"ORIGINAL declared model budget: the first {n:,} of {total:,} candidates (the first execution "
                        "only" + (f"; the search continued {len(ex) - 1} time(s) - use the cumulative scope for the "
                                  "complete procedure" if len(ex) > 1 else "") + ")")
    else:
        out["label"] = (f"CUMULATIVE declared model budgets: the first {n:,} of {total:,} candidates ("
                        + " + ".join(f"{int(b):,}" for b in budgets) + (f", capped at the {total:,} candidates of the "
                                                                          "space" if sum(budgets) > total else "") + ")")
    if out["adaptive"]:
        out["notes"].append("ADAPTIVE: continuation budgets were chosen after earlier results were seen, so validating "
                            "this frozen prefix is a conditional validation, not an unbiased validation of the adaptive "
                            "procedure")
    for i, e in enumerate(used, start=1):
        if "end" in e and e.get("max_models") and e["end"] - e.get("start", 0) < e["max_models"] and e["end"] < total:
            out["notes"].append(f"execution {i} stopped (time limit or cancellation) after {e['end'] - e.get('start', 0):,}"
                                f" of its {int(e['max_models']):,} declared models; time and cancellation cannot be "
                                "replayed, so the declared budget is used (deterministic frozen-prefix validation)")
    return out


def pool_size(run: Any, cfg: ValidationConfig) -> int:
    """Candidates of the a-priori pool (see `pool_scope`); 0 when the scope is not defined."""
    return int(pool_scope(run, cfg)["n"] or 0)


def pool_label(run: Any, cfg: ValidationConfig) -> str:
    sc, s = pool_scope(run, cfg), run.settings
    stop = stop_target(run)
    base = sc.get("label") or "candidate pool not defined"
    if sc["notes"]:
        base += " — " + "; ".join(sc["notes"])
    if stop:
        base += (f"; the search's stopping rule (stop at the {stop} candidate(s) with raw p < {s.alpha:g}) is replayed "
                 "on the training data of every part")
    return base


def fixed_candidate(run: Any, index: Any) -> Any:
    """AUD134-05 / AUD134-08: the fixed candidate from its SAVED specification (focal, covariates, kind, interaction
    terms, structure), verified against its saved canonical key - never a bare index into the current enumerator, and no
    enumeration at all (constant cost whatever the size of the space)."""
    from .space import Candidate, candidate_key

    if index is None:
        raise ValidationError("Choose the candidate to validate (fixed-candidate mode).")
    i = int(index)
    row = next((r for r in run.rows if int(r.get("idx", -1)) == i), None)
    if row is None:
        raise ValidationError(f"Candidate #{i} has no saved result in this search: a fixed-candidate validation needs the "
                              "candidate's saved specification.")
    key = row.get("key")
    if not key:
        raise ValidationError(f"Candidate #{i} has no saved candidate key, so its identity cannot be verified: refused "
                              "(start a new search to validate it).")
    s = run.settings
    kind = row.get("kind") or "focal"
    clustered = None
    if kind == "structure":
        clustered = False if "@nocluster" in str(key) else (True if getattr(s, "cluster_compare", False) else None)
    c = Candidate(i, tuple(row.get("focal") or ()), tuple(row.get("covariates") or ()), tuple(s.required), kind,
                  tuple(tuple(x) for x in (row.get("inter") or ())), str(row.get("structure") or "") if kind == "structure"
                  else "", clustered)
    if candidate_key(c) != key:
        raise ValidationError(f"Candidate #{i} cannot be rebuilt exactly from its saved specification (rebuilt key "
                              f"{candidate_key(c)!r}, saved key {key!r}): refused rather than validating another model.")
    return c


_EXACT_LIMIT = 20_000
_exact_cache: dict[tuple, int] = {}


def workload(run: Any, cfg: ValidationConfig, cands: list[Any] | None = None) -> dict[str, Any]:
    """AUD134-10: a CONSERVATIVE upper bound of the model-fitting invocations of a validation, the unit of `max_fits`:
    every training part / draw fits each pool candidate's full model and one reduced model per planned test with NO
    cache reuse, plus the selected model's refit; each fit may retry its optimizer (nlme: nlminb then optim = 2
    attempts), binary searches add the separation check and the null model, GEE adds the QIC independence refit. Exact
    per-candidate plans for a materialized or small pool (<= 20,000 candidates); otherwise the grammar's analytic maximum
    per candidate. The search's early stop and cache hits can only lower the actual count."""
    from itertools import islice

    from .space import candidate_fits, enumerate_candidates, estimate_fits, max_candidate_fits

    s = run.settings
    samples = planned_parts(cfg) + (cfg.B if "bootstrap" in cfg.modes else 0)
    retry = 1
    if run.family == "lmm":
        from ..analysis.covstruct import GAUSSIAN_STRUCTURES

        sts = s.structures if s.workflow == "structure" else [s.structure or "ri"]
        retry = max(2 if GAUSSIAN_STRUCTURES.get(st, ("", "", "lme4"))[2] == "nlme" else 1 for st in sts)
    aux = 1 if (run.family == "binomial" or run.family == "gee") else 0
    null = 1 if run.family in ("binomial", "ordinal", "multinomial") else 0
    if cfg.pipeline == "fixed":
        n_cand, plan, method = 1, 0, "fixed candidate: one refit per part, no candidate scoring"
    else:
        n_cand = pool_size(run, cfg)
        if cands is not None:
            plan, method = sum(candidate_fits(c) for c in cands), "exact plan of the materialized pool"
        elif n_cand <= _EXACT_LIMIT:
            key = (getattr(run, "id", ""), run.total, n_cand, repr(sorted(s.to_dict().items())))
            if key not in _exact_cache:
                _exact_cache[key] = sum(candidate_fits(c) for c in islice(enumerate_candidates(s), n_cand))
            plan, method = _exact_cache[key], "exact plan of the pool"
        else:
            plan, method = n_cand * max_candidate_fits(s), "analytic maximum per candidate (pool too large to enumerate)"
    tests = max(plan - n_cand, 0) if cfg.pipeline != "fixed" else 0
    per_sample = plan * retry + n_cand * aux + tests * null + retry          # + the selected model's refit
    bound = int(samples * per_sample)
    est_per = 1.0 if cfg.pipeline == "fixed" else max(1.0, estimate_fits(s, 1, sample=500))
    return {"bound": bound, "estimate": int(round(n_cand * est_per * samples + samples)), "samples": samples,
            "pool": n_cand, "plan_fits_per_sample": plan, "retry_factor": retry, "aux_per_candidate": aux,
            "null_per_test": null, "method": method,
            "unit": "model-fitting invocations (full, reduced, null and selected refits; each optimizer retry and each "
                    "auxiliary fit counts; cache hits are free and counted separately)"}


# ---- split manifests (Python, deterministic, before fitting) --------------------------------------------------------

def _rng(seed: int, stream: int) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64([int(seed), int(stream)]))


def _assign(units: list[str], n_test: int | None, k: int | None, rng: np.random.Generator) -> dict[str, int]:
    """Holdout (n_test units -> fold 1) or K folds (balanced, random order). Fold 0 = training only."""
    perm = list(rng.permutation(len(units)))
    if n_test is not None:
        return {units[i]: (1 if r < n_test else 0) for r, i in enumerate(perm)}
    return {units[i]: (r % k) + 1 for r, i in enumerate(perm)}


def time_folds(times: dict[int, float], cuts: list[float]) -> dict[int, int]:
    """Time-ordered folds: fold = number of origins <= time (0 = before the first origin: training only); -1 = no time
    value (in no part). Part k tests fold k and trains on folds 0..k-1 only."""
    c = np.asarray(sorted(float(x) for x in cuts))
    return {int(r): (-1 if not math.isfinite(t) else int(np.searchsorted(c, t, side="right")))
            for r, t in times.items()}


def make_splits(u: pd.DataFrame, cfg: ValidationConfig, times: dict[int, float] | None = None) -> list[dict[str, Any]]:
    """[{id, mode, repeat, folds: {row_id: fold}}]; fold 0 = never tested in this split."""
    out = []
    if "time" in cfg.modes:
        if times is None:
            raise ValidationError("a time-ordered split needs the time values of the analysed rows")
        out.append({"id": "time", "mode": "time", "repeat": 1, "ordered": True,
                    "folds": time_folds(times, cfg.time_cuts)})
    col = _unit_col(cfg.target)
    stream = 0

    def fold_rows(mapping: dict[str, int], key: str = col) -> dict[int, int]:
        return {int(r): int(mapping.get(k, 0)) for r, k in zip(u["row_id"], u[key])}

    def by_target(n_frac: float | None, k: int | None, rng: np.random.Generator) -> dict[int, int]:
        if cfg.target == "rows":
            units = [str(r) for r in u["row_id"]]
            n_test = max(1, math.ceil(n_frac * len(units))) if n_frac else None
            m = _assign(units, n_test, k, rng)
            return {int(r): m[str(r)] for r in u["row_id"]}
        if cfg.target == "participant_in_cluster":
            m: dict[str, int] = {}
            for c, grp in sorted(u.groupby("cluster")["participant"], key=lambda x: x[0]):
                ps = sorted(set(grp))
                if len(ps) < 2:
                    m.update({p: 0 for p in ps})            # ineligible: training only, never evaluated
                    continue
                n_test = min(len(ps) - 1, max(1, math.ceil(n_frac * len(ps)))) if n_frac else None
                m.update(_assign(ps, n_test, k, rng))
            return fold_rows(m, "participant")
        units = sorted(set(u[col]))
        n_test = max(1, math.ceil(n_frac * len(units))) if n_frac else None
        return fold_rows(_assign(units, n_test, k, rng))

    if "holdout" in cfg.modes:
        out.append({"id": "holdout", "mode": "holdout", "repeat": 1,
                    "folds": by_target(cfg.holdout_fraction, None, _rng(cfg.seed, stream))})
    stream += 1
    if "cv" in cfg.modes:
        for r in range(1, cfg.repeats + 1):
            out.append({"id": f"cv{r}", "mode": "cv", "repeat": r, "folds": by_target(None, cfg.k, _rng(cfg.seed, stream + r))})
    return out


def make_draws(u: pd.DataFrame, cfg: ValidationConfig) -> list[dict[str, Any]]:
    """Bootstrap draws: [{b, rows: [(row_id, draw_gid, draw_cluster, orig_participant, orig_cluster)]}]."""
    draws = []
    clustered = bool((u["cluster"] != "").any())
    by_cluster = {c: g for c, g in u.groupby("cluster")} if clustered else {}
    by_part = {p: g for p, g in u.groupby("participant")}
    for b in range(1, cfg.B + 1):
        rng = _rng(cfg.seed, 1000 + b)
        rows: list[tuple] = []
        j = 0
        if cfg.target == "rows":
            ids = u["row_id"].to_numpy()
            for r in ids[rng.integers(0, len(ids), len(ids))]:
                j += 1
                rows.append((int(r), f"d{j}", "", str(r), ""))
        elif cfg.target == "cluster":
            cl = sorted(by_cluster)
            for i, c in enumerate(rng.integers(0, len(cl), len(cl)), start=1):
                g = by_cluster[cl[c]]
                for p in sorted(set(g["participant"])):
                    j += 1
                    rows += [(int(r), f"d{j}", f"dc{i}", p, cl[c]) for r in g.loc[g["participant"] == p, "row_id"]]
        elif cfg.target == "participant_in_cluster":
            for c in sorted(by_cluster):
                g = by_cluster[c]
                ps = sorted(set(g["participant"]))
                for k in rng.integers(0, len(ps), len(ps)):
                    j += 1      # the cluster itself is kept (its existing ID): only participants are resampled
                    rows += [(int(r), f"d{j}", "", ps[k], c) for r in g.loc[g["participant"] == ps[k], "row_id"]]
        else:
            ps = sorted(by_part)
            for k in rng.integers(0, len(ps), len(ps)):
                j += 1
                g = by_part[ps[k]]
                rows += [(int(r), f"d{j}", "", ps[k], c) for r, c in zip(g["row_id"], g["cluster"])]
        draws.append({"b": b, "rows": rows, "units": j})
    return draws


def check_split(u: pd.DataFrame, split: dict[str, Any], target: str,
                times: dict[int, float] | None = None, *, k: int | None = None,
                cuts: list[float] | None = None) -> list[str]:
    """The inherited split check (v1.3.3; also asserted again in R on the fitted rows). alpha.7 (EXT-A4-21): delegated
    to the partition verifier's rules - exact schema and integer identities first (no coercion), no extra or missing
    rows, legal fold IDs for the mode (with `k` / `cuts` when known), non-empty training and test parts, unit overlap,
    cluster coverage and chronology. Each problem is "[stable check id] part: detail" ([] = the split is legal)."""
    from . import partition as PV

    units = [{"row_id": r, "participant": str(pk), "cluster": str(ck)}
             for r, pk, ck in zip(u["row_id"], u["participant"], u["cluster"])]
    return [f.text() for f in PV.verify_split(units, split, target, k=k, cuts=cuts, times=times)]


def manifest_records(u: pd.DataFrame, splits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The planned split manifest: one record per (split, analysed row)."""
    return [{"split": sp["id"], "mode": sp["mode"], "repeat": sp["repeat"], "row_id": int(r),
             "participant": pk, "cluster": ck, "fold": int(sp["folds"][int(r)])}
            for sp in splits for r, pk, ck in zip(u["row_id"], u["participant"], u["cluster"])]


def draw_records(draws: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The planned bootstrap draws: one record per drawn row, with its position in the draw."""
    return [{"b": d["b"], "position": k, "row_id": r[0], "draw_participant": r[1], "draw_cluster": r[2],
             "original_participant": r[3], "original_cluster": r[4]} for d in draws
            for k, r in enumerate(d["rows"], start=1)]


def _records(x: Any) -> list[dict[str, Any]]:
    """A list of R records from jsonlite (a list of objects; one object; or nothing)."""
    if x is None:
        return []
    if isinstance(x, dict):
        return [dict(x)]
    return [dict(r) for r in x if isinstance(r, dict)]


# ---- R ---------------------------------------------------------------------------------------------------------------

R_VALIDATE = r"""
# row ids as exact decimal text: as.character() of a DOUBLE writes 1e+05 for 100000 (v1.4.0-alpha.1 review)
sx_rid <- function(x) { x <- suppressWarnings(as.numeric(as.character(x))); ifelse(is.na(x), NA_character_, sprintf("%.0f", x)) }
# ---- StatExplore AMD validation (v1.3.3): one split / bootstrap chunk per call ----
# test rows whose category levels never occur in the training part cannot be predicted: counted and excluded (reported)
sx_val_seen <- function(train, test, vars) {
  ok <- rep(TRUE, nrow(test))
  for (v in vars) if (is.factor(test[[v]])) ok <- ok & as.character(test[[v]]) %in% unique(as.character(train[[v]]))
  ok
}
sx_val_with <- function(a, expr_fun) {
  if (!is.null(a$struct)) { o <- sx_disc_struct; sx_disc_struct <<- a$struct; on.exit(sx_disc_struct <<- o) }
  if (!is.null(a$clustered)) { oc <- sx_disc_clustered; sx_disc_clustered <<- a$clustered
    on.exit(sx_disc_clustered <<- oc, add = TRUE) }
  expr_fun()
}
sx_val_need <- function(a) c("sx_y", a$vars, if (nzchar(sx_disc_exposure)) sx_disc_exposure, if (sx_long()) c("sx_gid", if (sx_disc_has_cluster) "sx_cluster",
                                                                if (sx_disc_has_time) c("sx_time", "sx_timef", "sx_occ")))
sx_val_fit <- function(a, d) sx_val_with(a, function() {
  d <- sx_complete(d, sx_val_need(a))
  if (sx_long() && sx_disc_has_time) d$sx_occ <- as.integer(d$sx_timef)
  sx_fit_model(stats::reformulate(if (length(a$full)) a$full else "1", response = "sx_y"), d)
})
sx_val_score <- function(a) {
  # V134-002 / AUD134-01: the p rule ranks the natural-log p of the primary test (sx_primary_logp, shared with the legacy
  # workspace); a budget stop is never a failed candidate: it aborts the training part
  r <- tryCatch(sx_val_with(a, function() do.call(sx_discover_one, a)),
                error = function(e) if (inherits(e, "sx_budget")) stop(e) else NULL)
  if (is.null(r) || !(r$status %in% c("ok", "warning"))) return(list(score = NA_real_, log_p = NA_real_, rows = "",
    status = if (is.null(r)) "failed" else r$status, reason = if (is.null(r)) "fit error" else r$reason,
    loglik = NA_real_, statistic = NA_real_, df = NA_real_, ref_loglik = NA_real_, flags = "", ref_flags = "", aic = NA_real_))
  t1 <- if (length(r$tests)) r$tests[[1]] else list()
  g <- function(x) if (is.null(x) || !length(x)) NA_real_ else as.numeric(x)[1]
  lp <- sx_primary_logp(r)
  # comparability key: the analysed row identities and the response values (SHA-256 fingerprints of the fit)
  rk <- if (is.null(r$identity)) r$rows_sig else paste(r$identity$rows, r$identity$response)
  list(score = if (sx_val_rule == "aic") r$aic else lp, log_p = lp, rows = rk, status = r$status, reason = "",
       loglik = g(r$loglik), statistic = g(t1$statistic), df = g(t1$df1), ref_loglik = g(t1$reference_loglik),
       flags = paste(r$flags, collapse = "; "), ref_flags = if (is.null(t1$reference_flags)) "" else t1$reference_flags,
       aic = g(r$aic))
}
sx_val_trace <- list()   # every candidate evaluated in every training part / draw (audit, V134-015)
# AUD134-05: the fitted object's fixed terms must be the candidate's terms (fail closed otherwise)
sx_val_check_terms <- function(m, a) {
  f <- tryCatch(if (inherits(m, "merMod")) stats::formula(m, fixed.only = TRUE) else stats::formula(m),
                error = function(e) NULL)
  if (is.null(f)) stop("the fitted model's terms could not be read back")
  got <- attr(stats::terms(f), "term.labels"); got <- got[!grepl("|", got, fixed = TRUE)]
  if (!setequal(sx_canon_names(got), sx_canon_names(a$full)))
    stop(sprintf("the fitted terms (%s) differ from the candidate's terms (%s)", paste(sort(got), collapse = " + "),
                 paste(sort(a$full), collapse = " + ")))
  invisible(TRUE)
}
# AUD135-05: `at_cap` = the cap was consumed (not an error); `denied` = fits the cap REFUSED (work truncated)
sx_val_budget <- function() list(used = sx_fit_budget$used, retries = sx_fit_budget$retries, aux = sx_fit_budget$aux,
  cap = if (is.finite(sx_fit_budget$cap)) sx_fit_budget$cap else NA_real_, at_cap = sx_fit_budget$used >= sx_fit_budget$cap,
  denied = sx_fit_budget$denied, cache_hits = sx_disc_cache_log$hits, cache_misses = sx_disc_cache_log$misses)
# a part during which the cap refused any fit is a budget stop, never a scored / fitted part (even when a wrapper
# swallowed the refusal as a failed candidate: its selection would not have considered every candidate)
sx_val_denied_since <- function(d0) sx_fit_budget$denied > d0
sx_val_budget_reason <- "fit budget: a model fit was refused by the hard cap (part not scored; the selection could not consider every candidate)"
# alpha.7 (owner decision 1): ordinal (clm) / multinomial (multinom) searches predict CLASS PROBABILITIES - a matrix
# n x K whose columns are the analysed classes in their declared order (sx_val_classes; ordinal: lowest first). The
# response is removed from newdata first (predict.clm with the response returns only the observed class' probability).
sx_val_cat <- function() sx_disc_family %in% c("ordinal", "multinomial")
sx_val_class_set <- function() {
  have <- unique(as.character(sx_val_full$sx_y[!is.na(sx_val_full$sx_y)]))
  out <- sx_val_classes_declared[sx_val_classes_declared %in% have]
  if (!setequal(out, have)) stop("internal: analysed outcome classes are not the declared categories")
  out
}
sx_val_need_classes <- function(y, what) {
  miss <- setdiff(sx_val_classes, unique(as.character(y[!is.na(y)])))
  if (length(miss)) stop(sprintf("outcome class(es) %s absent from the %s (class absence: a model fitted without a class cannot predict it; part not scored)",
                                 paste(miss, collapse = ", "), what))
  invisible(TRUE)
}
sx_val_probs <- function(m, newd) {
  nd <- newd[, setdiff(names(newd), "sx_y"), drop = FALSE]
  P <- if (inherits(m, "clm")) stats::predict(m, newdata = nd, type = "prob")$fit else
    stats::predict(m, newdata = nd, type = "probs")
  if (is.null(dim(P))) P <- matrix(P, nrow = nrow(nd), dimnames = list(NULL, names(P)))
  if (!setequal(colnames(P), sx_val_classes) || ncol(P) != length(sx_val_classes))
    stop(sprintf("the model predicts classes (%s), not the analysed classes (%s)", paste(colnames(P), collapse = ", "),
                 paste(sx_val_classes, collapse = ", ")))
  P <- as.matrix(P[, sx_val_classes, drop = FALSE]); storage.mode(P) <- "double"
  P
}
sx_val_predict <- function(m, newd) {
  if (sx_val_cat()) return(sx_val_probs(m, newd))
  if (sx_val_target == "forecast") {     # conditional forecast: fixed part + the participant's estimated random effects
    if (inherits(m, "merMod")) return(as.numeric(stats::predict(m, newdata = newd, re.form = NULL, type = "response")))
    if (inherits(m, "lme")) return(as.numeric(stats::predict(m, newdata = newd, level = ncol(m$groups))))
  }
  if (inherits(m, "merMod")) {
    rf <- switch(sx_val_target, participant_in_cluster = ~ (1 | sx_cluster), NA)
    return(as.numeric(stats::predict(m, newdata = newd, re.form = rf, allow.new.levels = TRUE)))
  }
  if (inherits(m, "lme")) return(as.numeric(stats::predict(m, newdata = newd,
                                 level = if (sx_val_target == "participant_in_cluster") 1 else 0)))
  as.numeric(stats::predict(m, newdata = newd, type = "response"))
}
# B3-MAN-04 (v1.4.0): a coefficient record carries its CANONICAL identity - the design column name R gives it (built
# from internal aliases: unique within the model, identical in the replay) - and, separately, its DISPLAY label: the
# deterministic image of its design identity (the variables of its model term in model order and, for a categorical
# variable, the level of that column, matched EXACTLY against the levels R used - never a pattern over the name) under
# the recorded alias map sx_val_alias. A column that does not parse into exactly one identity, duplicated design
# columns or a variable without a recorded display name are refused (the draw fails with the reason), never guessed.
sx_val_coef_parts <- function(cn, term, d) {
  vars <- strsplit(term, ":", fixed = TRUE)[[1]]
  lv <- lapply(vars, function(v) {
    x <- d[[v]]
    if (is.null(x)) stop("coefficient identity: variable ", v, " of term ", term, " is not in the analysed data")
    if (is.factor(x)) levels(x) else if (is.character(x)) sort(unique(x[!is.na(x)])) else
      if (is.logical(x)) c("FALSE", "TRUE") else NULL
  })
  hits <- list()
  walk <- function(i, rest, acc) {
    if (length(hits) > 1L) return(invisible(NULL))
    v <- vars[i]
    alts <- if (is.null(lv[[i]])) list(list(piece = v, level = NA_character_)) else
      lapply(lv[[i]], function(l) list(piece = paste0(v, l), level = l))
    for (k in alts) {
      if (!startsWith(rest, k$piece)) next
      tail <- substring(rest, nchar(k$piece) + 1L)
      got <- c(acc, list(list(var = v, level = k$level)))
      if (i == length(vars)) {
        if (!nzchar(tail)) hits[[length(hits) + 1L]] <<- got
      } else if (startsWith(tail, ":")) walk(i + 1L, substring(tail, 2L), got)
    }
    invisible(NULL)
  }
  walk(1L, cn, list())
  if (length(hits) != 1L)
    stop(sprintf("coefficient identity: the design column %s of term %s matches %s design identity", cn, term,
                 if (length(hits)) "more than one" else "no"))
  hits[[1L]]
}
sx_val_disp <- function(v) {
  if (v %in% c("sx_time", "sx_timef")) return("Time")
  if (!exists("sx_val_alias") || is.null(sx_val_alias) || !(v %in% names(sx_val_alias)))
    stop("coefficient identity: no display name is recorded for ", v)
  unname(sx_val_alias[[v]])
}
sx_val_coef_label <- function(parts) paste(vapply(parts, function(p) paste0(sx_val_disp(p$var),
  if (!is.na(p$level)) paste0(" [", p$level, "]") else ""), ""), collapse = " \u00d7 ")
sx_val_coef <- function(m, a) {
  # V134-011: EVERY coefficient of the candidate's primary tested term(s), one record each (never the first column only)
  none <- data.frame(term = character(), coefficient = character(), estimate = numeric(),
                     coefficient_label = character(), stringsAsFactors = FALSE)
  b <- tryCatch(if (inherits(m, "merMod")) lme4::fixef(m) else if (inherits(m, "lme")) nlme::fixef(m) else stats::coef(m),
                error = function(e) NULL)
  if (is.null(b) || !length(a$tests)) return(none)
  drop <- sx_canon_names(unlist(a$tests[[1]]$drop))
  f <- stats::reformulate(if (length(a$full)) a$full else "1", response = "sx_y")
  lab0 <- attr(stats::terms(f), "term.labels")
  lab <- sx_canon_names(lab0)
  X <- tryCatch(stats::model.matrix(stats::delete.response(stats::terms(f)), sx_val_lastd), error = function(e) NULL)
  if (is.null(X)) return(none)
  asg <- attr(X, "assign")
  keep <- asg %in% which(lab %in% drop) & colnames(X) %in% names(b)
  if (!any(keep)) return(none)
  if (anyDuplicated(colnames(X)) || anyDuplicated(names(b)))
    stop("coefficient identity: the fitted design has duplicated column names")
  cn <- colnames(X)[keep]; tl <- lab0[asg[keep]]
  lb <- vapply(seq_along(cn), function(i) sx_val_coef_label(sx_val_coef_parts(cn[i], tl[i], sx_val_lastd)), "")
  data.frame(term = lab[asg[keep]], coefficient = cn, estimate = unname(b[cn]), coefficient_label = lb,
             stringsAsFactors = FALSE)
}
# Training-only selection (V134-004): every outcome-dependent step - fitting, eligibility, ranking and the search's own
# stopping rule (replayed in candidate order) - uses the training rows only; the candidate pool is the a-priori space.
sx_val_select <- function(train, ctx) {
  sx_dd <<- train
  sx_cache_reset(ctx)           # V134-001: a fresh fit cache for every independent sample
  n <- length(sx_val_cands)
  if (n == 1) return(list(j = 1L, score = NA_real_, scores = NA_real_, visited = 1L, n_sig = NA_integer_, scored = 1L))
  sc <- rep(NA_real_, n); rows <- rep("", n); n_sig <- 0L; visited <- 0L
  for (j in seq_len(n)) {
    s <- sx_val_score(sx_val_cands[[j]]); visited <- j
    sc[j] <- s$score; rows[j] <- s$rows
    sx_val_trace[[length(sx_val_trace) + 1]] <<- data.frame(part = ctx, candidate_index = sx_val_index[j],
      status = s$status, reason = s$reason, loglik = s$loglik, statistic = s$statistic, df = s$df, log_p = s$log_p,
      reference_loglik = s$ref_loglik, aic = s$aic, score = s$score, flags = s$flags, reference_flags = s$ref_flags,
      rows_sig = s$rows, stringsAsFactors = FALSE)
    if (is.finite(s$log_p) && s$log_p < log(sx_val_alpha)) n_sig <- n_sig + 1L
    if (!is.na(sx_val_stop) && n_sig >= sx_val_stop) break    # the search's stopping rule, on training data
  }
  ok <- which(!is.na(sc))
  if (!length(ok)) return(list(j = NA_integer_, score = NA_real_, scores = sc, visited = visited, n_sig = n_sig,
                               scored = 0L))
  if (sx_val_rule == "aic" && length(unique(rows[ok])) > 1)
    stop("AIC is not comparable here: the candidates were fitted to different training rows (per-model complete cases)")
  j <- sx_select_min(sc)         # exact ties: the lower candidate index (documented secondary key); NA never wins
  list(j = j, score = sc[j], scores = sc, visited = visited, n_sig = n_sig, scored = length(ok))
}
sx_val_fold_budget <- function(split_id, f, n_train, reason) list(split = split_id, fold = f, status = "budget",
  reason = reason, selected = "", selected_index = NA_integer_, selected_key = "", train_score = NA_real_,
  visited = NA_integer_, scored = NA_integer_, n_sig_train = NA_integer_, n_train = n_train, n_test = 0L,
  train_mean = NA_real_, train_groups = NA_real_, test_groups = NA_real_, train_clusters = NA_real_,
  test_clusters = NA_real_, excluded_incomplete = NA_real_, excluded_unseen_levels = NA_real_,
  excluded_unpredicted = NA_real_, test_events = NA_real_, diagnostics = "")
# EXT-A4-21 (alpha.6): the ACTUAL roster of every part - training rows, test rows, the selected model's fit rows, the
# predicted rows and whether the selection ran on exactly the training rows - returned for independent verification
sx_val_ids <- function(x) I(as.integer(sx_rid(x)))
sx_val_split <- function(split_id, fold_of, ordered = FALSE, tvals = NULL) {
  sx_val_trace <<- list()
  folds <- sort(unique(fold_of[!is.na(fold_of) & fold_of > 0]))
  preds <- list(); info <- list(); roster <- list(); probs <- list()
  for (f in folds) {
    # REQ-05 time-ordered parts: training = EARLIER folds only (never later rows, never rows without a time value);
    # EXT-A4-21: a row without a planned fold (NA) is in no part (never silently in training)
    tr <- if (ordered) sx_val_full[!is.na(fold_of) & fold_of >= 0 & fold_of < f, , drop = FALSE] else
      sx_val_full[!is.na(fold_of) & fold_of >= 0 & fold_of != f, , drop = FALSE]
    te <- sx_val_full[!is.na(fold_of) & fold_of == f, , drop = FALSE]
    d0 <- sx_fit_budget$denied; pf <- NULL; pp <- NULL
    ro_sel <- FALSE; ro_selected <- FALSE; ro_fit <- integer(); ro_fitted <- FALSE
    res <- if (d0 > 0) sx_val_fold_budget(split_id, f, nrow(tr), "fit budget used up before this part started (not run)") else tryCatch({
      if (length(intersect(rownames(tr), rownames(te)))) stop("internal: a row is in both parts")
      if (ordered) {
        tt <- tvals[match(rownames(tr), rownames(sx_val_full))]; ts <- tvals[match(rownames(te), rownames(sx_val_full))]
        if (anyNA(tt) || anyNA(ts) || (nrow(tr) && nrow(te) && !(max(tt) < min(ts))))
          stop("internal: a training row is not earlier than every test row")
      }
      if (!ordered && sx_val_target != "rows" && length(intersect(as.character(tr$sx_gid), as.character(te$sx_gid))))
        stop("internal: a participant is in both parts")
      if (sx_val_target == "cluster" && length(intersect(as.character(tr$sx_cluster), as.character(te$sx_cluster))))
        stop("internal: a cluster is in both parts")
      if (sx_val_target == "participant_in_cluster" && !all(as.character(te$sx_cluster) %in% as.character(tr$sx_cluster)))
        stop("internal: a test cluster has no training rows")
      if (sx_val_cat()) sx_val_need_classes(tr$sx_y, "training part")
      sel <- sx_val_select(tr, paste0(split_id, ":fold", f))
      ro_selected <- TRUE; ro_sel <- identical(rownames(sx_dd), rownames(tr))
      if (is.na(sel$j)) stop("no candidate could be fitted on the training part")
      a <- sx_val_cands[[sel$j]]
      m <- sx_val_fit(a, tr)
      sx_val_check_terms(m, a)
      trc <- sx_complete(tr, sx_val_need(a))
      if (sx_val_cat()) sx_val_need_classes(trc$sx_y, "training rows of the selected model")
      ro_fit <- as.integer(sx_rid(rownames(trc))); ro_fitted <- TRUE
      tec <- sx_complete(te, sx_val_need(a)); n_incomplete <- nrow(te) - nrow(tec)
      seen <- sx_val_seen(trc, tec, setdiff(a$vars, c("sx_timef", "sx_gid", "sx_cluster")))
      # forecast: a participant with no earlier (training) rows has no estimated effect: excluded, counted
      if (sx_val_target == "forecast" && sx_long()) seen <- seen & as.character(tec$sx_gid) %in% as.character(trc$sx_gid)
      n_unseen <- sum(!seen); tec <- tec[seen, , drop = FALSE]
      if (sx_long() && sx_disc_has_time) tec$sx_occ <- as.integer(tec$sx_timef)
      p <- sx_val_predict(m, tec)
      if (sx_val_cat()) {
        # a row is predicted only with a complete, valid probability vector (finite, >= 0, summing to 1); otherwise it
        # is counted as unpredicted (excluded_unpredicted), never dropped silently
        yi <- match(as.character(tec$sx_y), sx_val_classes)
        ok <- !is.na(yi) & apply(p, 1, function(r) all(is.finite(r)) && all(r >= 0)) &
          abs(rowSums(p) - 1) < 1e-6
        ok[is.na(ok)] <- FALSE
        K <- length(sx_val_classes); pk <- p[ok, , drop = FALSE]; rid_ok <- as.integer(rownames(tec))[ok]
        pp <- data.frame(split = rep(split_id, K * sum(ok)), fold = rep(f, K * sum(ok)),
          row_id = rep(rid_ok, each = K), class_index = rep(seq_len(K), sum(ok)),
          class = rep(sx_val_classes, sum(ok)), probability = as.vector(t(pk)), stringsAsFactors = FALSE)
        pf <- data.frame(split = split_id, fold = f, row_id = rid_ok, observed = as.numeric(yi[ok]),
          predicted = as.numeric(max.col(pk, ties.method = "first")),
          participant = as.character(rownames(tec))[ok], cluster = "", stringsAsFactors = FALSE)
      } else {
      ok <- is.finite(p)
      pf <- data.frame(split = split_id, fold = f, row_id = as.integer(rownames(tec))[ok],
        observed = tec$sx_y[ok], predicted = p[ok],
        participant = if (sx_long()) as.character(tec$sx_gid)[ok] else as.character(rownames(tec))[ok],
        cluster = if (sx_long() && sx_disc_has_cluster) as.character(tec$sx_cluster)[ok] else "", stringsAsFactors = FALSE)
      }
      list(split = split_id, fold = f, status = "scored", reason = "", selected = sx_val_labels[sel$j],
           selected_index = sx_val_index[sel$j], selected_key = sx_val_keys[sel$j], train_score = sel$score,
           visited = sel$visited,
           scored = sel$scored, n_sig_train = sel$n_sig, n_train = nrow(trc), n_test = sum(ok),
           train_mean = if (sx_val_cat()) NA_real_ else mean(trc$sx_y), train_groups = if (sx_long()) nlevels(droplevels(trc$sx_gid)) else nrow(trc),
           test_groups = if (sx_long()) length(unique(as.character(tec$sx_gid[ok]))) else sum(ok),
           train_clusters = if (sx_long() && sx_disc_has_cluster) nlevels(droplevels(trc$sx_cluster)) else 0L,
           test_clusters = if (sx_long() && sx_disc_has_cluster) length(unique(as.character(tec$sx_cluster[ok]))) else 0L,
           excluded_incomplete = n_incomplete, excluded_unseen_levels = n_unseen, excluded_unpredicted = sum(!ok),
           test_events = if (sx_disc_family == "binomial" || identical(sx_disc_gee_family, "binomial")) sum(tec$sx_y[ok] == 1) else NA_real_,
           diagnostics = tryCatch(paste(sx_diag(m, sx_last_run)$flags, collapse = "; "), error = function(e) ""))
    }, error = function(e) list(split = split_id, fold = f, status = if (inherits(e, "sx_budget")) "budget" else "failed",
                                 reason = conditionMessage(e), selected = "", selected_index = NA_integer_,
                                 selected_key = "", train_score = NA_real_, visited = NA_integer_,
                                 scored = NA_integer_, n_sig_train = NA_integer_, n_train = nrow(tr),
                                 n_test = 0L, train_mean = NA_real_, train_groups = NA_real_, test_groups = NA_real_,
                                 train_clusters = NA_real_, test_clusters = NA_real_, excluded_incomplete = NA_real_,
                                 excluded_unseen_levels = NA_real_, excluded_unpredicted = NA_real_, test_events = NA_real_,
                                 diagnostics = ""))
    if (d0 == 0 && sx_val_denied_since(d0) && res$status != "budget") {
      res <- sx_val_fold_budget(split_id, f, nrow(tr), sx_val_budget_reason); pf <- NULL
    }
    if (!is.null(pf) && identical(res$status, "scored")) {
      preds[[length(preds) + 1]] <- pf
      if (!is.null(pp)) probs[[length(probs) + 1]] <- pp
    }
    info[[length(info) + 1]] <- as.data.frame(res, stringsAsFactors = FALSE)
    roster[[length(roster) + 1]] <- list(split = split_id, fold = f, train = sx_val_ids(rownames(tr)),
      test = sx_val_ids(rownames(te)), selected = ro_selected, selection_ok = ro_sel, fitted = ro_fitted,
      fit = I(ro_fit), predicted = sx_val_ids(if (is.null(pf)) character() else pf$row_id))
  }
  sx_dd <<- sx_val_full
  sx_cache_reset("search")
  list(folds = do.call(rbind, info), predictions = if (length(preds)) do.call(rbind, preds) else NULL,
       trace = if (length(sx_val_trace)) do.call(rbind, sx_val_trace) else NULL, roster = roster,
       probs = if (length(probs)) do.call(rbind, probs) else NULL)
}
sx_val_boot_budget <- function(b, reason) list(b = b, status = "budget", reason = reason, selected = "",
  selected_index = NA_integer_, selected_key = "", train_score = NA_real_, visited = NA_integer_, scored = NA_integer_,
  n_sig_train = NA_integer_, coefficient = "", estimate = NA_real_, n_coef = 0L, diagnostics = "budget", flags = "",
  n = NA_real_, groups = NA_real_, coefficient_label = "", coef_status = "not_fitted")
# BETA1-AUD-05 (beta.2): coef(multinom) is a (K - 1) x term MATRIX (one coefficient per non-reference class), not the
# named vector sx_val_coef() reads. Category-specific bootstrap coefficient summaries are UNAVAILABLE: a fitted draw of
# such a search records no coefficient, n_coef = NA (not recorded - never "zero coefficients") and coef_status
# "unavailable". Other draws: "estimated" (>= 1 coefficient record), "none" (a valid fit without a coefficient record
# of the primary test: an empty valid draw), "not_fitted" (failed / budget draw).
sx_val_coef_unavailable_cap <- c(multinomial = "amd.validation.estimand.multinomial_coefficients")
sx_val_coef_unavailable <- function() sx_disc_family %in% names(sx_val_coef_unavailable_cap)
sx_val_boot <- function(draws) {
  out <- list(); coefs <- list(); sx_val_trace <<- list(); roster <- list()
  for (b in sort(unique(draws$b))) {
    dr <- draws[draws$b == b, , drop = FALSE]
    d0 <- sx_fit_budget$denied; cfb <- NULL
    # EXT-A4-21: the rows actually fitted (source row, drawn unit), in fitted order; rows R could not find are counted
    keep0 <- !is.na(match(sx_rid(dr$row_id), rownames(sx_val_full)))
    ro_rows <- as.integer(sx_rid(dr$row_id[keep0])); ro_gid <- as.character(dr$draw_gid[keep0]); ro_sel <- FALSE
    # B2-VAL-O01 (beta.3): `selected` = the draw's selection COMPLETED (as for split parts); a selection interrupted
    # by the fit budget makes no selection claim (budget draw, never fitted); any other interruption stays fail-closed
    ro_selected <- FALSE
    res <- if (d0 > 0) sx_val_boot_budget(b, "fit budget used up before this draw started (not run)") else tryCatch({
      d <- sx_val_full[match(sx_rid(dr$row_id), rownames(sx_val_full)), , drop = FALSE]
      keep <- !is.na(match(sx_rid(dr$row_id), rownames(sx_val_full)))
      d <- d[keep, , drop = FALSE]; dr <- dr[keep, , drop = FALSE]
      if (sx_long()) {
        d$sx_gid <- factor(dr$draw_gid)            # a unit drawn twice = two sampled units (new IDs)
        if (sx_disc_has_cluster) d$sx_cluster <- factor(ifelse(nzchar(dr$draw_cluster), dr$draw_cluster, as.character(d$sx_cluster)))
      }
      # deterministic, draw-specific row identities: draw b, position k in the draw (source row kept in the manifest)
      rownames(d) <- paste0("b", b, ".", seq_len(nrow(d)))
      if (sx_long() && sx_disc_has_time) {
        o <- order(d$sx_gid, d$sx_time); d <- d[o, , drop = FALSE]; ro_rows <- ro_rows[o]; ro_gid <- ro_gid[o]
      }
      sel <- sx_val_select(d, paste0("boot", b))
      ro_selected <- TRUE; ro_sel <- identical(rownames(sx_dd), rownames(d))
      if (is.na(sel$j)) stop("no candidate could be fitted on this resample")
      a <- sx_val_cands[[sel$j]]
      m <- sx_val_fit(a, d)
      sx_val_check_terms(m, a)
      sx_val_lastd <<- sx_complete(d, sx_val_need(a))
      unav <- sx_val_coef_unavailable()
      cf <- if (unav) data.frame(term = character(), coefficient = character(), estimate = numeric(),
                                 coefficient_label = character(), stringsAsFactors = FALSE) else sx_val_coef(m, a)
      if (nrow(cf)) cfb <- data.frame(b = b, selected_index = sx_val_index[sel$j], selected_key = sx_val_keys[sel$j],
                                      cf, stringsAsFactors = FALSE)
      dg <- tryCatch(sx_diag(m, sx_last_run), error = function(e) list(status = "unknown", flags = character()))
      list(b = b, status = "fitted", reason = "", selected = sx_val_labels[sel$j], selected_index = sx_val_index[sel$j],
           selected_key = sx_val_keys[sel$j], train_score = sel$score, visited = sel$visited, scored = sel$scored, n_sig_train = sel$n_sig,
           coefficient = if (nrow(cf)) cf$coefficient[nrow(cf)] else "", estimate = if (nrow(cf)) cf$estimate[nrow(cf)] else NA_real_,
           n_coef = if (unav) NA_integer_ else nrow(cf), diagnostics = paste(dg$status, collapse = ""),
           flags = paste(dg$flags, collapse = "; "), n = nrow(sx_val_lastd),
           groups = if (sx_long()) nlevels(droplevels(sx_val_lastd$sx_gid)) else nrow(sx_val_lastd),
           # B3-MAN-04: the draw's coefficient is the CANONICAL design name of its last coefficient record; its
           # display label travels separately (never written into the identity field)
           coefficient_label = if (nrow(cf)) cf$coefficient_label[nrow(cf)] else "",
           coef_status = if (unav) "unavailable" else if (nrow(cf)) "estimated" else "none")
    }, error = function(e) list(b = b, status = if (inherits(e, "sx_budget")) "budget" else "failed",
                                 reason = conditionMessage(e), selected = "", selected_index = NA_integer_,
                                 selected_key = "", train_score = NA_real_, visited = NA_integer_,
                                 scored = NA_integer_, n_sig_train = NA_integer_, coefficient = "", estimate = NA_real_,
                                 n_coef = 0L, diagnostics = "failed", flags = "", n = NA_real_, groups = NA_real_,
                                 coefficient_label = "", coef_status = "not_fitted"))
    if (d0 == 0 && sx_val_denied_since(d0) && res$status != "budget") { res <- sx_val_boot_budget(b, sx_val_budget_reason); cfb <- NULL }
    if (!is.null(cfb) && identical(res$status, "fitted")) coefs[[length(coefs) + 1]] <- cfb
    out[[length(out) + 1]] <- as.data.frame(res, stringsAsFactors = FALSE)
    roster[[length(roster) + 1]] <- list(b = b, rows = I(ro_rows), gid = I(ro_gid), dropped = sum(!keep0),
                                         selected = ro_selected, selection_ok = ro_sel)
  }
  sx_dd <<- sx_val_full
  sx_cache_reset("search")
  list(draws = do.call(rbind, out), coefs = if (length(coefs)) do.call(rbind, coefs) else NULL,
       trace = if (length(sx_val_trace)) do.call(rbind, sx_val_trace) else NULL, roster = roster)
}
"""


def _csv(rows: list[dict[str, Any]] | pd.DataFrame) -> str:
    df = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    buf = io.StringIO()
    df.to_csv(buf, index=False, lineterminator="\n")
    return buf.getvalue()


def _frame(x: Any) -> pd.DataFrame:
    """R data.frame from jsonlite (list of records or column dict) -> DataFrame."""
    if x is None:
        return pd.DataFrame()
    if isinstance(x, dict):
        return pd.DataFrame({k: (v if isinstance(v, list) else [v]) for k, v in x.items()})
    return pd.DataFrame(x)


class ValidationRunner:
    """Executes one immutable validation run in chunks (one split / a few bootstrap draws per R call), so a cancelled
    or failed run keeps every completed chunk and is reported as partial."""

    def __init__(self, session: Any, ds: Dataset, run: Any, cfg: ValidationConfig):
        from .history import context
        from .space import enumerate_candidates, focal_label, view

        self.session, self.ds, self.run, self.cfg = session, ds, run, cfg
        info = feasibility(ds, run, cfg)
        if info["problems"]:
            raise ValidationError(" ".join(info["problems"]),
                                  capabilities=[r["capability"] for r in info.get("refusals", [])])
        ctx = context(ds, run)
        if not ctx.current:
            raise ValidationError("The project changed since this search (" + "; ".join(ctx.differences) + "). "
                                  "Validation repeats the search on its own data view: run a new search first.")
        s = run.settings
        self.v = view(ds, s)
        leaky = [d.name for d in self.v.derived.values() if d.op in ("zscore", "center")]
        used = set([s.outcome] + s.candidates + s.required)
        if used & set(leaky):
            raise ValidationError("Standardized / centred derived variables (" + ", ".join(
                self.v.var(n).display_name for n in sorted(used & set(leaky))) + ") use whole-sample means: their "
                "scaling would leak information from the held-out data. Use the raw variables.")
        # V134-004: the a-priori pool (declared grammar, order and budget), enumerated lazily up to its exact size; the
        # full-data run's statuses, stop point and visited rows never define it
        from itertools import islice

        from .space import GRAMMAR_VERSION, candidate_key

        self.provenance: dict[str, Any] = {"search_grammar": int(getattr(run, "grammar", 2) or 2),
                                           "current_grammar": GRAMMAR_VERSION}
        if cfg.pipeline == "fixed":
            # AUD134-05 / 08: the saved specification, verified by its key; no enumeration of the space
            cands = [fixed_candidate(run, cfg.candidate)]
            row = next(r for r in run.rows if int(r.get("idx", -1)) == int(cfg.candidate))
            from .engine import FIT_RULES, family_rules

            fr = (run.engine or {}).get("fit_rules")
            same = family_rules(fr, run.family) == family_rules(FIT_RULES, run.family)   # B2-STAT-D03: per family
            self.provenance.update({"candidate_key": row["key"], "model_id": row.get("model_id"),
                                    "resolved_from": "saved candidate specification (verified key)",
                                    "original_fit_rules": fr, "refit_rules": FIT_RULES,
                                    "refit_note": "" if same else (
                                        f"the original candidate was fitted under fit rules {fr}; validation refits the "
                                        f"exact same specification under fit rules {FIT_RULES} (not a reproduction of "
                                        "the original fit)")})
        else:
            if run.grammar_problem():
                raise ValidationError("The declared search cannot be repeated inside the training parts: "
                                      + run.grammar_problem() + ". Start a new search, or validate a fixed candidate.")
            cands = list(islice(enumerate_candidates(s), pool_size(run, cfg)))
            # AUD134-05: the pool the training parts repeat must be the declared search: every saved key must match
            saved = {int(r["idx"]): r.get("key") for r in run.rows if r.get("key")}
            bad = [c.index for c in cands if c.index in saved and saved[c.index] != candidate_key(c)]
            if bad:
                raise ValidationError(f"{len(bad):,} saved candidate(s) (first #{bad[0]}) are not the candidates the "
                                      "current grammar produces at their positions: the declared search cannot be "
                                      "repeated. Start a new search.")
            self.provenance["verified_saved_keys"] = sum(1 for c in cands if c.index in saved)
        self.cands = cands
        # V134-003: display labels are for people and need not be unique; the candidate index (+ key) is the identity
        self.labels = [(focal_label(self.v, c) if c.kind != "structure" else c.structure + (
            "" if c.clustered is None else (" (with cluster)" if c.clustered else " (without cluster)"))) + f" [#{c.index}]"
            for c in cands]
        from .space import candidate_key
        self.keys = [candidate_key(c) for c in cands]
        self.info = info
        self.workload = workload(run, cfg, cands if cfg.pipeline == "pipeline" else None)
        # AUD135-05: `at_cap` = every allowed fit was used (not a truncation); `exhausted` = a fit was REFUSED or
        # planned work remained when no fit was left (the work was truncated); `counters_known` False after a chunk
        # whose response was lost (its fits are not counted: `used` is then a lower bound)
        self.budget = {"cap": int(cfg.max_fits), "used": 0, "retries": 0, "aux": 0, "cache_hits": 0, "cache_misses": 0,
                       "denied": 0, "at_cap": False, "exhausted": False, "counters_known": True}
        self.units = unit_frame(ds, run)
        self.times = time_values(ds, run, cfg, self.units) if cfg.target == "forecast" else None
        self.splits = make_splits(self.units, cfg, self.times)
        for sp in self.splits:
            bad = check_split(self.units, sp, cfg.target, self.times, k=cfg.k, cuts=cfg.time_cuts)
            if bad:
                raise ValidationError("Internal split check failed: " + "; ".join(bad))
        self.draws = make_draws(self.units, cfg) if "bootstrap" in cfg.modes else []
        # EXT-A4-21: the planned roster is verified independently of the code that made it (exact membership, legal
        # folds, non-empty parts, unit overlap, chronology, repeat structure, whole-unit bootstrap draws)
        from . import partition as PV

        self.unit_records = [{"row_id": int(r), "participant": str(pk), "cluster": str(ck)} for r, pk, ck in
                             zip(self.units["row_id"], self.units["participant"], self.units["cluster"])]
        self.manifest_records = manifest_records(self.units, self.splits)
        self.draw_records = draw_records(self.draws)
        bad = (PV.verify_manifest(self.unit_records, self.manifest_records, cfg.to_dict(), self.times)
               + PV.verify_draws(self.unit_records, self.draw_records, cfg.to_dict()))
        if bad:
            raise ValidationError(str(PV.PartitionError(bad)))
        self.roster_checked: list[str] = []      # parts whose ACTUAL R roster passed verification
        self.scripts: list[str] = []      # every DISPATCHED chunk (execution record, with its outcome)
        self.chunks: list[str] = []       # COMMITTED chunks only (validated responses): the reproduction replays these
        self.plan = execution_plan(self.splits, self.draws, int(getattr(self, "chunk", 10)))
        self.attempts: list[dict[str, Any]] = []
        self.committed: dict[int, dict[str, str]] = {}     # chunk -> {part: returned status}

    def _setup(self) -> str:
        from .rcode import candidate_args, setup_script

        s = self.run.settings
        setup = setup_script(self.v, s, self.run.family).replace("sx_result <- list(", "sx_setup_info <- list(")
        return "\n".join([
            setup, R_VALIDATE,
            "sx_val_cands <- list(" + ",\n  ".join(f"list({candidate_args(self.v, c, s)})" for c in self.cands) + ")",
            f"sx_val_labels <- {r_vec(self.labels)}",
            f"sx_val_keys <- {r_vec(self.keys)}",
            f"sx_val_index <- {r_vec([int(c.index) for c in self.cands])}",
            # B3-MAN-04: the recorded display name of every alias - display labels only, never an identity
            "sx_val_alias <- " + (r_vec(list(self.alias_names().values()), list(self.alias_names()))
                                  if self.alias_names() else "character()"),
            f"sx_val_rule <- {r_str(self.cfg.rule)}",
            f"sx_val_target <- {r_str(self.cfg.target)}",
            f"sx_val_alpha <- {float(s.alpha)!r}",
            f"sx_val_stop <- {stop_target(self.run) if self.cfg.pipeline == 'pipeline' and stop_target(self.run) else 'NA'}"
            "  # the search's stopping rule, replayed on training data (NA = none)",
            "if (!exists(\"sx_disc_gee_family\")) sx_disc_gee_family <- \"\"",
            "sx_val_full <- sx_dd; sx_val_lastd <- sx_dd",
            *self._class_lines(),
        ])

    def alias_names(self) -> dict[str, str]:
        """B3-MAN-04: alias -> display name of the analysed view's variables (sorted by alias): the recorded mapping
        from canonical coefficient identities (alias-based design names) to display labels."""
        return dict(sorted((v.alias, v.display_name) for v in self.v.variables.values() if getattr(v, "alias", None)))

    def _class_lines(self) -> list[str]:
        """alpha.7 (owner decision 1): the declared outcome categories (ordinal: lowest first; multinomial: the
        variable's category order, not the reference-first factor order) - the class order of every probability."""
        if self.run.family not in CATEGORICAL_KINDS:
            return []
        from ..analysis.eda import category_codes

        _codes, labels = category_codes(self.v, self.run.settings.outcome)
        return [f"sx_val_classes_declared <- {r_vec(list(labels))}  # declared category order",
                "sx_val_classes <- sx_val_class_set()  # the analysed classes, in the declared order"]

    def _call(self, body: str, title: str, chunk: int, parts: list[str],
              check: Callable[[dict[str, Any]], list[Any]] | None = None) -> Any:
        """Dispatch one chunk. AUD135-04: the chunk is COMMITTED (replayable, counted) only after its response was
        received and validated - every dispatched part returned exactly once, counters well-formed; a lost or invalid
        response leaves the chunk uncommitted and the fit counters unknown (`used` becomes a lower bound)."""
        from ..discovery.engine import ENGINE_PACKAGES

        # AUD134-10: the remaining hard fit budget travels with every chunk; R stops fitting when it is used up
        remaining = max(0, self.budget["cap"] - self.budget["used"])
        guard = (f"sx_budget_reset({remaining})  # hard budget: model-fitting invocations left for this chunk\n"
                 "sx_disc_cache_log$hits <- 0L; sx_disc_cache_log$misses <- 0L\n")
        tail = "\nsx_result$budget <- sx_val_budget()"
        # A5-D01: the chunk's cap lives in the persistent session; restore "no cap" when the chunk ends (also on an
        # error), otherwise later ordinary fits in the same session stop with "fit budget reached"
        script = (self._setup() + "\ntryCatch({\n" + guard + body + tail +
                  "\n}, finally = sx_budget_reset())")
        att = {"chunk": chunk, "title": title, "parts": list(parts), "remaining_before": remaining,
               "outcome": "dispatched", "error": ""}
        self.attempts.append(att)
        self.scripts.append(f"# ==== {title} (chunk {chunk}) ====\n" + guard + body)
        try:
            res, raw = self.session.run(self.v, kind="amd_validation", title=title, body=script,
                                        packages=ENGINE_PACKAGES, inputs={}, timeout=3600)
        except BaseException as e:
            att.update(outcome="uncertain", error=str(e))
            self.budget["counters_known"] = False
            raise
        if raw is None:
            att.update(outcome="uncertain", error="; ".join(res.messages) or "R failed")
            self.budget["counters_known"] = False
            raise ValidationError("; ".join(res.messages) or "R failed")
        b = raw.get("budget") or {}

        def g(k: str) -> float:
            x = b.get(k)
            x = x[0] if isinstance(x, list) and x else x
            if isinstance(x, bool):
                return float(x)
            if not isinstance(x, (int, float)) or x != x or x < 0:
                raise ValidationError(f"invalid fit counter {k!r} in the R response")
            return float(x)
        try:
            counts = {k: g(k) for k in ("used", "retries", "aux", "cache_hits", "cache_misses", "denied")}
            got = returned_parts(raw)
            if sorted(got) != sorted(parts):
                raise ValidationError(f"the R response returned parts {sorted(got)[:5]} for dispatched "
                                      f"{sorted(parts)[:5]}")
            if counts["used"] > remaining or any(c != int(c) for c in counts.values()):
                raise ValidationError("the R response reports more fits than the chunk was allowed")
            if check is not None:       # EXT-A4-21: the actual roster R used, before the chunk is committed
                from .partition import PartitionError

                bad = check(raw)
                if bad:
                    raise ValidationError(str(PartitionError(bad)))
        except ValidationError as e:
            att.update(outcome="uncertain", error=str(e))
            self.budget["counters_known"] = False
            raise
        for k in ("used", "retries", "aux", "cache_hits", "cache_misses", "denied"):
            self.budget[k] += int(counts[k])
        self.budget["at_cap"] = self.budget["used"] >= self.budget["cap"]
        if counts["denied"]:
            self.budget["exhausted"] = True
        att["outcome"] = "committed"
        att["used"] = int(counts["used"])
        att["denied"] = int(counts["denied"])      # B2-VAL-O01: per-chunk refused fits (replayed and verified)
        self.committed[chunk] = got
        self.chunks.append(guard + body)
        return raw

    def execute(self, should_stop: Callable[[], bool] = lambda: False,
                progress: Callable[[str], None] = lambda m: None) -> dict[str, Any]:
        """Run the planned chunks in order. Stop causes (precedence: cancel > failure > budget): a cancel request
        before a chunk; a lost / failed chunk; no fit left while planned work remains, or a fit refused inside a
        chunk. AUD135-05: the final status follows the evidence - COMPLETE when every planned part was committed with
        a successful status and no fit was refused, even if the last allowed fit was used (used == cap)."""
        cfg = self.cfg
        if not self.attempts:      # the chunk size may be set after construction (draws per R call)
            self.plan = execution_plan(self.splits, self.draws, int(getattr(self, "chunk", 10)))
        folds, preds, boot, problems = [], [], [], []
        probs: list[pd.DataFrame] = []
        coefs: list[pd.DataFrame] = []
        trace: list[pd.DataFrame] = []
        stop = ""
        for ch in self.plan["chunks"]:
            if should_stop():
                stop = "cancelled"
                break
            if self.budget["exhausted"] or self.budget["used"] >= self.budget["cap"]:
                stop = "budget"            # planned work remains and no fit may run (or one was already refused)
                self.budget["exhausted"] = True
                break
            try:
                if ch["kind"] == "split":
                    sp = self.splits[ch["index"]]
                    progress(f"{MODES[sp['mode']]} {sp['id']}")
                    rows = sorted(sp["folds"].items())
                    body = "\n".join([
                        f"sx_vfold <- c({', '.join(str(f) for _, f in rows)})",
                        f"names(sx_vfold) <- c({', '.join(chr(34) + str(int(r)) + chr(34) for r, _ in rows)})",
                        "sx_vf <- unname(sx_vfold[rownames(sx_val_full)])",
                        *([f"sx_vtime <- c({', '.join(repr(float(self.times[int(r)])) if math.isfinite(self.times[int(r)]) else 'NA' for r, _ in rows)})",
                           "names(sx_vtime) <- names(sx_vfold)",
                           f"sx_vr <- sx_val_split({r_str(sp['id'])}, sx_vf, ordered = TRUE, "
                           "tvals = unname(sx_vtime[rownames(sx_val_full)]))"] if sp.get("ordered") else
                          [f"sx_vr <- sx_val_split({r_str(sp['id'])}, sx_vf)"]),
                        "sx_result <- list(folds = sx_vr$folds, predictions = sx_vr$predictions, trace = sx_vr$trace,",
                        "                  roster = sx_vr$roster)",
                        *(["sx_result$probs <- sx_vr$probs; sx_result$classes <- I(sx_val_classes)"]
                          if self.run.family in CATEGORICAL_KINDS else []),
                    ])
                    raw = self._call(body, f"AMD validation: {sp['id']}", ch["chunk"], ch["parts"],
                                     check=self._split_check(sp, ch["parts"]))
                    fr = _frame(raw.get("folds"))
                    fr["mode"], fr["repeat"] = sp["mode"], sp["repeat"]
                    folds.append(fr)
                    preds.append(_frame(raw.get("predictions")))
                    probs.append(_frame(raw.get("probs")))
                    trace.append(_frame(raw.get("trace")))
                else:
                    part = self.draws[ch["index"]:ch["index"] + ch["size"]]
                    progress(f"bootstrap draws {part[0]['b']}–{part[-1]['b']} of {cfg.B}")
                    recs = [{"b": d["b"], "row_id": r[0], "draw_gid": r[1], "draw_cluster": r[2]} for d in part
                            for r in d["rows"]]
                    df = pd.DataFrame(recs)
                    body = "\n".join([
                        f"sx_vdraws <- data.frame(b = c({', '.join(map(str, df['b']))}), row_id = c({', '.join(f'{int(x)}L' for x in df['row_id'])}),",
                        f"  draw_gid = {r_vec(list(df['draw_gid']))}, draw_cluster = {r_vec(list(df['draw_cluster']))}, stringsAsFactors = FALSE)",
                        "sx_result <- list(boot = sx_val_boot(sx_vdraws))",
                    ])
                    raw = self._call(body, f"AMD validation: bootstrap {part[0]['b']}-{part[-1]['b']}", ch["chunk"],
                                     ch["parts"], check=self._boot_check([int(d["b"]) for d in part]))
                    bt = raw.get("boot") or {}
                    boot.append(_frame(bt.get("draws") if isinstance(bt, dict) and "draws" in bt else bt))
                    coefs.append(_frame(bt.get("coefs") if isinstance(bt, dict) else None))
                    trace.append(_frame(bt.get("trace") if isinstance(bt, dict) else None))
            except Exception as e:  # cancellation kills the worker: committed chunks stay, the run is not complete
                problems.append(str(e))
                stop = "cancelled" if should_stop() else "failed"
                break
        late_cancel = not stop and should_stop()
        if self.budget["denied"]:
            self.budget["exhausted"] = True
            stop = stop or "budget"
        status = {"": "complete", "cancelled": "cancelled", "failed": "failed", "budget": "partial"}[stop]
        ledger = self.ledger()
        not_run = sum(1 for p in ledger if p["status"] == "not_run")
        uncertain = sum(1 for p in ledger if p["status"] == "uncommitted")
        if stop == "budget":
            denied = sum(1 for p in ledger if p["status"] == "budget")
            problems.append(f"fit budget reached: {self.budget['used']:,} of {self.budget['cap']:,} model-fitting "
                            f"invocations used; {denied:,} part(s) stopped by the budget and {not_run:,} planned "
                            "part(s) not run (finished parts are kept; a part stopped by the budget is never scored)")
        elif stop and (not_run or uncertain):
            problems.append(f"{not_run:,} planned part(s) not run" + (f"; {uncertain:,} part(s) dispatched without a "
                            "validated response (uncommitted: not counted, not reproducible)" if uncertain else ""))
        if late_cancel:
            problems.append("a cancel request arrived after the last planned part had finished: the validation is "
                            "complete")
        if not self.budget["counters_known"]:
            problems.append(f"fit counters are a lower bound: a chunk's response was lost ({self.budget['used']:,} "
                            "counted)")
        out = self.assemble(folds, preds, boot, status, problems, coefs, probs)
        from .partition import verify_accounting

        bad = verify_accounting(out)       # EXT-A4-21: failed-part accounting is verified, never assumed
        if bad:
            out["status"] = "failed"
            out["problems"].append("Part accounting failed verification: " + "; ".join(f.text() for f in bad[:8]))
        if not bad and out["partition"]["roster_verified"]:
            out["partition_identity"] = out["partition"]["identity"]
        T = [x for x in trace if len(x)]
        out["trace"] = pd.concat(T, ignore_index=True).to_dict("records") if T else []
        try:      # V134-008 / AUD134-11: one complete, portable script (data load + setup + every chunk + checks)
            out["reproduce_script"] = reproduce_script(getattr(self.session, "load_script", "") or "", self._setup(),
                                                       self.chunks, expected_files(out),
                                                       {"status": out["status"], "target": cfg.target,
                                                        "binary": self.run.family == "binomial"
                                                        or getattr(self.run.settings, "family", "") == "binomial",
                                                        "metric_kind": metric_kind(self.run),
                                                        "classes": out.get("classes"),
                                                        "evidence_schema": out.get("evidence_schema"),
                                                        "coefficient_estimands": out.get("coefficient_estimands")},
                                                       replay=self.replay_spec(out))
        except Exception as e:  # noqa: BLE001 - never lose a finished validation over its export text
            out["reproduce_script"] = f"# reproduction script unavailable: {e}\n"
        return out

    def _split_check(self, sp: dict[str, Any], parts: list[str]) -> Callable[[dict[str, Any]], list[Any]]:
        from . import partition as PV

        def check(raw: dict[str, Any]) -> list[Any]:
            ro = [r for r in _records(raw.get("roster"))]
            for r in ro:
                if not r.get("fitted"):
                    r["fit"] = None
                if not r.get("selected"):
                    r["selection_ok"] = None
            P = _frame(raw.get("predictions"))
            for r in ro:     # the predicted rows of the part, from the returned predictions themselves
                if len(P) and "fold" in P:
                    got = P[(P["split"].astype(str) == str(r.get("split"))) & (P["fold"].astype(int) == int(r["fold"]))]
                    r["predicted"] = [int(x) for x in got["row_id"]]
            out = PV.verify_roster(self.manifest_records, [{"split": sp["id"], "mode": sp["mode"]}], ro, parts,
                                   self.unit_records, self.cfg.to_dict(), self.times)
            if self.run.family in CATEGORICAL_KINDS:
                out += self._class_check(raw, P)
            if not out:
                self.roster_checked += list(parts)
            return out
        return check

    def _class_check(self, raw: dict[str, Any], P: pd.DataFrame) -> list[Any]:
        """alpha.7 (owner decision 1): the class probabilities R returned, before the chunk is committed - the
        declared class order, exactly one complete probability vector (K classes, finite, >= 0, sum 1) per predicted
        row and no other rows, the observed class index in 1..K and the predicted class = the most probable one."""
        from .partition import Finding, strict_int

        out: list[Any] = []
        cls = raw.get("classes")
        cls = [cls] if isinstance(cls, str) else list(cls or [])
        want = self.class_labels()
        if not want or cls != [c for c in want if c in cls] or len(cls) < 3:
            out.append(Finding("accounting.predictions", "", f"classes {cls!r} are not the declared category order"))
            return out
        if getattr(self, "classes", None) is None:
            self.classes = cls
        elif self.classes != cls:
            out.append(Finding("accounting.predictions", "", "the analysed classes changed between chunks"))
            return out
        K = len(cls)
        Q = _frame(raw.get("probs"))
        keys = {(str(r["split"]), strict_int(r["fold"]), strict_int(r["row_id"])): r for r in P.to_dict("records")} \
            if len(P) else {}
        if not len(Q):
            if keys:
                out.append(Finding("accounting.predictions", "", "predictions without class probabilities"))
            return out
        got: dict[tuple, list[tuple[int, str, float]]] = {}
        for r in Q.to_dict("records"):
            k = (str(r.get("split")), strict_int(r.get("fold")), strict_int(r.get("row_id")))
            got.setdefault(k, []).append((strict_int(r.get("class_index")), str(r.get("class")),
                                          float(r.get("probability")) if r.get("probability") is not None else math.nan))
        if set(got) != set(keys):
            out.append(Finding("accounting.predictions", "", f"{len(set(got) ^ set(keys))} row(s) with probabilities "
                                                             "and predictions that do not match"))
        for k, recs in got.items():
            recs = sorted(recs, key=lambda x: (x[0] is None, x[0] or 0))
            p = np.array([x[2] for x in recs])
            if [x[0] for x in recs] != list(range(1, K + 1)) or [x[1] for x in recs] != cls or \
                    not np.all(np.isfinite(p)) or np.any(p < 0) or abs(p.sum() - 1) > 1e-6:
                out.append(Finding("accounting.predictions", f"{k[0]}:fold{k[1]}", f"row {k[2]}: not one complete "
                                                                                  "probability vector in class order"))
                continue
            r = keys.get(k)
            if r is not None and (strict_int(r.get("observed")) not in range(1, K + 1)
                                  or strict_int(r.get("predicted")) != int(np.argmax(p)) + 1):
                out.append(Finding("accounting.predictions", f"{k[0]}:fold{k[1]}", f"row {k[2]}: observed / predicted "
                                                                                  "class index inconsistent"))
        return out

    def class_labels(self) -> list[str]:
        if self.run.family not in CATEGORICAL_KINDS:
            return []
        from ..analysis.eda import category_codes

        return [str(x) for x in category_codes(self.v, self.run.settings.outcome)[1]]

    def _boot_check(self, bs: list[int]) -> Callable[[dict[str, Any]], list[Any]]:
        from . import partition as PV

        def check(raw: dict[str, Any]) -> list[Any]:
            bt = raw.get("boot") or {}
            ro = _records(bt.get("roster") if isinstance(bt, dict) else None)
            # B2-VAL-O01: each draw's returned status and the chunk's refused fits (budget-interrupted selections)
            D = _frame(bt.get("draws") if isinstance(bt, dict) and "draws" in bt else bt)
            st = {PV.strict_int(r.get("b")): str(r.get("status")) for r in D.to_dict("records")} if len(D) else {}
            den = (raw.get("budget") or {}).get("denied")
            den = den[0] if isinstance(den, list) and den else den
            out = PV.verify_boot_roster([r for r in self.draw_records if int(r["b"]) in set(bs)], ro, bs,
                                        statuses=st, denied=den if isinstance(den, (int, float)) and
                                        not isinstance(den, bool) else None)
            if not out:
                self.roster_checked += [f"boot{b}" for b in bs]
            return out
        return check

    def partition_block(self, manifest: list[dict[str, Any]], draws: list[dict[str, Any]]) -> dict[str, Any]:
        """REQ-11 / EXT-A4-21: the exact partition identity (digest of units, manifests, draws, time values and the
        partition settings), per-part training / test row digests, and whether every committed part's ACTUAL R roster
        was verified."""
        from . import partition as PV

        committed = {p for got in self.committed.values() for p in got}
        splits = [{"split": sp["id"], "mode": sp["mode"]} for sp in self.splits]
        times = ([[int(r), float(t)] for r, t in sorted(self.times.items())] if self.times is not None else None)
        return {"schema": PV.SCHEMA, "identity": PV.partition_identity(self.unit_records, manifest, draws,
                                                                       self.cfg.to_dict(), self.times),
                "parts": PV.part_digests(manifest, splits), "times": times,
                "time_var": time_variable(self.run, self.cfg) if self.cfg.target == "forecast" else None,
                "roster_verified": committed <= set(self.roster_checked),
                "roster_parts_verified": sorted(committed & set(self.roster_checked)),
                "checks": sorted(PV.CHECKS)}

    def ledger(self) -> list[dict[str, Any]]:
        """AUD135-04: every PLANNED part with its execution state: the returned status of a committed part, 'uncommitted'
        (dispatched, no validated response), or 'not_run'."""
        dispatched = {p for a in self.attempts for p in a["parts"]}
        done = {p: st for got in self.committed.values() for p, st in got.items()}
        out = []
        for ch in self.plan["chunks"]:
            for p in ch["parts"]:
                meta = self.plan["parts"][p]
                st = done.get(p) or ("uncommitted" if p in dispatched else "not_run")
                out.append({"part": p, "mode": meta["mode"], "split": meta.get("split", ""), "fold": meta.get("fold"),
                            "b": meta.get("b"), "chunk": ch["chunk"], "status": st, "committed": p in done})
        return out

    def replay_spec(self, out: dict[str, Any]) -> dict[str, Any]:
        """What the reproduction replays (committed chunks, in commit order) and the planned scope it verifies against
        the embedded plan instead (splits / draws whose chunks were not committed)."""
        committed_splits = {self.plan["parts"][p]["split"] for got in self.committed.values() for p in got
                            if self.plan["parts"][p]["mode"] != "bootstrap"}
        committed_b = {self.plan["parts"][p]["b"] for got in self.committed.values() for p in got
                       if self.plan["parts"][p]["mode"] == "bootstrap"}
        pend_m = [r for r in out["manifest"] if r["split"] not in committed_splits]
        pend_d = [r for r in out["draws"] if r["b"] not in committed_b]
        # B2-VAL-O01: the recorded fit counters of each committed chunk, in commit order (= the replayed chunk order)
        budget = [{"chunk": int(a["chunk"]), "remaining": int(a["remaining_before"]), "used": int(a["used"]),
                   "denied": int(a["denied"])} for a in self.attempts if a.get("outcome") == "committed"]
        return {"ledger": out["execution"]["parts"], "pending_manifest": pend_m, "pending_draws": pend_d,
                "budget": budget,
                "splits": [{"split": sp["id"], "mode": sp["mode"], "repeat": sp["repeat"]} for sp in self.splits],
                "config": {"holdout_fraction": self.cfg.holdout_fraction, "k": self.cfg.k, "target": self.cfg.target},
                "alias_map": self.alias_names(),
                "rules": {sp["id"]: _size_rule(sp["mode"], self.cfg) for sp in self.splits},
                # AUD136-02: the exact unit keys of every analysed row, from the verified view at fit time (the same
                # object the manifests were built from), embedded in the script independently of the exported CSVs
                "units": [{"row_id": int(r), "participant": str(pk), "cluster": str(ck)} for r, pk, ck in
                          zip(self.units["row_id"], self.units["participant"], self.units["cluster"])]}

    # ---- aggregation ----
    def assemble(self, folds: list[pd.DataFrame], preds: list[pd.DataFrame], boot: list[pd.DataFrame], status: str,
                 problems: list[str], coefs: list[pd.DataFrame] | None = None,
                 probs: list[pd.DataFrame] | None = None) -> dict[str, Any]:
        cfg = self.cfg
        F = pd.concat(folds, ignore_index=True) if folds else pd.DataFrame()
        P = pd.concat([p for p in preds if len(p)], ignore_index=True) if any(len(p) for p in preds) else pd.DataFrame()
        Bt = pd.concat(boot, ignore_index=True) if boot else pd.DataFrame()
        binary = self.run.family == "binomial" or getattr(self.run.settings, "family", "") == "binomial"
        kind = metric_kind(self.run)
        n_failed = int((F["status"] != "scored").sum()) if len(F) else 0
        planned = planned_parts(cfg)
        if status == "complete" and (n_failed or len(F) < planned or (cfg.B and "bootstrap" in cfg.modes
                                                                       and len(Bt) < cfg.B)):
            status = "partial"
        if status == "complete" and len(Bt) and (Bt["status"] != "fitted").any():
            status = "partial"
        if len(F) and (F["status"] == "budget").any() or len(Bt) and (Bt["status"] == "budget").any():
            status = "partial" if status in ("complete", "partial") else status
        Q = pd.concat([q for q in (probs or []) if len(q)], ignore_index=True) if any(len(q) for q in (probs or [])) \
            else pd.DataFrame()
        class_perf: list[dict[str, Any]] = []
        classes = list(getattr(self, "classes", None) or [])
        if kind in CATEGORICAL_KINDS:
            summary, class_perf = categorical_performance(P, Q, classes, kind) if len(P) else ([], [])
        else:
            summary = performance(F, P, binary, cfg.target, kind) if len(P) else []
        C = pd.concat([c for c in (coefs or []) if len(c)], ignore_index=True) if any(len(c) for c in (coefs or [])) \
            else pd.DataFrame()
        index_of = [int(c.index) for c in self.cands]
        coef_est = coefficient_estimand_status(self.run)       # BETA1-AUD-05: declared, stored, replayed
        unavailable = coef_est["status"] == "unavailable"
        if unavailable and len(C):       # never expected (R records none); kept visible, shown as INVALID status
            problems = list(problems) + ["internal: coefficient records were returned for an unavailable estimand"]
        # B3-MAN-04: R returns the canonical identity (design name) and the display label of every coefficient as
        # separate fields; they are stored as returned (never relabelled here) after an exact consistency check
        bad_id = coefficient_identity_problems(Bt.to_dict("records") if len(Bt) else [],
                                               C.to_dict("records") if len(C) else [])
        if bad_id:
            problems = list(problems) + ["coefficient identity: " + "; ".join(bad_id[:5])]
            status = "failed"
        stability = stability_table(Bt, self.labels, index_of, self.keys, unavailable=unavailable) if len(Bt) else []
        estimands = estimand_table(Bt, C, dict(zip(index_of, self.labels))) if len(Bt) and not unavailable else []
        manifest = manifest_records(self.units, self.splits)
        # AUD135-02: an explicit draw-position key (a source row drawn twice appears twice in a draw)
        draws = draw_records(self.draws)
        import uuid

        from .space import GRAMMAR_VERSION
        realized = realized_sizes(self.units, self.splits, cfg) if self.splits else []
        from ..core.identity import IDENTITY_SCHEMA

        parts = self.ledger()
        execution = {"schema": 1, "planned_parts": len(parts),
                     "committed_parts": sum(1 for p in parts if p["committed"]),
                     "not_run_parts": sum(1 for p in parts if p["status"] == "not_run"),
                     "uncommitted_parts": sum(1 for p in parts if p["status"] == "uncommitted"),
                     "budget_parts": sum(1 for p in parts if p["status"] == "budget"),
                     "chunks_planned": len(self.plan["chunks"]), "chunks_committed": len(self.committed),
                     "parts": parts, "attempts": [dict(a) for a in self.attempts],
                     "scope": "COMPLETE: every planned part committed" if all(p["committed"] for p in parts) else
                              "PARTIAL: only committed parts are results; planned manifests describe the whole plan"}
        return {
            "grammar": GRAMMAR, "config": cfg.to_dict(), "status": status, "problems": problems, "binary": bool(binary),
            "metric_kind": kind, "failure_accounting": failure_accounting(F, Bt, cfg),
            "validation_id": uuid.uuid4().hex[:12], "schema": RECORD_SCHEMA,
            # BETA1-AUD-05 (record schema 3 / evidence schema 2): explicit coefficient-estimand availability
            "coefficient_estimands": coef_est, "evidence_schema": EVIDENCE_SCHEMA_VERSION,
            # V134-008: the real identities of the search this validation repeats (never blank / arbitrary)
            "search_id": self.run.id, "search_identity": self.run.fit_id or "",
            "search_grammar": GRAMMAR_VERSION, "search_signature": self.run.signature,
            "search_identity_schema": int(getattr(self.run, "identity_schema", 2) or 2),
            "search_content_id": (getattr(self.run, "data_snapshot", None) or {}).get("content_id", ""),
            "execution": execution, "identity_schema": IDENTITY_SCHEMA,
            "units": [{"row_id": int(r), "participant": str(pk), "cluster": str(ck)} for r, pk, ck in
                      zip(self.units["row_id"], self.units["participant"], self.units["cluster"])],
            "data_sha256": getattr(getattr(self.ds, "source", None), "sha256", "") or "",
            "pool": self.info.get("pool"), "pool_label": self.info.get("pool_label", ""),
            "stop_rule": stop_target(self.run) if cfg.pipeline == "pipeline" else None,
            "candidate_keys": [{"index": int(c.index), "key": k} for c, k in zip(self.cands, self.keys)],
            "realized": realized, "estimands": estimands,
            "target_label": TARGETS[cfg.target][0], "target_estimand": TARGETS[cfg.target][1],
            "pipeline_label": PIPELINES[cfg.pipeline], "rule_label": RULES[cfg.rule] if cfg.pipeline == "pipeline" else "",
            "candidates": [{"index": int(c.index), "label": lab} for c, lab in zip(self.cands, self.labels)],
            "pool_scope": self.info.get("pool_scope"), "adaptive": bool(self.info.get("adaptive")),
            "provenance": dict(self.provenance), "workload": dict(self.workload),
            "fit_budget": {**self.budget, "requested_bound": self.workload["bound"],
                           "estimate": self.workload["estimate"], "unit": self.workload["unit"]},
            "coefs": C.to_dict("records") if len(C) else [],
            # B3-MAN-04 (record schema 4): the recorded alias -> display-name map the labels were derived with
            "coefficient_names": self.alias_names(),
            "feasibility": {k: v for k, v in self.info.items() if k not in ("problems",)},
            "rng": {"generator": "numpy PCG64([seed, stream])", "seed": cfg.seed, "numpy": np.__version__},
            "folds": F.to_dict("records"), "predictions": P.to_dict("records"), "bootstrap": Bt.to_dict("records"),
            "performance": summary, "stability": stability, "manifest": manifest, "draws": draws,
            "scripts": self.scripts,
            "partition": self.partition_block(manifest, draws),
            "partition_identity": None,           # set below only when every committed part's roster was verified
            "result_scope": RESULT_SCOPE,
            **({"classes": classes, "class_probs": Q.to_dict("records") if len(Q) else [],
                "class_performance": class_perf} if kind in CATEGORICAL_KINDS else {}),
        }


# ---- metrics ------------------------------------------------------------------------------------------------------

def _auc(y: np.ndarray, p: np.ndarray) -> float:
    n1, n0 = int((y == 1).sum()), int((y == 0).sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = pd.Series(p).rank().to_numpy()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _metrics(y: np.ndarray, p: np.ndarray, base: np.ndarray, binary: bool, kind: str | None = None) -> dict[str, float]:
    if binary:
        q = np.clip(p, 1e-12, 1 - 1e-12)
        return {"log_loss": float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))),
                "Brier": float(np.mean((y - p) ** 2)), "AUC": _auc(y, p)}
    e = y - p
    den = float(np.sum((y - base) ** 2))
    out = {"RMSE": float(np.sqrt(np.mean(e ** 2))), "MAE": float(np.mean(np.abs(e))),
           "R2_out_of_sample": (1 - float(np.sum(e ** 2)) / den) if den > 0 else float("nan")}
    if kind == "count":          # unit deviance 2 (y log(y / mu) - (y - mu)), y log y = 0 at y = 0
        with np.errstate(divide="ignore", invalid="ignore"):
            t = np.where(y > 0, y * np.log(y / p), 0.0)
        d = 2 * (t - (y - p))
        out["mean_poisson_deviance"] = float(np.mean(d)) if np.all(p > 0) else float("nan")
    elif kind == "gamma":        # unit deviance 2 (-log(y / mu) + (y - mu) / mu)
        ok = np.all(p > 0) and np.all(y > 0)
        out["mean_gamma_deviance"] = float(np.mean(2 * (-np.log(y / p) + (y - p) / p))) if ok else float("nan")
    return out


def failure_accounting(F: pd.DataFrame, Bt: pd.DataFrame, cfg: "ValidationConfig") -> dict[str, Any]:
    """REQ-05: every planned part and its fate (scored / failed by reason / budget-stopped), never imputed."""
    planned = planned_parts(cfg)
    out: dict[str, Any] = {"parts_planned": planned, "parts_returned": int(len(F)),
                           "parts_scored": int((F["status"] == "scored").sum()) if len(F) else 0}
    out["parts_not_scored"] = out["parts_returned"] - out["parts_scored"]
    out["parts_missing"] = max(0, planned - out["parts_returned"])
    if len(F) and "reason" in F:
        bad = F[F["status"] != "scored"]
        out["not_scored_by_reason"] = {str(k): int(v) for k, v in bad.groupby(
            bad["status"].astype(str) + ": " + bad["reason"].fillna("").astype(str)).size().items()}
    if "bootstrap" in cfg.modes:
        b = Bt.drop_duplicates("b") if len(Bt) and "b" in Bt else Bt
        out.update(draws_planned=int(cfg.B), draws_returned=int(len(b)),
                   draws_fitted=int((b["status"] == "fitted").sum()) if len(b) else 0)
        out["draws_failed"] = out["draws_returned"] - out["draws_fitted"]
    return out


def performance(F: pd.DataFrame, P: pd.DataFrame, binary: bool, target: str,
                kind: str | None = None) -> list[dict[str, Any]]:
    """Per fold, then pooled per split mode: observation-weighted (all held-out rows) and group-weighted (each
    participant, or each cluster for the new-cluster target, counts once). R² is against the TRAINING mean of the fold."""
    out = []
    means = {(r["split"], r["fold"]): r["train_mean"] for r in F.to_dict("records") if r.get("status") == "scored"}
    P = P.copy()
    P["base"] = [means.get((s, f), np.nan) for s, f in zip(P["split"], P["fold"])]
    for (sp, fo), g in P.groupby(["split", "fold"], sort=True):
        m = _metrics(g["observed"].to_numpy(float), g["predicted"].to_numpy(float), g["base"].to_numpy(float), binary,
                     kind)
        out.append({"split": sp, "fold": int(fo), "weighting": "fold", "n": int(len(g)), **m})
    unit = "cluster" if target == "cluster" else "participant"
    for sp, g in P.groupby(P["split"].str.replace(r"\d+$", "", regex=True)):
        y, p, b = g["observed"].to_numpy(float), g["predicted"].to_numpy(float), g["base"].to_numpy(float)
        out.append({"split": sp, "fold": 0, "weighting": "observation-weighted (pooled rows)", "n": int(len(g)),
                    **_metrics(y, p, b, binary, kind)})
        if not binary and target != "rows":
            per = g.assign(se=(g["observed"] - g["predicted"]) ** 2, ae=(g["observed"] - g["predicted"]).abs()) \
                .groupby(["split", unit]).agg(mse=("se", "mean"), mae=("ae", "mean"))
            out.append({"split": sp, "fold": 0, "weighting": f"{unit}-weighted (each {unit} once)", "n": int(len(per)),
                        "RMSE": float(np.sqrt(per["mse"].mean())), "MAE": float(per["mae"].mean()),
                        "R2_out_of_sample": float("nan")})
    return out


def _cat_metrics(y: np.ndarray, P: np.ndarray, ordinal: bool) -> dict[str, float]:
    """Class-probability metrics (METRIC_KINDS["ordinal" / "multinomial"]): y = observed class index 1..K, P = n x K
    probabilities in the declared class order."""
    n, K = P.shape
    O = np.zeros_like(P)
    O[np.arange(n), y - 1] = 1.0
    q = np.clip(P[np.arange(n), y - 1], 1e-12, 1 - 1e-12)
    out = {"log_loss": float(-np.mean(np.log(q))), "Brier_multiclass": float(np.mean(np.sum((P - O) ** 2, axis=1)))}
    if ordinal:
        C, Oc = np.cumsum(P, axis=1)[:, :-1], np.cumsum(O, axis=1)[:, :-1]
        out["ranked_probability_score"] = float(np.mean(np.sum((C - Oc) ** 2, axis=1) / (K - 1)))
    out["accuracy"] = float(np.mean(np.argmax(P, axis=1) + 1 == y))     # argmax: the first (lowest) class on ties
    return out


def _class_rows(y: np.ndarray, P: np.ndarray, classes: list[str]) -> list[dict[str, Any]]:
    """Per-class metrics: observed / predicted (most probable) counts, recall = correct / observed, precision = correct /
    predicted (missing when the denominator is 0), mean predicted probability of the class."""
    n = len(y)
    pred = np.argmax(P, axis=1) + 1
    out = []
    for k, c in enumerate(classes, start=1):
        obs, prd = int(np.sum(y == k)), int(np.sum(pred == k))
        hit = int(np.sum((y == k) & (pred == k)))
        out.append({"class_index": k, "class": c, "n": n, "n_observed": obs, "n_predicted": prd,
                    "recall": hit / obs if obs else float("nan"), "precision": hit / prd if prd else float("nan"),
                    "mean_probability": float(np.mean(P[:, k - 1])) if n else float("nan")})
    return out


def categorical_performance(P: pd.DataFrame, Q: pd.DataFrame, classes: list[str],
                            kind: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """alpha.7 (owner decision 1): ordinal / multinomial held-out metrics from the predicted class probabilities, per
    fold and pooled per split mode (observation-weighted: every held-out row once; repeats of K-fold pooled). Rows
    that could not be predicted are not in P (counted per part in folds.excluded_*); no metric imputes them."""
    K = len(classes)
    if not len(P) or not len(Q) or K < 3:
        return [], []
    wide = Q.assign(class_index=Q["class_index"].astype(int)).pivot_table(
        index=["split", "fold", "row_id"], columns="class_index", values="probability", aggfunc="first")
    wide = wide.reindex(columns=list(range(1, K + 1)))
    D = P[["split", "fold", "row_id", "observed"]].merge(wide.reset_index(), on=["split", "fold", "row_id"], how="left")
    perf, cls = [], []

    def add(sp: str, fo: int, weighting: str, g: pd.DataFrame) -> None:
        y = g["observed"].to_numpy(float).astype(int)
        M = g[list(range(1, K + 1))].to_numpy(float)
        perf.append({"split": sp, "fold": int(fo), "weighting": weighting, "n": int(len(g)),
                     **_cat_metrics(y, M, kind == "ordinal")})
        cls.extend({"split": sp, "fold": int(fo), "weighting": weighting, **r} for r in _class_rows(y, M, classes))
    for (sp, fo), g in D.groupby(["split", "fold"], sort=True):
        add(sp, fo, "fold", g)
    for sp, g in D.groupby(D["split"].str.replace(r"\d+$", "", regex=True)):
        add(sp, 0, "observation-weighted (pooled rows)", g)
    return perf, cls


def coefficient_identity_problems(boot: list[dict[str, Any]], coefs: list[dict[str, Any]]) -> list[str]:
    """B3-MAN-04: exact identity consistency of the bootstrap coefficient records as R returned them (empty = consistent).
    Every coefficient record has a canonical name (its design column, alias-based) and a non-empty display label, at
    most one record per (draw, canonical name), one label per canonical name (the display mapping is a function); every
    fitted draw has exactly n_coef records and its draw-summary coefficient / label / estimate are those of its LAST
    record (canonical, never a display string); a draw without records names no coefficient."""
    out: list[str] = []
    by_b: dict[int, list[dict[str, Any]]] = {}
    seen: set[tuple[int, str]] = set()
    label_of: dict[str, str] = {}
    for c in coefs:
        try:
            b = int(c.get("b"))
        except (TypeError, ValueError):
            out.append(f"a coefficient record without a draw number ({c.get('coefficient')!r})")
            continue
        name, lab = c.get("coefficient"), c.get("coefficient_label")
        if not isinstance(name, str) or not name:
            out.append(f"draw {b}: a coefficient record without a canonical name")
            continue
        if not isinstance(lab, str) or not lab:
            out.append(f"draw {b}: coefficient {name} has no display label")
        if (b, name) in seen:
            out.append(f"draw {b}: coefficient {name} recorded more than once")
        seen.add((b, name))
        if label_of.setdefault(name, lab) != lab:
            out.append(f"coefficient {name} carries two display labels ({label_of[name]!r}, {lab!r})")
        by_b.setdefault(b, []).append(c)
    for r in boot:
        try:
            b = int(r.get("b"))
        except (TypeError, ValueError):
            continue
        cs = by_b.get(b, [])
        if r.get("status") != "fitted" or r.get("coef_status") == "unavailable":
            if cs:
                out.append(f"draw {b}: coefficient records for a draw that records none")
            continue
        n = r.get("n_coef")
        if _missing(n):
            # a draw that records no coefficient count (no fit result returned, e.g. a producer without per-draw
            # counts) is consistent only when it claims nothing: no record and no named coefficient
            if cs or (r.get("coefficient") or "") or (r.get("coefficient_label") or ""):
                out.append(f"draw {b}: no coefficient count recorded but {len(cs)} coefficient record(s) / named "
                           f"coefficient {r.get('coefficient')!r}")
            continue
        if int(float(n)) != len(cs):
            out.append(f"draw {b}: n_coef {n!r} but {len(cs)} coefficient record(s)")
        last = cs[-1] if cs else {"coefficient": "", "coefficient_label": "", "estimate": None}
        if (r.get("coefficient") or "") != last["coefficient"] or (r.get("coefficient_label") or "") != \
                (last.get("coefficient_label") or ""):
            out.append(f"draw {b}: the draw names coefficient {r.get('coefficient')!r} ({r.get('coefficient_label')!r}), "
                       f"its last coefficient record is {last['coefficient']!r} ({last.get('coefficient_label')!r})")
        elif cs and not (r.get("estimate") == last.get("estimate")):
            out.append(f"draw {b}: the draw's estimate differs from its last coefficient record")
    return out


def stability_table(Bt: pd.DataFrame, labels: list[str], index_of: list[int] | None = None,
                    keys: list[str] | None = None, unavailable: bool = False) -> list[dict[str, Any]]:
    """Selection frequency with BOTH denominators (all attempted draws, successful draws), sign stability conditional
    on selection, percentiles of the estimate among draws that selected the candidate. Failed draws are never zeros.
    V134-003: draws are counted by the candidate INDEX (identity), never by the display label; under the single-winner
    rule the selected counts sum to the successful draws. BETA1-AUD-05: `estimate_status` says why the sign /
    percentile columns are empty - "unavailable" (the search's coefficient estimands are unavailable), "not selected",
    "no estimate" (selected, no finite estimate) - or "estimated"."""
    att = int(len(Bt))
    ok = Bt[Bt["status"] == "fitted"]
    nok = int(len(ok))
    out = []
    index_of = index_of if index_of is not None else list(range(len(labels)))
    sel_idx = pd.to_numeric(ok["selected_index"], errors="coerce") if "selected_index" in ok else pd.Series(dtype=float)
    for j, lab in enumerate(labels):
        sel = ok[(sel_idx == index_of[j]).to_numpy()] if len(ok) else ok
        est = pd.to_numeric(sel["estimate"], errors="coerce").dropna()
        rec = {"candidate_index": int(index_of[j]), "candidate_key": keys[j] if keys else "",
               "candidate": lab, "selected": int(len(sel)), "attempted": att, "successful": nok,
               "freq_of_attempted": len(sel) / att if att else float("nan"),
               "freq_of_successful": len(sel) / nok if nok else float("nan"),
               "flagged_fits": int((sel["diagnostics"].astype(str) != "clean").sum()) if len(sel) else 0,
               # B3-MAN-04: the canonical identity of the first selecting draw's coefficient, its label separately
               "coefficient": str(sel["coefficient"].iloc[0]) if len(sel) and "coefficient" in sel else "",
               "coefficient_label": str(sel["coefficient_label"].iloc[0]) if len(sel) and "coefficient_label" in sel
               else "",
               "positive_sign": float((est > 0).mean()) if len(est) else float("nan"),
               "estimate_p2.5": float(est.quantile(0.025)) if len(est) else float("nan"),
               "estimate_median": float(est.median()) if len(est) else float("nan"),
               "estimate_p97.5": float(est.quantile(0.975)) if len(est) else float("nan"),
               "estimate_status": "unavailable" if unavailable else "not selected" if not len(sel) else
               "no estimate" if not len(est) else "estimated"}
        out.append(rec)
    return out


def estimand_table(Bt: pd.DataFrame, C: pd.DataFrame, labels: dict[int, str]) -> list[dict[str, Any]]:
    """V134-011: one record per (selected candidate, coefficient) of the primary test: sign stability and percentiles
    conditional on that candidate being selected AND that coefficient existing; separate from selection frequency.
    Not a probability that the effect is real and not a post-selection confidence interval."""
    if C is None or not len(C):
        return []
    ok = Bt[Bt["status"] == "fitted"]
    out = []
    for (ix, coef), g in C.groupby(["selected_index", "coefficient"], sort=True):
        n_sel = int((pd.to_numeric(ok["selected_index"], errors="coerce") == ix).sum())
        est = pd.to_numeric(g["estimate"], errors="coerce").dropna()
        out.append({"candidate_index": int(ix), "candidate": labels.get(int(ix), str(ix)),
                    "term": str(g["term"].iloc[0]), "coefficient": str(coef),
                    "coefficient_label": str(g["coefficient_label"].iloc[0]) if "coefficient_label" in g else str(coef),
                    "draws_selected": n_sel, "draws_with_estimate": int(len(est)),
                    "positive_sign": float((est > 0).mean()) if len(est) else float("nan"),
                    "estimate_p2.5": float(est.quantile(0.025)) if len(est) else float("nan"),
                    "estimate_median": float(est.median()) if len(est) else float("nan"),
                    "estimate_p97.5": float(est.quantile(0.975)) if len(est) else float("nan")})
    return out


def realized_sizes(u: pd.DataFrame, splits: list[dict[str, Any]], cfg: ValidationConfig) -> list[dict[str, Any]]:
    """V134-008: requested vs realized test-part sizes per split and fold, in units of the target and in rows."""
    col = _unit_col(cfg.target)
    out = []
    for sp in splits:
        f = u.assign(fold=u["row_id"].map(sp["folds"]))
        units_all = f[col].nunique() if cfg.target != "rows" else len(f)
        for k in sorted(set(f["fold"]) - {0, -1}):
            te = f[f["fold"] == k]
            n_units = te[col].nunique() if cfg.target != "rows" else len(te)
            out.append({"split": sp["id"], "mode": sp["mode"], "fold": int(k),
                        "requested_fraction": (0.0 if sp["mode"] == "time" else       # the origin, not a fraction
                                               cfg.holdout_fraction if sp["mode"] == "holdout" else 1.0 / cfg.k),
                        "test_units": int(n_units), "units": int(units_all),
                        "realized_unit_fraction": n_units / units_all if units_all else float("nan"),
                        "test_rows": int(len(te)), "rows": int(len(f)),
                        "realized_row_fraction": len(te) / len(f) if len(f) else float("nan"),
                        "rule": _size_rule(sp["mode"], cfg)})
    return out


def _size_rule(mode: str, cfg: ValidationConfig) -> str:
    if mode == "time":
        return ("time-ordered: test = rows with origin <= time < next origin (last origin: all later rows); training = "
                "earlier rows only")
    return (("ceil(fraction x units) test units" + (" per cluster (at least one training participant kept)"
                                                     if cfg.target == "participant_in_cluster" else ""))
            if mode == "holdout" else "units dealt round-robin over K folds in random order; rows per fold follow the "
                                      "units' sizes (no row balancing is promised)")


def execution_plan(splits: list[dict[str, Any]], draws: list[dict[str, Any]], chunk: int) -> dict[str, Any]:
    """AUD135-04: the immutable plan - every part (a fold of a split, or one bootstrap draw) with its chunk. One chunk
    per split (all its folds), and `chunk` draws per bootstrap chunk."""
    parts: dict[str, dict[str, Any]] = {}
    chunks: list[dict[str, Any]] = []
    k = 0
    for i, sp in enumerate(splits):
        k += 1
        ids = []
        for f in sorted(x for x in set(sp["folds"].values()) if x > 0):   # 0 = training only, -1 = in no part
            pid = f"{sp['id']}:fold{int(f)}"
            parts[pid] = {"mode": sp["mode"], "split": sp["id"], "fold": int(f), "b": None}
            ids.append(pid)
        chunks.append({"chunk": k, "kind": "split", "index": i, "size": 1, "parts": ids})
    step = max(1, int(chunk))
    for i in range(0, len(draws), step):
        k += 1
        ids = []
        for d in draws[i:i + step]:
            pid = f"boot{int(d['b'])}"
            parts[pid] = {"mode": "bootstrap", "split": "", "fold": None, "b": int(d["b"])}
            ids.append(pid)
        chunks.append({"chunk": k, "kind": "boot", "index": i, "size": len(ids), "parts": ids})
    return {"parts": parts, "chunks": chunks}


def returned_parts(raw: dict[str, Any]) -> dict[str, str]:
    """{part id: status} of a chunk response (folds of a split, or bootstrap draws); duplicates are an error."""
    out: dict[str, str] = {}
    recs: list[dict[str, Any]] = []
    if raw.get("folds") is not None:
        recs = _frame(raw.get("folds")).to_dict("records")
        keys = [(f"{r['split']}:fold{int(r['fold'])}", str(r.get("status"))) for r in recs]
    else:
        bt = raw.get("boot") or {}
        recs = _frame(bt.get("draws") if isinstance(bt, dict) and "draws" in bt else bt).to_dict("records")
        keys = [(f"boot{int(r['b'])}", str(r.get("status"))) for r in recs]
    for pid, st in keys:
        if pid in out:
            raise ValidationError(f"the R response returned part {pid} twice")
        out[pid] = st
    return out


# ---- result tables / export -----------------------------------------------------------------------------------------

def summary_text(v: dict[str, Any]) -> str:
    c = v["config"]
    parts = [f"Validation status: {v['status'].upper()}" + (f" ({'; '.join(v['problems'])})" if v["problems"] else ""),
             f"Target: {v['target_label']} — {v['target_estimand']}.",
             f"Procedure: {v['pipeline_label']}" + (f"; selection rule: {v['rule_label']}" if v["rule_label"] else "") + ".",
             *([f"Candidate pool: {v['pool_label']}."] if v.get("pool_label") and c["pipeline"] == "pipeline" else []),
             *([f"Search: {v.get('search_id')} (fit identity {str(v.get('search_identity'))[:16]}…); validation run "
                f"{v.get('validation_id')}."] if v.get("validation_id") else []),
             f"Modes: {', '.join(MODES[m] for m in c['modes'])}; holdout {c['holdout_fraction']:.0%}, K = {c['k']}, "
             f"repeats = {c['repeats']}, B = {c['B']}, seed = {c['seed']}.",
             *([_coverage_text(v["execution"])] if v.get("execution") else []),
             *([_partition_text(v)] if v.get("partition") is not None or v.get("validation_id") else []),
             *(_estimand_line(v) if "bootstrap" in c["modes"] else []),
             "This is a predictive check of the stated target, separate from the discovery p-values; it is not a "
             "confirmatory test, and bootstrap selection frequencies are not probabilities that a hypothesis is true."]
    if c["pipeline"] == "fixed":
        parts.append("Fixed candidate: the model was chosen on ALL the data, so these scores are a conditional "
                     "(post-selection) assessment, not an independent validation of the search.")
    return "\n".join(parts)


def _estimand_line(v: dict[str, Any]) -> list[str]:
    """BETA1-AUD-05: one summary line on the bootstrap coefficient estimands (details in estimand_notes)."""
    av = estimand_availability(v)
    if av["status"] == "unavailable":
        return [f"Bootstrap coefficient estimands: UNAVAILABLE [{av['capability']}]"
                + (" (historical record: not disclosed when it was recorded)" if av["origin"] == "historical" else "")
                + " - selection frequency and stability over the draws are reported; no coefficient is estimated."]
    if av["status"] == "invalid":
        return ["Bootstrap coefficient estimands: INVALID STATUS (" + av["reason"] + ")."]
    return []


def _partition_text(v: dict[str, Any]) -> str:
    """EXT-A4-21 / REQ-11: the partition identity and whether the actual R roster was verified."""
    pb = v.get("partition")
    if not pb:
        return ("Partitions: recorded before alpha.6 - the planned manifest is shown, but the training / test rows R "
                "actually used were not verified (legacy record).")
    ok = pb.get("roster_verified")
    return (f"Partitions: identity {str(pb.get('identity'))[:16]}…; {len(pb.get('parts') or [])} planned part(s); "
            + ("the actual training / test rows of every committed part were verified against the plan."
               if ok else "the actual rows of some committed parts were NOT verified."))


def _coverage_text(e: dict[str, Any]) -> str:
    """AUD135-04: planned vs committed scope, in words."""
    t = (f"Execution: {e.get('committed_parts', 0):,} of {e.get('planned_parts', 0):,} planned parts committed "
         f"({e.get('chunks_committed', 0):,} of {e.get('chunks_planned', 0):,} chunks)")
    extra = [f"{e[k]:,} {lab}" for k, lab in (("budget_parts", "stopped by the fit budget"),
                                             ("not_run_parts", "not run"),
                                             ("uncommitted_parts", "dispatched without a validated response"))
             if e.get(k)]
    return t + ("; " + "; ".join(extra) if extra else "") + "."


def tables(v: dict[str, Any]) -> list[tuple[str, list[str], list[list[Any]], str]]:
    out = []

    def tab(name: str, recs: list[dict[str, Any]], notes: str, cols: list[str] | None = None) -> None:
        if not recs:
            return
        cols = cols or list(dict.fromkeys(k for r in recs for k in r))
        out.append((name, cols, [[r.get(k, "") for k in cols] for r in recs], notes))
    tab("Validation performance", v["performance"],
        "Held-out predictions only (never refitted on all data). R² out of sample = 1 − SSE / Σ(y − training mean)²; "
        "may be negative. 'fold' rows are per fold; pooled rows weight every held-out row (observation-weighted) or "
        "every participant / cluster once (group-weighted). No t-based CI across correlated folds is given."
        + {"count": " Count searches: predictions are expected counts (inverse link of the training fit); "
                    "mean_poisson_deviance = mean of 2 (y log(y / mu) - (y - mu)), the count error for every count "
                    "family (NB2's own deviance would depend on its estimated theta).",
           "gamma": " Gamma searches: predictions are expected means (inverse link); mean_gamma_deviance = mean of "
                    "2 (-log(y / mu) + (y - mu) / mu).",
           "ordinal": " Ordinal searches: predicted class probabilities of the training fit, classes lowest first; "
                      "log_loss = -mean log p(observed class); Brier_multiclass = mean of sum over classes (p_k - "
                      "1[y = k])^2; ranked_probability_score = mean of sum_{k<K} (F_k - 1[y <= k])^2 / (K - 1) "
                      "(cumulative probabilities, class order respected); accuracy = most probable class (ties: the "
                      "lower class) equals the observed one. Unpredicted rows are counted in Folds, never scored.",
           "multinomial": " Multinomial searches: predicted class probabilities of the training fit, classes in the "
                          "variable's category order; log_loss = -mean log p(observed class); Brier_multiclass = mean "
                          "of sum over classes (p_k - 1[y = k])^2; accuracy = most probable class (ties: the earlier "
                          "class) equals the observed one. Per-class metrics: Class performance. Unpredicted rows are "
                          "counted in Folds, never scored."}.get(v.get("metric_kind", ""), ""))
    if v.get("metric_kind") in CATEGORICAL_KINDS:
        tab("Class performance", v.get("class_performance") or [],
            "Per class (declared order) and part: held-out rows, observed and predicted (most probable) counts, recall "
            "= correct / observed, precision = correct / predicted (missing when the denominator is 0), mean predicted "
            "probability of the class. Pooled rows: every held-out row of the mode once.")
    fa = v.get("failure_accounting")
    if fa:
        tab("Failure accounting", [{"item": k, "value": (", ".join(f"{a} x{n}" for a, n in x.items()) or "none")
                                    if isinstance(x, dict) else x} for k, x in fa.items()],
            "Every planned part and draw with its fate: scored / fitted, failed (by reason) or not returned (budget, "
            "cancellation). Failures are never imputed or scored; metrics use scored parts only.")
    tab("Folds", v["folds"], "Every fold is listed, including failed ones (with the reason); a failed fold is never scored "
        "as zero. Excluded test rows are counted (incomplete, unseen category levels, not predicted).")
    # BETA1-AUD-05: an unavailable (or invalidly declared) coefficient estimand is shown as such - never as an empty
    # per-coefficient table, NaN signs / percentiles or zero coefficient counts. The record itself is not changed.
    av = estimand_availability(v)
    shown = av["bootstrap"] and av["status"] in ("unavailable", "invalid")
    est_note = " ".join(estimand_notes(v, av))
    hide = {"coefficient", "coefficient_label", "positive_sign", "estimate_p2.5", "estimate_median", "estimate_p97.5",
            "estimate", "n_coef"}

    def strip(recs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{k: x for k, x in r.items() if k not in hide} for r in recs] if shown else recs
    tab("Bootstrap stability", strip(display_coefficients(v, v["stability"])),
        "Selection frequency over all attempted draws and over successful draws; sign stability and percentiles only "
        "among draws that selected the candidate (an unselected coefficient is not replaced by 0). Naive percentile "
        "intervals after selection are not valid confirmatory intervals."
        + (" Coefficient, sign and percentile columns are not shown: " + est_note if shown else ""))
    if shown:
        fitted = [b for b in v.get("bootstrap") or [] if b.get("status") == "fitted"]
        tab("Bootstrap coefficient estimands", [{
            "status": "UNAVAILABLE" if av["status"] == "unavailable" else "INVALID STATUS",
            "capability": av["capability"], "record": ("historical (validation record schema "
                                                       f"{av['record_schema']})" if av["origin"] == "historical"
                                                       else "recorded status"),
            "draws attempted": len(v.get("bootstrap") or []), "draws fitted": len(fitted)}], est_note)
    else:
        tab("Bootstrap estimands", display_coefficients(v, v.get("estimands") or []),
            "One row per coefficient of the selected candidate's primary test (a multi-df test has several): sign and "
            "percentiles among the draws that selected that candidate. Separate from selection frequency; not a "
            "probability that the effect is real and not a post-selection confidence interval.")
    tab("Requested vs realized test sizes", v.get("realized") or [],
        "Units of the prediction target and rows held out per split and fold. The rule is ceil(fraction x units); rows "
        "follow the units' sizes, so the row share can differ from the unit share.")
    if v["bootstrap"]:
        tab("Bootstrap draws", strip(display_coefficients(v, v["bootstrap"])), "One row per draw (failed draws keep their reason)."
            + (" coef_status: " + "; ".join(f"{k} = {t}" for k, t in COEF_DRAW_STATUS.items()) + "."
               if any("coef_status" in b for b in v["bootstrap"]) else "")
            + (" Coefficient columns are not shown (see Bootstrap coefficient estimands)." if shown else ""))
    return out


def _term_display(term: Any, names: dict[str, str]) -> str:
    """A canonical (alias-based) model term in words: its variables' recorded display names joined by ' × ' (term
    labels are built from internal aliases, which never contain ':')."""
    if not isinstance(term, str) or not term:
        return ""
    return " × ".join("Time" if p in ("sx_time", "sx_timef") else names.get(p, p) for p in term.split(":"))


def display_coefficients(v: dict[str, Any], recs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """B3-MAN-04 / §3: the rows as SHOWN to the user (results tables, reports). A record of schema >= 4 stores each
    coefficient's canonical identity (internal design name) and its display label separately: the shown `coefficient`
    is the label and `term` reads in variable names, so no internal alias reaches the user (the evidence files keep
    both fields). Older records are shown exactly as recorded. The record itself is never modified."""
    if _int0(v.get("schema")) < RECORD_SCHEMA:
        return recs
    names = v.get("coefficient_names") if isinstance(v.get("coefficient_names"), dict) else {}
    out = []
    for r in recs:
        if "coefficient_label" in r:
            r = {k: (r.get("coefficient_label") if k == "coefficient" else _term_display(x, names) if k == "term"
                     else x) for k, x in r.items() if k != "coefficient_label"}
        out.append(r)
    return out


_R_ESC = {"\\": "\\", '"': '"', "n": "\n", "r": "\r", "t": "\t"}


def _r_unstr(lit: str) -> str | None:
    """The text of an R string literal body written by codegen.r_str (backslash escapes of backslash, quote, n, r, t,
    uXXXX and U{XXXXXXXX}); None for anything else."""
    import re

    out, i = [], 0
    while i < len(lit):
        ch = lit[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        nxt = lit[i + 1:i + 2]
        if nxt in _R_ESC:
            out.append(_R_ESC[nxt])
            i += 2
        elif nxt == "u" and re.fullmatch(r"[0-9a-fA-F]{4}", lit[i + 2:i + 6] or ""):
            out.append(chr(int(lit[i + 2:i + 6], 16)))
            i += 6
        elif nxt == "U" and re.fullmatch(r"\{[0-9a-fA-F]{8}\}", lit[i + 2:i + 12] or ""):
            out.append(chr(int(lit[i + 3:i + 11], 16)))
            i += 12
        else:
            return None
    return "".join(out)


def recorded_alias_map(script: str) -> dict[str, str] | None:
    """B3-MAN-04: the alias -> display-name map a stored reproduction script declares (its `sx_alias <- ...` line, as
    written by reproduce_script since v1.3.6) - the mapping recorded with a historical validation. None when the script
    has no such line or it does not parse exactly."""
    import re

    lines = [ln for ln in (script or "").splitlines() if ln.startswith("sx_alias <- ")]
    if len(lines) != 1:
        return None
    body = lines[0][len("sx_alias <- "):]
    if body == "character()":
        return {}
    if not (body.startswith("c(") and body.endswith(")")):
        return None
    body, out, pos = body[2:-1], {}, 0
    pat = re.compile(r'(v\d{3,}) = "((?:[^"\\]|\\.)*)"')
    while pos < len(body):
        m = pat.match(body, pos)
        if m is None or m.group(1) in out:
            return None
        txt = _r_unstr(m.group(2))
        if txt is None:
            return None
        out[m.group(1)] = txt
        pos = m.end()
        if pos < len(body):
            if not body.startswith(", ", pos):
                return None
            pos += 2
    return out


# an internal alias with what follows it up to a separator (v002, v0033 = alias v003 + level '3')
_ALIAS_TOKEN = re.compile(r"(?<![A-Za-z0-9._])v\d{3,}[^\s:,;()\u00d7]*")


def historical_label_notes(v: dict[str, Any]) -> list[str]:
    """F140-OD-02 (owner decision 2026-12-11; F140-OBS-06 / B3-MAN-04): a display-time notice and alias legend for a
    historical validation record (record schema < 4, v1.3.6 to 1.4.0-beta.3) whose tables show internal variable
    aliases (v002, v0033 ...), which such records store and display as recorded. The legend comes from the alias map
    recorded with the validation itself (the `sx_alias` line of its stored reproduction script) and names VARIABLES
    only: a shown name that continues after an alias (v0033) is that variable followed by one of its factor levels,
    and the level itself is not restated (a level may contain ':' or spaces, so a cut-off text would be wrong). When a
    recorded variable name itself has the alias form (e.g. DHS-style 'v012'), shown names are ambiguous: the recorded
    map is listed and nothing is resolved. A token matched by several recorded aliases is listed as not resolvable;
    nothing is guessed. [] for current records, for records without alias tokens and for damaged records (display
    only, never an error). The stored record is never modified."""
    try:
        return _historical_label_notes(v)
    except Exception:   # noqa: BLE001 - display only (FAUD-04): a damaged record is shown unchanged, without a note
        return []


def _historical_label_notes(v: dict[str, Any]) -> list[str]:
    if _int0(v.get("schema")) >= RECORD_SCHEMA:
        return []
    try:
        shown = [str(c) for _, _, rows, _ in tables(v) for r in rows for c in r if isinstance(c, str)]
    except Exception:   # a damaged historical record is still shown unchanged; it gets no legend
        return []
    tokens = sorted({m.group(0) for s in shown for m in _ALIAS_TOKEN.finditer(s)})
    if not tokens:
        return []
    head = ("Labels note (v1.4.0, F140-OD-02): this validation was recorded by StatExplore 1.4.0-beta.3 or earlier; "
            "some coefficient labels in its tables are shown as recorded, with internal variable aliases ("
            + ", ".join(tokens[:8]) + (", ..." if len(tokens) > 8 else "") + ").")
    script = v.get("reproduce_script")
    names = recorded_alias_map(script) if isinstance(script, str) else None
    tail = " The stored record is kept unchanged; a new validation run shows variable names."
    if not names:
        return [head + " No alias map was recorded with this validation, so the aliases cannot be resolved." + tail]
    full = "; ".join(f"{a} = {n}" for a, n in sorted(names.items()))
    if any(_ALIAS_TOKEN.fullmatch(str(n)) for n in names.values()):
        return [head + " Some variable names have the same form as internal aliases, so these labels are ambiguous "
                "and are not resolved here. Alias map recorded with this validation: " + full + "." + tail]
    used, unresolved, levels = {}, [], []
    for tok in tokens:
        hits = [a for a in names if tok.startswith(a)]
        if len(hits) != 1:
            unresolved.append(tok)
            continue
        used[hits[0]] = names[hits[0]]
        if tok != hits[0]:
            levels.append(tok)
    legend = "; ".join(f"{a} = {n}" for a, n in sorted(used.items())) or "none"
    return [head + " Alias legend (from the alias map recorded with this validation): " + legend + "."
            + (" A shown name that continues after an alias (" + ", ".join(levels) + ") is that variable followed by "
               "one of its factor levels." if levels else "")
            + (" Not resolvable from the recorded map: " + ", ".join(unresolved) + "." if unresolved else "")
            + tail]


def beta3_relabel(name: str, names: dict[str, str]) -> str:
    """The exact display relabelling the Validation tab applied to a draw / stability `coefficient` through beta.3
    (validation_panel._done: the first alias, longest first, that prefixes the text is replaced by its display name).
    Used only to RECOGNISE that relabelling in historical records - never to produce an identity."""
    for a, n in sorted(names.items(), key=lambda x: -len(x[0])):
        if name.startswith(a):
            return n + name[len(a):]
    return name


def legacy_coefficient_identity(v: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Fail-closed wrapper (v1.4.0 audit P4-5): a damaged historical record (missing key, non-integer draw / index)
    is refused like any altered record (EvidenceError, nothing written), never a raw KeyError / ValueError."""
    try:
        return _legacy_coefficient_identity(v)
    except (KeyError, ValueError, TypeError) as e:
        raise EvidenceError(f"historical validation record is damaged ({type(e).__name__}: {e}); export refused, "
                            "nothing written") from e


def _legacy_coefficient_identity(v: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """B3-MAN-04: (export copy, description) of a historical record (evidence schema <= 2, v1.3.6 to beta.3).

    Through beta.3 the Validation tab rewrote each stored draw's and stability row's `coefficient` - by schema the
    canonical design name the stored reproduction script replays - into a display string, so those exports failed
    "bootstrap draws: coefficient" although the replay reproduced the identical fit. The canonical identity is
    recoverable EXACTLY from the record itself: a fitted draw's coefficient is by construction the canonical name of its
    last coefficient record (same estimate), and a stability row's coefficient is the recorded label of the first
    fitted draw that selected the candidate. A row is restored only when its stored text is exactly the Validation tab's
    relabelling (beta3_relabel) of that value under the alias map recorded in the stored script; a row already equal is
    kept. Any other difference - a missing map, another text, a changed estimate - is an altered record: the export is
    refused (EvidenceError, nothing written). The stored record is never modified; the export keeps the record's own
    evidence schema and script."""
    names = recorded_alias_map(v.get("reproduce_script") or "")
    last: dict[int, dict[str, Any]] = {}
    for c in v.get("coefs") or []:
        last[int(c["b"])] = c
    problems: list[str] = []
    boot, n_boot = [], 0
    first: dict[int, dict[str, Any]] = {}
    for r in v.get("bootstrap") or []:
        b = int(r["b"])
        fitted = r.get("status") == "fitted"
        if fitted and not _missing(r.get("selected_index")):
            first.setdefault(int(r["selected_index"]), r)
        want = last[b]["coefficient"] if fitted and b in last else ""
        got = r.get("coefficient") or ""
        if got == want:
            boot.append(r)
        elif names is not None and want and beta3_relabel(want, names) == got and \
                r.get("estimate") == last[b].get("estimate"):
            boot.append(dict(r, coefficient=want))
            n_boot += 1
        else:
            problems.append(f"draw {b}: recorded coefficient {got!r} is neither the canonical name {want!r} of its last "
                            "coefficient record nor its recorded display relabelling")
    stab, n_stab = [], 0
    for s_ in v.get("stability") or []:
        ix = int(s_["candidate_index"])
        want = str(first[ix].get("coefficient_label") or "") if ix in first else ""
        got = s_.get("coefficient") or ""
        if got == want:
            stab.append(s_)
        elif names is not None and beta3_relabel(want, names) == got:
            stab.append(dict(s_, coefficient=want))
            n_stab += 1
        else:
            problems.append(f"stability candidate {ix}: recorded coefficient {got!r} is neither {want!r} nor its "
                            "recorded display relabelling")
    if problems:
        raise EvidenceError("This historical validation record's bootstrap coefficient identities cannot be verified ("
                            + "; ".join(problems[:5]) + "). The record was altered or damaged, so its evidence cannot "
                            "be exported; nothing was written (the stored record is not changed).")
    info = {"layout": f"historical (evidence schema {evidence_schema_of(v)}): `coefficient` = canonical design name, "
                      "`coefficient_label` = label of that time",
            "restored_draws": n_boot, "restored_stability_rows": n_stab,
            "rule": ("B3-MAN-04: rows the Validation tab had relabelled (through beta.3) are written with the canonical "
                     "identity recovered exactly from the record's own coefficient records and verified against the "
                     "alias map recorded in its reproduction script; the stored record is unchanged")
            if n_boot or n_stab else "B3-MAN-04: no relabelled row (the record already carries canonical identities)"}
    if not (n_boot or n_stab):
        return v, info
    return dict(v, bootstrap=boot, stability=stab), info


def bundle_data(v: dict[str, Any], ds: Dataset | None, run: Any = None) -> tuple[Dataset | None, str]:
    """AUD134-07: the data view a runnable reproduction bundle may carry, or (None, why not). The historical analysis is
    authoritative: the view must reproduce the validated search's data signature. With `run`, `ds` is the project
    dataset: the current view when the project is unchanged, else the search's original view rebuilt from its snapshot
    (only possible on byte-identical source data). Without `run`, `ds` is taken as the view (v1.3.4 callers) and must
    still match. Current data are never substituted for historical data."""
    from .engine import data_signature
    from .space import view

    if ds is None:
        return None, "no data were given"
    want = v.get("search_signature") or (run.signature if run is not None else "")
    if not want:
        return None, "the validation record has no data signature of its search, so the analysed data cannot be verified"
    try:
        if run is not None:
            from .history import context

            ctx = context(ds, run)
            if ctx.current:
                cand = view(ds, run.settings)
            elif ctx.original is not None:
                cand = view(ctx.original, run.settings)
            else:
                return None, "the project's data are not the data this validation analysed (" + "; ".join(
                    ctx.differences) + ")"
        else:
            cand = ds
        if data_signature(cand) != want:
            return None, ("the data view at hand does not reproduce the validated search's data signature (different "
                          "rows, values, filters or coding)")
    except Exception as e:  # noqa: BLE001 - a variable of the search no longer exists, ...
        return None, f"the analysed data view could not be rebuilt ({e})"
    return cand, ""


def expected_files(v: dict[str, Any]) -> list[dict[str, Any]]:
    """AUD134-11: the evidence files this validation must export, with their row counts (embedded in the reproduction
    script, so removing or truncating a file cannot hide a check). Mode-specific files are required only when the mode
    ran and produced rows."""
    modes = set((v.get("config") or {}).get("modes") or [])
    # BETA1-AUD-05: a record that DECLARES its coefficient estimands unavailable (record schema 3) has no coefficient /
    # estimand files at all (not header-only tables that promise per-coefficient rows); older records keep the file
    # list their stored reproduction scripts declare
    blk = v.get("coefficient_estimands")
    unavailable = isinstance(blk, dict) and blk.get("status") == "unavailable"
    out = []
    for key, name in EVIDENCE_FILES:
        n = len(v.get(key) or [])
        # AUD135-01: applicability follows the declared modes only (never the exported rows): an applicable file is
        # always written (header-only when it has no rows) and always required
        applicable = (key in ("manifest", "folds", "predictions", "performance", "realized") and bool(modes & {"holdout", "cv"})
                      or key in ("draws", "bootstrap", "stability", "coefs", "estimands") and "bootstrap" in modes
                      and not (unavailable and key in ("coefs", "estimands"))
                      or key == "trace")
        out.append({"file": name, "required": bool(applicable), "rows": n, "applicable": bool(applicable)})
    if evidence_schema_of(v) >= 2 and "bootstrap" in modes:
        out.append({"file": ESTIMAND_STATUS_FILE, "required": True, "rows": 1, "applicable": True})
    if v.get("metric_kind") in CATEGORICAL_KINDS:      # alpha.7: only for class-probability validations
        for key, name in CATEGORICAL_FILES:
            applicable = bool(modes & {"holdout", "cv"})
            out.append({"file": name, "required": applicable, "rows": len(v.get(key) or []), "applicable": applicable})
    out.append({"file": "execution_ledger.csv", "required": True,
                "rows": len((v.get("execution") or {}).get("parts") or []), "applicable": True})
    return out


EVIDENCE_FILES = (("manifest", "split_manifest.csv"), ("draws", "bootstrap_draws.csv"),
                  ("predictions", "predictions.csv"), ("folds", "folds.csv"), ("performance", "performance.csv"),
                  ("stability", "stability.csv"), ("bootstrap", "bootstrap_results.csv"),
                  ("estimands", "bootstrap_estimands.csv"), ("coefs", "bootstrap_coefficients.csv"),
                  ("trace", "candidate_trace.csv"), ("realized", "realized_sizes.csv"))
CATEGORICAL_FILES = (("class_probs", "class_probabilities.csv"), ("class_performance", "class_performance.csv"))
ESTIMAND_STATUS_FILE = "bootstrap_estimand_status.csv"     # evidence schema 2 (BETA1-AUD-05)

# ---- typed evidence (AUD135-01) ----------------------------------------------------------------------------------------
# Every evidence CSV is written from this declared schema (fixed columns, header even when empty) and the generated R
# verifier embeds the same schema: it never infers types or applicability from the file under test.
# Types: int (exact integer), num (finite double; round-trip text), text (exact UTF-8; missing = ""), bool (TRUE/FALSE).
# Flags: na = may be missing ("" in the file); inf = signed infinity allowed (Inf / -Inf, the sign must match);
#        need=<status> = must be present when the REPRODUCED row has that status; tol=<class> numeric tolerance class
#        (tol: abs 1e-6 + rel 1e-6; fit: same, rel 1e-5 for optimizer-sensitive mixed models; tight: abs 1e-12 + rel
#        1e-12 for exactly computed fractions / percentiles of exported values).
EVIDENCE_SCHEMA_VERSION = 3   # 2 = beta.2 (BETA1-AUD-05): bootstrap coef_status (n_coef may be missing = not recorded),
# stability estimate_status and bootstrap_estimand_status.csv; 3 = v1.4.0 (B3-MAN-04): `coefficient` is the CANONICAL
# design name in every table (stability included) and the display label is the separate `coefficient_label` (appended to
# bootstrap_coefficients.csv and stability.csv). Schema 1 (v1.3.6 - beta.1) / 2 (beta.2 / beta.3) records are exported
# with the columns their stored reproduction scripts declare (evidence_columns(..., schema=1 / 2))
_I, _N, _T, _B = "int", "num", "text", "bool"
_PERF_G = [("RMSE", _N, "na"), ("MAE", _N, "na"), ("R2_out_of_sample", _N, "na")]
_PERF_B = [("log_loss", _N, "na"), ("Brier", _N, "na"), ("AUC", _N, "na")]
_PERF_KIND = {"gaussian": _PERF_G, "binary": _PERF_B, "count": _PERF_G + [("mean_poisson_deviance", _N, "na")],
              "gamma": _PERF_G + [("mean_gamma_deviance", _N, "na")],
              "ordinal": [("log_loss", _N, "na"), ("Brier_multiclass", _N, "na"),
                          ("ranked_probability_score", _N, "na"), ("accuracy", _N, "na")],
              "multinomial": [("log_loss", _N, "na"), ("Brier_multiclass", _N, "na"), ("accuracy", _N, "na")]}
EVIDENCE: dict[str, dict[str, Any]] = {
    "manifest": {"keys": ["split", "row_id"], "cols": [
        ("split", _T, ""), ("mode", _T, ""), ("repeat", _I, ""), ("row_id", _I, ""), ("participant", _T, ""),
        ("cluster", _T, ""), ("fold", _I, "")]},
    "draws": {"keys": ["b", "position"], "cols": [
        ("b", _I, ""), ("position", _I, ""), ("row_id", _I, ""), ("draw_participant", _T, ""), ("draw_cluster", _T, ""),
        ("original_participant", _T, ""), ("original_cluster", _T, "")]},
    "predictions": {"keys": ["split", "fold", "row_id"], "cols": [
        ("split", _T, ""), ("fold", _I, ""), ("row_id", _I, ""), ("observed", _N, "tol=tol"),
        ("predicted", _N, "tol=tol"), ("participant", _T, ""), ("cluster", _T, "")]},
    "folds": {"keys": ["split", "fold"], "status_ok": "scored", "cols": [
        ("split", _T, ""), ("fold", _I, ""), ("status", _T, ""), ("reason", _T, ""), ("selected", _T, ""),
        ("selected_index", _I, "na need=scored"), ("selected_key", _T, ""),
        ("train_score", _N, "na inf tol=fit"), ("visited", _I, "na"), ("scored", _I, "na"),
        ("n_sig_train", _I, "na"), ("n_train", _I, ""), ("n_test", _I, ""), ("train_mean", _N, "na need=scored tol=tol"),
        ("train_groups", _I, "na"), ("test_groups", _I, "na"), ("train_clusters", _I, "na"),
        ("test_clusters", _I, "na"), ("excluded_incomplete", _I, "na"), ("excluded_unseen_levels", _I, "na"),
        ("excluded_unpredicted", _I, "na"), ("test_events", _I, "na"), ("diagnostics", _T, ""), ("mode", _T, ""),
        ("repeat", _I, "")]},
    "performance": {"keys": ["split", "fold", "weighting"], "cols": [
        ("split", _T, ""), ("fold", _I, ""), ("weighting", _T, ""), ("n", _I, "")]},     # + metric columns by family
    "bootstrap": {"keys": ["b"], "status_ok": "fitted", "cols": [
        ("b", _I, ""), ("status", _T, ""), ("reason", _T, ""), ("selected", _T, ""),
        ("selected_index", _I, "na need=fitted"), ("selected_key", _T, ""),
        ("train_score", _N, "na inf tol=fit"), ("visited", _I, "na"), ("scored", _I, "na"),
        ("n_sig_train", _I, "na"), ("coefficient", _T, ""), ("estimate", _N, "na tol=fit"), ("n_coef", _I, ""),
        ("diagnostics", _T, ""), ("flags", _T, ""), ("n", _I, "na need=fitted"), ("groups", _I, "na need=fitted"),
        ("coefficient_label", _T, "")]},
    "coefs": {"keys": ["b", "selected_index", "coefficient"], "cols": [
        ("b", _I, ""), ("selected_index", _I, ""), ("selected_key", _T, ""), ("term", _T, ""), ("coefficient", _T, ""),
        ("estimate", _N, "tol=fit")]},
    "stability": {"keys": ["candidate_index"], "cols": [
        ("candidate_index", _I, ""), ("candidate_key", _T, ""), ("candidate", _T, ""), ("selected", _I, ""),
        ("attempted", _I, ""), ("successful", _I, ""), ("freq_of_attempted", _N, "na tol=tight"),
        ("freq_of_successful", _N, "na tol=tight"), ("flagged_fits", _I, ""), ("coefficient", _T, ""),
        ("positive_sign", _N, "na tol=tight"), ("estimate_p2.5", _N, "na tol=fit"), ("estimate_median", _N, "na tol=fit"),
        ("estimate_p97.5", _N, "na tol=fit")]},
    "estimands": {"keys": ["candidate_index", "coefficient"], "cols": [
        ("candidate_index", _I, ""), ("candidate", _T, ""), ("term", _T, ""), ("coefficient", _T, ""),
        ("coefficient_label", _T, ""), ("draws_selected", _I, ""), ("draws_with_estimate", _I, ""),
        ("positive_sign", _N, "na tol=tight"), ("estimate_p2.5", _N, "na tol=fit"), ("estimate_median", _N, "na tol=fit"),
        ("estimate_p97.5", _N, "na tol=fit")]},
    "trace": {"keys": ["part", "candidate_index"], "cols": [
        ("part", _T, ""), ("candidate_index", _I, ""), ("status", _T, ""), ("reason", _T, ""),
        ("loglik", _N, "na tol=fit"), ("statistic", _N, "na inf tol=fit"), ("df", _N, "na tol=fit"),
        ("log_p", _N, "na inf tol=fit"), ("reference_loglik", _N, "na tol=fit"), ("aic", _N, "na tol=fit"),
        ("score", _N, "na inf tol=fit"), ("flags", _T, ""), ("reference_flags", _T, ""), ("rows_sig", _T, "")]},
    "realized": {"keys": ["split", "fold"], "cols": [
        ("split", _T, ""), ("mode", _T, ""), ("fold", _I, ""), ("requested_fraction", _N, "tol=tight"),
        ("test_units", _I, ""), ("units", _I, ""), ("realized_unit_fraction", _N, "na tol=tight"), ("test_rows", _I, ""),
        ("rows", _I, ""), ("realized_row_fraction", _N, "na tol=tight"), ("rule", _T, "")]},
    # alpha.7 (owner decision 1): ordinal / multinomial only (CATEGORICAL_FILES)
    "class_probs": {"keys": ["split", "fold", "row_id", "class_index"], "cols": [
        ("split", _T, ""), ("fold", _I, ""), ("row_id", _I, ""), ("class_index", _I, ""), ("class", _T, ""),
        ("probability", _N, "tol=tol")]},
    "class_performance": {"keys": ["split", "fold", "weighting", "class_index"], "cols": [
        ("split", _T, ""), ("fold", _I, ""), ("weighting", _T, ""), ("class_index", _I, ""), ("class", _T, ""),
        ("n", _I, ""), ("n_observed", _I, ""), ("n_predicted", _I, ""), ("recall", _N, "na tol=tol"),
        ("precision", _N, "na tol=tol"), ("mean_probability", _N, "na tol=tol")]},
    "ledger": {"keys": ["part"], "cols": [
        ("part", _T, ""), ("mode", _T, ""), ("split", _T, ""), ("fold", _I, "na"), ("b", _I, "na"), ("chunk", _I, ""),
        ("status", _T, ""), ("committed", _B, "")]},
    # evidence schema 2 (BETA1-AUD-05): one row, recomputed by the reproduction from the replayed draws
    "estimand_status": {"keys": ["estimand"], "since": 2, "cols": [
        ("estimand", _T, ""), ("status", _T, ""), ("capability", _T, ""), ("fitted_draws", _I, ""),
        ("draws_with_coefficients", _I, ""), ("coefficient_records", _I, "")]},
}
# evidence schema 2 changes of schema-1 tables: appended columns, and n_coef may be missing (an unavailable estimand
# records no coefficient count - never a zero)
_EVIDENCE_V2_APPEND = {"bootstrap": [("coef_status", _T, "")], "stability": [("estimate_status", _T, "")]}
_EVIDENCE_V2_FLAGS = {("bootstrap", "n_coef"): "na"}
# evidence schema 3 (B3-MAN-04): appended display-label columns (the canonical `coefficient` column is unchanged)
_EVIDENCE_V3_APPEND = {"coefs": [("coefficient_label", _T, "")], "stability": [("coefficient_label", _T, "")]}


def evidence_schema_of(v: dict[str, Any]) -> int:
    """The typed-evidence schema a record was produced under (absent = 1: v1.3.6 to beta.1)."""
    return _int0(v.get("evidence_schema")) or 1


def evidence_columns(key: str, recs: list[dict[str, Any]] | None = None, binary: bool | None = None,
                     kind: str | None = None, schema: int = EVIDENCE_SCHEMA_VERSION) -> list[tuple]:
    if schema not in (1, 2, 3):
        raise EvidenceError(f"unknown evidence schema {schema!r}")
    if schema < int(EVIDENCE[key].get("since", 1)):
        raise EvidenceError(f"{key}: not part of evidence schema {schema}")
    cols = list(EVIDENCE[key]["cols"])
    if schema >= 2:
        cols = [(n, t, _EVIDENCE_V2_FLAGS.get((key, n), f)) for n, t, f in cols] + _EVIDENCE_V2_APPEND.get(key, [])
    if schema >= 3:
        cols = cols + _EVIDENCE_V3_APPEND.get(key, [])
    if key == "performance":
        if kind is None and any("accuracy" in r for r in (recs or [])):          # alpha.7 class-probability kinds
            kind = "ordinal" if any("ranked_probability_score" in r for r in (recs or [])) else "multinomial"
        if kind is None:
            if binary is None:
                binary = any("log_loss" in r for r in (recs or []))
            kind = "binary" if binary else next((k for k, c in (("count", "mean_poisson_deviance"),
                                                               ("gamma", "mean_gamma_deviance"))
                                                 if any(c in r for r in (recs or []))), "gaussian")
        cols += _PERF_KIND[kind]
    return cols


class EvidenceError(ValidationError):
    pass


def _cell(v: Any, typ: str, flags: str, where: str) -> str:
    missing = v is None or v is pd.NA or (isinstance(v, float) and math.isnan(v)) or \
        (isinstance(v, (np.floating,)) and np.isnan(v))
    if typ == _T:
        if missing:
            return ""
        if isinstance(v, str):
            return v
        raise EvidenceError(f"{where}: text expected, got {type(v).__name__}")
    if missing:
        if "na" in flags.split():
            return ""
        raise EvidenceError(f"{where}: a value is required")
    if typ == _B:
        if isinstance(v, (bool, np.bool_)):
            return "TRUE" if v else "FALSE"
        raise EvidenceError(f"{where}: TRUE / FALSE expected")
    if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.integer, np.floating)):
        raise EvidenceError(f"{where}: a number expected, got {type(v).__name__}")
    if typ == _I:
        f = float(v)
        if not math.isfinite(f) or f != int(f) or abs(f) > 2 ** 53:
            raise EvidenceError(f"{where}: an exact integer expected, got {v!r}")
        return str(int(f))
    f = float(v)
    if math.isinf(f):
        if "inf" in flags.split():
            return "Inf" if f > 0 else "-Inf"
        raise EvidenceError(f"{where}: infinite value not allowed")
    return repr(f)


def _legacy_coef_status(r: dict[str, Any]) -> str:
    """coef_status of a bootstrap row from a producer that predates it (supported estimands only)."""
    if r.get("status") != "fitted":
        return "not_fitted"
    try:
        return "estimated" if float(r.get("n_coef")) > 0 else "none"
    except (TypeError, ValueError):
        return "none"


def evidence_csv(key: str, recs: list[dict[str, Any]], binary: bool | None = None, kind: str | None = None,
                 schema: int = EVIDENCE_SCHEMA_VERSION) -> str:
    """Typed, canonical CSV of an evidence table (header even when empty; unknown columns are refused)."""
    cols = evidence_columns(key, recs, binary, kind if kind in CATEGORICAL_KINDS else None, schema=schema)
    if key == "bootstrap" and schema >= 2 and any("coef_status" not in r for r in recs):
        # rows built without the per-draw status (e.g. acceptance-kit summaries): derived for SUPPORTED estimands only;
        # the reproduction derives it by the same rule only when the app declares the estimand supported
        recs = [r if "coef_status" in r else dict(r, coef_status=_legacy_coef_status(r)) for r in recs]
    if key in ("coefs", "stability") and schema >= 3 and any("coefficient_label" not in r for r in recs):
        # B3-MAN-04: rows built without a display label (acceptance-kit summaries; never an application record - a
        # schema-4 record without labels is refused before export): the label is the canonical name itself, the same
        # rule the reproduction applies to a replayed setup that records no display names
        recs = [r if "coefficient_label" in r else dict(r, coefficient_label=r.get("coefficient") or "") for r in recs]
    names = [c[0] for c in cols]
    extra = sorted({k for r in recs for k in r} - set(names))
    if extra:
        raise EvidenceError(f"{key}: undeclared evidence column(s) {extra}")
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator="\n")
    wr.writerow(names)
    for i, r in enumerate(recs):
        wr.writerow([_cell(r.get(n), t, f, f"{key} row {i + 1} column {n}") for n, t, f in cols])
    return buf.getvalue()


def _evidence_applicable(v: dict[str, Any], key: str) -> bool:
    name = dict(EVIDENCE_FILES + CATEGORICAL_FILES)[key]
    return next((e["applicable"] for e in expected_files(v) if e["file"] == name), False)


ID_FIELDS = {"manifest": (("participant", "participant"), ("cluster", "cluster")),
             "draws": (("original_participant", "participant"), ("original_cluster", "cluster")),
             "predictions": (("participant", "participant"), ("cluster", "cluster"))}


def pseudonyms(units: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """Stable pseudonyms of the recorded unit keys: P<n> / C<n> by sorted recorded key (deterministic per record).
    Row-position units (no participant variable: the key IS the row id) are not identifiers and stay as they are."""
    out: dict[str, dict[str, str]] = {"participant": {}, "cluster": {}}
    for field, pre in (("participant", "P"), ("cluster", "C")):
        keys = sorted({u[field] for u in units if u[field] and u[field] != str(u["row_id"])})
        out[field] = {k: f"{pre}{i}" for i, k in enumerate(keys, start=1)}
    return out


def pseudonymize_record(v: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """A copy of the record whose identifier fields (manifest, draws, predictions and the unit map) carry pseudonyms;
    every value maps through the row's recorded unit, so the record stays internally consistent. Returns (copy,
    number of distinct identifiers replaced)."""
    units = v.get("units") or []
    pm = pseudonyms(units)
    by_row = {int(u["row_id"]): u for u in units}

    def pseud(row_id: Any, field: str, value: Any) -> Any:
        u = by_row.get(int(row_id)) if row_id is not None else None
        if u is None or not value:
            return value
        return pm[field].get(u[field], value)
    out = dict(v)
    for key, fields in ID_FIELDS.items():
        out[key] = [dict(r, **{col: pseud(r.get("row_id"), f, r.get(col)) for col, f in fields}) for r in v.get(key) or []]
    out["units"] = [{"row_id": u["row_id"], "participant": pm["participant"].get(u["participant"], u["participant"]),
                     "cluster": pm["cluster"].get(u["cluster"], u["cluster"])} for u in units]
    script = v.get("reproduce_script") or ""
    if UNIT_MAP_BEGIN in script and UNIT_MAP_END in script:
        i, j = script.index(UNIT_MAP_BEGIN), script.index(UNIT_MAP_END) + len(UNIT_MAP_END)
        out["reproduce_script"] = script[:i] + _r_unit_map(out["units"], "pseudonymized") + script[j:]
    else:
        out["reproduce_script"] = ""        # a script without a delimited map cannot be pseudonymized: not exported
    return out, len(pm["participant"]) + len(pm["cluster"])


def export(v: dict[str, Any], folder: str, ds: Dataset | None = None, include_data: bool = False,
           run: Any = None) -> list[str]:
    """Write the validation evidence into a NEW folder inside `folder` (AUD135-03: never into a reused folder; the
    returned paths name the actual location): config/summary JSON, fold manifest, bootstrap draw map, execution ledger,
    predictions, folds, performance, stability, coefficient and trace CSVs (typed, header-only when empty), the exact
    R code of every committed chunk, and - only when the analysed data can be verified (`bundle_data`) - the runnable
    portable reproduction (the data file only with `include_data` consent; otherwise code-only). Without verified
    data the export is results and metadata only, labelled so (AUD134-07), and carries no reproduction script."""
    import json

    from ..export.bundle import export_transaction

    rs = _int0(v.get("schema"))
    if rs >= COEF_DECL_SCHEMA and v.get("evidence_schema") != EVIDENCE_OF_RECORD.get(rs):
        # BETA2-AUD-08 (c): fail closed BEFORE anything is written, with the reason (not a later column mismatch)
        raise EvidenceError(f"This validation record (schema {v.get('schema')}) does not declare the typed-evidence "
                            f"schema its files are written in (evidence_schema = {v.get('evidence_schema')!r}; records "
                            f"of schema {rs} declare {EVIDENCE_OF_RECORD.get(rs, 'none known')}). The record was altered or "
                            "damaged, so its evidence cannot be exported; nothing was written. Run the validation again "
                            "to export fresh evidence (the stored record is not changed).")
    if rs >= RECORD_SCHEMA and "bootstrap" in set((v.get("config") or {}).get("modes") or []):
        bad = coefficient_layout_problems(v, rs) + coefficient_identity_problems(v.get("bootstrap") or [],
                                                                                 v.get("coefs") or [])
        if bad:     # B3-MAN-04: an altered / ambiguous coefficient identity is never exported as evidence
            raise EvidenceError("This validation record's bootstrap coefficient identities are inconsistent ("
                                + "; ".join(bad[:5]) + "). The record was altered or damaged, so its evidence cannot "
                                "be exported; nothing was written. Run the validation again to export fresh evidence "
                                "(the stored record is not changed).")
    # Identifiers (v1.4.0-alpha.1, AUD136-02 privacy): with data consent the evidence carries the RECORDED participant /
    # cluster keys (exact identity is verified against the analysed data); without consent every identifier field and
    # the script's unit map carry stable pseudonyms instead - no original label leaves without consent.
    namespace = "recorded"
    n_pseud = 0
    if not include_data and v.get("units"):
        v, n_pseud = pseudonymize_record(v)
        namespace = "pseudonymized" if n_pseud else "recorded"
    data_view, why_not = bundle_data(v, ds, run) if ds is not None else (None, "no data view was given to the export")
    from ..core.identity import IDENTITY_SCHEMA

    if v.get("execution") and v.get("reproduce_script") and int(v.get("identity_schema") or 0) < IDENTITY_SCHEMA:
        data_view, why_not = None, ("this validation was recorded by StatExplore 1.3.6 (identity schema 3): its stored "
                                    "reproduction script verifies participant / cluster grouping but not the exact "
                                    "recorded identifiers (AUD136-02), so it is not exported as a runnable "
                                    "reproduction; rerun the validation for one") + (f"; also: {why_not}" if why_not else "")
    if not v.get("execution") and v.get("reproduce_script"):      # a v1.3.5-or-earlier record: results only
        data_view, why_not = None, ("this validation was recorded by StatExplore 1.3.5 or earlier: its reproduction "
                                    "script lacks the typed, complete verification of v1.3.6 (AUD135-01/02), so it is "
                                    "not exported as a runnable reproduction") + (f"; also: {why_not}" if why_not else "")
    # B3-MAN-04: a historical record (evidence schema <= 2) whose draw-summary coefficients were relabelled by the
    # Validation tab gets its canonical identities back in the exported files from its own coefficient records (exact,
    # verified); an unexplained difference refuses the export before anything is written. The record is not changed.
    legacy_id = None
    if v.get("execution") and evidence_schema_of(v) < 3 and "bootstrap" in set((v.get("config") or {}).get("modes") or []):
        v, legacy_id = legacy_coefficient_identity(v)
    with export_transaction(folder, f"validation_{v.get('validation_id') or 'export'}", include_data) as tx:
        files: list[str] = []

        def w(name: str, text: str, kind: str = "results") -> None:
            tx.write_text(name, text, kind)
            files.append(name)
        meta = {k: v.get(k) for k in ("grammar", "schema", "validation_id", "config", "status", "problems", "search_id",
                                      "search_identity", "search_grammar", "search_signature", "search_identity_schema",
                                      "search_content_id", "data_sha256", "pool",
                                      "pool_label", "pool_scope", "adaptive", "stop_rule", "target_label",
                                      "target_estimand", "pipeline_label", "rule_label", "candidates", "candidate_keys",
                                      "feasibility", "rng", "realized", "provenance", "fit_budget", "execution",
                                      "metric_kind", "failure_accounting")}
        if v.get("metric_kind") in CATEGORICAL_KINDS:
            meta["classes"] = v.get("classes")
        meta["identifiers"] = {"namespace": namespace, "pseudonymized_keys": n_pseud, "note": (
            "participant / cluster keys exactly as recorded at fit time (exported with data consent)"
            if namespace == "recorded" else "participant / cluster keys replaced by stable pseudonyms P<n> / C<n> (no "
            "data consent): the original labels are not in this export; the reproduction maps the identifiers of the "
            "data you supply to the same pseudonyms by row and verifies them exactly")}
        meta["evidence_files"] = expected_files(v)
        meta["coefficient_identity"] = legacy_id or (
            {"layout": "canonical design names in `coefficient`, display labels in `coefficient_label` (evidence "
                       "schema 3)", "names": v.get("coefficient_names") or {}}
            if evidence_schema_of(v) >= 3 else {"layout": "as recorded (no bootstrap draw summaries)"})
        ev_schema = evidence_schema_of(v)          # the record's own schema: its stored script declares those columns
        meta["evidence_schema"] = ev_schema
        # BETA1-AUD-05: the coefficient-estimand availability as read from the record (recorded / historical / invalid)
        av = estimand_availability(v)
        meta["coefficient_estimands"] = {**av, "notes": estimand_notes(v, av)}
        meta["reproduction"] = ({"runnable": True, "data": "verified against the search's data signature (identity "
                                 f"schema {IDENTITY_SCHEMA})", "data_included": bool(include_data),
                                 "bundle_kind": "runnable" if include_data else "code-only"}
                                if data_view is not None and v.get("reproduce_script") else
                                {"runnable": False, "reason": why_not or "no reproduction script was recorded",
                                 "bundle_kind": "results-only"})
        w("validation_manifest.json", json.dumps(meta, indent=1, default=str), "manifest")
        typed = bool(v.get("execution"))      # v1.3.6 records; older records are exported as recorded (results only)
        for key, name in EVIDENCE_FILES + (CATEGORICAL_FILES if v.get("metric_kind") in CATEGORICAL_KINDS else ()):
            if typed and _evidence_applicable(v, key):
                w(name, evidence_csv(key, v.get(key) or [], binary=bool(v.get("binary")), kind=v.get("metric_kind"),
                                     schema=ev_schema))
            elif not typed and v.get(key):
                w(name, _csv(v[key]))
        if typed:
            w("execution_ledger.csv", evidence_csv("ledger", (v.get("execution") or {}).get("parts") or [],
                                                   schema=ev_schema))
        if typed and any(e["file"] == ESTIMAND_STATUS_FILE for e in meta["evidence_files"]):
            w(ESTIMAND_STATUS_FILE, evidence_csv("estimand_status", estimand_status_records(v), schema=ev_schema))
        w("validation_expected.csv", _csv(meta["evidence_files"]), "metadata")
        w("validation_code.R", "# R code executed for each committed chunk (after the project's data-load script and "
          "the search setup).\n# Historical record; for a complete, runnable reproduction use validation_reproduce.R "
          "(written only when the analysed data are verified).\n" + "\n\n".join(v.get("scripts") or []), "metadata")
        if v.get("reproduce_script") and data_view is not None:
            # portable: verified data view (with consent), SHA-256 check, package check
            from ..export.exporters import portable_into

            # pseudonymize_ids=False: the validation evidence identifies units exactly (recorded keys with consent,
            # pseudonyms otherwise); rank-replacing numeric ids in the data file made replays fail (V140-D4)
            files += portable_into(tx, "", v["reproduce_script"], data_view, name="validation_reproduce",
                                   packages=None, readme="README_bundle.txt", pseudonymize_ids=False,
                                   extra={"validation_id": v.get("validation_id"), "search_id": v.get("search_id"),
                                          "search_identity": v.get("search_identity"),
                                          "search_signature": v.get("search_signature")})
        else:
            # AUD134-07 / AUD135-03: never a runnable bundle over data that are not the analysed data
            w("REPRODUCTION_UNAVAILABLE.txt", "No runnable reproduction bundle was written: " + (
                why_not or "no reproduction script was recorded") + ".\nThe results, manifests and the exact R code "
              "(validation_code.R) are historical records of the analysed data; reopen the project with the original "
              "data (same imported content, filters and coding) to export a runnable reproduction.\n", "metadata")
            tx.bundle_kind = "results-only"
        w("README.txt", summary_text(v) + "".join("\n\n" + n for n in meta["coefficient_estimands"]["notes"])
          + "".join("\n\n" + n for n in historical_label_notes(v))      # F140-OD-02
          + "\n\nFiles: validation_reproduce.R (complete reproduction with self-checks, "
          "only with verified data), execution_ledger.csv (planned / committed / not run parts), candidate_trace.csv "
          "(every candidate in every training part / draw), "
          + ("bootstrap_estimands.csv, " if any(e["file"] == "bootstrap_estimands.csv" and e["applicable"]
                                                for e in meta["evidence_files"]) else "")
          + (f"{ESTIMAND_STATUS_FILE} (availability of the bootstrap coefficient estimands), "
             if any(e["file"] == ESTIMAND_STATUS_FILE for e in meta["evidence_files"]) else "")
          + "realized_sizes.csv, "
          "split_manifest.csv (the PLANNED fold of every analysed row per split; fold 0 = training only), "
          "bootstrap_draws.csv (planned draws: draw IDs and original IDs), predictions.csv (held-out rows), folds.csv, "
          "performance.csv, stability.csv, validation_code.R, bundle_inventory.json.\n", "readme")
    return [str(p) for p in tx.published(files)]


R_REPRO_CHECKS = r"""
# ---- verification against the app's exported evidence (AUD134-11; typed and complete since v1.3.6, AUD135-01/02/04) ----
# Every check is listed in validation_check_results.csv (PASS / FAIL / NOT APPLICABLE); the script exits with status 1
# when any check fails. A check is NOT APPLICABLE only when the embedded declaration says so - an indeterminate or
# malformed comparison is a FAIL. Every evidence file is read as TEXT (no type guessing: "001" stays "001", the literal
# "NA" is text, "" is the declared missing value) and parsed by the declared field type embedded below (never inferred
# from the file under test). Numbers: finite / +Inf / -Inf / missing / malformed are distinct; signed infinities match
# only the same sign; malformed text never matches anything. Keys are length-prefixed UTF-8 (no delimiter collisions)
# and must be unique on both sides; missing / extra / duplicate rows fail.
# Values are recomputed from the reproduced fits - predictions, folds, draws, coefficients and trace by replaying the
# committed chunks; performance, stability (selection frequencies over the DECLARED candidate pool, sign stability,
# type-7 percentiles), estimands and realized sizes by independent R code from those reproduced values. The planned
# split / draw manifests and the execution ledger are metadata: verified against the plan embedded in this script.
# Tolerances: predictions / observed / metrics abs 1e-6 + rel 1e-6; log p, statistics, log-likelihoods, AIC and
# coefficient estimates abs 1e-6 + rel 1e-6 (optimizer-sensitive mixed-model fits: rel 1e-5); fractions abs 1e-12 +
# rel 1e-12; counts, statuses, indices, keys and text exact.
sx_chk <- data.frame(check = character(), status = character(), detail = character(), stringsAsFactors = FALSE)
# row ids as exact decimal text: as.character() of a DOUBLE writes 1e+05 for 100000 (v1.4.0-alpha.1 review)
sx_rid <- function(x) { x <- suppressWarnings(as.numeric(as.character(x))); ifelse(is.na(x), NA_character_, sprintf("%.0f", x)) }
sx_add_chk <- function(check, ok, detail = "", applicable = TRUE) {
  st <- if (identical(applicable, FALSE)) "NOT APPLICABLE" else if (length(ok) == 1L && isTRUE(ok)) "PASS" else "FAIL"
  sx_chk[nrow(sx_chk) + 1L, ] <<- list(check, st, as.character(detail)[1])
  invisible(st == "PASS")
}
sx_read <- function(f) if (file.exists(f)) utils::read.csv(f, colClasses = "character", na.strings = character(0),
  check.names = FALSE, encoding = "UTF-8", strip.white = FALSE, stringsAsFactors = FALSE) else NULL
sx_num_re <- "^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]+)?$"
# state of each value: "num" (finite), "inf", "-inf", "na" (declared missing) or "bad" (malformed / NaN)
sx_parse_num <- function(x) {
  n <- length(x)
  if (is.numeric(x) || is.logical(x)) {
    x <- as.numeric(x)
    st <- ifelse(is.nan(x), "bad", ifelse(is.na(x), "na", ifelse(is.infinite(x), ifelse(x > 0, "inf", "-inf"), "num")))
    return(list(value = x, state = st))
  }
  x <- as.character(x); st <- rep("bad", n); val <- rep(NA_real_, n)
  st[is.na(x) | x == ""] <- "na"
  pinf <- !is.na(x) & x %in% c("Inf", "+Inf"); ninf <- !is.na(x) & x == "-Inf"
  st[pinf] <- "inf"; val[pinf] <- Inf; st[ninf] <- "-inf"; val[ninf] <- -Inf
  fin <- which(!is.na(x) & grepl(sx_num_re, x))
  if (length(fin)) {
    v <- suppressWarnings(as.numeric(x[fin])); nz <- grepl("[1-9]", sub("[eE].*$", "", x[fin]))
    good <- is.finite(v) & !(v == 0 & nz)            # decimal overflow / silent underflow to 0 are malformed
    st[fin[good]] <- "num"; val[fin[good]] <- v[good]
  }
  list(value = val, state = st)
}
# typed numeric equality: total (never NA); missing equals missing only if `missing`, infinities only same-sign if `inf`
sx_num_ok <- function(a, b, abs_tol, rel_tol, missing = TRUE, inf = TRUE) {
  p <- sx_parse_num(a); q <- sx_parse_num(b)
  if (length(p$state) != length(q$state)) return(FALSE)
  ok <- rep(FALSE, length(p$state))
  ok[p$state == "na" & q$state == "na"] <- isTRUE(missing)
  i <- p$state %in% c("inf", "-inf") & q$state %in% c("inf", "-inf")
  ok[i] <- isTRUE(inf) & p$state[i] == q$state[i]
  f <- p$state == "num" & q$state == "num"
  x <- p$value[f]; y <- q$value[f]; sc <- pmax(abs(x), abs(y), 1)
  ok[f] <- abs(x / sc - y / sc) <= abs_tol / sc + rel_tol * pmax(abs(x), abs(y)) / sc
  ok
}
sx_parse_int <- function(x) {
  if (is.numeric(x) || is.logical(x)) {
    x <- as.numeric(x)
    st <- ifelse(is.na(x) & !is.nan(x), "na", ifelse(!is.na(x) & is.finite(x) & x == round(x) & abs(x) <= 2^53, "int", "bad"))
    v <- rep(NA_character_, length(x)); v[st == "int"] <- sprintf("%.0f", x[st == "int"] + 0)
    return(list(value = v, state = st))
  }
  x <- as.character(x)
  st <- ifelse(is.na(x) | x == "", "na", ifelse(grepl("^-?(0|[1-9][0-9]{0,15})$", x), "int", "bad"))
  v <- rep(NA_character_, length(x)); v[st == "int"] <- x[st == "int"]
  list(value = v, state = st)
}
sx_int_ok <- function(a, b, missing = FALSE) {
  p <- sx_parse_int(a); q <- sx_parse_int(b)
  if (length(p$state) != length(q$state)) return(FALSE)
  ok <- p$state == "int" & q$state == "int" & p$value == q$value
  ok[is.na(ok)] <- FALSE
  ok | (p$state == "na" & q$state == "na" & isTRUE(missing))
}
sx_text_ok <- function(a, b) {     # exact UTF-8 text; a missing text value is "" (declared convention)
  a <- as.character(a); b <- as.character(b); if (length(a) != length(b)) return(FALSE)
  a[is.na(a)] <- ""; b[is.na(b)] <- ""
  enc2utf8(a) == enc2utf8(b)
}
sx_bool_ok <- function(a, b) {
  tx <- function(x) if (is.logical(x)) ifelse(is.na(x), "bad", ifelse(x, "TRUE", "FALSE")) else
    ifelse(as.character(x) %in% c("TRUE", "FALSE"), as.character(x), "bad")
  x <- tx(a); y <- tx(b); if (length(x) != length(y)) return(FALSE)
  x != "bad" & x == y
}
# length-prefixed composite key (no delimiter collision); integer keys canonical; missing / malformed keys stop
sx_key <- function(d, cols, types) {
  if (!nrow(d)) return(character())
  parts <- lapply(seq_along(cols), function(i) {
    x <- d[[cols[i]]]
    if (is.null(x)) stop("key column ", cols[i], " missing")
    if (types[i] == "int") { p <- sx_parse_int(x); if (any(p$state != "int")) stop("invalid integer key ", cols[i]); x <- p$value }
    else { x <- as.character(x); if (anyNA(x)) stop("missing key ", cols[i]); x <- enc2utf8(x) }
    paste0(nchar(x, type = "bytes"), ":", x, ";")
  })
  do.call(paste0, parts)
}
sx_empty <- function(cols) as.data.frame(stats::setNames(lapply(cols, function(i) character()), cols),
                                         stringsAsFactors = FALSE, check.names = FALSE)
sx_tol <- c(1e-6, 1e-6)
sx_tol_fit <- c(1e-6, if (sx_long()) 1e-5 else 1e-6)
sx_tol_tight <- c(1e-12, 1e-12)
# compare one exported evidence file with its reproduced / recomputed table, field by declared field
sx_compare <- function(name, file, rep, spec, skip = character()) {
  app <- sx_read(file)
  if (is.null(app)) return(invisible(sx_add_chk(paste0(name, ": file"), FALSE, paste("required file missing:", file))))
  cols <- spec$cols$name; types <- spec$cols$type; flags <- spec$cols$flags
  okc <- identical(names(app), cols)
  sx_add_chk(paste0(name, ": columns"), okc, if (okc) "the declared columns, in order" else
             paste("expected", paste(cols, collapse = ","), "got", paste(names(app), collapse = ",")))
  if (!okc) return(invisible(FALSE))
  if (is.null(rep)) rep <- sx_empty(cols)
  lack <- setdiff(setdiff(cols, skip), names(rep))
  if (length(lack)) return(invisible(sx_add_chk(paste0(name, ": reproduced columns"), FALSE,
                                                paste("not reproduced:", paste(lack, collapse = ", ")))))
  kt <- types[match(spec$keys, cols)]
  ka <- tryCatch(sx_key(app, spec$keys, kt), error = function(e) e)
  kr <- tryCatch(sx_key(rep, spec$keys, kt), error = function(e) e)
  if (inherits(ka, "error") || inherits(kr, "error"))
    return(invisible(sx_add_chk(paste0(name, ": keys"), FALSE, conditionMessage(if (inherits(ka, "error")) ka else kr))))
  sx_add_chk(paste0(name, ": unique keys (app)"), !anyDuplicated(ka), paste(sum(duplicated(ka)), "duplicate key(s)"))
  sx_add_chk(paste0(name, ": unique keys (reproduced)"), !anyDuplicated(kr), paste(sum(duplicated(kr)), "duplicate key(s)"))
  sx_add_chk(paste0(name, ": same rows"), length(ka) == length(kr) && setequal(ka, kr),
             sprintf("app %d, reproduced %d, only in app %d, only reproduced %d", length(ka), length(kr),
                     length(setdiff(ka, kr)), length(setdiff(kr, ka))))
  i <- match(kr, ka); k <- !is.na(i)
  A <- app[i[k], , drop = FALSE]; R <- rep[k, , drop = FALSE]
  st <- if (!is.null(spec$status_ok) && "status" %in% names(R)) as.character(R$status) else NULL
  for (j in seq_along(cols)) {
    col <- cols[j]
    if (col %in% c(spec$keys, skip)) next
    fl <- strsplit(flags[j], " ", fixed = TRUE)[[1]]
    na_ok <- "na" %in% fl; inf_ok <- "inf" %in% fl
    need <- sub("^need=", "", fl[startsWith(fl, "need=")]); tc <- sub("^tol=", "", fl[startsWith(fl, "tol=")])
    a <- A[[col]]; r <- R[[col]]
    res <- tryCatch(switch(types[j],
      text = sx_text_ok(a, r), int = sx_int_ok(a, r, na_ok), bool = sx_bool_ok(a, r),
      num = { tl <- if (identical(tc, "tight")) sx_tol_tight else if (identical(tc, "fit")) sx_tol_fit else sx_tol
              sx_num_ok(a, r, tl[1], tl[2], na_ok, inf_ok) },
      stop("unknown declared type ", types[j])), error = function(e) FALSE)
    if (length(need) && !is.null(st) && length(res) == length(st)) {
      present <- !(sx_parse_num(a)$state %in% c("na", "bad")) & !(sx_parse_num(r)$state %in% c("na", "bad"))
      res[st %in% need & !present] <- FALSE
    }
    d <- if (types[j] == "num") { x <- sx_parse_num(a)$value; y <- sx_parse_num(r)$value; dd <- abs(x - y)
           if (any(is.finite(dd))) sprintf("; max |difference| %.3g", max(dd[is.finite(dd)])) else "" } else ""
    sx_add_chk(paste0(name, ": ", col), length(res) == nrow(A) && all(res),
               paste0(sum(!res), " of ", length(res), " row(s) differ or are invalid", d))
  }
  invisible(TRUE)
}
# same label <=> same R group (identity mapping of the app's unit keys onto the analysed data's grouping)
sx_partition_ok <- function(labels, groups) {
  a <- as.character(labels); g <- as.character(groups)
  if (anyNA(a) || anyNA(g)) return(FALSE)
  pa <- paste0(nchar(a, type = "bytes"), ":", a, ";", g)
  length(unique(pa)) == length(unique(a)) && length(unique(a)) == length(unique(g))
}
sx_pos <- function(row_id) match(sx_rid(row_id), rownames(sx_val_full))
sx_unit_part <- function(row_id) { p <- sx_pos(row_id)
  if (sx_long()) as.character(sx_val_full$sx_gid)[p] else ifelse(is.na(p), NA_character_, sx_rid(row_id)) }
sx_unit_clus <- function(row_id) { p <- sx_pos(row_id)
  if (sx_long() && sx_disc_has_cluster) as.character(sx_val_full$sx_cluster)[p] else ifelse(is.na(p), NA_character_, "") }
sx_auc2 <- function(y, p) { n1 <- sum(y == 1); n0 <- sum(y == 0); if (n1 == 0 || n0 == 0) return(NA_real_)
  r <- rank(p); (sum(r[y == 1]) - n1 * (n1 + 1) / 2) / (n1 * n0) }
sx_met <- function(y, p, b, binary) {
  if (binary) { q <- pmin(pmax(p, 1e-12), 1 - 1e-12)
    return(c(log_loss = -mean(y * log(q) + (1 - y) * log(1 - q)), Brier = mean((y - p)^2), AUC = sx_auc2(y, p))) }
  e <- y - p; den <- sum((y - b)^2)
  out <- c(RMSE = sqrt(mean(e^2)), MAE = mean(abs(e)), R2_out_of_sample = if (den > 0) 1 - sum(e^2) / den else NA_real_)
  if (identical(sx_kind, "count")) out <- c(out, mean_poisson_deviance = if (all(p > 0))
    mean(2 * (ifelse(y > 0, y * log(y / p), 0) - (y - p))) else NA_real_)
  if (identical(sx_kind, "gamma")) out <- c(out, mean_gamma_deviance = if (all(p > 0) && all(y > 0))
    mean(2 * (-log(y / p) + (y - p) / p)) else NA_real_)
  out
}
# an independent R implementation of the app's aggregation (per fold; pooled observation-weighted; group-weighted)
sx_perf <- function(P, F, binary, target) {
  if (is.null(P) || !nrow(P)) return(NULL)
  F <- F[F$status == "scored", , drop = FALSE]
  P$base <- F$train_mean[match(paste(P$split, P$fold), paste(F$split, F$fold))]
  out <- list()
  for (k in unique(paste(P$split, P$fold))) {
    g <- P[paste(P$split, P$fold) == k, , drop = FALSE]
    out[[length(out) + 1]] <- data.frame(split = g$split[1], fold = g$fold[1], weighting = "fold", n = nrow(g),
                                         t(sx_met(g$observed, g$predicted, g$base, binary)), check.names = FALSE)
  }
  mode <- sub("[0-9]+$", "", P$split); unit <- if (target == "cluster") "cluster" else "participant"
  for (m in unique(mode)) {
    g <- P[mode == m, , drop = FALSE]
    out[[length(out) + 1]] <- data.frame(split = m, fold = 0, weighting = "observation-weighted (pooled rows)",
                                         n = nrow(g), t(sx_met(g$observed, g$predicted, g$base, binary)), check.names = FALSE)
    if (!binary && target != "rows") {
      u <- paste(g$split, g[[unit]]); se <- tapply((g$observed - g$predicted)^2, u, mean)
      ae <- tapply(abs(g$observed - g$predicted), u, mean)
      out[[length(out) + 1]] <- data.frame(split = m, fold = 0, weighting = paste0(unit, "-weighted (each ", unit, " once)"),
                                           n = length(se), RMSE = sqrt(mean(se)), MAE = mean(ae), R2_out_of_sample = NA_real_,
                                           check.names = FALSE)[, c("split", "fold", "weighting", "n", "RMSE", "MAE",
                                                                    "R2_out_of_sample")]
    }
  }
  do.call(rbind, out)
}
# alpha.7 (owner decision 1): an independent R implementation of the class-probability metrics (classes in the declared
# order sx_classes; observed / predicted = class index; ties of the most probable class: the first class)
sx_perf_cat <- function(P, PR, ordinal) {
  if (is.null(P) || !nrow(P) || is.null(PR) || !nrow(PR)) return(list(perf = NULL, cls = NULL))
  K <- length(sx_classes); key <- paste(P$split, P$fold, sx_rid(P$row_id))
  M <- matrix(NA_real_, nrow(P), K)
  M[cbind(match(paste(PR$split, PR$fold, sx_rid(PR$row_id)), key), as.integer(PR$class_index))] <- as.numeric(PR$probability)
  y <- as.integer(P$observed)
  one <- function(sp, fo, w, i) {
    m <- M[i, , drop = FALSE]; yy <- y[i]; n <- length(yy)
    O <- matrix(0, n, K); O[cbind(seq_len(n), yy)] <- 1
    q <- pmin(pmax(m[cbind(seq_len(n), yy)], 1e-12), 1 - 1e-12); pc <- max.col(m, ties.method = "first")
    met <- c(log_loss = -mean(log(q)), Brier_multiclass = mean(rowSums((m - O)^2)))
    if (ordinal) {
      C <- matrix(t(apply(m, 1, cumsum)), n, K)[, -K, drop = FALSE]; Oc <- matrix(t(apply(O, 1, cumsum)), n, K)[, -K, drop = FALSE]
      met <- c(met, ranked_probability_score = mean(rowSums((C - Oc)^2) / (K - 1)))
    }
    met <- c(met, accuracy = mean(pc == yy))
    cls <- do.call(rbind, lapply(seq_len(K), function(k) {
      o <- sum(yy == k); p <- sum(pc == k); h <- sum(yy == k & pc == k)
      data.frame(split = sp, fold = fo, weighting = w, class_index = k, class = sx_classes[k], n = n, n_observed = o,
                 n_predicted = p, recall = if (o) h / o else NA_real_, precision = if (p) h / p else NA_real_,
                 mean_probability = mean(m[, k]), stringsAsFactors = FALSE) }))
    list(perf = data.frame(split = sp, fold = fo, weighting = w, n = n, t(met), check.names = FALSE,
                           stringsAsFactors = FALSE), cls = cls)
  }
  res <- list(); g <- paste(P$split, P$fold, sep = "\r")
  for (k in unique(g)) { i <- which(g == k); res[[length(res) + 1]] <- one(P$split[i[1]], P$fold[i[1]], "fold", i) }
  mode <- sub("[0-9]+$", "", P$split)
  for (md in unique(mode)) res[[length(res) + 1]] <- one(md, 0, "observation-weighted (pooled rows)", which(mode == md))
  list(perf = do.call(rbind, lapply(res, `[[`, "perf")), cls = do.call(rbind, lapply(res, `[[`, "cls")))
}
# AUD135-02: selection frequencies over the DECLARED pool (index / key / label from the search setup, never from
# stability.csv), denominators = committed draws / successful draws, sign stability and type-7 percentiles of the
# estimates of the draws that selected the candidate; failed draws are never zeros
sx_pool <- data.frame(index = as.numeric(sx_val_index), key = as.character(sx_val_keys),
                      label = as.character(sx_val_labels), stringsAsFactors = FALSE)
sx_q <- function(e, p) if (length(e)) stats::quantile(e, p, type = 7, names = FALSE) else NA_real_
sx_stability <- function(B) {
  if (is.null(B) || !nrow(B)) return(NULL)
  ok <- B[B$status == "fitted", , drop = FALSE]; att <- nrow(B); nok <- nrow(ok)
  do.call(rbind, lapply(seq_len(nrow(sx_pool)), function(j) {
    sel <- ok[!is.na(ok$selected_index) & as.numeric(ok$selected_index) == sx_pool$index[j], , drop = FALSE]
    est <- suppressWarnings(as.numeric(sel$estimate)); est <- est[!is.na(est)]
    data.frame(candidate_index = sx_pool$index[j], candidate_key = sx_pool$key[j], candidate = sx_pool$label[j],
               selected = nrow(sel), attempted = att, successful = nok,
               freq_of_attempted = if (att) nrow(sel) / att else NA_real_,
               freq_of_successful = if (nok) nrow(sel) / nok else NA_real_,
               flagged_fits = sum(as.character(sel$diagnostics) != "clean"),
               # B3-MAN-04: the canonical design name of the first selecting draw's coefficient; its label separately
               coefficient = if (nrow(sel)) as.character(sel$coefficient[1]) else "",
               positive_sign = if (length(est)) mean(est > 0) else NA_real_, `estimate_p2.5` = sx_q(est, 0.025),
               estimate_median = if (length(est)) stats::median(est) else NA_real_, `estimate_p97.5` = sx_q(est, 0.975),
               # BETA1-AUD-05 (evidence schema 2): why the sign / percentile columns are empty, if they are
               estimate_status = if (identical(sx_coef_rep_status, "unavailable")) "unavailable" else
                 if (!nrow(sel)) "not selected" else if (!length(est)) "no estimate" else "estimated",
               coefficient_label = if (nrow(sel)) as.character(sel$coefficient_label[1]) else "",
               check.names = FALSE, stringsAsFactors = FALSE)
  }))
}
# BETA1-AUD-05: availability of the bootstrap coefficient estimands, recomputed from the REPLAYED draws and coefficient
# records: "unavailable" only when the replayed search family has no such estimand AND every fitted draw recorded none
# (coef_status "unavailable", n_coef missing, no coefficient record); "supported" only when no draw says unavailable;
# anything else is "inconsistent" (never a pass)
sx_estimand_status <- function(B, C) {
  ok <- if (is.null(B) || !nrow(B)) NULL else B[as.character(B$status) == "fitted", , drop = FALSE]
  n_ok <- NROW(ok)
  st <- if (!n_ok || is.null(ok$coef_status)) character() else as.character(ok$coef_status)
  nc <- if (!n_ok) numeric() else suppressWarnings(as.numeric(ok$n_coef))
  n_rec <- if (is.null(C)) 0L else NROW(C)
  status <- if (identical(sx_coef_rep_status, "unavailable")) {
    if (length(st) == n_ok && isTRUE(all(st == "unavailable")) && all(is.na(nc)) && n_rec == 0L) "unavailable" else
      "inconsistent"
  } else if (length(st) == n_ok && !isTRUE(any(st == "unavailable")) && !anyNA(st)) "supported" else "inconsistent"
  data.frame(estimand = "bootstrap coefficient estimands", status = status,
             capability = if (status == "unavailable") sx_coef_rep_cap else "", fitted_draws = n_ok,
             draws_with_coefficients = sum(st == "estimated", na.rm = TRUE), coefficient_records = n_rec,
             stringsAsFactors = FALSE)
}
sx_estimands <- function(B, C) {
  if (is.null(C) || !nrow(C)) return(NULL)
  ok <- B[B$status == "fitted", , drop = FALSE]
  g <- unique(C[, c("selected_index", "coefficient")])
  do.call(rbind, lapply(seq_len(nrow(g)), function(j) {
    ix <- as.numeric(g$selected_index[j]); cf <- g$coefficient[j]
    r <- C[as.numeric(C$selected_index) == ix & C$coefficient == cf, , drop = FALSE]
    est <- suppressWarnings(as.numeric(r$estimate)); est <- est[!is.na(est)]
    data.frame(candidate_index = ix, candidate = sx_pool$label[match(ix, sx_pool$index)], term = r$term[1],
               coefficient = cf, coefficient_label = as.character(r$coefficient_label[1]),
               draws_selected = sum(!is.na(ok$selected_index) & as.numeric(ok$selected_index) == ix),
               draws_with_estimate = length(est), positive_sign = if (length(est)) mean(est > 0) else NA_real_,
               `estimate_p2.5` = sx_q(est, 0.025), estimate_median = if (length(est)) stats::median(est) else NA_real_,
               `estimate_p97.5` = sx_q(est, 0.975), check.names = FALSE, stringsAsFactors = FALSE)
  }))
}
# coefficient identity: every coefficient row belongs to a fitted draw of the same selected candidate, with the
# declared key, one term per (candidate, coefficient), and n_coef rows per draw
sx_coef_identity <- function(B, C) {
  if (is.null(C) || !nrow(C)) return(is.null(B) || !nrow(B) || all(as.numeric(B$n_coef[B$status == "fitted"]) == 0))
  ok <- B[B$status == "fitted", , drop = FALSE]; i <- match(C$b, ok$b)
  if (anyNA(i) || any(as.numeric(C$selected_index) != as.numeric(ok$selected_index[i]))) return(FALSE)
  if (any(C$selected_key != sx_pool$key[match(as.numeric(C$selected_index), sx_pool$index)])) return(FALSE)
  terms <- tapply(C$term, paste(C$selected_index, C$coefficient), function(t) length(unique(t)))
  n <- table(factor(C$b, levels = ok$b))
  all(terms == 1) && all(as.numeric(n) == as.numeric(ok$n_coef))
}
sx_realized <- function(M) {
  if (is.null(M) || !nrow(M)) return(NULL)
  unit <- if (sx_target == "rows" || (sx_target == "forecast" && !sx_long())) sx_rid(M$row_id) else
    if (sx_target == "cluster") sx_unit_clus(M$row_id) else
    sx_unit_part(M$row_id)
  out <- list()
  for (s in sx_plan_splits$split) {
    w <- M$split == s; f <- as.numeric(M$fold[w]); u <- unit[w]; md <- sx_plan_splits$mode[sx_plan_splits$split == s]
    n_all <- if (sx_target == "rows") length(u) else length(unique(u))
    for (k in sort(unique(f[f > 0]))) {
      te <- f == k; nu <- if (sx_target == "rows") sum(te) else length(unique(u[te]))
      out[[length(out) + 1]] <- data.frame(split = s, mode = md, fold = k,
        requested_fraction = if (md == "time") 0 else if (md == "holdout") sx_val_cfg$holdout_fraction else 1 / sx_val_cfg$k,
        test_units = nu, units = n_all, realized_unit_fraction = if (n_all) nu / n_all else NA_real_,
        test_rows = sum(te), rows = length(f), realized_row_fraction = if (length(f)) sum(te) / length(f) else NA_real_,
        rule = sx_plan_splits$rule[sx_plan_splits$split == s], stringsAsFactors = FALSE)
    }
  }
  do.call(rbind, out)
}
# ---- exact recorded identity (AUD136-02) ----
# Grouping equivalence alone is not identity: a consistent relabel ("1" -> "01") keeps every grouping. The exported
# participant / cluster keys must equal, as exact text, the keys recorded at fit time (sx_unit_map, embedded above and
# derived from the verified analysed view, not from the files under test). The map itself is checked against the
# analysed data's grouping in R.
sx_map_key <- function(row_id, field) {
  if (is.null(sx_unit_map)) return(NULL)
  sx_unit_map[[field]][match(sx_rid(row_id), sx_unit_map$row_id)]
}
sx_exact_mismatch <- function(row_id, fields) {
  if (is.null(sx_unit_map)) return(NA_integer_)
  i <- match(sx_rid(row_id), sx_unit_map$row_id)
  bad <- is.na(i)
  for (f in names(fields)) {
    got <- as.character(fields[[f]]); want <- sx_unit_map[[f]][i]
    bad <- bad | is.na(got) | is.na(want) | enc2utf8(ifelse(is.na(got), "", got)) != enc2utf8(ifelse(is.na(want), "", want))
  }
  sum(bad)
}
sx_exact_ids <- function(row_id, fields) { n <- sx_exact_mismatch(row_id, fields); !is.na(n) && n == 0L }
sx_exact_detail <- function(row_id, fields) {
  n <- sx_exact_mismatch(row_id, fields)
  if (is.na(n)) "no fit-time unit map embedded: exact identity cannot be verified" else
    sprintf("%d of %d row(s) carry a key that is not the recorded key of that row", n, length(row_id))
}
# ---- required files (declared by the app from the validation's modes, embedded above) ----
for (i in seq_len(nrow(sx_expect))) {
  f <- sx_expect$file[i]
  if (!sx_expect$required[i]) {
    # BETA2-AUD-08 (a): the app never writes a file that does not apply; one present here was added to the bundle
    if (file.exists(f)) sx_add_chk(paste0("file ", f), FALSE, "present although not applicable to this validation (not written by the app)")
    else sx_add_chk(paste0("file ", f), TRUE, "not applicable to this validation", applicable = FALSE)
    next
  }
  ok <- file.exists(f)
  sx_add_chk(paste0("file ", f), ok, if (ok) "present" else "REQUIRED reference file missing")
  if (ok) { n <- nrow(sx_read(f)); sx_add_chk(paste0("file ", f, ": rows"), n == sx_expect$rows[i],
                                               sprintf("%d rows, expected %d", n, sx_expect$rows[i])) }
}
sx_has <- function(f) any(sx_expect$file == f & sx_expect$required)
if (sx_has("split_manifest.csv") || sx_has("bootstrap_draws.csv")) {
  um <- sx_unit_map
  sx_add_chk("unit map: one recorded key pair per analysed row, every row in the analysed data",
             !is.null(um) && nrow(um) > 0 && !anyDuplicated(um$row_id) && !anyNA(sx_pos(um$row_id)),
             if (is.null(um)) "no fit-time unit map embedded" else sprintf("%d rows", nrow(um)))
  sx_add_chk("unit map: recorded participant keys identify the analysed participants in R",
             !is.null(um) && sx_partition_ok(um$participant, sx_unit_part(um$row_id)), "same key <=> same participant")
  sx_add_chk("unit map: recorded cluster keys identify the analysed clusters in R",
             !is.null(um) && sx_partition_ok(um$cluster, sx_unit_clus(um$row_id)), "same key <=> same cluster")
}
# ---- execution scope (AUD135-04): the ledger, and replayed = committed ----
sx_compare("execution ledger", "execution_ledger.csv", sx_ledger, sx_schema$ledger)
sx_rep_parts <- c(if (!is.null(sx_F)) paste0(sx_F$split, ":fold", sx_F$fold), if (!is.null(sx_B)) paste0("boot", sx_B$b))
sx_rep_status <- c(if (!is.null(sx_F)) as.character(sx_F$status), if (!is.null(sx_B)) as.character(sx_B$status))
sx_com <- sx_ledger[sx_ledger$committed, , drop = FALSE]
sx_add_chk("replay scope: the replayed parts are exactly the committed parts", setequal(sx_rep_parts, sx_com$part) &&
           length(sx_rep_parts) == nrow(sx_com), sprintf("replayed %d, committed %d", length(sx_rep_parts), nrow(sx_com)))
sx_add_chk("replay scope: replayed statuses equal the committed statuses",
           identical(unname(sx_rep_status[match(sx_com$part, sx_rep_parts)]), as.character(sx_com$status)),
           "status of every committed part")
# B2-VAL-O01 (beta.3): the hard fit budget of every committed chunk, replayed under the same cap. A chunk the cap
# stopped (a fit refused: a part / draw interrupted, e.g. mid-selection) must stop again, using exactly its allowance;
# no other replayed chunk may be refused a fit or exceed its allowance
if (exists("sx_rec_budget") && !is.null(sx_rec_budget)) {
  sx_rb_ok <- length(sx_rep_budget) == nrow(sx_rec_budget)
  sx_rb_u <- if (sx_rb_ok) vapply(sx_rep_budget, function(x) as.numeric(x$used)[1], 0) else numeric()
  sx_rb_d <- if (sx_rb_ok) vapply(sx_rep_budget, function(x) as.numeric(x$denied)[1], 0) else numeric()
  sx_add_chk("fit budget: the replayed chunks stopped by the hard cap are exactly the recorded ones",
             sx_rb_ok && identical(sx_rb_d > 0, sx_rec_budget$denied > 0),
             sprintf("recorded stopped chunk(s): %s; replayed: %s", paste(which(sx_rec_budget$denied > 0), collapse = " "),
                     paste(which(sx_rb_d > 0), collapse = " ")))
  sx_add_chk("fit budget: replayed fits within each chunk's recorded allowance (all of it where the cap stopped the chunk)",
             sx_rb_ok && all(sx_rb_u <= sx_rec_budget$remaining) &&
               all(sx_rb_u[sx_rec_budget$denied > 0] == sx_rec_budget$used[sx_rec_budget$denied > 0]),
             sprintf("recorded used %s of allowance %s; replayed %s", paste(sx_rec_budget$used, collapse = " "),
                     paste(sx_rec_budget$remaining, collapse = " "), paste(sx_rb_u, collapse = " ")))
}
# ---- planned manifests: committed parts from the replayed chunk code, pending parts from the embedded plan ----
if (sx_has("split_manifest.csv")) {
  M <- rbind(if (!is.null(sx_M)) sx_M[, c("split", "row_id", "fold")], sx_pend_M)
  if (!is.null(M) && nrow(M)) {
    M$mode <- sx_plan_splits$mode[match(M$split, sx_plan_splits$split)]
    M$`repeat` <- sx_plan_splits$`repeat`[match(M$split, sx_plan_splits$split)]
  }
  if (!is.null(M) && nrow(M)) { M$participant <- sx_map_key(M$row_id, "participant"); M$cluster <- sx_map_key(M$row_id, "cluster") }
  sx_compare("split manifest", "split_manifest.csv", M, sx_schema$manifest)
  app <- sx_read("split_manifest.csv")
  if (!is.null(app) && nrow(app)) {
    sx_add_chk("split manifest: participant and cluster keys are the exact recorded identities (fit-time unit map)",
               sx_exact_ids(app$row_id, list(participant = app$participant, cluster = app$cluster)),
               sx_exact_detail(app$row_id, list(participant = app$participant, cluster = app$cluster)))
    sx_add_chk("split manifest: every row is an analysed row", !anyNA(sx_pos(app$row_id)), "row_id in the analysed data")
    sx_add_chk("split manifest: participant keys identify the analysed participants",
               sx_partition_ok(app$participant, sx_unit_part(app$row_id)), "same key <=> same participant in R")
    sx_add_chk("split manifest: cluster keys identify the analysed clusters",
               sx_partition_ok(app$cluster, sx_unit_clus(app$row_id)), "same key <=> same cluster in R")
    sx_M_all <- M
  } else sx_M_all <- NULL
} else sx_M_all <- NULL
if (sx_has("bootstrap_draws.csv")) {
  D <- rbind(if (!is.null(sx_D)) sx_D, sx_pend_D)
  if (!is.null(D) && nrow(D)) { D$original_participant <- sx_map_key(D$row_id, "participant")
    D$original_cluster <- sx_map_key(D$row_id, "cluster") }
  sx_compare("bootstrap draw manifest", "bootstrap_draws.csv", D, sx_schema$draws)
  app <- sx_read("bootstrap_draws.csv")
  if (!is.null(app) && nrow(app)) {
    sx_add_chk("bootstrap draw manifest: original participant and cluster keys are the exact recorded identities (fit-time unit map)",
               sx_exact_ids(app$row_id, list(participant = app$original_participant, cluster = app$original_cluster)),
               sx_exact_detail(app$row_id, list(participant = app$original_participant, cluster = app$original_cluster)))
    sx_add_chk("bootstrap draw manifest: every row is an analysed row", !anyNA(sx_pos(app$row_id)), "row_id")
    sx_add_chk("bootstrap draw manifest: original participant keys identify the analysed participants",
               sx_partition_ok(app$original_participant, sx_unit_part(app$row_id)), "same key <=> same participant")
    sx_add_chk("bootstrap draw manifest: original cluster keys identify the analysed clusters",
               sx_partition_ok(app$original_cluster, sx_unit_clus(app$row_id)), "same key <=> same cluster")
    man <- sx_read("split_manifest.csv")
    if (!is.null(man) && nrow(man)) {
      j <- match(app$row_id, man$row_id)
      sx_add_chk("bootstrap draw manifest: original keys equal the split manifest's keys of the same rows",
                 !anyNA(j) && identical(app$original_participant, man$participant[j]) &&
                   identical(app$original_cluster, man$cluster[j]), "cross-file identity")
    }
  }
}
# ---- reproduced results ----
if (identical(sx_id_namespace, "pseudonymized") && !is.null(sx_P) && nrow(sx_P) && !is.null(sx_unit_map)) {
  # the data's identifiers -> the export's pseudonyms of the same rows (the map is bound to R's grouping above)
  sx_P$participant <- ifelse(nzchar(as.character(sx_P$participant)), sx_map_key(sx_P$row_id, "participant"), "")
  sx_P$cluster <- ifelse(nzchar(as.character(sx_P$cluster)), sx_map_key(sx_P$row_id, "cluster"), "")
}
if (sx_has("predictions.csv")) sx_compare("predictions", "predictions.csv", sx_P, sx_schema$predictions)
if (sx_has("folds.csv")) {
  Fr <- sx_F
  if (!is.null(Fr) && nrow(Fr)) { Fr$mode <- sx_plan_splits$mode[match(Fr$split, sx_plan_splits$split)]
    Fr$`repeat` <- sx_plan_splits$`repeat`[match(Fr$split, sx_plan_splits$split)] }
  sx_compare("folds", "folds.csv", Fr, sx_schema$folds)
}
if (sx_kind %in% c("ordinal", "multinomial")) {
  sx_catp <- sx_perf_cat(sx_P, if (exists("sx_PR")) sx_PR else NULL, sx_kind == "ordinal")
  if (sx_has("class_probabilities.csv"))
    sx_compare("class probabilities", "class_probabilities.csv", if (exists("sx_PR")) sx_PR else NULL, sx_schema$class_probs)
  if (sx_has("performance.csv"))
    sx_compare("performance (recomputed in R from the reproduced class probabilities)", "performance.csv",
               sx_catp$perf, sx_schema$performance)
  if (sx_has("class_performance.csv"))
    sx_compare("class performance (recomputed in R from the reproduced class probabilities)", "class_performance.csv",
               sx_catp$cls, sx_schema$class_performance)
} else if (sx_has("performance.csv"))
  sx_compare("performance (recomputed in R from the reproduced predictions)", "performance.csv",
             sx_perf(sx_P, sx_F, sx_binary, sx_target), sx_schema$performance)
if (sx_has("realized_sizes.csv"))
  sx_compare("realized sizes (recomputed from the verified plan and the analysed units)", "realized_sizes.csv",
             sx_realized(sx_M_all), sx_schema$realized)
if (!is.null(sx_B) && nrow(sx_B) && is.null(sx_B$coef_status) && "coef_status" %in% sx_schema$bootstrap$cols$name &&
    identical(sx_coef_declared$status, "supported"))   # a producer without per-draw status: SUPPORTED estimands only
  sx_B$coef_status <- ifelse(as.character(sx_B$status) != "fitted", "not_fitted",
                             ifelse(suppressWarnings(as.numeric(sx_B$n_coef)) > 0, "estimated", "none"))
# B3-MAN-04: every replayed coefficient record carries its CANONICAL identity (design name) and, separately, its
# display label - the image of its replayed design identity under the recorded alias map (setup: sx_val_alias). A
# replayed setup that returns no labels (a synthetic verifier stub) is accepted only when it records no display names
# at all: its labels are then the canonical names themselves (never a guessed or normalized mapping).
sx_rec_names <- if (exists("sx_val_alias") && !is.null(sx_val_alias)) sx_val_alias else character()
if (exists("sx_val_alias") && !is.null(sx_val_alias))
  sx_add_chk("coefficient display names: the replayed setup's recorded map equals the embedded declaration",
             identical(sx_alias[order(names(sx_alias))], sx_val_alias[order(names(sx_val_alias))]),
             sprintf("%d recorded display name(s)", length(sx_val_alias)))
for (sx_nm in c("sx_B", "sx_C")) {
  sx_x <- get(sx_nm)
  if (!is.null(sx_x) && nrow(sx_x) && is.null(sx_x$coefficient_label) && !length(sx_alias) && !length(sx_rec_names)) {
    sx_x$coefficient_label <- as.character(sx_x$coefficient); assign(sx_nm, sx_x)
  }
}
if (sx_has("bootstrap_results.csv"))
  sx_compare("bootstrap draws", "bootstrap_results.csv", sx_B, sx_schema$bootstrap)
if (sx_has("bootstrap_coefficients.csv")) {
  sx_compare("bootstrap coefficients", "bootstrap_coefficients.csv", sx_C, sx_schema$coefs)
  sx_add_chk("bootstrap coefficients: identity (draw, selected candidate, declared key, term, n_coef)",
             isTRUE(tryCatch(sx_coef_identity(sx_B, sx_C), error = function(e) FALSE)), "reproduced coefficients")
}
# B3-MAN-04: in the app's own files, a draw names the canonical design name, label and estimate (exact text) of its LAST
# coefficient record (a draw without records names none), and every canonical coefficient has ONE display label across
# the draws, coefficient records, estimands and stability (a display string in an identity field, or an altered or
# ambiguous mapping, fails here as well as against the replay)
sx_id_app <- function() {
  aB <- sx_read("bootstrap_results.csv"); aC <- sx_read("bootstrap_coefficients.csv")
  if (is.null(aB) || is.null(aC)) return("a draw or coefficient file is missing")
  f <- aB[aB$status == "fitted", , drop = FALSE]
  lastC <- aC[!duplicated(aC$b, fromLast = TRUE), , drop = FALSE]
  i <- match(f$b, lastC$b)
  has <- !is.na(i)
  bad <- sum(has & (f$coefficient != lastC$coefficient[ifelse(has, i, 1L)] |
                    f$coefficient_label != lastC$coefficient_label[ifelse(has, i, 1L)] |
                    f$estimate != lastC$estimate[ifelse(has, i, 1L)]))
  bad <- bad + sum(!has & (nzchar(f$coefficient) | nzchar(f$coefficient_label))) + sum(!(aC$b %in% f$b))
  pr <- list(aB[, c("coefficient", "coefficient_label")], aC[, c("coefficient", "coefficient_label")])
  for (g in c("bootstrap_estimands.csv", "stability.csv")) {
    x <- if (sx_has(g)) sx_read(g) else NULL
    if (!is.null(x) && all(c("coefficient", "coefficient_label") %in% names(x)))
      pr[[length(pr) + 1L]] <- x[, c("coefficient", "coefficient_label")]
  }
  pr <- unique(do.call(rbind, pr)); pr <- pr[nzchar(pr$coefficient), , drop = FALSE]
  amb <- sum(duplicated(pr$coefficient)) + sum(!nzchar(pr$coefficient_label))
  if (bad || amb) sprintf("%d draw(s) whose coefficient / label / estimate are not those of their last coefficient record; %d canonical coefficient(s) without exactly one display label", bad, amb) else ""
}
if (sx_has("bootstrap_results.csv") && sx_has("bootstrap_coefficients.csv")) {
  sx_idm <- tryCatch(sx_id_app(), error = function(e) paste("unreadable:", conditionMessage(e)))
  sx_add_chk("coefficient identity (app files): draw summaries name their last coefficient record's canonical name, label and estimate; one label per canonical coefficient",
             identical(sx_idm, ""), if (nzchar(sx_idm)) sx_idm else "canonical identities and labels consistent")
}
if (sx_has("stability.csv"))
  sx_compare("stability (recomputed from the reproduced draws and the declared pool)", "stability.csv",
             sx_stability(sx_B), sx_schema$stability)
if (sx_has("bootstrap_estimands.csv"))
  sx_compare("bootstrap estimands (recomputed from the reproduced coefficients)", "bootstrap_estimands.csv",
             sx_estimands(sx_B, sx_C), sx_schema$estimands)
# ---- BETA1-AUD-05: coefficient-estimand availability (evidence schema 2) ----
if (sx_has("bootstrap_estimand_status.csv")) {
  sx_ES <- sx_estimand_status(sx_B, sx_C)
  sx_compare("bootstrap coefficient-estimand status (recomputed from the replayed draws)",
             "bootstrap_estimand_status.csv", sx_ES, sx_schema$estimand_status)
  sx_add_chk("bootstrap coefficient-estimand status: the app's declaration equals the replayed status",
             identical(as.character(sx_coef_declared$status), as.character(sx_ES$status)) &&
               identical(as.character(sx_coef_declared$capability), as.character(sx_ES$capability)),
             sprintf("declared %s [%s], replayed %s [%s]", sx_coef_declared$status, sx_coef_declared$capability,
                     sx_ES$status, sx_ES$capability))
  if (identical(sx_ES$status, "unavailable"))     # reported as such - never a pass over zero coefficient records
    sx_add_chk(paste0("bootstrap coefficient estimands: UNAVAILABLE [", sx_ES$capability, "]"), FALSE,
               paste("no coefficient is estimated for this search family, so no coefficient record exists and none is",
                     "replayed (selection frequency and stability are verified above)"), applicable = FALSE)
}
if (sx_has("candidate_trace.csv")) sx_compare("candidate trace", "candidate_trace.csv", sx_T, sx_schema$trace)
utils::write.csv(sx_chk, "validation_check_results.csv", row.names = FALSE)
sx_fail <- sx_chk$status == "FAIL"
print(sx_chk[sx_chk$status != "PASS", , drop = FALSE], row.names = FALSE)
sx_n_plan <- nrow(sx_ledger); sx_n_com <- sum(sx_ledger$committed)
cat(sprintf("Execution coverage: %d of %d planned parts committed and replayed; %d not run; %d dispatched without a validated response (not reproducible).\n",
            sx_n_com, sx_n_plan, sum(sx_ledger$status == "not_run"), sum(sx_ledger$status == "uncommitted")))
if (any(sx_fail)) {
  msg <- paste0("VERIFICATION FAILED: ", sum(sx_fail), " of ", nrow(sx_chk), " checks (see validation_check_results.csv): ",
                paste(utils::head(sx_chk$check[sx_fail], 5), collapse = "; "))
  if (interactive()) stop(msg, call. = FALSE) else { message(msg); quit(save = "no", status = 1) }
}
if (!is.null(sx_P)) cat("Predictions reproduced:", nrow(sx_P), "held-out rows.\n")
if (!is.null(sx_B)) cat("Bootstrap selections reproduced:", nrow(sx_B), "draws.\n")
if (exists("sx_ES") && !is.null(sx_ES) && identical(sx_ES$status, "unavailable"))
  cat(sprintf("Bootstrap coefficient estimands: UNAVAILABLE [%s] - not estimated and not reproduced.\n", sx_ES$capability))
cat(sprintf("All %d checks passed (%d not applicable).\n", sum(sx_chk$status == "PASS"), sum(sx_chk$status == "NOT APPLICABLE")))
cat(if (identical(sx_app_status, "complete") && sx_n_com == sx_n_plan) "The complete validation was reproduced.\n" else
    paste0("The export is ", toupper(sx_app_status), ": only its ", sx_n_com, " committed part(s) of ", sx_n_plan,
           " planned were reproduced; this is not a reproduction of a complete validation.\n"))
"""


def _r_frame(cols: list[tuple[str, str]], recs: list[dict[str, Any]]) -> str:
    """An R data.frame literal of `recs` (typed columns; character for text, numeric otherwise; NA for missing)."""
    if not recs:
        return "NULL"
    parts = []
    for name, typ in cols:
        vals = [r.get(name) for r in recs]
        if typ == "text":
            parts.append(f"`{name}` = {r_vec(['' if v is None else str(v) for v in vals])}")
        elif typ == "bool":
            parts.append(f"`{name}` = c({', '.join('TRUE' if v else 'FALSE' for v in vals)})")
        else:
            parts.append(f"`{name}` = c({', '.join('NA' if v is None or (isinstance(v, float) and v != v) else repr(float(v)) if typ == 'num' else str(int(v)) + 'L' for v in vals)})")
    return "data.frame(" + ", ".join(parts) + ", stringsAsFactors = FALSE, check.names = FALSE)"


def _r_int_runs(xs: list[int]) -> str:
    """Compact exact R integer vector: consecutive runs as a:b."""
    if not xs:
        return "integer()"
    parts, start, prev = [], xs[0], xs[0]
    for x in xs[1:] + [None]:
        if x is not None and x == prev + 1:
            prev = x
            continue
        parts.append(f"{start}L" if start == prev else f"{start}L:{prev}L")
        if x is not None:
            start = prev = x
    return "c(" + ", ".join(parts) + ")"


def _r_codes(values: list[str]) -> tuple[str, str]:
    """(levels literal, run-length index expression) of a text vector, exact."""
    levels = list(dict.fromkeys(values))
    pos = {v: i + 1 for i, v in enumerate(levels)}
    codes = [pos[v] for v in values]
    vals, lens = [], []
    for c in codes:
        if vals and vals[-1] == c:
            lens[-1] += 1
        else:
            vals.append(c)
            lens.append(1)
    return r_vec(levels), (f"rep({_r_int_runs(vals)}, {_r_int_runs(lens)})" if len(set(lens)) > 1 else
                            f"rep({_r_int_runs(vals)}, each = {lens[0]}L)")


UNIT_MAP_BEGIN = "# ---- fit-time unit map (begin) ----"
UNIT_MAP_END = "# ---- fit-time unit map (end) ----"


def _r_unit_map(units: list[dict[str, Any]] | None, namespace: str = "recorded") -> str:
    """AUD136-02: the fit-time unit map (row_id -> exact participant and cluster key text) as an R data.frame, or NULL
    when the record has none (then the manifests' identity fields cannot be reproduced and their checks FAIL).
    `namespace` "recorded" = the keys as recorded; "pseudonymized" = the export's pseudonyms (no data consent), and the
    script then maps its reproduced identifier fields through this map (by row) before comparing."""
    return f"{UNIT_MAP_BEGIN}\nsx_id_namespace <- {r_str(namespace)}\n{_r_unit_map_body(units)}\n{UNIT_MAP_END}"


def _r_unit_map_body(units: list[dict[str, Any]] | None) -> str:
    if not units:
        return "sx_unit_map <- NULL   # no fit-time unit map recorded: exact manifest identity cannot be verified"
    pl, pi = _r_codes([u["participant"] for u in units])
    cl, ci = _r_codes([u["cluster"] for u in units])
    return ("# fit-time unit map: the exact participant / cluster key of every analysed row (AUD136-02). The manifests'\n"
            "# identity fields are verified EXACTLY against it (text), in addition to the grouping checks.\n"
            "sx_unit_map <- local({\n"
            f"  pl <- {pl}\n  cl <- {cl}\n"
            f"  data.frame(row_id = sprintf(\"%d\", {_r_int_runs([int(u['row_id']) for u in units])}), participant = pl[{pi}],\n"
            f"             cluster = cl[{ci}], stringsAsFactors = FALSE)\n}})")


def _r_schema(schema: int = EVIDENCE_SCHEMA_VERSION) -> str:
    out = []
    for key, spec in EVIDENCE.items():
        if schema < int(spec.get("since", 1)):
            continue
        # performance: the base columns (the metric columns of the kind are added in R below)
        cols = spec["cols"] if key == "performance" else evidence_columns(key, schema=schema)
        out.append(f"  {key} = list(keys = {r_vec(spec['keys'])}, status_ok = "
                   + (r_str(spec["status_ok"]) if spec.get("status_ok") else "NULL")
                   + f", cols = data.frame(name = {r_vec([c[0] for c in cols])}, type = {r_vec([c[1] for c in cols])}, "
                     f"flags = {r_vec([c[2] for c in cols])}, stringsAsFactors = FALSE))")
    return "sx_schema <- list(\n" + ",\n".join(out) + ")"


def reproduce_script(load: str, setup: str, chunks: list[str], expected: list[dict[str, Any]] | None = None,
                     meta: dict[str, Any] | None = None, replay: dict[str, Any] | None = None) -> str:
    """V134-008 / AUD134-11 / AUD135-01/02/04: a complete script that repeats the validation outside StatExplore - the
    data load, the search setup and helpers, the exact split / draw manifests and fit budget of every COMMITTED chunk -
    collects the predictions, folds, bootstrap draws and coefficients, candidate trace and the executed manifests,
    writes them, and verifies every exported evidence file field by declared field (see R_REPRO_CHECKS). The planned
    scope that was not committed (pending splits / draws), the execution ledger, the declared evidence schema and the
    expected files are embedded, so a removed, truncated or altered file - or a partial run presented as complete -
    fails a named check."""
    meta = meta or {}
    cat = meta.get("metric_kind") in CATEGORICAL_KINDS
    ev_schema = int(meta.get("evidence_schema") or EVIDENCE_SCHEMA_VERSION)
    coef_decl = meta.get("coefficient_estimands") or {"status": "supported", "capability": ""}
    exp = expected or []
    rp = replay or {"ledger": [], "pending_manifest": [], "pending_draws": [], "splits": [],
                    "config": {"holdout_fraction": 0.2, "k": 5}, "alias_map": {}, "rules": {}}
    L = ["# ==== StatExplore AMD validation: complete reproduction ====",
         "# Run from the exported folder (Rscript validation_reproduce.R). It needs the data file named in the data-load",
         "# section and verifies its results against the CSV files StatExplore exported (same folder).",
         "# Optional objects this script tests for are reset first, so source() into a session that already holds",
         "# objects of an earlier run (or of another bundle) cannot leak them into this verification.",
         "sx_rec_budget <- NULL; sx_PR <- NULL; sx_ES <- NULL; sx_val_alias <- NULL; sx_result <- NULL",
         load, setup,
         "sx_rep_pred <- list(); sx_rep_folds <- list(); sx_rep_boot <- list(); sx_rep_coef <- list()",
         "sx_rep_trace <- list(); sx_rep_man <- list(); sx_rep_draws <- list(); sx_rep_budget <- list()",
         *(["sx_rep_prob <- list()  # class probabilities (ordinal / multinomial)"] if cat else [])]
    for k, body in enumerate(chunks, start=1):
        L += [f"# ---- committed chunk {k} ----", "sx_vfold <- NULL; sx_vdraws <- NULL; sx_vr <- NULL", body,
              "if (exists(\"sx_val_budget\", mode = \"function\")) sx_rep_budget[[length(sx_rep_budget) + 1]] <- "
              "sx_val_budget()  # the chunk's fit counters (B2-VAL-O01)",
              "if (!is.null(sx_vfold)) sx_rep_man[[length(sx_rep_man) + 1]] <- data.frame(split = sx_vr$folds$split[1],",
              "  row_id = as.integer(names(sx_vfold)), fold = unname(sx_vfold), stringsAsFactors = FALSE)",
              "if (!is.null(sx_vdraws)) sx_rep_draws[[length(sx_rep_draws) + 1]] <- data.frame(b = sx_vdraws$b,",
              "  position = stats::ave(seq_along(sx_vdraws$b), sx_vdraws$b, FUN = seq_along), row_id = sx_vdraws$row_id,",
              "  draw_participant = sx_vdraws$draw_gid, draw_cluster = sx_vdraws$draw_cluster, stringsAsFactors = FALSE)",
              "if (!is.null(sx_result$predictions)) sx_rep_pred[[length(sx_rep_pred) + 1]] <- sx_result$predictions",
              "if (!is.null(sx_result$folds)) sx_rep_folds[[length(sx_rep_folds) + 1]] <- sx_result$folds",
              "if (!is.null(sx_result$trace)) sx_rep_trace[[length(sx_rep_trace) + 1]] <- sx_result$trace",
              "if (!is.null(sx_result$boot)) { sx_rep_boot[[length(sx_rep_boot) + 1]] <- sx_result$boot$draws",
              "  if (!is.null(sx_result$boot$trace)) sx_rep_trace[[length(sx_rep_trace) + 1]] <- sx_result$boot$trace",
              "  if (!is.null(sx_result$boot$coefs)) sx_rep_coef[[length(sx_rep_coef) + 1]] <- sx_result$boot$coefs }",
              *(["if (!is.null(sx_result$probs)) sx_rep_prob[[length(sx_rep_prob) + 1]] <- sx_result$probs"]
                if cat else [])]
    sp = rp.get("splits") or []
    L += ["sx_bind <- function(x) if (length(x)) do.call(rbind, x) else NULL",
          "sx_P <- sx_bind(sx_rep_pred); sx_F <- sx_bind(sx_rep_folds); sx_B <- sx_bind(sx_rep_boot)",
          "sx_C <- sx_bind(sx_rep_coef); sx_T <- sx_bind(sx_rep_trace); sx_M <- sx_bind(sx_rep_man); sx_D <- sx_bind(sx_rep_draws)",
          *(["sx_PR <- sx_bind(sx_rep_prob)",
             'if (!is.null(sx_PR)) utils::write.csv(sx_PR, "reproduced_class_probabilities.csv", row.names = FALSE)']
            if cat else []),
          'if (!is.null(sx_P)) utils::write.csv(sx_P, "reproduced_predictions.csv", row.names = FALSE)',
          'if (!is.null(sx_F)) utils::write.csv(sx_F, "reproduced_folds.csv", row.names = FALSE)',
          'if (!is.null(sx_B)) utils::write.csv(sx_B, "reproduced_bootstrap.csv", row.names = FALSE)',
          'if (!is.null(sx_C)) utils::write.csv(sx_C, "reproduced_coefficients.csv", row.names = FALSE)',
          'if (!is.null(sx_T)) utils::write.csv(sx_T, "reproduced_trace.csv", row.names = FALSE)',
          "# ---- declarations embedded by StatExplore (independent of the exported files under test) ----",
          _r_schema(ev_schema),
          "# BETA1-AUD-05: the app's declared availability of the bootstrap coefficient estimands, and the availability",
          "# the replayed setup itself implies (sx_val_coef_unavailable() of the search family; supported when absent)",
          f"sx_coef_declared <- list(status = {r_str(str(coef_decl.get('status') or 'supported'))}, "
          f"capability = {r_str(str(coef_decl.get('capability') or ''))})",
          "sx_coef_rep_status <- if (exists(\"sx_val_coef_unavailable\", mode = \"function\") && "
          "isTRUE(sx_val_coef_unavailable())) \"unavailable\" else \"supported\"",
          "sx_coef_rep_cap <- if (sx_coef_rep_status == \"unavailable\") unname(sx_val_coef_unavailable_cap[sx_disc_family]) else \"\"",
          "sx_expect <- data.frame(file = " + r_vec([e["file"] for e in exp]) + ", required = c("
          + ", ".join("TRUE" if e["required"] else "FALSE" for e in exp) + "), rows = c("
          + ", ".join(str(int(e["rows"])) for e in exp) + "), applicable = c("
          + ", ".join("TRUE" if e["applicable"] else "FALSE" for e in exp) + "), stringsAsFactors = FALSE)"
          if exp else "sx_expect <- data.frame(file = character(), required = logical(), rows = integer(), "
                      "applicable = logical())",
          "sx_ledger <- " + (_r_frame([("part", "text"), ("mode", "text"), ("split", "text"), ("fold", "int"),
                                        ("b", "int"), ("chunk", "int"), ("status", "text"), ("committed", "bool")],
                                       rp.get("ledger") or []) if rp.get("ledger") else
                             "data.frame(part = character(), mode = character(), split = character(), fold = numeric(), "
                             "b = numeric(), chunk = numeric(), status = character(), committed = logical())"),
          "sx_pend_M <- " + _r_frame([("split", "text"), ("row_id", "int"), ("fold", "int")],
                                     rp.get("pending_manifest") or []) + "   # planned, not committed (not replayed)",
          "sx_pend_D <- " + _r_frame([("b", "int"), ("position", "int"), ("row_id", "int"), ("draw_participant", "text"),
                                      ("draw_cluster", "text")], rp.get("pending_draws") or [])
          + "   # planned, not committed",
          "sx_plan_splits <- " + (_r_frame([("split", "text"), ("mode", "text"), ("repeat", "int"), ("rule", "text")],
                                           [dict(x, rule=(rp.get("rules") or {}).get(x["split"], "")) for x in sp])
                                  if sp else "data.frame(split = character(), mode = character(), `repeat` = numeric(), "
                                             "rule = character(), check.names = FALSE)"),
          f"sx_val_cfg <- list(holdout_fraction = {float((rp.get('config') or {}).get('holdout_fraction', 0.2))!r}, "
          f"k = {int((rp.get('config') or {}).get('k', 5))})",
          "sx_alias <- " + ("c(" + ", ".join(f"{a} = {r_str(n)}" for a, n in sorted((rp.get("alias_map") or {}).items()))
                            + ")" if rp.get("alias_map") else "character()"),
          _r_unit_map(rp.get("units"), "recorded"),
          *(["sx_rec_budget <- " + _r_frame([("chunk", "int"), ("remaining", "int"), ("used", "int"), ("denied", "int")],
                                             rp["budget"]) + "   # recorded fit counters of each committed chunk"]
            if rp.get("budget") else []),
          f"sx_app_status <- {r_str(str(meta.get('status', 'complete')))}",
          f"sx_binary <- {'TRUE' if meta.get('binary') else 'FALSE'}",
          f"sx_kind <- {r_str(str(meta.get('metric_kind') or ('binary' if meta.get('binary') else 'gaussian')))}",
          f"sx_target <- {r_str(str(meta.get('target', 'participant')))}",
          "if (sx_binary) sx_schema$performance$cols <- rbind(sx_schema$performance$cols, data.frame(name = c(\"log_loss\", "
          "\"Brier\", \"AUC\"), type = \"num\", flags = \"na tol=tol\", stringsAsFactors = FALSE)) else "
          "sx_schema$performance$cols <- rbind(sx_schema$performance$cols, data.frame(name = c(\"RMSE\", \"MAE\", "
          "\"R2_out_of_sample\"), type = \"num\", flags = \"na tol=tol\", stringsAsFactors = FALSE))",
          "if (sx_kind %in% c(\"count\", \"gamma\")) sx_schema$performance$cols <- rbind(sx_schema$performance$cols, "
          "data.frame(name = if (sx_kind == \"count\") \"mean_poisson_deviance\" else \"mean_gamma_deviance\", "
          "type = \"num\", flags = \"na tol=tol\", stringsAsFactors = FALSE))",
          *([f"sx_classes <- {r_vec([str(c) for c in (meta.get('classes') or [])])}  # analysed classes, declared order",
             "# alpha.7 class-probability kinds: the performance columns of the kind; folds carry no training mean",
             "sx_schema$performance$cols <- rbind(sx_schema$performance$cols[1:4, ], data.frame(name = c(\"log_loss\", "
             "\"Brier_multiclass\", if (sx_kind == \"ordinal\") \"ranked_probability_score\", \"accuracy\"), type = \"num\", "
             "flags = \"na tol=tol\", stringsAsFactors = FALSE))",
             "sx_schema$folds$cols$flags[sx_schema$folds$cols$name == \"train_mean\"] <- \"na tol=tol\""] if cat else []),
          R_REPRO_CHECKS]
    return "\n".join(L) + "\n"


def csv_text(recs: list[dict[str, Any]]) -> str:
    if not recs:
        return ""
    buf = io.StringIO()
    wr = csv.DictWriter(buf, fieldnames=list(dict.fromkeys(k for r in recs for k in r)), lineterminator="\n")
    wr.writeheader()
    wr.writerows(recs)
    return buf.getvalue()
