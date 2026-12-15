"""v1.6.0 workstream J (integ2): a simulation power curve stored as a project result ON USER REQUEST.

Real widgets: the Simulation Power page runs a small curve in the background, "Store curve in project" adds it to the
open project, the Visualization Studio lists it and draws the curve with its Monte Carlo intervals (ggplot2 renderer
mark verification), the stored record survives a save / reopen, an edited curve is refused (SHA-256 binding), and the
Word report contains its table. Oracle for the interval: an independent Wilson interval (statsmodels) of the stored
valid / attempts counts is not applicable under adaptive stopping, so the fixed-mode run is used and the stored bounds
are recomputed with statsmodels' proportion_confint(method="wilson")."""
from __future__ import annotations

import pytest

pytest.importorskip("pytestqt")

from statexplore.core.project import Project  # noqa: E402
from statexplore.gui.state import AppState  # noqa: E402


@pytest.fixture
def stored(qtbot, tmp_path):
    from statexplore.core.importers import import_file
    from statexplore.gui.pages.sim_power import SimPowerPage

    csv = tmp_path / "d.csv"
    csv.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    st = AppState()
    st.set_project(Project(import_file(csv)))
    pg = SimPowerPage(st)
    qtbot.addWidget(pg)
    pg.mode.setCurrentIndex(pg.mode.findData("fixed"))
    pg.reps.setValue(8)
    pg.batch.setValue(4)
    pg.arm0.setValue(5)
    pg.arm1.setValue(5)
    pg.sizes.setText("4")
    pg.grid.setText("3, 5")
    assert pg.store_curve() is None                        # nothing to store yet (stated)
    assert "Run a power curve first" in pg.status.text()
    pg.run_curve()
    qtbot.waitUntil(lambda: pg.running is None, timeout=180000)
    n0 = len(st.project.results)
    pg.store_btn.click()
    assert len(st.project.results) == n0 + 1
    yield st, pg, st.project.results[-1]
    st.wait_idle(60000)
    st.shutdown_r()


@pytest.mark.r
def test_J_P_store_curve_studio_draws_it_and_reopen_keeps_it(stored, qtbot, tmp_path):
    from statsmodels.stats.proportion import proportion_confint

    from statexplore.gui.pages.studio import StudioPage
    from statexplore.viz import typed_viz as TV

    st, pg, res = stored
    c = pg.last["result"]
    assert res.kind == "sim_power_curve" and res.values["power_curve"]["curve"] == c
    assert res.values["power_curve"]["sha256"] == TV.curve_digest(c)
    assert res.inputs["grid"] == [3, 5] and res.inputs["spec"]["dgp"] and res.inputs["settings"]["replicates"] == 8
    t = next(t for t in res.tables if t.name == "Power curve")
    for row, p in zip(t.rows, c["points"]):
        k = round(p["power"] * p["attempts"])
        lo, hi = proportion_confint(k, p["attempts"], alpha=0.05, method="wilson")
        assert row[0] == p["n"] and abs(row[3] - lo) < 1e-9 and abs(row[4] - hi) < 1e-9
    page = StudioPage(st)
    qtbot.addWidget(page)
    page.show()
    page.engine.setCurrentIndex(page.engine.findData("ggplot2"))
    page.mode.setCurrentIndex(page.mode.findData("result"))
    page.result_combo.setCurrentIndex(page.result_combo.findData(res.id))
    page._fill_panels()
    assert page.panel_combo.count() == 1
    page.generate()
    qtbot.waitUntil(lambda: bool(page.last) and page.last.get("folder") == page._workdir / f"g{page.generation}",
                    timeout=180000)
    assert page.last["problems"] == [[]] and page.last["payload"].source["result_id"] == res.id
    iv = next(ly for ly in page.last["payload"].layers if ly.id == "interval")
    assert iv.rows["lo"] == [p["low"] for p in c["points"]]
    path = tmp_path / "p.sxp"
    st.project.save(path)
    again = Project.open(path)
    r2 = next(r for r in again.results if r.id == res.id)
    assert TV.payloads(r2, again)[0].payload_id == page.last["payload"].payload_id


@pytest.mark.r
def test_J_P_edited_curve_is_refused_and_word_report_has_the_table(stored, tmp_path):
    from docx import Document

    from statexplore.export.exporters import write_docx
    from statexplore.viz import payload as P
    from statexplore.viz import typed_viz as TV

    st, pg, res = stored
    write_docx([res], {}, tmp_path / "r.docx")
    doc = Document(str(tmp_path / "r.docx"))
    heads = [p.text for p in doc.paragraphs]
    assert "Power curve" in heads and "Decision" in heads
    assert any("fits no project data" in h for h in heads)
    from statexplore.teaching_library import render as TR

    link = TR.lessons_for_result(res)               # "Learn about this" reaches the simulation-power lesson
    assert link.specific and link.routes[0] == "simpower:curve" and any(x.startswith("method.P") for x in link.lessons)
    res.values["power_curve"]["curve"]["points"][0]["power"] = 0.999
    with pytest.raises(P.PayloadError, match="SHA-256"):
        TV.payloads(res, st.project)
