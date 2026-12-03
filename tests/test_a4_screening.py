"""Alpha.4 C-04 / C-05: Statistical Screening and the multiplicity module.

- multiplicity vs R stats::p.adjust (every method, ties, NA excluded, explicit n) and, for log p far below the double
  range, vs an independent arbitrary-precision (decimal) evaluation of the textbook definitions;
- the method chooser decision table, including refusals;
- end-to-end screening on synthetic data against direct R calls (Pearson, Welch t, chi-square, logistic; 1e-10);
- per-test vs common sample n; log-p underflow carried exactly;
- GUI smoke: the page builds offscreen, runs, and hands an explicit candidate list to Discovery.
"""
from __future__ import annotations

import math
import os
from decimal import Decimal, getcontext

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import multiplicity as M  # noqa: E402
from statexplore.analysis import screening as S  # noqa: E402
from statexplore.core import registry as reg  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402

TOL = 1e-10


def _load(tmp_path, df, name="d.csv", **measures):
    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for k, v in measures.items():
        ds.set_variable_field(k, "measure", v)
    return ds


# ================================================================ multiplicity: pure Python

def test_methods_and_default():
    assert set(M.METHODS) == {"BH", "BY", "holm", "bonferroni", "none"} and M.DEFAULT_METHOD == "BH"
    with pytest.raises(M.MultiplicityError):
        M.adjust([0.1], "fdr")
    with pytest.raises(M.MultiplicityError):
        M.adjust([0.1, 0.2], "BH", m=1)          # denominator below the number of valid p-values
    with pytest.raises(M.MultiplicityError):
        M.adjust_log([0.5], "BH")                # log p > 0


def test_missing_p_is_excluded_not_set_to_one():
    p = [0.01, np.nan, 0.04, 0.03]
    adj = M.adjust(p, "bonferroni")
    assert math.isnan(adj[1]) and adj[0] == pytest.approx(0.03)        # m = 3 valid, not 4
    assert M.adjust(p, "bonferroni", m=4)[0] == pytest.approx(0.04)    # explicit planned denominator


def test_log_and_p_scale_agree_and_are_monotone():
    rng = np.random.default_rng(5)
    p = np.r_[rng.uniform(0, 0.2, 30), [0.01, 0.01, 0.01, 1.0]]
    for meth in M.METHODS:
        a = M.adjust(p, meth)
        la = M.adjust_log(np.log(p), meth)
        assert np.allclose(np.exp(la), a, rtol=1e-12, atol=0)
        o = np.argsort(p, kind="stable")
        assert np.all(np.diff(a[o]) >= -1e-15)                       # monotone in raw p
        ties = np.flatnonzero(p == 0.01)
        assert len(set(a[ties])) == 1                                # exact ties stay tied


def test_tie_order_by_key_does_not_change_values():
    p = [0.02, 0.02, 0.5, 0.001]
    for meth in M.METHODS:
        a = M.adjust(p, meth, keys=["k2", "k1", "k3", "k0"])
        b = M.adjust(p, meth, keys=["k1", "k2", "k3", "k0"])
        assert np.array_equal(a, b)


def _decimal_reference(log_p: list[float], method: str, m: int | None = None) -> list[float]:
    """Independent: exponentiate in arbitrary precision and apply the p-scale definitions literally (O(m^2) loops),
    then take the log. Works for log p = -2000 where every double p is 0."""
    getcontext().prec = 60
    getcontext().Emin = -999999
    ok = [i for i, x in enumerate(log_p) if not math.isnan(x)]
    mm = m or len(ok)
    ps = {i: Decimal(log_p[i]).exp() for i in ok}
    srt = sorted(ok, key=lambda i: ps[i])
    rank = {i: r + 1 for r, i in enumerate(srt)}
    q = sum(Decimal(1) / Decimal(h) for h in range(1, mm + 1))
    out = [float("nan")] * len(log_p)
    for i in ok:
        if method == "none":
            v = ps[i]
        elif method == "bonferroni":
            v = min(Decimal(1), mm * ps[i])
        elif method == "holm":
            v = min(Decimal(1), max((mm - rank[j] + 1) * ps[j] for j in ok if rank[j] <= rank[i]))
        else:
            f = q if method == "BY" else Decimal(1)
            v = min(Decimal(1), min(f * mm * ps[j] / rank[j] for j in ok if rank[j] >= rank[i]))
        out[i] = float(v.ln())
    return out


@pytest.mark.parametrize("method", list(M.METHODS))
def test_extreme_log_values_match_independent_reference(method):
    lp = [-2000.0, -1500.0, -2000.0, -800.5, float("nan"), -3.0, -0.01, -1200.25]
    got = M.adjust_log(lp, method)
    ref = _decimal_reference(lp, method)
    for g, r in zip(got, ref):
        if math.isnan(r):
            assert math.isnan(g)
        else:
            assert g == pytest.approx(r, abs=1e-9)
    assert np.all(np.isfinite(got[~np.isnan(got)]))
    got_m = M.adjust_log(lp, method, m=10)
    ref_m = _decimal_reference(lp, method, m=10)
    assert np.allclose(np.nan_to_num(got_m, nan=1.0), np.nan_to_num(ref_m, nan=1.0), atol=1e-9, rtol=0)


# ================================================================ multiplicity vs R p.adjust

@pytest.mark.r
def test_matches_r_p_adjust(r_worker):
    rng = np.random.default_rng(11)
    cases = [
        list(rng.uniform(0, 1, 25)),
        [0.01, 0.01, 0.02, 0.02, 0.02, 0.5, 0.5, 1.0, 1e-12, 3e-300],          # ties, extremes
        [0.04, float("nan"), 0.001, 0.2, float("nan"), 0.03],                   # NA excluded
    ]
    for p in cases:
        rp = "c(" + ", ".join("NA" if math.isnan(x) else repr(float(x)) for x in p) + ")"
        for meth in M.METHODS:
            for n in (None, len(p) + 3):
                call = f"stats::p.adjust({rp}, method = '{meth}'" + (f", n = {n})" if n else ")")
                r = r_worker.run(f"sx_result <- list(v = I({call}))").result["v"]
                r = [float("nan") if v is None else v for v in r]
                got = M.adjust(p, meth, m=n)
                for g, e in zip(got, r):
                    if math.isnan(e):
                        assert math.isnan(g)
                    else:
                        assert g == pytest.approx(e, rel=1e-12, abs=0)
                lg = M.adjust_log([math.log(x) if not math.isnan(x) else x for x in p], meth, m=n)
                for g, e in zip(lg, r):
                    if not math.isnan(e):
                        assert math.exp(g) == pytest.approx(e, rel=1e-12, abs=0)


# ================================================================ chooser decision table

@pytest.fixture
def mixed_data(tmp_path):
    rng = np.random.default_rng(3)
    n = 120
    df = pd.DataFrame({
        "y": rng.normal(size=n), "x": rng.normal(size=n), "g2": rng.choice(["a", "b"], n),
        "g3": rng.choice(["p", "q", "r"], n), "bin": rng.choice(["no", "yes"], n),
        "cat3": rng.choice(["lo", "mid", "hi"], n), "const": np.ones(n),
        "when": pd.date_range("2020-01-01", periods=n).strftime("%Y-%m-%d"),
        "many": [f"c{i % 30}" for i in range(n)], "pid": np.arange(n)})
    ds = _load(tmp_path, df, g2="nominal", g3="nominal", bin="nominal", cat3="nominal", many="nominal")
    ds.set_variable_field("pid", "role", "id")
    return ds


DECISIONS = [  # outcome, predictor, pair type, suggested method, offered
    ("y", "x", "cont_cont", "pearson", ("pearson", "spearman", "kendall")),
    ("y", "g2", "cont_bin", "welch", ("welch", "student", "mann_whitney")),
    ("y", "g3", "cont_cat", "anova_welch", ("anova_welch", "anova", "kruskal")),
    ("bin", "x", "bin_cont", "logistic", ("logistic", "welch", "mann_whitney")),
    ("bin", "g3", "bin_cat", "chisq", ("chisq", "fisher", "logistic")),
    ("bin", "g2", "bin_cat", "chisq", ("chisq", "fisher", "logistic")),
    ("cat3", "x", "cat_cont", "anova_welch", ("anova_welch", "anova", "kruskal")),
    ("cat3", "g3", "cat_cat", "chisq", ("chisq", "fisher")),
]


@pytest.mark.parametrize("outcome,pred,pt,method,offered", DECISIONS)
def test_decision_table(mixed_data, outcome, pred, pt, method, offered):
    t, = S.plan(mixed_data, S.ScreeningSpec(outcome, [pred], event="yes" if outcome == "bin" else None))
    assert (t.pair_type, t.method, t.allowed, t.refusal) == (pt, method, offered, "")
    assert all(reg.allows(S.METHOD_KEYS[m], "screening") for m in offered)
    assert t.estimand and t.key == f"screen:{outcome}~{pred}:{method}"


def test_registry_screening_operation_is_exactly_the_screening_methods():
    on = {k for k, c in reg.registry().items() if c.operations["screening"]}
    assert on == set(S.METHOD_KEYS.values()) == set(reg.SCREENING_KEYS)


def test_refusals(mixed_data):
    ds = mixed_data
    from statexplore.core.variables import Storage
    ds.var("when").storage = Storage.DATETIME          # (CSV import keeps ISO text as text: set the storage directly)
    tests = S.plan(ds, S.ScreeningSpec("y", ["const", "when", "many", "pid", "x"]))
    ref = {t.predictor: t.refusal for t in tests}
    assert "constant" in ref["const"] and "date/time" in ref["when"] and "too many" in ref["many"]
    assert "identifier" in ref["pid"] and ref["x"] == ""
    # binary outcome: logistic / directional comparisons need an explicit event
    t, = S.plan(ds, S.ScreeningSpec("bin", ["x"]))
    assert "event" in t.refusal
    t, = S.plan(ds, S.ScreeningSpec("bin", ["g2"]))          # chi-square needs no event
    assert t.refusal == "" and t.method == "chisq"
    with pytest.raises(S.ScreeningError, match="paired"):
        S.plan(ds, S.ScreeningSpec("y", ["x"], design="paired"))
    with pytest.raises(S.ScreeningError, match="compatible"):
        S.plan(ds, S.ScreeningSpec("y", ["x"], methods={"cont_cont": "welch"}))
    with pytest.raises(S.ScreeningError):
        S.plan(ds, S.ScreeningSpec("y", ["x", "x"]))


def test_repeated_rows_refused(tmp_path):
    df = pd.DataFrame({"pid": [1, 1, 2, 2, 3, 3], "y": [1.0, 2, 3, 4, 5, 7], "x": [0.5, 1, 2, 2, 3, 4]})
    ds = _load(tmp_path, df)
    ds.set_variable_field("pid", "role", "id")
    with pytest.raises(S.ScreeningError, match="repeat participants"):
        S.plan(ds, S.ScreeningSpec("y", ["x"]))


def test_reference_and_direction(mixed_data):
    t, = S.plan(mixed_data, S.ScreeningSpec("y", ["g2"], references={"g2": "b"}, alternative="greater"))
    assert (t.reference, t.comparison, t.alternative) == ("b", "a", "greater")
    assert "minus mean" in t.estimand
    t, = S.plan(mixed_data, S.ScreeningSpec("y", ["g3"], alternative="greater"))
    assert t.alternative == "two.sided"                         # omnibus tests stay two-sided


# ================================================================ end-to-end in R

@pytest.fixture
def synth(tmp_path):
    rng = np.random.default_rng(2026)
    n = 150
    x = rng.normal(size=n)
    g = rng.choice(["ctl", "trt"], n)
    c3 = rng.choice(["a", "b", "c"], n)
    y = 0.4 * x + 0.5 * (g == "trt") + rng.normal(size=n)
    ev = rng.uniform(size=n) < 1 / (1 + np.exp(-(0.8 * x - 0.2)))
    df = pd.DataFrame({"y": y, "x": x, "g": g, "c3": c3, "ev": np.where(ev, "yes", "no"),
                       "z": rng.normal(size=n)})
    df.loc[[1, 5, 9], "x"] = np.nan
    df.loc[[2, 5, 40, 41], "z"] = np.nan
    df.loc[[7], "y"] = np.nan
    return _load(tmp_path, df, g="nominal", c3="nominal", ev="nominal"), df


def _hyp(res, pred):
    return next(h for h in res.values["screening"]["hypotheses"] if h["predictor"] == pred)


@pytest.mark.r
def test_end_to_end_matches_direct_r(synth, r_session):
    ds, df = synth
    res, _ = S.run(r_session, ds, S.ScreeningSpec("y", ["x", "g", "c3", "z"], references={"g": "ctl"}))
    assert res.kind == "screening" and res.values["screening"]["counts"] == {
        "planned": 4, "evaluated": 4, "valid": 4, "failed": 0, "refused": 0}
    a = lambda n: ds.var(n).alias  # noqa: E731
    ref = r_session.worker.run(
        f"ct <- cor.test(dat${a('x')}, dat${a('y')}); y <- dat${a('y')}; g <- dat${a('g')}\n"
        f"tt <- t.test(y[g == 'trt'], y[g == 'ctl'])\n"
        f"sx_result <- list(r = unname(ct$estimate), rp = ct$p.value, rlo = ct$conf.int[1], rhi = ct$conf.int[2],\n"
        f"  rt = unname(ct$statistic), t = unname(tt$statistic), df = unname(tt$parameter), tp = tt$p.value,\n"
        f"  d = unname(tt$estimate[1] - tt$estimate[2]), tlo = tt$conf.int[1], thi = tt$conf.int[2],\n"
        f"  lr = stats::pt(-abs(unname(ct$statistic)), ct$parameter, log.p = TRUE) + log(2))").result
    h = _hyp(res, "x")
    assert h["method"] == "pearson" and h["n"] == df[["x", "y"]].dropna().shape[0]
    for k, v in (("effect", ref["r"]), ("p", ref["rp"]), ("ci_low", ref["rlo"]), ("ci_high", ref["rhi"]),
                 ("statistic", ref["rt"]), ("log_p", ref["lr"])):
        assert h[k] == pytest.approx(v, rel=TOL), k
    h = _hyp(res, "g")
    assert h["method"] == "welch" and h["effect_name"] == "mean difference"
    for k, v in (("statistic", ref["t"]), ("df1", ref["df"]), ("p", ref["tp"]), ("effect", ref["d"]),
                 ("ci_low", ref["tlo"]), ("ci_high", ref["thi"])):
        assert h[k] == pytest.approx(v, rel=TOL), k
    # adjustment: BH over the 4 valid tests equals R p.adjust
    ps = [_hyp(res, n)["p"] for n in ("x", "g", "c3", "z")]
    adj = r_session.worker.run(f"sx_result <- list(v = I(p.adjust(c({', '.join(map(repr, ps))}), 'BH')))").result["v"]
    for n, e in zip(("x", "g", "c3", "z"), adj):
        assert _hyp(res, n)["p_adj"] == pytest.approx(e, rel=1e-12)
    fam = res.values["screening"]["family"]
    assert fam["m"] == 4 and fam["adjustment"] == "BH" and len(fam["members"]) == 4
    assert any(t.name == "Family and multiplicity" for t in res.tables)
    assert "sx_sc_one" in res.script and res.values["analysis_provenance"]
    import json

    from statexplore.core.schema import AnalysisResult
    back = AnalysisResult.from_dict(json.loads(json.dumps(res.to_dict())))       # persists in a project as-is
    assert back.values["screening"] == json.loads(json.dumps(res.values["screening"]))


@pytest.mark.r
def test_binary_outcome_chisq_and_logistic_match_r(synth, r_session):
    ds, df = synth
    res, _ = S.run(r_session, ds, S.ScreeningSpec("ev", ["c3", "x", "g"], event="yes", references={"g": "ctl"},
                                                  methods={"bin_cat": "chisq"}))
    a = lambda n: ds.var(n).alias  # noqa: E731
    ref = r_session.worker.run(
        f"ev <- as.integer(dat${a('ev')} == 'yes'); x <- dat${a('x')}\n"
        f"ch <- suppressWarnings(chisq.test(table(dat${a('c3')}, dat${a('ev')}), correct = FALSE))\n"
        f"f <- glm(ev ~ x, family = binomial()); co <- summary(f)$coefficients\n"
        f"sx_result <- list(x2 = unname(ch$statistic), x2df = unname(ch$parameter), x2p = ch$p.value,\n"
        f"  b = co[2, 1], se = co[2, 2], z = co[2, 3], zp = co[2, 4], n = nobs(f))").result
    h = _hyp(res, "c3")
    assert h["method"] == "chisq"
    for k, v in (("statistic", ref["x2"]), ("df1", ref["x2df"]), ("p", ref["x2p"])):
        assert h[k] == pytest.approx(v, rel=TOL), k
    h = _hyp(res, "x")
    assert h["method"] == "logistic" and h["n"] == ref["n"]
    z = 1.959963984540054
    for k, v in (("effect", math.exp(ref["b"])), ("statistic", ref["z"]), ("p", ref["zp"]),
                 ("ci_low", math.exp(ref["b"] - z * ref["se"])), ("ci_high", math.exp(ref["b"] + z * ref["se"]))):
        assert h[k] == pytest.approx(v, rel=1e-9 if k.startswith("ci") else TOL), k


@pytest.mark.r
def test_common_vs_per_test_sample(synth, r_session):
    ds, df = synth
    spec = S.ScreeningSpec("y", ["x", "z"])
    per, _ = S.run(r_session, ds, spec)
    com, _ = S.run(r_session, ds, S.ScreeningSpec("y", ["x", "z"], sample_policy="common"))
    assert _hyp(per, "x")["n"] == df[["y", "x"]].dropna().shape[0]
    assert _hyp(per, "z")["n"] == df[["y", "z"]].dropna().shape[0]
    n_common = df[["y", "x", "z"]].dropna().shape[0]
    assert _hyp(com, "x")["n"] == _hyp(com, "z")["n"] == n_common == com.n_used
    assert _hyp(com, "x")["n_missing"] == len(df) - n_common
    assert com.values["screening"]["sample"]["n_common"] == n_common


@pytest.mark.r
def test_failures_are_disclosed_and_excluded(tmp_path, r_session):
    df = pd.DataFrame({"y": [1.0, 2, 3, 4, 5, 6, 7, 8], "x": [1.0, 2, 1, 3, 4, 3, 5, 6],
                       "g": ["a", "a", "a", "a", "a", "a", "a", "b"], "k": [5.0] * 8})
    ds = _load(tmp_path, df, g="nominal")
    res, _ = S.run(r_session, ds, S.ScreeningSpec("y", ["x", "g", "k"]))
    rec = res.values["screening"]
    assert rec["counts"] == {"planned": 3, "evaluated": 2, "valid": 1, "failed": 1, "refused": 1}
    assert _hyp(res, "g")["status"] == "failed" and "at least 2" in _hyp(res, "g")["failure"]
    assert _hyp(res, "g")["p_adj"] is None and _hyp(res, "k")["status"] == "refused"
    assert rec["family"]["m"] == 1 and {e["predictor"] for e in rec["exclusions"]} == {"g", "k"}
    planned, _ = S.run(r_session, ds, S.ScreeningSpec("y", ["x", "g", "k"], denominator="planned",
                                                      adjust="bonferroni"))
    h = _hyp(planned, "x")
    assert planned.values["screening"]["family"]["m"] == 3 and h["p_adj"] == pytest.approx(min(1, 3 * h["p"]))


@pytest.mark.r
def test_underflowing_p_is_kept_in_log_space(tmp_path, r_session):
    rng = np.random.default_rng(9)
    n = 3000
    x = rng.normal(size=n)
    df = pd.DataFrame({"y": x + 0.05 * rng.normal(size=n), "x": x, "w": rng.normal(size=n)})
    ds = _load(tmp_path, df)
    res, _ = S.run(r_session, ds, S.ScreeningSpec("y", ["x", "w"], adjust="holm"))
    h = _hyp(res, "x")
    assert h["p"] == 0.0 and h["log10_p"] < -300 and math.isfinite(h["log_p"])
    ref = r_session.worker.run(
        f"ct <- cor.test(dat${ds.var('x').alias}, dat${ds.var('y').alias})\n"
        "sx_result <- list(l = log(2) + pt(-abs(unname(ct$statistic)), ct$parameter, log.p = TRUE))").result["l"]
    assert h["log_p"] == pytest.approx(ref, rel=TOL)
    assert h["log_p_adj"] == pytest.approx(ref + math.log(2), rel=TOL)          # Holm, smallest of m = 2
    from statexplore.gui.pages.screening import p_display
    assert p_display(h["p"], h["log10_p"]).startswith("< 1e-300 (log10 p = -")


# ================================================================ GUI

@pytest.mark.r
def test_gui_page_runs_and_transfers(qtbot, synth, r_session):
    from PySide6.QtCore import Qt

    from statexplore.core.project import Project
    from statexplore.gui.pages.discovery import DiscoveryPage
    from statexplore.gui.pages.screening import COLUMNS, SORT_ROLE, ScreeningPage
    from statexplore.gui.state import AppState

    ds, _ = synth
    st = AppState()
    st.run_r = lambda fn, done, err: done(fn(r_session))
    page = ScreeningPage(st)
    disc = DiscoveryPage(st)
    qtbot.addWidget(page)
    qtbot.addWidget(disc)
    st.set_project(Project(ds))
    assert "Exploratory screening" in page.caution.text() and "About screening" in page.about.text()
    page.outcome.setCurrentIndex(page.outcome.findData("y"))
    page.pred_sel.set_selected(["x", "g", "z"])
    assert page.adjust.currentData() == "BH" and page.sample.currentData() == "per_test"
    assert not page.run_btn.isEnabled()
    assert page._preview() and page.plan_table.rowCount() == 3
    page.confirm.setChecked(True)
    assert page.run_btn.isEnabled()
    page._run()
    assert page.current is not None and page.model.rowCount() == 3
    assert st.project.results[-1].kind == "screening"                     # stored in the project
    assert page.checked_predictors() == []                                # nothing pre-selected
    # sorting by p uses the numeric log p, never the text
    pcol = COLUMNS.index("p")
    page.table.sortByColumn(pcol, Qt.AscendingOrder)
    vals = [page.proxy.data(page.proxy.index(i, pcol), SORT_ROLE) for i in range(page.proxy.rowCount())]
    assert vals == sorted(vals)
    got = []
    st.send_to_discovery.connect(got.append)
    page.set_checked(["g", "x"])
    page._send()
    assert got and got[0]["candidates"] == ["x", "g"] and got[0]["outcome"] == "y"
    assert got[0]["provenance"]["family_id"].startswith("fam-") and "not a fitted model" in got[0]["provenance"]["note"]
    assert disc.outcome.currentData() == "y" and set(disc.cand_sel.selected()) == {"x", "g"}
    assert disc.screening_provenance["screening_result_id"] == page.current.id
    # a change of the plan withdraws the confirmation
    page.pred_sel.set_selected(["x"])
    assert not page.confirm.isChecked() and not page.run_btn.isEnabled()
