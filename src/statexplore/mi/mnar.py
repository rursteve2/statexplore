"""Delta-adjusted MNAR sensitivity imputation, engine side of M11 (v1.5.0, OD14; route MI-R21).

Verified methods (native mice 3.20.0, V15-PF10a):

* continuous target: `mice.impute.mnar.norm` - the Bayesian normal-model draw of `norm` plus a fixed shift delta in
  OUTCOME UNITS for every imputed (missing) cell of that target: y_imp = x b* + delta + e s*;
* binary target: `mice.impute.mnar.logreg` - the logistic draw of `logreg` with delta added to the LOG-ODDS of the
  second declared category for every imputed cell.

Observed cells are never changed (only `where` cells are drawn). Ordinal and nominal targets have no verified MNAR route
here and are refused (`mi.mnar.unsupported_type`); clustered / repeated-measures data are refused
(`mi.mnar.multilevel`); a delta must be finite and exactly representable as positional decimal text; a target with
declared bounds is refused (`mi.mnar.constraint`, a shift is never clamped).

Zero-delta reference: mnar.norm(delta = 0) and mnar.logreg(delta = 0) add an exact zero to the same computation as
`norm` / `logreg`, so with the same streams they are BIT-IDENTICAL to the MAR plan that uses `norm` / `logreg` for those
targets (`mar_reference_plan`); they are not identical to a PMM plan, and no such equality is claimed.

Scenarios are prespecified (`DeltaScenario`), each gets its own `scenario_hash` and plan id, and all scenarios of a
grid share the seed and streams (common random numbers, so differences between scenarios reflect delta, not Monte Carlo
noise). The comparison / tipping-point presentation is the pooling workstream's; nothing here selects a delta.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from ..core.identity import digest
from .capabilities import MIRefusal
from .missingness import FrozenView
from .plan import MNAR_METHODS, ImputationPlan, TargetSpec, assess

SCALES = {"continuous": "outcome units (added to every imputed value of the target)",
          "binary": "log-odds of the second declared category (added to the linear predictor of every imputed cell)"}


@dataclass(frozen=True)
class DeltaScenario:
    """A prespecified MNAR scenario: target -> delta (sign = direction: positive shifts imputed values up / raises the
    odds of the second category)."""

    deltas: tuple[tuple[str, float], ...]
    label: str = ""

    @classmethod
    def of(cls, deltas: Mapping[str, float], label: str = "") -> "DeltaScenario":
        return cls(tuple(sorted((str(k), v) for k, v in deltas.items())), label)

    def to_dict(self) -> dict[str, Any]:
        return {"deltas": [[k, v] for k, v in self.deltas], "label": self.label}

    @property
    def scenario_id(self) -> str:
        return digest(["sx-mi-delta-scenario", [[k, float(v)] for k, v in self.deltas], self.label])


def _multilevel(view: FrozenView, plan: ImputationPlan) -> str:
    for name, rec in view.membership.items():
        if rec.get("kind") == "cluster" and rec.get("units", 0) > 0:
            return f"{name} is a cluster variable of the view"
        if rec.get("kind") == "id" and rec.get("rows_per_unit_max", 1) > 1:
            return f"{name} identifies repeated rows of the same unit"
    for v in view.variables:
        if v.name in plan.variables and v.role in ("cluster", "psu", "strata"):
            return f"{v.name} is a {v.role} design variable"
    return ""


def _check_delta(name: str, d: Any) -> float:
    import numpy as np

    if isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d):
        raise MIRefusal("mi.mnar.delta_invalid", f"{name}: {d!r}")
    t = np.format_float_positional(float(d), unique=True, trim="-")
    if float(t) != float(d):
        raise MIRefusal("mi.mnar.delta_invalid", f"{name}: {d!r} has no exact decimal text")
    return float(d)


def mnar_plan(base: ImputationPlan, view: FrozenView, scenario: DeltaScenario) -> ImputationPlan:
    """The MNAR plan of `scenario`: each named target switches to mnar.norm / mnar.logreg with its delta; everything
    else (predictors, visit order, other targets and their methods, m, maxit, seed, streams) is the base plan's."""
    if not scenario.deltas:
        raise MIRefusal("mi.mnar.no_target", "empty scenario")
    why = _multilevel(view, base)
    if why:
        raise MIRefusal("mi.mnar.multilevel", why)
    deltas = {}
    for name, d in scenario.deltas:
        t = base.target(name)                                    # mi.mnar.no_target if not a target
        v = view.var(name)
        if v.measure not in MNAR_METHODS:
            raise MIRefusal("mi.mnar.unsupported_type", f"{name} is {v.measure}")
        if t.lower is not None or t.upper is not None:
            raise MIRefusal("mi.mnar.constraint", name)
        if v.measure == "binary" and len(v.levels or ()) != 2:
            raise MIRefusal("mi.mnar.unsupported_type", f"{name} does not have exactly two declared categories")
        deltas[name] = _check_delta(name, d)
    targets = tuple(TargetSpec(t.name, MNAR_METHODS[view.var(t.name).measure], t.predictors, None)
                    if t.name in deltas else t for t in base.targets)
    plan = base.with_changes(targets=targets, mnar=tuple((k, deltas[k]) for k in sorted(deltas)),
                             scenario_label=scenario.label,
                             rationale=base.rationale + tuple(
                                 (f"mnar:{k}", f"MNAR sensitivity: {k} imputed by {MNAR_METHODS[view.var(k).measure]} "
                                  f"with delta = {deltas[k]!r} on the scale of {SCALES[view.var(k).measure]}; observed "
                                  "cells unchanged. A sensitivity assumption, not an estimate of the mechanism.")
                                 for k in sorted(deltas)))
    assess(plan, view)
    return plan


def mar_reference_plan(base: ImputationPlan, view: FrozenView, scenario: DeltaScenario) -> ImputationPlan:
    """The MAR plan that a zero-delta scenario reproduces bit-for-bit: the scenario's targets use `norm` (continuous) /
    `logreg` (binary) - the models mnar.norm / mnar.logreg shift - everything else unchanged."""
    m = {"continuous": "norm", "binary": "logreg"}
    names = {k for k, _ in scenario.deltas}
    targets = tuple(TargetSpec(t.name, m[view.var(t.name).measure], t.predictors, None)
                    if t.name in names and view.var(t.name).measure in m else t for t in base.targets)
    plan = base.with_changes(targets=targets, mnar=(), scenario_label="MAR reference (delta = 0 equivalent)")
    assess(plan, view)
    return plan


def run_scenarios(base: ImputationPlan, view: FrozenView, scenarios: Iterable[DeltaScenario], workdir: Any,
                  **kw: Any) -> list[Any]:
    """Run each prespecified scenario (same seed and streams for all: common random numbers). Returns one
    ImputationSet per scenario, each with its plan id and scenario hash in the manifest."""
    from pathlib import Path

    from . import engine

    out = []
    for i, sc in enumerate(scenarios):
        plan = mnar_plan(base, view, sc)
        out.append(engine.run(plan, view, Path(workdir) / f"scenario_{i + 1}", **kw))
    return out
