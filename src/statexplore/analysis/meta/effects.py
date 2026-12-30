"""Study effects and sampling variances calculated in Python: the preview in the Check step and the independent check of
the values the R engine derives from the same raw cells. T = intervention, C = comparator; ratios on the log scale.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from statistics import NormalDist
from typing import Any

from .refusals import MetaRefused


def z_value(level: float) -> float:
    return NormalDist().inv_cdf(0.5 + level / 2)


def binary(measure: str, a: float, n1: float, c: float, n2: float, add: float = 0.0) -> tuple[float | None, float | None]:
    """(yi, vi); None where the estimate or its variance does not exist. `add` goes to all four cells."""
    b, d = n1 - a + add, n2 - c + add
    a, c = a + add, c + add
    n1, n2 = a + b, c + d
    if measure == "RD":
        p, q = a / n1, c / n2
        return p - q, p * (b / n1) / n1 + q * (d / n2) / n2
    if measure == "RR":
        if a <= 0 or c <= 0:
            return None, None
        # 1/a - 1/n1 = b/(a n1): no cancellation when almost every participant has the event
        return math.log(a) - math.log(n1) - math.log(c) + math.log(n2), b / a / n1 + d / c / n2
    if measure == "OR":
        if min(a, b, c, d) <= 0:
            return None, None
        return math.log(a) - math.log(b) - math.log(c) + math.log(d), 1 / a + 1 / b + 1 / c + 1 / d
    raise ValueError(measure)


def j_factor(df: float) -> float:
    """Exact small-sample factor of Hedges g. Above df = 1000 the difference of two large log gammas loses digits, so
    the asymptotic series is used there (its first omitted term is below 1e-13)."""
    if df > 1000:
        x = 1.0 / df
        return 1 - 0.75 * x - 7 / 32 * x * x - 9 / 128 * x ** 3
    return math.exp(math.lgamma(df / 2) - 0.5 * math.log(df / 2) - math.lgamma((df - 1) / 2))


def continuous(measure: str, m1: float, s1: float, n1: float, m2: float, s2: float, n2: float) -> tuple[float, float]:
    if measure == "MD":
        return m1 - m2, s1 * s1 / n1 + s2 * s2 / n2
    df = n1 + n2 - 2
    sp = math.sqrt(((n1 - 1) * s1 * s1 + (n2 - 1) * s2 * s2) / df)
    if sp <= 0:
        raise MetaRefused("meta.row.sd_zero")
    g = j_factor(df) * (m1 - m2) / sp
    return g, 1 / n1 + 1 / n2 + g * g / (2 * (n1 + n2))


def decimals(x: Any) -> int:
    """Decimals of an entered text ("0.10" has two), or of the shortest text that gives this number."""
    try:
        d = Decimal(x.strip() if isinstance(x, str) else repr(float(x)))
    except InvalidOperation:
        return 0
    e = (d if isinstance(x, str) else d.normalize()).as_tuple().exponent
    return min(max(0, -e), 400) if isinstance(e, int) else 0


@dataclass(frozen=True)
class Converted:
    yi: float
    se: float
    off_center: float                       # estimate minus the middle of the limits, analysis scale
    se_range: tuple[float, float | None]    # range of the SE that rounding of the entered limits allows


def from_interval(est: float, low: float, high: float, level: float, ratio: bool, digits: tuple[int, int, int]) -> Converted:
    """SE = (upper - lower) / (2 z) of a two-sided normal interval. An entry with d decimals stands for every value within
    half a unit of its last decimal. The interval is accepted only if values inside these ranges are exactly symmetric on
    the analysis scale (OWN-180-10); compared with exact fractions, so a case on the limit is always accepted.
    `digits`: decimals of the estimate, the lower and the upper limit."""
    if ratio and min(est, low, high) <= 0:
        raise MetaRefused("meta.row.ratio")
    if not (low < high and low <= est <= high):
        raise MetaRefused("meta.row.ci_order", f"{low:g} to {high:g}, estimate {est:g}")
    e, lo, hi = (Fraction(repr(float(x))) for x in (est, low, high))
    top = max(abs(e), abs(lo), abs(hi))
    # limits calculated by a computer carry rounding errors of their own
    he, hl, hu = (max(Fraction(1, 2 * 10 ** d), Fraction(1, 10 ** 14) * (abs(x) if ratio else top))
                  for d, x in zip(digits, (e, lo, hi)))
    if ratio:
        ok = (max(Fraction(0), lo - hl) * (hi - hu) <= (e + he) ** 2
              and (lo + hl) * (hi + hu) >= max(Fraction(0), e - he) ** 2)
    else:
        ok = (lo - hl) + (hi - hu) <= 2 * (e + he) and (lo + hl) + (hi + hu) >= 2 * (e - he)
    f = (lambda x: math.log(x) if x > 0 else -math.inf) if ratio else float
    y, a, b, z = f(est), f(low), f(high), z_value(level)
    off = y - (a + b) / 2
    if not ok:
        raise MetaRefused("meta.row.ci_asymmetric", f"{est:g} ({low:g} to {high:g}) is off center by {abs(off):.4g} on the "
                          "analysis scale", off_center=off)
    widest = (f(hi + hu) - f(lo - hl)) / (2 * z)
    return Converted(y, (b - a) / (2 * z), off, (max(0.0, (f(hi - hu) - f(lo + hl)) / (2 * z)) if hi - hu > 0 or not ratio
                                                 else 0.0, widest if math.isfinite(widest) else None))


def mh_contributes(measure: str, a: float, n1: float, c: float, n2: float) -> bool:
    """Structural contribution to a Mantel-Haenszel estimate: no study without events, or with events only, in both
    arms (OWN-180-06 for the risk ratio)."""
    return not ((a == 0 and c == 0) or (a == n1 and c == n2))


def mh_estimable(measure: str, cells: list[tuple[float, float, float, float]]) -> bool:
    if measure == "RR":
        num = sum(a * n2 / (n1 + n2) for a, n1, c, n2 in cells)
        den = sum(c * n1 / (n1 + n2) for a, n1, c, n2 in cells)
    else:
        num = sum(a * (n2 - c) / (n1 + n2) for a, n1, c, n2 in cells)
        den = sum((n1 - a) * c / (n1 + n2) for a, n1, c, n2 in cells)
    return num > 0 and den > 0


def display(x: float | None, ratio: bool) -> float | None:
    """Back to the reported scale; None when the ratio cannot be written as a number (never an exact 0 or infinity)."""
    if x is None:
        return None
    if not ratio:
        return x
    return math.exp(x) if -700 < x < 700 else None
