"""Study effects and sampling variances calculated in Python: the preview in the Check step and the independent check of
the values the R engine derives from the same raw cells. T = intervention, C = comparator; ratios on the log scale.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from statistics import NormalDist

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
    """Exact small-sample factor of Hedges g. Above df = 1e5 the difference of two huge log gammas loses digits, so the
    asymptotic series is used there (its first omitted term is below 1e-20)."""
    if df > 1e5:
        x = 1.0 / df
        return 1 - 0.75 * x - 7 / 32 * x * x + 9 / 128 * x ** 3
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


def decimals(x: float) -> int:
    """Decimals of the shortest text that gives this number (trailing zeros of the source are not stored)."""
    return max(0, -Decimal(repr(float(x))).normalize().as_tuple().exponent)


@dataclass(frozen=True)
class Converted:
    yi: float
    se: float
    off_center: float            # estimate minus the middle of the limits, analysis scale
    allowed: float               # largest off-center value that rounding of the entered digits can explain


def from_interval(est: float, low: float, high: float, level: float, ratio: bool, digits: int,
                  est_digits: int | None = None) -> Converted:
    """SE = (upper - lower) / (2 z) of a two-sided normal interval. Each entered number may differ from the true one by
    half a unit of its last decimal; the interval is accepted only if some values inside those ranges are exactly
    symmetric (OWN-180-10)."""
    if ratio and min(est, low, high) <= 0:
        raise MetaRefused("meta.row.ratio")
    if not (low < high and low <= est <= high):
        raise MetaRefused("meta.row.ci_order", f"{low:g} to {high:g}, estimate {est:g}")
    f = math.log if ratio else float
    y, lo, hi = f(est), f(low), f(high)
    off = y - (lo + hi) / 2
    h, he = 0.5 * 10.0 ** -digits, 0.5 * 10.0 ** -(digits if est_digits is None else est_digits)

    def shift(x: float, d: float) -> float:
        return f(x + d) if (not ratio or x + d > 0) else -math.inf

    if off >= 0:                 # lower the estimate, raise both limits
        gap = shift(est, -he) - (shift(low, h) + shift(high, h)) / 2
    else:
        gap = (shift(low, -h) + shift(high, -h)) / 2 - shift(est, he)
    tiny = 1e-12 * max(1.0, abs(y), abs(lo), abs(hi))
    if gap > tiny:
        raise MetaRefused("meta.row.ci_asymmetric", f"off center by {abs(off):.4g} on the analysis scale",
                          off_center=off, allowed=abs(off) - gap)
    return Converted(y, (hi - lo) / (2 * z_value(level)), off, abs(off) - gap)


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
