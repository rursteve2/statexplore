"""Application corrections for the findings of the ATA-CONTRACT-1.4 cases (docs/w1/ATA_EXPANSION_REPORT.md section 4)
and the W1.01 typed adapters of C13 / C14.

- ATA-X14-F01: count GLMs (Poisson, NB2, quasi-Poisson) with an exposure offset failed in the typed-record adapter
  (it read `count_ratio`; with an exposure the column is `rate_ratio`), and the KeyError escaped Project.add_result and
  killed the Analysis Builder's result slot. Every family x offset combination is typed against PF009's archived ratios
  (with exposure) or statsmodels (without); an adapter defect now fails closed VISIBLY (TypedRecordDefect, recorded by
  the project, named in exports and on the result page), checked through the real Qt page with R.
- ATA-X14-F02: emmeans' "NOTE: Results may be misleading due to involvement in interactions" went to R's stderr only;
  it is now shown verbatim in the notes of the marginal-means table it concerns (frozen ATA-003 output unchanged).
- ATA-X14-F03: the Research Design page escaped the MDE label twice ("Cohen&#x27;s d").
- W1.01: typed records of lm_robust (oracles: PF010 archive for HC0-HC5, statsmodels HC3, the frozen dual-leg ATA-108
  reference) and of the bootstrap intervals (oracles: the frozen dual-leg ATA-109 reference, an independent
  reimplementation of R's Mersenne-Twister / sample.int with NumPy intervals). Never the application's own output.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.analysis.builders import BY_KEY  # noqa: E402
from statexplore.analysis.framework import run_analysis  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.schema import AnalysisResult, Status  # noqa: E402
from statexplore.core.typed_result import TypedResultError, typed_record  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
A3 = Path(__file__).parent / "fixtures" / "a3"
PF009 = A3 / "PF009"
PF010 = A3 / "PF010_012"
SX002 = A3 / "PF013_018" / "SX002_Paired_Repeated.csv"
X14 = ROOT / "qa" / "ata_adapter" / "reference" / "x14"
PINS = {PF009 / "SX003_Count_Regression.csv": "c5a21c739398ccda59329326016aaad8f96812c6df146858a7ff2ab123f93081",
        PF009 / "expected.csv": "939154cac83f70d29481655aeb01e98c9364259889b8b36d3b3d374c8b5c93f4",
        PF010 / "SX001_Independent_Groups.csv": "d3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f",
        PF010 / "expected.csv": "1789e43ae90282bd13c9b4ef1de2388793b3844cb1402a5850f081753cf5a0c2",
        SX002: "77e15168b85d1ab35fac89680c955888079c8200ff8a99bcb4e227da8278c90b",
        X14 / "ATA_X14_expected.csv": None}       # pinned through the 1.4 run manifest; read-only here
AF = A3 / "raf23913" / "af23913_records.json"
TERMS = ["(Intercept)", "Intervention", "Workload", "Intervention:Workload"]


def test_fixture_files_are_the_pinned_bytes():
    for p, sha in PINS.items():
        if sha:
            assert hashlib.sha256(p.read_bytes()).hexdigest() == sha, p.name


def _continuous(ds, names):
    for v in names:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _tab(res, name):
    t = next(t for t in res.tables if t.name == name)
    return [dict(zip(t.columns, r)) for r in t.rows]


def _x14_expected(case):
    with open(X14 / "ATA_X14_expected.csv", newline="", encoding="utf-8") as f:
        return {r["key"]: (float(r["expected"]), float(r["abs_tol"]), float(r["rel_tol"]))
                for r in csv.DictReader(f) if r["case_id"] == case}


def _near(got, want):
    value, atol, rtol = want
    return got is not None and abs(got - value) <= atol + rtol * abs(value)


# ============================================================================== F01: count GLMs with / without exposure

def _sx003():
    return _continuous(import_file(PF009 / "SX003_Count_Regression.csv"),
                       ("Intervention", "Workload", "ExposureDays", "Count_Poisson", "Count_NB2", "Positive_Gamma"))


# family x offset: (key, outcome, exposure, PF009 case with that exact model or None -> statsmodels)
GLM_COMBOS = [("glm_poisson", "Count_Poisson", "ExposureDays", "poisson"),
              ("glm_nb2", "Count_NB2", "ExposureDays", "nb2"),
              ("glm_quasipoisson", "Count_NB2", "ExposureDays", "quasi"),
              ("glm_gamma", "Positive_Gamma", None, "gamma"),
              ("glm_poisson", "Count_Poisson", None, None),
              ("glm_nb2", "Count_NB2", None, None),
              ("glm_quasipoisson", "Count_NB2", None, None)]


@pytest.fixture(scope="module")
def glm_fits(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    s = RSession(r_worker, tmp_path_factory.mktemp("glmx") / "rs")
    ds = _sx003()
    out = {}
    for key, y, e, _case in GLM_COMBOS:
        v = {"dependent": [y], "predictors": ["Intervention", "Workload"], **({"exposure": [e]} if e else {})}
        out[key, bool(e)] = run_analysis(s, ds, BY_KEY[key], v, {"interactions": "two_way"})[0]
    return out


def _pf009(case):
    with open(PF009 / "expected.csv", newline="", encoding="utf-8") as f:
        return {r["metric"]: (float(r["value"]), float(r["abs_tol"]), float(r["rel_tol"]))
                for r in csv.DictReader(f) if r["case"] == case}


def _statsmodels_ratios(key, y):
    """Independent IRLS / ML fit (statsmodels) of the same no-offset model: exp(B) and its Wald interval (z for Poisson /
    NB2, Pearson-scaled t on the residual df for quasi-Poisson; NB2 estimates only: MASS's SE holds theta fixed)."""
    import statsmodels.api as sm

    d = pd.read_csv(PF009 / "SX003_Count_Regression.csv")
    X = np.column_stack([np.ones(len(d)), d.Intervention, d.Workload, d.Intervention * d.Workload])
    yv = d[y].to_numpy(float)
    if key == "glm_nb2":
        start = np.r_[sm.GLM(yv, X, family=sm.families.Poisson()).fit().params, 0.5]
        fit = sm.NegativeBinomial(yv, X, loglike_method="nb2").fit(start_params=start, method="newton", maxiter=200,
                                                                    tol=1e-12, disp=0)
        assert fit.mle_retvals["converged"]
        return {t: (math.exp(b), None, None) for t, b in zip(TERMS, fit.params[:4])}
    fit = sm.GLM(yv, X, family=sm.families.Poisson()).fit(tol=1e-13, scale="X2" if key == "glm_quasipoisson" else None)
    crit = st.t.ppf(0.975, fit.df_resid) if key == "glm_quasipoisson" else st.norm.ppf(0.975)
    return {t: (math.exp(b), math.exp(b - crit * s), math.exp(b + crit * s)) for t, b, s in zip(TERMS, fit.params, fit.bse)}


@pytest.mark.parametrize("key,y,expo,case", GLM_COMBOS, ids=[f"{k}-{'offset' if e else 'no_offset'}" for k, _y, e, _c in GLM_COMBOS])
def test_f01_every_glm_family_with_and_without_offset_is_typed(glm_fits, key, y, expo, case):
    """Red on 2632260: every count family WITH an exposure raised KeyError 'transformed' in the adapter."""
    res = glm_fits[key, bool(expo)]
    assert res.status is Status.OK, res.messages
    rec = typed_record(res)                                     # no exception of any kind
    eff = {e["hypothesis"].removeprefix("coef:"): e for e in rec["effects"]}
    assert sorted(eff) == sorted(TERMS[1:])
    hyp = {h["key"]: h for h in rec["hypotheses"]}
    stat = "t" if key in ("glm_quasipoisson", "glm_gamma") else "z"
    assert all(hyp[f"coef:{t}"]["statistic"]["name"] == stat and hyp[f"coef:{t}"]["statistic"]["value"] is not None
               for t in TERMS)
    if case:                                                    # PF009 archive: exactly this model (offset for counts)
        exp = _pf009(case)
        pf = {"Intervention": "Intervention", "Workload": "Workload", "Intervention:Workload": "Intervention:Workload"}
        for t, p in pf.items():
            e = eff[t]
            assert _near(e["estimate"], exp[f"{p}/ratio"]), (t, e["estimate"])
            assert _near(e["ci"]["low"], exp[f"{p}/ratio_low"]) and _near(e["ci"]["high"], exp[f"{p}/ratio_high"]), t
    else:
        want = _statsmodels_ratios(key, y)
        for t in TERMS[1:]:
            r, lo, hi = want[t]
            assert eff[t]["estimate"] == pytest.approx(r, rel=1e-6), t
            if lo is not None:
                assert eff[t]["ci"]["low"] == pytest.approx(lo, rel=1e-6) and eff[t]["ci"]["high"] == pytest.approx(hi, rel=1e-6)


def test_f01_a_ratio_column_that_does_not_match_the_request_is_refused(glm_fits):
    """The adapter names the column by the builder's rule and requires it: a table whose ratio column contradicts the
    request (here: no-exposure name on an exposure fit) is a typed refusal, never typed under the wrong meaning.
    Red on 2632260: it read count_ratio regardless of the exposure and typed the rate ratios as count ratios."""
    res = AnalysisResult.from_dict(glm_fits["glm_poisson", True].to_dict())
    t = next(t for t in res.tables if t.name == "Coefficients")
    t.columns[t.columns.index("rate_ratio")] = "count_ratio"
    with pytest.raises(TypedResultError, match="unexpected Coefficients layout"):
        typed_record(res)


# ---- systemic: an adapter defect fails closed, visibly -------------------------------------------------------------

def _genuine(kind):
    return AnalysisResult.from_dict(json.loads(AF.read_text(encoding="utf-8"))[kind]["result"])


def _broken_adapter(*_a, **_k):
    raise KeyError("transformed")


def test_f01_adapter_defect_is_a_typed_failure_recorded_and_reported(monkeypatch, tmp_path):
    """Red on 2632260: the KeyError escaped typed_record and Project.add_result (the GUI slot died, no result added)."""
    from statexplore.core import typed_adapters, typed_result
    from statexplore.core.project import Project
    from statexplore.export.exporters import _typed_into

    monkeypatch.setitem(typed_adapters.ADAPTERS, "glm_poisson", _broken_adapter)
    res = _genuine("glm_poisson")
    with pytest.raises(TypedResultError, match=r"internal error while building the typed record \(KeyError"):
        typed_record(res)
    assert issubclass(getattr(typed_result, "TypedRecordDefect"), TypedResultError)
    p = tmp_path / "d.csv"
    pd.DataFrame({"x": [1.0, 2.0, 3.0]}).to_csv(p, index=False)
    project = Project(import_file(p))
    project.add_result(res)                                        # no exception: the result is kept
    assert project.results == [res] and res.id not in project.typed
    st = project.typed_status(res)
    assert st[0] == "defect" and "KeyError" in st[1]
    rec, how = project.typed_record(res)                           # what the report / assessment surfaces see
    assert rec is None and "internal error" in how

    class Tx:
        notes: list[str] = []

        def write_text(self, *a):
            raise AssertionError("no typed record may be exported")
    tx = Tx()
    assert _typed_into(tx, project, [res]) == []
    assert any(res.id in n and "KeyError" in n for n in tx.notes)


def test_f01_a_plain_refusal_is_still_a_refusal_not_a_defect(tmp_path):
    from statexplore.core.typed_result import TypedRecordDefect

    res = _genuine("glm_poisson")
    res.inputs["options"] = {**res.inputs["options"], "undeclared": 1}
    with pytest.raises(TypedResultError) as e:
        typed_record(res)
    assert not isinstance(e.value, TypedRecordDefect)


# ---- through the real Analysis Builder page (offscreen Qt, real R) ---------------------------------------------------

@pytest.fixture
def window(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    w = MainWindow(AppState())
    yield w
    from conftest import close_main_window

    close_main_window(w, qtbot)


def _run_glm_page(window, qtbot, exposure: bool):
    from PySide6.QtCore import Qt

    from statexplore.core.project import Project

    window.state.set_project(Project(_sx003()))
    page = window.pages["Analysis Builder"]
    item = [page.tree.topLevelItem(i).child(j) for i in range(page.tree.topLevelItemCount())
            for j in range(page.tree.topLevelItem(i).childCount())
            if page.tree.topLevelItem(i).child(j).data(0, Qt.UserRole) == "glm_poisson"][0]
    page.tree.setCurrentItem(item)
    dv = page.slot_widgets["dependent"].combo
    dv.setCurrentIndex(dv.findData("Count_Poisson"))
    preds = page.slot_widgets["predictors"].list
    for i in range(preds.count()):
        if preds.item(i).data(Qt.UserRole) in ("Intervention", "Workload"):
            preds.item(i).setCheckState(Qt.Checked)
    if exposure:
        ex = page.slot_widgets["exposure"].combo
        ex.setCurrentIndex(ex.findData("ExposureDays"))
    qtbot.waitUntil(page.run_btn.isEnabled, timeout=120000)         # the R warm-up holds the button (lessons: W0)
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    return page


@pytest.mark.r
def test_f01_gui_poisson_with_exposure_shows_the_result_and_stores_its_typed_record(window, qtbot, r_worker):
    """Red on 2632260 (ATA-110 A3): the result slot died in add_result, page.current stayed None (time-out)."""
    page = _run_glm_page(window, qtbot, exposure=True)
    res = page.current[0]
    assert res.status is Status.OK and res.inputs["variables"]["exposure"][0]["name"] == "ExposureDays"
    project = window.state.project
    assert project.typed[res.id]["origin"] == "at_fit" and project.typed_status(res) is None
    assert "rate_ratio" in page.output.toPlainText() and "Typed record unavailable" not in page.status_note.text()


@pytest.mark.r
def test_f01_gui_adapter_defect_shows_the_result_and_states_the_failure(window, qtbot, r_worker, monkeypatch):
    """Systemic: any unexpected exception while typing a result is shown, never a dead slot. Red on 2632260."""
    from statexplore.core import typed_adapters

    monkeypatch.setitem(typed_adapters.ADAPTERS, "glm_poisson", _broken_adapter)
    page = _run_glm_page(window, qtbot, exposure=False)
    res = page.current[0]
    assert res in window.state.project.results and "Coefficients" in page.output.toPlainText()
    note = page.status_note.text()
    assert "Typed record unavailable" in note and "KeyError" in note and "program defect" in note


# ============================================================================== F02: native emmeans notes are shown

@pytest.mark.r
def test_f02_emmeans_interaction_note_is_shown_with_its_table(r_session, r_worker, tmp_path):
    """Red on 2632260: the NOTE went only to R's stderr (ATA-102 REVIEW); the table notes were empty."""
    from statexplore.gui.result_view import table_html

    rng = np.random.default_rng(102)
    n = 72
    df = pd.DataFrame({"A": rng.choice(["a1", "a2"], n), "B": rng.choice(["b1", "b2", "b3"], n)})
    df["y"] = rng.normal(size=n) + 2.0 * (df.A == "a2") * (df.B == "b3")
    p = tmp_path / "fact.csv"
    df.to_csv(p, index=False)
    ds = _continuous(import_file(p), ("y",))
    r_worker.stderr_tail = []
    res, _ = run_analysis(r_session, ds, BY_KEY["anova_factorial"], {"dependent": ["y"], "factors": ["A", "B"]},
                          {"ss_type": "2"})
    assert res.status is Status.OK and res.messages == []
    note = "emmeans reported: NOTE: Results may be misleading due to involvement in interactions"
    notes = {t.name: t.notes for t in res.tables}
    assert notes["Estimated marginal means: A"] == note and notes["Estimated marginal means: B"] == note
    assert notes["Estimated marginal means: all cells"] == ""          # no main effect averaged: no note
    shown = table_html(next(t for t in res.tables if t.name == "Estimated marginal means: A"))
    assert "Results may be misleading due to involvement in interactions" in shown
    r_worker.request("ping", {})
    time.sleep(1.0)
    assert not any("misleading" in line for line in r_worker.stderr_tail)    # recorded, not left on stderr
    typed_record(res)


@pytest.mark.r
def test_f02_one_way_anova_output_is_unchanged(r_session, tmp_path):
    """The frozen ATA-003 inventory: same tables and columns, and no note where emmeans gives none."""
    rng = np.random.default_rng(3)
    df = pd.DataFrame({"g": rng.choice(["a", "b", "c"], 45), "y": rng.normal(size=45)})
    p = tmp_path / "ow.csv"
    df.to_csv(p, index=False)
    res, _ = run_analysis(r_session, _continuous(import_file(p), ("y",)), BY_KEY["anova_oneway"],
                          {"dependent": ["y"], "factors": ["g"]}, {})
    assert [t.name for t in res.tables] == ["ANOVA table", "Estimated marginal means: g", "Pairwise comparisons: g",
                                            "Levene's test (median-centred, across cells)"]
    assert next(t for t in res.tables if t.name == "Estimated marginal means: g").notes == ""


# ============================================================================== F03: Research Design escaping

def test_f03_research_design_label_is_escaped_once(qtbot):
    from statexplore.gui.pages.research_design import ResearchDesignPage
    from statexplore.gui.state import AppState

    page = ResearchDesignPage(AppState())
    qtbot.addWidget(page)
    page.design.setCurrentIndex(page.design.findData("two_t"))
    page.effect.setValue(0.5)
    page.use_n.setChecked(True)
    page.n.setValue(60)
    page.calculate()
    text = page.out.toPlainText()
    assert "Minimum detectable Cohen's d at n = 60" in text and "&#x27;" not in text and "&amp;" not in text
    rep = dict(page.last, effect_label="<b>x</b> & 'y'")             # still escaped exactly once (no markup injected)
    html_ = page._html(page.spec(), rep)
    assert "&lt;b&gt;x&lt;/b&gt; &amp; &#x27;y&#x27;" in html_ and "&amp;lt;" not in html_


# ============================================================================== W1.01: C13 lm_robust typed

HC_TYPES = ("HC0", "HC1", "HC2", "HC3", "HC4", "HC4m", "HC5")
PF010_TERMS = ["(Intercept)", "Stress", "Age10", "Group=Education", "Group=Simulation"]


@pytest.fixture(scope="module")
def pf010_full(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    tmp = tmp_path_factory.mktemp("pf010x")
    d = pd.read_csv(PF010 / "SX001_Independent_Groups.csv")
    d["Age10"] = (d["Age"] - 40) / 10
    d["Y"] = d["Score"]
    p = tmp / "full.csv"
    d[["ID", "Y", "Stress", "Age10", "Group"]].to_csv(p, index=False)
    ds = _continuous(import_file(p), ("Y", "Stress", "Age10"))
    s = RSession(r_worker, tmp / "rs")
    return {hc: run_analysis(s, ds, BY_KEY["lm_robust"], {"dependent": ["Y"], "predictors": ["Stress", "Age10", "Group"]},
                             {"hc_type": hc})[0] for hc in HC_TYPES}


def _pf010_keys(hc):
    out = {}
    with open(PF010 / "expected.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["case"] == f"PF010_full_{hc}":
                out[r["metric"]] = (float(r["value"]), float(r["abs_tol"]), float(r["rel_tol"]))
    return out


@pytest.mark.parametrize("hc", HC_TYPES)
def test_w101_lm_robust_typed_record_against_pf010(pf010_full, hc):
    """Red on 2632260: TypedResultError 'no typed adapter yet'."""
    rec = typed_record(pf010_full[hc])
    assert rec["config_id"] == f"C13:lm_robust:cfg1:hc_type={hc}" and rec["estimand"]["covariance"] == hc
    exp = _pf010_keys(hc)
    hyp = {h["key"]: h for h in rec["hypotheses"]}
    rows = [hyp[f"coef:{t}"] for t in PF010_TERMS] + [hyp["contrast:Group:Simulation - Education"]]
    for i, h in enumerate(rows, start=1):
        got = {f"estimate.{i}": h["estimate"], f"se.{i}": h["se"], f"statistic.{i}": h["statistic"]["value"],
               f"t.p.{i}": h["p_raw"], f"t.logp.{i}": h["log10_p"]["value"] * math.log(10), f"t.lo.{i}": h["ci"]["low"],
               f"t.hi.{i}": h["ci"]["high"]}
        for k, v in got.items():
            assert _near(v, exp[k]), f"{hc} {k}: {v!r} vs {exp[k][0]!r}"
        assert h["distribution"] == {"name": "t", "df": 295.0, "rule": h["distribution"]["rule"]}
    for i, a in enumerate(PF010_TERMS, start=1):
        for j, b in enumerate(PF010_TERMS, start=1):
            assert _near(rec["fit"]["covariance"]["matrix"][a][b], exp[f"cov.{i}.{j}"]), (hc, a, b)
    assert rec["effects"] == [] and "no standardized effect" in rec["effects_defined"]
    assert [x["check"] for x in rec["assessment"]] == ["Independence of the observations"]


def test_w101_lm_robust_hc3_against_statsmodels_and_the_ata108_reference(pf010_full, r_session, tmp_path):
    import statsmodels.api as sm

    d = pd.read_csv(PF010 / "SX001_Independent_Groups.csv")
    p = tmp_path / "s.csv"
    d.to_csv(p, index=False)
    res, _ = run_analysis(r_session, _continuous(import_file(p), ("Score", "Stress")), BY_KEY["lm_robust"],
                          {"dependent": ["Score"], "predictors": ["Stress"]}, {"conf": 0.95, "hc_type": "HC3",
                                                                               "interactions": "none"})
    rec = typed_record(res)
    ols = sm.OLS(d.Score.to_numpy(float), sm.add_constant(d.Stress.to_numpy(float))).fit(cov_type="HC3")
    hyp = {h["key"]: h for h in rec["hypotheses"]}
    ref = _x14_expected("ATA-108")
    q = st.t.ppf(0.975, ols.df_resid)
    for i, t in enumerate(["(Intercept)", "Stress"]):
        h = hyp[f"coef:{t}"]
        assert h["estimate"] == pytest.approx(ols.params[i], rel=1e-10) and h["se"] == pytest.approx(ols.bse[i], rel=1e-10)
        tt = ols.params[i] / ols.bse[i]
        assert h["statistic"]["value"] == pytest.approx(tt, rel=1e-10)
        assert h["p_raw"] == pytest.approx(2 * st.t.sf(abs(tt), ols.df_resid), rel=1e-8)
        assert h["ci"]["low"] == pytest.approx(ols.params[i] - q * ols.bse[i], rel=1e-10)
        for k, v in (("estimate", h["estimate"]), ("robust_se", h["se"]), ("t", h["statistic"]["value"]),
                     ("ci_low", h["ci"]["low"]), ("ci_high", h["ci"]["high"]), ("log10_p", h["log10_p"]["value"]),
                     ("classical_se", h["classical_se"])):
            assert _near(v, ref[f"coef.{t}.{k}"]), (t, k)
    for a in ("(Intercept)", "Stress"):
        for b in ("(Intercept)", "Stress"):
            assert _near(rec["fit"]["covariance"]["matrix"][a][b], ref[f"vcov.{a}.{b}"])
    assert _near(rec["fit"]["metrics"]["R2"], ref["fit.R2"]) and rec["fit"]["residual_df"] == ref["fit.df_residual"][0]


def test_w101_lm_robust_refuses_tables_of_another_covariance(pf010_full):
    res = AnalysisResult.from_dict(pf010_full["HC3"].to_dict())
    res.inputs["options"] = {**res.inputs["options"], "hc_type": "HC0"}     # request edited after the fit
    with pytest.raises(TypedResultError, match="computed with 'HC3', request says 'HC0'"):
        typed_record(res)


# ============================================================================== W1.01: C14 bootstrap typed

def _r_rng():
    """R's set.seed / MT19937 / sample.kind = 'Rejection', reimplemented independently of R (ATA-X14 leg 2)."""
    sys.path.insert(0, str(X14))
    try:
        from verify_x14 import RMersenneTwister
    finally:
        sys.path.remove(str(X14))
    return RMersenneTwister


def _np_intervals(theta, star, conf, jack=None):
    a = 1 - conf
    lo, hi = np.quantile(star, [a / 2, 1 - a / 2], method="linear")
    out = {"percentile": (lo, hi), "basic": (2 * theta - hi, 2 * theta - lo)}
    if jack is not None:
        z0 = st.norm.ppf(np.mean(star < theta))
        dj = jack.mean() - jack
        acc = np.sum(dj ** 3) / (6 * np.sum(dj ** 2) ** 1.5)
        zz = st.norm.ppf([a / 2, 1 - a / 2])
        out["BCa"] = tuple(np.quantile(star, st.norm.cdf(z0 + (z0 + zz) / (1 - acc * (z0 + zz))), method="linear"))
    return out


def test_w101_boot_paired_typed_record_against_the_ata109_reference(r_session):
    """ATA-109 configuration (SX002 Post - Pre, B = 2000, seed 20261202): the frozen dual-leg reference. Red on 2632260."""
    ds = _continuous(import_file(SX002), ("Pre", "Post"))
    res, _ = run_analysis(r_session, ds, BY_KEY["boot_paired"], {"first": ["Post"], "second": ["Pre"]},
                          {"boot_draws": 2000, "conf": 0.95, "seed": 20261202})
    rec = typed_record(res)
    ref = _x14_expected("ATA-109")
    iv = {x["method"]: x for x in rec["estimate"]["intervals"]}
    assert _near(rec["estimate"]["value"], ref["boot.estimate"]) and rec["estimate"]["key"] == "mean"
    for m in ("percentile", "basic", "BCa"):
        assert iv[m]["status"] == "ok" and iv[m]["level"] == 0.95
        assert _near(iv[m]["low"], ref[f"ci.{m}.ci_low"]) and _near(iv[m]["high"], ref[f"ci.{m}.ci_high"]), m
    b = rec["bootstrap"]
    for k in ("z0", "acceleration", "adjusted_level_low", "adjusted_level_high"):
        assert _near(b["bca"][k], ref[f"bca.{k}"]), k
    for k in ("bootstrap_mean", "bootstrap_se", "bias"):
        assert _near(b[k], ref[f"settings.{k}"]), k
    assert (b["draws_requested"], b["draws_successful"], b["draws_failed"], b["draws_stored"], b["seed"]) == \
        (2000, 2000, 0, 2000, 20261202)
    assert b["rng"] == "Mersenne-Twister / Inversion / Rejection" and rec["sample"]["unit"] == "participants (pairs)"
    assert rec["hypotheses"] == [] and rec["effects"] == [] and "no standardized effect" in rec["effects_defined"]
    assert rec["sample"]["n_used"] == ref["sample.n"][0]


@pytest.mark.parametrize("kind", ["boot_mean", "boot_two_group"])
def test_w101_boot_mean_and_two_group_against_an_independent_rng(r_session, tmp_path, kind):
    RMT = _r_rng()
    rng = np.random.default_rng(141)
    df = pd.DataFrame({"y": np.r_[rng.exponential(3.0, 23), rng.exponential(5.0, 17)], "g": ["a"] * 23 + ["b"] * 17})
    p = tmp_path / "b.csv"
    df.to_csv(p, index=False)
    ds = _continuous(import_file(p), ("y",))
    roles = {"dependent": ["y"], **({"group": ["g"]} if kind == "boot_two_group" else {})}
    res, _ = run_analysis(r_session, ds, BY_KEY[kind], roles, {"boot_draws": 1000, "seed": 9, "conf": 0.9})
    rec = typed_record(res)
    mt = RMT(9)
    if kind == "boot_mean":
        v = df.y.to_numpy()
        star = np.array([v[[mt.unif_index(len(v)) for _ in v]].mean() for _ in range(1000)])
        theta, jack = v.mean(), (v.sum() - v) / (len(v) - 1)
    else:
        a, b = df.y[df.g == "a"].to_numpy(), df.y[df.g == "b"].to_numpy()
        star = np.array([a[[mt.unif_index(len(a)) for _ in a]].mean() - b[[mt.unif_index(len(b)) for _ in b]].mean()
                         for _ in range(1000)])
        theta, jack = a.mean() - b.mean(), None
    want = _np_intervals(theta, star, 0.9, jack)
    iv = {x["method"]: x for x in rec["estimate"]["intervals"]}
    assert rec["estimate"]["value"] == pytest.approx(theta, rel=1e-12)
    for m, (lo, hi) in want.items():
        assert iv[m]["low"] == pytest.approx(lo, rel=1e-10) and iv[m]["high"] == pytest.approx(hi, rel=1e-10), m
    assert rec["bootstrap"]["bootstrap_se"] == pytest.approx(star.std(ddof=1), rel=1e-10)
    if kind == "boot_two_group":
        assert iv["BCa"]["status"] == "unavailable" and iv["BCa"]["low"] is None and iv["BCa"]["reason"]
        assert rec["bootstrap"]["bca"] is None and rec["estimate"]["key"] == "difference"


def test_w101_boot_draws_that_do_not_match_the_settings_are_refused(r_session, tmp_path):
    p = tmp_path / "m.csv"
    pd.DataFrame({"y": np.random.default_rng(5).normal(size=20)}).to_csv(p, index=False)
    res, _ = run_analysis(r_session, _continuous(import_file(p), ("y",)), BY_KEY["boot_mean"], {"dependent": ["y"]},
                          {"boot_draws": 1000, "seed": 2})
    bad = AnalysisResult.from_dict(res.to_dict())
    bad.values["bootstrap_draws"] = bad.values["bootstrap_draws"][:-1]
    with pytest.raises(TypedResultError, match="do not match the request"):
        typed_record(bad)


def test_w101_new_kinds_have_no_older_schema_records(pf010_full):
    """0.9 added the C13 / C14 kinds: a record labelled with an older schema cannot be one the program wrote."""
    from statexplore.core.typed_result import SCHEMA_08, verify_stored

    res = pf010_full["HC3"]
    rec = typed_record(res, origin="at_fit")
    with pytest.raises(TypedResultError, match="had no adapter"):
        verify_stored({**rec, "schema": SCHEMA_08}, res)
    assert verify_stored(rec, res)["config_id"] == rec["config_id"]


# ============================================================================== integrator round 2

# F-02, every emmeans call site: a test-only shim makes emmeans / emtrends raise a message (what emmeans does for its
# own NOTEs) inside the persistent worker session; the message must reach the user-visible output, not stderr.
_SHIM = """local({
  ns <- asNamespace("emmeans")
  for (fn in c("emmeans", "emtrends")) {
    f <- get(fn, envir = ns)
    assign(paste0(".sx_test_orig_", fn), f, envir = globalenv())
    g <- local({ f0 <- f; function(...) { message("NOTE: shim note from emmeans"); f0(...) } })
    unlockBinding(fn, ns); assign(fn, g, envir = ns); lockBinding(fn, ns)
  }
})
sx_result <- list()
"""
_UNSHIM = """local({
  ns <- asNamespace("emmeans")
  for (fn in c("emmeans", "emtrends")) {
    unlockBinding(fn, ns); assign(fn, get(paste0(".sx_test_orig_", fn), envir = globalenv()), envir = ns)
    lockBinding(fn, ns)
  }
})
sx_result <- list()
"""
SHIM_NOTE = "emmeans reported: NOTE: shim note from emmeans"


@pytest.fixture
def emmeans_shim(r_worker):
    r_worker.request("run", {"script": _SHIM, "packages": ["emmeans"]})
    r_worker.stderr_tail = []
    try:
        yield r_worker
    finally:
        r_worker.request("run", {"script": _UNSHIM, "packages": ["emmeans"]})


def _no_shim_on_stderr(w):
    w.request("ping", {})
    time.sleep(1.0)
    assert not any("shim note" in line for line in w.stderr_tail), w.stderr_tail


@pytest.mark.r
def test_f02_plot_data_emmeans_note_goes_to_the_result_notes(emmeans_shim, r_session, tmp_path):
    """analysis.plots (B-07 cell means). Red on f85b6ad: the plot payload's note went to stderr."""
    rng = np.random.default_rng(31)
    df = pd.DataFrame({"A": rng.choice(["a1", "a2"], 48), "B": rng.choice(["b1", "b2"], 48), "y": rng.normal(size=48)})
    p = tmp_path / "pl.csv"
    df.to_csv(p, index=False)
    res, _ = run_analysis(r_session, _continuous(import_file(p), ("y",)), BY_KEY["anova_factorial"],
                          {"dependent": ["y"], "factors": ["A", "B"]}, {"ss_type": "2"})
    assert res.values["plot_data"]["status"] == "ok"
    assert "emmeans reported (plot data): NOTE: shim note from emmeans" in res.values["notes"]
    assert next(t for t in res.tables if t.name == "Estimated marginal means: A").notes.startswith(SHIM_NOTE)
    _no_shim_on_stderr(emmeans_shim)


@pytest.mark.r
def test_f02_lm_conditional_slopes_emtrends_note_is_shown(emmeans_shim, r_session, tmp_path):
    rng = np.random.default_rng(32)
    df = pd.DataFrame({"x": rng.normal(size=60), "m": rng.normal(size=60)})
    df["y"] = df.x * (1 + df.m) + rng.normal(size=60)
    p = tmp_path / "sl.csv"
    df.to_csv(p, index=False)
    res, _ = run_analysis(r_session, _continuous(import_file(p), ("x", "m", "y")), BY_KEY["lm"],
                          {"dependent": ["y"], "predictors": ["x", "m"]}, {"interactions": "two_way"})
    (t,) = [t for t in res.tables if t.name.startswith("Conditional slopes of")]
    assert t.notes.endswith(SHIM_NOTE) and t.notes.startswith("Slope of")
    typed_record(res)
    _no_shim_on_stderr(emmeans_shim)


@pytest.mark.r
def test_f02_teaching_simple_effects_and_slopes_notes_are_shown(emmeans_shim, r_session, tmp_path):
    """analysis.teaching (Teaching Studio). Red on f85b6ad: both notes went to stderr."""
    from statexplore.analysis import teaching
    from statexplore.analysis.models import ModelSpec

    rng = np.random.default_rng(33)
    n = 120
    df = pd.DataFrame({"x": rng.normal(size=n), "m": rng.normal(size=n), "g": rng.choice(["a", "b"], n),
                       "h": rng.choice(["p", "q", "r"], n)})
    df["y"] = df.x * df.m + (df.g == "b") * (df.h == "r") + rng.normal(size=n)
    p = tmp_path / "te.csv"
    df.to_csv(p, index=False)
    ds = _continuous(import_file(p), ("x", "m", "y"))
    res, _ = teaching.run(r_session, ds, ModelSpec("y", [("g", "h")], "gaussian"), teaching.PlotSpec(x="h", group="g"))
    assert next(t for t in res.tables if t.name == "Simple effects").notes.endswith(SHIM_NOTE)
    res2, _ = teaching.run(r_session, ds, ModelSpec("y", [("x", "m")], "gaussian"), teaching.PlotSpec(x="x", group="m"))
    assert next(t for t in res2.tables if t.name == "Conditional slopes").notes.endswith(SHIM_NOTE)
    _no_shim_on_stderr(emmeans_shim)


# F-01 systemic, after reopening: derived from the result again (never a persisted second copy)

def _project_with_broken_record(monkeypatch, tmp_path):
    from statexplore.core import typed_adapters
    from statexplore.core.project import Project

    monkeypatch.setitem(typed_adapters.ADAPTERS, "glm_poisson", _broken_adapter)
    p = tmp_path / "d.csv"
    pd.DataFrame({"x": [1.0, 2.0, 3.0]}).to_csv(p, index=False)
    project = Project(import_file(p))
    res = _genuine("glm_poisson")
    project.add_result(res)
    project.save(tmp_path / "p.sxp")
    return Project.open(tmp_path / "p.sxp"), res.id


def test_f01_defect_is_reported_again_after_save_and_reopen(monkeypatch, tmp_path):
    """Red on f85b6ad: a reopened project had no record of the defect (session-only reasons)."""
    loaded, rid = _project_with_broken_record(monkeypatch, tmp_path)
    res = next(r for r in loaded.results if r.id == rid)
    assert rid not in loaded.typed                                   # nothing persisted for it
    kind, why = loaded.typed_status(res)
    assert kind == "defect" and "KeyError" in why and "program defect" in why
    monkeypatch.undo()                                               # a corrected program: no stale note
    from statexplore.core.project import Project

    assert Project.open(tmp_path / "p.sxp").typed_status(res) is None


def test_f01_reopened_old_result_refusal_is_a_refusal_not_a_defect(tmp_path):
    """An ordinary refusal of a stored result (here: computed before data identities) is a refusal (AUD21-02: shown
    neutrally, in the session and after reopening), never a defect."""
    from statexplore.core.project import Project

    res = _genuine("glm_poisson")
    res.values.pop("analysis_provenance")
    p = tmp_path / "d.csv"
    pd.DataFrame({"x": [1.0, 2.0]}).to_csv(p, index=False)
    project = Project(import_file(p))
    project.results.append(res)                                      # as an old project would hold it
    kind, why = project.typed_status(res)
    assert kind == "refusal" and "data identity" in why and "program defect" not in why


@pytest.mark.r
def test_f01_gui_note_after_reopening_a_project(window, qtbot, monkeypatch, tmp_path, r_worker):
    loaded, rid = _project_with_broken_record(monkeypatch, tmp_path)
    window.state.set_project(loaded)
    page = window.pages["Analysis Builder"]
    res = next(r for r in loaded.results if r.id == rid)
    page._show(res, loaded.artifacts)
    note = page.status_note.text()
    assert "Typed record unavailable" in note and "KeyError" in note and "program defect" in note


# ============================================================================== ALPHA3-AUD21 corrections

# AUD21-01: the conversion covers the whole derivation, shown through the real Analysis Builder (real R)
def _bad_identity(*_a, **_k):
    raise KeyError("view_id")


def _bad_configuration(*_a, **_k):
    raise TypeError("configuration reader")


@pytest.mark.parametrize("target,fn,exc", [("test_identity", _bad_identity, "KeyError"),
                                           ("_configuration", _bad_configuration, "TypeError")])
def test_aud21_01_defect_anywhere_in_typed_record_fails_closed(monkeypatch, tmp_path, target, fn, exc):
    """Red on a893f9b: the exception escaped typed_record and Project.add_result (the result was not added)."""
    from statexplore.core import typed_result
    from statexplore.core.project import Project

    monkeypatch.setattr(typed_result, target, fn)
    res = _genuine("glm_poisson")
    with pytest.raises(typed_result.TypedRecordDefect, match=exc):
        typed_record(res)
    p = tmp_path / "d.csv"
    pd.DataFrame({"x": [1.0, 2.0]}).to_csv(p, index=False)
    project = Project(import_file(p))
    project.add_result(res)
    assert project.results == [res] and project.typed_status(res)[0] == "defect"


@pytest.mark.r
@pytest.mark.parametrize("target,fn,exc", [("test_identity", _bad_identity, "KeyError"),
                                           ("_configuration", _bad_configuration, "TypeError")])
def test_aud21_01_gui_defect_outside_the_adapter_shows_the_result(window, qtbot, r_worker, monkeypatch, target, fn, exc):
    from statexplore.core import typed_result

    monkeypatch.setattr(typed_result, target, fn)
    page = _run_glm_page(window, qtbot, exposure=False)
    assert page.current[0] in window.state.project.results and "Coefficients" in page.output.toPlainText()
    note = page.status_note.text()
    assert "Typed record unavailable" in note and exc in note and "program defect" in note


# AUD21-02: one rule in the session and after reopening; exports identical
def _export_notes(project, tmp_path, name):
    from statexplore.export.exporters import _typed_into

    class Tx:
        def __init__(self):
            self.notes = []
            self.files = {}

        def write_text(self, name, text, *_a):
            self.files[name] = text
    tx = Tx()
    _typed_into(tx, project, list(project.results))
    return tx.notes, tx.files


def test_aud21_02_refusal_and_defect_same_before_and_after_reopen(monkeypatch, tmp_path):
    """Red on a893f9b: the session showed the refusal ("Typed record not created") and exported it; after reopening
    both disappeared (export notes differed)."""
    from statexplore.core import typed_adapters
    from statexplore.core.project import Project

    p = tmp_path / "d.csv"
    pd.DataFrame({"x": [1.0, 2.0]}).to_csv(p, index=False)
    project = Project(import_file(p))
    refused = _genuine("glm_poisson")
    refused.inputs["options"] = {**refused.inputs["options"], "undeclared": 1}      # an ordinary typed refusal
    project.add_result(refused)
    monkeypatch.setitem(typed_adapters.ADAPTERS, "glm_gamma", _broken_adapter)      # a program defect
    broken = _genuine("glm_gamma")
    project.add_result(broken)
    typed_ok = _genuine("t_welch")
    project.add_result(typed_ok)
    before = (project.typed_status(refused), project.typed_status(broken), project.typed_status(typed_ok))
    assert before[0][0] == "refusal" and "undeclared" in before[0][1]
    assert before[1][0] == "defect" and "program defect" in before[1][1] and before[2] is None
    notes_before = _export_notes(project, tmp_path, "a")
    project.save(tmp_path / "p.sxp")
    loaded = Project.open(tmp_path / "p.sxp")
    after = tuple(loaded.typed_status(next(r for r in loaded.results if r.id == x.id)) for x in (refused, broken, typed_ok))
    assert after == before
    assert _export_notes(loaded, tmp_path, "b") == notes_before
    assert any("Typed record unavailable" in n and "undeclared" in n for n in notes_before[0])
    assert any("Typed record unavailable" in n and "program defect" in n for n in notes_before[0])


@pytest.mark.r
def test_aud21_02_gui_refusal_is_neutral_in_session_and_after_reopen(window, qtbot, monkeypatch, tmp_path, r_worker):
    from statexplore.core.project import Project

    p = tmp_path / "d.csv"
    pd.DataFrame({"x": [1.0, 2.0]}).to_csv(p, index=False)
    project = Project(import_file(p))
    res = _genuine("glm_poisson")
    res.inputs["options"] = {**res.inputs["options"], "undeclared": 1}
    project.add_result(res)
    page = window.pages["Analysis Builder"]
    for proj in (project, None):
        if proj is None:
            project.save(tmp_path / "q.sxp")
            proj = Project.open(tmp_path / "q.sxp")
        window.state.set_project(proj)
        page._show(next(r for r in proj.results if r.id == res.id), proj.artifacts)
        note = page.status_note.text()
        assert note.startswith(page.TYPED_REFUSAL_MARK) and "undeclared" in note and "program defect" not in note


# AUD21-04: negative tests of the C13 / C14 consistency refusals (mutants M10, M12, M12b, M14)
def _genuine09(case):
    return AnalysisResult.from_dict(json.loads((A3 / "r3fe9a94" / "3fe9a94_records.json").read_text(encoding="utf-8"))[case]["result"])


def _cell(res, table, col, row=0, value=None, scale=None):
    t = next(t for t in res.tables if t.name == table)
    j = t.columns.index(col)
    t.rows[row][j] = t.rows[row][j] * scale if scale is not None else value


def test_aud21_04_lm_robust_se_must_be_the_root_of_the_covariance_diagonal():
    """M10: the robust SE check removed."""
    res = _genuine09("lm_robust")
    typed_record(res)
    _cell(res, "Robust covariance (HC3)", "covariance", 0, scale=1.01)          # V[(Intercept), (Intercept)]
    with pytest.raises(TypedResultError, match="not the root of its covariance diagonal"):
        typed_record(res)


@pytest.mark.parametrize("edit", ["seed", "draws_requested", "draws"])
def test_aud21_04_boot_settings_and_draws_must_match_the_request(edit):
    """M12 / M12b: seed, requested draws and the stored draws against the request."""
    res = _genuine09("boot_mean")
    typed_record(res)
    if edit == "seed":
        _cell(res, "Bootstrap settings", "seed", value=res.inputs["options"]["seed"] + 1)
    elif edit == "draws_requested":
        _cell(res, "Bootstrap settings", "draws_requested", value=res.inputs["options"]["boot_draws"] + 1)
    else:
        res.values["bootstrap_draws"] = res.values["bootstrap_draws"][:-1]
    with pytest.raises(TypedResultError, match="do not match the request"):
        typed_record(res)


@pytest.mark.parametrize("edit", ["ok_without_limit", "unavailable_with_limit", "bad_status"])
def test_aud21_04_boot_interval_status_and_limits_must_agree(edit):
    """M14: an 'ok' interval without limits (or an unavailable one with limits) is refused, never typed."""
    res = _genuine09("boot_paired")
    typed_record(res)
    if edit == "ok_without_limit":
        _cell(res, "Bootstrap confidence intervals", "ci_low", 0, value=None)
    elif edit == "unavailable_with_limit":
        _cell(res, "Bootstrap confidence intervals", "status", 1, value="unavailable")
    else:
        _cell(res, "Bootstrap confidence intervals", "status", 0, value="maybe")
    with pytest.raises(TypedResultError, match="has status"):
        typed_record(res)


# AUD21-04 / M18: emmeans warnings and errors are never muffled by the note capture (only messages are)
_WARN_SHIM = _SHIM.replace('message("NOTE: shim note from emmeans")', 'warning("shim warning from emmeans")')
_ERR_SHIM = _SHIM.replace('message("NOTE: shim note from emmeans"); f0(...)', 'stop("shim error from emmeans")')


@pytest.mark.r
@pytest.mark.parametrize("shim,kind", [(_WARN_SHIM, "warning"), (_ERR_SHIM, "error")])
def test_aud21_04_emmeans_warnings_and_errors_are_not_swallowed(r_worker, r_session, tmp_path, shim, kind):
    rng = np.random.default_rng(34)
    df = pd.DataFrame({"g": rng.choice(["a", "b", "c"], 40), "y": rng.normal(size=40)})
    p = tmp_path / "w.csv"
    df.to_csv(p, index=False)
    ds = _continuous(import_file(p), ("y",))
    r_worker.request("run", {"script": shim, "packages": ["emmeans"]})
    try:
        res, _ = run_analysis(r_session, ds, BY_KEY["anova_oneway"], {"dependent": ["y"], "factors": ["g"]}, {})
    finally:
        r_worker.request("run", {"script": _UNSHIM, "packages": ["emmeans"]})
    if kind == "warning":
        assert res.status is Status.WARNING and any("shim warning from emmeans" in m for m in res.messages)
        assert all("shim warning" not in (t.notes or "") for t in res.tables)     # a warning is not turned into a note
    else:
        assert res.status is Status.FAILED and any("shim error from emmeans" in m for m in res.messages)
