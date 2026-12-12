"""v1.5.0 A08 (defect F140-AUD-T01): a control disabled because something is refused / unavailable shows a VISIBLE reason
with a STABLE capability id next to it (not a tooltip only), keyboard reachable and named for assistive technology; the
reason is cleared on every state change (control enabled again, new result / selection, project switch, cleared output,
set_run(None)), and a disabled control is never triggered by click or keyboard.

Every check drives real widgets of a SHOWN top-level (offscreen Qt): real buttons (`click()`), combo boxes, real
`AppState.set_project` switches, real completions of the page's own request (a deferred `run_r` decides when it
completes; R computes the real survey / screening results). Synthetic data only.

The checks only look for visible text "[<ID>]" (no import of the new helper), so the same file runs against the exact
v1.4.0 source (red run): there the refusal reasons exist only as tooltips.
"""
from __future__ import annotations

import copy
import os
import re
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton, QWidget  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status  # noqa: E402
from statexplore.gui.state import AppState  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "src" / "statexplore"


# ---- data and harness -------------------------------------------------------------------------------------------------
def _frame(shift: float = 0.0) -> pd.DataFrame:
    rng = np.random.default_rng(11)
    n_id, n_t = 12, 3
    pid = np.repeat(np.arange(1, n_id + 1), n_t)
    t = np.tile(np.arange(n_t), n_id)
    x = rng.normal(size=pid.size).round(4)
    g = np.where(pid % 2 == 0, "a", "b")
    site = np.where(pid <= 6, "s1", "s2")
    w = (1 + rng.uniform(size=pid.size)).round(3)
    y = (10 + 2 * x + 0.5 * t + rng.normal(size=pid.size)).round(4) + shift
    return pd.DataFrame({"pid": pid, "t": t, "g": g, "site": site, "x": x, "w": w, "y": y})


def _project(tmp_path, folder: str, shift: float = 0.0) -> Project:
    d = tmp_path / folder
    d.mkdir(exist_ok=True)
    p = d / "data.csv"
    _frame(shift).to_csv(p, index=False)
    return Project(import_file(p))


class Deferred:
    """`run_r` that queues the page's own requests; the test decides when (and in which project) each completes."""

    def __init__(self, st: AppState, session=None):
        self.jobs: list = []
        self.session = session
        st.run_r = self.run_r

    def run_r(self, fn, done, err) -> None:
        self.jobs.append((fn, done, err))

    def compute(self, i: int = -1):
        return self.jobs[i][0](self.session)

    def complete(self, out, i: int = -1) -> None:
        self.jobs.pop(i)[1](out)


@pytest.fixture(autouse=True)
def _boxes(monkeypatch):
    seen: list = []
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, staticmethod(lambda *a, k=kind, **kw: seen.append((k, a[1:3]))))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    return seen


def _fake(kind: str = "a08_fake", title: str = "only-in-A result", **kw) -> AnalysisResult:
    return AnalysisResult(kind=kind, title=title, engine=EngineInfo("R", "R"), script="x <- 1\n", inputs={}, **kw)


def _show(qtbot, w: QWidget, size=(1500, 1000)) -> None:
    w.resize(*size)
    w.show()
    qtbot.waitExposed(w)
    w.activateWindow()
    qtbot.waitUntil(lambda: w.isActiveWindow(), timeout=5000)


def _visible(top: QWidget, ref_id: str) -> list[QLabel]:
    return [w for w in top.findChildren(QLabel) if w.isVisible() and f"[{ref_id}]" in w.text()]


def _assert_refusal(qtbot, top: QWidget, ref_id: str, reason: str, controls) -> QLabel:
    """The refusal of `controls` is on screen next to them: a visible label with the id and the human reason, keyboard
    reachable (Tab), named; every refused control is disabled and carries the reason in its accessible description."""
    shown = _visible(top, ref_id)
    assert shown, f"no visible text states [{ref_id}]"
    lab = shown[0]
    assert reason in lab.text(), lab.text()
    txt = lab.text().split(f"[{ref_id}]")[0]
    assert len(txt.split(":", 1)[-1].strip()) >= 15, lab.text()        # a human reason, not just the id
    assert lab.accessibleName() and f"[{ref_id}]" in lab.accessibleDescription()
    for c in controls:
        assert not c.isEnabled()
        assert c.accessibleName() and f"[{ref_id}]" in c.accessibleDescription(), (c, c.accessibleDescription())
    _keyboard_reaches(qtbot, top, lab)
    return lab


def _keyboard_reaches(qtbot, top: QWidget, lab: QLabel) -> None:
    """Tab navigation reaches the label: it accepts Tab focus, is in the window's focus chain, and a real Tab key press
    from the preceding tab stop puts the keyboard focus on it."""
    assert lab.focusPolicy() & Qt.TabFocus, "the reason is not a Tab stop"
    w, steps = lab.window(), 0
    while steps < 20000:
        w = w.nextInFocusChain()
        steps += 1
        if w is lab or w is lab.window():
            break
    assert w is lab, "the reason is not in the window's focus chain"
    prev = lab.previousInFocusChain()
    while prev is not lab.window() and not (prev.isVisible() and prev.isEnabled() and prev.focusPolicy() & Qt.TabFocus):
        prev = prev.previousInFocusChain()
    win = lab.window()
    win.activateWindow()
    qtbot.waitUntil(lambda: win.isActiveWindow(), timeout=5000)
    prev.setFocus(Qt.TabFocusReason)
    def on_prev() -> bool:
        fw = QApplication.focusWidget()
        return fw is not None and (fw is prev or prev.isAncestorOf(fw) or fw.isAncestorOf(prev) or fw.focusProxy() is prev)

    try:
        qtbot.waitUntil(on_prev, timeout=3000)
    except Exception:
        raise AssertionError(f"focus not on the preceding tab stop {prev!r} ({prev.isVisible()}, "
                             f"{prev.isEnabled()}); focus: {QApplication.focusWidget()!r}") from None
    # Tab delivered to the window = the window's Tab navigation (focusNextPrevChild); a table or text view that is the
    # preceding stop would use the Tab key for its own cells (Ctrl+Tab leaves it), which is not what is tested here
    QTest.keyClick(win, Qt.Key_Tab)
    assert QApplication.focusWidget() is lab, (QApplication.focusWidget(), prev, lab.text())


def _none_visible(top: QWidget, ref_id: str) -> None:
    assert _visible(top, ref_id) == [], [w.text() for w in _visible(top, ref_id)]


def _desc_clean(ctrl, ref_id: str) -> None:
    assert f"[{ref_id}]" not in ctrl.accessibleDescription()


# ---- the single authority ---------------------------------------------------------------------------------------------
def test_A08_ids_are_declared_once_in_the_registry_and_used_from_there():
    from statexplore.core import registry as R

    ids = R.UI_REFUSALS
    assert ids and all(re.fullmatch(r"UI-[A-Z0-9-]+", k) and v for k, v in ids.items())
    assert R.ui_refusal("UI-STUDIO-ROUTE")
    with pytest.raises(R.RegistryError):
        R.ui_refusal("UI-NOT-DECLARED")
    used = set()
    for p in (SRC / "gui").rglob("*.py"):
        used |= set(re.findall(r"\"(UI-[A-Z0-9-]+)\"", p.read_text(encoding="utf-8")))
    assert used and used <= set(ids), sorted(used - set(ids))       # no page invents an id of its own
    # every declared id is in use (no orphan ids)
    assert set(ids) <= used, sorted(set(ids) - used)


# ---- Analysis Builder (result actions) --------------------------------------------------------------------------------
def test_A08_builder_result_actions_show_ids_and_keyboard_runs_no_refused_action(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.gui.pages.analysis_builder import AnalysisBuilderPage

    st = AppState()
    st.settings = QSettings(str(tmp_path / "prefs.ini"), QSettings.IniFormat)
    d = Deferred(st)
    page = AnalysisBuilderPage(st)
    qtbot.addWidget(page)
    st.set_project(_project(tmp_path, "a"))
    _show(qtbot, page)
    _assert_refusal(qtbot, page, "UI-RESULT-EMPTY", "no result yet", [page.copy_btn, page.tables_btn])
    items = [page.tree.topLevelItem(i).child(j) for i in range(page.tree.topLevelItemCount())
             for j in range(page.tree.topLevelItem(i).childCount())]
    page.tree.setCurrentItem(next(it for it in items if it.data(0, Qt.UserRole) == "t_welch"))
    page.slot_widgets["dependent"].combo.setCurrentIndex(page.slot_widgets["dependent"].combo.findData("y"))
    page.slot_widgets["group"].combo.setCurrentIndex(page.slot_widgets["group"].combo.findData("g"))
    page.run_btn.click()
    assert len(d.jobs) == 1
    d.complete((_fake("t_welch", "failed welch", status=Status.FAILED, tables=[]), {}))
    assert page.current is not None and page.code_btn.isEnabled()
    lab = _assert_refusal(qtbot, page, "UI-RESULT-TABLES", "no tables (status FAILED)", [page.copy_btn, page.tables_btn])
    assert "Copy tables" in lab.text()
    _assert_refusal(qtbot, page, "UI-RESULT-COMPARE", "did not complete", [page.compare_btn])
    _none_visible(page, "UI-RESULT-EMPTY")
    # keyboard: the disabled Copy (Ctrl+Shift+C) and Tables (Ctrl+T) do nothing
    QApplication.clipboard().setText("untouched")
    page.tree.setFocus()
    QTest.keyClick(page.tree, Qt.Key_C, Qt.ControlModifier | Qt.ShiftModifier)
    QTest.keyClick(page.tree, Qt.Key_T, Qt.ControlModifier)
    page.copy_btn.click()
    assert QApplication.clipboard().text() == "untouched"
    assert getattr(page, "tables_dialog", None) is None
    # a real project switch withdraws the result: only the empty-state line remains
    st.set_project(_project(tmp_path, "b", 100.0))
    for rid in ("UI-RESULT-TABLES", "UI-RESULT-COMPARE"):
        _none_visible(page, rid)
        _desc_clean(page.copy_btn, rid)
    assert _visible(page, "UI-RESULT-EMPTY")


# ---- EDA / Code dialog ------------------------------------------------------------------------------------------------
def _full_tab(dlg):
    """v1.5 R01: the exact code views (and the bundle button) live on the 'Full reproducibility code' tab."""
    from statexplore.gui.edu_code_panel import TAB_FULL
    tabs = dlg.code_tabs
    tabs.setCurrentIndex([tabs.tabText(i) for i in range(tabs.count())].index(TAB_FULL))


def test_A08_code_dialog_bundle_and_view_refusals_are_visible_with_ids(qtbot, tmp_path):
    from statexplore.core.schema import Table
    from statexplore.gui.pages.eda import CodeDialog

    ds = _project(tmp_path, "a").dataset
    comp = _fake("approach_comparison", "comparison", status=Status.OK, tables=[Table("T", ["a"], [[1.0]])])
    dlg = CodeDialog(comp, None, dataset=ds)
    qtbot.addWidget(dlg)
    _show(qtbot, dlg, (900, 700))
    _full_tab(dlg)
    lab = _assert_refusal(qtbot, dlg, "UI-CODE-BUNDLE", "runs no R code of its own", [dlg._save_btn])
    assert dlg._save_btn.toolTip()                                      # the tooltip stays (kit / tests read it)
    QTest.keyClick(dlg._save_btn, Qt.Key_Space)                         # disabled: no bundle dialog / no write
    dlg._save_btn.click()
    assert not list(tmp_path.glob("**/manifest*"))
    # an ordinary result: no refusal for the exact view; another view refuses the bundle (its own id); back: cleared
    res = _fake("t_welch", "welch", status=Status.OK, tables=[Table("T", ["a"], [[1.0]])])
    res.script = "sx_x <- c(1, 2)\nstats::t.test(sx_x)\n"
    dlg2 = CodeDialog(res, None, dataset=ds)
    qtbot.addWidget(dlg2)
    _show(qtbot, dlg2, (900, 700))
    _full_tab(dlg2)
    assert dlg2._save_btn.isEnabled()
    for rid in ("UI-CODE-BUNDLE", "UI-CODE-BUNDLE-VIEW", "UI-CODE-VIEW"):
        _none_visible(dlg2, rid)
    edu = dlg2.mode.findData("educational")
    dlg2.mode.setCurrentIndex(edu)
    _assert_refusal(qtbot, dlg2, "UI-CODE-BUNDLE-VIEW", "Exact or Visualization view", [dlg2._save_btn])
    sens = dlg2.mode.findData("sensitivity")                            # a view that does not apply
    dlg2.mode.setCurrentIndex(sens)
    _assert_refusal(qtbot, dlg2, "UI-CODE-VIEW", "alternative fits", [dlg2.copy_btn, dlg2.export_btn])
    assert dlg2.view_note.text().startswith("Not available: ")
    _none_visible(dlg2, "UI-CODE-BUNDLE-VIEW")
    dlg2.mode.setCurrentIndex(dlg2.mode.findData("complete"))
    for rid in ("UI-CODE-BUNDLE", "UI-CODE-BUNDLE-VIEW", "UI-CODE-VIEW"):
        _none_visible(dlg2, rid)
        _desc_clean(dlg2._save_btn, rid)
        _desc_clean(dlg2.copy_btn, rid)
    assert dlg2._save_btn.isEnabled() and dlg2.copy_btn.isEnabled()


# ---- Mixed ------------------------------------------------------------------------------------------------------------
def test_A08_mixed_plots_and_approach_refusals_visible_and_cleared_on_switch(qtbot, tmp_path):
    from statexplore.analysis.mixed import MixedSpec
    from statexplore.gui.pages.mixed import MixedPage

    st = AppState()
    d = Deferred(st)
    page = MixedPage(st)
    qtbot.addWidget(page)
    st.set_project(_project(tmp_path, "a"))
    _show(qtbot, page)
    _none_visible(page, "UI-MIXED-COMPARE")                             # no fit yet: the empty state, not a refusal
    st.show_in_mixed.emit(MixedSpec(outcome="y", id="pid", time="t", predictors=["x"]))
    assert len(d.jobs) == 1
    d.complete((_fake(), {}))
    assert page.current is not None
    _assert_refusal(qtbot, page, "UI-MIXED-COMPARE", "not a single fitted model", [page.approaches_btn])
    _assert_refusal(qtbot, page, "UI-RESULT-PLOTS", "", [page.plots_btn])
    n = len(d.jobs)
    page.approaches_btn.click()
    page.plots_btn.click()
    assert len(d.jobs) == n and getattr(page, "plots_dialog", None) is None
    st.set_project(_project(tmp_path, "b", 100.0))                     # real switch: the fit and its reasons go
    for rid in ("UI-MIXED-COMPARE", "UI-RESULT-PLOTS"):
        _none_visible(page, rid)
        _desc_clean(page.approaches_btn, rid)
        _desc_clean(page.plots_btn, rid)
    assert not page.approaches_btn.isEnabled()


# ---- Survey / Validation: Studio route ---------------------------------------------------------------------------------
def _survey_setup(page, st):
    page.weight.setCurrentIndex(page.weight.findData("w"))
    page.kind.setCurrentIndex(page.kind.findData("mean"))
    page.var_sel.set_selected(["y"])
    page.run_btn.click()


def _valid_setup(page, st):
    from statexplore.analysis.models import ModelSpec

    if not st.project.models:
        st.add_model(ModelSpec("y", [("x",)], "gaussian", label="m1"))
    page.model.setCurrentIndex(0)
    page.scheme.setCurrentIndex(page.scheme.findData("kfold"))
    next(b for b in page.findChildren(QPushButton) if b.text() == "Cross-validate").click()


@pytest.mark.parametrize("name", ["survey", "validation"])
def test_A08_studio_route_refusal_visible_and_cleared_after_switch(qtbot, tmp_path, name):
    from statexplore.gui.pages.survey import SurveyPage
    from statexplore.gui.pages.validation import ValidationPage

    cls, setup = {"survey": (SurveyPage, _survey_setup), "validation": (ValidationPage, _valid_setup)}[name]
    st = AppState()
    d = Deferred(st)
    page = cls(st)
    qtbot.addWidget(page)
    st.set_project(_project(tmp_path, "a"))
    _show(qtbot, page)
    tip0 = page.studio_btn.toolTip()
    setup(page, st)
    assert len(d.jobs) == 1
    d.complete((_fake(), {}))                                          # a result without any Studio route
    assert page.current is not None and not page.studio_btn.isEnabled()
    _assert_refusal(qtbot, page, "UI-STUDIO-ROUTE", "no Studio route is defined for this result", [page.studio_btn])
    assert "No Studio route" in page.studio_btn.toolTip()              # the tooltip is kept
    shown: list = []
    st.show_in_studio.connect(shown.append)
    page.studio_btn.click()
    QTest.keyClick(page.studio_btn, Qt.Key_Space)
    assert shown == []
    st.set_project(_project(tmp_path, "b", 100.0))                    # real switch: no stale reason / tooltip
    _none_visible(page, "UI-STUDIO-ROUTE")
    _desc_clean(page.studio_btn, "UI-STUDIO-ROUTE")
    assert "No Studio route" not in page.studio_btn.toolTip() and page.studio_btn.toolTip() == tip0


@pytest.mark.r
def test_A08_survey_real_result_with_a_route_shows_no_refusal(qtbot, tmp_path, r_session):
    """Positive control: a real survey mean (R) has a Studio route: enabled, no refusal line."""
    from statexplore.gui.pages.survey import SurveyPage

    st = AppState()
    d = Deferred(st, r_session)
    page = SurveyPage(st)
    qtbot.addWidget(page)
    st.set_project(_project(tmp_path, "a"))
    _show(qtbot, page)
    _survey_setup(page, st)
    d.complete(d.compute())
    assert page.current.kind == "survey" and page.studio_btn.isEnabled()
    _none_visible(page, "UI-STUDIO-ROUTE")
    _desc_clean(page.studio_btn, "UI-STUDIO-ROUTE")


# ---- Screening --------------------------------------------------------------------------------------------------------
@pytest.mark.r
def test_A08_screening_send_refusal_visible_and_cleared(qtbot, tmp_path, r_session):
    from statexplore.gui.pages.screening import ScreeningPage

    st = AppState()
    d = Deferred(st, r_session)
    page = ScreeningPage(st)
    qtbot.addWidget(page)
    st.set_project(_project(tmp_path, "a"))
    _show(qtbot, page)
    tip0 = page.send_btn.toolTip()

    def request():
        page.outcome.setCurrentIndex(page.outcome.findData("y"))
        page.pred_sel.set_selected(["x", "g"])
        assert page._preview()
        page.confirm.setChecked(True)
        page.run_btn.click()
        assert len(d.jobs) == 1

    request()
    good = d.compute()
    assert not __import__("statexplore.analysis.screening", fromlist=["x"]).validate_record(
        good[0].values["screening"])
    bad = copy.deepcopy(good)
    bad[0].values["screening"]["counts"]["valid"] += 1                 # a stored record that is not consistent
    d.complete(bad)
    assert not page.send_btn.isEnabled()
    _assert_refusal(qtbot, page, "UI-SCREEN-SEND", "counts do not match", [page.send_btn])
    sent: list = []
    st.send_to_discovery.connect(sent.append)
    page.send_btn.click()
    QTest.keyClick(page.send_btn, Qt.Key_Space)
    assert sent == []
    # the consistent record (new result): enabled, the reason is gone
    request()
    d.complete(good)
    assert page.send_btn.isEnabled()
    _none_visible(page, "UI-SCREEN-SEND")
    _desc_clean(page.send_btn, "UI-SCREEN-SEND")
    # inconsistent again, then a real project switch clears reason and tooltip
    request()
    d.complete(copy.deepcopy(bad))
    assert _visible(page, "UI-SCREEN-SEND")
    st.set_project(_project(tmp_path, "b", 100.0))
    _none_visible(page, "UI-SCREEN-SEND")
    _desc_clean(page.send_btn, "UI-SCREEN-SEND")
    assert page.send_btn.toolTip() == tip0 and "not consistent" not in page.send_btn.toolTip()


# ---- Discovery: structures, workflow B, validation targets --------------------------------------------------------------
def _discovery(qtbot, tmp_path):
    from statexplore.gui.pages.discovery import DiscoveryPage

    st = AppState()
    Deferred(st)
    page = DiscoveryPage(st)
    qtbot.addWidget(page)
    st.set_project(_project(tmp_path, "a"))
    _show(qtbot, page, (1600, 1100))
    return st, page


def _scroll_to(page, w) -> None:
    from PySide6.QtWidgets import QScrollArea, QTabWidget

    p = w.parentWidget()
    while p is not None and p is not page:              # bring the tab holding `w` forward, scroll it into view
        if isinstance(p, QTabWidget):
            for i in range(p.count()):
                if p.widget(i).isAncestorOf(w):
                    p.setCurrentIndex(i)
        p = p.parentWidget()
    p = w.parentWidget()
    while p is not None and p is not page:
        if isinstance(p, QScrollArea):
            p.ensureWidgetVisible(w)
        p = p.parentWidget()
    QApplication.processEvents()


def test_A08_discovery_clustered_structures_and_workflow_b_refusals(qtbot, tmp_path):
    st, page = _discovery(qtbot, tmp_path)
    page.study.setCurrentIndex(page.study.findData("longitudinal"))
    page.participant.setCurrentIndex(page.participant.findData("pid"))
    page.time_combo.setCurrentIndex(page.time_combo.findData("t"))
    _scroll_to(page, page.structures_list)
    _none_visible(page, "UI-DISC-STRUCTURE")
    labels0 = {page.structure.itemText(i) for i in range(page.structure.count())}
    page.cluster_combo.setCurrentIndex(page.cluster_combo.findData("site"))    # a higher-level cluster
    labels1 = {page.structure.itemText(i) for i in range(page.structure.count())}
    dropped = sorted(labels0 - labels1)
    assert dropped, "a clustered search offers fewer structures"
    _scroll_to(page, page.structures_list)
    lab = _visible(page, "UI-DISC-STRUCTURE")
    assert lab and all(name in lab[0].text() for name in dropped), (dropped, lab and lab[0].text())
    assert "[UI-DISC-STRUCTURE]" in page.structures_list.accessibleDescription()
    _keyboard_reaches(qtbot, page, lab[0])
    page.cluster_combo.setCurrentIndex(page.cluster_combo.findData(None))     # no cluster: every structure, no note
    _none_visible(page, "UI-DISC-STRUCTURE")
    _desc_clean(page.structures_list, "UI-DISC-STRUCTURE")
    # workflow B: the settings it does not use are disabled WITH a visible reason
    _none_visible(page, "UI-DISC-WORKFLOW-B")
    page.workflow.setCurrentIndex(page.workflow.findData("structure"))
    _scroll_to(page, page.min_pred)
    _assert_refusal(qtbot, page, "UI-DISC-WORKFLOW-B", "not used by workflow B",
                    [page.min_pred, page.strategy, page.order, page.include_main])
    page.workflow.setCurrentIndex(page.workflow.findData("fixed"))
    _none_visible(page, "UI-DISC-WORKFLOW-B")
    page.workflow.setCurrentIndex(page.workflow.findData("structure"))
    page.cluster_combo.setCurrentIndex(page.cluster_combo.findData("site"))
    assert _visible(page, "UI-DISC-WORKFLOW-B")
    st.set_project(_project(tmp_path, "b", 100.0))                               # real switch
    if page.study.currentData() != "longitudinal" or page.workflow.currentData() != "structure":
        _none_visible(page, "UI-DISC-WORKFLOW-B")
    if not page.cluster_combo.currentData():
        _none_visible(page, "UI-DISC-STRUCTURE")
    st.set_project(None)
    _none_visible(page, "UI-DISC-STRUCTURE")


def test_A08_validation_panel_refused_targets_visible_and_cleared_by_set_run_none(qtbot, tmp_path):
    """A real stored repeated-measures search (the alpha.7 fixture project): the row and cluster targets are refused;
    the reason is visible with its id; a project without searches (set_run(None)) clears items and reasons."""
    import shutil

    from statexplore.gui.pages.discovery import DiscoveryPage

    fx = Path(__file__).parent / "fixtures" / "pb_val" / "a7_workflow_b_mmrm_validation.sxp"
    p = tmp_path / "historical.sxp"
    shutil.copyfile(fx, p)
    st = AppState()
    Deferred(st)
    page = DiscoveryPage(st)
    qtbot.addWidget(page)
    _show(qtbot, page, (1600, 1100))
    st.set_project(Project.open(str(p)))
    panel = page.validation_panel
    assert page.run is not None and page.run.settings.participant
    _scroll_to(page, panel.target)
    model = panel.target.model()
    refused = [panel.target.itemText(i) for i in range(panel.target.count()) if not model.item(i).isEnabled()]
    assert refused, "a repeated-measures search refuses row-level targets"
    lab = _visible(page, "UI-VAL-TARGET")
    assert lab, "no visible text states [UI-VAL-TARGET]"
    assert all(t in lab[0].text() for t in refused) and "repeated measures" in lab[0].text()
    assert lab[0].accessibleName() and "[UI-VAL-TARGET]" in panel.target.accessibleDescription()
    _keyboard_reaches(qtbot, page, lab[0])
    # the refused item cannot be chosen by keyboard (combo navigation skips disabled items)
    allowed = [i for i in range(panel.target.count()) if model.item(i).isEnabled()]
    panel.target.setCurrentIndex(allowed[0])
    panel.target.setFocus()
    for _ in range(panel.target.count() + 1):
        QTest.keyClick(panel.target, Qt.Key_Down)
        assert model.item(panel.target.currentIndex()).isEnabled()
    # a project without searches: set_run(None) - no previous run's refused items or reasons
    st.set_project(_project(tmp_path, "b"))
    assert page.run is None
    _none_visible(page, "UI-VAL-TARGET")
    _desc_clean(panel.target, "UI-VAL-TARGET")
    assert all(model.item(i).isEnabled() and not model.item(i).toolTip() for i in range(panel.target.count()))


# ---- Visualization Studio: Export / Save on an out-of-date drawing --------------------------------------------------
@pytest.mark.r
def test_A08_studio_export_save_snapshot_refusal_visible_keyboard_inert_and_cleared(qtbot, tmp_path, monkeypatch):
    from statexplore.gui.pages.studio import StudioPage

    st = AppState()
    st.set_project(_project(tmp_path, "a"))
    page = StudioPage(st)
    page.available = {"ggplot2": True, "flexplot": False}
    qtbot.addWidget(page)
    _show(qtbot, page, (1500, 1050))
    try:
        page.ptype.setCurrentIndex(page.ptype.findData("box"))
        page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("g"))
        page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))
        page.gen_btn.click()
        qtbot.waitUntil(lambda: bool(page.last), timeout=180000)
        assert page.export_btn.isEnabled() and page.save_btn.isEnabled()
        _none_visible(page, "UI-STUDIO-SNAPSHOT")
        page.conf.setValue(0.9)                                         # the drawing on screen is now out of date
        assert not page.export_btn.isEnabled()
        _assert_refusal(qtbot, page, "UI-STUDIO-SNAPSHOT", "settings changed", [page.export_btn, page.save_btn])
        opened: list = []
        monkeypatch.setattr(page, "export_dialog", lambda *a, **k: opened.append("export"))
        monkeypatch.setattr(page, "save_plot", lambda *a, **k: opened.append("save"))
        page.activateWindow()
        page.mode.setFocus()
        QTest.keyClick(page.mode, Qt.Key_E, Qt.ControlModifier | Qt.ShiftModifier)
        QTest.keyClick(page.mode, Qt.Key_S, Qt.ControlModifier | Qt.ShiftModifier)
        page.export_btn.click()
        page.save_btn.click()
        assert opened == []
        page.conf.setValue(0.95)                                        # the drawn settings again: available, no note
        assert page.export_btn.isEnabled()
        _none_visible(page, "UI-STUDIO-SNAPSHOT")
        _desc_clean(page.export_btn, "UI-STUDIO-SNAPSHOT")
        page.conf.setValue(0.9)
        assert _visible(page, "UI-STUDIO-SNAPSHOT")
        st.set_project(_project(tmp_path, "b", 100.0))                 # real switch: drawing withdrawn, reason too
        _none_visible(page, "UI-STUDIO-SNAPSHOT")
        _desc_clean(page.save_btn, "UI-STUDIO-SNAPSHOT")
    finally:
        st.shutdown_r()


# ---- Main window: options toggle and R start failure -------------------------------------------------------------------
def test_A08_main_window_options_toggle_and_r_start_failure_are_visible(qtbot):
    from statexplore.gui.main_window import SECTIONS, MainWindow

    st = AppState()
    failures: list = []

    def run_r(fn, done, err):                    # R cannot start on this machine (no worker is created)
        failures.append(fn)
        err("Rscript.exe was not found\n(searched PATH and the registry)")

    st.run_r = run_r
    w = MainWindow(st)
    qtbot.addWidget(w)
    _show(qtbot, w, (1536, 864))
    qtbot.waitUntil(lambda: bool(failures), timeout=5000)
    lab = _visible(w, "UI-R-START")
    assert lab and lab[0] is w.r_label and "Rscript.exe was not found" in w.r_label.text()
    assert "see Settings" in w.r_label.text() and "registry" in w.r_label.toolTip()
    assert w.r_label.accessibleName() and "registry" in w.r_label.accessibleDescription()
    assert w.r_label.focusPolicy() & Qt.TabFocus
    # a page without list / options panes: the toggle is disabled with a visible reason; the shortcut does nothing
    w.sidebar.setCurrentRow(SECTIONS.index("Dashboard"))
    QApplication.processEvents()
    assert not w.act_options.isEnabled() and "Unavailable" in w.act_options.toolTip()
    _assert_refusal(qtbot, w, "UI-VIEW-OPTIONS", "no separate list / options pane", [w.toggle_buttons["options"]])
    toggled: list = []
    w.act_options.toggled.connect(toggled.append)
    QTest.keyClick(w, Qt.Key_O, Qt.ControlModifier | Qt.ShiftModifier)
    w.toggle_buttons["options"].click()
    assert toggled == []
    w.sidebar.setCurrentRow(SECTIONS.index("Analysis Builder"))
    QApplication.processEvents()
    assert w.act_options.isEnabled()
    _none_visible(w, "UI-VIEW-OPTIONS")
    _desc_clean(w.toggle_buttons["options"], "UI-VIEW-OPTIONS")
    w.state.dirty = False
    w.close()
