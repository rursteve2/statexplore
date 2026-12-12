"""W0 (v1.4.0 Rev4) corrective regressions found by the Application Testing Adapter contracts.

W0-D02: the GEE coefficient table copied geepack's summary column `Pr(>|W|)`, which geepack computes as
`1 - pchisq(W, 1)`: below ~1e-16 the subtraction cancels to an exact 0 (ATA-008 'Time': p shown 0, true 3.29e-92;
the term-test table, computed with lower.tail = FALSE, already showed 3.29e-92).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from statexplore.analysis import mixed as MX
from statexplore.core.importers import import_file


def _gee_data(seed=7, n=150, k=5):
    rng = np.random.default_rng(seed)
    idx = np.repeat(np.arange(1, n + 1), k)
    t = np.tile(np.arange(k, dtype=float), n)
    x = rng.normal(size=n * k)
    y = 2.0 + 1.5 * t + 0.02 * x + rng.normal(0, 0.8, n)[idx - 1] + rng.normal(0, 1.0, n * k)
    return pd.DataFrame({"id": idx.astype(float), "t": t, "x": x, "y": y})


@pytest.mark.r
@pytest.mark.parametrize("family", ["gaussian", "binomial"])
def test_w0_d02_gee_coefficient_p_is_upper_tail_not_one_minus(tmp_path, r_session, family):
    df = _gee_data()
    if family == "binomial":
        df["y"] = (df["y"] > df["y"].median()).astype(float)
    p = tmp_path / "gee.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    ds.set_variable_field("id", "role", "id")
    for v in ("t", "x"):
        ds.set_variable_field(v, "measure", "continuous")
    if family == "binomial":
        ds.set_variable_field("y", "measure", "binary")
    else:
        ds.set_variable_field("y", "measure", "continuous")
    kw = dict(event=1.0) if family == "binomial" else {}
    res, _ = MX.run(r_session, ds, MX.MixedSpec(outcome="y", id="id", time="t", predictors=["x"], interactions="none",
                                                 terms=[["t"], ["x"]], time_type="continuous", random="none",
                                                 residual="independent", family=family, estimator="gee",
                                                 gee_corstr="independence", **kw))
    assert res.status.value in ("ok", "warning"), res.messages
    t = next(t for t in res.tables if t.name.startswith("Coefficients"))
    rows = {r[t.columns.index("term")]: dict(zip(t.columns, r)) for r in t.rows}
    for term, row in rows.items():
        w = row["Wald_chi2"]
        exact = stats.chi2.sf(w, 1)                      # upper tail, no cancellation
        assert row["p"] == pytest.approx(exact, rel=1e-9, abs=0), (term, row["p"], exact)
    # the case that exposed the defect: an upper tail far below 1e-16 that is still a normal double
    small = [r for r in rows.values() if 0 < stats.chi2.sf(r["Wald_chi2"], 1) < 1e-20]
    assert small, "fixture must contain a coefficient with p < 1e-20"
    assert all(r["p"] > 0 for r in small)


# W0-D03: the result view (screen / PDF) and the Word export treated every column ending in "_p" as a p-value, so the
# log10 tail columns (log10_p, log_p: negative numbers) were rendered by fmt_p as "< 1e-300" — e.g. ATA-006 'Time'
# log10 p = -104.39 (p = 4.03e-105) and 'Stress' -19.07 were displayed as "< 1e-300".
def test_w0_d03_log_tail_columns_are_not_p_values():
    from statexplore.core.schema import Table
    from statexplore.gui.result_view import fmt_cell, is_p_column, table_html

    for name in ("log10_p", "log_p", "log_p_adj", "LOG10_P"):
        assert not is_p_column(name), name
    for name in ("p", "p.value", "Pr(>F)", "p_adj", "shapiro_p", "mauchly_p"):
        assert is_p_column(name), name
    t = Table(name="Fixed-effect term tests", columns=["term", "F", "p", "log10_p"],
              rows=[["Time", 587.124, 4.025575968631894e-105, -104.3951719731587],
                    ["Stress", 86.055, 8.407877949404475e-20, -19.075313601247757]])
    html = table_html(t)
    assert "-104.395" in html and "-19.075" in html
    assert "4.03e-105" in html and "8.41e-20" in html
    assert "1e-300" not in html
    assert fmt_cell(-19.075313601247757, is_p_column("log10_p")) == "-19.075"


# W0-D04: fmt_cell returned fmt_p's "< 1e-300" unescaped into the result HTML; Qt's HTML parser swallowed it as a tag,
# so an underflowed p-value was displayed as an EMPTY cell (ATA-006 intercept, log10 p = -599.6). Read back from the
# rendered document, as the user sees it.
def test_w0_d04_underflowed_p_is_displayed_not_blank(qtbot):
    from PySide6.QtGui import QTextCursor, QTextDocument

    from statexplore.core.schema import Table

    def displayed_tables(doc):        # own reader (independent of the QA seam module): cell text as rendered
        out, seen, block = [], set(), doc.begin()
        while block.isValid():
            tab = QTextCursor(block).currentTable()
            if tab is not None and tab.firstPosition() not in seen:
                seen.add(tab.firstPosition())
                rows = []
                for r in range(tab.rows()):
                    row = []
                    for c in range(tab.columns()):
                        cell = tab.cellAt(r, c); cur = cell.firstCursorPosition()
                        cur.setPosition(cell.lastCursorPosition().position(), QTextCursor.KeepAnchor)
                        row.append(cur.selectedText().strip())
                    rows.append(row)
                out.append({"rows": rows})
            block = block.next()
        return out
    from statexplore.gui.result_view import table_html

    t = Table(name="Fixed effects", columns=["term", "estimate", "p"],
              rows=[["(Intercept)", 20.078, 0.0], ["Time", 0.978, 4.025575968631093e-105]])
    doc = QTextDocument()
    doc.setHtml(table_html(t))
    rows = displayed_tables(doc)[0]["rows"]
    assert rows[0] == ["term", "estimate", "p"]
    assert rows[1] == ["(Intercept)", "20.078", "< 1e-300"]
    assert rows[2] == ["Time", "0.9780", "4.03e-105"]   # A11 (v1.5): 4 significant digits


# W0-D05: a GEE specification could carry a random-effects / residual structure that GEE does not have: the Mixed page
# read its DISABLED random / residual widgets (mixed-model defaults: random intercept) into a GEE spec, and AMD GEE
# candidates were built on MixedSpec's default random = "intercept". geepack ignored them, but the result recorded
# model_spec random = "ri" / residual = "ar1" and claimed "fitted model = requested specification".
def _gee_ds(tmp_path):
    df = _gee_data()
    p = tmp_path / "gee.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    ds.set_variable_field("id", "role", "id")
    for v in ("t", "x", "y"):
        ds.set_variable_field(v, "measure", "continuous")
    return ds


@pytest.mark.parametrize("extra", [dict(random="intercept"), dict(random="slope"), dict(residual="ar1"),
                                   dict(random="intercept", residual="car1")])
def test_w0_d05_gee_with_random_or_residual_structure_is_refused(tmp_path, extra):
    ds = _gee_ds(tmp_path)
    kw = dict(outcome="y", id="id", time="t", predictors=["x"], interactions="none", terms=[["t"], ["x"]],
              time_type="continuous", random="none", residual="independent", estimator="gee", gee_corstr="independence")
    kw.update(extra)
    with pytest.raises(MX.MixedInputError, match="GEE has no random effects"):
        MX.validate(ds, MX.MixedSpec(**kw))
    kw.update(random="none", residual="independent")
    MX.validate(ds, MX.MixedSpec(**kw))                       # the GEE itself stays valid


def test_w0_d05_amd_gee_structures_have_no_random_part():
    for key, extra in MX.STRUCTURE_SPECS.items():
        if extra and extra.get("estimator") == "gee":
            s = MX.MixedSpec(outcome="y", id="id", **extra)
            assert (s.random, s.residual) == ("none", "independent"), key


def test_w0_d05_mixed_page_gee_spec_ignores_disabled_widgets(qtbot, tmp_path, monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QSettings

    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    w = MainWindow(AppState())
    try:
        w.state.set_project(Project(_gee_ds(tmp_path)))
        page = w.pages["Mixed & Longitudinal Models"]
        page.random.setCurrentIndex(page.random.findData("intercept"))
        page.residual.setCurrentIndex(page.residual.findData("ar1"))
        page.estimator.setCurrentIndex(page.estimator.findData("gee"))
        assert not page.random.isEnabled() and not page.residual.isEnabled()
        s = page._spec()
        assert (s.estimator, s.random, s.residual) == ("gee", "none", "independent")
    finally:
        w.state.dirty = False
        w.close()


# W0-D06 (FABLE-W0-D02R-01/02): the GEE time-form specification comparison called geepack's anova(), which (a)
# re-evaluates the stored call and could never find `waves = sx_tidx` (so the comparison was always "withheld") and (b)
# computes p as 1 - pchisq(). The robust Wald test of the quadratic term is computed directly from the larger fit.
@pytest.mark.r
@pytest.mark.parametrize("terms", [[["t"]], None])      # explicit terms and the GUI preset (poly(time, 2, raw = TRUE))
def test_w0_d06_gee_time_form_wald_is_computed_upper_tail(tmp_path, r_session, terms):
    rng = np.random.default_rng(11)
    n, k = 120, 5
    idx = np.repeat(np.arange(1, n + 1), k)
    t = np.tile(np.arange(k, dtype=float), n)
    y = 1.0 + 0.8 * t + 0.25 * t ** 2 + rng.normal(0, 0.7, n)[idx - 1] + rng.normal(0, 1.0, n * k)
    df = pd.DataFrame({"id": idx.astype(float), "t": t, "y": y})
    p = tmp_path / "q.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    ds.set_variable_field("id", "role", "id")
    for v in ("t", "y"):
        ds.set_variable_field(v, "measure", "continuous")
    base = MX.MixedSpec(outcome="y", id="id", time="t", predictors=[], interactions="none", terms=terms,
                        time_type="continuous", random="none", residual="independent", estimator="gee",
                        gee_corstr="independence")
    res, _ = MX.compare_specs(r_session, ds, base, "time")
    tab = next(t for t in res.tables if t.name.startswith("Nested") or "test" in t.name.lower())
    rows = [dict(zip(tab.columns, r)) for r in tab.rows]
    wald = [r for r in rows if r.get("status") == "tested"]
    assert wald, rows
    # independent: OLS (= GEE independence) of y on 1, t, t^2 and the participant sandwich
    X = np.column_stack([np.ones(n * k), t, t ** 2])
    b = np.linalg.solve(X.T @ X, X.T @ y)
    e = y - X @ b
    U = np.array([X[idx == i].T @ e[idx == i] for i in range(1, n + 1)])
    inv = np.linalg.inv(X.T @ X)
    V = inv @ (U.T @ U) @ inv
    W = b[2] ** 2 / V[2, 2]
    assert wald[0]["LR"] == pytest.approx(W, rel=1e-8)
    assert wald[0]["df"] == 1
    assert wald[0]["p"] == pytest.approx(stats.chi2.sf(W, 1), rel=1e-8) and wald[0]["p"] > 0


# W0-D05 follow-up (FABLE-W0-05-04): a project saved before the fix keeps GEE specs with random = "intercept" (from the
# disabled widgets). Reopened, they must not show a spurious "settings differ" and must refit (normalized), not be refused.
def test_w0_d05_legacy_gee_spec_compares_and_refits_normalized(tmp_path):
    ds = _gee_ds(tmp_path)
    legacy = MX.MixedSpec(outcome="y", id="id", time="t", predictors=["x"], interactions="none", terms=[["t"], ["x"]],
                          time_type="continuous", random="intercept", residual="ar1", estimator="gee", gee_corstr="independence")
    form = MX.MixedSpec(**{**legacy.to_dict(), "random": "none", "residual": "independent"})
    assert MX.spec_diff(legacy.to_dict(), form) == []
    with pytest.raises(MX.MixedInputError):
        MX.validate(ds, legacy)                                   # new incoherent requests stay refused
    MX.validate(ds, MX.normalize_gee(legacy))                     # the stored spec refits as it was fitted
    assert MX.normalize_gee(form) is form


# ---- W0-Q01 (owner decision 2026-11-30): paired Cohen's d_z with the noncentral-t CI (accepted PF026 / PF037) ----
def _dz_oracle(post, pre, conf):
    """Independent: d_z = mean(d) / sd(d); CI = noncentral-t interval of the paired t (SciPy's nct = Boost, accurate also
    for ncp > 37 where R's pt(ncp = ) approximates), divided by sqrt(n)."""
    from scipy import optimize
    d = np.asarray(post, float) - np.asarray(pre, float)
    n = len(d)
    t = d.mean() / (d.std(ddof=1) / np.sqrt(n))

    def ci(tt):
        if tt < 0:
            lo, hi = ci(-tt)
            return -hi, -lo
        w = 8 * np.sqrt(1 + tt * tt / (2 * (n - 1))) + 1
        # P(T <= t; nc) = P(T >= -t; -nc): Boost returns NaN for t > 0 with a negative noncentrality
        def F(nc):
            v = stats.nct.cdf(tt, n - 1, nc)
            return v if v == v else stats.nct.sf(-tt, n - 1, -nc)
        def g(p):
            r = optimize.brentq(lambda nc: F(nc) - p, -60 if tt < 50 else tt - w, tt + w, xtol=1e-14, maxiter=500)
            assert abs(F(r) - p) < 1e-11, (tt, p, r, F(r))          # the oracle's own root must solve the equation
            return r
        return g(1 - (1 - conf) / 2), g((1 - conf) / 2)
    lo, hi = ci(t)
    return d.mean() / d.std(ddof=1), lo / np.sqrt(n), hi / np.sqrt(n), n


def _paired_run(tmp_path, r_session, df, first="post", second="pre", conf=0.95):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis, validate
    p = tmp_path / "paired.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        ds.set_variable_field(v, "measure", "continuous")
    roles = {"first": [first], "second": [second]}
    opts = validate(BY_KEY["t_paired"], ds, roles, {"alternative": "two.sided", "conf": conf})
    res, _ = run_analysis(r_session, ds, BY_KEY["t_paired"], roles, opts)
    return res


def _effect_row(res):
    t = next(t for t in res.tables if t.name == "Effect size")
    return dict(zip(t.columns, t.rows[0])), t.notes


@pytest.mark.r
@pytest.mark.parametrize("label,n,shift,sd,conf", [
    ("small", 4, 0.8, 1.0, 0.95), ("negative", 30, -0.6, 1.0, 0.95), ("large", 25, 5.0, 1.0, 0.95),
    ("conf90", 40, 0.4, 1.0, 0.90), ("conf99", 40, 0.4, 1.0, 0.99), ("conf975", 40, 0.4, 1.0, 0.975),
    # W0 DEC-01: noncentrality beyond 37.6, where R's pt(ncp = ) is only an approximation
    ("huge_small_n", 5, 15.0, 1.0, 0.95), ("huge_negative", 5, -15.0, 1.0, 0.999), ("ncp41_df400", 401, 2.0, 1.0, 0.95)])
def test_w0_q01_dz_noncentral_t_interval(tmp_path, r_session, label, n, shift, sd, conf):
    import zlib
    rng = np.random.default_rng(zlib.crc32(label.encode()))     # deterministic across processes (DEC-03)
    pre = rng.normal(50, 5, n)
    post = pre + shift + rng.normal(0, sd, n)
    res = _paired_run(tmp_path, r_session, pd.DataFrame({"post": post, "pre": pre}), conf=conf)
    assert res.status.value == "ok", res.messages
    row, notes = _effect_row(res)
    d, lo, hi, _ = _dz_oracle(post, pre, conf)
    tol = lambda e: 2e-9 + 2e-6 * abs(e)                       # PF026 / PF037 convention
    assert abs(row["estimate"] - d) <= 1e-12 * max(1, abs(d))     # closed form: d_z is exact
    assert abs(row["ci_low"] - lo) <= tol(lo) and abs(row["ci_high"] - hi) <= tol(hi), (row, lo, hi)
    assert row["ci_method"] == "noncentral t" and "noncentral" in notes and f"{100 * conf:g}% CI" in notes
    assert "sx_nct_ci(" in res.script and "repeated_measures_d" not in res.script


@pytest.mark.r
def test_w0_q01_reversed_pair_order_flips_sign(tmp_path, r_session):
    rng = np.random.default_rng(5)
    pre = rng.normal(10, 2, 20)
    post = pre + 0.7 + rng.normal(0, 1, 20)
    df = pd.DataFrame({"post": post, "pre": pre})
    a, _ = _effect_row(_paired_run(tmp_path / "a", r_session, df) if (tmp_path / "a").mkdir() is None else None)
    b, _ = _effect_row(_paired_run(tmp_path / "b", r_session, df, first="pre", second="post") if (tmp_path / "b").mkdir() is None else None)
    assert b["estimate"] == pytest.approx(-a["estimate"], rel=1e-12)
    # mirror image within effectsize's root-finding precision (PF026 tolerance 2e-9 + 2e-6 |e|)
    assert b["ci_low"] == pytest.approx(-a["ci_high"], rel=2e-6, abs=2e-9) and b["ci_high"] == pytest.approx(-a["ci_low"], rel=2e-6, abs=2e-9)


@pytest.mark.r
def test_w0_q01_incomplete_pairs_use_complete_pairs_only(tmp_path, r_session):
    rng = np.random.default_rng(9)
    pre = rng.normal(0, 1, 30)
    post = pre + 0.5 + rng.normal(0, 1, 30)
    post[[2, 7]] = np.nan
    pre[[11]] = np.nan
    res = _paired_run(tmp_path, r_session, pd.DataFrame({"post": post, "pre": pre}))
    keep = ~(np.isnan(post) | np.isnan(pre))
    row, _ = _effect_row(res)
    d, lo, hi, n = _dz_oracle(post[keep], pre[keep], 0.95)
    assert n == 27 and res.n_used == 27
    assert next(t for t in res.tables if t.name == "Paired-samples t-test").rows[0][0] == 27
    assert row["estimate"] == pytest.approx(d, rel=1e-12) and row["ci_low"] == pytest.approx(lo, rel=2e-6, abs=2e-9)
    assert row["ci_high"] == pytest.approx(hi, rel=2e-6, abs=2e-9)


@pytest.mark.r
def test_w0_q01_zero_variance_differences_fail_explicitly(tmp_path, r_session):
    pre = np.arange(10, dtype=float)
    res = _paired_run(tmp_path, r_session, pd.DataFrame({"post": pre + 2.0, "pre": pre}))
    assert res.status.value in ("failed", "invalid"), res.status
    assert not any(t.name == "Effect size" for t in res.tables)          # no d_z / CI invented for a constant difference
    assert any("constant" in m for m in res.messages), res.messages


# ---- W0-Q03 (owner decision 2026-11-30): weighted-mean design effect relative to SRS WITH replacement ----------------
def _survey_df(seed=3, scale=1.0):
    rng = np.random.default_rng(seed)
    rows = []
    for h in (1, 2, 3):
        for j in range(4):
            psu = h * 10 + j
            u = rng.normal(0, 0.6)
            for _ in range(int(rng.integers(5, 11))):
                rows.append((h, psu, scale * float(rng.uniform(0.5, 3.0)), 5 + h * 0.3 + u + rng.normal()))
    return pd.DataFrame(rows, columns=["stratum", "psu", "weight", "y"])


def _deff_oracle(df):
    """Independent Taylor linearisation (strata, PSUs nested, with replacement); both design-effect conventions."""
    y, w = df["y"].to_numpy(), df["weight"].to_numpy()
    n, W = len(y), w.sum()
    mu = (w * y).sum() / W
    z = w * (y - mu) / W
    var = 0.0
    for _, g in df.assign(z=z).groupby("stratum"):
        u = g.groupby("psu")["z"].sum().to_numpy()
        var += len(u) / (len(u) - 1) * ((u - u.mean()) ** 2).sum()
    svyvar = n / (n - 1) * (w * (y - mu) ** 2).sum() / W
    return mu, np.sqrt(var), var / (svyvar / n), var / (svyvar * (W - n) / (W * n))


def _survey_run(tmp_path, r_session, df):
    from statexplore.analysis import survey as S
    p = tmp_path / "svy.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("y", "weight"):
        ds.set_variable_field(v, "measure", "continuous")
    res, _ = S.run(r_session, ds, S.SurveyDesign(weight="weight", psu="psu", strata="stratum", nest=True, lonely_psu="fail"),
                   "mean", ["y"])
    assert res.status.value == "ok", res.messages
    t = next(t for t in res.tables if t.name == "Weighted means")
    return dict(zip(t.columns, t.rows[0])), t.notes, res


@pytest.mark.r
def test_w0_q03_design_effect_is_with_replacement_and_labelled(tmp_path, r_session):
    df = _survey_df(scale=1.0)                                     # sum of weights > n: the two conventions differ
    row, notes, res = _survey_run(tmp_path, r_session, df)
    mu, se, deff_wr, deff_wor = _deff_oracle(df)
    assert row["mean"] == pytest.approx(mu, rel=1e-12) and row["se"] == pytest.approx(se, rel=1e-10)
    assert row["design_effect"] == pytest.approx(deff_wr, rel=1e-10)
    assert abs(deff_wr - deff_wor) > 0.05 * deff_wr                # the conventions are genuinely different here
    assert row["deff_reference"] == "SRS with replacement" and "WITH replacement" in notes
    assert 'sx_sub, deff = "replace")' in res.script and 'sx_sub, deff = TRUE)' not in res.script


@pytest.mark.r
def test_w0_q03_positive_weight_rescaling_changes_nothing(tmp_path, r_session):
    base = _survey_df(seed=8)
    (tmp_path / "a").mkdir(); (tmp_path / "b").mkdir()
    a, _, _ = _survey_run(tmp_path / "a", r_session, base)
    b, _, _ = _survey_run(tmp_path / "b", r_session, base.assign(weight=base["weight"] * 7.5))
    for k in ("mean", "se", "ci_low", "ci_high", "design_effect"):
        assert b[k] == pytest.approx(a[k], rel=1e-10), k
    # the without-replacement convention would NOT be invariant (it uses sum(weights) as the population size)
    assert _deff_oracle(base)[3] != pytest.approx(_deff_oracle(base.assign(weight=base["weight"] * 7.5))[3], rel=1e-3)



# W0 DEC-04 (pre-existing): JKn and Fay replicate-weight designs were offered but always failed in R (missing rscales /
# rho, which the application does not collect). They are refused before any R call, with the reason.
@pytest.mark.parametrize("rep_type,needle", [("JKn", "rscales"), ("Fay", "rho")])
def test_w0_dec04_unsupported_replicate_types_refused_before_r(tmp_path, rep_type, needle):
    from statexplore.analysis import survey as S
    df = _survey_df(seed=4)
    for k in range(4):
        df[f"rw{k}"] = df["weight"] * (1 + 0.1 * k)
    p = tmp_path / "rep.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    d = S.SurveyDesign(weight="weight", replicate_weights=[f"rw{k}" for k in range(4)], replicate_type=rep_type)
    with pytest.raises(S.SurveyInputError, match=needle):
        S.check_design(ds, d)
    ok = S.SurveyDesign(weight="weight", replicate_weights=[f"rw{k}" for k in range(4)], replicate_type="bootstrap")
    S.check_design(ds, ok)                                           # supported types are unaffected



# W0 DEC-10 / DEC-11 (Fable): the first exact inversion failed outright (integrate "probably divergent") or returned a
# silently wrong lower limit at small df / huge t. Data constructed to hit those exact t statistics.
@pytest.mark.r
@pytest.mark.parametrize("n,t_target,conf", [(4, 8.5, 0.95), (3, 24.0, 0.90), (5, 1000.0, 0.95), (3, 100.0, 0.999),
                                             (3, -24.0, 0.90), (4, 5.0, 0.5)])
def test_w0_dec10_11_extreme_small_samples(tmp_path, r_session, n, t_target, conf):
    z = np.linspace(-1, 1, n)
    z = z / z.std(ddof=1)                                      # sd(z) = 1 exactly, mean 0
    m = t_target / np.sqrt(n)                                  # t = mean / (1 / sqrt(n))
    pre = 10.0 + np.arange(n, dtype=float) ** 2           # varying (a constant column is refused); differences unchanged
    res = _paired_run(tmp_path, r_session, pd.DataFrame({"post": pre + m + z, "pre": pre}), conf=conf)
    assert res.status.value == "ok", res.messages
    row, _ = _effect_row(res)
    d, lo, hi, _ = _dz_oracle(pre + m + z, pre, conf)
    tol = lambda e: 2e-9 + 2e-6 * abs(e)
    assert abs(row["ci_low"] - lo) <= tol(lo) and abs(row["ci_high"] - hi) <= tol(hi), (row, lo, hi)
