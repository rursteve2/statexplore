"""Imputation plans: a versioned, hashable, canonical description of one chained-equations run (v1.5.0, M04 / M05).

`ImputationPlan` states exactly what `engine` executes with mice 3.20.0: the frozen view it was made for (view hash +
dataset identities), the plan variables and their roles, per-target method / predictors / donors / bounds (visit order
= target order, passive variables right after their last source), passive expressions (a closed grammar, never R
code), m, maxit, seed, the RNG kind and stream rule, purpose (inference / prediction) and an optional MNAR delta
scenario. `plan_id` is the SHA-256 of the canonical statistical content (the rationale text is not part of it).

`recommend(view, targets, purpose, ...)` proposes a configuration with a rationale for every choice and typed flags
(blocking / warning, stable capability ids). It never silently drops a predictor or changes a method: a variable that
cannot predict (unimputed missing values, key role, passive source cycle) is left out WITH a rationale line and, when
a user plan includes it anyway, `assess` blocks it. `assess(plan, view)` re-checks any (edited) plan.

Adaptive m (OD12, predeclared): m = max(20, round_half_up(% of view rows with >= 1 eligible missing cell among the
targets)); iterations are separate (default 10); a budget that cannot hold the recommendation yields a blocking flag
with an explicit smaller alternative, never a silently lower m; m = 1 is refused as pooled MI.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from typing import Any, Iterable, Mapping

import numpy as np

from ..core.identity import canonical, digest
from ..core.variables import Measure
from ..core.numfmt import fmt_num
from . import defaults as D
from .capabilities import MIRefusal, capability
from .missingness import CellState, FrozenView, same_level

PLAN_SCHEMA = "sx-mi-plan/1"
MICE_VERSION = "3.20.0"
PURPOSES = ("inference", "prediction")

# method -> measures it is eligible for; "verified" = covered by native reference fixtures (V15-PF03 / PF04)
METHODS: Mapping[str, dict[str, Any]] = {
    "pmm": {"measures": ("continuous",), "core": True, "label": "predictive mean matching"},
    "logreg": {"measures": ("binary",), "core": True, "label": "logistic regression (binary)"},
    "polyreg": {"measures": ("nominal", "binary"), "core": True, "label": "multinomial logit (unordered)"},
    "polr": {"measures": ("ordinal",), "core": True, "label": "proportional-odds (ordered)"},
    "norm": {"measures": ("continuous",), "core": False, "label": "Bayesian linear regression (normal model)"},
    # v1.6.0 I03: mice 3.20.0 built-in two-level methods (statexplore.mi.multilevel; cluster in TargetSpec.cluster)
    "2l.norm": {"measures": ("continuous",), "core": False, "level": 1,
                "label": "two-level normal model, heteroscedastic within-cluster variance (Gibbs sampler)"},
    "2l.lmer": {"measures": ("continuous",), "core": False, "level": 1,
                "label": "two-level normal model (lme4 lmer fit, homoscedastic)"},
    "2l.bin": {"measures": ("binary",), "core": False, "level": 1,
               "label": "two-level logistic model (lme4 glmer fit)"},
    "2lonly.norm": {"measures": ("continuous",), "core": False, "level": 2,
                    "label": "level-2 (cluster) normal model, imputed once per cluster"},
    "2lonly.pmm": {"measures": ("continuous",), "core": False, "level": 2,
                   "label": "level-2 (cluster) predictive mean matching, imputed once per cluster"},
}
MULTILEVEL_METHODS = tuple(k for k, v in METHODS.items() if "level" in v)
MNAR_METHODS = {"continuous": "mnar.norm", "binary": "mnar.logreg"}
DEFAULT_METHOD = {"continuous": "pmm", "binary": "logreg", "nominal": "polyreg", "ordinal": "polr"}
# known limitation V150-PF17-01 (owner decision OWN-150-10; guidance only, the default is unchanged)
PMM_LIMITATION = (" Known limitation (V150-PF17-01): pmm only imputes observed donor values, so it cannot extrapolate. "
                  "When the missing values concentrate in one tail of a variable, regression slopes were attenuated "
                  "and CI coverage fell below nominal in the v1.5.0 calibration study (coverage 0.900 / 0.926 for "
                  "0.95); interaction effects were attenuated even with the passive product term in the plan "
                  "(coverage 0.856); keep interaction terms in the imputation model. For such continuous targets "
                  "consider norm (Bayesian linear regression), which met every band for the slope cells in a "
                  "diagnostic rerun of the same replicates, after checking that a normal linear model is plausible "
                  "for the target (norm can impute values outside the observed range).")


# ---- passive expression grammar -----------------------------------------------------------------------------------------

_BINOPS = ("+", "-", "*", "/", "^")
_FUNCS = ("log", "exp", "sqrt", "abs")


class Expr:
    """A passive expression: variables, finite constants, + - * /, ^ with a constant exponent, log / exp / sqrt / abs.
    Build with `Expr.var("w") / Expr.var("h") ** 2`. Rendered to R with aliases only (no user text reaches R)."""

    __slots__ = ("node",)

    def __init__(self, node: Mapping[str, Any]):
        self.node = _check_node(dict(node))

    @staticmethod
    def var(name: str) -> "Expr":
        return Expr({"var": str(name)})

    @staticmethod
    def const(x: float) -> "Expr":
        return Expr({"const": float(x)})

    @staticmethod
    def fn(name: str, arg: "Expr") -> "Expr":
        return Expr({"fn": name, "arg": arg.node})

    def _bin(self, op: str, other: Any, rev: bool = False) -> "Expr":
        o = other if isinstance(other, Expr) else Expr.const(other)
        a, b = (o.node, self.node) if rev else (self.node, o.node)
        return Expr({"op": op, "args": [a, b]})

    def __add__(self, o): return self._bin("+", o)
    def __radd__(self, o): return self._bin("+", o, True)
    def __sub__(self, o): return self._bin("-", o)
    def __rsub__(self, o): return self._bin("-", o, True)
    def __mul__(self, o): return self._bin("*", o)
    def __rmul__(self, o): return self._bin("*", o, True)
    def __truediv__(self, o): return self._bin("/", o)
    def __rtruediv__(self, o): return self._bin("/", o, True)
    def __pow__(self, o): return self._bin("^", o)

    def to_dict(self) -> dict[str, Any]:
        return json.loads(json.dumps(self.node))

    def sources(self) -> list[str]:
        out: list[str] = []
        _walk(self.node, out)
        return list(dict.fromkeys(out))

    def to_r(self, alias: Mapping[str, str]) -> str:
        return _r(self.node, alias)

    def evaluate(self, cols: Mapping[str, np.ndarray]) -> np.ndarray:
        with np.errstate(all="ignore"):
            return _ev(self.node, cols)

    def describe(self, names: Mapping[str, str] | None = None) -> str:
        return _r(self.node, names or {}, plain=True)


def _check_node(n: dict[str, Any]) -> dict[str, Any]:
    keys = set(n)
    if keys == {"var"}:
        if not isinstance(n["var"], str) or not n["var"]:
            raise MIRefusal("mi.plan.passive_invalid", "variable name")
    elif keys == {"const"}:
        c = n["const"]
        if isinstance(c, bool) or not isinstance(c, (int, float)) or not math.isfinite(c):
            raise MIRefusal("mi.plan.passive_invalid", f"constant {c!r}")
        n["const"] = float(c)
    elif keys == {"fn", "arg"}:
        if n["fn"] not in _FUNCS:
            raise MIRefusal("mi.plan.passive_invalid", f"function {n['fn']!r}")
        n["arg"] = _check_node(dict(n["arg"]))
    elif keys == {"op", "args"}:
        if n["op"] not in _BINOPS or not isinstance(n["args"], (list, tuple)) or len(n["args"]) != 2:
            raise MIRefusal("mi.plan.passive_invalid", f"operator {n.get('op')!r}")
        n["args"] = [_check_node(dict(a)) for a in n["args"]]
        if n["op"] == "^" and set(n["args"][1]) != {"const"}:
            raise MIRefusal("mi.plan.passive_invalid", "the exponent must be a constant")
    else:
        raise MIRefusal("mi.plan.passive_invalid", f"node {sorted(keys)}")
    return n


def _walk(n: Mapping[str, Any], out: list[str]) -> None:
    if "var" in n:
        out.append(n["var"])
    elif "arg" in n:
        _walk(n["arg"], out)
    elif "args" in n:
        for a in n["args"]:
            _walk(a, out)


def _num_r(x: float) -> str:
    t = repr(float(x))
    return f"({t})" if x < 0 else t


def _r(n: Mapping[str, Any], alias: Mapping[str, str], plain: bool = False) -> str:
    if "var" in n:
        return alias.get(n["var"], n["var"]) if plain else alias[n["var"]]
    if "const" in n:
        return _num_r(n["const"])
    if "fn" in n:
        return f"{n['fn']}({_r(n['arg'], alias, plain)})"
    a, b = (_r(x, alias, plain) for x in n["args"])
    return f"({a} {n['op']} {b})"


def _ev(n: Mapping[str, Any], cols: Mapping[str, np.ndarray]) -> np.ndarray:
    if "var" in n:
        return np.asarray(cols[n["var"]], dtype=float)
    if "const" in n:
        return np.float64(n["const"])
    if "fn" in n:
        return {"log": np.log, "exp": np.exp, "sqrt": np.sqrt, "abs": np.abs}[n["fn"]](_ev(n["arg"], cols))
    a, b = (_ev(x, cols) for x in n["args"])
    op = n["op"]
    if op == "^":
        return np.power(a, b)
    return {"+": np.add, "-": np.subtract, "*": np.multiply, "/": np.divide}[op](a, b)


# ---- plan --------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class TargetSpec:
    name: str
    method: str
    predictors: tuple[str, ...]
    donors: int | None = None          # pmm only
    lower: float | None = None         # declared bounds (verified, never clamped)
    upper: float | None = None
    # v1.6.0 I03: two-level methods only (predictorMatrix: cluster -2, random slopes 2). Omitted from to_dict() when
    # unset, so a v1.5.1 plan keeps its exact content and plan_id.
    cluster: str | None = None
    random: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        d = {"name": self.name, "method": self.method, "predictors": list(self.predictors), "donors": self.donors,
             "lower": self.lower, "upper": self.upper}
        if self.cluster is not None:
            d["cluster"] = self.cluster
        if self.random:
            d["random"] = list(self.random)
        return d

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "TargetSpec":
        return cls(d["name"], d["method"], tuple(d["predictors"]), d.get("donors"), d.get("lower"), d.get("upper"),
                   d.get("cluster"), tuple(d.get("random") or ()))


@dataclass(frozen=True)
class PassiveSpec:
    name: str
    expression: Mapping[str, Any]      # Expr.node

    @property
    def expr(self) -> Expr:
        return Expr(self.expression)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "expression": json.loads(json.dumps(self.expression))}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "PassiveSpec":
        return cls(d["name"], Expr(d["expression"]).node)


@dataclass(frozen=True)
class ImputationPlan:
    view_hash: str
    content_id: str
    view_id: str
    variables: tuple[str, ...]                       # columns of the imputation data, in view order
    roles: tuple[tuple[str, str], ...]               # name -> target | auxiliary | passive | key
    targets: tuple[TargetSpec, ...]                  # visit order
    passives: tuple[PassiveSpec, ...] = ()
    m: int = D.M_FLOOR
    maxit: int = D.MAXIT_DEFAULT
    seed: int = 1
    purpose: str = "inference"
    outcome: str | None = None
    mnar: tuple[tuple[str, float], ...] = ()         # target -> delta (MNAR sensitivity scenario)
    scenario_label: str = ""
    user_overrides: tuple[tuple[str, Any, Any], ...] = ()     # (field, recommended, chosen)
    rationale: tuple[tuple[str, str], ...] = field(default=(), compare=False)
    rng_kind: tuple[str, ...] = D.RNG_KIND
    mice_version: str = MICE_VERSION
    schema: str = PLAN_SCHEMA

    # -- identity
    def statistical_content(self) -> dict[str, Any]:
        return {"schema": self.schema, "view_hash": self.view_hash, "content_id": self.content_id,
                "view_id": self.view_id, "variables": list(self.variables), "roles": [list(r) for r in self.roles],
                "targets": [t.to_dict() for t in self.targets], "passives": [p.to_dict() for p in self.passives],
                "m": self.m, "maxit": self.maxit, "seed": self.seed, "purpose": self.purpose, "outcome": self.outcome,
                "mnar": [[k, v] for k, v in self.mnar], "scenario_label": self.scenario_label,
                "user_overrides": [list(u) for u in self.user_overrides], "rng_kind": list(self.rng_kind),
                "stream_rule": "imputation k uses L'Ecuyer-CMRG stream k of set.seed(seed)",
                "mice_version": self.mice_version}

    @property
    def plan_id(self) -> str:
        return digest(["sx-mi-plan", self.statistical_content()])

    @property
    def scenario_hash(self) -> str:
        """Identity of the MNAR scenario (targets, deltas, scales) - '' for a MAR plan."""
        if not self.mnar:
            return ""
        return digest(["sx-mi-mnar", [[k, v, self.method_of(k)] for k, v in self.mnar]])

    def to_json(self) -> str:
        d = self.statistical_content()
        d["rationale"] = [list(r) for r in self.rationale]
        d["plan_id"] = self.plan_id
        return canonical_json(d)

    @classmethod
    def from_json(cls, text: str) -> "ImputationPlan":
        d = json.loads(text)
        if d.get("schema") != PLAN_SCHEMA:
            raise MIRefusal("mi.plan.schema", f"schema {d.get('schema')!r}")
        plan = cls(view_hash=d["view_hash"], content_id=d["content_id"], view_id=d["view_id"],
                   variables=tuple(d["variables"]), roles=tuple(tuple(r) for r in d["roles"]),
                   targets=tuple(TargetSpec.from_dict(t) for t in d["targets"]),
                   passives=tuple(PassiveSpec.from_dict(p) for p in d["passives"]), m=d["m"], maxit=d["maxit"],
                   seed=d["seed"], purpose=d["purpose"], outcome=d.get("outcome"),
                   mnar=tuple((k, float(v)) for k, v in d.get("mnar", [])), scenario_label=d.get("scenario_label", ""),
                   user_overrides=tuple(tuple(u) for u in d.get("user_overrides", [])),
                   rationale=tuple(tuple(r) for r in d.get("rationale", [])), rng_kind=tuple(d["rng_kind"]),
                   mice_version=d["mice_version"])
        if d.get("plan_id") and d["plan_id"] != plan.plan_id:
            raise MIRefusal("mi.plan.schema", "plan_id does not match the plan content")
        return plan

    # -- structure
    def role(self, name: str) -> str:
        return dict(self.roles).get(name, "")

    def target(self, name: str) -> TargetSpec:
        for t in self.targets:
            if t.name == name:
                return t
        raise MIRefusal("mi.mnar.no_target", repr(name))

    def method_of(self, name: str) -> str:
        """The mice method actually requested for `name` ('' = not imputed)."""
        for p in self.passives:
            if p.name == name:
                return "~I(...)"
        for t in self.targets:
            if t.name == name:
                return t.method
        return ""

    def visit_sequence(self) -> list[str]:
        """Targets in order; each passive right after the last of its sources that is visited (or first if none is)."""
        seq = [t.name for t in self.targets]
        for p in self.passives:
            src = [s for s in p.expr.sources() if s in seq]
            at = max(seq.index(s) for s in src) + 1 if src else 0
            seq.insert(at, p.name)
        return seq

    def with_changes(self, **kw: Any) -> "ImputationPlan":
        return replace(self, **kw)

    def with_m(self, m: int, *, recommended: int | None = None) -> "ImputationPlan":
        """Explicit user choice of m; a value below the recommendation is recorded as an override (never silent)."""
        _check_m(m)
        over = tuple(u for u in self.user_overrides if u[0] != "m")
        if recommended is not None and m != recommended:
            over += (("m", recommended, m),)
        return replace(self, m=m, user_overrides=over)

    def describe(self) -> dict[str, Any]:
        """Human-readable summary of the exact plan and estimand context (shown before a run)."""
        return {"plan_id": self.plan_id, "engine": f"mice {self.mice_version}, chained equations (FCS)",
                "m": self.m, "maxit": self.maxit, "seed": self.seed, "rng": list(self.rng_kind),
                "purpose": self.purpose, "outcome": self.outcome,
                "targets": [{"variable": t.name, "method": t.method, "predictors": list(t.predictors),
                             "donors": t.donors, "bounds": [t.lower, t.upper]} for t in self.targets],
                "passive": [{"variable": p.name, "expression": p.expr.describe()} for p in self.passives],
                "visit_sequence": self.visit_sequence(),
                "mnar": [{"variable": k, "delta": v, "scale": _delta_scale(self.method_of(k))} for k, v in self.mnar],
                "note": ("A completed set is not automatically valid for every analysis: the analysis model must be "
                         "compatible with this imputation model (variables, transformations, interactions).")}


def canonical_json(d: Any) -> str:
    return json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _delta_scale(method: str) -> str:
    return {"mnar.norm": "outcome units (added to the normal-model draw)",
            "mnar.logreg": "log-odds of the second category (added to the linear predictor)"}.get(method, "")


# ---- validation ---------------------------------------------------------------------------------------------------------

def _is_int(x: Any) -> bool:
    return isinstance(x, (int, np.integer)) and not isinstance(x, bool)


def _check_m(m: Any) -> None:
    """m validity (absolute range 2..M_MAX). A valid m above the configured budget is a blocking flag, not this."""
    if _is_int(m) and m == 1:
        raise MIRefusal("mi.plan.m_one")
    if not _is_int(m) or not D.M_MIN_POOLED <= m <= D.M_MAX:
        raise MIRefusal("mi.plan.m_invalid", f"m = {m!r}")


def _check_maxit(maxit: Any) -> None:
    if not _is_int(maxit) or not D.MAXIT_MIN <= maxit <= D.MAXIT_MAX:
        raise MIRefusal("mi.plan.maxit_invalid", f"maxit = {maxit!r}")


def _check_seed(seed: Any) -> None:
    if not _is_int(seed) or not 1 <= seed <= 2_147_483_647:
        raise MIRefusal("mi.plan.seed_invalid", f"seed = {seed!r}")


@dataclass(frozen=True)
class Flag:
    capability_id: str
    severity: str                  # blocking | warning
    variable: str
    detail: str

    @property
    def reason(self) -> str:
        return capability(self.capability_id).reason + (f" ({self.detail})" if self.detail else "")

    def to_dict(self) -> dict[str, Any]:
        return {"capability_id": self.capability_id, "severity": self.severity, "variable": self.variable,
                "detail": self.detail, "reason": self.reason}


def _flag(cid: str, var: str = "", detail: str = "") -> Flag:
    kind = capability(cid).kind
    return Flag(cid, "blocking" if kind in ("blocking", "refusal") else "warning", var, detail)


def _observed(view: FrozenView, name: str) -> np.ndarray:
    return view.state(name) == CellState.OBSERVED


def _obs_values(view: FrozenView, name: str) -> np.ndarray:
    col = view.values[name].to_numpy()
    return col[_observed(view, name)]


_eq = same_level          # storage-typed category identity ("01" != "1"; SX150-AUD-005), one authority


def assess(plan: ImputationPlan, view: FrozenView, limits: D.ResourceLimits | None = None) -> list[Flag]:
    """Re-check a plan against its frozen view. Hard refusals raise MIRefusal (nothing could run); every other problem
    is a Flag (blocking flags must be resolved before `engine.run`)."""
    limits = limits or D.ResourceLimits()
    if plan.schema != PLAN_SCHEMA:
        raise MIRefusal("mi.plan.schema")
    if plan.view_hash != view.view_hash:
        raise MIRefusal("mi.plan.view_mismatch")
    _check_m(plan.m)
    _check_maxit(plan.maxit)
    _check_seed(plan.seed)
    if plan.purpose not in PURPOSES:
        raise MIRefusal("mi.plan.schema", f"purpose {plan.purpose!r}")
    if not plan.targets:
        raise MIRefusal("mi.plan.no_targets")
    names = list(plan.variables)
    if len(set(names)) != len(names) or set(dict(plan.roles)) != set(names):
        raise MIRefusal("mi.plan.schema", "variables and roles disagree")
    for n in names:
        view.var(n)
    if names != [n for n in view.names if n in set(names)]:
        raise MIRefusal("mi.plan.schema", "plan variables must keep the view order")
    tnames = [t.name for t in plan.targets]
    pnames = [p.name for p in plan.passives]
    if len(set(tnames + pnames)) != len(tnames) + len(pnames):
        raise MIRefusal("mi.plan.schema", "a variable is imputed twice")
    roles = dict(plan.roles)
    for n in tnames:
        if roles.get(n) != "target":
            raise MIRefusal("mi.plan.schema", f"{n} is imputed but has role {roles.get(n)!r}")
    for n in pnames:
        if roles.get(n) != "passive":
            raise MIRefusal("mi.plan.schema", f"{n} is passive but has role {roles.get(n)!r}")
    flags: list[Flag] = []
    # cell states
    for n in names:
        s = view.state(n)
        if (s == CellState.INVALID).any():
            raise MIRefusal("mi.plan.invalid_cells", f"{n}: {int((s == CellState.INVALID).sum())} invalid cell(s)")
    for t in plan.targets:
        v = view.var(t.name)
        if v.is_key:
            raise MIRefusal("mi.plan.role_key_target", f"{t.name} ({v.role})")
        if plan.purpose == "prediction" and plan.outcome == t.name:
            raise MIRefusal("mi.plan.role_key_target", "the prediction outcome is never imputed (purpose prediction)")
        if t.method not in METHODS and t.method not in MNAR_METHODS.values():
            raise MIRefusal("mi.plan.method_unknown", f"{t.name}: {t.method!r}")
        if t.method in MNAR_METHODS.values():
            if dict(plan.mnar).get(t.name) is None:
                raise MIRefusal("mi.plan.method_unknown", f"{t.name}: {t.method} is only used through a delta scenario")
            elig = [k for k, m in MNAR_METHODS.items() if m == t.method]
        else:
            elig = list(METHODS[t.method]["measures"])
        if v.measure not in elig:
            raise MIRefusal("mi.plan.method_ineligible", f"{t.name} is {v.measure}; {t.method} needs {'/'.join(elig)}")
        if t.method == "pmm":
            if not _is_int(t.donors) or not D.DONORS_MIN <= t.donors <= D.DONORS_MAX:
                raise MIRefusal("mi.plan.donors_invalid", f"{t.name}: donors = {t.donors!r}")
        elif t.donors is not None:
            raise MIRefusal("mi.plan.donors_invalid", f"{t.name}: donors apply to pmm only")
        for p in t.predictors:
            if p == t.name or p not in names:
                raise MIRefusal("mi.plan.schema", f"{t.name}: predictor {p!r} is not another plan variable")
        if t.method in MULTILEVEL_METHODS or t.cluster is not None or t.random:
            from .multilevel import check_target          # v1.6.0 I03 (raises core.refusals.Refused as MIRefusal)

            flags += check_target(plan, t, view)
        flags += _bounds_flags(t, view)
        flags += _target_flags(t, view)
    flags += _predictor_flags(plan, view)
    flags += _passive_flags(plan, view)
    for n, kind in ((v.name, v.role) for v in view.variables if v.name in names and v.is_key):
        if (view.state(n) != CellState.OBSERVED).any():
            flags.append(_flag("mi.plan.missing_key", n, f"{kind}: {int((view.state(n) != CellState.OBSERVED).sum())} row(s)"))
    multilevel = any(t.method in MULTILEVEL_METHODS for t in plan.targets)
    for name, rec in ({} if multilevel else view.membership).items():   # v1.6.0: a two-level plan is not flat FCS
        if (rec.get("kind") == "cluster" and rec.get("units", 0) > 0) or \
                (rec.get("kind") == "id" and rec.get("rows_per_unit_max", 1) > 1):
            flags.append(_flag("mi.plan.single_level_fcs", name, f"{rec.get('kind')} variable {name}"))
            break
    if plan.purpose == "prediction" and plan.outcome:
        for t in plan.targets:
            if plan.outcome in t.predictors:
                raise MIRefusal("mi.plan.schema", f"purpose prediction: the outcome {plan.outcome} may not predict "
                                f"{t.name} (it is unknown when predicting)")
    if not any(view.missing_mask(t.name).any() for t in plan.targets):
        raise MIRefusal("mi.plan.no_eligible_missing")
    est = estimate(plan, view)
    if plan.m > limits.max_m:
        flags.append(_flag("mi.plan.budget_exceeded", "", f"m = {plan.m} exceeds the configured maximum "
                           f"{limits.max_m}; an explicit alternative is m = {limits.max_m} (confirm with with_m)"))
    if est["imputed_cells_per_imputation"] > limits.max_cells_per_imputation \
            or est["estimated_archive_bytes"] > limits.max_archive_bytes or est["estimated_seconds"] > limits.max_seconds:
        flags.append(_flag("mi.plan.budget_exceeded", "", _budget_text(est, limits)))
    for f, rec, chosen in plan.user_overrides:
        if f == "m":
            flags.append(Flag("mi.plan.user_override_m", "warning", "", f"recommended {rec}, chosen {chosen}"))
    return flags


def _budget_text(est: Mapping[str, Any], limits: D.ResourceLimits) -> str:
    return (f"estimated {fmt_num(est['imputed_cells_per_imputation'], kind='count')} imputed cells per imputation (limit "
            f"{fmt_num(limits.max_cells_per_imputation, kind='count')}), {fmt_num(est['estimated_archive_bytes'], kind='count')} bytes (limit "
            f"{fmt_num(limits.max_archive_bytes, kind='count')}), {fmt_num(est['estimated_seconds'])} s (limit {fmt_num(limits.max_seconds)} s)")


def _bounds_flags(t: TargetSpec, view: FrozenView) -> list[Flag]:
    if t.lower is None and t.upper is None:
        return []
    for b in (t.lower, t.upper):
        if b is not None and (isinstance(b, bool) or not isinstance(b, (int, float)) or not math.isfinite(b)):
            raise MIRefusal("mi.plan.constraint_impossible", f"{t.name}: bound {b!r}")
    if t.lower is not None and t.upper is not None and t.lower > t.upper:
        raise MIRefusal("mi.plan.constraint_impossible", f"{t.name}: lower {t.lower} > upper {t.upper}")
    if view.var(t.name).is_categorical:
        raise MIRefusal("mi.plan.constraint_impossible", f"{t.name}: bounds apply to continuous targets")
    obs = _obs_values(view, t.name).astype(float)
    if (t.lower is not None and (obs < t.lower).any()) or (t.upper is not None and (obs > t.upper).any()):
        raise MIRefusal("mi.plan.constraint_impossible", f"{t.name}: observed values outside [{t.lower}, {t.upper}]")
    if t.method != "pmm":
        raise MIRefusal("mi.plan.constraint_method", f"{t.name}: {t.method}")
    return []


def _target_flags(t: TargetSpec, view: FrozenView) -> list[Flag]:
    out: list[Flag] = []
    v = view.var(t.name)
    obs = _obs_values(view, t.name)
    if len(obs) == 0:
        return [_flag("mi.plan.all_missing_target", t.name)]
    distinct = len({float(x) if not isinstance(x, str) else x for x in obs})
    if distinct < 2:
        out.append(_flag("mi.plan.zero_variance", t.name, f"{distinct} distinct observed value"))
    if t.method == "pmm" and t.donors:
        if len(obs) < t.donors:
            out.append(_flag("mi.plan.too_few_donors", t.name, f"{len(obs)} observed < {t.donors} donors"))
        elif len(obs) < D.DONORS_WARN_FACTOR * t.donors:
            out.append(_flag("mi.plan.few_donors", t.name, f"{len(obs)} observed values for {t.donors} donors"))
    if v.is_categorical:
        for code, lab in zip(v.levels or (), v.level_labels or ()):
            k = sum(1 for x in obs if _eq(x, code))
            if k == 0:
                out.append(_flag("mi.plan.unobserved_level", t.name, f"level {lab!r}"))
            elif k < D.SPARSE_CATEGORY_MIN:
                out.append(_flag("mi.plan.sparse_category", t.name, f"level {lab!r}: {k} observed"))
        out += _separation_flags(t, view)
    return out


def _separation_flags(t: TargetSpec, view: FrozenView) -> list[Flag]:
    out = []
    ty = view.values[t.name].to_numpy()
    oy = _observed(view, t.name)
    cats = {(float(x) if not isinstance(x, str) else x) for x in ty[oy]}
    if len(cats) < 2:
        return out
    for p in t.predictors:
        pv = view.var(p)
        op = _observed(view, p) & oy
        if op.sum() == 0:
            continue
        x = view.values[p].to_numpy()[op]
        y = [(float(a) if not isinstance(a, str) else a) for a in ty[op]]
        if pv.is_categorical:
            for code, lab in zip(pv.levels or (), pv.level_labels or ()):
                ys = {yy for xx, yy in zip(x, y) if _eq(xx, code)}
                if len(ys) == 1:
                    out.append(_flag("mi.plan.separation", t.name, f"{p} level {lab!r}: one target category only"))
        else:
            xf = x.astype(float)
            groups = {}
            for xx, yy in zip(xf, y):
                groups.setdefault(yy, []).append(xx)
            rng = sorted((min(g), max(g)) for g in groups.values())
            if all(rng[i][1] < rng[i + 1][0] for i in range(len(rng) - 1)):
                out.append(_flag("mi.plan.separation", t.name, f"{p}: target categories do not overlap on {p}"))
    return out


def _constant_given(view: FrozenView, p: str, t: str) -> bool:
    """Fewer than two distinct observed values of predictor `p` in the rows where target `t` is observed."""
    rows = _observed(view, t) & _observed(view, p)
    vals = view.values[p].to_numpy()[rows]
    return len({float(x) if not isinstance(x, str) else x for x in vals}) < 2


def _predictor_flags(plan: ImputationPlan, view: FrozenView) -> list[Flag]:
    out: list[Flag] = []
    for t in plan.targets:
        if not _observed(view, t.name).any():
            continue
        for p in t.predictors:
            if _constant_given(view, p, t.name):
                out.append(_flag("mi.plan.zero_variance", p, f"constant where {t.name} is observed (predictor of "
                                 f"{t.name})"))
    tnames = {t.name for t in plan.targets} | {p.name for p in plan.passives}
    used = sorted({p for t in plan.targets for p in t.predictors}, key=plan.variables.index)
    for p in used:
        s = view.state(p)
        if (s == CellState.STRUCTURAL).any():
            out.append(_flag("mi.plan.predictor_unimputed_missing", p, f"{int((s == CellState.STRUCTURAL).sum())} "
                             "structural cell(s)"))
        elif (s != CellState.OBSERVED).any() and p not in tnames:
            out.append(_flag("mi.plan.incomplete_predictor", p, f"{int((s != CellState.OBSERVED).sum())} missing"))
        obs = _obs_values(view, p)
        if len({float(x) if not isinstance(x, str) else x for x in obs}) < 2:
            out.append(_flag("mi.plan.zero_variance", p, "predictor"))
    num = [p for p in used if not view.var(p).is_categorical and int(_observed(view, p).sum()) >= 3]
    if len(num) >= 2:
        X = np.column_stack([view.values[p].to_numpy(dtype=float) for p in num])
        for i in range(len(num)):                       # pairwise complete observations
            for j in range(i + 1, len(num)):
                ok = ~np.isnan(X[:, i]) & ~np.isnan(X[:, j])
                if ok.sum() < 3:
                    continue
                a, b = X[ok, i], X[ok, j]
                if a.std() == 0 or b.std() == 0:
                    continue
                r = float(np.corrcoef(a, b)[0, 1])
                if math.isfinite(r) and abs(r) > D.COLLINEAR_ABS_R:
                    out.append(_flag("mi.plan.collinearity", num[i], f"|r({num[i]}, {num[j]})| = {fmt_num(abs(r), kind='correlation')}"))
        cc = ~np.isnan(X).any(axis=1)
        if cc.sum() > len(num):
            Xc = X[cc]
            Z = np.column_stack([np.ones(len(Xc)), Xc - Xc.mean(axis=0)])
            if np.linalg.matrix_rank(Z) < Z.shape[1]:
                out.append(_flag("mi.plan.collinearity", "", "the complete-case numeric predictor design is rank "
                                 "deficient"))
    return out


def _passive_flags(plan: ImputationPlan, view: FrozenView) -> list[Flag]:
    names = set(plan.variables)
    pas = {p.name: p for p in plan.passives}
    deps = {}
    for p in plan.passives:
        e = p.expr
        src = e.sources()
        if not src:
            raise MIRefusal("mi.plan.passive_invalid", f"{p.name} has no source variable")
        for s in src:
            if s not in names:
                raise MIRefusal("mi.plan.passive_invalid", f"{p.name}: unknown source {s!r}")
            if view.var(s).is_categorical:
                raise MIRefusal("mi.plan.passive_invalid", f"{p.name}: source {s} is categorical")
        if view.var(p.name).is_categorical:
            raise MIRefusal("mi.plan.passive_invalid", f"{p.name} is categorical")
        deps[p.name] = src
    # cycles over passive -> passive dependencies (including self-reference)
    state: dict[str, int] = {}

    def visit(n: str, path: list[str]) -> None:
        if state.get(n) == 1:
            raise MIRefusal("mi.plan.passive_cycle", " -> ".join(path + [n]))
        if state.get(n) == 2 or n not in deps:
            return
        state[n] = 1
        for s in deps[n]:
            visit(s, path + [n])
        state[n] = 2

    for n in deps:
        visit(n, [])
    # a passive may not predict any of its (transitive) sources
    def closure(n: str) -> set[str]:
        out, stack = set(), list(deps.get(n, []))
        while stack:
            s = stack.pop()
            if s not in out:
                out.add(s)
                stack.extend(deps.get(s, []))
        return out

    for t in plan.targets:
        for p in t.predictors:
            if p in pas and t.name in closure(p):
                raise MIRefusal("mi.plan.passive_predicts_source", f"{p} predicts its source {t.name}")
    # observed passive values must equal the expression of the observed sources
    for p in plan.passives:
        po = _observed(view, p.name)
        src = deps[p.name]
        so = np.all([_observed(view, s) for s in src], axis=0)
        if (po & ~so).any():
            raise MIRefusal("mi.plan.passive_inconsistent", f"{p.name} observed while a source is missing in "
                            f"{int((po & ~so).sum())} row(s)")
        both = po & so
        if both.any():
            cols = {s: view.values[s].to_numpy(dtype=float)[both] for s in src}
            calc = p.expr.evaluate(cols)
            obs = view.values[p.name].to_numpy(dtype=float)[both]
            bad = ~(np.abs(calc - obs) <= D.PASSIVE_TOL_ABS + D.PASSIVE_TOL_REL * np.abs(obs))
            if bad.any():
                raise MIRefusal("mi.plan.passive_inconsistent", f"{p.name}: {int(bad.sum())} observed value(s) differ "
                                "from the expression")
    return []


def estimate(plan: ImputationPlan, view: FrozenView) -> dict[str, Any]:
    """Size and time ESTIMATE before a run (OD23); the actual size and time are recorded separately in the manifest."""
    cells = sum(int(view.missing_mask(n).sum()) for n in [t.name for t in plan.targets] + [p.name for p in plan.passives])
    n = view.n_rows
    per_iter = 0.01 + 4e-6 * n * max(1, len(plan.variables))
    seconds = plan.m * (0.5 + plan.maxit * len(plan.targets) * per_iter)
    raw_bytes = plan.m * cells * 8
    return {"imputed_cells_per_imputation": cells, "imputed_cells_total": cells * plan.m,
            "estimated_archive_bytes": int(raw_bytes + n * len(plan.variables) * 9 + 65536),
            "estimated_seconds": float(seconds),
            "basis": "8 bytes per imputed cell and imputation (uncompressed upper bound) + the original view once; "
                     "time from a per-iteration cost model (estimate, not a measurement)"}


# ---- recommendation -----------------------------------------------------------------------------------------------------

@dataclass
class Recommendation:
    plan: ImputationPlan
    flags: list[Flag]
    m_rule: dict[str, Any]
    estimate: dict[str, Any]

    @property
    def blocking(self) -> list[Flag]:
        return [f for f in self.flags if f.severity == "blocking"]

    @property
    def runnable(self) -> bool:
        return not self.blocking

    def to_dict(self) -> dict[str, Any]:
        return {"schema": "sx-mi-recommendation/1", "plan": json.loads(self.plan.to_json()),
                "flags": [f.to_dict() for f in self.flags], "m_rule": self.m_rule, "estimate": self.estimate,
                "runnable": self.runnable}


def adaptive_m(view: FrozenView, targets: Iterable[str], limits: D.ResourceLimits | None = None) -> dict[str, Any]:
    """The predeclared m rule on the frozen view: pct = 100 * rows with >= 1 eligible missing cell among `targets` /
    rows; m = max(20, round_half_up(pct)). Never lowered for the budget (see `recommend`)."""
    limits = limits or D.ResourceLimits()
    ts = list(targets)
    any_miss = np.zeros(view.n_rows, dtype=bool)
    for t in ts:
        any_miss |= view.missing_mask(t)
    pct = 100.0 * int(any_miss.sum()) / view.n_rows
    return m_from_pct(pct, limits) | {"rows_incomplete": int(any_miss.sum()), "rows": view.n_rows}


def m_from_pct(pct: float, limits: D.ResourceLimits | None = None) -> dict[str, Any]:
    limits = limits or D.ResourceLimits()
    if not pct > 0:
        raise MIRefusal("mi.plan.no_eligible_missing")
    m = max(D.M_FLOOR, D.round_half_up(pct))
    within = m <= limits.max_m
    return {"pct_incomplete_rows": pct, "m_recommended": m, "rule": f"max({D.M_FLOOR}, round_half_up({pct!r}))",
            "within_budget": within, "budget_max_m": limits.max_m,
            "alternative_m": None if within else max(D.M_MIN_POOLED, limits.max_m),
            "note": ("A rule of thumb (not a theorem): after a run, check the Monte Carlo SE sqrt(B/m) of the pooled "
                     "estimates and add independent imputations if it exceeds 10% of their SE.")}


def recommend(view: FrozenView, targets: Iterable[str], purpose: str = "inference", *,
              auxiliaries: Iterable[str] = (), passives: Mapping[str, Expr] | None = None,
              outcome: str | None = None, seed: int = 20261211, limits: D.ResourceLimits | None = None,
              maxit: int = D.MAXIT_DEFAULT, donors: int = D.DONORS_DEFAULT) -> Recommendation:
    """A recommended plan WITH rationale for every choice, plus flags. The user confirms or adjusts it (OD11)."""
    limits = limits or D.ResourceLimits()
    if purpose not in PURPOSES:
        raise MIRefusal("mi.plan.schema", f"purpose {purpose!r}")
    targets = list(dict.fromkeys(targets))
    if not targets:
        raise MIRefusal("mi.plan.no_targets")
    passives = dict(passives or {})
    aux = [a for a in dict.fromkeys(auxiliaries) if a not in targets and a not in passives]
    if outcome and outcome not in targets and outcome not in aux:
        aux.append(outcome)
    plan_vars = [n for n in view.names if n in set(targets) | set(aux) | set(passives)]
    missing_sel = (set(targets) | set(aux) | set(passives)) - set(plan_vars)
    if missing_sel:
        raise MIRefusal("mi.view.unknown_variable", ", ".join(sorted(missing_sel)))
    for t in targets:
        v = view.var(t)
        if v.is_key:
            raise MIRefusal("mi.plan.role_key_target", f"{t} ({v.role})")
        if (view.state(t) == CellState.STRUCTURAL).all():
            raise MIRefusal("mi.plan.structural_target", t)
    if purpose == "prediction" and outcome in targets:
        raise MIRefusal("mi.plan.role_key_target", "the prediction outcome is never imputed (purpose prediction)")
    rationale: list[tuple[str, str]] = []
    roles = {}
    for n in plan_vars:
        if n in targets:
            roles[n] = "target"
        elif n in passives:
            roles[n] = "passive"
        elif view.var(n).is_key:
            roles[n] = "key"
            rationale.append((f"role:{n}", f"{n} is a {view.var(n).role} variable: kept as a key, never imputed and "
                              "not a predictor by default."))
        else:
            roles[n] = "auxiliary"
    pexpr = {k: (e if isinstance(e, Expr) else Expr(e)) for k, e in passives.items()}
    deps = {k: set(e.sources()) for k, e in pexpr.items()}

    def depends_on(p: str, src: str, seen: frozenset = frozenset()) -> bool:
        if p in seen:
            return False
        return src in deps.get(p, set()) or any(depends_on(q, src, seen | {p}) for q in deps.get(p, set()) if q in deps)

    specs = []
    for t in targets:
        v = view.var(t)
        method = DEFAULT_METHOD[v.measure]
        rationale.append((f"method:{t}", f"{t} is {v.measure}: {method} ({METHODS[method]['label']}) is the core "
                          "default for this type." + (PMM_LIMITATION if method == "pmm" else "")))
        preds = []
        for p in plan_vars:
            if p == t:
                continue
            why = ""
            if roles[p] == "key":
                why = "a key variable (id / time / cluster / design) is not a predictor by default"
            elif purpose == "prediction" and p == outcome:
                why = "purpose prediction: the outcome is unknown when predicting, so it never predicts"
            elif p in pexpr and depends_on(p, t):
                why = f"{p} is derived from {t} (passive): it may not predict its own source"
            elif (view.state(p) == CellState.STRUCTURAL).any():
                why = f"{p} has structural (not-applicable) cells that are never imputed"
            elif roles[p] == "auxiliary" and (view.state(p) != CellState.OBSERVED).any():
                why = f"{p} has missing values and is not imputed (make it a target to use it)"
            elif _constant_given(view, p, t):
                why = (f"{p} is constant in the rows where {t} is observed (mice would remove it as a constant "
                       "predictor)")
            if why:
                rationale.append((f"predictor:{t}:{p}", f"not a predictor of {t}: {why}."))
            else:
                preds.append(p)
        rationale.append((f"predictors:{t}", f"{t} is predicted by {', '.join(preds) if preds else 'nothing'} "
                          + ("(includes the outcome: inferential MI keeps the outcome in the imputation model)."
                             if purpose == "inference" and outcome and outcome in preds else "(all eligible plan "
                             "variables).")))
        specs.append(TargetSpec(t, method, tuple(preds), donors if method == "pmm" else None))
    pas = tuple(PassiveSpec(k, pexpr[k].node) for k in plan_vars if k in pexpr)
    for p in pas:
        rationale.append((f"passive:{p.name}", f"{p.name} = {p.expr.describe()} is recomputed from its sources after "
                          "they are imputed (passive imputation), so the relation holds exactly."))
    rule = adaptive_m(view, targets, limits)
    m = rule["m_recommended"]
    rationale.append(("m", f"m = {m}: {rule['rule']} ({rule['rows_incomplete']} of {rule['rows']} rows have a missing "
                      f"target value). {rule['note']}"))
    rationale.append(("maxit", f"maxit = {maxit} iterations per chain to stabilise each chain (separate from m); check "
                      "the trace plots."))
    rationale.append(("seed", f"seed = {seed}; imputation k uses L'Ecuyer-CMRG stream k (independent, reproducible)."))
    rationale.append(("purpose", "inference: outcome and analysis variables belong in the imputation model; the "
                      "completed sets are for pooled analysis with Rubin's rules." if purpose == "inference" else
                      "prediction: the outcome is never imputed or used to impute predictors."))
    plan = ImputationPlan(view.view_hash, view.content_id, view.view_id, tuple(plan_vars),
                          tuple((n, roles[n]) for n in plan_vars), tuple(specs), pas, m=m, maxit=maxit, seed=seed,
                          purpose=purpose, outcome=outcome, rationale=tuple(rationale))
    flags = assess(plan, view, limits)
    return Recommendation(plan, flags, rule, estimate(plan, view))


def require_runnable(plan: ImputationPlan, view: FrozenView, limits: D.ResourceLimits | None = None) -> list[Flag]:
    """assess + refuse while a blocking flag remains (engine entry check)."""
    flags = assess(plan, view, limits)
    blocking = [f for f in flags if f.severity == "blocking"]
    if blocking:
        raise MIRefusal("mi.plan.unresolved_blocking", "; ".join(f"{f.capability_id} {f.variable}".strip()
                                                                for f in blocking), flags=[f.to_dict() for f in blocking])
    return flags


# ---- Monte Carlo precision of a preliminary run (OD12) --------------------------------------------------------------------

def monte_carlo_precision(estimates: Iterable[float], variances: Iterable[float]) -> dict[str, Any]:
    """Monte Carlo error of a pooled point estimate from per-imputation estimates Q_i and complete-data variances U_i
    (the same scalar estimand in every completed dataset): B = between variance, T = Ubar + (1 + 1/m) B,
    MC SE = sqrt(B / m), relative precision = MC SE / sqrt(T). Target (predeclared): MC SE <= 10 % of sqrt(T); otherwise
    the suggestion is m_needed = ceil(B / (0.1 sqrt(T))^2) imputations, i.e. m_needed - m more on new independent
    streams (`engine.extend`). Nothing is added automatically and no guarantee follows from it."""
    q = np.asarray(list(estimates), dtype=float)
    u = np.asarray(list(variances), dtype=float)
    m = len(q)
    if m < D.M_MIN_POOLED or len(u) != m:
        raise MIRefusal("mi.plan.m_invalid", f"{m} estimates / {len(u)} variances")
    if not (np.isfinite(q).all() and np.isfinite(u).all()) or (u < 0).any():
        raise MIRefusal("mi.plan.m_invalid", "nonfinite or negative input")
    qbar = float(q.mean())
    b = float(q.var(ddof=1))
    ubar = float(u.mean())
    t = ubar + (1 + 1 / m) * b
    mcse = math.sqrt(b / m)
    rel = mcse / math.sqrt(t) if t > 0 else math.nan
    target = D.MCSE_TARGET_FRACTION * math.sqrt(t) if t > 0 else math.nan
    needed = int(math.ceil(b / target ** 2)) if t > 0 and target > 0 else m
    return {"m": m, "qbar": qbar, "between_variance": b, "within_variance": ubar, "total_variance": t,
            "mc_se": mcse, "relative_mc_se": rel, "target_fraction": D.MCSE_TARGET_FRACTION,
            "adequate": bool(rel <= D.MCSE_TARGET_FRACTION) if t > 0 else True, "m_needed": max(needed, m),
            "suggest_additional": max(0, needed - m),
            "note": ("Monte Carlo SE of the pooled estimate sqrt(B/m); add independent imputations (new streams) when it "
                     "exceeds 10% of the estimate's total SE. A rule for reproducibility, not a guarantee.")}
