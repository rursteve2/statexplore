"""Alpha.7 workstream S (Visualization Studio): one regression test per correction.

EXT-A6-01  Save plot to project through the REAL button click / shortcut (Qt's clicked(bool) never reaches the name)
D8         Studio dirty flag: plot-metadata-only changes are saved / discarded transparently, per project
EXT-A3-03  historical fitted-line bands without stored covariance: finite, paired, ordered, symmetric on the link
           scale, and withheld (UNVERIFIED) rather than drawn
REQ-06/07/08/09 regressions that are cheap to check here.

GUI tests drive real widgets (qtbot.mouseClick, key presses through the shortcut map); only QInputDialog.getText and
QMessageBox are replaced, so no modal dialog blocks the offscreen run.
"""
from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from statexplore.core.schema import AnalysisResult, Status  # noqa: E402
from statexplore.viz import payload as P  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "a7"


def _load(tmp_path, df, name="d.csv"):
    from statexplore.core.importers import import_file

    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous" and v != "g":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


@pytest.fixture
def data(tmp_path):
    rng = np.random.default_rng(11)
    n = 120
    df = pd.DataFrame({"x": rng.normal(size=n).round(5), "g": rng.choice(["a", "b", "c"], n)})
    df["y"] = (df.x + (df.g == "b") + rng.normal(size=n)).round(5)
    return df, _load(tmp_path, df)


def _run(r_session, ds, key, opts=None, **vars_):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: v if isinstance(v, list) else [v] for k, v in vars_.items()},
                          opts or {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    assert res.values["plot_data"]["status"] == "ok", res.values["plot_data"]
    return res


class _Dialogs:
    """Records every QInputDialog.getText / QMessageBox call; answers come from a queue."""

    def __init__(self, monkeypatch):
        from PySide6.QtWidgets import QInputDialog, QMessageBox

        self.names: list = []
        self.asked: list[str] = []
        self.boxes: list[tuple[str, str]] = []
        self.answers: list = []

        def get_text(parent, title, label, *a, **k):
            self.asked.append(title)
            return self.names.pop(0) if self.names else ("", False)

        def box(kind):
            def f(parent, title, text, *a, **k):
                self.boxes.append((kind, text))
                return self.answers.pop(0) if self.answers else QMessageBox.Ok
            return staticmethod(f)

        monkeypatch.setattr(QInputDialog, "getText", staticmethod(get_text))
        for kind in ("information", "warning", "question", "critical"):
            monkeypatch.setattr(QMessageBox, kind, box(kind))


def _shown_page(qtbot, st):
    from statexplore.gui.pages.studio import StudioPage

    page = StudioPage(st)
    qtbot.addWidget(page)
    page.show()
    qtbot.waitExposed(page)
    page.activateWindow()
    return page


def _draw(qtbot, page):
    page.generate()
    qtbot.waitUntil(lambda: bool(page.last) and page.last.get("folder") == page._workdir / f"g{page.generation}",
                    timeout=120000)
    qtbot.waitUntil(page.save_btn.isEnabled, timeout=5000)


def _bar(page):
    page.mode.setCurrentIndex(page.mode.findData("raw"))
    page.ptype.setCurrentIndex(page.ptype.findData("bar"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))


def _key(qtbot, w, key, mods):
    from PySide6.QtCore import Qt

    w.setFocus(Qt.OtherFocusReason)
    qtbot.keyClick(w, key, mods)
    qtbot.wait(20)


# ==== EXT-A6-01: Save plot to project through the actual button and shortcut ===========================================

@pytest.mark.r
def test_ext_a6_01_save_button_click_and_shortcut_open_the_name_dialog_and_save(qtbot, data, monkeypatch):
    from PySide6.QtCore import Qt

    from statexplore.core.project import Project
    from statexplore.gui.state import AppState

    _, ds = data
    st = AppState()
    st.set_project(Project(ds))
    dlg = _Dialogs(monkeypatch)
    page = _shown_page(qtbot, st)
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("recent"))
    _bar(page)
    _draw(qtbot, page)
    saved = lambda: st.project.settings.get("viz", {}).get("saved", [])  # noqa: E731
    # the real click: Qt emits clicked(False); before alpha.7 it reached save_plot(name=False) -> no dialog, no entry
    dlg.names.append(("counts by group", True))
    qtbot.mouseClick(page.save_btn, Qt.LeftButton)
    assert dlg.asked == ["Save plot"], "the button click did not open the naming dialog"
    assert [r["name"] for r in saved()] == ["counts by group"]
    assert page.saved_filter.currentData() == "saved" and page.saved.count() == 1          # list updated at once
    assert "counts by group" in page.saved.item(0).text() and page.saved.currentRow() == 0
    assert "Saved" in page.status.text() and "counts by group" in page.status.text()      # visible success
    assert st.dirty
    # the keyboard shortcut (through the shortcut map, not a direct call)
    dlg.names.append(("second", True))
    _key(qtbot, page.gen_btn, Qt.Key_S, Qt.ControlModifier | Qt.ShiftModifier)
    assert dlg.asked == ["Save plot"] * 2 and [r["name"] for r in saved()] == ["counts by group", "second"]
    assert page.saved.count() == 2
    # cancel: nothing saved, said so
    dlg.names.append(("ignored", False))
    qtbot.mouseClick(page.save_btn, Qt.LeftButton)
    assert len(saved()) == 2 and "cancel" in page.status.text().lower()
    # blank name: refused visibly, nothing saved
    dlg.names.append(("   ", True))
    qtbot.mouseClick(page.save_btn, Qt.LeftButton)
    assert len(saved()) == 2 and dlg.boxes and dlg.boxes[-1][0] == "warning" and "name" in dlg.boxes[-1][1].lower()
    # programmatic named save is kept (no dialog)
    n_asked = len(dlg.asked)
    page.save_plot("named")
    assert len(dlg.asked) == n_asked and saved()[-1]["name"] == "named"
    with pytest.raises(TypeError):
        page.save_plot(False)                       # a stray signal argument is a programming error, never a name
    # a failed save is visible and changes nothing (lists, dirty flag)
    st.dirty = False
    before = copy.deepcopy(saved())
    monkeypatch.setattr(page, "_record", lambda name: (_ for _ in ()).throw(RuntimeError("disk on fire")))
    dlg.names.append(("x", True))
    qtbot.mouseClick(page.save_btn, Qt.LeftButton)
    assert saved() == before and not st.dirty and "disk on fire" in dlg.boxes[-1][1]
    page.cleanup()
    st.cleanup()


def test_ext_a6_01_no_clicked_signal_reaches_an_optional_parameter():
    """Static audit of the bug class: a button's clicked(bool) connected straight to a method whose first parameter is
    optional passes `checked` into it. Every such connection in the GUI must go through an adapter."""
    import ast

    root = Path(__file__).parents[1] / "src" / "statexplore" / "gui"
    found = []
    for f in root.rglob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        methods = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for b in node.body:
                    if isinstance(b, ast.FunctionDef):
                        methods.setdefault(b.name, []).append(b)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "connect" \
                    and isinstance(node.func.value, ast.Attribute) and node.func.value.attr in ("clicked", "triggered") \
                    and node.args and isinstance(node.args[0], ast.Attribute) \
                    and isinstance(node.args[0].value, ast.Name) and node.args[0].value.id == "self":
                for m in methods.get(node.args[0].attr, []):
                    if m.args.args[1:] and m.args.defaults:
                        found.append(f"{f.name}:{node.lineno} -> {node.args[0].attr}")
    assert found == [], found


# ---- a real MainWindow (lifetime owned here: lessons "pytest-qt closes addWidget widgets before teardown") -------------

@pytest.fixture
def windows(qtbot):
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    made = []

    def make():
        w = MainWindow(AppState())
        w.resize(1536, 864)
        w.show()
        qtbot.waitExposed(w)
        made.append(w)
        return w

    yield make
    for w in made:
        w.state.dirty = False
        w.pages["Visualization Studio"].cleanup()
        w.state.shutdown_r()
        w.close()


def _studio(w, qtbot):
    from statexplore.gui.main_window import SECTIONS

    w.sidebar.setCurrentRow(SECTIONS.index("Visualization Studio"))
    qtbot.wait(30)
    page = w.pages["Visualization Studio"]
    page.activateWindow()
    return page


def _no_refit(monkeypatch):
    """Any model fit or prediction-grid computation from here on fails the test."""
    import statexplore.analysis.framework as F
    import statexplore.viz.predict as PR

    def boom(*a, **k):
        raise AssertionError("an implicit model fit / grid computation was started")

    monkeypatch.setattr(F, "run_analysis", boom)
    monkeypatch.setattr(PR, "build", boom)


def _select(page, name):
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("saved"))
    rows = [page.saved.item(i).text() for i in range(page.saved.count())]
    i = next(i for i, t in enumerate(rows) if name in t)
    page.saved.setCurrentRow(i)
    return i


@pytest.mark.r
def test_ext_a6_01_favourites_keyboard_recent_and_restart_restore_the_saved_plot(qtbot, windows, data, tmp_path,
                                                                                 monkeypatch):
    from PySide6.QtCore import Qt

    from statexplore.core.project import Project

    _, ds = data
    dlg = _Dialogs(monkeypatch)
    w = windows()
    st = w.state
    st.set_project(Project(ds))
    path = tmp_path / "a.sxp"
    assert w._save_to(path)
    res = _run(st.r_session(), ds, "lm", dependent="y", predictors="x")
    st.add_result(res, {})
    assert w._save_to(path) and not st.dirty
    page = _studio(w, qtbot)
    # a fitted panel of the stored result (no refit) and a raw plot, both saved through the real button
    page.mode.setCurrentIndex(page.mode.findData("result"))
    page.result_combo.setCurrentIndex(page.result_combo.findData(res.id))
    page.panel_combo.setCurrentIndex(next(i for i in range(page.panel_combo.count())
                                          if page.panel_combo.itemText(i).startswith("Fitted relationship")))
    _draw(qtbot, page)
    fit_pid = page.last["payload"].payload_id
    dlg.names.append(("fit line", True))
    qtbot.mouseClick(page.save_btn, Qt.LeftButton)
    _bar(page)
    _draw(qtbot, page)
    bar_pid = page.last["payload"].payload_id
    dlg.names += [("bars", True), ("scratch", True)]
    qtbot.mouseClick(page.save_btn, Qt.LeftButton)
    qtbot.mouseClick(page.save_btn, Qt.LeftButton)
    saved = st.project.settings["viz"]["saved"]
    assert [r["name"] for r in saved] == ["fit line", "bars", "scratch"] and page.saved.count() == 3
    assert st.plot_metadata_only                                     # decision 8: only the plot list changed
    # favourite / unfavourite by button and by Ctrl+D (on the list)
    _select(page, "fit line")
    qtbot.mouseClick(page.fav_btn, Qt.LeftButton)
    assert saved[0]["favourite"] is True and page.saved.item(0).text().startswith("★")
    _select(page, "bars")
    _key(qtbot, page.saved, Qt.Key_D, Qt.ControlModifier)
    assert saved[1]["favourite"] is True
    _key(qtbot, page.saved, Qt.Key_D, Qt.ControlModifier)
    assert not saved[1]["favourite"]
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("favourites"))
    assert page.saved.count() == 1 and "fit line" in page.saved.item(0).text()
    # Delete removes the selected plot
    _select(page, "scratch")
    _key(qtbot, page.saved, Qt.Key_Delete, Qt.NoModifier)
    assert [r["name"] for r in saved] == ["fit line", "bars"]
    # recent retrieval: Enter on a recent row opens (redraws) that plot
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("recent"))
    recent = st.project.settings["viz"]["recent"]
    assert [r["payload_id"] for r in recent[:2]] == [bar_pid, fit_pid]
    page.saved.setCurrentRow(1)
    _key(qtbot, page.saved, Qt.Key_Return, Qt.NoModifier)
    qtbot.waitUntil(lambda: bool(page.last) and page.last["payload"].payload_id == fit_pid, timeout=120000)
    # privacy: the saved records hold settings and identities only (no paths, no row values)
    blob = json.dumps(st.project.settings["viz"])
    assert str(tmp_path) not in blob and str(tmp_path).replace("\\", "/") not in blob
    for token in ("Users", os.environ.get("USERNAME") or "\0", os.environ.get("COMPUTERNAME") or "\0"):
        assert token not in blob, token
    assert not any(repr(float(v)) in blob for v in data[0]["y"][:20])
    allowed = {"schema", "name", "mode", "engine", "engine_b", "overrides", "payload_id", "created", "raw_spec",
               "result_id", "panel", "grid", "models", "favourite"}
    assert all(set(r) <= allowed for r in saved + recent)
    assert w._save_to(path) and not st.dirty
    n_results = [r.id for r in st.project.results]
    # "restart": a fresh MainWindow opens the saved project; nothing is refitted
    _no_refit(monkeypatch)
    w2 = windows()
    w2.open_project(str(path))
    assert [r.id for r in w2.state.project.results] == n_results and not w2.state.dirty
    page2 = _studio(w2, qtbot)
    s2 = w2.state.project.settings["viz"]["saved"]
    assert [(r["name"], bool(r.get("favourite"))) for r in s2] == [("fit line", True), ("bars", False)]
    page2.saved_filter.setCurrentIndex(page2.saved_filter.findData("favourites"))
    assert page2.saved.count() == 1 and page2.saved.item(0).text().startswith("★ fit line")
    for name, pid in (("fit line", fit_pid), ("bars", bar_pid)):
        _select(page2, name)
        _key(qtbot, page2.saved, Qt.Key_Return, Qt.NoModifier)
        qtbot.waitUntil(lambda: bool(page2.last) and page2.last["payload"].payload_id == pid, timeout=120000)
        assert page2.snapshot_problem() == ""                       # the exact saved plot, from the current data
    assert [r.id for r in w2.state.project.results] == n_results
    assert not any(k == "information" and "changed since" in t for k, t in dlg.boxes)   # no stale-data warning


# ==== owner decision 8: Studio dirty flag ================================================================================

@pytest.mark.r
def test_d8_plot_metadata_only_changes_prompt_transparently_and_stay_per_project(qtbot, windows, data, tmp_path,
                                                                                monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core.identity import content_id
    from statexplore.core.project import Project
    from statexplore.gui.main_window import PLOT_METADATA_ONLY_PROMPT

    df, ds = data
    dlg = _Dialogs(monkeypatch)
    w = windows()
    st = w.state
    st.set_project(Project(ds))
    a = tmp_path / "a.sxp"
    assert w._save_to(a)
    res = _run(st.r_session(), ds, "lm", dependent="y", predictors="x")
    st.add_result(res, {})
    assert w._save_to(a) and not st.dirty
    page = _studio(w, qtbot)
    _bar(page)
    _draw(qtbot, page)                                    # drawing records a recent plot: plot metadata only
    assert st.dirty and st.plot_metadata_only and w.windowTitle().endswith("*")
    # Cancel keeps everything
    dlg.answers.append(QMessageBox.Cancel)
    assert w._confirm_discard() is False
    assert dlg.boxes[-1] == ("question", PLOT_METADATA_ONLY_PROMPT)
    assert "No data, model fit, sample or result changed" in PLOT_METADATA_ONLY_PROMPT
    assert st.dirty and st.project.settings["viz"]["recent"]
    # Discard drops only the plot list: the file still has the result and no recents
    dlg.answers.append(QMessageBox.Discard)
    assert w._confirm_discard() is True
    _no_refit(monkeypatch)
    pa = Project.open(a)
    assert [r.id for r in pa.results] == [res.id] and not (pa.settings.get("viz") or {}).get("recent")
    # project isolation: another project shows none of A's plots
    df_b = df.assign(y=df.y + 1.0)
    st.set_project(Project(_load(tmp_path, df_b, "b.csv")))
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("recent"))
    assert page.saved.count() == 0 and not st.dirty
    _bar(page)
    _draw(qtbot, page)
    b_recent = [r["payload_id"] for r in st.project.settings["viz"]["recent"]]
    st.dirty = False
    # Save keeps the plot list (and nothing else changes)
    w.open_project(str(a))
    page.saved_filter.setCurrentIndex(page.saved_filter.findData("recent"))
    assert page.saved.count() == 0                         # B's recent plot is not in A
    _bar(page)
    _draw(qtbot, page)
    a_recent = [r["payload_id"] for r in st.project.settings["viz"]["recent"]]
    assert a_recent and not set(a_recent) & set(b_recent)
    dlg.answers.append(QMessageBox.Save)
    assert w._confirm_discard() is True and not st.dirty
    pa2 = Project.open(a)
    assert [r["payload_id"] for r in pa2.settings["viz"]["recent"]] == a_recent
    assert [r.id for r in pa2.results] == [res.id] and content_id(pa2.dataset) == content_id(pa.dataset)
    assert pa2.results[0].to_dict() == pa.results[0].to_dict()          # the result is unchanged by the save
    # an analytical change is NOT reported as plot metadata
    st.mark_plot_metadata_changed()
    st.notify_metadata_changed()
    assert st.dirty and not st.plot_metadata_only
    dlg.answers.append(QMessageBox.Cancel)
    assert w._confirm_discard() is False and dlg.boxes[-1][1] == "Save the current project first?"
    st.dirty = False
    assert not st.dirty and not st.plot_metadata_only


# ==== EXT-A3-03: historical bands without stored covariance ==============================================================

ATA108_ZIP = (Path(__file__).parents[1] / "docs" / "v1.4.0-alpha.3" / "evidence" / "ata"
              / "ATA_Pilot_20261202_191209_bdf75a9c.zip")
ATA108_SHA = "fbe1aeca4294e154333770fed30e6678fadf82e0a061f31f9b0a3e421aa4f957"


def _ata108() -> dict:
    """The GENUINE alpha.3 ATA-108 result (lm_robust HC3, Score ~ Stress), as archived by the accepted pilot run: a
    fitted line with a band, eta, se_link and quantile, but no coefficient covariance in its plot data."""
    import hashlib
    import zipfile

    b = zipfile.ZipFile(ATA108_ZIP).read("cases/ATA-108/raw/result.json")
    assert hashlib.sha256(b).hexdigest() == ATA108_SHA
    d = json.loads(b)
    assert d["kind"] == "lm_robust" and "vcov" not in d["values"]["plot_data"]
    return d


def _verify(d):
    from statexplore.viz.binding import verify_result

    return verify_result(AnalysisResult.from_dict(d))


def test_ext_a3_03_genuine_historical_ata108_stays_readable_with_its_band_withheld_unverified():
    d = _ata108()
    g = d["values"]["plot_data"]["grid"]
    assert g["lo"][0] == pytest.approx(46.20064856, abs=1e-8) and g["fit"][0] == pytest.approx(48.38621272, abs=1e-8)
    res = AnalysisResult.from_dict(copy.deepcopy(d))
    bad, done = _verify(d)
    assert bad == []
    assert any("finite, paired, ordered and symmetric" in c for c in done)
    assert any("WITHHELD" in c and c.startswith("NOT verified") for c in done)
    assert std.BAND_UNVERIFIED in std.band_withheld(res)
    pays = P.fitted_payloads(res)                                    # readable: every panel is still offered
    assert [p.plot_type for p in pays] == ["fitted_scatter", "fitted_scatter", "fitted_line_band", "fitted_forest"]
    lb = pays[2]
    fit = next(ly for ly in lb.layers if ly.id == "fit")
    assert [ly.id for ly in lb.layers] == ["fit"]                              # the band is never drawn ...
    assert fit.rows["y"] == g["fit"]                                            # ... the estimate line is
    pn = next(p for p in std.panels(res) if p["id"] == "fitted_line")
    assert set(pn["lo"]) == {None} and set(pn["hi"]) == {None}                  # Plots window: no band either
    assert P.check(lb) == [] and "UNVERIFIED" in lb.interval
    assert any(n.startswith("Interval band withheld") and std.BAND_UNVERIFIED in n for n in lb.notes)
    assert any(std.BAND_UNVERIFIED in u for u in std.unavailable(res))
    code = std.drawing_code(res)
    assert "interval band NOT drawn" in code and "lines(g$x, g$lo" not in code
    # the result's own tables are untouched (the original record stays readable)
    assert res.to_dict()["tables"] == d["tables"]
    coef = next(p for p in std.panels(res) if p["id"] == "coefficients")
    assert coef["lo"] and None not in coef["lo"]


def _mut(path_vals):
    def f(g):
        for key, i, v in path_vals:
            if i is None:
                g[key] = v
            else:
                g[key][i] = v
    return f


@pytest.mark.parametrize("mutate,why", [
    (lambda g: g["lo"].__setitem__(0, 1048.38621272), "not ordered"),          # the reviewer's edit
    (lambda g: g["hi"].__setitem__(5, g["fit"][5] - 0.1), "not ordered"),
    (lambda g: g["lo"].__setitem__(3, g["lo"][3] + 0.01), "not symmetric"),
    (lambda g: (g["lo"].__setitem__(3, g["lo"][3] - 0.5), g["hi"].__setitem__(3, g["hi"][3] + 0.5)),
     "quantile x standard error"),
    (lambda g: g["lo"].__setitem__(2, None), "unpaired"),
    (lambda g: g["hi"].__setitem__(2, float("nan")), "non-finite"),
    (lambda g: g["lo"].__setitem__(2, float("-inf")), "non-finite"),
    (lambda g: g["hi"].__setitem__(7, True), "non-numeric"),
    (lambda g: g["lo"].__setitem__(1, "46.4"), "non-numeric"),
    (lambda g: g["se_link"].__setitem__(1, -1.0), "negative"),
    (lambda g: g.__setitem__("quantile", 0.5), "quantile"),
    (lambda g: g["lo"].pop(), "one value per grid point"),
    (lambda g: g.pop("eta"), "incomplete"),
    (lambda g: g["eta"].__setitem__(4, g["eta"][4] + 1.0), "inverse link"),
], ids=["reviewer_lo_1048", "hi_below_fit", "lo_shifted", "widened_both", "missing_one_bound", "nan", "minus_inf",
        "bool", "string", "negative_se", "small_quantile", "short_column", "eta_removed", "eta_changed"])
def test_ext_a3_03_impossible_changed_and_missing_bounds_are_refused(mutate, why):
    d = _ata108()
    mutate(d["values"]["plot_data"]["grid"])
    bad, _ = _verify(d)
    assert any(why in b for b in bad), bad
    with pytest.raises(P.PayloadError, match="failed verification"):
        P.fitted_payloads(AnalysisResult.from_dict(d))


def test_ext_a3_03_consistent_or_absent_bounds_without_covariance_are_never_drawn():
    """What cannot be refused (a consistent forgery of bounds AND their standard errors, or a pair of absent bounds)
    is still not drawn: without covariance the band is UNVERIFIED and withheld."""
    for change in ("forged", "absent"):
        d = _ata108()
        g = d["values"]["plot_data"]["grid"]
        if change == "forged":
            g["se_link"][3] *= 2
            g["lo"][3] = g["eta"][3] - g["quantile"] * g["se_link"][3]
            g["hi"][3] = g["eta"][3] + g["quantile"] * g["se_link"][3]
        else:
            g["lo"][3] = g["hi"][3] = None
        assert _verify(d)[0] == []
        lb = next(p for p in P.fitted_payloads(AnalysisResult.from_dict(d)) if p.plot_type == "fitted_line_band")
        assert [ly.id for ly in lb.layers] == ["fit"], change


def test_ext_a3_03_unverified_longitudinal_band_must_be_paired_and_is_withheld():
    from statexplore.core.schema import EngineInfo

    pd_ = {"status": "ok", "kind": "longitudinal", "conf": 0.95, "link": "identity", "family": "gaussian",
           "observed": "omitted", "traj": {"series": ["all"] * 3, "x": [0.0, 1.0, 2.0], "fit": [1.0, 2.0, 3.0],
                                           "lo": [0.5, None, 2.5], "hi": [1.5, 2.5, 3.5]}}
    res = AnalysisResult(kind="mixed_model", title="old", engine=EngineInfo("R", ""), script="", inputs={},
                         values={"plot_data": pd_}, n_used=3)
    bad, done = [], []
    std._verify_longitudinal(res, pd_, bad, done)
    assert any("unpaired" in b for b in bad)
    pd_["traj"]["lo"][1] = 1.5
    bad, done = [], []
    std._verify_longitudinal(res, pd_, bad, done)
    assert bad == [] and any("WITHHELD" in c for c in done)
    pn = std.panels(res)[0]
    assert std.BAND_UNVERIFIED in pn["band_withheld"] and pn["series"][0]["lo"] == [None] * 3
    assert pn["series"][0]["y"] == [1.0, 2.0, 3.0]


@pytest.fixture
def glm_data(tmp_path):
    rng = np.random.default_rng(7)
    n = 160
    x = rng.normal(size=n).round(4)
    t = rng.uniform(1, 4, n).round(3)
    df = pd.DataFrame({"x": x, "t": t, "ev": (rng.uniform(size=n) < 1 / (1 + np.exp(-(0.3 + 0.9 * x)))).astype(int),
                       "cnt": rng.poisson(np.exp(0.2 + 0.4 * x) * t), "y": (2 + 1.5 * x + rng.normal(size=n)).round(4)})
    ds = _load(tmp_path, df, "glm.csv")
    ds.set_variable_field("ev", "measure", "nominal")
    return ds


@pytest.mark.r
def test_ext_a3_03_current_robust_logit_log_and_exposure_bands_still_verify_and_are_drawn(r_session, glm_data):
    fits = {"robust HC3": _run(r_session, glm_data, "lm_robust", {"hc_type": "HC3"}, dependent="y", predictors="x"),
            "logistic": _run(r_session, glm_data, "logistic", dependent="ev", predictors="x"),
            "poisson exposure": _run(r_session, glm_data, "glm_poisson", dependent="cnt", predictors="x", exposure="t")}
    for name, res in fits.items():
        pd_ = res.values["plot_data"]
        assert pd_["vcov"] is not None and std.band_withheld(res) == "", name
        bad, _ = _verify(res.to_dict())
        assert bad == [], (name, bad)
        lb = next(p for p in P.fitted_payloads(res) if p.plot_type == "fitted_line_band")
        band = next(ly for ly in lb.layers if ly.id == "band")
        assert None not in band.rows["lo"] and band.rows["lo"] == pd_["grid"]["lo"], name
        # the possibility checks hold for genuine R bands on the identity, logit and log scales ...
        assert std.legacy_band_problems(pd_, pd_["grid"]) == [], name
        # ... and the reviewer-style edit of a CURRENT fit is refused by the covariance recomputation
        d = res.to_dict()
        g = d["values"]["plot_data"]["grid"]
        g["lo"][0] = g["fit"][0] + (g["fit"][0] - g["lo"][0]) * 0.5
        assert _verify(d)[0], name
        mid = std.legacy_band_problems(d["values"]["plot_data"], g)
        assert mid and ("not ordered" in mid[0] or "symmetric" in mid[0]), (name, mid)


# ==== REQ-07 / decision 4 and decision 5 (verify only) =================================================================

def test_req_07_decision_4_fitted_flexplot_refusal_is_class_specific_and_raw_flexplot_is_offered(data):
    from statexplore.viz import engines as E

    av = {"ggplot2": True, "flexplot": E.FLEXPLOT_VERSION}
    seen = set()
    for pt, reason in E.FLEXPLOT_FITTED_REFUSAL.items():
        ok, why = E.compatibility(P.Payload(pt, "fitted", "", {}, {}, []), "flexplot", av)
        assert not ok and reason in why and pt in why                  # explained, per class
        assert E.compatibility(P.Payload(pt, "fitted", "", {}, {}, []), "ggplot2", av)[0]   # qualified alternative
        seen.add(reason)
    assert len(seen) == len(E.FLEXPLOT_FITTED_REFUSAL)                 # one explanation per class, none shared
    _, ds = data
    raw = P.raw_payload(ds, P.RawSpec("scatter", x="x", y="y"))
    assert E.compatibility(raw, "flexplot", av)[0]                     # raw flexplot route preserved


@pytest.mark.r
@pytest.mark.parametrize("eng", ["ggplot2", "base"])
def test_ext_a3_03_withheld_band_draws_the_estimate_line_only_and_verifies(r_worker, tmp_path, eng):
    from statexplore.viz import render as R
    from statexplore.viz import style as S

    lb = next(p for p in P.fitted_payloads(AnalysisResult.from_dict(_ata108())) if p.plot_type == "fitted_line_band")
    s = S.effective(plot={"dpi": 72, "width": 4.0, "height": 3.0})
    out = R.render(r_worker, lb, s, eng, tmp_path / eng)
    assert R.verify_layers(lb, s, out["drawn"]) == []
    assert out["warnings"] == []
    # the same line with a band would be a different drawing: a forged extra ribbon is refused by layer verification
    forged = copy.deepcopy(lb)
    fit = forged.layers[0]
    forged.layers.insert(0, P.Layer("band", "ribbon", "model", "x", {"x": list(fit.rows["x"]), "lo": [v - 1 for v in
                                                                      fit.rows["y"]], "hi": [v + 1 for v in fit.rows["y"]]}))
    assert R.verify_layers(lb, s, R.render(r_worker, forged, s, eng, tmp_path / (eng + "f"))["drawn"])


# ==== REQ-08 same-payload renderer comparison and REQ-09 view-only interaction (regression) =============================

@pytest.mark.r
def test_req_08_09_same_payload_comparison_and_view_only_zoom_pan(qtbot, data, monkeypatch):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication

    from statexplore.core.project import Project
    from statexplore.gui.state import AppState

    _, ds = data
    st = AppState()
    st.set_project(Project(ds))
    _Dialogs(monkeypatch)
    page = _shown_page(qtbot, st)
    page.mode.setCurrentIndex(page.mode.findData("compare"))
    page.ptype.setCurrentIndex(page.ptype.findData("scatter"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("x"))
    page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))
    page.engine.setCurrentIndex(page.engine.findData("ggplot2"))
    page.engine_b.setCurrentIndex(page.engine_b.findData("base"))
    _draw(qtbot, page)
    assert [c.engine for c in page.last["choices"]] == ["ggplot2", "base"]       # one payload, two renderers
    assert page.last["problems"] == [[], []] and page.view_b.has_image()
    before = (page.render_calls, page.generation, page.last["payload"].payload_id,
              json.dumps(st.project.settings.get("viz"), sort_keys=True), st.dirty)
    z0 = page.view_a.zoom
    qtbot.mouseClick(next(b for b in page.findChildren(type(page.gen_btn)) if b.text().startswith("Zoom in")),
                     Qt.LeftButton)
    assert page.view_a.zoom > z0
    vp = page.view_a.viewport()
    ev = QWheelEvent(QPointF(20, 20), QPointF(vp.mapToGlobal(QPoint(20, 20))), QPoint(0, 0), QPoint(0, 120),
                     Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(vp, ev)
    _key(qtbot, page.view_a, Qt.Key_Right, Qt.NoModifier)
    _key(qtbot, page.view_a, Qt.Key_0, Qt.NoModifier)
    qtbot.mouseMove(vp, QPoint(40, 40))
    qtbot.wait(50)
    after = (page.render_calls, page.generation, page.last["payload"].payload_id,
             json.dumps(st.project.settings.get("viz"), sort_keys=True), st.dirty)
    assert after == before and page.snapshot_problem() == ""                    # view only: nothing redrawn / saved
    page.cleanup()
    st.cleanup()
