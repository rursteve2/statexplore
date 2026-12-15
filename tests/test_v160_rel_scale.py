"""v1.6.0 workstream B: R09 item screening (PF105 questionnaire data; numpy counting oracle), R10 Scale Development
Assistant (confirmation, versions, no automatic removal, cancel/history, same-sample comparison) and the two new
workspaces through real widgets (offscreen Qt): Reliability (R01-R08 + R09) and Scale Development (R10)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402

from statexplore.analysis import scale_assistant as SA  # noqa: E402
from statexplore.analysis.item_screening import screen  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.refusals import Refused  # noqa: E402

PF105 = Path(__file__).parent / "fixtures" / "v160" / "PF105_scale_scoring" / "data.csv"
PF107 = Path(__file__).parent / "fixtures" / "v160" / "PF107_reliability"
ITEMS = [f"q{j:02d}" for j in range(1, 14)]


def tab(res, name):
    t = [t for t in res.tables if t.name == name][0]
    return pd.DataFrame(t.rows, columns=t.columns)


# ------------------------------------------------------------------------------------------------------- R09

def test_R09_screening_counts_denominators_structural_floor_ceiling_numpy():
    ds = import_file(PF105)
    res = screen(ds, ITEMS, sparse_threshold=5, structural={"q11": [9], "q12": [9]}, reverse_items=["q03", "q07", "q10"])
    raw = pd.read_csv(PF105)
    summ = tab(res, "Item summary").set_index("item")
    counts = tab(res, "Item response counts")
    for it in ITEMS:
        x = raw[it].to_numpy(float)
        struct = (x == 9) if it in ("q11", "q12") else np.zeros(len(x), bool)
        ans = x[~struct & ~np.isnan(x)]
        assert summ.loc[it, "n_rows"] == 240
        assert summ.loc[it, "n_structural"] == struct.sum()                               # EXACT
        assert summ.loc[it, "n_answered"] == len(ans)
        assert summ.loc[it, "n_missing"] == 240 - struct.sum() - len(ans)
        lo, hi = ans.min(), ans.max()                                                      # no declared categories
        assert summ.loc[it, "floor_value"] == lo and summ.loc[it, "floor_n"] == (ans == lo).sum()
        assert summ.loc[it, "ceiling_value"] == hi and summ.loc[it, "ceiling_n"] == (ans == hi).sum()
        assert abs(summ.loc[it, "floor_pct"] - 100 * (ans == lo).sum() / len(ans)) < 1e-12
        c = counts[counts["item"] == it]
        vals, cnt = np.unique(ans, return_counts=True)
        assert list(c["code"].astype(float)) == list(vals) and list(c["count"]) == list(cnt)
        assert set(c["n_answered"]) == {len(ans)}
        assert list(c["flag"]) == ["sparse" if k < 5 else "" for k in cnt]
        assert summ.loc[it, "reverse"] == ("declared reverse" if it in ("q03", "q07", "q10") else "")
    # out-of-range planted values are shown as sparse observed values, never removed or clipped
    q01 = counts[counts["item"] == "q01"]
    assert 6.0 in list(q01["code"].astype(float)) and q01[q01["code"].astype(float) == 6.0]["flag"].iloc[0] == "sparse"
    # inter-item correlations: listwise over answered items, structural treated as not answered; q13 constant -> NA
    X = raw[ITEMS].astype(float).copy()
    X.loc[X["q11"] == 9, "q11"] = np.nan
    X.loc[X["q12"] == 9, "q12"] = np.nan
    X = X.dropna()
    assert res.values["n_listwise"] == len(X)
    cm = tab(res, "Inter-item correlations (listwise)").to_numpy(float)
    want = np.corrcoef(X[ITEMS[:12]].to_numpy(), rowvar=False)
    assert np.allclose(cm[:12, :12], want, atol=1e-12)
    assert np.isnan(cm[12]).all() and np.isnan(cm[:, 12]).all()


def test_R09_declared_categories_including_empty_and_threshold_configurable(tmp_path):
    p = tmp_path / "lik.csv"
    pd.DataFrame({"a": [1, 2, 2, 3, 3, 3, 1, 2], "b": [1, 1, 1, 1, 2, 2, 2, 2]}).to_csv(p, index=False)
    ds = import_file(p)
    for n in ("a", "b"):
        ds.set_variable_field(n, "measure", "ordinal")
        ds.var(n).value_labels = {1.0: "low", 2.0: "mid", 3.0: "high", 4.0: "top"}
    r1 = screen(ds, ["a", "b"], sparse_threshold=3)
    c = tab(r1, "Item response counts")
    a = c[c["item"] == "a"]
    assert list(a["count"]) == [2, 3, 3, 0] and list(a["flag"]) == ["sparse", "", "", "empty"]
    assert set(a["category_source"]) == {"declared"}
    s = tab(r1, "Item summary").set_index("item")
    assert s.loc["a", "ceiling_value"] == 4.0 and s.loc["a", "ceiling_n"] == 0          # declared top category
    assert s.loc["b", "n_empty_categories"] == 2
    r2 = screen(ds, ["a", "b"], sparse_threshold=0)
    assert set(tab(r2, "Item response counts")["flag"]) == {"", "empty"}
    with pytest.raises(ValueError):
        screen(ds, ["a"], reverse_items=["b"])          # a declared reverse item must be screened


# ------------------------------------------------------------------------------------------------------- R10

def test_R10_workflow_requires_confirmation_and_versions_are_immutable():
    a = SA.ScaleAssistant("Wellbeing", ITEMS[:6], ["q03"])
    with pytest.raises(Refused) as ei:
        a.advance()
    assert ei.value.rid == "r10.unconfirmed_step"
    with pytest.raises(Refused):
        a.confirm_step("screening", confirmed=False)
    a.attach("screening", result_id="r1")
    a.confirm_step("screening", confirmed=True)
    assert a.advance() == "factor"
    a.confirm_step("factor", confirmed=True)
    assert a.advance() == "reliability"
    a.confirm_step("reliability", confirmed=True)
    v1 = a.active
    a.propose(ITEMS[:5], "q06 inspected by the user")
    with pytest.raises(Refused) as ei:
        a.confirm_version(confirmed=False)
    assert ei.value.rid == "r10.unconfirmed_step" and a.active is v1
    v2 = a.confirm_version(confirmed=True)
    assert v2.number == 2 and v2.parent == 1 and v1.items == tuple(ITEMS[:6]) and len(a.versions) == 2
    assert not a.steps["reliability"].confirmed                 # later steps need re-confirmation for the new version
    with pytest.raises(Refused):
        a.advance()


def test_R10_no_automatic_removal_and_cancel_keeps_history():
    a = SA.ScaleAssistant("S", ITEMS[:4])
    with pytest.raises(Refused) as ei:
        a.auto_remove(threshold=0.3)
    assert ei.value.rid == "r10.auto_removal"
    assert not hasattr(a, "suggest_removal")
    a.propose(ITEMS[:3], "draft")
    n_hist = len(a.history)
    a.cancel()
    assert a.draft is None and len(a.versions) == 1 and len(a.history) == n_hist + 1
    with pytest.raises(Refused):
        a.propose(ITEMS[:1], "too few")


def test_R10_payload_roundtrip_digest_and_newer_payload_refused():
    a = SA.ScaleAssistant("S", ITEMS[:4], ["q03"])
    a.propose(ITEMS[:3], "user choice")
    a.confirm_version(confirmed=True)
    d = a.to_dict()
    b = SA.ScaleAssistant.from_dict(d)
    assert [v.digest for v in b.versions] == [v.digest for v in a.versions] and b.history == a.history
    bad = dict(d, versions=[dict(d["versions"][0], items=["q01"])] + d["versions"][1:])
    with pytest.raises(ValueError):
        SA.ScaleAssistant.from_dict(bad)
    with pytest.raises(ValueError):
        SA.ScaleAssistant.from_dict(dict(d, payload="sx-scale-dev/2"))


def test_R10_compare_same_sample_request_and_different_samples_refused():
    a = SA.ScaleAssistant("S", ITEMS[:6])
    a.propose(ITEMS[:5], "user choice")
    a.confirm_version(confirmed=True)
    req = a.comparison_request(1, 2)
    assert req["key"] == "rel_compare" and req["vars"]["items"] == ITEMS[:6]
    assert req["opts"]["version_a"] == "1, 2, 3, 4, 5, 6" and req["opts"]["version_b"] == "1, 2, 3, 4, 5"
    assert req["opts"]["sample_rule"] == "same_sample"

    class R:
        def __init__(self, n):
            self.n_used, self.id, self.values = n, f"r{n}", {"sample_flow": {"n": n}}
    out = SA.ScaleAssistant.compare_results(R(100), R(90))
    assert not out["same_sample"] and out["refusal"]["id"] == "r08.compare.different_samples"
    assert "Descriptive" in out["label"]
    assert SA.ScaleAssistant.compare_results(R(100), R(100))["same_sample"]


# ------------------------------------------------------------------------------------------------------- GUI

@pytest.fixture
def window(qtbot, tmp_path):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    yield w
    w.state.wait_idle(120000)
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def _open(window, path):
    from statexplore.core.project import Project

    window.state.set_project(Project(import_file(path)))


def test_R01_R08_reliability_workspace_runs_and_shows_refusals(window, qtbot):
    from statexplore.gui.main_window import SECTIONS

    assert SECTIONS.index("Reliability") > SECTIONS.index("Analysis Builder")   # anchored after it (other v1.6 pages share the anchor)
    _open(window, PF107 / "cong50.csv")
    page = window.pages["Reliability"]
    assert page.route.count() == 7
    page.items.set_selected([f"c{j}" for j in range(1, 7)])
    page.route.setCurrentIndex(page.route.findData("rel_alpha"))
    page.option_widgets["sample_rule"].setCurrentIndex(page.option_widgets["sample_rule"].findData("pairwise"))
    page._run()
    assert "r01.alpha.pairwise" in page.output.toPlainText() and not page.note.isHidden()
    assert "r01.alpha.pairwise" in page.note.text()
    page.option_widgets["sample_rule"].setCurrentIndex(0)
    page.option_widgets["ci"].setCurrentIndex(page.option_widgets["ci"].findData("feldt"))
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    assert page.current.kind == "rel_alpha" and page.note.isHidden()
    assert "Reliability coefficients" in page.output.toPlainText()
    page._screen()
    assert page.current.kind == "item_screening" and "Item response counts" in page.output.toPlainText()
    # an R-side refusal (constant total) is shown with id and alternative, nothing computed
    _open(window, PF107 / "zerotot.csv")
    page.items.set_selected(["z1", "z2"])
    page.option_widgets["ci"].setCurrentIndex(page.option_widgets["ci"].findData("none"))
    page.current = None
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    assert "r01.alpha.zero_total_variance" in page.output.toPlainText()
    assert "Supported alternative" in page.output.toPlainText()


def test_R10_scale_development_workspace_confirmation_flow(window, qtbot):
    _open(window, PF105)
    page = window.pages["Scale Development"].assistant_page   # R10 tab of the integrated workspace
    page.pool.set_selected(ITEMS[:6])
    page.reverse.set_selected(["q03"])
    page._start()
    a = page.assistant
    assert a is not None and a.active.reverse_items == ("q03",)
    page._next()                                                    # not confirmed -> refused, visible id
    assert "r10.unconfirmed_step" in page.note.text() and a.current == "screening"
    page._diagnostics()
    assert "Item response counts" in page.output.toPlainText()
    page.confirm_chk.setChecked(True)
    page._confirm_step()
    page._next()
    assert a.current == "factor"
    page.keep.set_selected(ITEMS[:5])
    page.reason.setText("q06 reviewed by the user")
    page._propose()
    page._confirm_version()                                         # confirmation box not ticked -> refused
    assert len(a.versions) == 1 and "r10.unconfirmed_step" in page.note.text()
    page.version_chk.setChecked(True)
    page._confirm_version()
    assert len(a.versions) == 2 and page.versions.count() == 2
    page._cancel()
    assert len(a.versions) == 2
