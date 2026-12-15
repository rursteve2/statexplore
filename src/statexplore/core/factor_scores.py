"""v1.6.0 D01 x F08: factor scores of a STORED exploratory factor analysis saved as a derived variable.

Contract (docs/v1.6.0/WS_IFIX_NOTES.md, task 4):
- Source of truth: a stored `fa_efa` result with factor scores (values["scores"]: method, rows, center, scale, weights,
  values). Nothing is refitted: the derived variable applies the stored weights W (items x factors) to the items
  standardized with the stored TRAINING means / SDs: score_j = sum_i W[i, j] (x_i - center_i) / scale_i.
- Rows with any missing item get no score (NA; never imputed), as in F08 (f08.scores.missing_items).
- Binding: the derived spec (op `factor_score`) carries the whole solution block (result id, method, items in order,
  factor names, center, scale, weights) and its SHA-256 digest (`sx-factor-solution/1`, canonical JSON). Validation
  recomputes the digest and refuses any mismatch (`d01.derive.factor_solution_mismatch`); at creation the scores
  computed on the dataset must reproduce the stored scores on the stored rows (relative 1e-10), otherwise the data are
  not the data the solution was fitted on and the derivation is refused (same id). The lineage node records the spec
  params, so the solution id and digest are part of the derived variable's provenance.
- A result without stored scores (other kinds, scores = "none", matrix input) is refused
  (`d01.derive.factor_scores_unavailable`).
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any

import numpy as np
import pandas as pd

SCHEMA = "sx-factor-solution/1"
FIELDS = ("schema", "result_id", "method", "items", "factors", "center", "scale", "weights")


def solution_digest(sol: dict[str, Any]) -> str:
    """SHA-256 of the canonical JSON of the solution block (sorted keys, no whitespace, finite floats only)."""
    canon = json.dumps({k: sol[k] for k in FIELDS}, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def _refuse(rid: str, detail: str):
    """Inside derive validation (Dataset converts it to DerivedRefused)."""
    from .derive import DeriveRefused

    return DeriveRefused(rid, detail)


def _refused(rid: str, detail: str):
    """Outside derive validation: the dataset's typed refusal (a core.refusals.Refused and a DatasetError)."""
    from .dataset import DerivedRefused

    return DerivedRefused(rid, detail)


def check_solution(sol: Any, digest: Any, sources: list[str], factor: Any) -> None:
    """Structural + digest check of a factor_score spec (raises DeriveRefused d01.derive.factor_solution_mismatch)."""
    rid = "d01.derive.factor_solution_mismatch"
    if not isinstance(sol, dict) or set(sol) != set(FIELDS) or sol.get("schema") != SCHEMA:
        raise _refuse(rid, "the solution block is missing or has unexpected fields")
    items, factors = sol["items"], sol["factors"]
    W = sol["weights"]
    ok = (isinstance(items, list) and isinstance(factors, list) and items and factors
          and isinstance(sol["center"], list) and isinstance(sol["scale"], list) and isinstance(W, list)
          and len(sol["center"]) == len(sol["scale"]) == len(W) == len(items)
          and all(isinstance(r, list) and len(r) == len(factors) for r in W))
    if not ok:
        raise _refuse(rid, "inconsistent dimensions of items, factors, centres, scales and weights")
    nums = [*sol["center"], *sol["scale"], *(x for r in W for x in r)]
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in nums) \
            or not all(s > 0 for s in sol["scale"]):
        raise _refuse(rid, "non-finite centre / weight or non-positive scale")
    if not isinstance(digest, str) or digest != solution_digest(sol):
        raise _refuse(rid, "the solution digest does not match the stored solution (edited or corrupted)")
    if list(sources) != list(items):
        raise _refuse(rid, "the score's sources must be the solution's items in solution order")
    if factor not in factors:
        raise _refuse(rid, f"factor {factor!r} is not one of the solution's factors {factors}")


def compute_scores(sol: dict[str, Any], factor: str, cols: list[pd.Series]) -> pd.Series:
    j = sol["factors"].index(factor)
    m = pd.concat([pd.to_numeric(c, errors="coerce").astype(float) for c in cols], axis=1)
    out = pd.Series(0.0, index=m.index)
    for i in range(len(cols)):          # explicit left-to-right sum (same order as the R twin)
        out = out + (m.iloc[:, i] - sol["center"][i]) / sol["scale"][i] * sol["weights"][i][j]
    return out.where(m.notna().all(axis=1))


def scores_block(result: Any) -> Any:
    """values.supplement.factor.scores of a stored factor result (as written by analysis.factor)."""
    sup = ((getattr(result, "values", None) or {}).get("supplement") or {})
    fac = sup.get("factor") if isinstance(sup, dict) else None
    return fac.get("scores") if isinstance(fac, dict) else None


def solution_from_result(result: Any) -> dict[str, Any]:
    """The solution block of a stored fa_efa result with factor scores (refuses anything else)."""
    rid = "d01.derive.factor_scores_unavailable"
    if getattr(result, "kind", None) != "fa_efa":
        raise _refused(rid, f"result kind {getattr(result, 'kind', None)!r} is not an exploratory factor analysis")
    sc = scores_block(result)
    if not isinstance(sc, dict) or not sc.get("weights") or sc.get("method") in (None, "none"):
        raise _refused(rid, "the stored EFA result has no factor scores (scores = none, matrix input or refused)")
    items = [v["name"] if isinstance(v, dict) else str(v)
             for v in (((result.inputs or {}).get("variables") or {}).get("items") or [])]
    tabs = [t for t in result.tables if t.name == "Factor score weights"]
    if len(tabs) != 1 or not items:
        raise _refused(rid, "the stored result lacks its factor-score weight table or item list")
    factors = [str(c) for c in tabs[0].columns]
    W = [[float(x) for x in (w if isinstance(w, list) else [w])] for w in sc["weights"]]
    as_list = lambda v: [float(x) for x in (v if isinstance(v, list) else [v])]
    sol = {"schema": SCHEMA, "result_id": str(result.id), "method": str(sc["method"]), "items": items,
           "factors": factors, "center": as_list(sc["center"]), "scale": as_list(sc["scale"]), "weights": W}
    # the weight table shown with the result must be the stored weights (no second source of truth)
    shown = [[float(x) for x in r] for r in tabs[0].rows]
    if shown != W:
        raise _refused("d01.derive.factor_solution_mismatch", "the shown weight table differs from the stored weights")
    return sol


def factor_score_spec(result: Any, factor: str, name: str, label: str = ""):
    """A DerivedSpec (op factor_score) bound to the stored solution of `result` (validated by Dataset.add_derived)."""
    from .derive import DerivedSpec

    sol = solution_from_result(result)
    return DerivedSpec(name=name, op="factor_score", sources=list(sol["items"]),
                       params={"solution": sol, "solution_digest": solution_digest(sol), "factor": factor},
                       label=label or f"Factor score {factor} ({sol['method']}) of EFA result {sol['result_id']}")


def verify_against_result(ds: Any, spec: Any, result: Any, tol: float = 1e-10) -> None:
    """Creation-time binding: the scores computed on `ds` reproduce the stored scores on the stored rows."""
    sol = spec.params["solution"]
    sc = scores_block(result)
    j = sol["factors"].index(spec.params["factor"])
    vals = sc["values"][j] if isinstance(sc["values"], list) else sc["values"]
    vals = vals if isinstance(vals, list) else [vals]
    rows = sc["rows"] if isinstance(sc["rows"], list) else [sc["rows"]]
    got = compute_scores(sol, spec.params["factor"], [ds.analysis_column(s) for s in sol["items"]])
    pos = {int(i) + 1: k for k, i in enumerate(ds.raw.index)}      # R row names are 1-based raw positions
    try:
        mine = np.array([got.iloc[pos[int(r)]] for r in rows], float)
    except KeyError:
        raise _refused("d01.derive.factor_solution_mismatch", "a scored row of the solution is not in this dataset") from None
    want = np.array(vals, float)
    if mine.shape != want.shape or not np.all(np.abs(mine - want) <= tol * np.maximum(1.0, np.abs(want))):
        raise _refused("d01.derive.factor_solution_mismatch", "the data differ from the data the solution was fitted "
                      "on (the stored scores are not reproduced)")


def add_factor_score(ds: Any, result: Any, factor: str, name: str, *, confirmed: bool = False, label: str = ""):
    """Create the derived variable (D01 lineage node, confirmation recorded) after the binding checks."""
    spec = factor_score_spec(result, factor, name, label)
    ds.preview_derived(spec)                 # every derive check (names, sources, solution digest) first
    verify_against_result(ds, spec, result)
    return ds.add_derived(spec, confirmed=confirmed,
                          extra={"factor_solution": {"result_id": spec.params["solution"]["result_id"],
                                                     "digest": spec.params["solution_digest"]}})
