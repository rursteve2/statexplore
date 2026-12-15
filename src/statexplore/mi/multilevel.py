"""Design-aware two-level imputation plans (v1.6.0 I03; MI-R20 superseded conditionally for 2l methods).

Uses only mice 3.20.0 built-in two-level methods (no new package; OWN-160-11: jomo not added):

  level-1 continuous: 2l.lmer (default; lme4 lmer, homoscedastic) or 2l.norm (heteroscedastic Gibbs sampler)
  level-1 binary:     2l.bin (lme4 glmer)
  level-2 continuous: 2lonly.norm (default) or 2lonly.pmm - imputed ONCE per cluster and broadcast to its rows

Contract (pinned before implementation, docs/v1.6.0/WS_MI_NOTES.md section I03):
* The cluster variable is a declared key of the view (role cluster or id), observed in every row, never imputed and
  never an ordinary predictor; mice receives it as an integer code with predictorMatrix value -2. Random slopes are
  numeric predictors of the target with predictorMatrix value 2 (2l.norm / 2l.lmer / 2l.bin only).
* At least 2 clusters with observed target values; every observed value of a level-2 target is constant within its
  cluster, and a cluster is either fully observed or fully missing on it (a partially observed level-2 value would be
  overwritten or duplicated) - otherwise `i03.level2_inconsistent`. After each chain the engine verifies that the
  imputed level-2 values are constant within cluster (`mi.engine.invariant_failed` otherwise).
* Refusals: ordinal / nominal targets with more than 2 categories in a two-level plan (`i03.multilevel_categorical`,
  OWN-160-11); a second cluster variable for one target or crossed clusters (`i03.crossed`); nested clusters
  (`i03.three_level`); a method not matching level / type (`i03.method_level`); a missing / invalid cluster
  (`i03.cluster_invalid`). Wide-format plans for a fixed visit schedule are ordinary single-level plans on wide
  columns; declared per-visit measurement times that differ between units refuse them (`i03.irregular_time_wide`).
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

import numpy as np

from .capabilities import MIRefusal
from .missingness import CellState, FrozenView, same_level

DEFAULT_L1 = {"continuous": "2l.lmer", "binary": "2l.bin"}
DEFAULT_L2 = {"continuous": "2lonly.norm"}
CLUSTER_KINDS = ("cluster", "id")


class DesignRefusal(MIRefusal):
    """An MIRefusal carrying a v1.6.0 typed refusal id (core.refusals, declared in extensions/ws_mi.py), so the MI
    service's callers (plan assessment, engine entry, GUI) handle it like every other MI refusal."""

    def __init__(self, rid: str, detail: str = "", **info: Any):  # noqa: D401 - no super().__init__ lookup
        from ..core.refusals import lookup

        d = lookup(rid)
        self.capability_id, self.kind, self.detail, self.info = rid, "refusal", detail, info
        self.reason = d.reason + (f" ({detail})" if detail else "")
        self.alternative = d.alternative
        Exception.__init__(self, f"[{rid}] {self.reason}. Supported alternative: {d.alternative}")

    def to_dict(self) -> dict[str, Any]:
        return {"capability_id": self.capability_id, "kind": self.kind, "reason": self.reason, "detail": self.detail,
                "alternative": self.alternative, "info": {}}


def _codes(view: FrozenView, name: str) -> np.ndarray:
    return view.values[name].to_numpy(dtype=object)


def _key(x: Any) -> Any:
    return x if isinstance(x, str) else float(x)


def cluster_vars(view: FrozenView) -> list[str]:
    return [n for n, rec in view.membership.items() if rec.get("kind") in CLUSTER_KINDS and n in view.names]


def check_target(plan: Any, t: Any, view: FrozenView) -> list[Any]:
    """Validation of one two-level target (raises DesignRefusal); returns warning flags (none at present)."""
    from .plan import METHODS, MULTILEVEL_METHODS

    v = view.var(t.name)
    if t.method not in MULTILEVEL_METHODS:
        raise DesignRefusal("i03.method_level", f"{t.name}: {t.method} is not a two-level method but a cluster / "
                            "random slopes are given")
    level = METHODS[t.method]["level"]
    if v.is_categorical and len(v.levels or ()) > 2:
        raise DesignRefusal("i03.multilevel_categorical", f"{t.name} has {len(v.levels or ())} categories")
    if v.measure not in METHODS[t.method]["measures"]:
        raise DesignRefusal("i03.method_level", f"{t.name} is {v.measure}; {t.method} needs "
                            f"{'/'.join(METHODS[t.method]['measures'])}")
    c = t.cluster
    if not c or c not in plan.variables:
        raise DesignRefusal("i03.cluster_invalid", f"{t.name}: no cluster variable among the plan variables")
    if c == t.name or c in t.predictors or c in t.random:
        raise DesignRefusal("i03.cluster_invalid", f"{t.name}: the cluster variable {c} is not a predictor")
    if dict(plan.roles).get(c) != "key" or view.membership.get(c, {}).get("kind") not in CLUSTER_KINDS:
        raise DesignRefusal("i03.cluster_invalid", f"{c} is not a declared cluster / id key of the view")
    if (view.state(c) != CellState.OBSERVED).any():
        raise DesignRefusal("i03.cluster_invalid", f"{c}: {int((view.state(c) != CellState.OBSERVED).sum())} row(s) "
                            "without a cluster id")
    others = {u.cluster for u in plan.targets if u.cluster is not None}
    if len(others) > 1:
        raise DesignRefusal("i03.crossed", f"two cluster variables in one plan: {', '.join(sorted(others))}")
    for other in cluster_vars(view):
        if other != c and other in plan.variables:
            rel = _relation(view, c, other)
            if rel == "nested":
                raise DesignRefusal("i03.three_level", f"{c} and {other} are nested grouping keys")
            if rel == "crossed":
                raise DesignRefusal("i03.crossed", f"{c} and {other} are crossed grouping keys")
    if level == 2 and t.random:
        raise DesignRefusal("i03.method_level", f"{t.name}: random slopes apply to level-1 methods only")
    for r in t.random:
        if r not in t.predictors or view.var(r).is_categorical:
            raise DesignRefusal("i03.method_level", f"{t.name}: random slope {r} must be a numeric predictor")
    obs = view.state(t.name) == CellState.OBSERVED
    cl = _codes(view, c)
    groups_obs = {_key(x) for x, o in zip(cl, obs) if o}
    if len(groups_obs) < 2:
        raise DesignRefusal("i03.cluster_invalid", f"{t.name}: fewer than 2 clusters with observed values")
    if level == 2:
        level2_consistency(view, t.name, c)
    return []


def level2_consistency(view: FrozenView, name: str, cluster: str) -> None:
    obs = view.state(name) == CellState.OBSERVED
    miss = view.missing_mask(name)
    vals = view.values[name].to_numpy(dtype=object)
    by: dict[Any, list[tuple[bool, bool, Any]]] = {}
    for g, o, m, x in zip(_codes(view, cluster), obs, miss, vals):
        by.setdefault(_key(g), []).append((bool(o), bool(m), x))
    for g, rows in by.items():
        seen = [x for o, _m, x in rows if o]
        if seen and len({_key(x) for x in seen}) > 1:
            raise DesignRefusal("i03.level2_inconsistent", f"{name} differs within cluster {g!r}")
        if seen and any(m for _o, m, _x in rows):
            raise DesignRefusal("i03.level2_inconsistent", f"{name} is observed in some rows and missing in others "
                                f"of cluster {g!r}")


def _relation(view: FrozenView, a: str, b: str) -> str:
    """'nested' when every unit of one key lies in one unit of the other; 'crossed' when both share units across
    each other; '' when unrelated (e.g. an id key that equals the cluster partition)."""
    ka, kb = (_codes(view, a), _codes(view, b))
    pairs = {(_key(x), _key(y)) for x, y in zip(ka, kb) if x is not None and y is not None}
    a_to_b: dict[Any, set] = {}
    b_to_a: dict[Any, set] = {}
    for x, y in pairs:
        a_to_b.setdefault(x, set()).add(y)
        b_to_a.setdefault(y, set()).add(x)
    a_in_one = all(len(s) == 1 for s in a_to_b.values())
    b_in_one = all(len(s) == 1 for s in b_to_a.values())
    if a_in_one and b_in_one:
        return ""                                  # the same partition under two names
    if a_in_one or b_in_one:
        return "nested"
    return "crossed"


def recommend(view: FrozenView, targets: Iterable[str], cluster: str, *, level2: Iterable[str] = (),
              random_slopes: Mapping[str, Sequence[str]] | None = None, methods: Mapping[str, str] | None = None,
              **kw: Any) -> Any:
    """A two-level recommendation: plan.recommend for the roles / predictors / m rule, then each target's method set
    to the two-level default for its level and type (rationale recorded); the cluster stays a key. Returns a
    plan.Recommendation whose flags come from the full assessment."""
    from . import plan as PL

    level2 = set(level2)
    rs = {k: tuple(v) for k, v in (random_slopes or {}).items()}
    methods = dict(methods or {})
    if cluster not in view.names:
        raise DesignRefusal("i03.cluster_invalid", f"{cluster} is not in the frozen view")
    aux = list(kw.pop("auxiliaries", ()) or ())
    rec = PL.recommend(view, targets, auxiliaries=aux + ([cluster] if cluster not in aux else []), **kw)
    plan = rec.plan
    new, rat = [], list(plan.rationale)
    for t in plan.targets:
        v = view.var(t.name)
        if v.is_categorical and len(v.levels or ()) > 2:
            raise DesignRefusal("i03.multilevel_categorical", f"{t.name} has {len(v.levels or ())} categories")
        if t.name in level2:
            m = methods.get(t.name) or DEFAULT_L2.get(v.measure)
        else:
            m = methods.get(t.name) or DEFAULT_L1.get(v.measure)
        if m is None:
            raise DesignRefusal("i03.method_level", f"{t.name} ({v.measure}, level {2 if t.name in level2 else 1}) has "
                                "no two-level method")
        new.append(PL.TargetSpec(t.name, m, t.predictors, None, None, None, cluster, rs.get(t.name, ())))
        txt = (f"{t.name} ({v.measure}, level {2 if t.name in level2 else 1}): {m} ({PL.METHODS[m]['label']}) with "
               f"cluster {cluster} (predictorMatrix -2)")
        if rs.get(t.name):
            txt += f" and random slopes of {', '.join(rs[t.name])} (code 2)"
        txt += ". Level-2 values are imputed once per cluster and broadcast." if t.name in level2 else "."
        rat.append((f"method:{t.name}:2l", txt))
    plan = plan.with_changes(targets=tuple(new), rationale=tuple(rat))
    flags = PL.assess(plan, view, kw.get("limits"))
    return PL.Recommendation(plan, flags, rec.m_rule, PL.estimate(plan, view))


def check_wide_schedule(times: Mapping[str, Sequence[Any]], *, tolerance: float = 0.0) -> None:
    """Wide-format plan for a fixed visit schedule: `times` = visit column -> the declared measurement time of each
    unit (row) for that visit. Refused when any visit's times differ between units by more than `tolerance`
    (i03.irregular_time_wide): wide columns would then mix different occasions."""
    for visit, col in times.items():
        vals = [float(x) for x in col if x is not None and x == x]
        if vals and max(vals) - min(vals) > tolerance:
            raise DesignRefusal("i03.irregular_time_wide", f"visit {visit}: times range from {min(vals):g} to "
                                f"{max(vals):g}")


def verify_level2(plan: Any, view: FrozenView, imputed: Mapping[str, np.ndarray]) -> str:
    """'' when every level-2 target's completed values are constant within cluster; else a problem text (engine)."""
    from .plan import METHODS

    for t in plan.targets:
        if t.method not in METHODS or METHODS[t.method].get("level") != 2 or t.name not in imputed:
            continue
        col = view.values[t.name].to_numpy(dtype=float).copy()
        col[np.flatnonzero(view.missing_mask(t.name))] = imputed[t.name]
        by: dict[Any, set] = {}
        for g, x in zip(_codes(view, t.cluster), col):
            if x == x:
                by.setdefault(_key(g), set()).add(float(x))
        bad = [g for g, s in by.items() if len(s) > 1]
        if bad:
            return f"{t.name}: level-2 values differ within cluster(s) {bad[:3]}"
    return ""
