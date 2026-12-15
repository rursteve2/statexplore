"""v1.6.0 workstream J (integ2): Guided Assistant routes to every v1.6.0 method family (rule set v160-1).

Rule-level: every leaf of the v1.6.0 question tree recommends at least one target; every target is a REGISTERED
workspace of the running GUI (GUI_PAGES / Missing Data) and every production key exists in the capability registry;
every recommendation explains estimand, assumptions (where the registry has them) and limitations; every teaching
route of a recommendation has a lesson in the Teaching Studio 2.0 library; every "not offered" line resolves to a
declared refusal id; together the leaves reach every family (scoring, reliability, agreement, factor analysis,
structured mixed, longitudinal, mediation / moderation, power, MI, structured discovery). The inherited rule set
(c07-2, 614 leaves) is untouched (its tests: tests/test_a4_assistant.py, tests/test_a5_screen.py).

Real widgets (MainWindow, offscreen): the v1.6.0 tab asks only the necessary questions, a confirmed "Open" only SHOWS
the workspace (no analysis preselected, nothing fitted, D19), a declined one opens / records nothing, the record goes to
the project log with rule set v160-1, "Learn about this method" opens a lesson labelled as a recommendation, and the
inherited tab offers the v1.6.0 GLMM workspace next to its unchanged 'unsupported' advice for clustered counts.
"""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QMessageBox

from statexplore.analysis import assistant as A
from statexplore.analysis import assistant_v160 as AV


def _leaves():
    return list(AV.iter_leaves())


def test_J_GA_every_leaf_recommends_a_registered_explained_target():
    from statexplore.gui.main_window import SECTIONS
    from statexplore.teaching_library.render import load

    lib = load()
    pages, keys = set(), set()
    leaves = _leaves()
    assert len(leaves) >= 25
    for leaf in leaves:
        adv = AV.recommend(leaf)
        assert adv.status == "recommend" and adv.recommendations, leaf
        for r in adv.recommendations:
            t = r.target
            assert t.page in SECTIONS, t
            AV.validate_target(t)
            assert r.estimand and r.reason and r.when and r.limitations or not t.key, (leaf, t)
            assert t.route and lib.lessons_for_route(t.route), f"no lesson for route {t.route}"
            for x in r.not_offered:
                assert "supported alternative" in x and x.count("[") >= 1, x
            for a, title, why in r.alternatives:
                AV.validate_target(a)
                assert title and why
                keys.add(a.key)
            pages.add(t.page)
            keys.add(t.key)
    assert pages == set(AV.PAGES)
    assert {"rel_alpha", "rel_omega", "rel_omega_h", "rel_ordinal", "rel_kr", "agree_kappa", "agree_multi",
            "agree_kripp", "agree_icc", "agree_icc_vc", "agree_ba", "agree_ba_repeated", "agree_kendall", "fa_pca",
            "fa_efa", "fa_retention", "mixed_structured", "mixed_longitudinal", "mlmed_mediation",
            "mlmed_moderation"} <= keys


def test_J_GA_only_necessary_questions_and_never_auto_selection():
    assert [q.key for q in AV.next_questions({})] == ["goal"]
    assert [q.key for q in AV.next_questions({"goal": "agreement", "measure": "ranks"})] == []
    assert AV.recommend({"goal": "agreement", "measure": "ranks"}).recommendations[0].target.key == "agree_kendall"
    assert [q.key for q in AV.next_questions({"goal": "agreement", "measure": "continuous", "raters": "two",
                                              "incomplete": "no"})] == ["replicates"]
    # unsure dimensionality: the assistant does not pick a coefficient, it routes to the structure first
    r = AV.recommend({"goal": "reliability", "items": "interval", "dimension": "unsure"}).recommendations[0]
    assert r.target.page == "Factor Analysis" and r.target.key == "fa_retention"
    assert AV.recommend({"goal": "nonsense"}).status == "clarify"


def test_J_GA_supplements_never_change_the_inherited_advice():
    a = {"objective": "relationship", "survey": "no", "outcome": "count", "clusters": "yes", "missing": "none"}
    adv = A.recommend(a)
    assert adv.status == "unsupported" and "count" in adv.reason.lower()
    sup = AV.supplements(a, adv)
    assert [s.target.page for s in sup] == ["Structured Mixed Models"] and sup[0].target.key == "mixed_structured"
    assert A.recommend(a) == adv and A.RULESET_VERSION == "c07-2"
    # nothing for decided leaves or survey questions
    ok = next(x for x in A.iter_leaves() if A.recommend(x).status == "recommend")
    assert AV.supplements(ok, A.recommend(ok)) == []
    sv = {"objective": "relationship", "survey": "yes", "outcome": "count", "missing": "none"}
    assert AV.supplements(sv, A.recommend(sv)) == []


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


def _answer(monkeypatch, yes=True):
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes if yes else QMessageBox.No))


def test_J_GA_gui_v160_tab_opens_the_workspace_only_after_confirmation(window, monkeypatch):
    from statexplore.gui.main_window import SECTIONS

    page = window.pages["Guided Assistant"]
    window.sidebar.setCurrentRow(SECTIONS.index("Guided Assistant"))
    page.tabs.setCurrentWidget(page.v160)
    p = page.v160
    assert [k for k, b in p.boxes.items() if not b.isHidden()] == ["goal"]
    p.answer("goal", "reliability")
    assert {k for k, b in p.boxes.items() if not b.isHidden()} == {"goal", "items"}
    p.answer("items", "ordinal")
    assert {k for k, b in p.boxes.items() if not b.isHidden()} == {"goal", "items", "dimension"}
    p.answer("dimension", "one")
    assert p.advice.status == "recommend" and p.advice.recommendations[0].target.key == "rel_ordinal"
    btn, t = p.open_buttons[0]
    n_results, n_log = len(window.state.project.results), len(window.state.project.settings.get("assistant_log", []))
    _answer(monkeypatch, yes=False)
    btn.click()
    assert window.sidebar.currentRow() == SECTIONS.index("Guided Assistant")
    assert len(window.state.project.settings.get("assistant_log", [])) == n_log
    _answer(monkeypatch, yes=True)
    btn.click()
    assert window.sidebar.currentRow() == SECTIONS.index("Reliability")
    assert len(window.state.project.results) == n_results               # nothing fitted
    log = window.state.project.settings["assistant_log"][-1]
    assert log["ruleset_version"] == "v160-1" and log["chosen"]["page"] == "Reliability"
    assert log["answers"] == {"goal": "reliability", "items": "ordinal", "dimension": "one"}


def test_J_GA_gui_learn_opens_a_recommendation_lesson(window):
    from statexplore.gui.main_window import SECTIONS

    page = window.pages["Guided Assistant"]
    p = page.v160
    p.answer("goal", "mediation")
    p.answer("med_type", "mediation")
    lb, t = p.learn_buttons[0]
    lb.click()
    ts = window.pages["Teaching Studio 2.0"]
    assert window.sidebar.currentRow() == SECTIONS.index("Teaching Studio 2.0")
    assert ts.lesson_id and ts.lesson_id.startswith("method.M")
    assert "Recommendation from Guided Assistant" in ts.context.text()


def test_J_GA_gui_inherited_tab_shows_the_v160_glmm_supplement(window, monkeypatch):
    from statexplore.gui.main_window import SECTIONS

    page = window.pages["Guided Assistant"]
    for k, v in (("objective", "relationship"), ("survey", "no"), ("outcome", "count"), ("clusters", "yes"),
                 ("missing", "none")):
        page.answer(k, v)
    assert page.advice.status == "unsupported"                         # the inherited advice, unchanged
    assert len(page.supplement_buttons) == 1
    btn, t = page.supplement_buttons[0]
    assert t.page == "Structured Mixed Models"
    _answer(monkeypatch, yes=True)
    btn.click()
    assert window.sidebar.currentRow() == SECTIONS.index("Structured Mixed Models")
