"""Typed result records (W1.01, Architecture contract section 4) -- PROVISIONAL (directive SX-REV4-W0W1-01, track 2).

A typed record is DERIVED from an existing AnalysisResult by a versioned adapter; the stored result, its tables, its
identity and every caller stay unchanged (backward compatible: old projects and exports are read exactly as before).
Numbers come from the numeric table cells the R worker returned, never from formatted display strings.

First vertical slice: the four t-test capabilities (C01-C04). Any other analysis, an unknown table layout or a
configuration the registry does not declare is refused (TypedResultError), never approximated.
"""
from __future__ import annotations

import math
from typing import Any

from statexplore.core import registry as reg
from statexplore.core.identity import digest
from statexplore.core.schema import AnalysisResult, Status

TYPED_SCHEMA = "sx-typed-result/0.1-provisional"

# execution status (Architecture section 3), distinct from the capability's feature status
_EXECUTION = {Status.OK: "ok", Status.WARNING: "warning", Status.INVALID: "invalid_input", Status.FAILED: "fit_failed",
              Status.CANCELLED: "cancelled"}

_TEST_TABLE = {"t_one_sample": "One-sample t-test", "t_independent": "Independent-samples t-test (Student)",
               "t_welch": "Welch t-test", "t_paired": "Paired-samples t-test"}
_ESTIMATE_COLUMN = {"t_one_sample": "mean", "t_independent": "difference", "t_welch": "difference",
                    "t_paired": "mean_difference"}


class TypedResultError(ValueError):
    pass


def _table(result: AnalysisResult, name: str) -> list[dict[str, Any]]:
    hits = [t for t in result.tables if t.name == name]
    if len(hits) != 1:
        raise TypedResultError(f"{result.kind}: expected exactly one table {name!r}, found {len(hits)}")
    t = hits[0]
    if len(set(t.columns)) != len(t.columns) or any(len(r) != len(t.columns) for r in t.rows):
        raise TypedResultError(f"{result.kind}: malformed table {name!r}")
    return [dict(zip(t.columns, r)) for r in t.rows]


def _num(v: Any, what: str) -> float | None:
    """A numeric cell: a JSON number (finite), or None when R returned NA. Strings and booleans are refused."""
    if v is None:
        return None
    if type(v) not in (int, float):
        raise TypedResultError(f"{what}: not a number ({type(v).__name__})")
    if not math.isfinite(v):
        raise TypedResultError(f"{what}: not finite")
    return float(v)


def _log10_p(p: float | None) -> dict[str, Any]:
    if p is None:
        return {"value": None, "status": "unavailable", "reason": "p not returned"}
    if p == 0.0:   # the t path returns R's p value; a zero here is an underflow whose log tail was not computed
        return {"value": None, "status": "unavailable", "reason": "p underflowed to 0; log tail not computed for this test yet"}
    return {"value": math.log10(p), "status": "ok", "reason": ""}


def _interval(r: dict[str, Any], alt: str, conf: float) -> dict[str, Any]:
    """t interval. R's infinite bound of a one-sided interval arrives as JSON null (jsonlite na = "null"): it is typed
    as the unbounded side, never as a missing value; a missing bound anywhere else is refused."""
    low, high = _num(r.get("ci_low"), "ci_low"), _num(r.get("ci_high"), "ci_high")
    open_side = {"greater": "high", "less": "low"}.get(alt)
    for side, v in (("low", low), ("high", high)):
        if v is None and side != open_side:
            raise TypedResultError(f"confidence bound {side} missing")
        if v is not None and side == open_side:
            raise TypedResultError(f"one-sided ({alt}) interval has a finite {side} bound")
    return {"low": low, "high": high, "level": conf, "sides": alt, "unbounded": open_side}


def test_identity(result: AnalysisResult, cap: reg.Capability) -> str:
    """Identity of the TEST (not a model fit): capability configuration, data view and the exact request.
    Same rows and settings -> same ID; a different view with the same n, other options or roles -> another ID."""
    prov = result.values.get("analysis_provenance") or {}
    if not prov.get("view_id") or not prov.get("content_id"):
        raise TypedResultError("result has no verified data identity (provenance): no test ID")
    request = {"variables": {k: [v["name"] for v in vs] for k, vs in (result.inputs.get("variables") or {}).items()},
               "options": result.inputs.get("options") or {}, "filters": result.inputs.get("filters") or [],
               "treatments": result.inputs.get("treatments") or []}
    return digest({"kind": "test", "config_id": cap.config_id, "content_id": prov["content_id"],
                   "view_id": prov["view_id"], "request": request})


def typed_record(result: AnalysisResult) -> dict[str, Any]:
    """The typed record of a t-test result (C01-C04). Raises TypedResultError for anything it cannot type exactly."""
    if result.kind not in _TEST_TABLE:
        raise TypedResultError(f"{result.kind}: no typed adapter yet (W1.01 first slice covers C01-C04)")
    opts = result.inputs.get("options") or {}
    try:
        cap = reg.configured(result.kind, opts)
    except reg.RegistryError as e:
        raise TypedResultError(str(e)) from None
    alt, conf = opts.get("alternative", "two.sided"), opts.get("conf", 0.95)
    prov = result.values.get("analysis_provenance") or {}
    rec: dict[str, Any] = {
        "schema": TYPED_SCHEMA, "registry_version": reg.REGISTRY_VERSION,
        "capability_id": cap.capability_id, "config_id": cap.config_id, "production_key": cap.production_key,
        "feature_status": cap.feature_status.value, "status": _EXECUTION[result.status],
        "limitations": list(cap.limitations), "result_id": result.id, "created_at": result.created_at,
        "source": {"content_id": prov.get("content_id"), "view_id": prov.get("view_id"),
                   "input_sha256": prov.get("input_sha256"), "verified": bool(prov.get("view_id"))},
        "engine": {"engine": result.engine.engine, "version": result.engine.version, "native_call": cap.engine,
                   "packages": dict(result.engine.packages)},
        "warnings": list(result.messages),
    }
    if result.status not in (Status.OK, Status.WARNING):
        rec.update(test_id=None, sample=None, estimand=None, hypotheses=[], effects=[],
                   unavailable_reason=f"execution status {rec['status']}")
        return rec
    rec["test_id"] = test_identity(result, cap)
    row = _table(result, _TEST_TABLE[result.kind])
    if len(row) != 1:
        raise TypedResultError(f"{result.kind}: test table must have one row")
    r = row[0]
    n_excl = result.values.get("n_excluded", 0)
    rec["sample"] = {"n_used": result.n_used, "n_excluded": n_excl, "policy": cap.sample_policy,
                     "unit": "pairs" if result.kind == "t_paired" else "rows"}
    if result.kind == "t_paired" and _num(r.get("n_pairs"), "n_pairs") != result.n_used:
        raise TypedResultError("t_paired: n_pairs differs from n_used")
    null = cap.null_value if cap.null_value is not None else _num(r.get("test_value"), "test_value")
    rec["estimand"] = {"quantity": cap.estimand, "orientation": cap.orientation, "null": null,
                       "alternative": alt, "confidence_level": conf,
                       "interval": ("two-sided" if alt == "two.sided" else f"one-sided ({alt})") + " " + cap.interval}
    est = _num(r.get(_ESTIMATE_COLUMN[result.kind]), "estimate")
    p = _num(r.get("p"), "p")
    rec["hypotheses"] = [{
        "label": cap.estimand, "estimate": est, "statistic": {"name": "t", "value": _num(r.get("t"), "t")},
        "distribution": {"name": "t", "df": _num(r.get("df"), "df"), "rule": cap.inference},
        "p_raw": p, "log10_p": _log10_p(p), "p_adjusted": None, "family": None,
        "ci": _interval(r, alt, conf)}]
    effects = []
    defs = {e.measure: e for e in cap.effects}
    for e in _table(result, "Effect size"):
        d = defs.get(e.get("measure"))
        if d is None:
            raise TypedResultError(f"{result.kind}: effect {e.get('measure')!r} is not declared by {cap.capability_id}")
        effects.append({"measure": d.measure, "estimand": d.estimand, "denominator": d.denominator,
                        "orientation": d.orientation, "null": 0.0, "estimate": _num(e.get("estimate"), "effect"),
                        "ci": {"low": _num(e.get("ci_low"), "effect ci_low"), "high": _num(e.get("ci_high"), "effect ci_high"),
                               "level": conf, "sides": "two.sided", "method": d.ci_method, "status": d.ci_status.value}})
    if sorted(x["measure"] for x in effects) != sorted(defs):
        raise TypedResultError(f"{result.kind}: effect table does not match the declared effects")
    rec["effects"] = effects
    return rec
