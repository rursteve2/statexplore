"""v1.7.1 (AUD170-002, OWN-171-16): read-time notices for ML / MLR results that v1.7.0 fitted with lavaan's unit-dependent
numerics (docs/v1.7.1/WS_PRE_NOTES.md, "Root cause"). Results of the corrected version carry `numerical_method`.

What a record tells about units: the fitted variances and means, computed here from its own parameter table, and the
largest eigenvalue of the sample covariance matrix from its preflight (from the data, so it also exposes a wrong
solution). The limits come from 1,438 fits of the v1.7.0 call: with every standard deviation between 0.02 and 30, none 300
times another and no mean beyond 1,000 standard deviations, estimates, standard errors, chi-square, CFI and TLI were right
(estimates within 0.01 standard errors). Residual z values and the list of modification indices were wrong much earlier.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

SAFE_SD, SAFE_RATIO, SAFE_MEAN = (0.02, 30.0), 300.0, 1e3
SAFE_SD_DETAIL = (0.5, 2.0)          # residual z values, modification indices
KEEP = " The stored record is unchanged."
EFFECT = ("the version that fitted it could then return wrong estimates, standard errors, chi-square, CFI and TLI without any "
          "warning. Do not report this result: refit the model in this version.")


def _moments(params: list[dict[str, Any]]) -> dict[str, tuple[float, float]]:
    """observed variable -> (fitted standard deviation, |mean|), the most extreme group; {} when it cannot be computed."""
    obs: dict[str, tuple[float, float]] = {}
    latent = {p["lhs"] for p in params if p.get("op") == "=~"}
    for g in sorted({p.get("group") or 0 for p in params if p.get("op") in ("=~", "~", "~~", "~1")}):
        rows = [p for p in params if (p.get("group") or 0) == g and p.get("op") in ("=~", "~", "~~", "~1")]
        names = sorted({n for p in rows for n in (p["lhs"], p.get("rhs")) if n})
        ix, k = {n: i for i, n in enumerate(names)}, len(names)
        A, S, m = np.zeros((k, k)), np.zeros((k, k)), np.zeros(k)
        for p in rows:
            v = p.get("est")
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
                return {}
            a, b = ix[p["lhs"]], ix.get(p.get("rhs") or "")
            if p["op"] == "~1":
                m[a] = v
            elif p["op"] == "~~":
                S[a, b] = S[b, a] = v
            else:
                A[(b, a) if p["op"] == "=~" else (a, b)] = v
        try:
            B = np.linalg.inv(np.eye(k) - A)
        except np.linalg.LinAlgError:
            return {}
        var, mean = np.diag(B @ S @ B.T), B @ m
        for n in names:
            if n in latent:
                continue
            if not var[ix[n]] > 0:
                return {}
            now = (math.sqrt(var[ix[n]]), abs(float(mean[ix[n]])))
            if n not in obs or abs(math.log(now[0])) > abs(math.log(obs[n][0])):
                obs[n] = now
    return obs


def _uses_ml(c: dict[str, Any]) -> bool:
    model = c.get("model") or c.get("base_model") or {}
    return ((c.get("options") or model.get("options") or {}).get("estimator")) in ("ML", "MLR")


def finding(c: dict[str, Any], params: list[dict[str, Any]]) -> tuple[str, str]:
    """('main' | 'detail' | 'unknown' | '', what the record shows)"""
    obs = _moments(params) if params else {}
    if not obs:
        return "unknown", ""
    sd = {n: v[0] for n, v in obs.items()}
    lo, hi = min(sd, key=lambda n: sd[n]), max(sd, key=lambda n: sd[n])
    for n in (hi, lo):
        if not SAFE_SD[0] <= sd[n] <= SAFE_SD[1]:
            return "main", f"{n} has a standard deviation of about {sd[n]:.3g}"
    for x in (c.get("preflight") or {}).get("covariance") or []:
        top = x.get("max_eigenvalue")               # not larger than the sum of the variances
        if isinstance(top, (int, float)) and math.sqrt(max(top, 0.0) / len(sd)) > SAFE_SD[1]:
            return "main", f"a variable has a standard deviation above {SAFE_SD[1]:g}"
    if sd[hi] / sd[lo] >= SAFE_RATIO:
        return "main", (f"the standard deviations differ by a factor of about {sd[hi] / sd[lo]:,.0f} ({lo}: {sd[lo]:.3g}, {hi}: "
                        f"{sd[hi]:.3g})")
    far = max(obs, key=lambda n: obs[n][1] / obs[n][0])
    if obs[far][1] / obs[far][0] > SAFE_MEAN:
        return "main", f"the mean of {far} is about {obs[far][1] / obs[far][0]:,.0f} standard deviations away from 0"
    for n in (hi, lo):
        if not SAFE_SD_DETAIL[0] <= sd[n] <= SAFE_SD_DETAIL[1]:
            return "detail", f"{n} has a standard deviation of about {sd[n]:.3g}"
    return "", ""


def _shown(c: dict[str, Any], block: str) -> bool:
    b = (c.get("blocks") or {}).get(block)
    return isinstance(b, dict) and bool(b) and "error" not in b


def _detail_table(table: Any) -> bool:
    n = str(getattr(table, "name", "")).lower()
    return "modification" in n or "residual" in n


def rule(c: dict[str, Any], result: Any):
    from .stored_notices import HEAD, Notice

    values = (getattr(result, "values", None) or {}) if result is not None else {}
    inv = values.get("sem_invariance")
    if not c and isinstance(inv, dict):
        c = inv
    if not c or c.get("state") != "fitted" or c.get("numerical_method") or not _uses_ml(c):
        return None
    lists = [c["parameters"]] if c.get("parameters") else [s["parameters"] for s in c.get("steps") or []
                                                          if s.get("parameters")]
    found = [finding(c, p) for p in lists] or [("unknown", "")]
    for kind in ("main", "unknown"):
        hit = next((w for k, w in found if k == kind), None)
        if hit is not None and kind == "main":
            return Notice(f"{HEAD}{hit}, and {EFFECT}{KEEP}")
        if hit is not None:
            return Notice(f"{HEAD}the units of the variables cannot be read from this record. If a standard deviation lies outside "
                          f"{SAFE_SD[0]:g} to {SAFE_SD[1]:g}, {EFFECT}{KEEP}")
    hit = next((w for k, w in found if k == "detail"), None)
    what = [t for b, t in (("residuals", "residual z values"), ("modindices", "modification indices")) if _shown(c, b)]
    if hit is None or not what:
        return None
    return Notice(f"{HEAD}{hit}. For such units the stored {' and the list of '.join(what)} can be wrong or incomplete; the "
                  f"estimates, standard errors and fit statistics are not affected. Refit the model to use them.{KEEP}",
                  concerns=_detail_table)


def nested_rule(c: dict[str, Any], result: Any):
    """A stored nested comparison refitted both models with the old numerics and records no units."""
    from .stored_notices import HEAD, Notice

    n = (getattr(result, "values", None) or {}).get("sem_nested") if result is not None else None
    if not isinstance(n, dict) or n.get("state") != "computed" or n.get("estimator") not in ("ML", "MLR") or \
            n.get("numerical_method"):
        return None
    return Notice(f"{HEAD}this comparison does not record the units of the variables. If a standard deviation lies outside "
                  f"{SAFE_SD[0]:g} to {SAFE_SD[1]:g}, the version that ran it could return a wrong chi-square difference without "
                  f"any warning. Repeat the comparison in this version before using it.{KEEP}")
