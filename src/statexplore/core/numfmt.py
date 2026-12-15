"""Central display-precision policy (v1.5.0, master spec section 4; requirement A11).

Every NEW v1.5 surface (missing data / MI, Teaching Studio 2.0, educational R code, reports) formats numbers ONLY
through this module; the precision workstream owns the algorithm and migrated the existing surfaces onto it. The
algorithm, thresholds and examples are specified in docs/v1.5.0/PRECISION_POLICY.md (pinned by
tests/test_v150_prec_policy.py).

Rules that hold for every implementation of this API:
- presentation only: callers keep the unrounded value for decisions, tests, sorting, ranking, plot data, hashes,
  storage, exact replay and thresholds; nothing here may be used to round a stored or compared value;
- never display a nonzero p-value as 0 (underflow: show a bound and the log-tail, e.g.
  "< 1e-300 (log10 p = -412.35)");
- zero, signed zero, +/-inf, NaN, None (missing), nonestimable and unbounded interval ends are distinct, typed
  outputs (``MISSING``, ``NONESTIMABLE`` ...), never blank-as-zero;
- an interval never displays reversed or merged with its estimate when the unrounded values differ: digits expand
  (up to ``Policy.max_sig``), else the result carries a warning;
- ``raw()`` is the exact view / copy (shortest round-trip repr).

Text that is STORED with a result keeps the v1.4 text profile: wrap it in ``v14_profile()``. Word / PDF / HTML /
report-text exports use ``export_profile()``: since v1.6.0 (INT-160-01) the X01 report profile by default, the user's
display policy on opt-in, and the v1.4 text only as an explicitly chosen, warned legacy rendering.

Signatures are frozen for v1.5; the precision workstream may change internals and add keyword arguments with defaults.
"""
from __future__ import annotations

import contextlib
import contextvars
import math
import re
from dataclasses import dataclass
from typing import Callable, Iterable, Sequence

MISSING = "—"          # em dash: value absent (missing input / not computed)
NONESTIMABLE = "n/e"        # value not estimable (aliased, boundary, undefined)

KINDS = ("estimate", "se", "stat", "df", "p", "count", "percent", "ratio", "probability", "correlation")
MODES = ("adaptive", "significant", "fixed")

INT_LIMIT = 1e12            # integer-valued floats below this are shown as integers (exact; v1.4 rule)
P_FIXED_MIN = 1e-4          # p at or above: 4 decimals; below: 2-decimal mantissa (p convention, mode-independent)
P_REFS = (0.1, 0.05, 0.01, 0.001)   # conventional alpha levels: a p is never shown at or across one it does not equal
INTERVAL_MERGED = "interval end and estimate differ beyond the displayed digits; see the exact values"
INTERVAL_REVERSED = "the stored interval ends are reversed (lower > upper)"
VALUES_MERGED = "some distinct values look equal at the displayed digits; see the exact values"

_BOUNDS = {"probability": (0.0, 1.0), "correlation": (-1.0, 1.0), "percent": (0.0, 100.0), "p": (0.0, 1.0)}


@dataclass(frozen=True)
class Policy:
    mode: str = "adaptive"      # "adaptive" | "significant" | "fixed"
    sig: int = 4                # starting significant digits (adaptive / significant)
    max_sig: int = 8            # adaptive expansion limit
    decimals: int = 3           # fixed-decimal mode
    sci_small: float = 1e-4     # |x| below this (nonzero) -> scientific
    sci_large: float = 1e6      # |x| at or above this -> scientific
    p_floor: float = 1e-300     # smallest p shown as a number; below -> bound / log-tail
    floor_decimals: int = 3     # adaptive only: at least this many decimals / mantissa digits (v1.4 display contract)
    apply_to_exports: bool = False   # opt-in: Word / PDF / report exports use this policy instead of the v1.4 profile


_POLICY = Policy()
_EXACT_VIEW = False
_LISTENERS: list[Callable[[], None]] = []
_V14 = contextvars.ContextVar("sx_numfmt_v14", default=False)
_EXPORT = contextvars.ContextVar("sx_numfmt_export", default=False)
_REPORT = contextvars.ContextVar("sx_numfmt_report", default=None)    # v1.6.0 X01: Policy override of a report
_EXPORT_LEGACY = False      # v1.6.0 INT-160-01: user chose the warned v1.4 export rendering (not part of Policy)


def _active() -> "Policy":
    """The policy formatting uses now: the report profile's fixed default inside ``report_profile()``, else the
    user's display policy."""
    o = _REPORT.get()
    return o if o is not None else _POLICY


def validate(policy: Policy) -> None:
    """ValueError when the policy is not usable (PRECISION_POLICY.md section 2)."""
    if not isinstance(policy, Policy):
        raise ValueError("not a display precision policy")
    if policy.mode not in MODES:
        raise ValueError(f"unknown display precision mode {policy.mode!r}")
    ints = (policy.sig, policy.max_sig, policy.decimals, policy.floor_decimals)
    if any(isinstance(i, bool) or not isinstance(i, int) for i in ints):
        raise ValueError("display precision digits must be integers")
    if not (1 <= policy.sig <= policy.max_sig <= 17) or not (0 <= policy.decimals <= 15) \
            or not (0 <= policy.floor_decimals <= 15):
        raise ValueError("invalid display precision digits")
    try:
        ok = 0 < float(policy.sci_small) < 1 <= float(policy.sci_large) < math.inf and 0 < float(policy.p_floor) < 1e-4
    except (TypeError, ValueError):
        ok = False
    if not ok:
        raise ValueError("invalid display precision thresholds")
    if not isinstance(policy.apply_to_exports, bool):
        raise ValueError("apply_to_exports must be a boolean")


def get_policy() -> Policy:
    return _POLICY


def set_policy(policy: Policy) -> None:
    global _POLICY
    validate(policy)
    changed = policy != _POLICY
    _POLICY = policy
    if changed:
        _notify()


def exact_view() -> bool:
    """View-time switch: display surfaces show ``raw()`` instead of formatted values (never stored / exported text)."""
    return _EXACT_VIEW


def set_exact_view(on: bool) -> None:
    global _EXACT_VIEW
    changed = bool(on) != _EXACT_VIEW
    _EXACT_VIEW = bool(on)
    if changed:
        _notify()


def subscribe(fn: Callable[[], None]) -> Callable[[], None]:
    """Call ``fn()`` after every policy / exact-view change; returns the unsubscribe function."""
    _LISTENERS.append(fn)

    def unsubscribe() -> None:
        with contextlib.suppress(ValueError):
            _LISTENERS.remove(fn)
    return unsubscribe


def _notify() -> None:
    for fn in list(_LISTENERS):
        try:
            fn()
        except Exception:      # noqa: BLE001 - a broken view must not block the preference change
            pass


@contextlib.contextmanager
def v14_profile():
    """Within this block the inherited formatters produce their v1.4 text (stored / exported text) and the exact view
    does not apply."""
    tok = _V14.set(True)
    try:
        yield
    finally:
        _V14.reset(tok)


def v14_active() -> bool:
    return _V14.get()


@contextlib.contextmanager
def report_profile():
    """v1.6.0 X01 report profile (``REPORT_PROFILE``) for a whole rendering: the default Policy, never the user's
    display preference, the exact view or the v1.4 text (new report bytes do not depend on presentation settings)."""
    t_rep, t_exp, t_v14 = _REPORT.set(Policy()), _EXPORT.set(True), _V14.set(False)
    try:
        yield
    finally:
        _V14.reset(t_v14)
        _EXPORT.reset(t_exp)
        _REPORT.reset(t_rep)


def set_export_legacy(on: bool, *, acknowledged: bool = False) -> None:
    """INT-160-01: choose the warned v1.4 rendering for Word / PDF / HTML / report-text exports. Turning it on needs
    the explicit acknowledgment of ``LEGACY_WARNING``; every legacy export then carries that warning."""
    global _EXPORT_LEGACY
    if on and not acknowledged:
        raise ValueError("legacy (v1.4) export rendering needs an explicit acknowledgment of its warning")
    changed = bool(on) != _EXPORT_LEGACY
    _EXPORT_LEGACY = bool(on)
    if changed:
        _notify()


def export_legacy() -> bool:
    return _EXPORT_LEGACY


def export_profile_id() -> str:
    """The profile the next export uses: ``REPORT_PROFILE`` (default), ``LEGACY_PROFILE`` (warned) or
    ``DISPLAY_EXPORT_PROFILE`` (the user's display policy, opt-in ``Policy.apply_to_exports``)."""
    if _EXPORT_LEGACY:
        return LEGACY_PROFILE
    return DISPLAY_EXPORT_PROFILE if _POLICY.apply_to_exports else REPORT_PROFILE


@contextlib.contextmanager
def export_profile():
    """The profile of a Word / PDF / HTML / report-text export (v1.6.0 INT-160-01): the X01 report profile by default;
    the user's display policy when opted in (``Policy.apply_to_exports``); the v1.4 text only when the user chose the
    warned legacy rendering (``set_export_legacy``). Yields the warning the export must carry (legacy) or None. The
    exact view never applies to an export."""
    tok = _EXPORT.set(True)
    try:
        if _EXPORT_LEGACY:
            with v14_profile():
                yield LEGACY_WARNING
        elif _POLICY.apply_to_exports:
            yield None
        else:
            with report_profile():
                yield None
    finally:
        _EXPORT.reset(tok)


def show_exact() -> bool:
    """True when a view-time surface should show ``raw()`` now (exact view on, not inside a stored / export profile)."""
    return _EXACT_VIEW and not _V14.get() and not _EXPORT.get()


# ---- values ------------------------------------------------------------------------------------------------------
def _plain(x):
    """numpy / Decimal scalars as Python numbers."""
    if hasattr(x, "item") and not isinstance(x, (str, bytes, bool, int, float)):
        try:
            return x.item()
        except (TypeError, ValueError):
            return x
    return x


def raw(x: float | int | None) -> str:
    """Exact (round-trip) text of a value for the raw view and copy."""
    x = _plain(x)
    if x is None:
        return MISSING
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, int):
        return str(x)
    if isinstance(x, str):
        return x
    try:
        return repr(float(x))
    except (TypeError, ValueError):
        return str(x)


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


_NUM = re.compile(r"^[<>]?\s*([+-]?\d[\d,]*(?:\.\d*)?(?:e[+-]?\d+)?)")


def shown_value(text: str) -> float | None:
    """The number a displayed text states (honesty checks and tests only; never for stored or compared values)."""
    if not isinstance(text, str):
        return None
    t = text.replace("−", "-").strip()
    if t in ("∞", "-∞"):
        return math.inf if t == "∞" else -math.inf
    m = _NUM.match(t)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _is_int_value(x, v: float) -> bool:
    if isinstance(x, int) and not isinstance(x, bool):
        return True
    return v.is_integer() and abs(v) < INT_LIMIT


def _int_text(x, v: float, group: bool) -> str:
    if v == 0:
        return "-0" if math.copysign(1.0, v) < 0 else "0"
    n = int(x) if isinstance(x, int) else int(v)
    return f"{n:,}" if group and abs(n) >= 10_000 else str(n)


def _extra_limit(pol: Policy) -> int:
    return max(pol.max_sig - pol.sig, 2)


def _render(v: float, pol: Policy, k: int) -> str:
    """Base text of a finite nonzero, non-integer value at expansion step k (section 4.1)."""
    a = abs(v)
    e = math.floor(math.log10(a))
    if pol.mode == "fixed":
        if a >= pol.sci_large:
            return f"{v:.{max(pol.sig - 1, 0) + k}e}"
        s = f"{v:.{pol.decimals + k}f}"
        if float(s) == 0.0:                  # never show a nonzero value as 0
            return f"{v:.{max(pol.sig - 1, 0) + k}e}"
        return s
    floor = pol.floor_decimals if pol.mode == "adaptive" else 0
    if a < pol.sci_small or a >= pol.sci_large:
        return f"{v:.{max(pol.sig - 1, floor) + k}e}"
    return f"{v:.{max(pol.sig - 1 - e, floor) + k}f}"


def _honest(v: float, text: str, refs: Sequence[float], kind: str) -> bool:
    s = shown_value(text)
    if s is None:
        return True
    for r in refs:
        if (s > r) != (v > r) or (s < r) != (v < r):
            return False
    if kind == "df" and not v.is_integer() and "." not in text and "e" not in text:
        return False
    return True


def _refs(kind: str, refs: Iterable[float]) -> tuple[float, ...]:
    out = list(_BOUNDS.get(kind, ()))
    for r in refs or ():
        try:
            f = float(r)
        except (TypeError, ValueError):
            continue
        if math.isfinite(f):
            out.append(f)
    return tuple(out)


def _bound_text(v: float, refs: Sequence[float], text: str, pol: Policy) -> str:
    s = shown_value(text)
    for r in refs:
        if s is not None and ((s > r) != (v > r) or (s < r) != (v < r)):
            rt = fmt_num(r, policy=pol)
            if shown_value(rt) != r:      # SX150-AUD-019 (sibling): the bound is the exact reference, never rounded
                rt = raw(r)
            return ("< " if v < r else "> ") + rt
    return text


def _finite_text(x, v: float, pol: Policy, k: int, group: bool) -> str:
    if v == 0.0 or _is_int_value(x, v):
        return _int_text(x, v, group)
    return _render(v, pol, k)


def _with_unit(text: str, kind: str, unit: str | None) -> str:
    u = "%" if unit is None and kind == "percent" else (unit or "")
    if not u:
        return text
    return text + u if u == "%" else f"{text} {u}"


def fmt_num(x, *, kind: str = "estimate", policy: Policy | None = None, unit: str | None = None,
            refs: Iterable[float] = (), group: bool = False, extra: int = 0) -> str:
    """One value for display (PRECISION_POLICY.md sections 3-4).

    ``refs``: decision thresholds the text must not cross (alpha, target power, null value); ``unit``: appended unit
    (``None`` = the kind's default: ``%`` for percent; ``""`` = none); ``group``: thousands separators for integers;
    ``extra``: additional digits (used by fmt_many / fmt_interval)."""
    x = _plain(x)
    if isinstance(x, bool):
        return "yes" if x else "no"
    pol = policy or _active()
    if kind == "p":
        return fmt_p(x, policy=pol, refs=refs)
    sp = _special(x)
    if sp is not None:
        return sp
    v = float(x)
    rs = _refs(kind, refs)
    lim = _extra_limit(pol) + extra
    k = extra
    text = _finite_text(x, v, pol, k, group)
    while not _honest(v, text, rs, kind) and k < lim:
        k += 1
        text = _finite_text(x, v, pol, k, group)
    if not _honest(v, text, rs, kind) and kind != "df":
        text = _bound_text(v, rs, text, pol)
    return _with_unit(text, kind, unit)


def _distinct_ok(values: Sequence, shown: Sequence[str]) -> bool:
    seen: dict[float, float] = {}
    for v, s in zip(values, shown):
        v = _plain(v)
        if isinstance(v, bool) or _special(v) is not None:
            continue
        f = float(v)
        sv = shown_value(s)
        if sv is None:
            continue
        if sv in seen and seen[sv] != f:
            return False
        seen[sv] = f
    return True


def _many(values: Sequence, kind: str, pol: Policy, expand: bool, **kw) -> tuple[list[str], bool]:
    out = [fmt_num(v, kind=kind, policy=pol, **kw) for v in values]
    if kind == "p":
        return out, True
    k = 0
    while expand and not _distinct_ok(values, out) and k < _extra_limit(pol):
        k += 1
        out = [fmt_num(v, kind=kind, policy=pol, extra=k, **kw) for v in values]
    return out, _distinct_ok(values, out)


def fmt_many(values: Sequence, *, kind: str = "estimate", policy: Policy | None = None, **kw) -> list[str]:
    """A column / set of related values: in adaptive mode digits expand (to ``max_sig``) until distinct unrounded
    values display distinctly."""
    pol = policy or _active()
    return _many(list(values), kind, pol, pol.mode == "adaptive", **kw)[0]


def fmt_many_checked(values: Sequence, *, kind: str = "estimate", policy: Policy | None = None,
                     **kw) -> tuple[list[str], str | None]:
    """``fmt_many`` plus a warning when distinct values still look equal (significant / fixed modes, or beyond
    ``max_sig``)."""
    pol = policy or _active()
    out, ok = _many(list(values), kind, pol, pol.mode == "adaptive", **kw)
    return out, None if ok else VALUES_MERGED


def fmt_group(values: Sequence, kinds: Sequence[str], *, policy: Policy | None = None, extra: int = 0,
              **kw) -> tuple[list[str], bool]:
    """Related values of possibly different kinds (an estimate with its interval ends) formatted with one common
    expansion step (at least ``extra``); ``ok`` is False when distinct values still look equal. p values are not
    expanded."""
    pol = policy or _active()
    vals = list(values)

    def run(k: int) -> list[str]:
        return [fmt_num(v, kind=kd, policy=pol, extra=k if kd != "p" else 0, **kw) for v, kd in zip(vals, kinds)]

    nonp = [i for i, kd in enumerate(kinds) if kd != "p"]

    def ok_now(texts):
        return _distinct_ok([vals[i] for i in nonp], [texts[i] for i in nonp])

    k = extra
    out = run(k)
    while pol.mode == "adaptive" and not ok_now(out) and k < extra + _extra_limit(pol):
        k += 1
        out = run(k)
    return out, ok_now(out)


def expansion(values: Sequence, *, kind: str = "estimate", policy: Policy | None = None) -> int:
    """The common expansion step ``fmt_many`` applies to ``values`` (0 outside adaptive mode); per-cell views use
    ``fmt_num(v, kind=kind, extra=expansion(column))`` to show exactly the ``fmt_many`` text."""
    pol = policy or _active()
    vals = list(values)
    if pol.mode != "adaptive" or kind == "p":
        return 0
    k = 0
    out = [fmt_num(v, kind=kind, policy=pol) for v in vals]
    while not _distinct_ok(vals, out) and k < _extra_limit(pol):
        k += 1
        out = [fmt_num(v, kind=kind, policy=pol, extra=k) for v in vals]
    return k


def fmt_iter(values: Iterable, **kw) -> list[str]:
    return fmt_many(list(values), **kw)


@dataclass(frozen=True)
class IntervalText:
    estimate: str
    lower: str
    upper: str
    warning: str | None = None


def fmt_interval(est, lo, hi, *, policy: Policy | None = None, kind: str = "estimate", unit: str | None = None,
                 refs: Iterable[float] = ()) -> IntervalText:
    """Estimate and interval ends with digits expanded until distinct unrounded values display distinctly (rounding is
    monotone, so the displayed order then matches the unrounded order). Unbounded ends are ``−∞`` / ``∞``; a stored
    interval with lower > upper is shown as stored, with a warning."""
    pol = policy or _active()
    vals = [_plain(est), _plain(lo), _plain(hi)]
    shown, ok = _many(vals, kind, pol, pol.mode == "adaptive", unit=unit, refs=refs)
    warn = None if ok else INTERVAL_MERGED
    a, b = vals[1], vals[2]
    if not isinstance(a, bool) and not isinstance(b, bool) and _special(a) is None and _special(b) is None \
            and float(a) > float(b):
        warn = INTERVAL_REVERSED
    return IntervalText(shown[0], shown[1], shown[2], warn)


def _floor_text(f: float) -> str:
    """1e-300 -> '1e-300' (the v1.4 text of the p floor). SX150-AUD-019: the EXACT floor (its shortest round-trip
    digits), never rounded: v1.5.0 rounded a floor of 1.49e-10 to '1e-10', so p = 1.4e-10 read '< 1e-10' (false)."""
    t = repr(float(f))
    if "e" not in t:
        return t
    m, e = t.split("e")
    return f"{m}e{int(e)}"


def fmt_level(level: float) -> str:
    """A confidence / bound level as an exact percentage for labels and headers: 0.95 -> '95%', 0.975 -> '97.5%',
    0.995 -> '99.5%', 0.998 -> '99.8%' (12 significant digits remove binary noise such as 97.49999999999999; v1.5.1
    SX151-FIX2-F4: never rounded to a whole percent, which headed a 97.5% bound '98%')."""
    sp = _special(level)
    if sp is not None:
        return sp
    x = float(level)
    txt = f"{100.0 * x:.12g}"
    if txt == "100" and x < 1.0:      # a level below 1 is never shown as 100%: add digits until it is not
        txt = next((t for d in range(13, 18) if (t := f"{100.0 * x:.{d}g}") != "100"), "< 100")
    return f"{txt}%"


def fmt_param(x) -> str:
    """A user-entered parameter (reference value, margin, p0, rho ...) quoted in a note: integers as typed, floats at
    15 significant digits (the decimal the user entered, without binary noise such as 0.30000000000000004);
    unbounded / missing values as in fmt_num (v1.5.1 SX151-FIX2-F6)."""
    x = _plain(x)
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, int):
        return str(x)
    sp = _special(x)
    if sp is not None:
        return sp
    if float(x) == 0.0:
        return "0"                    # never "-0"
    return f"{float(x):.15g}"


def bracket(lower_text: str, upper_text: str, lo=None, hi=None) -> str:
    """Interval text with the mathematically correct brackets: an unbounded end is open, '(−∞, 0.95]' and
    '[0.12, ∞)', a finite end closed (v1.5.1 SX151-FIX2-F3)."""
    def inf(x, sign: int) -> bool:
        x = _plain(x)
        if isinstance(x, str):
            return x == ("Inf" if sign > 0 else "-Inf")
        try:
            v = float(x)
        except (TypeError, ValueError):
            return False
        return math.isinf(v) and (v > 0) == (sign > 0)

    return f"{'(' if inf(lo, -1) else '['}{lower_text}, {upper_text}{')' if inf(hi, 1) else ']'}"


def p_phrase(p, *, log10_p: float | None = None, policy: Policy | None = None, refs: Iterable[float] = ()) -> str:
    """'p = 0.0123', or 'p < 1e-300 (log10 p = -412.35)' for a bound (SX150-AUD-018: an inequality is never written
    after '=', e.g. not 'p = < 1e-300'). Same text as fmt_p after the relation."""
    t = fmt_p(p, log10_p=log10_p, policy=policy, refs=refs)
    return f"p {t}" if t.startswith(("<", ">")) else f"p = {t}"


def fmt_p(p, *, log10_p: float | None = None, policy: Policy | None = None, refs: Iterable[float] = ()) -> str:
    """A p-value (section 5): never 0 for a nonzero p; underflow shows the bound ``< 1e-300`` and the log-tail when
    known. The convention (4 decimals / 2-decimal mantissa) does not depend on the mode."""
    pol = policy or _active()
    p = _plain(p)
    lg = _plain(log10_p)
    try:
        lg = float(lg) if lg is not None and not isinstance(lg, bool) else None
    except (TypeError, ValueError):
        lg = None
    floor_txt = "< " + _floor_text(pol.p_floor)
    if lg is not None and math.isfinite(lg) and lg < math.log10(pol.p_floor):
        return f"{floor_txt} (log10 p = {lg:.2f})"
    if isinstance(p, bool):
        return "yes" if p else "no"
    sp = _special(p)
    if sp is not None:
        return sp
    v = float(p)
    if v < 0 or v > 1:
        return fmt_num(v, policy=pol)          # not a probability: shown as the number it is, never hidden
    if v < pol.p_floor:
        return floor_txt
    rs = _refs("p", tuple(refs or ()) + P_REFS)

    def text(k: int) -> str:
        return f"{v:.{4 + k}f}" if v >= P_FIXED_MIN else f"{v:.{2 + k}e}"

    lim = _extra_limit(pol) + 2
    k = 0
    t = text(0)
    while not _honest(v, t, rs, "p") and k < lim:
        k += 1
        t = text(k)
    if not _honest(v, t, rs, "p"):
        t = _bound_text(v, rs, t, pol)
    return t


# ---- result-table column kinds --------------------------------------------------------------------------------------
def is_p_name(name: str) -> bool:
    """The established p-column rule (gui.result_view.is_p_column): p, p.value, Pr(>F), p_*, *_p; never log*."""
    n = str(name).lower()
    if n.startswith("log"):      # log10_p / log_p hold log tails, not probabilities (W0-D03)
        return False
    return n in ("p", "p.value", "pr(>f)", "p_value") or n.startswith("p_") or n.endswith("_p")


_EXACT = {
    "df": {"df", "df1", "df2", "ddf", "degf", "df_num", "df_den"},
    "count": {"n", "count", "freq", "frequency", "events", "non_events", "nobs"},
    "se": {"se", "std.error", "std_error", "stderr"},
    "ratio": {"odds_ratio", "rate_ratio", "risk_ratio", "mean_ratio", "count_ratio", "ratio", "irr", "rrr", "or", "hr"},
    "correlation": {"r", "rho", "tau", "cor", "correlation", "partial_r"},
    "probability": {"proportion", "prop", "power", "eta2", "partial_eta2", "omega2", "epsilon2", "r2", "adj_r2",
                    "r_squared", "auc", "sensitivity", "specificity", "accuracy"},
    "percent": {"percent", "pct"},
    "stat": {"t", "f", "z", "chi2", "chisq", "x2", "w", "u", "statistic", "chi_square", "wald", "lr_chi2"},
}


def kind_of_column(name: str) -> str:
    """The formatting kind of a result-table column (PRECISION_POLICY.md section 6); unknown -> 'estimate'.
    Misclassification can only add digits (every kind is the estimate rule plus honesty rules)."""
    n = str(name).strip().lower()
    if is_p_name(n):
        return "p"
    for kind, names in _EXACT.items():
        if n in names:
            return kind
    if n.startswith("df_") or n.endswith("_df"):
        return "df"
    if n.startswith("n_") or n.endswith("_n"):
        return "count"
    if n.startswith("se_") or n.endswith("_se"):
        return "se"
    if n.endswith("_ratio") or n.startswith(("or_ci_", "rr_ci_", "rrr_ci_", "ratio_ci_")):
        return "ratio"
    if n.startswith("prob"):
        return "probability"
    if "%" in n or n.endswith(("_pct", "_percent")):
        return "percent"
    return "estimate"


# ---- v1.6.0 X01 (INT-151-07 / INT-151-08): versioned report precision profile ----------------------------------------
# New interpretations and reports (GUI, Word / PDF, HTML, teaching, exports of v1.6.0 surfaces) use THIS profile:
# a p value is never shown as 0, an inequality is never written after '=', and a shown p is never rounded onto or
# across the user's alpha or a conventional level (digits are added, else the honest bound is shown). Historical stored
# texts keep their bytes (read-time notices: analysis.read_time_notices); the v1.4 profile stays available only as an
# explicitly acknowledged legacy rendering that carries LEGACY_WARNING.
REPORT_PROFILE = "sx-report-precision/1.6.0"
LEGACY_PROFILE = "sx-report-precision/1.4"
DISPLAY_EXPORT_PROFILE = "sx-display-precision/1"     # export opt-in: the user's display policy (v1.5.0 A11)
LEGACY_WARNING = ("Legacy number rendering (StatExplore 1.4 profile) was requested: p values may be rounded onto or "
                  "across the significance level (for example p = 0.0499996 shown as 0.0500). Use the default "
                  "report profile for reporting.")
P_STATUS = ("ok", "missing", "nonestimable", "not_computed")


def _alpha_refs(alpha) -> tuple[float, ...]:
    out = []
    for a in (alpha if isinstance(alpha, (list, tuple)) else (alpha,)):
        a = _plain(a)
        if isinstance(a, (int, float)) and not isinstance(a, bool) and math.isfinite(float(a)) and 0 < float(a) < 1:
            out.append(float(a))
    return tuple(out)


def p_apa(p, *, alpha=None) -> str:
    """APA-style p phrase of the report profile: 'p = .023', 'p < .001' only when .001 is not above any reference,
    digits added until the shown value is on the same side of the user's alpha and every conventional level as p
    (never p = 0 / p = .000; underflow as the honest bound). The inherited text when it is already honest."""
    p = _plain(p)
    if p is None or isinstance(p, bool) or not isinstance(p, (int, float)) or math.isnan(float(p)):
        return "p not available"
    v = float(p)
    refs = tuple(sorted(set(P_REFS + _alpha_refs(alpha))))
    if v <= 0 or v < 1e-300:
        return "p < 1e-300 (log tail not recorded)"
    if v < 0.001 and min(refs) >= 0.001:
        return "p < .001"
    if v < 1e-4:
        t = fmt_p(v, refs=refs)
        return f"p {t}" if t.startswith(("<", ">")) else f"p = {t}"
    k = 3
    s = f"{v:.{k}f}"
    while k < 12 and (float(s) == 0.0 or any((float(s) > r) != (v > r) or (float(s) < r) != (v < r)
                                             for r in refs + (1.0,))):       # never p = 1.000 for p < 1
        k += 1
        s = f"{v:.{k}f}"
    return "p = " + (s[1:] if s.startswith("0.") else s)


def p_report(p, *, alpha=None, log10_p=None, status: str | None = None, style: str = "plain") -> str:
    """The report-profile p phrase: missing ('p not available'), nonestimable ('p not estimable'), not computed and
    estimated p are distinct; an underflowed p is a bound with its log tail; the user's alpha is a reference."""
    if status not in (None, *P_STATUS):
        raise ValueError(f"unknown p status {status!r}")
    if status == "nonestimable":
        return "p not estimable"
    if status == "not_computed":
        return "p not computed"
    p = _plain(p)
    if status == "missing" or p is None or (isinstance(p, float) and math.isnan(p)):
        return "p not available"
    lg = _plain(log10_p)
    lg = float(lg) if isinstance(lg, (int, float)) and not isinstance(lg, bool) else None
    if float(p) <= 0 and (lg is None or not math.isfinite(lg)):
        return "p < 1e-300 (log tail not recorded)"
    if style == "apa" and (lg is None or lg >= -300):
        return p_apa(p, alpha=alpha)
    return p_phrase(p, log10_p=lg, policy=Policy(), refs=_alpha_refs(alpha))


def p_text_misleading(text: str, p, *, alpha=None) -> float | None:
    """The reference level (user alpha or conventional) that the shown p `text` (e.g. '.050', '0.0500') is rounded
    onto or across for the true `p`, or None when the text is honest."""
    s = shown_value(text if not text.startswith(".") else "0" + text)
    v = _plain(p)
    if s is None or not isinstance(v, (int, float)) or isinstance(v, bool):
        return None
    for r in sorted(set(P_REFS + _alpha_refs(alpha))):
        if (s > r) != (v > r) or (s < r) != (v < r):
            return r
    return None


@contextlib.contextmanager
def legacy_profile(*, acknowledged: bool):
    """The v1.4 rendering for a NEW report, only on explicit request: yields LEGACY_WARNING, which the caller must
    show with the output. Refused without the acknowledgment (no silent legacy output)."""
    if not acknowledged:
        raise ValueError("legacy (v1.4) number rendering needs an explicit acknowledgment of its warning")
    with v14_profile():
        yield LEGACY_WARNING
