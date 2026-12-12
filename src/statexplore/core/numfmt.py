"""Central display-precision policy (v1.5.0, master spec section 4; requirement A11) -- API CONTRACT.

Every NEW v1.5 surface (missing data / MI, Teaching Studio 2.0, educational R code, reports) formats numbers ONLY
through this module; the precision workstream owns the algorithm and migrates the existing surfaces onto it.

Rules that hold for every implementation of this API:
- presentation only: callers keep the unrounded value for decisions, tests, sorting, ranking, plot data, hashes,
  storage, exact replay and thresholds; nothing here may be used to round a stored or compared value;
- never display a nonzero p-value as 0 (underflow: show a bound or the log-tail, e.g. "< 1e-300" / "log10 p = -412.3");
- zero, signed zero, +/-inf, NaN, None (missing), nonestimable and unbounded interval ends are distinct, typed
  outputs (``MISSING``, ``NONESTIMABLE`` ...), never blank-as-zero;
- an interval never displays reversed or merged with its estimate when the unrounded values differ: digits expand
  (up to ``Policy.max_sig``), else the result carries a warning;
- ``raw()`` is the exact view / copy (shortest round-trip repr).

Signatures are frozen for v1.5; the precision workstream may change internals and add keyword arguments with defaults.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Iterable, Sequence

MISSING = "—"          # em dash: value absent (missing input / not computed)
NONESTIMABLE = "n/e"        # value not estimable (aliased, boundary, undefined)

KINDS = ("estimate", "se", "stat", "df", "p", "count", "percent", "ratio", "probability", "correlation")


@dataclass(frozen=True)
class Policy:
    mode: str = "adaptive"      # "adaptive" | "significant" | "fixed"
    sig: int = 4                # starting significant digits (adaptive / significant)
    max_sig: int = 8            # adaptive expansion limit
    decimals: int = 3           # fixed-decimal mode
    sci_small: float = 1e-4     # |x| below this (nonzero) -> scientific
    sci_large: float = 1e6      # |x| at or above this -> scientific
    p_floor: float = 1e-300     # smallest p shown as a number; below -> bound / log-tail


_POLICY = Policy()


def get_policy() -> Policy:
    return _POLICY


def set_policy(policy: Policy) -> None:
    global _POLICY
    if policy.mode not in ("adaptive", "significant", "fixed"):
        raise ValueError(f"unknown display precision mode {policy.mode!r}")
    if not (1 <= policy.sig <= policy.max_sig <= 17) or not (0 <= policy.decimals <= 15):
        raise ValueError("invalid display precision digits")
    _POLICY = policy


def raw(x: float | int | None) -> str:
    """Exact (round-trip) text of a value for the raw view and copy."""
    if x is None:
        return MISSING
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, int):
        return str(x)
    return repr(float(x))


def _special(x) -> str | None:
    if x is None:
        return MISSING
    try:
        v = float(x)
    except (TypeError, ValueError):
        return NONESTIMABLE
    if math.isnan(v):
        return NONESTIMABLE
    if math.isinf(v):
        return "∞" if v > 0 else "−∞"
    return None


def _sig(v: float, digits: int, policy: Policy) -> str:
    if v == 0.0:
        return "-0" if math.copysign(1.0, v) < 0 else "0"
    a = abs(v)
    if a < policy.sci_small or a >= policy.sci_large:
        return f"{v:.{max(digits - 1, 0)}e}"
    s = f"{v:.{digits}g}"
    if "e" in s:                         # %g switched to exponent inside the fixed range: force fixed
        exp = int(math.floor(math.log10(a)))
        s = f"{v:.{max(digits - 1 - exp, 0)}f}"
    return s


def fmt_num(x, *, kind: str = "estimate", policy: Policy | None = None) -> str:
    """One value for display."""
    sp = _special(x)
    if sp is not None:
        return sp
    pol = policy or _POLICY
    if kind == "count" or (isinstance(x, int) and not isinstance(x, bool)):
        return str(int(x)) if float(x).is_integer() else _sig(float(x), pol.sig, pol)
    if kind == "p":
        return fmt_p(x, policy=pol)
    v = float(x)
    if kind == "percent":
        return _sig(v, pol.sig, pol) + "%"
    if pol.mode == "fixed":
        a = abs(v)
        if v != 0 and (a < 10 ** (-pol.decimals) or a >= pol.sci_large):
            return _sig(v, pol.sig, pol)
        return f"{v:.{pol.decimals}f}"
    return _sig(v, pol.sig, pol)


def fmt_many(values: Sequence, *, kind: str = "estimate", policy: Policy | None = None) -> list[str]:
    """A column / set of related values: in adaptive mode digits expand (to ``max_sig``) until distinct unrounded
    values display distinctly."""
    pol = policy or _POLICY
    out = [fmt_num(v, kind=kind, policy=pol) for v in values]
    if pol.mode != "adaptive" or kind in ("count", "p"):
        return out
    digits = pol.sig
    while digits < pol.max_sig and _collides(values, out):
        digits += 1
        out = [fmt_num(v, kind=kind, policy=replace(pol, sig=digits)) for v in values]
    return out


def _collides(values: Sequence, shown: Sequence[str]) -> bool:
    seen: dict[str, float] = {}
    for v, s in zip(values, shown):
        if _special(v) is not None:
            continue
        f = float(v)
        if s in seen and seen[s] != f:
            return True
        seen[s] = f
    return False


@dataclass(frozen=True)
class IntervalText:
    estimate: str
    lower: str
    upper: str
    warning: str | None = None


def fmt_interval(est, lo, hi, *, policy: Policy | None = None) -> IntervalText:
    """Estimate and interval ends with digits expanded until the displayed order matches the unrounded order."""
    pol = policy or _POLICY
    vals = [est, lo, hi]
    shown = fmt_many(vals, policy=pol) if pol.mode == "adaptive" else [fmt_num(v, policy=pol) for v in vals]
    warn = None
    if _collides(vals, shown):
        warn = "interval end and estimate differ beyond the displayed digits; see the exact values"
    return IntervalText(shown[0], shown[1], shown[2], warn)


def fmt_p(p, *, log10_p: float | None = None, policy: Policy | None = None) -> str:
    """A p-value: never 0 for a nonzero p; underflow shows the log-tail when known, else a bound."""
    pol = policy or _POLICY
    sp = _special(p)
    if sp is not None and not (p is not None and log10_p is not None):
        return sp
    v = float(p) if p is not None else math.nan
    if (not math.isfinite(v) or v < pol.p_floor) and log10_p is not None and math.isfinite(log10_p):
        return f"log10 p = {log10_p:.1f}"
    if v == 0.0:
        return f"< {pol.p_floor:.0e}"
    if v < pol.sci_small:
        return f"{v:.{max(pol.sig - 2, 1)}e}"
    return f"{v:.{pol.sig - 1}g}" if v < 0.001 else f"{v:.3f}" if v >= 0.001 else str(v)


def fmt_iter(values: Iterable, **kw) -> list[str]:
    return fmt_many(list(values), **kw)
