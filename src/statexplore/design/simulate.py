"""v1.6.0 model-refitting power simulation (workstream H; P01-P03, P06; CONTRACTS.md section 7, WS_POWER_NOTES.md 1).

A declared data-generating process (`DGP`) is simulated replicate by replicate in a DEDICATED R worker; every replicate
is analysed by the EXACT planned analysis the application runs on a dataset of that design:

* `engine = "structured"`: the StructuredModel of workstream E, fitted by the unchanged R body of
  `analysis.mixed_struct.build_script` (no diagnostics / plots) on the replicate's data prepared by the unchanged
  prepare part of `rbridge.codegen.data_load_parts` (codes -> labelled factors, as for an imported file);
* `engine = "gee"`: the inherited GEE route (`analysis.mixed.build`, geepack, robust Wald);
* `engine = "known_cov"`: the separately labelled known-covariance GLS z control (true V; `P01.control.known_cov`).

Pinned (notes 1.1-1.4): draw order per replicate; replicate i uses L'Ecuyer-CMRG stream i (nextRNGStream applied i
times to the seed), independent of batching / scheduling / worker count; failed replicates are counted by reason and
never redrawn; unconditional power = rejections / attempts, conditional = rejections / valid fits; Wilson interval
(Clopper-Pearson at 0 or all rejections); adaptive stopping on precision only (batch 200, min 400, max 5000, Wilson
half-width <= 0.02), evaluated on the contiguous completed prefix; cancellation kills the worker process trees and
keeps completed batches as a PARTIAL result labelled not final; resume only after the header and the last stored
replicate verify.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import threading
import time
from dataclasses import asdict, dataclass, field, replace
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable

from ..core.refusals import Flag, Refused

SCHEMA = "sx-sim-power/1"
RNG_KIND = ["L'Ecuyer-CMRG", "Inversion", "Rejection"]
FAMILIES = ("gaussian", "binomial", "poisson", "nb2", "ordinal")
STRUCTURES = ("two_level", "three_level", "crossed")
FAIL_LIMIT = 0.10                  # > 10 % failed attempts -> p06.excess_failures (no validated recommendation)
RARE_MIN_EVENTS = 1.0              # expected events per cluster (fixed part, both arms) -> p02.rare_outcome
MAX_REPLICATES = 100_000
MAX_ROWS = 200_000
ROW_FIELDS = ["rep", "h1", "h2", "n_obs", "n_units_obs", "status", "singular", "estimate", "p", "reject", "warnings",
              "message"]
ADAPTIVE_LABEL = "fixed-n interval, descriptive under adaptive stopping"
KNOWN_COV_LABEL = "known-covariance GLS z test (control; true variances, not a refitted analysis)"


class SimInputError(ValueError):
    """Invalid simulation input (refused with a reason; never approximated)."""


# ------------------------------------------------------------------------------------------------ specification

@dataclass(frozen=True)
class DGP:
    structure: str = "two_level"
    family: str = "gaussian"
    arms: tuple = (10, 10)                 # units per arm at the assignment level (control, treatment)
    sizes: tuple = (5,)                    # observations per level-2 unit (cycled); unused with a time schedule
    times: tuple = ()                      # occasion schedule (irregular allowed); () = no time variable
    beta: dict = field(default_factory=lambda: {"intercept": 0.0, "trt": 0.0, "time": 0.0, "trt_time": 0.0, "x": 0.0})
    G: tuple = ((0.25,),)                  # level-2 random-effect covariance (intercept[, time slope])
    sigma: float = 1.0                     # Gaussian residual SD
    rho: float = 0.0                       # Gaussian residual AR(1) within a unit
    sites: int = 0                         # three_level: number of sites
    clusters_per_site: int = 0
    assign_level: int = 3                  # three_level: treatment by site (3) or by cluster (2)
    sd3: float = 0.0                       # three_level: site SD
    items: int = 0                         # crossed: items crossed with subjects
    reps: int = 1                          # crossed: replicates per subject x item cell
    sd_item: float = 0.0
    theta: float | None = None             # nb2 size
    thresholds: tuple = ()                 # ordinal cumulative-logit thresholds
    exposure: tuple | None = None          # (lo, hi): exposure ~ U(lo, hi), offset log(exposure)
    covariate: bool = False                # observation-level x ~ N(0, 1)
    attrition: dict = field(default_factory=dict)   # dropout, mar_a, mar_b, intermittent

    def __post_init__(self) -> None:
        b = {"intercept": 0.0, "trt": 0.0, "time": 0.0, "trt_time": 0.0, "x": 0.0}
        bad = set(self.beta or {}) - set(b)
        if bad:
            raise SimInputError(f"unknown fixed effects in beta: {sorted(bad)}")
        b.update(self.beta or {})
        object.__setattr__(self, "beta", b)
        object.__setattr__(self, "attrition", dict(self.attrition or {}))
        for k in ("arms", "sizes", "times", "thresholds"):
            object.__setattr__(self, k, tuple(getattr(self, k) or ()))
        object.__setattr__(self, "G", tuple(tuple(float(x) for x in r) for r in self.G))

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "DGP":
        kw = dict(d)
        for k in ("arms", "sizes", "times", "thresholds"):
            if k in kw and kw[k] is not None:
                kw[k] = tuple(kw[k])
        if "G" in kw:
            kw["G"] = tuple(tuple(float(x) for x in r) for r in kw["G"])
        if kw.get("exposure") is not None:
            kw["exposure"] = tuple(kw["exposure"])
        b = {"intercept": 0.0, "trt": 0.0, "time": 0.0, "trt_time": 0.0, "x": 0.0}
        b.update(kw.get("beta") or {})
        kw["beta"] = b
        kw["attrition"] = dict(kw.get("attrition") or {})
        known = set(DGP.__dataclass_fields__)
        bad = set(kw) - known
        if bad:
            raise SimInputError(f"unknown DGP fields: {sorted(bad)}")
        return DGP(**kw)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for k in ("arms", "sizes", "times", "thresholds"):
            d[k] = list(d[k])
        d["G"] = [list(r) for r in self.G]
        d["exposure"] = list(self.exposure) if self.exposure else None
        return d


@dataclass(frozen=True)
class Analysis:
    engine: str = "structured"             # structured | gee | known_cov
    fixed: tuple = (("trt",),)             # terms as tuples of variable names
    random: tuple = ()                     # ({"group": [...], "nested": bool, "slopes": [...], "correlated": bool}, ...)
    crossed: tuple = ()
    method: str = "REML"
    inference: str = "satterthwaite"       # satterthwaite | kenward_roger | z
    approximation: str = "laplace"         # GLMM: laplace | aghq
    nagq: int = 15
    offset: bool = False                   # count families: offset(log(exposure))
    corstr: str = "exchangeable"           # gee
    target: tuple = ("trt",)               # the tested fixed-effect term
    alpha: float = 0.05
    true_variance: bool = False            # refused in refitted routes (p01.true_variance_in_analysis)
    design_effect: bool = False            # refused (p01.design_effect_substitution)

    def __post_init__(self) -> None:
        object.__setattr__(self, "target", tuple(sorted(self.target)))
        object.__setattr__(self, "fixed", tuple(tuple(t) for t in self.fixed))

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "Analysis":
        kw = {k: v for k, v in d.items() if k not in ("target_r",)}
        kw["fixed"] = tuple(tuple(t) for t in kw.get("fixed", (("trt",),)))
        kw["random"] = tuple(dict(b) for b in kw.get("random", ()))
        kw["crossed"] = tuple(tuple(p) for p in kw.get("crossed", ()))
        t = kw.get("target", ("trt",))
        kw["target"] = tuple(sorted(t.split("*"))) if isinstance(t, str) else tuple(sorted(t))
        bad = set(kw) - set(Analysis.__dataclass_fields__)
        if bad:
            raise SimInputError(f"unknown analysis fields: {sorted(bad)}")
        return Analysis(**kw)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["fixed"] = [list(t) for t in self.fixed]
        d["random"] = [dict(b) for b in self.random]
        d["crossed"] = [list(p) for p in self.crossed]
        d["target"] = list(self.target)
        return d


@dataclass(frozen=True)
class MCSettings:
    mode: str = "adaptive"                 # adaptive | fixed
    replicates: int = 1000                 # fixed mode
    batch: int = 200
    min_reps: int = 400
    max_reps: int = 5000
    half_width: float = 0.02               # Wilson half-width criterion (adaptive)
    conf: float = 0.95
    seed: int = 20261215
    workers: int = 1                       # <= 2 R processes
    stop_when_power: float | None = None   # refused (p06.stop_on_power)
    batch_timeout: float = 3600.0

    def overrides(self) -> dict[str, Any]:
        base = MCSettings()
        return {k: v for k, v in asdict(self).items() if v != getattr(base, k)}


@dataclass(frozen=True)
class SimSpec:
    dgp: DGP
    analysis: Analysis

    def to_dict(self) -> dict[str, Any]:
        return {"dgp": self.dgp.to_dict(), "analysis": self.analysis.to_dict()}

    def design_hash(self) -> str:
        return hashlib.sha256(json.dumps(self.to_dict(), sort_keys=True).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ validation

def _pos_int(v: Any, name: str, lo: int = 1, hi: int = 100_000) -> int:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v or not lo <= int(v) <= hi:
        raise SimInputError(f"{name} must be a whole number from {lo} to {hi} (got {v!r}).")
    return int(v)


def _fin(v: Any, name: str, lo: float = -math.inf, hi: float = math.inf, open_lo: bool = False) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < lo or v > hi \
            or (open_lo and v == lo):
        raise SimInputError(f"{name} must be a finite number in {'(' if open_lo else '['}{lo}, {hi}] (got {v!r}).")
    return float(v)


def design_frame(g: DGP) -> dict[str, list]:
    """The deterministic design (identical in every replicate), rows in the pinned order."""
    cols: dict[str, list] = {"unit": [], "occ": [], "trt": [], "time": [], "site": [], "item": []}
    times = list(g.times)
    if g.structure == "two_level":
        J = sum(g.arms)
        arm = [0] * g.arms[0] + [1] * g.arms[1]
        m = [len(times)] * J if times else [g.sizes[j % len(g.sizes)] for j in range(J)]
        for j in range(J):
            for t in range(m[j]):
                cols["unit"].append(j + 1); cols["occ"].append(t + 1); cols["trt"].append(arm[j])
                cols["time"].append(times[t] if times else 0.0); cols["site"].append(0); cols["item"].append(0)
    elif g.structure == "three_level":
        K, C = g.sites, g.clusters_per_site
        J = K * C
        m = [g.sizes[j % len(g.sizes)] for j in range(J)]
        arm_units = [0] * g.arms[0] + [1] * g.arms[1]
        for j in range(J):
            site = j // C + 1
            trt = arm_units[site - 1] if g.assign_level == 3 else arm_units[j]
            for i in range(m[j]):
                cols["unit"].append(j + 1); cols["occ"].append(i + 1); cols["trt"].append(trt)
                cols["time"].append(0.0); cols["site"].append(site); cols["item"].append(0)
    else:
        S = sum(g.arms)
        arm = [0] * g.arms[0] + [1] * g.arms[1]
        for s in range(S):
            for b in range(g.items):
                for _r in range(g.reps):
                    cols["unit"].append(s + 1); cols["occ"].append(1); cols["trt"].append(arm[s])
                    cols["time"].append(0.0); cols["site"].append(0); cols["item"].append(b + 1)
    return cols


def validate(spec: SimSpec, settings: MCSettings | None = None) -> list[Flag]:
    """Every pre-run rule: input domain (SimInputError) and the roster refusals (Refused)."""
    g, a = spec.dgp, spec.analysis
    flags: list[Flag] = []
    if a.design_effect:
        raise Refused("p01.design_effect_substitution", "requested as the analysis of the simulated replicates")
    if a.true_variance and a.engine != "known_cov":
        raise Refused("p01.true_variance_in_analysis", f"engine {a.engine!r} refits the model")
    if settings is not None:
        if settings.stop_when_power is not None:
            raise Refused("p06.stop_on_power", f"stop when power reaches {settings.stop_when_power!r}")
        if not 1 <= int(settings.workers) <= 2:
            raise Refused("p06.too_many_processes", f"{settings.workers} requested")
        if settings.mode not in ("adaptive", "fixed"):
            raise SimInputError("mode must be 'adaptive' or 'fixed'.")
        _pos_int(settings.batch, "Batch size", 1, 10_000)
        if settings.mode == "fixed":
            _pos_int(settings.replicates, "Replicates", 1, MAX_REPLICATES)
        else:
            lo = _pos_int(settings.min_reps, "Minimum replicates", 1, MAX_REPLICATES)
            hi = _pos_int(settings.max_reps, "Maximum replicates", 1, MAX_REPLICATES)
            if lo > hi:
                raise SimInputError("The minimum number of replicates exceeds the maximum.")
            _fin(settings.half_width, "Half-width criterion", 0.0, 0.5, open_lo=True)
        _fin(settings.conf, "Confidence", 0.5, 0.9999)
        _pos_int(settings.seed, "Seed", 1, 2 ** 31 - 1)
    if g.structure not in STRUCTURES:
        raise SimInputError(f"structure must be one of {STRUCTURES}.")
    if g.family not in FAMILIES:
        raise SimInputError(f"family must be one of {FAMILIES}.")
    if len(g.arms) != 2:
        raise SimInputError("Two arms (control, treatment) are declared.")
    for k, v in enumerate(g.arms):
        _pos_int(v, f"Units in arm {k}", 1, 10_000)
    for s in g.sizes:
        _pos_int(s, "Cluster size", 1, 10_000)
    if g.times:
        if len(g.times) < 2 or len(set(g.times)) != len(g.times):
            raise SimInputError("A time schedule needs at least 2 distinct occasions.")
        for t in g.times:
            _fin(t, "Time", -1e6, 1e6)
        if g.structure != "two_level":
            raise SimInputError("Time schedules are supported for the two-level structure.")
    q = len(g.G)
    if q not in (1, 2) or any(len(r) != q for r in g.G):
        raise SimInputError("G must be 1 x 1 (random intercept) or 2 x 2 (intercept and time slope).")
    import numpy as np

    Gm = np.array(g.G, dtype=float)
    if not np.all(np.isfinite(Gm)) or not np.allclose(Gm, Gm.T) or np.linalg.eigvalsh(Gm).min() <= 0:
        raise SimInputError("G must be symmetric positive definite (declare a positive slope variance or use q = 1).")
    if q == 2 and not g.times:
        raise SimInputError("A random time slope needs a time schedule.")
    for k, v in g.beta.items():
        _fin(v, f"beta[{k}]", -50, 50)
    if g.family == "gaussian":
        _fin(g.sigma, "Residual SD", 0.0, 1e6, open_lo=True)
        _fin(g.rho, "Residual AR(1) correlation", -0.99, 0.99)
    elif g.rho:
        raise SimInputError("A residual AR(1) correlation is declared for Gaussian outcomes only.")
    if g.family == "nb2":
        _fin(g.theta, "NB2 theta", 0.0, 1e6, open_lo=True)
    if g.family == "ordinal":
        th = list(g.thresholds)
        if len(th) < 1 or any(b <= a_ for a_, b in zip(th, th[1:])):
            raise SimInputError("Ordinal thresholds must be strictly increasing (at least one).")
    if g.exposure is not None:
        if g.family not in ("poisson", "nb2"):
            raise SimInputError("An exposure offset is declared for count families only.")
        lo, hi = g.exposure
        _fin(lo, "Exposure minimum", 0.0, 1e6, open_lo=True)
        _fin(hi, "Exposure maximum", lo, 1e6)
    if g.structure == "three_level":
        _pos_int(g.sites, "Sites", 2, 10_000)
        _pos_int(g.clusters_per_site, "Clusters per site", 1, 10_000)
        _fin(g.sd3, "Site SD", 0.0, 1e6)
        units = g.sites if g.assign_level == 3 else g.sites * g.clusters_per_site
        if g.assign_level not in (2, 3) or sum(g.arms) != units:
            raise SimInputError(f"The arms must split the {units} units of the assignment level.")
    if g.structure == "crossed":
        _pos_int(g.items, "Items", 2, 10_000)
        _pos_int(g.reps, "Replicates per cell", 1, 100)
        _fin(g.sd_item, "Item SD", 0.0, 1e6)
    at = g.attrition or {}
    bad = set(at) - {"dropout", "mar_a", "mar_b", "intermittent"}
    if bad:
        raise SimInputError(f"unknown attrition fields: {sorted(bad)}")
    _fin(at.get("dropout", 0.0), "Dropout hazard", 0.0, 0.95)
    _fin(at.get("intermittent", 0.0), "Intermittent missingness", 0.0, 0.95)
    if ("mar_a" in at) != ("mar_b" in at):
        raise SimInputError("A MAR dropout model needs both mar_a and mar_b.")
    if "mar_a" in at:
        _fin(at["mar_a"], "MAR intercept", -20, 20); _fin(at["mar_b"], "MAR slope", -20, 20)
        if g.family == "ordinal":
            raise SimInputError("MAR dropout on the previous outcome is declared for Gaussian, binary and count outcomes.")
    n = len(design_frame(g)["unit"])
    if n > MAX_ROWS:
        raise SimInputError(f"The design has {n} rows per replicate (limit {MAX_ROWS}).")
    # analysis
    if a.engine not in ("structured", "gee", "known_cov"):
        raise SimInputError("engine must be structured, gee or known_cov.")
    _fin(a.alpha, "alpha", 0.0, 0.5, open_lo=True)
    names = set(variables(g))
    for t in a.fixed:
        if not t or any(v not in names for v in t):
            raise SimInputError(f"fixed term {t!r} names an undeclared variable")
    if a.target not in {tuple(sorted(t)) for t in a.fixed}:
        raise SimInputError(f"the tested term {'*'.join(a.target)} is not a fixed term of the planned analysis")
    if a.engine == "known_cov":
        if g.family != "gaussian":
            raise Refused("p01.known_cov_family", g.family)
        if g.structure != "two_level" or g.rho:
            raise SimInputError("The known-covariance control is implemented for the two-level design with independent "
                                "residuals.")
    if a.engine == "gee" and (g.family not in ("binomial", "gaussian") or g.structure != "two_level"):
        raise SimInputError("The GEE route (inherited) covers binary and Gaussian outcomes of a two-level design.")
    if a.engine == "structured":
        if not a.random:
            raise SimInputError("The planned mixed model needs at least one random-effect block.")
        if g.family == "gaussian" and a.inference not in ("satterthwaite", "kenward_roger", "z"):
            raise SimInputError("Gaussian inference: satterthwaite, kenward_roger or z.")
        if g.family != "gaussian" and a.approximation not in ("laplace", "aghq"):
            raise SimInputError("GLMM approximation: laplace or aghq.")
        if a.offset and g.exposure is None:
            raise SimInputError("The offset needs a declared exposure.")
    _rare_check(g)
    return flags


def expected_events(g: DGP) -> list[float]:
    """Expected events per cluster under the fixed part (random effects at 0, covariate 0, first occasion, mean
    exposure) for each arm: binomial n p, counts n mu (Pinned rule 1.3)."""
    if g.family not in ("binomial", "poisson", "nb2"):
        return []
    b = g.beta
    t0 = g.times[0] if g.times else 0.0
    size = len(g.times) if g.times else min(g.sizes)
    if g.structure == "crossed":
        size = g.items * g.reps
    out = []
    for trt in (0, 1):
        eta = b["intercept"] + b["trt"] * trt + b["time"] * t0 + b["trt_time"] * trt * t0
        if g.family == "binomial":
            mu = 1 / (1 + math.exp(-eta))
        else:
            mu = math.exp(eta) * (((g.exposure[0] + g.exposure[1]) / 2) if g.exposure else 1.0)
        out.append(size * mu)
    return out


def _rare_check(g: DGP) -> None:
    ev = expected_events(g)
    if ev and min(ev) < RARE_MIN_EVENTS:
        raise Refused("p02.rare_outcome", "expected events per cluster " + ", ".join(f"{e:.3g}" for e in ev)
                      + f" (control, treatment) below {RARE_MIN_EVENTS:g}")


# ------------------------------------------------------------------------------------------------ template dataset

def variables(g: DGP) -> list[str]:
    v = ["y", "trt"]
    if g.times:
        v.append("time")
    if g.covariate:
        v.append("x")
    if g.exposure is not None:
        v.append("exposure")
    v += {"two_level": ["cluster"], "three_level": ["site", "cluster"], "crossed": ["subject", "item"]}[g.structure]
    return v


def template_frame(g: DGP):
    """A dataset of the design with placeholder outcomes (every outcome category present): it carries the variable
    types and category levels the application uses; its outcome values are never analysed."""
    import pandas as pd

    d = design_frame(g)
    n = len(d["unit"])
    if g.family == "binomial":
        y = [i % 2 for i in range(n)]
    elif g.family == "ordinal":
        y = [1 + i % (len(g.thresholds) + 1) for i in range(n)]
    elif g.family in ("poisson", "nb2"):
        y = [i % 7 for i in range(n)]
    else:
        y = [((i * 7919) % 1000) / 100.0 for i in range(n)]
    f = {"y": y, "trt": d["trt"]}
    if g.times:
        f["time"] = d["time"]
    if g.covariate:
        f["x"] = [((i * 104729) % 1000) / 500.0 - 1 for i in range(n)]
    if g.exposure is not None:
        f["exposure"] = [g.exposure[0] + (g.exposure[1] - g.exposure[0]) * ((i * 31) % 100) / 99 for i in range(n)]
    if g.structure == "two_level":
        f["cluster"] = d["unit"]
    elif g.structure == "three_level":
        f["site"] = d["site"]; f["cluster"] = d["unit"]
    else:
        f["subject"] = d["unit"]; f["item"] = d["item"]
    return pd.DataFrame(f)


def template_dataset(g: DGP, folder: Path):
    from ..core.importers import import_file

    folder.mkdir(parents=True, exist_ok=True)
    p = folder / "design_template.csv"
    p.write_bytes(template_frame(g).to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    cat = {"cluster", "site", "subject", "item"}
    for c in variables(g):
        if c in cat:
            ds.set_variable_field(c, "measure", "nominal")
        elif c == "y" and g.family == "binomial":
            ds.set_variable_field(c, "measure", "nominal")
        elif c == "y" and g.family == "ordinal":
            ds.set_variable_field(c, "measure", "ordinal")
        else:
            ds.set_variable_field(c, "measure", "continuous")
    return ds


# ------------------------------------------------------------------------------------------------ planned analysis

def structured_model(spec: SimSpec):
    from ..analysis import model_builder as MB

    g, a = spec.dgp, spec.analysis
    fam = g.family
    fixed = [MB.term(*(MB.Tok(v) for v in t)) for t in a.fixed]
    rnd = []
    for b in a.random:
        path = tuple(b["group"])
        kw = dict(intercept=bool(b.get("intercept", True)), slopes=tuple(MB.Tok(s) for s in b.get("slopes", ())),
                  correlated=bool(b.get("correlated", True)))
        if b.get("nested") and len(path) > 1:
            rnd += [MB.RandomBlock(path[:k], **kw) for k in range(1, len(path) + 1)]
        else:
            rnd.append(MB.RandomBlock(path, **kw))
    opts: dict[str, Any] = {"family": fam, "crossed": tuple(tuple(p) for p in a.crossed)}
    if fam == "gaussian":
        opts.update(method=a.method, inference=a.inference)
    else:
        opts.update(method="ML", inference="z", approximation=a.approximation, nagq=a.nagq)
        if fam == "binomial":
            opts["event"] = 1
        if a.offset:
            opts["offset"] = "exposure"
    return MB.StructuredModel(outcome="y", fixed=tuple(fixed), random=tuple(rnd), **opts)


@dataclass
class Prepared:
    spec: SimSpec
    analysis_r: str              # function(dat) -> sx_result of the planned analysis
    prepare_r: str               # function(sx_raw) -> dat (the application's data preparation)
    raw_cols: list[tuple[str, str]]   # (alias, design variable)
    target_key: str              # structured: column id; gee: R term name
    target_label: str
    packages: list[str]
    flags: list[Flag]
    label: str

    def analysis_sha(self) -> str:
        return hashlib.sha256((self.prepare_r + "\n" + self.analysis_r).encode()).hexdigest()


def _wrap(body: str, args: str, ret: str) -> str:
    return f"function({args}) {{\n{body}\n{ret}\n}}"


def prepare(spec: SimSpec, workdir: str | Path) -> Prepared:
    """Build the planned analysis exactly as the application would for a dataset of this design."""
    from ..analysis import mixed_struct as MS
    from ..rbridge.codegen import alias, data_load_parts

    workdir = Path(workdir)
    g, a = spec.dgp, spec.analysis
    ds = template_dataset(g, workdir)
    _read, prep = data_load_parts(ds, (workdir / "design_template.csv").as_posix())
    raw_cols = [(v.alias, v.name) for v in ds.variables.values()]
    prepare_r = _wrap(prep, "sx_raw", "dat")
    flags: list[Flag] = []
    if a.engine == "structured":
        m = structured_model(spec)
        o = MS.StructOptions(diagnostics=False, plots=False, influence=False)
        m, des, flags = MS.validate(ds, m, o)
        tid = "fx:" + "*".join(sorted(a.target))
        idx = [i for i, t in enumerate(des.term_ids) if t == tid]
        if len(idx) != 1:
            raise SimInputError(f"the tested term {tid} does not map to exactly one design column")
        target_key = des.columns[idx[0]]
        body = MS.build_script(ds, m, des, o)
        assert body.rstrip().endswith("sx_result <- sx_main()")
        analysis_r = _wrap(body, "dat", "sx_result")
        eng = m.selected_engine()
        pk = MS.ENGINE_PACKAGES[eng] + (["pbkrtest"] if m.inference == "kenward_roger" else []) + \
            (["detectseparation"] if m.family == "binomial" else [])
        label = f"{MS.MB.FAMILY_TEXT[m.family]} ({m.approximation_label()}); test: " + (
            "t with Satterthwaite df" if m.inference == "satterthwaite" else
            "t with Kenward-Roger df" if m.inference == "kenward_roger" else "Wald z")
    elif a.engine == "gee":
        from ..analysis import mixed as MX

        fixed_vars = sorted({v for t in a.fixed for v in t})
        s = MX.MixedSpec(outcome="y", id="cluster", predictors=[v for v in fixed_vars if v != "time"],
                         time="time" if "time" in fixed_vars else None, family=g.family if g.family == "binomial" else "gaussian",
                         estimator="gee", gee_corstr=a.corstr, event=1 if g.family == "binomial" else None, random="none",
                         interactions="time" if ("time", "trt") in {tuple(sorted(t)) for t in a.fixed} else "none")
        body = MX.build(ds, s, [], helpers=True)
        analysis_r = _wrap(body, "dat", "sx_result")
        target_key = ":".join(alias(ds.var(v).alias) for v in a.target)
        pk = ["geepack"]
        label = f"GEE ({a.corstr} working correlation), robust Wald chi-square"
    else:
        analysis_r = ""
        target_key = ":".join(a.target)
        pk = []
        label = KNOWN_COV_LABEL
    return Prepared(spec, analysis_r, prepare_r, raw_cols, target_key, "*".join(a.target), pk, flags, label)


# ------------------------------------------------------------------------------------------------ R batch script

def _h(x: Any) -> str:
    """Exact R literal of a double (C99 hexadecimal float; R parses it without decimal rounding)."""
    f = float(x)
    if not math.isfinite(f):
        raise SimInputError("non-finite constant")
    return f"({f.hex()})"


def _rv(xs) -> str:
    return "c(" + ", ".join(_h(x) for x in xs) + ")"


def generator_r(g: DGP) -> str:
    """R function sx_pw_gen(): one replicate's random part in the pinned draw order (notes 1.1). Uses the design
    vectors sx_pw_des$unit / occ / trt / time / site / item."""
    r_num = _h

    b = g.beta
    q = len(g.G)
    at = g.attrition or {}
    L = ["sx_pw_gen <- function() {",
         "  D <- sx_pw_des; N <- length(D$unit)",
         f"  G <- matrix({_rv([x for r in g.G for x in r])}, {q}L, {q}L, byrow = TRUE)"]
    if g.structure == "three_level":
        L.append(f"  v3 <- stats::rnorm({g.sites}L) * {r_num(g.sd3)}")
    J = sum(g.arms) if g.structure != "three_level" else g.sites * g.clusters_per_site
    L.append(f"  U <- matrix(stats::rnorm({J}L * {q}L), {J}L, {q}L) %*% chol(G)")
    if g.structure == "crossed":
        L.append(f"  w <- stats::rnorm({g.items}L) * {r_num(g.sd_item)}")
    L.append("  x <- " + ("stats::rnorm(N)" if g.covariate else "rep(0, N)"))
    L.append("  ex <- " + (f"stats::runif(N, {r_num(g.exposure[0])}, {r_num(g.exposure[1])})" if g.exposure else "rep(1, N)"))
    eta = (f"{r_num(b['intercept'])} + {r_num(b['trt'])} * D$trt + {r_num(b['time'])} * D$time + "
           f"{r_num(b['trt_time'])} * D$trt * D$time + {r_num(b['x'])} * x + U[D$unit, 1]")
    if q == 2:
        eta += " + U[D$unit, 2] * D$time"
    if g.structure == "three_level":
        eta += " + v3[D$site]"
    if g.structure == "crossed":
        eta += " + w[D$item]"
    L.append(f"  eta <- {eta}")
    lo = "log(ex)" if g.exposure else "0"
    if g.family == "gaussian":
        L += ["  z <- stats::rnorm(N)",
              f"  sg <- {r_num(g.sigma)}; rho <- {r_num(g.rho)}",
              "  e <- sg * z",
              "  if (rho != 0) for (r in seq_len(N)) if (D$occ[r] > 1) e[r] <- rho * e[r - 1] + sg * sqrt(1 - rho^2) * z[r]",
              "  y <- eta + e"]
    elif g.family == "binomial":
        L.append("  y <- stats::rbinom(N, 1L, stats::plogis(eta))")
    elif g.family == "poisson":
        L.append(f"  y <- stats::rpois(N, exp(eta + {lo}))")
    elif g.family == "nb2":
        L.append(f"  y <- stats::rnbinom(N, size = {r_num(g.theta)}, mu = exp(eta + {lo}))")
    else:
        L += ["  ys <- eta + stats::qlogis(stats::runif(N))",
              f"  tau <- {_rv(g.thresholds)}",
              "  y <- 1L + as.integer(rowSums(outer(ys, tau, \">\")))"]
    mar = "mar_a" in at
    L += ["  ud <- stats::runif(N); ui <- stats::runif(N)",
          f"  h <- {r_num(at.get('dropout', 0.0))}; pint <- {r_num(at.get('intermittent', 0.0))}",
          "  miss <- logical(N); gone <- FALSE",
          "  for (r in seq_len(N)) {",
          "    if (D$occ[r] == 1L) { gone <- FALSE; next }",
          "    if (!gone) {",
          ("      hr <- stats::plogis(" + r_num(at.get("mar_a", 0.0)) + " + " + r_num(at.get("mar_b", 0.0))
           + " * y[r - 1L])" if mar else "      hr <- h"),
          "      if (ud[r] < hr) gone <- TRUE",
          "    }",
          "    miss[r] <- gone || ui[r] < pint",
          "  }",
          "  y[miss] <- NA",
          "  list(y = y, x = x, exposure = ex)",
          "}"]
    return "\n".join(L)


def _known_cov_r(spec: SimSpec) -> str:
    """Known-covariance GLS z test on the observed rows with the TRUE V (control route P01.control.known_cov)."""
    r_num = _h

    g, a = spec.dgp, spec.analysis
    q = len(g.G)
    rhs = " + ".join(":".join(t) for t in a.fixed)
    from itertools import permutations

    tgt = "c(" + ", ".join(repr(":".join(p)) for p in permutations(a.target)) + ")"
    return "\n".join([
        "sx_pw_known <- function(gen) {",
        "  D <- sx_pw_des; ok <- !is.na(gen$y)",
        "  fr <- data.frame(trt = D$trt, time = D$time, x = gen$x)[ok, , drop = FALSE]",
        f"  X <- stats::model.matrix(~ {rhs}, fr); y <- gen$y[ok]; u <- D$unit[ok]",
        f"  G <- matrix({_rv([x for r in g.G for x in r])}, {q}L, {q}L, byrow = TRUE)",
        "  Z <- if (" + str(q) + "L == 2L) cbind(1, D$time[ok]) else matrix(1, sum(ok), 1L)",
        "  same <- outer(u, u, \"==\")",
        f"  V <- (Z %*% G %*% t(Z)) * same + diag({r_num(g.sigma)}^2, sum(ok))",
        "  Vi <- solve(V); C <- solve(t(X) %*% Vi %*% X); b <- C %*% t(X) %*% Vi %*% y",
        f"  k <- match({tgt}, colnames(X)); k <- k[!is.na(k)][1]; est <- b[k]; se <- sqrt(C[k, k])",
        "  list(estimate = est, p = 2 * stats::pnorm(abs(est / se), lower.tail = FALSE))",
        "}"])


def batch_script(prep: Prepared, seed: int, first: int, last: int) -> str:
    """One self-contained request: replicates first..last (inclusive) on their own streams."""
    from ..rbridge.codegen import R_HELPERS, r_str

    spec = prep.spec
    g, a = spec.dgp, spec.analysis
    d = design_frame(g)
    des = ["sx_pw_des <- list(" + ", ".join(f"{k} = {_rv(d[k])}" for k in ("unit", "occ", "trt", "time", "site", "item"))
           + ")", "sx_pw_des$unit <- as.integer(sx_pw_des$unit); sx_pw_des$occ <- as.integer(sx_pw_des$occ)"]
    raw = {"y": "gen$y", "trt": "D$trt", "time": "D$time", "x": "gen$x", "exposure": "gen$exposure",
           "cluster": "D$unit", "subject": "D$unit", "site": "D$site", "item": "D$item"}
    raw_df = ("sx_pw_raw <- function(gen) { D <- sx_pw_des; data.frame("
              + ", ".join(f"{al} = {raw[v]}" for al, v in prep.raw_cols) + ", check.names = FALSE) }")
    L = [R_HELPERS, *des, generator_r(g), raw_df]
    if a.engine == "known_cov":
        L.append(_known_cov_r(spec))
    else:
        L += [f"sx_pw_prepare <- {prep.prepare_r}", f"sx_pw_analysis <- {prep.analysis_r}"]
    L.append(f"sx_pw_target <- {r_str(prep.target_key)}; sx_pw_alpha <- {a.alpha!r}")
    L.append(f"sx_pw_engine <- {r_str(a.engine)}")
    L.append(_CLASSIFY_R)
    L += [
        f"RNGkind(\"L'Ecuyer-CMRG\", \"Inversion\", \"Rejection\"); set.seed({int(seed)}L)",
        "sx_pw_s <- .Random.seed",
        f"for (sx_pw_k in seq_len({int(first)}L - 1L)) sx_pw_s <- parallel::nextRNGStream(sx_pw_s)",
        f"sx_pw_rows <- vector(\"list\", {int(last) - int(first) + 1}L)",
        f"for (sx_pw_i in {int(first)}L:{int(last)}L) {{",
        "  sx_pw_s <- parallel::nextRNGStream(sx_pw_s)",
        "  assign(\".Random.seed\", sx_pw_s, envir = globalenv())",
        f"  sx_pw_rows[[sx_pw_i - {int(first)}L + 1L]] <- sx_pw_one(sx_pw_i)",
        "}",
        "sx_result <- list(rows = sx_pw_rows, rng = I(RNGkind()))",
    ]
    return "\n".join(L) + "\n"


_CLASSIFY_R = r"""
sx_pw_fmt <- function(v) if (length(v) != 1 || is.na(v)) NA_character_ else sprintf("%.17g", v)
sx_pw_one <- function(i) {
  gen <- sx_pw_gen(); y <- gen$y
  ids <- list(rep = i, h1 = sx_pw_fmt(sum(y, na.rm = TRUE)), h2 = sx_pw_fmt(sum(y * seq_along(y), na.rm = TRUE)),
              n_obs = sum(!is.na(y)), n_units_obs = length(unique(sx_pw_des$unit[!is.na(y)])))
  warns <- character()
  res <- tryCatch(withCallingHandlers({
    if (sx_pw_engine == "known_cov") sx_pw_known(gen) else sx_pw_analysis(sx_pw_prepare(sx_pw_raw(gen)))
  }, warning = function(w) { warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning") }),
  error = function(e) e)
  out <- c(ids, list(status = "valid", singular = FALSE, estimate = NA_character_, p = NA_character_, reject = 0L,
                     warnings = length(warns), message = if (length(warns)) substr(warns[1], 1, 300) else ""))
  fail <- function(st, msg = "") { out$status <- st; out$singular <- NA; if (nzchar(msg)) out$message <- substr(msg, 1, 300); out }
  if (inherits(res, "error")) return(fail("failed:error", conditionMessage(res)))
  if (sx_pw_engine == "known_cov") { est <- res$estimate; p <- res$p }
  else {
    if (is.list(res$refusal)) return(fail(paste0("failed:refused:", res$refusal$id), as.character(res$refusal$detail)))
    tn <- if (sx_pw_engine == "gee") "Coefficients (population-average)" else "Fixed effects"
    tab <- NULL; for (t in res$tables) if (identical(t$name, tn)) tab <- t
    if (is.null(tab)) return(fail("failed:error", "no coefficient table"))
    key <- if (sx_pw_engine == "gee") tab$data$term else tab$data$column_id
    k <- which(as.character(key) == sx_pw_target)
    if (length(k) != 1) return(fail("failed:nonestimable", "tested term not in the table"))
    est <- as.numeric(tab$data$estimate[k]); p <- as.numeric(tab$data$p[k])
    chk <- as.character(unlist(res$checks))
    out$singular <- any(grepl("[l02.singular]", chk, fixed = TRUE))
    if (any(grepl("[l04.nb2.poisson_boundary]", chk, fixed = TRUE))) return(fail("failed:refused:l04.nb2.poisson_boundary"))
    if (sx_pw_engine == "structured" && !isTRUE(res$values$conv$converged))
      return(fail("failed:nonconvergence", paste(c(as.character(unlist(res$values$conv$messages)), ""), collapse = "; ")))
  }
  if (length(p) != 1 || !is.finite(p)) return(fail("failed:nonestimable", "target p not finite"))
  out$estimate <- sx_pw_fmt(est); out$p <- sx_pw_fmt(p); out$reject <- as.integer(p < sx_pw_alpha)
  out
}
"""


# ------------------------------------------------------------------------------------------------ MC summaries

def _z(conf: float) -> float:
    from statistics import NormalDist

    return NormalDist().inv_cdf(1 - (1 - conf) / 2)


def wilson(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 1.0)
    z = _z(conf)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z / den * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, c - h), min(1.0, c + h))


def wilson_half_width(k: int, n: int, conf: float = 0.95) -> float:
    lo, hi = wilson(k, n, conf)
    return (hi - lo) / 2


def clopper_pearson(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    from scipy.stats import beta

    a = 1 - conf
    lo = 0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k))
    return (lo, hi)


def interval(k: int, n: int, conf: float = 0.95) -> dict[str, Any]:
    """Pinned MC interval: Wilson; Clopper-Pearson when 0 or all replicates reject (zero successes keep a width)."""
    if n <= 0:
        return {"low": None, "high": None, "method": "none (no replicates)"}
    if k in (0, n):
        lo, hi = clopper_pearson(k, n, conf)
        return {"low": lo, "high": hi, "method": "Clopper-Pearson (exact binomial; 0 or all rejections)"}
    lo, hi = wilson(k, n, conf)
    return {"low": lo, "high": hi, "method": "Wilson score"}


def adaptive_stop(k: int, n: int, s: MCSettings) -> bool:
    """D17 precision rule (the only stopping rule): after a completed batch, n >= min and the Wilson half-width of the
    unconditional power <= the criterion, or n >= max. It never looks at the power value relative to a target."""
    if n >= s.max_reps:
        return True
    return n >= s.min_reps and wilson_half_width(k, n, s.conf) <= s.half_width


def plan_batches(s: MCSettings) -> list[tuple[int, int]]:
    total = s.replicates if s.mode == "fixed" else s.max_reps
    out, a = [], 1
    while a <= total:
        b = min(total, a + s.batch - 1)
        out.append((a, b))
        a = b + 1
    return out


def summarize(rows: list[dict[str, Any]], s: MCSettings, a: Analysis) -> dict[str, Any]:
    n = len(rows)
    valid = [r for r in rows if r["status"] == "valid"]
    rej = sum(int(r["reject"]) for r in valid)
    fails: dict[str, int] = {}
    for r in rows:
        if r["status"] != "valid":
            fails[r["status"]] = fails.get(r["status"], 0) + 1
    unc = rej / n if n else None
    cond = rej / len(valid) if valid else None
    label = ADAPTIVE_LABEL if s.mode == "adaptive" else "fixed-n interval"
    out = {
        "attempts": n, "valid": len(valid), "failed": n - len(valid), "failures_by_reason": fails,
        "singular": sum(1 for r in valid if str(r.get("singular")) in ("True", "TRUE", "1", "true")),
        "rejections": rej,
        "power_unconditional": unc, "power_conditional": cond,
        "interval_unconditional": dict(interval(rej, n, s.conf), label=label) if n else None,
        "interval_conditional": dict(interval(rej, len(valid), s.conf), label=label) if valid else None,
        "mcse_unconditional": math.sqrt(unc * (1 - unc) / n) if n else None,
        "half_width": wilson_half_width(rej, n, s.conf) if n else None,
        "failure_rate": (n - len(valid)) / n if n else None,
        "labels": {"power_unconditional": "rejections / attempts (failed replicates count as non-rejections)",
                   "power_conditional": "rejections / valid fits (conditional on a valid fit)"},
        "warnings_total": sum(int(r.get("warnings") or 0) for r in rows),
        "mean_obs": sum(int(r["n_obs"]) for r in rows) / n if n else None,
        "mean_units_obs": sum(int(r["n_units_obs"]) for r in rows) / n if n else None,
    }
    return out


# ------------------------------------------------------------------------------------------------ engine

@dataclass
class SimResult:
    status: str                       # complete | partial | failed
    final: bool
    spec: dict[str, Any]
    settings: dict[str, Any]
    summary: dict[str, Any]
    rows: list[dict[str, Any]]
    flags: list[dict[str, Any]]
    info: dict[str, Any]
    messages: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _cell(v: Any) -> str:
    if v is None:
        return "NA"
    if isinstance(v, list):
        return _cell(v[0]) if v else "NA"
    if isinstance(v, bool):
        return "1" if v else "0"
    return str(v)


def _row(r: dict[str, Any], fields: list[str] | None = None) -> dict[str, Any]:
    out = {k: _cell(r.get(k)) for k in (fields or ROW_FIELDS)}
    if "singular" in out:
        out["singular"] = {"True": "1", "False": "0", "TRUE": "1", "FALSE": "0", "1": "1", "0": "0"}.get(out["singular"], "NA")
    return out


def _versions(worker, packages: list[str]) -> dict[str, Any]:
    v = worker.request("versions", {"packages": packages + ["parallel"]}).result or {}
    return {"r_version": v.get("r_version"), "packages": v.get("packages")}


def read_journal(path: str | Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    p = Path(path)
    head = json.loads(Path(str(p) + ".json").read_text(encoding="utf-8"))
    with p.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return head, rows


@dataclass
class Job:
    """What the generic engine runs: `script(first, last)` returns one self-contained R request whose sx_result$rows
    are the replicates first..last; `success(row)` is the counted event (rejection / recovery)."""
    header: dict[str, Any]           # identity of the run (versions are added by the engine)
    packages: list[str]
    script: Callable[[int, int], str]
    fields: list[str]
    success: Callable[[dict[str, Any]], int]


@dataclass
class Execution:
    status: str
    stop_reason: str
    rows: list[dict[str, Any]]
    header: dict[str, Any]
    info: dict[str, Any]
    messages: list[str]


def execute(job: Job, s: MCSettings, *, progress: Callable[[dict[str, Any]], None] | None = None,
            cancel: threading.Event | None = None, journal: str | Path | None = None, resume: bool = False,
            rscript: str | None = None, worker_factory: Callable[[], Any] | None = None,
            stop_after_batches: int | None = None) -> Execution:
    """The batch engine (P06): dedicated R worker(s) (at most 2), batches in index order, precision stopping on the
    contiguous completed prefix, journal + verified resume, cancellation that kills the process trees at once."""
    cancel = cancel or threading.Event()
    from ..rbridge.worker import REngineError, RScriptError, RWorker

    make = worker_factory or (lambda: RWorker(rscript))
    batches = plan_batches(s)
    t0 = time.monotonic()
    rows: list[dict[str, Any]] = []
    messages: list[str] = []
    w0 = make()
    w0.start()
    try:
        versions = _versions(w0, job.packages)
    except Exception:
        w0.stop()
        raise
    head = dict(job.header, versions=versions, seed=s.seed, rng_kind=RNG_KIND, batch=s.batch)
    done_batches = 0
    if journal is not None and resume and Path(journal).is_file():
        old, jrows = read_journal(journal)
        if old != head:
            w0.stop()
            diff = sorted(k for k in set(old) | set(head) if old.get(k) != head.get(k))
            raise Refused("p06.resume_mismatch", "header differs in " + ", ".join(diff))
        if len(jrows) % s.batch and len(jrows) != sum(b - a + 1 for a, b in batches):
            w0.stop()
            raise Refused("p06.resume_mismatch", "the journal does not end at a batch boundary")
        if jrows:
            last = int(jrows[-1]["rep"])
            try:
                chk = w0.run(job.script(last, last), packages=job.packages, timeout=s.batch_timeout, isolate=True).result
            except (RScriptError, REngineError) as e:
                w0.stop()
                raise Refused("p06.resume_mismatch", f"verification replicate failed: {e}") from None
            again = _row(chk["rows"][0] if isinstance(chk["rows"], list) else chk["rows"], job.fields)
            if again != jrows[-1]:
                w0.stop()
                raise Refused("p06.resume_mismatch", f"replicate {last} recomputed differently")
        rows = jrows
        done_batches = sum(1 for a, b in batches if b <= len(rows))
        messages.append(f"Resumed after {len(rows)} verified replicates (last replicate recomputed identically).")
    elif journal is not None:
        Path(str(journal) + ".json").write_text(json.dumps(head, sort_keys=True, indent=1), encoding="utf-8")
        with open(journal, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=job.fields).writeheader()
    nw = int(s.workers)
    workers = [w0] + [make() for _ in range(nw - 1)]
    lock = threading.Condition()
    results: dict[int, Any] = {}
    state = {"next": done_batches, "stop": False}
    current: dict[int, int] = {}

    def loop(wi: int) -> None:
        w = workers[wi]
        while True:
            with lock:
                if state["stop"] or cancel.is_set() or state["next"] >= len(batches):
                    return
                bi = state["next"]; state["next"] += 1
                current[wi] = bi
            a, b = batches[bi]
            try:
                if not w.alive:
                    w.start()
                r = w.run(job.script(a, b), packages=job.packages, timeout=s.batch_timeout, isolate=True)
                res = ("ok", r.result, time.monotonic())
            except (RScriptError, REngineError) as e:
                res = ("error", str(e), time.monotonic())
            except Exception as e:  # noqa: BLE001 - reported as a failed batch, never swallowed
                res = ("error", f"{type(e).__name__}: {e}", time.monotonic())
            with lock:
                current.pop(wi, None)
                results[bi] = res
                lock.notify_all()
            if res[0] == "error":
                return

    threads = [threading.Thread(target=loop, args=(i,), daemon=True) for i in range(nw)]
    for th in threads:
        th.start()
    status, stop_reason = "partial", ""
    bi = done_batches
    n_resumed = len(rows)
    beyond = 0
    total = s.replicates if s.mode == "fixed" else s.max_reps
    try:
        while True:
            with lock:
                while bi not in results and not cancel.is_set() and any(t.is_alive() for t in threads):
                    lock.wait(0.05)
                if cancel.is_set():
                    stop_reason = "cancelled"
                    break
                if bi not in results:
                    stop_reason = "workers stopped"
                    break
                kind, payload, _tdone = results.pop(bi)
            if kind == "error":
                status, stop_reason = "failed", f"batch {bi + 1}: {payload[:500]}"
                break
            raw = payload["rows"] if isinstance(payload["rows"], list) else [payload["rows"]]
            new = [_row(x, job.fields) for x in raw]
            a, b = batches[bi]
            if [int(r["rep"]) for r in new] != list(range(a, b + 1)):
                status, stop_reason = "failed", f"batch {bi + 1} returned unexpected replicate ids"
                break
            rows += new
            if journal is not None:
                with open(journal, "a", newline="", encoding="utf-8") as f:
                    wcsv = csv.DictWriter(f, fieldnames=job.fields)
                    for r in new:
                        wcsv.writerow(r)
            bi += 1
            k = sum(job.success(r) for r in rows)
            n = len(rows)
            el = time.monotonic() - t0
            per = el / max(1, n - n_resumed)
            if progress:
                progress({"done": n, "successes": k, "estimate": k / n, "half_width": wilson_half_width(k, n, s.conf),
                          "elapsed_s": el, "seconds_per_replicate": per, "max_remaining_s": per * (total - n),
                          "max_replicates": total})
            if s.mode == "adaptive" and adaptive_stop(k, n, s):
                status = "complete"
                stop_reason = ("maximum reached" if n >= s.max_reps else
                               f"precision reached (half-width <= {s.half_width:g})")
                break
            if bi >= len(batches):
                status, stop_reason = "complete", "all replicates done"
                break
            if stop_after_batches is not None and bi - done_batches >= stop_after_batches:
                cancel.set()
                stop_reason = "cancelled"
                break
    finally:
        with lock:
            state["stop"] = True
            beyond = len(results) + len(current)
            busy = dict(current)
        for wi, w in enumerate(workers):
            if wi in busy or cancel.is_set():
                w.kill()           # in-flight batch: kill the process tree at once; nothing of it is recorded
        for th in threads:
            th.join(timeout=10)
        for w in workers:
            try:
                w.stop()
            except Exception:  # noqa: BLE001 - a killed worker may already be gone
                pass
    el = time.monotonic() - t0
    info = {"stop_reason": stop_reason, "elapsed_s": el, "workers": nw, "batches_used": bi,
            "batches_discarded_beyond_stop": beyond, "overrides": s.overrides(),
            "seconds_per_replicate": el / max(1, len(rows) - n_resumed) if len(rows) > n_resumed else None,
            "resource_estimate_s": (el / max(1, len(rows) - n_resumed)) * total if len(rows) > n_resumed else None}
    if status == "partial":
        messages.append(f"PARTIAL result ({stop_reason}): {len(rows)} completed replicates kept; not final.")
    return Execution(status, stop_reason, rows, head, info, messages)


def run(spec: SimSpec, workdir: str | Path, settings: MCSettings | None = None, *,
        progress: Callable[[dict[str, Any]], None] | None = None, cancel: threading.Event | None = None,
        journal: str | Path | None = None, resume: bool = False, rscript: str | None = None,
        worker_factory: Callable[[], Any] | None = None, stop_after_batches: int | None = None) -> SimResult:
    """Run the power simulation of `spec` (see the module docstring). `journal`: CSV of completed replicates
    (+ `.json` header), appended per accepted batch; `resume=True` continues it after verification."""
    s = settings or MCSettings()
    flags = validate(spec, s)
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    prep = prepare(spec, workdir / "template")
    flags = list(flags) + list(prep.flags)
    job = Job(header={"schema": SCHEMA, "design_hash": spec.design_hash(), "analysis_sha256": prep.analysis_sha(),
                      "spec": spec.to_dict()},
              packages=prep.packages, script=lambda a, b: batch_script(prep, s.seed, a, b), fields=ROW_FIELDS,
              success=lambda r: int(r["status"] == "valid" and r["reject"] == "1"))
    ex = execute(job, s, progress=progress, cancel=cancel, journal=journal, resume=resume, rscript=rscript,
                 worker_factory=worker_factory, stop_after_batches=stop_after_batches)
    if ex.status == "partial":
        flags.append(Flag("p06.partial_result", ex.stop_reason))
    summ = summarize(ex.rows, s, spec.analysis)
    if ex.rows and summ["failure_rate"] > FAIL_LIMIT:
        flags.append(Flag("p06.excess_failures", f"{summ['failed']} of {summ['attempts']} attempts failed"))
    info = dict(ex.info, header=ex.header, label=prep.label, target=prep.target_label, target_key=prep.target_key,
                design_rows=len(design_frame(spec.dgp)["unit"]), recruited_units=_recruited_units(spec.dgp),
                known_cov=spec.analysis.engine == "known_cov",
                analysis_label=KNOWN_COV_LABEL if spec.analysis.engine == "known_cov" else "planned analysis refitted "
                "to every replicate (variance components estimated)")
    messages = list(ex.messages)
    if spec.analysis.engine == "gee":       # OWN-160-18: known estimator property (P4) of the planned GEE analysis
        from ..core.known_properties import note

        messages.append(note("P4-P02-GEE-NULL"))
    return SimResult(ex.status, ex.status == "complete", spec.to_dict(), asdict(s), summ, ex.rows,
                     [f.as_dict() for f in flags], info, messages)


def _recruited_units(g: DGP) -> dict[str, int]:
    if g.structure == "three_level":
        return {"sites": g.sites, "clusters": g.sites * g.clusters_per_site, "observations": len(design_frame(g)["unit"])}
    if g.structure == "crossed":
        return {"subjects": sum(g.arms), "items": g.items, "observations": len(design_frame(g)["unit"])}
    return {"units": sum(g.arms), "per_arm": list(g.arms), "observations": len(design_frame(g)["unit"])}


# ------------------------------------------------------------------------------------------------ curves / search

def with_units(spec: SimSpec, per_arm: int, ratio: float = 1.0) -> SimSpec:
    """The design with `per_arm` control units and ceil(ratio x per_arm) treatment units (exact decimal rounding of the
    entered ratio, inherited design.power.n2_exact)."""
    from .power import n2_exact

    g = spec.dgp
    arms = (int(per_arm), n2_exact(ratio, int(per_arm)) if ratio != 1.0 else int(per_arm))
    if g.structure == "three_level":
        units = arms[0] + arms[1]
        g2 = replace(g, arms=arms, sites=units if g.assign_level == 3 else g.sites,
                     clusters_per_site=g.clusters_per_site)
        if g.assign_level == 2:
            raise SimInputError("A grid over clusters assigned within sites needs a declared site count per point.")
    else:
        g2 = replace(g, arms=arms)
    return SimSpec(g2, spec.analysis)


def search(points: list[dict[str, Any]], target: float) -> dict[str, Any]:
    """Pinned decision rule: the smallest grid value whose lower interval bound (unconditional power) >= target; no
    monotonicity assumed, no interpolation."""
    ok = [p for p in sorted(points, key=lambda p: p["n"])
          if p.get("final") and p.get("low") is not None and p["low"] >= target and not p.get("excess_failures")]
    nonmono = any(b["power"] < a["power"] for a, b in zip(sorted(points, key=lambda p: p["n"]),
                                                          sorted(points, key=lambda p: p["n"])[1:]))
    return {"n": ok[0]["n"] if ok else None, "target": target,
            "rule": "smallest grid value whose lower bound of the unconditional power interval reaches the target",
            "non_monotone_estimates": nonmono,
            "note": "Monte Carlo estimates on a grid: neither monotonicity nor an exact minimal n is claimed."
            + ("" if ok else " No grid value qualifies.")}


def curve(spec: SimSpec, grid: list[int], workdir: str | Path, settings: MCSettings | None = None, *,
          ratio: float = 1.0, target: float = 0.8, progress=None, cancel: threading.Event | None = None,
          **kw: Any) -> dict[str, Any]:
    s = settings or MCSettings()
    cancel = cancel or threading.Event()
    pts = []
    for n in grid:
        if cancel.is_set():
            break
        sp = with_units(spec, n, ratio)
        r = run(sp, Path(workdir) / f"n{n}", s, cancel=cancel,
                progress=(lambda d, n=n: progress({"n": n, **d})) if progress else None, **kw)
        iv = r.summary.get("interval_unconditional") or {}
        pts.append({"n": n, "arms": list(sp.dgp.arms), "power": r.summary["power_unconditional"],
                    "low": iv.get("low"), "high": iv.get("high"), "attempts": r.summary["attempts"],
                    "valid": r.summary["valid"], "final": r.final,
                    "excess_failures": any(f["id"] == "p06.excess_failures" for f in r.flags),
                    "power_conditional": r.summary["power_conditional"]})
    return {"points": pts, "search": search(pts, target), "common_random_numbers": True,
            "note": "Every grid point uses the same seed (common random numbers): differences between points are less "
                    "noisy than independent runs; each point's interval is its own."}


# ------------------------------------------------------------------------------------------------ known covariance

def known_cov_power(n_units: int, times: list[float], G: list[list[float]], sigma: float, effect: float,
                    target: str, alpha: float = 0.05, arms: tuple[int, int] | None = None) -> dict[str, float]:
    """P01.control.known_cov (PF054): GLS with the TRUE covariance of a complete balanced two-arm longitudinal design,
    X = [1, trt, time, trt x time], V_i = Z G Z' + sigma^2 I; z test of `target` ('trt' or 'trt:time'); exact normal
    power. Not a refitted analysis (labelled)."""
    import numpy as np
    from scipy.stats import norm

    t = np.asarray(times, dtype=float)
    k = len(t)
    Gm = np.asarray(G, dtype=float)
    Z = np.column_stack([np.ones(k), t]) if Gm.shape[0] == 2 else np.ones((k, 1))
    Vi = np.linalg.inv(Z @ Gm @ Z.T + sigma ** 2 * np.eye(k))
    a0, a1 = arms if arms else (n_units - n_units // 2, n_units // 2)
    M = np.zeros((4, 4))
    for trt, cnt in ((0, a0), (1, a1)):
        X = np.column_stack([np.ones(k), np.full(k, trt), t, trt * t])
        M += cnt * X.T @ Vi @ X
    C = np.linalg.inv(M)
    j = {"trt": 1, "trt:time": 3}[target]
    se = float(math.sqrt(C[j, j]))
    zc = float(norm.ppf(1 - alpha / 2))
    ncp = effect / se
    pw = float(norm.cdf(-zc - ncp) + norm.sf(zc - ncp))
    return {"se": se, "power": pw, "ncp": ncp, "label": KNOWN_COV_LABEL}
