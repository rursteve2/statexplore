"""Beta.3 workstream D03 -- request decision 2, B2-STAT-D03 (provisional P2): nnet::multinom's relative-improvement stop
(reltol 1e-8) ended far from the maximum likelihood with predictors on very different scales (or far from zero), and the
app reported the fit as converged.

Correction (analysis/multinom_rule.py, multinomial fitting rule 2): nnet start, Newton-Raphson on the exact
log-likelihood (affine invariant), stationarity check (Newton decrement <= 1e-6 SE) or a flag with the stable identifier
`multinom.fit.not_at_mle`; covariance from the equilibrated Hessian; Type II term tests with every reduced model fitted
by the same rule. Paths: ordinary fit, Model Comparison, Discovery (fit rules 5, family scoped), AMD validation refits,
regenerated candidate scripts (original rule for history), educational code.

Oracle: tests/b3_d03_ref.py -- an independent numpy Newton-Raphson on CENTRED and SCALED design columns, iterated to a
decrement < 1e-12 and back-transformed (not nnet, not the app). Tolerances: PF024 multinomial keys (atol 2e-6, rtol
2e-4; Permanent Fixtures v0.16.0 PF019_031/expected.csv, unchanged) for every coefficient, and the rule's own claim
|dB| <= 1e-6 SE. Synthetic data only.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from scipy import stats as st  # noqa: E402

from b2_stat_util import fit, load, table  # noqa: E402
from b3_d03_ref import codes, design, mle  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "b3_d03" / "beta2_multinomial_ill_scaled.sxp"
FIX_SHA256 = "32987487fc74f6ba3fd6d04954f51a9842101242c2c3f26aab39da63ca028a35"
PF_ATOL, PF_RTOL = 2e-6, 2e-4          # PF024 multi.* (PF019_031/expected.csv, PF v0.16.0) -- not relaxed
SE_UNITS = 1e-6                        # the rule's claim: every coefficient within 1e-6 SE of the maximum
COEF = "Coefficients (baseline-category logits)"
NOT_AT_MLE = "multinom.fit.not_at_mle"


# ===================================================================================================== data / helpers

def _scaled(ratio: float, offset: bool, seed: int = 8, n: int = 300) -> pd.DataFrame:
    """Two predictors with SD sqrt(ratio) and 1/sqrt(ratio) (scale ratio `ratio`); `offset` moves the first one 50 SD
    away from zero (a year / blood-pressure-like predictor). True model on the standardized predictors."""
    rng = np.random.default_rng(seed)
    za, zb = rng.normal(size=n), rng.normal(size=n)
    P = np.c_[np.ones(n), np.exp(0.8 * za - 0.5 * zb), np.exp(-0.6 * za + 0.9 * zb)]
    P /= P.sum(1, keepdims=True)
    y = [rng.choice(["a", "b", "c"], p=p) for p in P]
    s = math.sqrt(ratio)
    return pd.DataFrame({"u": s * za + (50 * s if offset else 0.0), "w": zb / s, "y": y})


def _ref_for(df, resp, order, terms, levels=None):
    X, names, assign = design(df, terms, levels)
    return mle(X, codes(df[resp], order), len(order)), X, names, assign


def _compare_coefs(res, ref, order, names, *, rename=lambda t: t):
    """Every coefficient row of the app against the reference: PF024 tolerance AND |dB| <= 1e-6 SE; SE rel 1e-6;
    Wald CI bounds (RRR scale) rel 1e-6. Returns the worst |dB|/SE."""
    co = table(res, COEF)
    assert set(co["reference_category"]) == {order[0]}
    worst = 0.0
    for k, cat in enumerate(order[1:]):
        for j, nm in enumerate(names):
            r = co[(co["comparison_category"] == cat) & (co["term"] == rename(nm))]
            assert len(r) == 1, (cat, nm, co[["comparison_category", "term"]].values.tolist())
            r = r.iloc[0]
            b, se = ref["B"][k, j], ref["se"][k, j]
            z = abs(r["B"] - b) / se
            worst = max(worst, z)
            assert abs(r["B"] - b) <= PF_ATOL + PF_RTOL * abs(b), (cat, nm, r["B"], b)
            assert z <= SE_UNITS, (cat, nm, z)
            assert abs(r["se"] - se) <= 1e-6 * se, (cat, nm, r["se"], se)
            # BETA3-AUD-06: Wald z and the TWO-sided p against the reference (scipy, not R)
            assert abs(r["z"] - b / se) <= 1e-5 and abs(r["p"] - 2 * st.norm.sf(abs(b / se))) <= 1e-5, \
                (cat, nm, r["z"], r["p"], b / se)
            zq = st.norm.ppf(0.975)
            for col, lb in (("ci_low", b - zq * se), ("ci_high", b + zq * se)):     # Wald bounds, RRR scale
                v = r[col]
                if -700 < lb < 700:
                    assert abs(v - math.exp(lb)) <= 1e-6 * math.exp(lb), (cat, nm, col, v, math.exp(lb))
                else:          # exp() outside double range: the app shows 0 / no value, never a wrong finite number
                    assert v is None or (isinstance(v, float) and (math.isinf(v) or v == 0.0 or math.isnan(v))), v
    assert len(co) == (len(order) - 1) * len(names)
    return worst


def _fit_row(res):
    return table(res, "Model fit").iloc[0]


def _probabilities(res, ref, df, focal, others, order, terms, levels=None):
    """Predicted category probabilities table vs the reference model at the same grid (focal over 5 points of its
    range, other numeric predictors at their mean)."""
    pp = table(res, "Predicted category probabilities")
    grid = np.linspace(df[focal].min(), df[focal].max(), 5)
    nd = pd.DataFrame({focal: grid, **{o: np.full(5, df[o].mean()) for o in others}})
    Xn, _, _ = design(nd, terms, levels)
    P = ref["probs"](Xn)
    for k, cat in enumerate(order):
        assert np.allclose(pp[f"P_{cat}"].to_numpy(float), P[:, k], rtol=0, atol=1e-9), cat
    assert np.allclose(pp[[f"P_{c}" for c in order]].sum(axis=1), 1.0, atol=1e-12)


# =========================================================================== 1. ordinary fit across scale ratios

RATIOS = [1.0, 1e2, 1e4, 1e6, 1e8]


@pytest.mark.r
@pytest.mark.parametrize("offset", [False, True], ids=["centred", "offset50sd"])
@pytest.mark.parametrize("ratio", RATIOS, ids=[f"ratio{r:g}" for r in RATIOS])
def test_b2_stat_d03_ordinary_fit_is_the_mle_across_scale_ratios(r_session, tmp_path, ratio, offset):
    """Red on beta.2: from ratio 1e2 (or any offset predictor) coefficients are 1e-3 to several SE from the maximum
    (outside PF024), and at 1e8 the raw Hessian solve() refused the fit as 'singular'. Rule 2: within 1e-6 SE."""
    df = _scaled(ratio, offset)
    ds, _ = load(tmp_path, df, "s.csv", {"u": "continuous", "w": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["u", "w"])
    assert res.status.value in ("ok", "warning"), res.messages
    order, terms = ["a", "b", "c"], [("u",), ("w",)]
    ref, X, names, _ = _ref_for(df, "y", order, terms)
    assert ref["decrement"] < 1e-12
    worst = _compare_coefs(res, ref, order, names)
    f = _fit_row(res)
    assert bool(f["converged"]) is True
    assert abs(f["deviance"] - ref["deviance"]) <= 1e-7 and abs(f["logLik"] - ref["loglik"]) <= 1e-7
    assert abs(f["AIC"] - (ref["deviance"] + 2 * 6)) <= 1e-7
    null = mle(np.ones((len(df), 1)), codes(df["y"], order), 3)
    assert abs(f["LR_chi2"] - (null["deviance"] - ref["deviance"])) <= 1e-6 and int(f["df"]) == 4
    assert abs(f["p"] - st.chi2.sf(null["deviance"] - ref["deviance"], 4)) <= 1e-6       # BETA3-AUD-06: upper tail
    assert abs(f["McFadden_R2"] - (1 - ref["deviance"] / null["deviance"])) <= 1e-9
    # Type II term tests: each main effect against the model without it (no relatives here)
    tt = table(res, "Term tests (likelihood-ratio, Type II)")
    for j, v in enumerate(["u", "w"]):
        red = mle(np.delete(X, j + 1, axis=1), codes(df["y"], order), 3)
        row = tt[tt["term"] == v].iloc[0]
        assert abs(row["LR_chi2"] - (red["deviance"] - ref["deviance"])) <= 1e-6 and int(row["df"]) == 2
        # BETA3-AUD-06: the Type II p (new code in rule 2) is the UPPER chi-square tail of the oracle LR
        assert abs(row["p"] - st.chi2.sf(red["deviance"] - ref["deviance"], 2)) <= 1e-6, (v, row["p"])
    _probabilities(res, ref, df, "u", ["w"], order, terms)
    sup = res.values["supplement"]["multinom_fit"]
    assert sup["rule"] == 2 and sup["converged"] is True and sup["decrement"] <= 1e-6
    assert not any(NOT_AT_MLE in m for m in res.messages)
    print(f"ratio {ratio:g} offset {offset}: worst |dB|/SE = {worst:.3g}, decrement {sup['decrement']:.3g}")


# ================================================= 2. orientation, reference level, factor x interaction, K = 4

@pytest.mark.r
def test_b2_stat_d03_orientation_reference_factor_interaction_k4(r_session, tmp_path):
    """K = 4 unordered categories, reference = the LAST category, an ill-scaled predictor (mean 5e4, SD 1e3) crossed
    with a 3-level factor: every row is (category vs the explicit reference, term) and equals the reference model;
    Type II term tests follow car::Anova's definition (main effects tested without their interaction relatives)."""
    rng = np.random.default_rng(5)
    n = 400
    g = rng.choice(["u", "v", "w"], n)
    z = rng.normal(size=n)
    eta = np.c_[np.zeros(n), .5 * z + (g == "v"), -.4 * z + .3 * (g == "w") * z, np.full(n, .2)]
    P = np.exp(eta)
    P /= P.sum(1, keepdims=True)
    y = np.array([rng.choice(list("abcd"), p=p) for p in P])
    df = pd.DataFrame({"x": 5e4 + 1e3 * z, "g": g, "y": y})
    ds, _ = load(tmp_path, df, "k4.csv", {"x": "continuous", "g": "nominal", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {"reference": "d", "interactions": "two_way"}, dependent="y",
              predictors=["x", "g"])
    assert res.status.value in ("ok", "warning"), res.messages
    order = ["d", "a", "b", "c"]                     # reference first, then the remaining categories in label order
    lv = {"g": ["u", "v", "w"]}
    terms = [("x",), ("g",), ("x", "g")]
    ref, X, names, assign = _ref_for(df, "y", order, terms, lv)
    worst = _compare_coefs(res, ref, order, names, rename=lambda t: t.replace("gv", "g=v").replace("gw", "g=w"))
    assert worst <= SE_UNITS
    assert bool(_fit_row(res)["converged"]) is True
    tt = table(res, "Term tests (likelihood-ratio, Type II)").set_index("term")
    yc = codes(df["y"], order)
    keep = lambda drop: np.array([a not in drop for a in assign])  # noqa: E731
    dev = lambda drop: mle(X[:, keep(drop)], yc, 4)["deviance"]   # noqa: E731
    expect = {"x": dev({1, 3}) - dev({3}), "g": dev({2, 3}) - dev({3}), "x:g": dev({3}) - ref["deviance"]}
    for t, lr in expect.items():
        assert abs(tt.loc[t, "LR_chi2"] - lr) <= 1e-6, (t, tt.loc[t, "LR_chi2"], lr)
    assert [int(tt.loc[t, "df"]) for t in ("x", "g", "x:g")] == [3, 6, 6]
    for t, d in (("x", 3), ("g", 6), ("x:g", 6)):          # BETA3-AUD-06: Type II p, upper tail of the oracle LR
        assert abs(tt.loc[t, "p"] - st.chi2.sf(expect[t], d)) <= 1e-6, (t, tt.loc[t, "p"], st.chi2.sf(expect[t], d))
    co = table(res, COEF)
    assert list(dict.fromkeys(co["comparison_category"])) == ["a", "b", "c"]


# ============================================== 3. canonical PF024 fixture: unchanged tolerance, at the maximum

@pytest.mark.r
def test_b2_stat_d03_pf024_sx001_within_unchanged_tolerance_and_at_the_mle(r_session, tmp_path):
    from w103_util import pf_keys, pinned

    keys = pf_keys("PF019_031/expected.csv", "PF024", "multi.")
    d = pd.read_csv(pinned("PF019_031/SX001_Independent_Groups.csv"))
    d["age10"] = (d.Age - 50) / 10
    ds, _ = load(tmp_path, d, "sx001.csv", {"Stress": "continuous", "age10": "continuous", "Age": "continuous",
                                            "Score": "continuous", "Group": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="Group", predictors=["Stress", "age10"])
    co = table(res, COEF)
    i = 0
    for cat in ("Education", "Simulation"):              # PF024's coefficient order (test_b2_stat_multinom)
        for term in ("(Intercept)", "Stress", "age10"):
            i += 1
            val, atol, rtol = keys[f"multi.coef.{i}"]
            assert (atol, rtol) == (PF_ATOL, PF_RTOL)     # the archived tolerance itself, never relaxed
            obs = co[(co["comparison_category"] == cat) & (co["term"] == term)].iloc[0]["B"]
            assert abs(obs - val) <= atol + rtol * abs(val), (cat, term, obs, val)
    order = ["Control"] + sorted(set(d.Group) - {"Control"})
    ref, _, names, _ = _ref_for(d, "Group", order, [("Stress",), ("age10",)])
    assert _compare_coefs(res, ref, order, names) <= SE_UNITS
    # raw Age (mean ~50, SD ~10 next to Stress): beta.2 within PF024 tolerance but not at the maximum
    res2 = fit(r_session, ds, "multinom_reg", {}, dependent="Group", predictors=["Stress", "Age"])
    ref2, _, names2, _ = _ref_for(d, "Group", order, [("Stress",), ("Age",)])
    assert _compare_coefs(res2, ref2, order, names2) <= SE_UNITS


# ====================================================================== 4. non-convergence / separation / singular

@pytest.mark.r
def test_b2_stat_d03_not_at_the_maximum_is_flagged_never_converged(r_session, tmp_path, monkeypatch):
    """Control of the diagnostic itself: with the Newton stage disabled (maxit 0) the check runs on nnet's own stop of
    an ill-scaled fit (beta.2's estimate, 0.1-1 SE away): flagged with the stable identifier, converged = FALSE in the
    table, the typed record and the stored diagnostics; status warning. Nothing is presented as converged."""
    from statexplore.analysis import multinom_rule as MR
    from statexplore.core.typed_result import typed_record

    old = "st <- sx_mn_polish(m, formula, data)"
    assert MR.MULTINOM_R_HELPERS.count(old) == 1
    monkeypatch.setattr(MR, "MULTINOM_R_HELPERS", MR.MULTINOM_R_HELPERS.replace(old, old[:-1] + ", maxit = 0L)"))
    df = _scaled(1e4, True)
    ds, _ = load(tmp_path, df, "s.csv", {"u": "continuous", "w": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["u", "w"])
    assert res.status.value == "warning"
    msg = [m for m in res.messages if f"[{NOT_AT_MLE}]" in m]
    assert any(m.startswith("Check: The model did not converge to the maximum likelihood") and "Newton decrement" in m
               for m in msg), res.messages
    assert any(m.startswith("Check: Term test(s) ") for m in msg)      # reduced models of the term tests: same check
    assert bool(_fit_row(res)["converged"]) is False
    sup = res.values["supplement"]["multinom_fit"]
    assert sup["converged"] is False and sup["decrement"] > 1e-6 and sup["newton_iter"] == 0
    assert typed_record(res)["fit"]["converged"] is False


@pytest.mark.r
def test_b2_stat_d03_separation_and_singular_information(r_session, tmp_path):
    """Complete separation (no finite MLE): still shown with the 'possible separation' warning (CON-C42), never as an
    ordinary fit; an aliased predictor: still refused as a singular information matrix."""
    rng = np.random.default_rng(3)
    xs = np.r_[rng.normal(-5, .3, 10), rng.normal(0, .3, 10), rng.normal(5, .3, 10)]
    ds, _ = load(tmp_path, pd.DataFrame({"x": xs, "y": ["a"] * 10 + ["b"] * 10 + ["c"] * 10}), "sep.csv",
                 {"x": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["x"])
    assert res.status.value == "warning" and any("possible separation" in m for m in res.messages), res.messages
    x1 = rng.normal(size=90)
    ds2, _ = load(tmp_path, pd.DataFrame({"x1": x1, "x2": 2 * x1, "y": rng.choice(list("abc"), 90)}), "alias.csv",
                  {"x1": "continuous", "x2": "continuous", "y": "nominal"})
    res2 = fit(r_session, ds2, "multinom_reg", {}, dependent="y", predictors=["x1", "x2"])
    assert res2.status.value in ("invalid", "failed") and "information matrix is singular" in " ".join(res2.messages)


# ============================================================================================ 5. Model Comparison

@pytest.mark.r
def test_b2_stat_d03_model_comparison_fits_are_the_mle(r_session, tmp_path):
    from statexplore.analysis.comparison import compare
    from statexplore.analysis.models import ModelSpec

    df = _scaled(1e4, True)
    ds, _ = load(tmp_path, df, "s.csv", {"u": "continuous", "w": "continuous", "y": "nominal"})
    models = [ModelSpec("y", [("u",)], "multinomial", label="small"),
              ModelSpec("y", [("u",), ("w",)], "multinomial", label="large")]
    res, _ = compare(r_session, ds, models, common_sample=True)
    order = ["a", "b", "c"]
    r1, _, _, _ = _ref_for(df, "y", order, [("u",)])
    r2, _, _, _ = _ref_for(df, "y", order, [("u",), ("w",)])
    fitt = table(res, "Model fit").set_index("model")
    assert abs(fitt.loc["small", "logLik"] - r1["loglik"]) <= 1e-7
    assert abs(fitt.loc["large", "logLik"] - r2["loglik"]) <= 1e-7
    assert fitt["converged"].astype(bool).all()
    nest = table(res, "Nested model tests").iloc[0]
    assert abs(nest["statistic"] - 2 * (r2["loglik"] - r1["loglik"])) <= 1e-6
    assert not any(NOT_AT_MLE in m for m in res.messages)


# ========================================================================================= 6. Discovery (new rule)

def _search(ds, tmp, **kw):
    from statexplore.discovery.engine import create_run, execute
    from statexplore.discovery.space import SearchSettings

    base = dict(workers=1, max_models=None, max_minutes=None, strategy="main")
    base.update(kw)
    run = create_run(ds, SearchSettings(**base))
    execute(run, ds, workdir=tmp / f"w_{run.id}")
    return run


def _fixture_data():
    """The fixture's synthetic data, from the fixture's own generator (runpy: no bytecode left in the fixture folder)."""
    import runpy

    return runpy.run_path(str(FIX.parent / "make_fixture.py"), run_name="b3_d03_fixture")["data"]()


@pytest.mark.r
def test_b2_stat_d03_discovery_rows_tests_and_selection_are_the_mle(r_worker, tmp_path):
    """A new multinomial search (fit rules 5) on the ill-scaled fixture data: every row's logLik and every primary LR
    test equal the reference, the larger model never has a lower likelihood (beta.2: 'cost + rate + z' -254.659 below
    'cost + rate' -254.510), and the AIC-best row is the reference's."""
    from statexplore.core.importers import import_file
    from statexplore.discovery.engine import FIT_RULES

    df = _fixture_data()
    p = tmp_path / "mn_ill_scaled.csv"
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    ds.set_variable_field("y", "measure", "nominal")
    run = _search(ds, tmp_path, outcome="y", family="multinomial", candidates=["cost", "rate", "z"], reference=3.0)
    assert run.engine["fit_rules"] == FIT_RULES == 5
    assert [float(v) for v in ds.levels("y")] == [1.0, 2.0, 3.0]
    yc = df["y"].map({3.0: 0, 1.0: 1, 2.0: 2}).to_numpy()        # reference (3) first
    ll = {}
    for r in run.rows:
        assert r["status"] == "ok", (r["formula"], r.get("flags"))
        preds = [t.strip() for t in r["formula"].split("~")[1].split("+")]
        X, _, _ = design(df, [(v,) for v in preds])
        ref = mle(X, yc, 3)
        assert abs(r["loglik"] - ref["loglik"]) <= 1e-7, (r["formula"], r["loglik"], ref["loglik"])
        ll[tuple(sorted(preds))] = ref["loglik"]
        for t in r["tests"]:
            if t.get("statistic") is None or not math.isfinite(t["statistic"]):
                continue
            # the focal test drops the candidate's last-added term(s): LR = 2 (ll_full - ll_reduced) >= 0
            assert t["statistic"] >= 0
    full, base = ll[("cost", "rate", "z")], ll[("cost", "rate")]
    assert full >= base
    best = min(run.rows, key=lambda r: r["aic"])
    k = {tuple(sorted(t.strip() for t in r["formula"].split("~")[1].split("+"))): r for r in run.rows}
    ref_best = min(k, key=lambda t: -2 * ll[t] + 2 * 3 * (len(t) + 1))
    assert tuple(sorted(t.strip() for t in best["formula"].split("~")[1].split("+"))) == ref_best


# ====================================== 7. historical identity: a beta.2 (fit rules 4) multinomial search + record

def _open_fixture(tmp_path):
    import hashlib

    from statexplore.core.project import Project

    assert hashlib.sha256(FIX.read_bytes()).hexdigest() == FIX_SHA256
    p = tmp_path / "hist.sxp"
    shutil.copyfile(FIX, p)
    return Project.open(p)


def test_b2_stat_d03_fit_rules_are_family_scoped():
    from statexplore.discovery import engine as E
    from statexplore.discovery.rcode import FIT_RULES_R

    assert E.FIT_RULES == FIT_RULES_R == 5
    assert E.family_rules(4, "multinomial") == 4 and E.family_rules(5, "multinomial") == 5
    for fam in ("gaussian", "binomial", "ordinal", "poisson", "lmm", "gee", "nb2"):
        assert E.family_rules(4, fam) == E.family_rules(5, fam) == 4, fam
    assert E.family_rules(3, "gaussian") == 3 and E.family_rules(None, "gaussian") is None
    assert E.family_rules(True, "gaussian") is None and E.family_rules("5", "multinomial") is None
    eng = {"r_version": "x", "packages": {}, "fit_rules": 4}
    assert E._engine_id(eng, "gaussian") == E._engine_id({**eng, "fit_rules": 5}, "gaussian")
    assert E._engine_id(eng, "multinomial") != E._engine_id({**eng, "fit_rules": 5}, "multinomial")


def test_b2_stat_d03_historical_search_stays_history_and_is_not_reused(tmp_path):
    from statexplore.discovery import engine as E

    proj = _open_fixture(tmp_path)
    run = proj.searches[-1]
    assert run.family == "multinomial" and run.engine["fit_rules"] == 4 and len(run.rows) == 7
    before = json.dumps(run.rows, sort_keys=True, default=str)
    why = run.compatibility()
    assert "fit rules 4" in why and "multinomial fitting rule" in why
    new = E.create_run(proj.dataset, run.settings)
    assert E.cache_from(new, proj.searches) == {}            # no rule-1 multinomial row enters a new search
    from statexplore.export.audit import audit_record

    rec = audit_record(run, proj.dataset)
    assert rec["search"]["fit_rules_of_rows"] == 4 and rec["search"]["historical_old_rules"] is True
    assert json.dumps(run.rows, sort_keys=True, default=str) == before
    # a gaussian search recorded under rules 4 stays continuable (its statistics did not change)
    g = E.DiscoveryRun.__new__(E.DiscoveryRun)
    g.__dict__.update({**run.__dict__, "family": "gaussian", "engine": {**run.engine, "fit_rules": 4}})
    assert "fit rules" not in g.compatibility()


def _rscript(code_path: Path, cwd: Path):
    from statexplore.rbridge.locate import find_rscript

    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    if not lib.is_dir():      # a copy of these tests run against another source tree (red runs on beta.2)
        import statexplore

        lib = Path(statexplore.__file__).resolve().parents[2] / "r" / "library"
    env = dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")
    return subprocess.run([str(find_rscript()), "--vanilla", "-e", f"source('{code_path.name}')"], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900, env=env)


@pytest.mark.r
def test_b2_stat_d03_historical_candidate_script_replays_under_its_original_rule(r_worker, tmp_path):
    """The regenerated 'Complete reproducible script' of a beta.2 row reproduces the stored values (rule 1, the row's
    own rule) in a fresh R; the same script under the current rule does NOT reproduce the ill-scaled row (control:
    the rule is what changed, and it is versioned, not silently applied to history)."""
    from statexplore.analysis.session import RSession
    from statexplore.discovery.rcode import candidate_script
    from statexplore.discovery.space import enumerate_candidates, view

    proj = _open_fixture(tmp_path)
    run = proj.searches[-1]
    row = next(r for r in run.rows if r["formula"].replace(" ", "").endswith("~cost+rate"))
    cand = next(c for c in enumerate_candidates(run.settings) if c.index == row["idx"])
    v = view(proj.dataset, run.settings)
    s = RSession(r_worker, tmp_path / "rs")
    s.ensure_data(v)
    out = {}
    for label, fr in (("original", 4), ("current", None)):
        d = tmp_path / label
        d.mkdir()
        script = candidate_script(s.load_script, v, run.settings, run.family, cand, expected=row, fit_rules=fr)
        (d / "cand.R").write_text(script, encoding="utf-8")
        out[label] = (_rscript(d / "cand.R", d), script)
    r, script = out["original"]
    assert "sx_disc_mn_rule <- 1L" in script and "fit-rules-4" in script
    assert r.returncode == 0 and "Reproduced within tolerance" in r.stdout, r.stderr[-3000:]
    r, script = out["current"]
    assert "sx_disc_mn_rule <- 2L" in script
    assert r.returncode != 0 and "logLik differs from the app" in r.stderr, (r.stdout[-1500:], r.stderr[-1500:])


@pytest.mark.r
def test_b2_stat_d03_historical_validation_record_replays_with_its_own_script(tmp_path):
    """The beta.2 validation record of the fixture (fixed candidate cost + rate, holdout + bootstrap, rule 1 refits)
    is exported and replayed by its STORED script: every check passes; the record is not rewritten."""
    import copy

    from statexplore.discovery import validate as V

    proj = _open_fixture(tmp_path)
    run = proj.searches[-1]
    v = run.validation_runs[0]
    before = copy.deepcopy(run.validation_runs)
    files = V.export(v, str(tmp_path / "exp"), ds=proj.dataset, run=run, include_data=True)
    out = Path(files[-1]).parent
    rs = (out / "validation_reproduce.R").read_text(encoding="utf-8")
    assert "maxit = 1000, model = FALSE)," in rs and "sx_multinom" not in rs       # rule 1, as fitted
    from test_b2_val import _failed, _replay

    r, chk = _replay(out)
    assert r.returncode == 0 and _failed(chk).empty and len(chk) > 0, (_failed(chk).to_dict("records"), r.stderr[-2000:])
    assert run.validation_runs == before


@pytest.mark.r
def test_b2_stat_d03_new_validation_refits_use_rule_2(r_worker, tmp_path):
    """New AMD validation of a new multinomial search: every training / bootstrap refit uses rule 2 (the dispatched
    and committed scripts say so) and the fixed candidate's provenance records no rule change for a rules-5 search."""
    from statexplore.analysis.session import RSession
    from statexplore.core.importers import import_file
    from statexplore.discovery import validate as V

    df = _fixture_data()
    p = tmp_path / "mn_ill_scaled.csv"
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    ds.set_variable_field("y", "measure", "nominal")
    run = _search(ds, tmp_path, outcome="y", family="multinomial", candidates=["cost", "rate", "z"], reference=3.0)
    cand = next(int(r["idx"]) for r in run.rows if r["formula"].replace(" ", "").endswith("~cost+rate"))
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "bootstrap"], pipeline="fixed", candidate=cand,
                             rule="p", B=3, seed=3, holdout_fraction=0.25)
    runner = V.ValidationRunner(RSession(r_worker, tmp_path / "rs"), ds, run, cfg)
    v = runner.execute()
    assert v["status"] == "complete", v["problems"]
    setup = runner._setup()
    assert "sx_disc_mn_rule <- 2L" in setup and "sx_multinom <- function" in setup and runner.chunks
    assert "sx_disc_mn_rule <- 2L" in v["reproduce_script"]            # the stored reproduction refits by rule 2
    assert runner.provenance["refit_note"] == "" and runner.provenance["original_fit_rules"] == 5


# ================================================================== 8. generated R parses; educational example

@pytest.mark.r
def test_b2_stat_d03_generated_r_parses_and_educational_code_states_the_rule(tmp_path):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.comparison import build as cmp_build
    from statexplore.analysis.framework import Ctx, validate
    from statexplore.analysis.models import ModelSpec
    from statexplore.core.importers import import_file
    from statexplore.discovery.rcode import educational_script, setup_script
    from statexplore.discovery.space import SearchSettings, enumerate_candidates

    df = _fixture_data()
    p = tmp_path / "f.csv"
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    ds.set_variable_field("y", "measure", "nominal")
    spec = BY_KEY["multinom_reg"]
    vars_ = {"dependent": ["y"], "predictors": ["cost", "rate"]}
    ctx = Ctx(ds=ds, vars=vars_, opts=validate(spec, ds, vars_, {"interactions": "two_way"}), plot_paths=[])
    scripts = {"builder": spec.build(ctx),
               "comparison": cmp_build(ds, [ModelSpec("y", [("cost",)], "multinomial"),
                                            ModelSpec("y", [("cost",), ("rate",)], "multinomial")], True)}
    s = SearchSettings(outcome="y", family="multinomial", candidates=["cost", "rate", "z"], reference=3.0, strategy="main")
    scripts["setup_rule2"] = setup_script(ds, s, "multinomial")
    scripts["setup_rule1"] = setup_script(ds, s, "multinomial", fit_rules=4)
    assert "sx_disc_mn_rule <- 2L" in scripts["setup_rule2"] and "sx_disc_mn_rule <- 1L" in scripts["setup_rule1"]
    assert "sx_multinom(sx_form, data = sx_d, Hess = TRUE, model = TRUE)" in scripts["builder"]
    assert "car::Anova" not in scripts["builder"].replace("as defined by car::Anova", "")
    assert "sx_fits[[1]] <- sx_multinom(" in scripts["comparison"] and "sx_fits[[2]] <- sx_multinom(" in scripts["comparison"]
    for k, txt in scripts.items():
        (tmp_path / f"{k}.R").write_text(txt, encoding="utf-8")
    code = "for (f in c(" + ", ".join(f"'{k}.R'" for k in scripts) + ")) invisible(parse(file = f)); cat('parsed')"
    (tmp_path / "parse.R").write_text(code, encoding="utf-8")
    r = _rscript(tmp_path / "parse.R", tmp_path)
    assert r.returncode == 0 and "parsed" in r.stdout, r.stderr[-2000:]
    cand = next(c for c in enumerate_candidates(s) if c.index == 3)
    edu = educational_script(ds, s, "multinomial", cand)
    assert 'relevel(factor(d$y), ref = as.character(3.0))' in edu      # R: as.character(3.0) == "3"
    assert "maxit = 1000" in edu and "Newton-Raphson" in edu and "complete reproducible script" in edu
