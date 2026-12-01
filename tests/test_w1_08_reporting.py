"""W1.08 B-05: offline, deterministic teaching / reporting text at three levels with separate sections.

Narrative facts are checked against INDEPENDENT oracles (SciPy Welch t, statsmodels OLS / Poisson), formatted with the
display rule: the text must contain exactly the number the table shows. Also: determinism with the network blocked,
every level and style, no unresolved placeholders, the library cards verbatim, log-tail p, refusal for failed fits,
unavailable intervals named, the sign flips when the group coding is reversed, and the dialog never runs R.
"""
from __future__ import annotations

import os
import re
import socket

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import scipy.stats as st  # noqa: E402

from statexplore.analysis import reporting as rep  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


def _load(tmp_path, df, name="d.csv"):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous" and v != "count":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _run(r_session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


@pytest.fixture(scope="module")
def data():
    rng = np.random.default_rng(20261201)
    n = 60
    df = pd.DataFrame({"y": np.r_[rng.normal(10, 2, 30), rng.normal(11.5, 3, 30)].round(4),
                       "g": ["a"] * 30 + ["b"] * 30, "x": rng.normal(0, 1, n).round(4)})
    df["g_rev"] = df["g"].map({"a": "b", "b": "a"})
    df.loc[[3, 40], "y"] = np.nan
    return df


@pytest.fixture
def welch(r_session, tmp_path, data):
    ds = _load(tmp_path, data)
    return _run(r_session, ds, "t_welch", dependent="y", group="g"), ds


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"−?-?\d[\d,]*\.?\d*(?:e[-+]\d+)?", text))


def test_display_rule_is_the_table_rule():
    """The text uses the result display's own rounding: fmt_number == fmt_cell, fmt_p_text == fmt_p."""
    from statexplore.gui.models import fmt_p
    from statexplore.gui.result_view import fmt_cell

    for v in (0.0, 1.0, 12345.0, 2.5, -0.12345, 0.0004321, 1234567.8, 3.999999, 17.0, -2.0):
        assert rep.fmt_number(v) == fmt_cell(v)
    for p in (0.5, 0.04, 1.2e-5, 3e-120, 1e-299):
        assert rep.fmt_p_text(p) == "p = " + fmt_p(p)
    assert rep.fmt_p_text(0.0, -400.123) == "p < 1e-300 (log10 p = -400.12)"
    assert rep.fmt_p_text(0.0) == "p < 1e-300 (log tail not recorded)"
    assert rep.fmt_number(None) == "not available" and rep.fmt_number(float("nan")) == "not available"


def test_welch_text_states_the_scipy_values_at_every_level_and_style(welch, data, monkeypatch):
    res, ds = welch
    d = data.dropna(subset=["y"])
    a, b = d.y[d.g == "a"].to_numpy(), d.y[d.g == "b"].to_numpy()
    ref = st.ttest_ind(a, b, equal_var=False)
    ci = ref.confidence_interval(0.95)
    diff = a.mean() - b.mean()
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    df_w = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    want = {rep.fmt_number(diff), rep.fmt_number(ci.low), rep.fmt_number(ci.high), rep.fmt_number(ref.statistic),
            rep.fmt_number(df_w)}
    p_text = rep.fmt_p_text(ref.pvalue)

    def no_net(*a, **k):
        raise AssertionError("the report generator opened a network connection")

    monkeypatch.setattr(socket, "socket", no_net)
    words = {}
    for level in rep.LEVELS:
        for style in rep.STYLES:
            r1 = rep.render(res, level, style, dataset=ds)
            r2 = rep.render(res, level, style, dataset=ds)
            assert r1.text() == r2.text()                                   # deterministic
            results = r1.sections["Results"]
            assert all(w in results for w in want), (level, style, want - _numbers(results))
            assert p_text in results
            assert f"n = {res.n_used}" in r1.sections["Methods"] and res.n_used == 58
            for k in rep.REPORT_SECTIONS:
                assert r1.sections[k].strip()
            body = r1.text()
            assert not re.search(r"\[(?:[A-Za-z_ /]+)\]", body.replace("[a, b]", "")), "unresolved placeholder"
            assert "None" not in body and "nan" not in body.lower().replace("nan ", "").replace("financ", "")
            assert "best" not in body.lower().replace("'winner'", "")
            assert "caus" in r1.sections["Interpretation"]            # association, not cause (all levels)
            words[(level, style)] = r1.words()
    for style in rep.STYLES:
        assert words[("beginner", style)] < words[("intermediate", style)] < words[("advanced", style)]
    adv = rep.render(res, "advanced", "apa", dataset=ds).sections
    beg = rep.render(res, "beginner", "apa", dataset=ds).sections
    assert "Mathematical foundation" in adv and "Mathematical foundation" not in beg
    assert adv["Mathematical foundation"] == rep.CARDS["C03"]["math"]          # the library card, verbatim
    assert "Educational R pattern (illustrative only)" in rep.render(res, "intermediate", "apa", dataset=ds).sections


def test_every_style_states_the_same_values(welch):
    res, ds = welch
    sets = {s: _numbers(rep.render(res, "intermediate", s, dataset=ds).sections["Results"]) for s in rep.STYLES}
    base = sets["apa"]
    for s in ("biomedical", "plain", "technical"):
        assert base <= sets[s], (s, base - sets[s])


def test_typed_direction_and_reversed_coding_flip_the_sign(r_session, tmp_path, data):
    ds = _load(tmp_path, data)
    r1 = _run(r_session, ds, "t_welch", dependent="y", group="g")
    r2 = _run(r_session, ds, "t_welch", dependent="y", group="g_rev")
    from statexplore.core.project import Project

    pr = Project(ds)
    pr.add_result(r1)
    pr.add_result(r2)
    t1, t2 = pr.typed_record(r1)[0], pr.typed_record(r2)[0]
    e1 = t1["hypotheses"][0]["estimate"]
    e2 = t2["hypotheses"][0]["estimate"]
    assert e1 == pytest.approx(-e2, abs=1e-12) and e1 != 0
    s1 = rep.render(r1, "beginner", "apa", typed=t1, dataset=ds).sections["Results"]
    s2 = rep.render(r2, "beginner", "apa", typed=t2, dataset=ds).sections["Results"]
    assert "Direction: first level minus second level (a vs b)" in s1
    assert "Direction: first level minus second level (a vs b)" in s2      # g_rev: a is the relabelled b
    assert rep.fmt_number(e1) in s1 and rep.fmt_number(e2) in s2


def test_regression_and_count_text_vs_statsmodels(r_session, tmp_path):
    import statsmodels.api as sm

    rng = np.random.default_rng(5)
    n = 80
    x = rng.normal(0, 1, n).round(4)
    y = (1 + 0.5 * x + rng.normal(0, 1, n)).round(4)
    count = rng.poisson(np.exp(0.3 + 0.4 * x))
    df = pd.DataFrame({"y": y, "x": x, "count": count.astype(float)})
    ds = _load(tmp_path, df)
    ds.set_variable_field("count", "measure", "continuous")
    lm = _run(r_session, ds, "lm", dependent="y", predictors=["x"])
    ols = sm.OLS(y, sm.add_constant(x)).fit()
    text = rep.render(lm, "intermediate", "apa", dataset=ds).sections["Results"]
    for v in (ols.params[1], *ols.conf_int()[1], ols.tvalues[1]):
        assert rep.fmt_number(v) in text, (v, text)
    pois = _run(r_session, ds, "glm_poisson", dependent="count", predictors=["x"])
    ref = sm.GLM(count, sm.add_constant(x), family=sm.families.Poisson()).fit()
    text = rep.render(pois, "advanced", "technical", dataset=ds).sections["Results"]
    lo, hi = np.exp(ref.conf_int()[1])
    for v in (ref.params[1], np.exp(ref.params[1]), lo, hi, ref.tvalues[1]):
        assert rep.fmt_number(v) in text, (v, text)


def _fake(tables, status=Status.OK, messages=None, kind="t_welch"):
    return AnalysisResult(kind=kind, title="Fake", engine=EngineInfo("R", "R 4.x"), script="", inputs={
        "variables": {"dependent": [{"name": "y"}]}, "options": {"conf": 0.95}}, status=status, n_used=10,
        tables=tables, messages=messages or [])


def test_underflowed_p_keeps_its_log_tail_and_is_never_zero():
    r = _fake([Table("Coefficients", ["term", "estimate", "ci_low", "ci_high", "z", "p", "log10_p"],
                     [["x", 3.2, 3.0, 3.4, 40.1, 0.0, -350.25]])], kind="lm")
    for style in rep.STYLES:
        text = rep.render(r, "intermediate", style).sections["Results"]
        assert "p < 1e-300 (log10 p = -350.25)" in text and "p = 0" not in text


def test_failed_fit_is_not_interpreted():
    r = _fake([], status=Status.FAILED, messages=["R error: boom"])
    out = rep.render(r, "advanced", "apa")
    assert "did not complete" in out.sections["Results"] and "boom" in out.sections["Limitations"]
    assert not _numbers(out.sections["Results"].replace("10", "")) - set()      # no numbers besides n requested
    assert "Mathematical foundation" not in out.sections


def test_unavailable_interval_is_named_not_zero():
    r = _fake([Table("Coefficients", ["term", "estimate", "ci_low", "ci_high", "t", "df", "p"],
                     [["x", 1.5, None, None, 2.0, 8.0, 0.08]])], kind="lm")
    out = rep.render(r, "intermediate", "apa")
    assert "CI not available" in out.sections["Results"] and "interval not available" in out.sections["Limitations"]
    assert "[0" not in out.sections["Results"]


def test_every_builder_has_a_card_or_generic_text():
    from statexplore.analysis.builders import SPECS

    for spec in SPECS:
        cid = rep.CARD_OF.get(spec.key)
        if cid:
            assert cid in rep.CARDS, spec.key
    assert len(rep.CARDS) == 68 and rep.CARDS["C01"]["purpose"].startswith("Compare the sample mean")


def test_report_dialog_persists_level_and_style_and_never_runs_r(welch, qtbot, tmp_path):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from statexplore.gui.widgets.report_view import ReportDialog, load_prefs

    res, ds = welch
    s = QSettings(str(tmp_path / "p.ini"), QSettings.IniFormat)
    dlg = ReportDialog(res, None, dataset=ds, settings=s)
    qtbot.addWidget(dlg)
    assert dlg.level.currentData() == "intermediate"                  # the default level
    dlg.level.setCurrentIndex(dlg.level.findData("advanced"))
    dlg.style_box.setCurrentIndex(dlg.style_box.findData("plain"))
    assert load_prefs(s) == ("advanced", "plain")
    dlg.section.setCurrentIndex(dlg.section.findText("Results"))
    dlg.copy()
    assert QApplication.clipboard().text() == dlg.report.sections["Results"]
    out = tmp_path / "r.txt"
    dlg.export(str(out))
    assert out.read_text(encoding="utf-8").startswith("Results\n\n")
    dlg2 = ReportDialog(res, None, dataset=ds, settings=s)
    qtbot.addWidget(dlg2)
    assert (dlg2.level.currentData(), dlg2.style_box.currentData()) == ("advanced", "plain")
