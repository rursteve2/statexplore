"""v1.5.1 workstream `fix`: the reviewer's G5 part A findings N1 - N5 and N7 (E:/sx_v151_work/review/G5_partA_report.md).

Oracles (never the app's output):
* G5-N1: Reiter (2007) small-sample D1 df in exact rational arithmetic (fractions.Fraction), written here from the
  published expression (mitml 0.4-5 form), including the derivation domain c2 = v* - 4(1 + a) > 0 (owner decision
  OWN-151-03, 2026-12-14: refuse whenever c2 <= 0); the per-imputation estimates are binary64 values, so r is exact.
* G5-N2: TOST decision from an independent Rubin / Barnard-Rubin computation (written here) and SciPy t tails.
* G5-N3: the invariance law under exact power-of-two scaling (bit-identical standardized data) and the native V15-PF02
  tight value 25.391838850602873.
* G5-N4: the production option list (statexplore.analysis.builders) and the capability register.
* G5-N5: the APA 7 p convention (p < .001; exact p to three decimals without a leading zero).
* G5-N7: the documented exception contract of statexplore.mi.store.from_bytes.
"""
from __future__ import annotations

import io
import json
import math
import zipfile
from fractions import Fraction as Fr
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import pooling as P
from statexplore.mi import records
from statexplore.mi import results as RS
from statexplore.mi import routes as R
from statexplore.mi import sensitivity as S


def _ds(raw: pd.DataFrame, cat=()) -> Dataset:
    metas = []
    for i, c in enumerate(raw):
        is_cat = c in cat
        storage = Storage.STRING if is_cat and raw[c].dtype == object else Storage.NUMERIC
        metas.append(VariableMeta(c, make_alias(i), storage, Measure.NOMINAL if is_cat else Measure.CONTINUOUS))
    return Dataset(raw, metas, SourceInfo(path="synthetic.csv", format="csv"))


# ===================================================================================================== G5-N1 (Reiter)

def _reiter_exact(r: Fr, t: int, dfc: int):
    """(c2, v) exactly; v is None outside the derivation domain c2 <= 0 (OWN-151-03)."""
    a = r * t / (t - 2)
    vs = Fr(dfc + 1, dfc + 3) * dfc
    c1, c2 = vs - 2 * (1 + a), vs - 4 * (1 + a)
    if c2 <= 0:
        return c2, None
    if t == 4:
        return c2, Fr(4)                                 # the limit of the expression as k(m - 1) -> 4
    if a == 0:
        return c2, vs
    c0 = Fr(1, t - 4)
    z = (1 / c2 + c0 * (a * a * c1 / ((1 + a) ** 2 * c2)) + c0 * (8 * a * a * c1 / ((1 + a) * c2 ** 2)
         + 4 * a * a / ((1 + a) * c2)) + c0 * (4 * a * a / (c2 * c1) + 16 * a * a * c1 / c2 ** 3)
         + c0 * (8 * a * a / c2 ** 2))
    return c2, 4 + 1 / z


def _d1_design(k: int, m: int, spread: float):
    """U_i = I_k; Q_i[j] = (j + 1) + spread * s_i (j + 1) with s_i = +1 / -1 alternating (m even: mean = centre)."""
    Q = np.array([[(j + 1) + spread * (1 if i % 2 == 0 else -1) * (j + 1) for j in range(k)] for i in range(m)])
    U = np.tile(np.eye(k), (m, 1, 1))
    Qf = [[Fr(float(x)) for x in row] for row in Q]
    qbar = [sum(Qf[i][j] for i in range(m)) / m for j in range(k)]
    trB = sum(sum((Qf[i][j] - qbar[j]) ** 2 for i in range(m)) / (m - 1) for j in range(k))
    return Q, U, (1 + Fr(1, m)) * trB / k              # r exactly (Ubar = I)


_DESIGNS = [(1, 6), (2, 4), (3, 10), (2, 3)]           # t = k(m - 1) = 5, 6, 27, 4
_GRID = [(k, m, dfc, s) for k, m in _DESIGNS for dfc in (1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 100)
         for s in (0.0, 0.001, 0.1, 0.3, 1.0, 2.5)]


@pytest.mark.parametrize("k,m,dfc,spread", _GRID, ids=[f"k{k}m{m}-df{d}-s{s:g}" for k, m, d, s in _GRID])
def test_G5_N1_reiter_df_refused_outside_its_derivation_domain_exact_rational_oracle(k, m, dfc, spread):
    Q, U, r = _d1_design(k, m, spread)
    c2, v = _reiter_exact(r, k * (m - 1), dfc)
    w = P.d1(Q, U, dfc)
    if abs(c2) < Fr(1, 10 ** 9):    # at the pole (k1m6-df15-s1: c2 = 0 exactly): binary64 rounding decides the side;
        # either a refusal (c2 <= 0) or the pole limit 4 from inside, never another value
        assert w.reason == "reiter_domain" or (w.ok and abs(w.df2 - 4.0) <= 1e-6), (w.status, w.df2)
        return
    if v is None:                                      # c2 <= 0: typed refusal, never a df (v1.5.0 / c26acd8 kept it)
        assert (w.status, w.reason, w.df2, w.p) == ("nonestimable", "reiter_domain", None, None), (w.status, w.df2)
        assert "not defined" in P.REASONS["reiter_domain"]
    else:                                              # inside: the exact Reiter df (limits included)
        assert w.ok, (w.status, w.reason)
        assert abs(w.df2 - float(v)) <= 1e-12 * float(v), (w.df2, float(v))


def test_G5_N1_reviewer_counterexample_df_above_vstar_is_refused():
    """p_reiter2.py: dfc = 10, r = 5, k = 3, m = 10 gave df2 = 16117 against v* = 8.46 (anti-conservative F)."""
    c2, v = _reiter_exact(Fr(5), 27, 10)
    assert c2 < 0 and v is None
    assert math.isnan(P.reiter_df(5.0, 27, 10.0)) and not P.reiter_in_domain(5.0, 27, 10.0)
    Q, U, r = _d1_design(3, 10, 2.0)
    c2, v = _reiter_exact(r, 27, 10)
    assert c2 < 0 and v is None
    w = P.d1(Q, U, 10)
    assert (w.status, w.reason, w.df2) == ("nonestimable", "reiter_domain", None)


def test_G5_N1_exact_limits_inside_the_domain_are_kept():
    # a = 0 with c2 > 0: v = v* exactly (dfc = 10: 110 / 13)
    assert P.reiter_df(0.0, 38, 10.0) == pytest.approx(110 / 13, rel=1e-15)
    w = P.d1(np.tile([1.0, 2.0], (20, 1)), np.tile(np.eye(2), (20, 1, 1)), 10)
    assert w.ok and w.df2 == pytest.approx(110 / 13, rel=1e-15)
    # c2 tiny positive (next to the pole): v -> 4 from above
    dfc, t = 6.0, 5
    vs = (dfc + 1) / (dfc + 3) * dfc
    a = (vs - 4.0) / 4.0 * (1 - 1e-12)
    v = P.reiter_df(a * (t - 2) / t, t, dfc)
    c2, ve = _reiter_exact(Fr(a * (t - 2) / t), t, 6)
    assert c2 > 0 and abs(v - float(ve)) <= 1e-12 * float(ve) and 4.0 <= v < 4.01
    # exact pole c2 = 0 and a = 0 with v* <= 4 (dfc <= 5) are outside the domain (OWN-151-03; c26acd8 gave 4 / v*)
    assert math.isnan(P.reiter_df(0.0, 38, 3.0)) and math.isnan(P.reiter_df(0.0, 38, 5.0))
    w3 = P.d1(np.tile([1.0, 2.0], (20, 1)), np.tile(np.eye(2), (20, 1, 1)), 3)
    assert (w3.status, w3.reason) == ("nonestimable", "reiter_domain")
    # t = 4 (limit 4) only inside the domain; V15-PF06 VA6 (dfcom 30) keeps df2 = 4
    Q, U, r = _d1_design(2, 3, 0.3)
    assert _reiter_exact(r, 4, 30)[1] == 4 and P.d1(Q, U, 30).df2 == 4.0
    assert _reiter_exact(r, 4, 5)[1] is None and P.d1(Q, U, 5).reason == "reiter_domain"


def test_G5_N1_withheld_joint_test_states_its_reason_on_the_display():
    w = P.d1(np.tile([1.0, 2.0], (20, 1)), np.tile(np.eye(2), (20, 1, 1)), 3, tested=["a", "b"])
    rec = {"production_key": "lm", "m": 20, "status": "ok", "joint_tests": [{"name": "a, b", **w.to_dict()}]}
    disp = records.display(rec)
    assert disp["joint_tests"]["rows"][0][-1] == "nonestimable"
    assert any(n.startswith("a, b: nonestimable (reiter_domain): ") and P.REASONS["reiter_domain"] in n
               for n in disp["notes"])
    ok = P.d1(np.tile([1.0, 2.0], (20, 1)), np.tile(np.eye(2), (20, 1, 1)), 10)
    disp2 = records.display({"production_key": "lm", "m": 20, "status": "ok",
                             "joint_tests": [{"name": "a, b", **ok.to_dict()}]})
    assert disp2["notes"] == []                         # positive control: no note for an ok test


# ===================================================================================================== G5-N2 (margins)

def _rubin(Q, U, dfcom):
    Q, U = np.asarray(Q, float), np.asarray(U, float)
    m = len(Q)
    qbar, ubar, b = Q.mean(), U.mean(), Q.var(ddof=1)
    t = ubar + (1 + 1 / m) * b
    lam = (1 + 1 / m) * b / t
    nu = 1 / (lam ** 2 / (m - 1) + 1 / ((dfcom + 1) / (dfcom + 3) * dfcom * (1 - lam)))
    return qbar, math.sqrt(t), nu


def _delta_record(monkeypatch, deltas=(-0.5, 0.0, 0.5, 2.0), lower=-1.0, upper=1.0):
    raw = pd.DataFrame({"y": [1., 2., 3., np.nan, 5., 6., 7., 8.], "g": ["A"] * 4 + ["B"] * 4})
    ds = _ds(raw, ("g",))
    spec = R.MIAnalysisSpec("equivalence_tost", {"dependent": ["y"], "group": ["g"]},
                            {"design": "welch", "alpha": .05, "lower": lower, "upper": upper})
    full = _ds(raw.fillna({"y": 4.0}), ("g",))

    def fake_run(worker, ds_, spec_, completed, identity, workdir=None):
        d = float(identity.set_id)
        f = {"status": "ok", "rows": [str(i) for i in range(8)], "n": 8, "est": [0.05 + d], "V": [[0.01]],
             "df_com": 6, "levels": {}}
        return R.assemble(full, spec_, R.route_for("equivalence_tost"), {"fits": [f, {**f, "est": [0.07 + d]}]},
                          identity, 2, df_rule="min")

    monkeypatch.setattr(S.R, "run", fake_run)
    plan = S.SensitivityPlan(target="y", scale="outcome_units", deltas=tuple(deltas), rationale="G5-N2 probe")
    scen = [S.Scenario(d, [], R.SetIdentity(set_id=repr(d))) for d in deltas]
    return S.delta_sensitivity(None, ds, spec, plan, scen, term="difference"), deltas, lower, upper


def _tost_decision(d, lower, upper):
    q, se, nu = _rubin([0.05 + d, 0.07 + d], [0.01, 0.01], 6)
    p = max(stats.t.sf((q - lower) / se, nu), stats.t.cdf((q - upper) / se, nu))
    return ("equivalence demonstrated (both one-sided pooled tests reject)" if p < .05
            else "equivalence not demonstrated")


def test_G5_N2_delta_grid_shows_each_scenario_margin_decision_and_its_flip(monkeypatch):
    rec, deltas, lo, hi = _delta_record(monkeypatch)
    assert rec["status"] == "ok", rec
    want = [_tost_decision(d, lo, hi) for d in deltas]
    assert len(set(want)) == 2                          # the oracle says the decision flips inside the grid
    (tab, *_) = RS.sensitivity_tables(rec)
    assert tab.columns[-3:] == ["CI excludes null", "margin decision", "margin decision differs from reference delta"]
    ref = want[deltas.index(0.0)]
    assert [r[-2] for r in tab.rows] == want
    assert [r[-1] for r in tab.rows] == ["yes" if w != ref else "no" for w in want]
    # stored / exported tables (AnalysisResult) and the report text (messages) carry the same decisions
    s = type("Set", (), {"set_id": "s", "manifest_sha256": "h"})()
    res = RS.sensitivity_result(rec, s, R.MIAnalysisSpec("equivalence_tost", {}), None, "delta grid")
    stored = res.tables[0]
    assert stored.columns == tab.columns and [r[-2] for r in stored.rows] == want
    line = next(m for m in res.messages if m.startswith("Equivalence / noninferiority decision per scenario"))
    assert "CHANGES" in line and all(w in line for w in set(want))


def test_G5_N2_positive_control_records_without_margin_decisions_display_as_before(monkeypatch):
    rec, *_ = _delta_record(monkeypatch)
    old = json.loads(json.dumps(rec))
    for r in old["scenarios"]:
        r.pop("margin_decision")
    (tab, *_) = RS.sensitivity_tables(old)
    assert tab.columns == ["delta", "status", "estimate", "CI", "FMI", "p", "CI excludes null"]
    assert all(len(r) == 7 for r in tab.rows) and RS.margin_summary(old) == ""
    same, *_ = _delta_record(monkeypatch, deltas=(0.0, 0.25))
    assert "the decision is the same in every analysed scenario" in RS.margin_summary(same)


# ===================================================================================================== G5-N3 (MCAR)

PF02 = Path(__file__).parent / "fixtures" / "v150" / "V15-PF02"


def _mcar(raw):
    from statexplore.mi.mcar import little_mcar
    from statexplore.mi.missingness import freeze_view

    return little_mcar(freeze_view(_ds(raw), list(raw.columns)))


@pytest.mark.parametrize("e", [600, -600, 1000, -1000, 0])
def test_G5_N3_mcar_beyond_1e154_is_computed_and_exactly_invariant_under_power_of_two_scaling(e):
    raw = pd.read_csv(PF02 / "pf02_mar.csv")
    native = json.loads((PF02 / "expected.json").read_text(encoding="utf-8"))["pf02_mar"]["tight"]["statistic"]
    col = raw.columns[0]
    sc = raw.copy()
    sc[col] = raw[col] * 2.0 ** e                      # exact in binary64 (no subnormals for |e| <= 1000 here)
    assert (sc[col] / 2.0 ** e).equals(raw[col])
    r = _mcar(sc)
    assert r.status == "ok", (r.capability_id, r.reason)
    assert r.statistic == 25.391838850602873           # PF02 positive control, bit for bit at every scale
    assert abs(r.statistic - native) <= 1e-9 * native
    if abs(e) >= 600:                                  # variance 2^+-1200 is beyond binary64: withheld, not inf / 0
        assert r.sigma is None and json.dumps(r.to_dict(), allow_nan=False)


def test_G5_N3_decimal_1e200_scales_agree_with_the_unscaled_statistic():
    raw = pd.read_csv(PF02 / "pf02_mar.csv")
    for f in (1e200, 1e-200):
        sc = raw.copy()
        sc[raw.columns[1]] = raw[raw.columns[1]] * f
        r = _mcar(sc)
        assert r.status == "ok" and abs(r.statistic - 25.391838850602873) <= 1e-12 * 25.4, (f, r.reason)


# ===================================================================================================== G5-N4 (adjust)

@pytest.mark.parametrize("key,variables", [("anova_oneway", {"dependent": ["y"], "factors": ["g"]}),
                                           ("anova_factorial", {"dependent": ["y"], "factors": ["g", "h"]})])
def test_G5_N4_unknown_adjustment_is_an_invalid_option_not_a_tukey_refusal(key, variables):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.mi.route_capabilities import METRIC_REFUSALS

    d = _ds(pd.DataFrame({"y": [float(i) for i in range(12)], "g": ["A", "A", "B", "B", "C", "C"] * 2,
                          "h": ["u"] * 6 + ["v"] * 6}), ("g", "h"))
    frames = [d.raw.copy(), d.raw.copy()]
    production = [c[0] for c in next(o for o in BY_KEY[key].options if o.key == "adjust").choices]
    for bad in ("BH", "sidak", "fdr", ""):
        assert bad not in production
        with pytest.raises(R.RouteRefusal) as e:
            R.prepare(d, R.MIAnalysisSpec(key, variables, {"adjust": bad}), frames)
        assert (e.value.status, e.value.reason, e.value.capability_id) == ("invalid", "posthoc_adjust", "")
        assert "Tukey" not in e.value.message and repr(bad) in e.value.message
        assert all(w in e.value.message for w in ("Holm", "Bonferroni", "none"))
    with pytest.raises(R.RouteRefusal) as e:           # Tukey keeps its own capability id and text
        R.prepare(d, R.MIAnalysisSpec(key, variables, {"adjust": "tukey"}), frames)
    assert e.value.capability_id == "mi.option.posthoc_tukey"
    assert e.value.message.startswith(METRIC_REFUSALS["mi.option.posthoc_tukey"])
    for ok in ("holm", "bonferroni", "none"):
        R.prepare(d, R.MIAnalysisSpec(key, variables, {"adjust": ok}), frames)


# ===================================================================================================== G5-N5 (APA p)

def _apa(p):                                           # APA 7 oracle for the values used here
    return "p < .001" if p < .001 else "p = " + f"{p:.3f}".lstrip("0")


@pytest.mark.parametrize("padj", [0.0, 1e-320, 0.0004, 0.0123, 0.2])
def test_G5_N5_apa_style_adjusted_p_follows_the_apa_convention(padj):
    from statexplore.analysis.reporting import Fact
    from statexplore.core import numfmt
    from statexplore.teaching_library import render

    line = render.fact_line(Fact("t", "effect", p=0.2, p_adj=("holm", padj)), "apa7", 0.95)
    assert line == f"effect: {_apa(0.2)}, adjusted {_apa(padj)}".replace("adjusted p ", "adjusted p (holm) ", 1)
    assert "1e-300" not in line and "= <" not in line
    for st in ("clinical", "general"):                 # positive control: the other styles keep numfmt.p_phrase
        other = render.fact_line(Fact("t", "effect", p=0.2, p_adj=("holm", padj)), st, 0.95)
        assert other.endswith("adjusted " + numfmt.p_phrase(padj).replace("p ", "p (holm) ", 1))


# ===================================================================================================== G5-N7 (store)

def _archive(members: dict, files: dict) -> bytes:
    from statexplore.mi import store

    mf = {"schema": store.SET_SCHEMA, "members": members}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("manifest.json", store.manifest_bytes(mf))
        for n, b in files.items():
            z.writestr(n, b)
    return buf.getvalue()


def test_G5_N7_programming_errors_are_not_reported_as_damaged_archives(monkeypatch):
    from statexplore.mi import store

    data = _archive({}, {})

    def bug(*a, **k):
        raise KeyError("defect in the reader")

    monkeypatch.setattr(store, "_read_member", bug)
    with pytest.raises(KeyError):                      # c26acd8: MIRefusal("mi.store.integrity", "damaged archive")
        store.from_bytes(data)
    assert not any(e in store._CONTAINER_ERRORS for e in (KeyError, TypeError, AttributeError))


@pytest.mark.parametrize("rec", [{"sha256": "0" * 64}, {"size": "3", "sha256": "0" * 64}, {"size": 3},
                                 {"size": 3, "sha256": 7}, {"size": True, "sha256": "0" * 64}])
def test_G5_N7_malformed_member_records_stay_typed_integrity_refusals(rec):
    from statexplore.mi import store
    from statexplore.mi.capabilities import MIRefusal

    with pytest.raises(MIRefusal) as e:
        store.from_bytes(_archive({"a.bin": rec}, {"a.bin": b"abc"}))
    assert e.value.capability_id == "mi.store.integrity"
