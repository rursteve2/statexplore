"""v1.7.1 (AUD170-002, OWN-171-14): read-time notices for ML / MLR results that v1.7.0 fitted with lavaan's unit-dependent
numerics (docs/v1.7.1/WS_PRE_NOTES.md, "Root cause"). Results of the corrected version carry `numerical_method`.

What a record tells about units: the fitted variances and means, computed here from its own parameter table, and the
largest eigenvalue of the sample covariance matrix from its preflight (from the data, so it also exposes a wrong
solution). The limits come from 1,438 fits of the v1.7.0 call: with every standard deviation between 0.02 and 30, none 300
times another and no mean beyond 1,000 standard deviations, estimates, standard errors, chi-square, CFI and TLI were right
(estimates within 0.01 standard errors; within 0.04 for a factor regressed on a predictor whose mean is 200 to 1,000
standard deviations from 0). Residual z values were wrong for units below 0.5, and rows of the modification-index
list were missing for the residual covariance of two items whose standard deviations multiply to about 100 or more.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

SAFE_SD, SAFE_RATIO, SAFE_MEAN = (0.02, 30.0), 300.0, 1e3
SAFE_SD_Z = 0.5                      # residual z values: wrong for smaller units (exact for larger ones up to SAFE_SD)
SAFE_SD_PRODUCT = 100.0              # modification index of the residual covariance of two items with larger units: row missing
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
    """('main' | 'z' | 'mi' | 'z+mi' | 'unknown' | '', what the record shows)"""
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
    two = sorted(sd, key=lambda n: -sd[n])[:2]
    z = sd[lo] < SAFE_SD_Z
    mi = len(two) == 2 and sd[two[0]] * sd[two[1]] >= SAFE_SD_PRODUCT
    if z and mi:
        return "z+mi", f"{lo} has a standard deviation of about {sd[lo]:.3g}, {two[0]} of about {sd[two[0]]:.3g}"
    if z:
        return "z", f"{lo} has a standard deviation of about {sd[lo]:.3g}"
    return ("mi", f"{two[0]} and {two[1]} have standard deviations of about {sd[two[0]]:.3g} and {sd[two[1]]:.3g}") if mi else (
        "", "")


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
    kind, hit = next(((k, w) for k, w in found if k), ("", ""))
    what = [t for key, b, t in (("z", "residuals", "residual z values can be wrong"),
                                ("mi", "modindices", "list of modification indices can lack residual covariances of such items"))
            if key in kind.split("+") and _shown(c, b)]
    if not what:
        return None
    return Notice(f"{HEAD}{hit}. For such units the stored {' and the stored '.join(what)}; the estimates, standard errors and "
                  f"fit statistics are not affected. Refit the model to use them.{KEEP}", concerns=_detail_table)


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
