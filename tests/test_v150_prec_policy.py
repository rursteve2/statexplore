"""A11 display precision policy (docs/v1.5.0/PRECISION_POLICY.md): pinned examples and properties of core.numfmt.

Pinned BEFORE the implementation (the examples of section 8 of the policy). Presentation only: nothing here rounds a
stored value; the property tests check truthfulness of the text against the unrounded value."""
from __future__ import annotations

import math
import random
from dataclasses import replace

import pytest

from statexplore.core import numfmt as nf
from statexplore.core.numfmt import MISSING, NONESTIMABLE, Policy

DEF = Policy()
SIG3 = Policy(mode="significant", sig=3)
FIX2 = Policy(mode="fixed", decimals=2)


@pytest.fixture(autouse=True)
def _default_policy():
    old = nf.get_policy()
    nf.set_policy(Policy())
    yield
    nf.set_policy(old)


def shown(text: str) -> float:
    return float(text.replace("−", "-").replace(",", "").rstrip("%"))


# ---- section 8 examples ----------------------------------------------------------------------------------------------
NUM_CASES = [
    (0.123456, {}, "0.1235"),
    (12.3456, {}, "12.346"),
    (1234.5678, {}, "1234.568"),
    (0.0123456, {}, "0.01235"),
    (0.00056789, {}, "0.0005679"),
    (1.23456e-05, {}, "1.235e-05"),
    (1234567.89, {}, "1.235e+06"),
    (3.57e45, {"kind": "ratio"}, "3.570e+45"),
    (-1.5, {}, "-1.500"),
    (0.5, {}, "0.5000"),
    (2.0, {}, "2"),
    (25000.0, {}, "25000"),
    (25000.0, {"group": True}, "25,000"),
    (0.0, {}, "0"),
    (-0.0, {}, "-0"),
    (None, {}, MISSING),
    (float("nan"), {}, NONESTIMABLE),
    (math.inf, {}, "∞"),
    (-math.inf, {}, "−∞"),
    (True, {}, "yes"),
    (False, {}, "no"),
    (7, {}, "7"),
    (0.123456, {"policy": SIG3}, "0.123"),
    (1234.5678, {"policy": SIG3}, "1235"),
    (1.23456e-05, {"policy": SIG3}, "1.23e-05"),
    (0.123456, {"policy": FIX2}, "0.12"),
    (0.001, {"policy": FIX2}, "1.000e-03"),
    (2.0, {"policy": FIX2}, "2"),
    (0.99996, {"kind": "probability"}, "0.99996"),
    (1 - 1e-12, {"kind": "probability"}, "< 1"),
    (-0.99999, {"kind": "correlation"}, "-0.99999"),
    (99.99996, {"kind": "percent"}, "99.99996%"),
    (99.99996, {"kind": "percent", "unit": ""}, "99.99996"),
    (0.79996, {"kind": "probability", "refs": (0.8,)}, "0.79996"),
    (37.4823, {"kind": "df"}, "37.482"),
    (37.4823, {"kind": "df", "policy": Policy(mode="significant", sig=2)}, "37.5"),
    (12.0, {"kind": "df"}, "12"),
]


@pytest.mark.parametrize("x,kw,want", NUM_CASES)
def test_A11_pinned_examples_fmt_num(x, kw, want):
    assert nf.fmt_num(x, **kw) == want


P_CASES = [
    (0.0123, {}, "0.0123"),
    (1.234e-05, {}, "1.23e-05"),
    (0.0, {}, "< 1e-300"),
    (1e-320, {}, "< 1e-300"),
    (0.0, {"log10_p": -412.345}, "< 1e-300 (log10 p = -412.35)"),
    (0.99996, {}, "0.99996"),
    (0.049996, {"refs": (0.05,)}, "0.049996"),
    (1.0, {}, "1.0000"),
    (None, {}, MISSING),
    (float("nan"), {}, NONESTIMABLE),
]


@pytest.mark.parametrize("p,kw,want", P_CASES)
def test_A11_pinned_examples_fmt_p(p, kw, want):
    assert nf.fmt_p(p, **kw) == want


def test_A11_p_convention_independent_of_mode():
    for pol in (SIG3, FIX2, Policy(mode="fixed", decimals=0)):
        assert nf.fmt_p(0.004, policy=pol) == "0.0040"
        assert nf.fmt_num(0.004, kind="p", policy=pol) == "0.0040"


def test_A11_pinned_examples_interval():
    it = nf.fmt_interval(1.23451, 1.23449, 1.23460)
    assert (it.estimate, it.lower, it.upper, it.warning) == ("1.23451", "1.23449", "1.23460", None)
    it = nf.fmt_interval(0.5, 0.1, math.inf)
    assert (it.estimate, it.lower, it.upper, it.warning) == ("0.5000", "0.1000", "∞", None)
    it = nf.fmt_interval(1.2345, 1.2341, 1.2349, policy=Policy(mode="significant", sig=2))
    assert (it.estimate, it.lower, it.upper) == ("1.2", "1.2", "1.2")
    assert it.warning and "exact" in it.warning
    it = nf.fmt_interval(0.5, -math.inf, None)
    assert (it.lower, it.upper) == ("−∞", MISSING)


def test_A11_interval_reversed_in_storage_is_warned_not_hidden():
    it = nf.fmt_interval(1.0, 2.0, 0.5)
    assert (it.lower, it.upper) == ("2", "0.5000")
    assert it.warning and "reversed" in it.warning


def test_A11_pinned_examples_many_and_raw():
    assert nf.fmt_many([0.1234561, 0.1234569]) == ["0.123456", "0.123457"]   # smallest common k (k = 2)
    assert nf.fmt_many([0.1234561, 0.1234569], policy=SIG3) == ["0.123", "0.123"]
    texts, warn = nf.fmt_many_checked([0.1234561, 0.1234569], policy=SIG3)
    assert warn
    assert nf.fmt_many_checked([1.0, 2.0])[1] is None
    assert nf.fmt_many([2.0, 2.0004]) == ["2", "2.0004"]       # "2" and "2.000" would merge as numbers
    assert [nf.raw(v) for v in (0.1, 1 / 3, -0.0, 5, None, math.inf, float("nan"))] == \
        ["0.1", "0.3333333333333333", "-0.0", "5", MISSING, "inf", "nan"]


def test_A11_numpy_scalars_format_like_python():
    np = pytest.importorskip("numpy")
    assert nf.fmt_num(np.float64(0.123456)) == "0.1235"
    assert nf.fmt_num(np.int64(7)) == "7"
    assert nf.raw(np.float64(0.1)) == "0.1"
    assert nf.fmt_p(np.float64(0.0123)) == "0.0123"


# ---- properties -------------------------------------------------------------------------------------------------------
def _values(seed: int, n: int = 3000) -> list[float]:
    r = random.Random(seed)
    out = []
    for _ in range(n):
        m = r.uniform(-1, 1)
        e = r.randint(-12, 12)
        out.append(m * 10.0 ** e)
    return out


@pytest.mark.parametrize("pol", [DEF, SIG3, FIX2, Policy(mode="fixed", decimals=0), Policy(mode="significant", sig=1)])
def test_A11_nonzero_never_zero_and_within_half_unit(pol):
    for v in _values(1):
        t = nf.fmt_num(v, policy=pol)
        s = shown(t)
        assert v == 0 or s != 0, (v, t)
        assert math.copysign(1, s) == math.copysign(1, v) or s == 0, (v, t)
        # within half a unit of the last shown digit
        mant = t.replace("−", "-").lstrip("-")
        if "e" in mant:
            m, ex = mant.split("e")
            dec = len(m.split(".")[1]) if "." in m else 0
            half = 0.5 * 10.0 ** (int(ex) - dec)
        else:
            dec = len(mant.split(".")[1]) if "." in mant else 0
            half = 0.5 * 10.0 ** (-dec)
        assert abs(s - v) <= half * (1 + 1e-9) + 1e-300, (v, t)


def test_A11_default_adaptive_meets_v14_display_contract_floor():
    """The ATA display contract (precise_enough): >= 3 decimals (or a 3-digit mantissa) for non-integer values."""
    for v in _values(2):
        t = nf.fmt_num(v)
        if float(v).is_integer():
            continue
        if "e" in t:
            assert len(t.split("e")[0].split(".")[1]) >= 3, (v, t)
        else:
            assert len(t.split(".")[1]) >= 3, (v, t)
        assert len(t.replace("-", "").replace(".", "").lstrip("0").split("e")[0]) >= 4, (v, t)   # >= 4 significant


def test_A11_default_p_meets_v14_display_contract_floor():
    r = random.Random(3)
    for _ in range(3000):
        p = 10.0 ** r.uniform(-320, 0)
        t = nf.fmt_p(p)
        assert t != "0" and shown(t.split(" (")[0].replace("< ", "")) > 0
        if t.startswith("<"):
            assert p < 1e-300 and t == "< 1e-300"
        elif "e" in t:
            assert len(t.split("e")[0].split(".")[1]) >= 2
        else:
            assert len(t.split(".")[1]) >= 4


def test_A11_p_never_zero_and_never_one_unless_one():
    for p in [5e-324, 1e-310, 1e-300, 1e-200, 1e-5, 0.00005, 0.99999, 0.999999999, 1 - 1e-15]:
        t = nf.fmt_p(p)
        assert t not in ("0", "0.0000")
        if not t.startswith("<"):
            assert shown(t) != 0
            assert shown(t) != 1 or p == 1, (p, t)
        else:
            assert t.startswith("< 1") and (p < 1e-300 or t == "< 1")


def test_A11_log_tail_used_when_known():
    assert nf.fmt_p(None, log10_p=-500.0) == "< 1e-300 (log10 p = -500.00)"
    assert nf.fmt_p(float("nan"), log10_p=-500.0) == "< 1e-300 (log10 p = -500.00)"
    assert nf.fmt_p(1e-310, log10_p=-310.0) == "< 1e-300 (log10 p = -310.00)"
    assert nf.fmt_p(0.0, log10_p=-math.inf) == "< 1e-300"


@pytest.mark.parametrize("kind,bounds", [("probability", (0.0, 1.0)), ("correlation", (-1.0, 1.0)),
                                         ("percent", (0.0, 100.0))])
@pytest.mark.parametrize("pol", [DEF, SIG3, FIX2])
def test_A11_bounded_quantities_never_shown_as_bound(kind, bounds, pol):
    for b in bounds:
        for d in (1e-3, 1e-5, 1e-7, 1e-10, 1e-14):
            for v in (b - d, b + d):
                if kind != "correlation" and not (bounds[0] <= v <= bounds[1]):
                    continue
                if kind == "correlation" and not (-1 <= v <= 1):
                    continue
                t = nf.fmt_num(v, kind=kind, policy=pol, unit="")
                if t.startswith(("<", ">")):
                    assert (t[0] == "<") == (v < b)
                    continue
                assert shown(t) != b, (kind, v, t)
        assert nf.fmt_num(b, kind=kind, policy=pol, unit="") == str(int(b))


def test_A11_threshold_refs_keep_side():
    r = random.Random(4)
    for _ in range(2000):
        thr = r.choice([0.05, 0.8, 0.9, 0.0, 1.96])
        v = thr + r.choice([-1, 1]) * 10.0 ** r.uniform(-12, -2)
        t = nf.fmt_num(v, refs=(thr,))
        if t.startswith(("<", ">")):
            assert (t[0] == "<") == (v < thr)
        else:
            assert (shown(t) > thr) == (v > thr) and shown(t) != thr


@pytest.mark.parametrize("pol", [DEF, SIG3, FIX2])
def test_A11_intervals_never_reversed_and_merges_warned(pol):
    r = random.Random(5)
    for _ in range(2000):
        c = r.uniform(-100, 100) * 10.0 ** r.randint(-6, 6)
        w = abs(c) * 10.0 ** r.uniform(-9, 0) + 1e-300
        lo, hi = c - w * r.random(), c + w * r.random()
        it = nf.fmt_interval(c, lo, hi, policy=pol)
        a, e, b = shown(it.lower), shown(it.estimate), shown(it.upper)
        assert a <= e <= b, (c, lo, hi, it)
        merged = (a == e and lo != c) or (e == b and hi != c) or (a == b and lo != hi)
        assert bool(it.warning) == merged, (c, lo, hi, it)
        if pol.mode == "adaptive" and merged:
            # only when the ends differ beyond max_sig significant digits
            assert min(abs(c - lo) if lo != c else math.inf, abs(hi - c) if hi != c else math.inf) < abs(c) * 1e-7


def test_A11_many_preserves_order_and_distinctness():
    r = random.Random(6)
    for _ in range(300):
        base = r.uniform(-1e5, 1e5)
        vals = [base + r.uniform(-1, 1) * 10.0 ** r.uniform(-6, 2) for _ in range(8)]
        texts = nf.fmt_many(vals)
        sv = [shown(t) for t in texts]
        for i in range(len(vals)):
            for j in range(len(vals)):
                if vals[i] < vals[j]:
                    assert sv[i] <= sv[j]
                    if abs(vals[i] - vals[j]) > max(abs(vals[i]), abs(vals[j])) * 1e-7:
                        assert sv[i] < sv[j], (vals[i], vals[j], texts[i], texts[j])


def test_A11_formatting_does_not_mutate_and_is_deterministic():
    vals = [0.1234561, 0.1234569, None, float("nan"), -0.0]
    snap = list(vals)
    a = nf.fmt_many(vals)
    b = nf.fmt_many(vals)
    assert a == b and vals[:2] == snap[:2] and vals[2] is None and math.isnan(vals[3])
    assert math.copysign(1, vals[4]) == -1


# ---- settings validation -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("bad", [Policy(mode="pretty"), Policy(sig=0), Policy(sig=9, max_sig=8), Policy(max_sig=18),
                                 Policy(decimals=-1), Policy(decimals=16), Policy(floor_decimals=-1),
                                 Policy(sci_small=0.0), Policy(sci_large=0.5), Policy(p_floor=0.0),
                                 Policy(p_floor=0.01)])
def test_A11_set_policy_rejects_invalid_and_keeps_previous(bad):
    nf.set_policy(Policy(mode="significant", sig=5))
    with pytest.raises(ValueError):
        nf.set_policy(bad)
    assert nf.get_policy() == Policy(mode="significant", sig=5)


def test_A11_policy_change_notifies_subscribers_and_global_default_applies():
    seen = []
    unsub = nf.subscribe(lambda: seen.append(nf.get_policy().mode))
    try:
        nf.set_policy(SIG3)
        assert nf.fmt_num(0.123456) == "0.123"
        nf.set_exact_view(True)
        assert nf.exact_view() is True
        nf.set_exact_view(False)
    finally:
        unsub()
    nf.set_policy(DEF)
    assert seen == ["significant", "significant", "significant"]
    assert nf.fmt_num(0.123456) == "0.1235"


def test_A11_kind_of_column():
    k = nf.kind_of_column
    assert [k(c) for c in ("p", "p.value", "Pr(>F)", "p_adj", "shapiro_p", "log10_p", "log_p")] == \
        ["p"] * 5 + ["estimate"] * 2
    assert [k(c) for c in ("df", "df1", "df_resid", "ddf")] == ["df"] * 4
    assert [k(c) for c in ("n", "n_used", "count", "events")] == ["count"] * 4
    assert [k(c) for c in ("se", "SE", "std.error", "robust_se")] == ["se"] * 4
    assert [k(c) for c in ("odds_ratio", "IRR", "or_ci_low", "rate_ratio")] == ["ratio"] * 4
    assert [k(c) for c in ("r", "rho", "tau")] == ["correlation"] * 3
    assert [k(c) for c in ("proportion", "power", "eta2", "R2", "adj_R2", "auc")] == ["probability"] * 6
    assert [k(c) for c in ("percent", "row %", "miss_pct")] == ["percent"] * 3
    assert [k(c) for c in ("estimate", "B", "mean", "ci_low", "term")] == ["estimate"] * 5


def test_A11_v14_profile_and_export_profile_flags():
    assert nf.v14_active() is False
    with nf.v14_profile():
        assert nf.v14_active() is True
    assert nf.v14_active() is False
    # Superseded default (v1.6.0 INT-160-01): export_profile() gives the v1.4 text only under the explicit, warned
    # legacy choice (new default: tests/test_v160_infra2_x01_export.py); the opt-in assertion below is unchanged.
    nf.set_export_legacy(True, acknowledged=True)
    try:
        with nf.export_profile():
            assert nf.v14_active() is True
    finally:
        nf.set_export_legacy(False)
    with nf.export_profile():
        assert nf.v14_active() is False
    nf.set_policy(replace(DEF, apply_to_exports=True))
    with nf.export_profile():
        assert nf.v14_active() is False
