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
