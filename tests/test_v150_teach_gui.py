"""T01, T04, T05, T07, T09 (GUI): Teaching Studio 2.0 through real widget interaction (offscreen Qt).

Standalone use without a project, search / browse / favourites / recents / level preference, simulations (run,
cancel, replay, invalid controls), exercises, code tab (export.edu_code API only, copy = code, no run button),
Markdown export, the "Learn about this" entry from result surfaces bound to the exact stored result, back navigation,
stale binding cleared on project switch, and the synthetic sandbox that never mutates the user's project.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from statexplore.gui.main_window import SECTIONS, MainWindow  # noqa: E402
from statexplore.gui.pages.teaching_studio import PREF_FAV, PREF_LEVEL, PREF_REC, TeachingStudio2Page  # noqa: E402
from statexplore.gui.state import AppState  # noqa: E402


@pytest.fixture
def settings_dir(tmp_path):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    return tmp_path


@pytest.fixture
def page(qtbot, settings_dir):
    state = AppState()
    p = TeachingStudio2Page(state)
    qtbot.addWidget(p)
    yield p
    if p._sim_thread is not None:
        p.cancel_sim()
        p._sim_thread.wait(30000)


@pytest.fixture
def window(qtbot, settings_dir):
    w = MainWindow(AppState())
    yield w
    w.state.dirty = False
    w.close()


def test_T01_standalone_without_project(page):
    assert page.state.project is None and page.lib is not None and not page.load_error
    assert page.lesson_id and "Standalone" in page.context.text()
    assert page.tree.topLevelItemCount() > 5
    assert "What is estimated" in page.lesson_view.toPlainText()


def test_T04_search_and_open_by_click(page, qtbot):
    qtbot.keyClicks(page.search, "welch")
    top = page.tree.topLevelItem(0)
    ids = [top.child(i).data(0, Qt.UserRole) for i in range(top.childCount())]
    assert "method.C03" in ids
    item = top.child(ids.index("method.C03"))
    rect = page.tree.visualItemRect(item)
    qtbot.mouseClick(page.tree.viewport(), Qt.LeftButton, pos=rect.center())
    assert page.lesson_id == "method.C03" and "Welch" in page.title.text()


def test_T04_level_preference_favourites_and_recents_persist(page, qtbot):
    page.open_lesson("method.C02")
    page.level.setCurrentIndex(list(page.level.itemData(i) for i in range(page.level.count())).index("advanced"))
    assert page.settings.value(PREF_LEVEL) == "advanced"
    qtbot.mouseClick(page.fav_btn, Qt.LeftButton)
    page.open_lesson("method.C04")
    p2 = TeachingStudio2Page(AppState())             # a new page reads the stored per-user preferences
    qtbot.addWidget(p2)
    assert p2.current_level() == "advanced"
    favs = [p2.favs.item(i).data(Qt.UserRole) for i in range(p2.favs.count())]
    recs = [p2.recents.item(i).data(Qt.UserRole) for i in range(p2.recents.count())]
    assert favs == ["method.C02"] and recs[:2] == ["method.C04", "method.C02"]
    assert '"method.C02"' in page.settings.value(PREF_FAV) and page.settings.value(PREF_REC)


def test_T03_level_switch_keeps_facts(page):
    page.open_lesson("method.C40")
    texts = {}
    for i in range(page.level.count()):
        page.level.setCurrentIndex(i)
        texts[page.level.itemData(i)] = page.lesson_view.toPlainText()
    fact = page.lib.lessons["method.C40"]["facts"]["estimand"]
    assert all(fact in t for t in texts.values()) and len(set(texts.values())) == 4


def test_T07_exercise_check_reveal_reset_by_clicks(page, qtbot):
    page.open_lesson("method.C01")
    page.tabs.setCurrentIndex(5)
    ex = page.current_exercise()
    assert ex["mode"] == "choice"
    wrong = next(i for i in range(len(ex["options"])) if i not in ex["correct"])
    qtbot.mouseClick(page._ex_buttons[wrong], Qt.LeftButton)
    qtbot.mouseClick(page.ex_check_btn, Qt.LeftButton)
    assert "Not" in page.ex_feedback.toPlainText()
    qtbot.mouseClick(page.ex_reset_btn, Qt.LeftButton)
    assert not any(b.isChecked() for b in page._ex_buttons)
    qtbot.mouseClick(page._ex_buttons[ex["correct"][0]], Qt.LeftButton)
    qtbot.mouseClick(page.ex_check_btn, Qt.LeftButton)
    assert page.ex_feedback.toPlainText().startswith("Correct")
    qtbot.mouseClick(page.ex_reveal_btn, Qt.LeftButton)
    assert ex["rationale"][:40] in page.ex_feedback.toPlainText()
    qtbot.mouseClick(page.ex_next_btn, Qt.LeftButton)
    nx = page.current_exercise()
    assert nx["mode"] == "numeric" and not page.ex_answer.isHidden()
    page.ex_answer.setText("abc")
    qtbot.mouseClick(page.ex_check_btn, Qt.LeftButton)
    assert "Enter a number" in page.ex_feedback.toPlainText()
    page.ex_answer.setText(repr(nx["answer"]))
    qtbot.mouseClick(page.ex_check_btn, Qt.LeftButton)
    assert page.ex_feedback.toPlainText().startswith("Correct")


def _set_sim(page, sim_id):
    page.sim_combo.setCurrentIndex(page.sim_combo.findData(sim_id))


def test_T05_simulation_run_replay_and_text_alternative(page, qtbot):
    _set_sim(page, "SIM02")
    page.sim_widgets["reps"].setValue(300)
    page.seed.setValue(77)
    qtbot.mouseClick(page.run_sim_btn, Qt.LeftButton)
    qtbot.waitUntil(lambda: page.last_sim is not None and page._sim_thread is None, timeout=60000)
    first = page.last_sim
    assert first.seed == 77 and first.reps_completed == 300
    assert page.sim_plot.accessibleDescription() == first.payload["alt_text"]
    assert "Monte Carlo SE" in page.sim_text.toPlainText() and "Record" in page.sim_text.toPlainText()
    page.seed.setValue(78)
    qtbot.mouseClick(page.replay_sim_btn, Qt.LeftButton)        # replay uses the RECORDED seed, not the new one
    qtbot.waitUntil(lambda: page.last_sim is not first and page._sim_thread is None, timeout=60000)
    assert page.last_sim.seed == 77 and page.last_sim.empirical == first.empirical


def test_T05_invalid_control_refused_before_running(page, qtbot):
    _set_sim(page, "SIM09")
    page.sim_widgets["m"].setValue(5)
    page.sim_widgets["m0"].setValue(9)
    qtbot.mouseClick(page.run_sim_btn, Qt.LeftButton)
    assert page._sim_thread is None and page.sim_status.text().startswith("Not run") and page.last_sim is None


def test_T05_cancel_shows_no_result(page, qtbot):
    _set_sim(page, "SIM10")
    page.sim_widgets["reps"].setValue(2000)
    page.sim_widgets["n"].setValue(100)
    qtbot.mouseClick(page.run_sim_btn, Qt.LeftButton)
    qtbot.mouseClick(page.cancel_sim_btn, Qt.LeftButton)
    qtbot.waitUntil(lambda: page._sim_thread is None, timeout=120000)
    assert page.last_sim is None and "cancelled" in page.sim_status.text()


def test_T05_reset_restores_defaults(page, qtbot):
    _set_sim(page, "SIM01")
    page.sim_widgets["n"].setValue(99)
    qtbot.mouseClick(page.reset_sim_btn, Qt.LeftButton)
    assert page.sim_widgets["n"].value() == 10


def test_R06_code_tab_copy_save_no_run_button(page, qtbot, tmp_path, monkeypatch):
    from statexplore.export import edu_code

    ec = edu_code.EduCode(route_id="template.t_welch", status=edu_code.ILLUSTRATIVE_TEMPLATE,
                          code="t.test(y ~ g, data = d)\n", explanation=(("t.test", "Welch by default"),),
                          packages=(("stats", "4.6.2"),), data_note="d: synthetic")
    calls = []
    monkeypatch.setattr(edu_code, "template_for_method", lambda m: calls.append(m) or ec)
    page.open_lesson("method.C03")
    assert calls == ["t_welch"]
    assert page.code_text.toPlainText() == ec.code and "ILLUSTRATIVE_TEMPLATE" in page.code_info.text()
    assert "Welch by default" in page.code_notes.toPlainText()
    qtbot.mouseClick(page.copy_code_btn, Qt.LeftButton)
    assert QApplication.clipboard().text() == ec.code
    out = tmp_path / "x.R"
    assert page.save_code(str(out)) and out.read_bytes() == ec.code.encode("utf-8")
    labels = [b.text().lower() for b in page.findChildren(QPushButton)]
    assert not any(t.startswith("run") and "code" in t for t in labels)
    assert not any(t in ("run code", "execute", "run in r") for t in labels)


def test_R06_not_available_code_disables_copy_with_reason(page):
    page.open_lesson("method.C03")             # the API stub returns NOT_AVAILABLE in this workstream's build
    if page._edu is not None and not page._edu.code:
        assert not page.copy_code_btn.isEnabled() and page.copy_code_btn.accessibleDescription()
        assert "NOT_AVAILABLE" in page.code_info.text()


def test_T09_copy_and_export_same_bytes(page, qtbot, tmp_path):
    page.open_lesson("method.C43")
    qtbot.mouseClick(page.copy_md_btn, Qt.LeftButton)
    out = tmp_path / "lesson.md"
    assert page.export_markdown(str(out))
    assert out.read_bytes().decode("utf-8") == QApplication.clipboard().text() == page.markdown()
    qtbot.mouseClick(page.copy_report_btn, Qt.LeftButton)
    assert QApplication.clipboard().text() == page.report_text() and "Example paragraph" in page.report_text()


def test_T04_glossary_link_and_keyboard_names(page):
    page.show_glossary(page.lib.glossary[0]["term"])
    assert page.tabs.currentIndex() == page.tabs.count() - 1
    for w in (page.search, page.level, page.tree, page.sim_combo, page.style_box, page.code_text, page.sim_plot):
        assert w.accessibleName()
    assert page.search.focusPolicy() != Qt.NoFocus and page.level.focusPolicy() != Qt.NoFocus


# ---- analysis-linked entry through the main window ------------------------------------------------------------------

def _project(tmp_path, ds_id="ds.wards"):
    from statexplore.core.project import Project
    from statexplore.teaching_library.datasets import to_dataset

    return Project(to_dataset(ds_id, tmp_path))


def test_T01_main_window_has_studio_and_keeps_inherited_page(window):
    assert "Teaching Studio 2.0" in SECTIONS and "Teaching Studio" in SECTIONS
    assert isinstance(window.pages["Teaching Studio 2.0"], TeachingStudio2Page)


@pytest.mark.r
def test_T01_learn_about_this_binds_exact_result_back_and_stale(window, qtbot, tmp_path, r_session):
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis

    st = window.state
    st.set_project(_project(tmp_path))
    res, art = run_analysis(r_session, st.dataset, BY_KEY["t_welch"], {"dependent": ["mobility"], "group": ["program"]}, {})
    st.add_result(res, art)
    builder = window.pages["Analysis Builder"]
    builder._show(res, art)
    window.sidebar.setCurrentRow(SECTIONS.index("Analysis Builder"))
    qtbot.mouseClick(builder.learn_btn, Qt.LeftButton)
    studio = window.pages["Teaching Studio 2.0"]
    assert window.stack.currentWidget() is studio
    assert studio.lesson_id == "method.C03" and studio.link.result is res
    assert "Linked to the stored result" in studio.context.text()
    assert "Your result" in studio.example_view.toPlainText() and res.id in studio.example_view.toPlainText()
    qtbot.mouseClick(studio.back_btn, Qt.LeftButton)
    assert window.stack.currentWidget() is builder
    # project switch: the binding is dropped (no stale result shown)
    window.state.dirty = False
    st.set_project(_project(tmp_path / "b", "ds.education"))
    assert studio.link is None and "no longer linked" in studio.context.text()
    assert "Your result" not in studio.example_view.toPlainText() and res.id not in studio.example_view.toPlainText()


def test_T01_surface_without_result_opens_generic_route_lesson(window, qtbot):
    rd = window.pages["Research Design"]
    rd.last = {"spec": {"design": "two_t"}}
    qtbot.mouseClick(rd.learn_btn, Qt.LeftButton)
    studio = window.pages["Teaching Studio 2.0"]
    assert studio.lesson_id == "power.P03" and studio.link is None and "not about a result" in studio.context.text()


def test_T01_stale_request_from_previous_project_not_bound(window, tmp_path):
    from statexplore.gui.teach_link import LessonRequest
    from statexplore.gui import isolation
    from statexplore.core.schema import AnalysisResult, EngineInfo

    st = window.state
    st.set_project(_project(tmp_path))
    ctx = isolation.capture(st)
    old = AnalysisResult(kind="t_welch", title="old", engine=EngineInfo("R", "4.6.2"), script="", inputs={})
    st.set_project(_project(tmp_path / "c"))
    st.show_lesson.emit(LessonRequest("Analysis Builder", old, [], "old", ctx))
    studio = window.pages["Teaching Studio 2.0"]
    assert studio.link is None


def test_T01_assistant_recommendation_is_labelled(window, qtbot):
    from statexplore.analysis import assistant as A

    a = window.pages["Guided Assistant"]
    leaf = next(x for x in A.iter_leaves() if A.recommend(x).recommendations)
    a.answers = lambda: dict(leaf)
    a._refresh()
    if not a.learn_buttons:
        pytest.fail("the assistant shows recommendation cards with a Learn button")
    b, t = a.learn_buttons[0]
    qtbot.mouseClick(b, Qt.LeftButton)
    studio = window.pages["Teaching Studio 2.0"]
    assert "Recommendation" in studio.context.text() and "no analysis has been run" in studio.context.text()


@pytest.mark.parametrize("name", ["Exploratory Data Analysis", "Survey Analysis", "Mixed & Longitudinal Models",
                                  "Statistical Screening", "Validation & Uncertainty", "Model Comparison",
                                  "Visualization Studio", "Automated Model Discovery", "Teaching Studio",
                                  "Research Design"])
def test_T01_every_result_surface_has_learn_button(window, qtbot, name):
    page = window.pages[name]
    assert page.learn_btn.accessibleName().startswith("Learn about this")
    qtbot.mouseClick(page.learn_btn, Qt.LeftButton)          # without a shown result: a labelled surface lesson
    studio = window.pages["Teaching Studio 2.0"]
    assert window.stack.currentWidget() is studio and studio.lesson_id and studio.link is None
    assert studio.back_btn.isVisible() or not studio.isVisible()


def test_T06_sandbox_never_mutates_user_project(window, qtbot, tmp_path, monkeypatch):
    st = window.state
    user = _project(tmp_path, "ds.education")
    st.set_project(user)
    before = user.dataset.analysis_frame(list(user.dataset.variables)).copy()
    nres = len(user.results)
    studio = window.pages["Teaching Studio 2.0"]
    studio.open_lesson("method.C02")
    monkeypatch.setattr(window, "_discard_answer", lambda: (True, None))
    qtbot.mouseClick(studio.sandbox_btn, Qt.LeftButton)
    assert st.project is not user and st.project.settings["teaching_sandbox"]["dataset"] == "ds.wards"
    assert st.project.path is None
    assert len(user.results) == nres
    assert user.dataset.analysis_frame(list(user.dataset.variables)).equals(before)


def test_T06_sandbox_cancel_keeps_project(window, qtbot, tmp_path, monkeypatch):
    st = window.state
    user = _project(tmp_path, "ds.education")
    st.set_project(user)
    studio = window.pages["Teaching Studio 2.0"]
    studio.open_lesson("method.C02")
    monkeypatch.setattr(window, "_discard_answer", lambda: (False, None))
    qtbot.mouseClick(studio.sandbox_btn, Qt.LeftButton)
    assert st.project is user
