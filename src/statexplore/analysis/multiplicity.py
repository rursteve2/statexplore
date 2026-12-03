"""Multiplicity adjustment for a prospectively defined family of hypotheses (Alpha.4 C-05).

Methods: Benjamini-Hochberg (BH, default for exploratory screening), Benjamini-Yekutieli (BY), Holm, Bonferroni and an
explicit "none". Every method has a p-scale form (equal to R's ``stats::p.adjust(p, method, n = m)``) and a natural-log
form that stays exact when p underflows the double range (log p = -2000 is an ordinary number here):

    sorted increasing log p_(1) <= ... <= log p_(k), m = adjustment denominator (m >= k)
    BH          adj_(i) = min(0, min_{j >= i} log p_(j) + log m - log j)
    BY          BH + log(sum_{h=1..m} 1/h)
    Holm        adj_(i) = min(0, max_{j <= i} log p_(j) + log(m - j + 1))
    Bonferroni  adj     = min(0, log p + log m)
    none        adj     = log p

Missing p-values (NaN: a failed or refused test) are EXCLUDED from the ranking and stay NaN; they are never coerced to 1.
The denominator m defaults to the number of valid p-values (R's default); a larger m (e.g. the number of planned tests)
can be given explicitly. Exact ties are ordered by the stable hypothesis key when keys are given (otherwise by input
position); the adjusted values of tied p-values are equal either way, so the order only fixes the ranking. The adjusted
values are monotone in the raw values for every method.

Assumptions (stated with every result): Bonferroni and Holm control the family-wise error rate under any dependence;
BH controls the false discovery rate under independence or positive regression dependence (PRDS); BY controls it under
arbitrary dependence at the cost of the factor sum 1/h. The family is whatever the user declared before the run; an
adjustment never makes a family that was chosen after looking at the results valid.
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np

METHODS: dict[str, str] = {
    "BH": "Benjamini-Hochberg (false discovery rate)",
    "BY": "Benjamini-Yekutieli (false discovery rate, any dependence)",
    "holm": "Holm (family-wise error rate)",
    "bonferroni": "Bonferroni (family-wise error rate)",
    "none": "None (raw p; explicitly no adjustment)",
}
DEFAULT_METHOD = "BH"
ASSUMPTIONS: dict[str, str] = {
    "BH": "controls the false discovery rate when the tests are independent or positively dependent (PRDS)",
    "BY": "controls the false discovery rate under any dependence between the tests (more conservative than BH)",
    "holm": "controls the family-wise error rate under any dependence (uniformly more powerful than Bonferroni)",
    "bonferroni": "controls the family-wise error rate under any dependence",
    "none": "no error-rate control across the family: every p-value is a single-test p-value",
}


class MultiplicityError(ValueError):
    pass


def _order(lp: np.ndarray, keys: Sequence[str] | None) -> np.ndarray:
    """Indices of `lp` sorted ascending; exact ties by key (or input position)."""
    if keys is None:
        return np.argsort(lp, kind="stable")
    if len(keys) != len(lp):
        raise MultiplicityError("one key per p-value is required")
    rank = np.empty(len(keys), dtype=np.int64)
    rank[np.array(sorted(range(len(keys)), key=lambda i: str(keys[i])), dtype=np.int64)] = np.arange(len(keys))
    return np.lexsort((rank, lp))


def _denominator(k: int, m: int | None) -> int:
    if m is None:
        return k
    if int(m) != m or m < k:
        raise MultiplicityError(f"the adjustment denominator ({m}) cannot be smaller than the number of valid "
                                f"p-values ({k})")
    return int(m)


def by_factor(m: int) -> float:
    """sum_{h=1..m} 1/h, the Benjamini-Yekutieli dependence factor."""
    return float(math.fsum(1.0 / h for h in range(1, m + 1)))


def adjust_log(log_p: Sequence[float], method: str = DEFAULT_METHOD, *, m: int | None = None,
               keys: Sequence[str] | None = None) -> np.ndarray:
    """Adjusted natural-log p-values (see the module docstring). NaN in -> NaN out (excluded, not counted in the
    default m). -inf (p = 0 with no recorded tail) stays -inf."""
    if method not in METHODS:
        raise MultiplicityError(f"unknown adjustment method {method!r}")
    lp = np.asarray(log_p, dtype=float)
    if np.any(lp > 0):
        raise MultiplicityError("a log p-value is above 0 (p > 1)")
    out = np.full(lp.shape, np.nan)
    ok = ~np.isnan(lp)
    k = int(ok.sum())
    mm = _denominator(k, m)
    if k == 0:
        return out
    if keys is not None and len(keys) != len(lp):
        raise MultiplicityError("one key per p-value is required")
    vals = lp[ok]
    sub_keys = [keys[i] for i in np.flatnonzero(ok)] if keys is not None else None
    o = _order(vals, sub_keys)
    s = vals[o]
    j = np.arange(1, k + 1, dtype=float)
    if method == "none":
        adj_sorted = s.copy()
    elif method == "bonferroni":
        adj_sorted = np.minimum(0.0, s + math.log(mm))
    elif method == "holm":
        adj_sorted = np.minimum(0.0, np.maximum.accumulate(s + np.log(mm - j + 1)))
    else:   # BH / BY
        ranked = s + math.log(mm) - np.log(j)
        if method == "BY":
            ranked = ranked + math.log(by_factor(mm))
        adj_sorted = np.minimum(0.0, np.minimum.accumulate(ranked[::-1])[::-1])
    adj = np.empty(k)
    adj[o] = adj_sorted
    out[ok] = adj
    return out


def adjust(p: Sequence[float], method: str = DEFAULT_METHOD, *, m: int | None = None,
           keys: Sequence[str] | None = None) -> np.ndarray:
    """Adjusted p-values on the p scale, computed exactly as R's ``p.adjust(p, method, n = m)`` (NaN excluded)."""
    if method not in METHODS:
        raise MultiplicityError(f"unknown adjustment method {method!r}")
    pv = np.asarray(p, dtype=float)
    if np.any((pv < 0) | (pv > 1)):
        raise MultiplicityError("a p-value is outside [0, 1]")
    out = np.full(pv.shape, np.nan)
    ok = ~np.isnan(pv)
    k = int(ok.sum())
    mm = _denominator(k, m)
    if k == 0:
        return out
    if keys is not None and len(keys) != len(pv):
        raise MultiplicityError("one key per p-value is required")
    vals = pv[ok]
    o = _order(vals, [keys[i] for i in np.flatnonzero(ok)] if keys is not None else None)
    s = vals[o]
    j = np.arange(1, k + 1, dtype=float)
    if method == "none":
        adj_sorted = s.copy()
    elif method == "bonferroni":
        adj_sorted = np.minimum(1.0, mm * s)
    elif method == "holm":
        adj_sorted = np.minimum(1.0, np.maximum.accumulate((mm - j + 1) * s))
    else:
        q = by_factor(mm) if method == "BY" else 1.0
        adj_sorted = np.minimum(1.0, np.minimum.accumulate((q * mm / j * s)[::-1])[::-1])
    adj = np.empty(k)
    adj[o] = adj_sorted
    out[ok] = adj
    return out


def p_from_log(log_p: float) -> float:
    """exp(log p); 0.0 when it underflows (display code must then show the log bound, never 'p = 0')."""
    return math.exp(log_p) if log_p is not None and not math.isnan(log_p) else float("nan")
