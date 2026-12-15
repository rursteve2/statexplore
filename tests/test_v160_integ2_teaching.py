"""v1.6.0 workstream J (integ2): Teaching Studio 2.0 integration of the v1.6.0 methods.

- T01.lessons.D_scoring: lesson method.D02 (new, append-only) states what core.scoring computes; its numeric example is
  checked against native R by tests/test_v150_teach_library.py (r_check) and here against the production scoring.
- Every v1.6.0 family is reachable in the library at all four levels with its simulation (SIM12-SIM17), opened through
  the real Teaching Studio 2.0 page at every level.
- "Learn about this…" of every registered v1.6.0 workspace (gui.integration bar, real MainWindow) binds to the EXACT
  stored result the page shows, and after a project change the Studio shows no stale lesson link and a later click
  from the old page falls back to the general lesson (labelled).
"""
from __future__ import annotations

import pandas as pd
import pytest

from statexplore.teaching_library.render import load

FAMILY_LESSONS = {   # family -> (lessons, simulation)
    "reliability": (("method.R01", "method.R02", "method.R03", "method.R05", "method.R06", "method.R07",
                     "method.R08"), "SIM12"),
    "agreement": (tuple(f"method.A0{i}" for i in range(1, 10)), "SIM13"),
    "mixed": (("method.L02", "method.L04"), "SIM14"),
    "factor": (("method.F01", "method.F02", "method.F03", "method.F05", "method.F07", "method.F08", "method.F09"),
               "SIM15"),
    "longitudinal": (("method.L06", "method.L07", "method.L08"), "SIM16"),
    "power": (("method.P01", "method.P03", "method.P04", "method.P05", "method.P06"), "SIM17"),
    "mediation": (("method.M01", "method.M05"), None),
    "discovery": (("method.V01", "method.V02", "method.V03"), None),
    "scoring": (("method.D02",), None),
}


def test_J_T01_D02_scoring_lesson_matches_core_scoring():
    from statexplore.core import scoring

    lib = load()
    les = lib.lessons["method.D02"]
    v = les["numeric_example"]["values"]
    data = {"i1": [4, 3, 5, 2, 1], "i2": [5, None, 4, 2, 2], "i3": [2, 3, 1, None, 5], "i4": [4, 2, None, None, 1]}
    df = pd.DataFrame(data, dtype=float)
    base = {"items": ["i1", "i2", "i3", "i4"], "range": [1, 5], "reverse": ["i3"], "rule": "min_answered",
            "min_answered": {"count": 3}}
    mean = scoring.score(scoring.ScaleDefinition.from_simple("S", {**base, "aggregate": "mean"}), df.__getitem__)
    pro = scoring.score(scoring.ScaleDefinition.from_simple("S", {**base, "aggregate": "prorated_sum"}), df.__getitem__)
    assert abs(mean.scores.iloc[0] - v["r1_mean"]) < 1e-12 and abs(mean.scores.iloc[1] - v["r2_mean"]) < 1e-12
    assert abs(pro.scores.iloc[2] - v["r3_prorated"]) < 1e-12
    assert int(mean.scores.notna().sum()) == v["n_scored"] and pd.isna(mean.scores.iloc[3])
    # the lesson claims exactly the production scoring routes and teaches at four levels
    from statexplore.extensions import ws_integ2

    assert sorted(les["routes"]) == sorted(ws_integ2.TEACHING_ROUTES())
    assert set(les["levels"]) == {"beginner", "intermediate", "advanced", "mathematical"}
    # refusals named in the lesson are real refusal ids of core.scoring
    with pytest.raises(Exception, match="d02.score.inferred_direction"):
        scoring.ScaleDefinition.from_simple("S", {**base, "aggregate": "mean", "infer_direction": True})


def test_J_T01_every_v160_family_is_in_the_library_with_its_simulation():
    from statexplore.teaching_library import simulate

    lib = load()
    for fam, (lids, sim) in FAMILY_LESSONS.items():
        for lid in lids:
            assert lid in lib.lessons, (fam, lid)
            assert set(lib.lessons[lid]["levels"]) == {"beginner", "intermediate", "advanced", "mathematical"}
        if sim:
            assert any(sim in lib.lessons[lid].get("simulations", []) for lid in lids), (fam, sim)
            assert sim in simulate.CATALOG, sim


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


def test_J_T01_teaching_studio_opens_every_family_at_four_levels(window):
    ts = window.pages["Teaching Studio 2.0"]
    for fam, (lids, _sim) in FAMILY_LESSONS.items():
        for lid in lids[:2]:
            ts.open_lesson(lid)
            assert ts.lesson_id == lid
            for level in ("beginner", "intermediate", "advanced", "mathematical"):
                i = ts.level.findData(level)
                assert i >= 0
                ts.level.setCurrentIndex(i)
                txt = ts.lesson_view.toPlainText()
                assert len(txt) > 200 and "{{" not in txt, (lid, level)


def test_J_T05_every_v160_workspace_has_the_result_link_bar(window):
    from statexplore import extensions as ext

    for p in ext.pages():
        bar = getattr(window.pages[p.title], "result_links", None)
        assert bar is not None, p.title
        assert bar.learn_btn.text().startswith("Learn about this")


@pytest.mark.r
def test_J_T05_learn_binds_the_exact_result_and_never_shows_a_stale_lesson(window, r_session, tmp_path):
    from statexplore.core.project import Project
    from statexplore.gui import isolation
    from statexplore.gui.main_window import SECTIONS

    from test_v160_integ2_studio import run_key   # noqa: E402

    ds, res = run_key("rel_omega", r_session, tmp_path)
    st = window.state
    st.set_project(Project(ds))
    st.add_result(res, {})
    page = window.pages["Reliability"]
    page.current, page._ctx = res, isolation.capture(st)          # the page shows this stored result
    window.sidebar.setCurrentRow(SECTIONS.index("Reliability"))
    page.result_links.learn_btn.click()
    ts = window.pages["Teaching Studio 2.0"]
    assert window.sidebar.currentRow() == SECTIONS.index("Teaching Studio 2.0")
    assert ts.link is not None and ts.link.result is res
    assert ts.lesson_id == "method.R02"
    assert ts.context.text().startswith("Linked to the stored result shown in Reliability")
    # project change: the link is dropped at once, no stale lesson claims to be about the old result
    from statexplore.gui.pages.teaching_studio import STALE_LINK

    st.set_project(Project(ds))
    assert ts.link is None and ts.context.text() == STALE_LINK
    # a click from the page that still holds the OLD result opens the general lesson, labelled as such
    window.sidebar.setCurrentRow(SECTIONS.index("Reliability"))
    page.result_links.learn_btn.click()
    assert ts.link is None and "Linked to the stored result" not in ts.context.text()
    assert "not about a result" in ts.context.text() or "GENERIC" in ts.context.text()
    # the Studio button refuses the stale result too (visible reason)
    assert page.result_links.open_in_studio() is False and "No stored result" in page.result_links.note.text()


@pytest.mark.r
def test_J_T05_open_in_studio_from_a_workspace_draws_the_shown_result(window, r_session, tmp_path):
    from statexplore.core.project import Project
    from statexplore.gui import isolation
    from statexplore.gui.main_window import SECTIONS

    from test_v160_integ2_studio import run_key   # noqa: E402

    ds, res = run_key("agree_kappa", r_session, tmp_path)
    st = window.state
    st.set_project(Project(ds))
    st.add_result(res, {})
    page = window.pages["Agreement"]
    page.current, page._ctx = res, isolation.capture(st)
    assert page.result_links.open_in_studio() is True
    studio = window.pages["Visualization Studio"]
    assert window.sidebar.currentRow() == SECTIONS.index("Visualization Studio")
    assert studio.result_combo.currentData() == res.id and studio.panel_combo.count() >= 2
