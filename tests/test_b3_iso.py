"""Beta.3 workstream ISO (request decision 6): deterministic GUI regression controls for the four beta.2 context fixes
that were verified by code review only (registers S-08, S-11, S-12, S-13; inventory rows ISO-30, ISO-29, ISO-32,
ISO-31 of docs/v1.4.0-beta.2/CONTEXT_AUDIT_INVENTORY.csv).

Technique (same harness as tests/test_b2_iso*.py, ``b2_iso_util``): a REAL MainWindow with its real pages and AppState.
The project switch is the REAL background import (``MainWindow.import_path`` -> ``run_io`` -> queued ``_imported`` ->
``state.set_project`` / ``project_changed``) held by ``ImportGate`` and released INSIDE the real modal
``QMessageBox.question`` exec() loop by a QTimer-driven ``Script``; the button that opens the question is pressed with
``QAbstractButton.click()``. The S-13 worker completion is captured by a ``run_r`` recorder and delivered after the
switch, so its order is deterministic. Every test asserts the protected outcome AND a positive control (the same flow
without the change performs the action). Synthetic data only."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton  # noqa: E402

from b2_iso_util import (  # noqa: E402
    ImportGate, Recorder, Script, box_open, click_box, close_window, frame, make_window, track_imports, wait_until,
    write_data,
)
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.project import Project  # noqa: E402

UNTOUCHED = "clipboard untouched by the test"


@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    w, st = make_window(monkeypatch, tmp_path)
    gate = ImportGate(monkeypatch)
    infos: list = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: infos.append(a[2])))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: infos.append(a[2])))
    yield w, st, gate, infos
    for p in list(gate.started):
        gate.release(p)
    unexpected = list(w._b2_watchdog.unexpected)
    try:
        st.shutdown_r()
    finally:
        close_window(w)
    assert not unexpected, f"unexpected prompts: {unexpected}"


def _open(w, st, tmp_path, df: pd.DataFrame, folder: str = "A"):
    f = write_data(tmp_path, folder, df)
    p = Project(import_file(f))
    st.set_project(p)
    assert w._save_to(tmp_path / f"{folder}.sxp") and not st.dirty
    return p, f


def _pending_import(w, gate, tmp_path, df: pd.DataFrame, folder: str = "B"):
    """A background import whose completion is held by the barrier (the open project is clean: no prompt)."""
    f = write_data(tmp_path, folder, df)
    seen = track_imports(w)
    w.import_path(str(f))
    gate.wait_started(f)
    return f, seen


def _switched(seen, a, st):
    return lambda: len(seen) >= 1 and st.project is not None and st.project is not a


def _button(page, text: str) -> QPushButton:
    found = [b for b in page.findChildren(QPushButton) if b.text().replace("&", "").rstrip("…") == text]
    assert len(found) == 1, (text, [b.text() for b in page.findChildren(QPushButton)])
    return found[0]


# ---- S-08 (ISO-30): Studio "Copy selected rows" after the drawing was withdrawn inside the question --------------------

def _studio_scatter(w, st, qtbot):
    page = w.pages["Visualization Studio"]
    page.mode.setCurrentIndex(page.mode.findData("raw"))
    page.ptype.setCurrentIndex(page.ptype.findData("scatter"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("x"))
    page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))
    page.gen_btn.click()                                       # real R: renderer versions, then the drawing
    qtbot.waitUntil(lambda: bool(page.last), timeout=180000)
    assert page.table.model().rowCount() > 0
    return page


def _copy_with_yes(page, inside=None, after=None):
    """Press "Copy selected rows"; inside the real confirmation run `inside` (if any), wait for `after`, answer Yes."""
    steps = []
    if inside is not None:
        steps.append((box_open("Copy individual values"), inside, "change inside the question"))
        steps.append((after, click_box(QMessageBox.Yes), "Yes after the change"))
    else:
        steps.append((box_open("Copy individual values"), click_box(QMessageBox.Yes), "Yes"))
    s = Script(steps).start()
    _button(page, "Copy selected rows").click()
    s.check()


@pytest.mark.r
@pytest.mark.parametrize("change", ["project_switch", "same_project_data_change"])
def test_s08_studio_copy_rows_nothing_copied_after_drawing_withdrawn_inside_question(win, tmp_path, qtbot, change):
    w, st, gate, infos = win
    a, _f = _open(w, st, tmp_path, frame())
    page = _studio_scatter(w, st, qtbot)
    assert w._save_to(tmp_path / "A.sxp") and not st.dirty      # clean again: the background import asks nothing
    clip = QGuiApplication.clipboard()
    n_rows = page.table.model().rowCount()
    # positive control: the rows of the drawing on screen are copied after Yes (individual values -> question asked)
    page.table.selectAll()
    clip.setText(UNTOUCHED)
    _copy_with_yes(page)
    copied = clip.text()
    assert copied != UNTOUCHED and copied.count("\n") == n_rows + 1, "positive control: nothing copied"
    # the same flow, but the drawing is withdrawn while the question is open
    page.table.selectAll()
    clip.setText(UNTOUCHED)
    if change == "project_switch":
        b_file, seen = _pending_import(w, gate, tmp_path, frame(shift=100.0, seed=99))
        _copy_with_yes(page, inside=lambda: gate.release(b_file), after=_switched(seen, a, st))
        assert st.project is seen[0] and st.project is not a
    else:
        def relabel():
            st.dataset.set_variable_field("x", "display_name", "x relabelled inside the question")
            st.notify_metadata_changed()
        epoch = st.context()
        _copy_with_yes(page, inside=relabel, after=lambda: not st.is_current(epoch, data=True))
        assert st.project is a
    assert not page.last and page.table.model().rowCount() == 0          # the drawing really was withdrawn
    assert clip.text() == UNTOUCHED, "rows of the withdrawn drawing were copied to the clipboard"
    assert "Nothing was copied" in page.status.text()


# ---- S-11 (ISO-29): Mixed fixed-term preset applied to a form reloaded for another project ----------------------------

def _long(names=("ID", "TIME", "GROUP", "Z", "Y"), n_id: int = 20, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idv, tm, grp, z, y = names
    ids = np.repeat(np.arange(1, n_id + 1), 3)
    t = np.tile([0, 1, 2], n_id)
    g = np.where(ids % 2 == 0, "a", "b")
    zz = rng.normal(size=ids.size).round(4)
    yy = (5 + 0.5 * t + (g == "b") * 1.0 + 0.3 * zz + rng.normal(size=ids.size)).round(4)
    return pd.DataFrame({idv: ids, tm: t, grp: g, z: zz, y: yy})


def _mixed_custom_terms(page):
    """A's form: Y ~ TIME, GROUP, Z with the 'Time x each predictor' preset minus TIME:Z (=> Custom)."""
    from statexplore.analysis import mixed

    for combo, v in ((page.outcome, "Y"), (page.idv, "ID"), (page.time, "TIME")):
        combo.setCurrentIndex(combo.findData(v))
    page.pred_sel.set_selected(["GROUP", "Z"])
    page.pred_sel.changed.emit()
    page.interactions.setCurrentIndex(page.interactions.findData("time"))
    terms = [t for t in page.terms_editor.terms() if mixed.term_set([t]) != mixed.term_set([["TIME", "Z"]])]
    page.terms_editor.set_checked(terms)
    page.terms_editor.changed.emit()
    assert page.interactions.currentData() == "custom"
    assert mixed.term_set(terms) >= mixed.term_set([["TIME", "GROUP"]])
    return terms


def _choose_none_preset(page, steps):
    s = Script(steps).start()
    page.interactions.setCurrentIndex(page.interactions.findData("none"))   # the combo's own signal opens the question
    s.check()


def test_s11_mixed_preset_not_applied_to_form_reloaded_for_another_project(win, tmp_path):
    from statexplore.analysis import mixed

    w, st, gate, infos = win
    a, _f = _open(w, st, tmp_path, _long())
    page = w.pages["Mixed & Longitudinal Models"]
    # positive control: the question is asked and Yes applies the preset (TIME:GROUP removed)
    _mixed_custom_terms(page)
    _choose_none_preset(page, [(box_open("Fixed terms"), click_box(QMessageBox.Yes), "Yes")])
    want = mixed.term_set([["TIME"], ["GROUP"], ["Z"]])
    assert mixed.term_set(page.terms_editor.terms()) == want, "positive control: preset not applied"
    assert page.terms_editor.note.text().startswith("Preset applied")
    # the same flow, but another project (other variables) is opened while the question is open
    _mixed_custom_terms(page)
    b_file, seen = _pending_import(w, gate, tmp_path, _long(("PID", "WAVE", "ARM", "W", "SCORE"), seed=8))
    at_switch: dict = {}

    def released():
        gate.release(b_file)

    def switched():
        ok = _switched(seen, a, st)()
        if ok and "terms" not in at_switch:
            at_switch["terms"] = mixed.term_set(page.terms_editor.terms())   # B's reloaded form
        return ok
    _choose_none_preset(page, [(box_open("Fixed terms"), released, "release the import inside the question"),
                               (switched, click_box(QMessageBox.Yes), "Yes after the switch")])
    assert st.project is seen[0]
    b_vars = set(st.dataset.variables)
    got = mixed.term_set(page.terms_editor.terms())
    used = {v.replace("^2", "") for t in got for v in t}
    assert used <= b_vars, f"A's preset terms were applied to B's form: {sorted(used - b_vars)}"
    assert got == at_switch["terms"], "the form reloaded for B was changed by the answer given for A"
    assert "Preset not applied" in page.terms_editor.note.text()


# ---- S-12 (ISO-32): Guided Assistant "Open in ..." logged / navigated for another project ------------------------------

def _assistant_t_welch(w):
    pg = w.pages["Guided Assistant"]
    for k, v in {"objective": "compare", "survey": "no", "outcome": "continuous", "groups": "two",
                 "dependence": ["independent"], "clusters": "no", "concern": "none", "missing": "none"}.items():
        pg.answer(k, v)
    assert pg.advice.status == "recommend" and [t.key for _b, t in pg.open_buttons] == ["t_welch"]
    return pg


def test_s12_assistant_open_target_no_log_or_navigation_for_another_project(win, tmp_path):
    from statexplore.gui.main_window import SECTIONS
    from statexplore.gui.pages.assistant import LOG_KEY

    w, st, gate, infos = win
    a, _f = _open(w, st, tmp_path, frame())
    pg = _assistant_t_welch(w)
    opened: list = []
    st.open_preconfigured.connect(lambda page, d: opened.append((page, d)))
    builder_row = SECTIONS.index("Analysis Builder")
    assert w.sidebar.currentRow() != builder_row
    btn = pg.open_buttons[0][0]
    # the same flow, but another project is opened while the question is open
    b_file, seen = _pending_import(w, gate, tmp_path, frame(shift=100.0, seed=99))
    s = Script([(box_open("Open recommended analysis"), lambda: gate.release(b_file), "release inside the question"),
                (_switched(seen, a, st), click_box(QMessageBox.Yes), "Yes after the switch")]).start()
    btn.click()
    s.check()
    b = seen[0]
    assert st.project is b
    assert not b.settings.get(LOG_KEY), "the recommendation chosen in A was logged into B"
    assert not a.settings.get(LOG_KEY)
    assert opened == [] and w.sidebar.currentRow() != builder_row, "navigated after the switch"
    assert any("Nothing was opened or recorded" in t for t in infos), infos
    # positive control (now in B, no change inside the question): logged in the open project and navigated
    s = Script([(box_open("Open recommended analysis"), click_box(QMessageBox.Yes), "Yes")]).start()
    pg.open_buttons[0][0].click()
    s.check()
    log = b.settings.get(LOG_KEY) or []
    assert len(log) == 1 and log[0]["chosen"]["key"] == "t_welch"
    assert [p for p, _d in opened] == ["Analysis Builder"]
    assert w.sidebar.currentRow() == builder_row


# ---- S-13 (ISO-31): Studio renderer-versions completion drew an unrequested drawing after a switch ----------------------

def _versions():
    from statexplore.viz.engines import FLEXPLOT_VERSION

    return {"packages": {"ggplot2": "3.5.1", "flexplot": FLEXPLOT_VERSION}}


def _studio_form(page):
    page.mode.setCurrentIndex(page.mode.findData("raw"))
    page.ptype.setCurrentIndex(page.ptype.findData("scatter"))
    page.role_combo["x"].setCurrentIndex(page.role_combo["x"].findData("x"))
    page.role_combo["y"].setCurrentIndex(page.role_combo["y"].findData("y"))


def test_s13_studio_versions_completion_positive_control_draws_once(win, tmp_path):
    w, st, gate, infos = win
    _open(w, st, tmp_path, frame())
    page = w.pages["Visualization Studio"]
    rec = Recorder(st)
    _studio_form(page)
    assert page.available is None
    page.gen_btn.click()
    assert len(rec.jobs) == 1 and "Checking the bundled R renderers" in page.status.text()
    calls = page.render_calls
    rec.jobs[0][1](_versions())                      # the versions request completes; nothing changed meanwhile
    assert page.available is not None
    assert len(rec.jobs) == 2 and page.render_calls == calls + 1, "the requested drawing was not submitted"


@pytest.mark.parametrize("route", ["A_to_B", "A_to_B_to_A_reimport"])
def test_s13_studio_versions_completion_after_switch_draws_nothing(win, tmp_path, route):
    w, st, gate, infos = win
    a, a_file = _open(w, st, tmp_path, frame())
    page = w.pages["Visualization Studio"]
    rec = Recorder(st)
    _studio_form(page)
    page.gen_btn.click()                             # Generate in A: first asks R for the renderer versions
    assert len(rec.jobs) == 1
    versions_done = rec.jobs[0][1]
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    for f in ([b_file] if route == "A_to_B" else [b_file, a_file]):
        n = len(seen)
        w.import_path(str(f))
        gate.wait_started(f)
        gate.release(f)
        wait_until(lambda: len(seen) > n and st.project is seen[-1])
        assert w._save_to(tmp_path / f"{f.parent.name}_{n}.sxp") and not st.dirty   # clean: the next import asks nothing
    assert st.project is not a
    # the new project's form would be drawable (same schema: roles kept), so only the guard can stop a drawing
    assert page.role_combo["x"].currentData() == "x" and page.role_combo["y"].currentData() == "y"
    calls, n_jobs = page.render_calls, len(rec.jobs)
    versions_done(_versions())                       # the old request's completion arrives after the switch(es)
    assert page.available is not None                # the installation facts are kept
    assert len(rec.jobs) == n_jobs and page.render_calls == calls, "an unrequested drawing was submitted"
    assert not page.last
    assert "Checking the bundled R renderers" not in page.status.text()   # FAUD-12: no stale "Checking" status
    # positive control in the new project: pressing Generate now draws (versions already known: no second check)
    page.gen_btn.click()
    assert len(rec.jobs) == n_jobs + 1 and page.render_calls == calls + 1


# ---- B3-ISO-01 (re-scan finding): the modal code window saves the previous project's script / data after a switch ------

class _SaveResponder:
    """Answers the save dialogs a code window opens (whichever appear): the folder / file dialog is accepted - in the
    'switch' route only after `before_accept` returned True (it releases the import inside the dialog the first
    time) - and the include-data question is answered Yes. Runs from a QTimer inside every nested modal loop."""

    def __init__(self, accept, before_accept=None):
        from PySide6.QtCore import QTimer

        self.accept, self.before_accept, self.log = accept, before_accept, []
        self.timer = QTimer()
        self.timer.setInterval(10)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    def _tick(self):
        from PySide6.QtWidgets import QApplication, QFileDialog

        m = QApplication.activeModalWidget()
        if isinstance(m, QFileDialog):
            if self.before_accept is None or self.before_accept():
                self.log.append("folder/file accepted")
                self.accept()
        elif isinstance(m, QMessageBox) and "Include the analysis data" in (m.windowTitle() + " " + m.text()):
            self.log.append("data: Yes")
            m.button(QMessageBox.Yes).click()


def _real_welch_in_builder(w, st, tmp_path, r_session):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    a, _f = _open(w, st, tmp_path, frame())
    res, art = run_analysis(r_session, st.dataset, BY_KEY["t_welch"], {"dependent": ["y"], "group": ["g"]}, {})
    assert res.script
    st.add_result(res, art)
    assert w._save_to(tmp_path / "A.sxp") and not st.dirty
    page = w.pages["Analysis Builder"]
    page._show(res, art)
    assert page.code_btn.isEnabled()
    return a, page


def _code_window():
    from PySide6.QtWidgets import QApplication

    from statexplore.gui.pages.eda import CodeDialog

    return lambda: isinstance(QApplication.activeModalWidget(), CodeDialog)


def _press(text):
    from PySide6.QtWidgets import QApplication

    return lambda: _button(QApplication.activeModalWidget(), text).click()


def _closable(responder, *done):
    """The code window may be closed once the responder has answered every expected dialog: between the folder dialog
    and the include-data question the code window is briefly the active modal widget again, and closing it there let the
    question return without the scripted answer (flaky positive control, beta.3 internal audit re-run)."""
    win = _code_window()
    return lambda: win() and all(d in responder.log for d in done)


def _close_code_window():
    from PySide6.QtWidgets import QApplication

    QApplication.activeModalWidget().reject()


def _files(folder):
    return sorted(p.name for p in folder.rglob("*") if p.is_file())


@pytest.mark.r
@pytest.mark.parametrize("route", ["bundle_switch_while_window_open", "bundle_switch_inside_folder_dialog",
                                   "save_r_switch_inside_file_dialog"])
def test_b3_iso_01_code_window_saves_nothing_after_project_switch(win, tmp_path, r_session, route):
    from b2_iso_util import accept_file_dialog, accept_save_dialog

    w, st, gate, infos = win
    a, page = _real_welch_in_builder(w, st, tmp_path, r_session)
    save_r = route.startswith("save_r")
    label = "Save as .R" if save_r else "Save reproducibility bundle"
    # positive control: the same route without a switch writes the bundle (with the consented data) / the .R file
    good = tmp_path / "out_ok"
    good.mkdir()
    accept = accept_save_dialog(good / "analysis.R") if save_r else accept_file_dialog(good)
    r = _SaveResponder(accept)
    s = Script([(_code_window(), _press(label), "press save"), (_closable(r, "folder/file accepted", *([] if save_r else ["data: Yes"])), _close_code_window, "close")]).start()
    page.code_btn.click()
    s.check()
    r.timer.stop()
    got = _files(good)
    assert ("analysis.R" in got) and (save_r or "analysis_data.csv" in got), f"positive control wrote {got}"
    # the same route, but another project is opened while the code window / its dialog is open
    out = tmp_path / "out_switch"
    out.mkdir()
    accept = accept_save_dialog(out / "analysis.R") if save_r else accept_file_dialog(out)
    b_file, seen = _pending_import(w, gate, tmp_path, frame(shift=100.0, seed=99))
    switched = _switched(seen, a, st)
    if route == "bundle_switch_while_window_open":
        r = _SaveResponder(accept)
        s = Script([(_code_window(), lambda: gate.release(b_file), "release while the code window is open"),
                    (lambda: switched() and _code_window()(), _press(label), "press save after the switch"),
                    (_code_window(), _close_code_window, "close")]).start()
    else:
        released: list = []

        def before_accept():
            if not released:
                released.append(gate.release(b_file))
            return switched()
        r = _SaveResponder(accept, before_accept)
        s = Script([(_code_window(), _press(label), "press save"), (_closable(r, "folder/file accepted"), _close_code_window, "close")]).start()
    page.code_btn.click()
    s.check()
    r.timer.stop()
    assert st.project is seen[0] and st.project is not a
    assert _files(out) == [], "the previous project's code window saved its script / data after the switch"
    assert any("Nothing was saved: another project was opened" in t for t in infos), infos


# ---- beta.3 internal audit (workstream FXB, docs/v1.4.0-beta.3/WS_FXB_NOTES.md) ------------------------------------------
# BETA3-AUD-07: two of the five B3-ISO-01 guards (gui/pages/eda.py CodeDialog: before the .R file dialog; after the
# include-data question) were never the guard that fired; the two routes below reach exactly those guards.
# BETA3-AUD-09: S-13 guard `gen != self.generation or not is_current(ctx)`: a real switch also bumps `generation`, so the
# S-13 tests could not tell whether the context half exists; the variant below holds `generation` fixed.
# (Kept in this module: the same tests imported into another module did not get the include-data question answered.)

class _QuestionSwitch(_SaveResponder):
    """Accepts the folder dialog at once; at the "Include the data?" question it first releases the held import and
    answers Yes only after the project has switched - the switch happens INSIDE the question's modal loop."""

    def __init__(self, accept, release, switched):
        super().__init__(accept)
        self.release, self.switched, self.released = release, switched, False

    def _tick(self):
        m = QApplication.activeModalWidget()
        if isinstance(m, QMessageBox) and "Include the analysis data" in (m.windowTitle() + " " + m.text()):
            if not self.released:
                self.released = True
                self.log.append("import released inside the question")
                self.release()
            elif self.switched():
                self.log.append("data: Yes (after the switch)")
                m.button(QMessageBox.Yes).click()
            return
        if isinstance(m, QFileDialog):
            self.log.append("folder/file accepted")
            self.accept()


@pytest.mark.r
@pytest.mark.parametrize("route", ["save_r_switch_while_window_open", "bundle_switch_inside_data_question"])
def test_beta3_aud_07_code_window_guards_before_dialog_and_after_question(win, tmp_path, r_session, route):
    """save_r_switch_while_window_open: the project switches while the code window is open; pressing "Save as .R" then
    shows the withdrawn note WITHOUT opening the file dialog (the guard before the dialog; without it the dialog opens).
    bundle_switch_inside_data_question: the folder is chosen, the switch happens inside "Include the data?", Yes is
    answered after it: nothing is written (the guard after the question; without it the previous project's script and
    data are written). Positive control first: the same route without a switch writes the files."""
    from b2_iso_util import accept_file_dialog, accept_save_dialog

    w, st, gate, infos = win
    a, page = _real_welch_in_builder(w, st, tmp_path, r_session)
    save_r = route.startswith("save_r")
    label = "Save as .R" if save_r else "Save reproducibility bundle"
    good = tmp_path / "out_ok"
    good.mkdir()
    r = _SaveResponder(accept_save_dialog(good / "analysis.R") if save_r else accept_file_dialog(good))
    s = Script([(_code_window(), _press(label), "press save"), (_closable(r, "folder/file accepted", *([] if save_r else ["data: Yes"])), _close_code_window, "close")]).start()
    page.code_btn.click()
    s.check()
    r.timer.stop()
    got = _files(good)
    assert "analysis.R" in got and (save_r or "analysis_data.csv" in got), f"positive control wrote {got} {r.log} {infos}"
    out = tmp_path / "out_switch"
    out.mkdir()
    b_file, seen = _pending_import(w, gate, tmp_path, frame(shift=100.0, seed=99))
    switched = _switched(seen, a, st)
    if save_r:
        r = _SaveResponder(accept_save_dialog(out / "analysis.R"))
        s = Script([(_code_window(), lambda: gate.release(b_file), "release while the code window is open"),
                    (lambda: switched() and _code_window()(), _press(label), "press Save as .R after the switch"),
                    (_code_window(), _close_code_window, "close")]).start()
    else:
        r = _QuestionSwitch(accept_file_dialog(out), lambda: gate.release(b_file), switched)
        s = Script([(_code_window(), _press(label), "press save"), (_closable(r, "data: Yes (after the switch)"), _close_code_window, "close")]).start()
    page.code_btn.click()
    s.check()
    r.timer.stop()
    assert st.project is seen[0] and st.project is not a
    assert _files(out) == [], "the previous project's code window saved its script / data after the switch"
    assert any("Nothing was saved: another project was opened" in t for t in infos), infos
    if save_r:
        assert "folder/file accepted" not in r.log, "the file dialog was opened for a withdrawn code window"
    else:
        assert r.log == ["folder/file accepted", "import released inside the question", "data: Yes (after the switch)"]


def test_beta3_aud_09_s13_context_half_stops_the_drawing_with_generation_unchanged(win, tmp_path):
    """Generate in project A asks R for the renderer versions; project B is opened by the real background import; the
    page's generation is then held at the value captured by the request (only the context identifies the old request).
    The late completion keeps the installation facts but draws nothing. Positive control: with the same generation and
    NO switch, the completion draws once (tests/test_b3_iso.py positive control)."""
    w, st, gate, infos = win
    a, _a_file = _open(w, st, tmp_path, frame())
    page = w.pages["Visualization Studio"]
    rec = Recorder(st)
    _studio_form(page)
    page.gen_btn.click()
    assert len(rec.jobs) == 1
    gen_at_request = page.generation
    versions_done = rec.jobs[0][1]
    b_file = write_data(tmp_path, "B", frame(shift=100.0, seed=99))
    seen = track_imports(w)
    w.import_path(str(b_file))
    gate.wait_started(b_file)
    gate.release(b_file)
    wait_until(lambda: len(seen) == 1 and st.project is seen[0])
    assert st.project is not a and page.generation != gen_at_request      # the real switch bumped it ...
    page.generation = gen_at_request                                       # ... held fixed: only the context differs
    assert page.role_combo["x"].currentData() == "x" and page.role_combo["y"].currentData() == "y"
    calls, n_jobs = page.render_calls, len(rec.jobs)
    versions_done(_versions())
    assert page.available is not None
    assert len(rec.jobs) == n_jobs and page.render_calls == calls, "a drawing was submitted for the previous project"


# ---- beta.3 re-audit (workstream FXC, docs/v1.4.0-beta.3/WS_FXC_NOTES.md) ------------------------------------------------
# BETA3-RA-15: two further guard parts could be removed with every test above still passing:
#  (a) gui/pages/eda.py CodeDialog._save: the `_withdrawn()` check BEFORE the folder dialog (the later checks still
#      stop the write, so only "no folder dialog for a withdrawn window" tells it apart);
#  (b) gui/pages/studio.py _got_versions: the `gen != self.generation` half (every switch also changes the context, so
#      only a newer request in the SAME project tells it apart).

@pytest.mark.r
def test_beta3_ra_15_bundle_save_after_switch_opens_no_folder_dialog(win, tmp_path, r_session):
    """The project switches while the code window is open; "Save reproducibility bundle" then shows the withdrawn
    note WITHOUT opening the folder dialog (and writes nothing). Positive control first: without a switch the same press
    opens the folder dialog and writes the bundle."""
    from b2_iso_util import accept_file_dialog

    w, st, gate, infos = win
    a, page = _real_welch_in_builder(w, st, tmp_path, r_session)
    label = "Save reproducibility bundle"
    good = tmp_path / "out_ok"
    good.mkdir()
    r = _SaveResponder(accept_file_dialog(good))
    s = Script([(_code_window(), _press(label), "press save"),
                (_closable(r, "folder/file accepted", "data: Yes"), _close_code_window, "close")]).start()
    page.code_btn.click()
    s.check()
    r.timer.stop()
    assert r.log == ["folder/file accepted", "data: Yes"], r.log
    assert {"analysis.R", "analysis_data.csv"} <= set(_files(good)), _files(good)
    out = tmp_path / "out_switch"
    out.mkdir()
    b_file, seen = _pending_import(w, gate, tmp_path, frame(shift=100.0, seed=99))
    switched = _switched(seen, a, st)
    r = _SaveResponder(accept_file_dialog(out))
    n_infos = len(infos)
    s = Script([(_code_window(), lambda: gate.release(b_file), "release while the code window is open"),
                (lambda: switched() and _code_window()(), _press(label), "press save after the switch"),
                (lambda: _code_window()() and len(infos) > n_infos, _close_code_window, "close")]).start()
    page.code_btn.click()
    s.check()
    r.timer.stop()
    assert st.project is seen[0] and st.project is not a
    assert "folder/file accepted" not in r.log, "the folder dialog was opened for a withdrawn code window"
    assert _files(out) == []
    assert any("Nothing was saved: another project was opened" in t for t in infos[n_infos:]), infos


def test_beta3_ra_15_s13_generation_half_stops_a_superseded_versions_completion(win, tmp_path):
    """Same project throughout (the context never changes): Generate is pressed twice while the renderer versions are
    being checked, so two versions requests carry the same generation. The first completion draws (and starts a newer
    generation); the second, superseded completion must not submit another drawing - only the generation half of the
    S-13 guard identifies it. Positive control: the first completion draws exactly once."""
    w, st, gate, infos = win
    a, _f = _open(w, st, tmp_path, frame())
    page = w.pages["Visualization Studio"]
    rec = Recorder(st)
    _studio_form(page)
    assert page.available is None
    ctx = st.context()
    page.gen_btn.click()
    page.gen_btn.click()                             # a second press while the first check is still running
    assert len(rec.jobs) == 2, "each press asks for the renderer versions"
    first, second = rec.jobs[0][1], rec.jobs[1][1]
    calls = page.render_calls
    first(_versions())                               # positive control: the requested drawing is submitted once
    assert len(rec.jobs) == 3 and page.render_calls == calls + 1, "the requested drawing was not submitted"
    second(_versions())                              # the superseded completion: same project, same data
    assert st.project is a and st.is_current(ctx)
    assert len(rec.jobs) == 3 and page.render_calls == calls + 1, "a superseded versions completion drew again"
