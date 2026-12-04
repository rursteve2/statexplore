"""When may AIC / BIC differences be shown? (EXT-A3-06, shared by every comparison table and ranking.)

An information-criterion DIFFERENCE is meaningful only between ordinary likelihoods of the SAME response values (same
coding) on the SAME rows, with the same offset, estimated with the same kind of likelihood. Each fit is described by
its comparison signature; a difference is computed only when every part is RECORDED and IDENTICAL for all fits, and
the likelihood is an ordinary one. Otherwise the delta cells stay blank and the reason is stated.

Parts (all required):
  response    fingerprint of the analysed outcome values (incl. factor levels / codes; sx_identity "response")
  rows        fingerprint of the analysed rows (sx_identity "rows" or the sample-flow row-position SHA-256)
  coding      the outcome coding (event / reference category / level order) as a canonical string; "default" when the
              family has none to choose
  likelihood  "ml" (ordinary maximum likelihood), "reml" (only with allow_reml: identical fixed part, covariance
              comparison), anything else ("quasi", "gee", "same_fit", "") is never compared
  offset      "none", or the identity of the offset / exposure term
"""
from __future__ import annotations

import json
from typing import Any, Iterable, Mapping

PARTS = ("response", "rows", "coding", "likelihood", "offset")
_NAMES = {"response": "outcome values", "rows": "analysed rows", "coding": "outcome coding",
          "likelihood": "likelihood type", "offset": "offset / exposure"}


def signature(*, response: Any, rows: Any, coding: Any = "default", likelihood: Any, offset: Any = "none"
              ) -> dict[str, Any]:
    return {"response": response, "rows": rows, "coding": coding, "likelihood": likelihood, "offset": offset}


def coding_of(options: Mapping[str, Any] | None) -> str:
    """Canonical outcome coding from analysis options (event / reference / level order); "default" when none."""
    o = options or {}
    keep = {k: o[k] for k in ("event", "reference", "outcome_reference", "levels", "order", "outcome_order")
            if k in o and o[k] not in (None, "", [])}
    return json.dumps(keep, sort_keys=True, default=str) if keep else "default"


def offset_of(variables: Mapping[str, Any] | None) -> str:
    """Offset identity from analysis variables: the exposure variable (entered as log offset) or "none"."""
    v = (variables or {}).get("exposure")
    if isinstance(v, (list, tuple)):
        v = v[0] if v else None
    if isinstance(v, Mapping):
        v = v.get("alias") or v.get("name")
    return f"log({v})" if v else "none"


def why_not_comparable(sigs: Iterable[Mapping[str, Any]], *, allow_reml: bool = False) -> str:
    """'' when AIC / BIC differences may be shown between these fits, else the reason (EXT-A3-06)."""
    sigs = list(sigs)
    if len(sigs) < 2:
        return "only one likelihood fit"
    for part in PARTS:                     # recorded parts that differ first (the most specific reason) ...
        vals = {json.dumps(s.get(part), sort_keys=True, default=str) for s in sigs if s.get(part) not in (None, "")}
        if len(vals) > 1:
            if part == "rows":
                return "the likelihood fits use different rows: differences not computed"
            if part == "likelihood":
                continue
            return f"the fits differ in {_NAMES[part]}: AIC / BIC are not comparable, so differences are not computed"
    for part in PARTS:                     # ... then any part that is not recorded
        if any(s.get(part) in (None, "") for s in sigs):
            return f"the {_NAMES[part]} identity is not recorded for every fit, so differences are not computed"
    kinds = {str(s["likelihood"]).lower() for s in sigs}
    bad = kinds - ({"ml", "reml"} if allow_reml else {"ml"})
    if bad:
        return (f"{', '.join(sorted(bad))} fits have no ordinary likelihood comparable here (quasi-likelihood, GEE or "
                "REML values are never differenced)")
    if len(kinds) > 1:
        return "the fits differ in likelihood type: AIC / BIC are not comparable, so differences are not computed"
    return ""


def deltas(values: list[Any], ok: bool) -> list[float | None]:
    """value - min(value) for each fit when `ok`, else None for every fit (blank cells)."""
    if not ok:
        return [None] * len(values)
    nums = [float(v) for v in values if v is not None]
    if not nums:
        return [None] * len(values)
    m = min(nums)
    return [None if v is None else float(v) - m for v in values]
