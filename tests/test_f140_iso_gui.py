"""v1.4.0 final, workstream ISO: B3-MAN-01 through the REAL Teaching Studio page (manual §4.2 TS4 / TI1 route).

A real MainWindow with its real AppState: projects are switched with the real `state.set_project` (project_changed),
the model is chosen with the page's real widgets (outcome combo, predictor / interaction check boxes, X axis and Lines
combos), Draw is a real `QAbstractButton.click()`, and the drawing runs in the application's own persistent R worker
on the real R thread pool. Gaussian continuous moderator (b1_teach_a) -> binary categorical moderator (b2_iso_a, then
b2_iso_c) -> Gaussian again. JN values are checked against an independent NumPy oracle. Synthetic data only."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402

from b2_iso_util import close_window, make_window, wait_until  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from test_f140_iso import JN_SENTENCES, files, jn_oracle, load  # noqa: E402,F401  (files: module fixture)


def _choose(page, outcome: str, preds: list[str], inter: tuple[str, str], x: str, lines: str) -> None:
    ed = page.editor
    ed.outcome.setCurrentIndex(ed.outcome.findData(outcome))
    for i in range(ed.vars.count()):
        it = ed.vars.item(i)
        it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in preds else Qt.Unchecked)
    for i in range(ed.inters.count()):
        it = ed.inters.item(i)
        it.setCheckState(Qt.Checked if frozenset(it.data(Qt.UserRole)) == frozenset(inter) else Qt.Unchecked)
    page.x.setCurrentIndex(page.x.findData(x))
    page.group.setCurrentIndex(page.group.findData(lines))
    assert page.x.currentData() == x and page.group.currentData() == lines


def _draw(page, st):
    before = len(st.project.results)
    assert page.draw_btn.isEnabled()
    page.draw_btn.click()
    wait_until(lambda: page.current is not None and len(st.project.results) == before + 1, timeout=240)
    return page.current[0]


@pytest.mark.r
def test_b3_man_01_real_gui_teaching_gaussian_then_binary(files, qtbot, tmp_path, monkeypatch):
    w, st = make_window(monkeypatch, tmp_path)
    infos: list = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: infos.append(a[2])))
    page = w.pages["Teaching Studio"]
    ora = jn_oracle(files["b1_teach_a.csv"], "x1", "x2", ["c", "h"], ["h"])
    try:
        for cycle in range(2):
            st.set_project(Project(load(files, "b1_teach_a.csv")))                  # project A
            _choose(page, "y", ["x1", "x2", "c", "h"], ("x1", "x2"), "x1", "x2")
            ra = _draw(page, st)
            shown = page.output.toPlainText()
            assert ora[3] in shown and ora[3] in ra.values["interpretation"], shown[:2000]
            jt = next(t for t in ra.tables if t.name == "Johnson-Neyman interval")
            assert jt.rows[0][0] == pytest.approx(ora[0], rel=1e-9) and jt.rows[0][1] == pytest.approx(ora[1], rel=1e-9)
            for name in ("b2_iso_a.csv", "b2_iso_c.csv"):                          # A -> B -> C project switches
                st.set_project(Project(load(files, name)))
                assert "Johnson" not in page.output.toPlainText()                     # A's output withdrawn
                _choose(page, "resp", ["x", "g"], ("x", "g"), "x", "g")
                rb = _draw(page, st)
                shown = page.output.toPlainText()
                assert rb.status.value in ("ok", "warning"), rb.messages
                assert not any(s in shown for s in JN_SENTENCES), f"{name}: stale JN shown: {shown[:1500]}"
                assert "Johnson" not in shown and "Johnson" not in json.dumps(rb.to_dict(), default=str)
                assert not any(s in rb.values["interpretation"] for s in JN_SENTENCES)
                assert "sx_disc" not in rb.script                                     # View Code: no JN code
                assert rb in st.project.results and len(st.project.results) == 1
        assert not infos, infos
    finally:
        close_window(w)
        st.shutdown_r()
