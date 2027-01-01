"""v1.7.0 integration: Guided Assistant CFA / SEM entry, a separately versioned rule set v170-1 (the v1.6.0
versioning rule: rule sets c07-2 and v160-1 unchanged; their own tests stay as they are) in its own tab; every leaf
recommends a registered workspace with a teaching route that has a lesson, refused neighbours carry a declared SEM
refusal id; "Open CFA / SEM" shows the page only after confirmation and records rule set v170-1; nothing is built or
fitted. Also: the CFA / SEM page's "Learn about this" surface routes reach the SEM lessons."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QMessageBox

from statexplore.analysis import assistant as A
from statexplore.analysis import assistant_v160 as AV6
from statexplore.analysis import assistant_v170 as AV


def test_INTEG_GA_rule_set_versions_are_separate():
    assert AV.RULESET_VERSION == "v170-1" and AV6.RULESET_VERSION == "v160-1" and A.RULESET_VERSION == "c07-2"
    assert "CFA / SEM" not in AV6.PAGES                     # the v1.6.0 rule set did not grow


def test_INTEG_GA_every_leaf_recommends_a_registered_explained_target():
    from statexplore.analysis.sem import refusals as SR
    from statexplore.gui.main_window import SECTIONS
    from statexplore.teaching_library import load

    lib = load()
    leaves = list(AV.iter_leaves())
    assert len(leaves) == 2 + 4 * 4
    routes = set()
    for leaf in leaves:
        adv = AV.recommend(leaf)
        assert adv.status == "recommend" and adv.recommendations, leaf
        for r in adv.recommendations:
            assert r.target.page in SECTIONS and r.reason and r.when and r.limitations
            assert lib.lessons_for_route(r.target.route), r.target.route
            routes.add(r.target.route)
            for x in r.not_offered:
                rid = x[x.index("[") + 1:x.index("]")]
                assert rid in SR.definitions() and "supported alternative" in x
    assert {"sem:cfa", "sem:ordered", "sem:path", "sem:defined", "sem:multigroup", "registry:fa_efa"} <= routes
    mod = AV.recommend({"goal": "moderation"}).recommendations[0]
    assert any("[sem.model.latent_interaction]" in x for x in mod.not_offered)
    ordinal_missing = AV.recommend({"goal": "cfa", "items": "ordinal", "missing": "some"}).recommendations[0]
    assert any("[sem.options.ordinal_fiml]" in x for x in ordinal_missing.not_offered)


def test_INTEG_GA_invalid_answers_clarify():
    assert AV.recommend({"goal": "nope"}).status == "clarify"
    assert AV.recommend({"goal": "cfa"}).status == "incomplete"


@pytest.fixture
def window(qtbot, tmp_path):
    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    csv = tmp_path / "d.csv"
    csv.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    w = MainWindow(AppState())
    w.state.set_project(Project(import_file(csv)))
    yield w
    w.state.dirty = False
    w.close()


def test_INTEG_GA_gui_v170_tab_opens_cfa_sem_only_after_confirmation(window, monkeypatch):
    from statexplore.gui.main_window import SECTIONS

    page = window.pages["Guided Assistant"]
    # v1.8.0 successor edit (package E): the meta-analysis tab (rule set v180-1) follows this one
    assert [page.tabs.tabText(i) for i in range(page.tabs.count())][-3:] == ["CFA / SEM (v1.7.0)", "Meta-analysis (v1.8.0)",
                                                                                "Time, counts, accuracy (v1.9.0)"]   # v1.9.0 successor edit
    window.sidebar.setCurrentRow(SECTIONS.index("Guided Assistant"))
    p = page.v170
    page.tabs.setCurrentWidget(p)
    p.answer("goal", "groups")
    p.answer("items", "continuous")
    p.answer("missing", "none")
    assert p.advice.status == "recommend" and p.advice.recommendations[0].target.page == "CFA / SEM"
    btn, _t = p.open_buttons[0]
    n_res, n_log = len(window.state.project.results), len(window.state.project.settings.get("assistant_log", []))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.No))
    btn.click()
    assert window.sidebar.currentRow() == SECTIONS.index("Guided Assistant")
    assert len(window.state.project.settings.get("assistant_log", [])) == n_log
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    btn.click()
    assert window.sidebar.currentRow() == SECTIONS.index("CFA / SEM")
    assert len(window.state.project.results) == n_res and window.pages["CFA / SEM"].ctl.model is None
    log = window.state.project.settings["assistant_log"][-1]
    assert log["ruleset_version"] == "v170-1" and log["chosen"]["page"] == "CFA / SEM"


def test_INTEG_GA_learn_and_surface_routes_reach_the_sem_lessons(window):
    from statexplore.gui.integration import SURFACE_ROUTES
    from statexplore.gui.main_window import SECTIONS
    from statexplore.teaching_library import load

    lib = load()
    assert SURFACE_ROUTES["CFA / SEM"] and all(lib.lessons_for_route(r) for r in SURFACE_ROUTES["CFA / SEM"])
    assert window.pages["CFA / SEM"].result_links.learn_btn is not None
    p = window.pages["Guided Assistant"].v170
    p.answer("goal", "cfa")
    p.answer("items", "continuous")
    p.answer("missing", "some")
    lb, _t = p.learn_buttons[0]
    lb.click()
    ts = window.pages["Teaching Studio 2.0"]
    assert window.sidebar.currentRow() == SECTIONS.index("Teaching Studio 2.0")
    assert ts.lesson_id and ts.lesson_id.startswith("method.SEM")
