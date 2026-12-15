"""v1.6.0 workstream E - L01 GUI: the Structured Mixed Models workspace (guided builder -> editor -> preview -> fit) and
its visible typed refusals. Numbers are verified in test_v160_mixed_lmm.py / _glmm.py; here the GUI path."""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

from statexplore.core.importers import import_file

pytestmark = pytest.mark.r
PF113 = Path(__file__).parent / "fixtures" / "v160" / "PF113_struct_lmm"


@pytest.fixture
def window(qtbot, tmp_path):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    yield w
    w.state.wait_idle(120000)
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def test_L01_structured_workspace_guided_preview_fit_and_refusal(window, qtbot):
    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS

    assert SECTIONS.index("Structured Mixed Models") == SECTIONS.index("Mixed & Longitudinal Models") + 1
    ds = import_file(PF113 / "nested.csv")
    for c in ("x", "w", "y"):
        ds.set_variable_field(c, "measure", "continuous")
    window.state.set_project(Project(ds))
    page = window.pages["Structured Mixed Models"]
    # guided builder: site / person nested -> explicit blocks in the editor
    page.outcome.setCurrentIndex(page.outcome.findData("y"))
    page.predictors.set_selected(["x", "w"])
    page.group1.setCurrentIndex(page.group1.findData("site"))
    page.group2.setCurrentIndex(page.group2.findData("person"))
    page.relation.setCurrentIndex(page.relation.findData("nested"))
    page._guided()
    assert page.formula.toPlainText() == "y ~ 1 + x + w + (1 | site) + (1 | site:person)"
    assert page.method.currentData() == "REML" and page.inference.currentData() == "satterthwaite"   # visible defaults
    page._preview()
    text = page.output.toPlainText()
    assert "Design matrix" in text and "rank 3" in text and "Model equation" in text
    # crossed reading of reused local IDs without a declaration: refused with id, reason and alternative
    page.formula.setPlainText("y ~ x + (1 | site) + (1 | person)")
    page._run()
    assert "l01.nesting.ambiguous" in page.output.toPlainText() and "Supported alternative" in page.output.toPlainText()
    assert "l01.nesting.ambiguous" in page.note.text() and not page.note.isHidden()
    # free-form injection refused
    page.formula.setPlainText("y ~ x + system('x') + (1 | site)")
    page._preview()
    assert "l01.editor.free_form" in page.output.toPlainText()
    # fit the nested model
    page.formula.setPlainText("y ~ x + w + (1 | site/person)")
    page.current = None
    page._run()
    qtbot.waitUntil(lambda: page.current is not None, timeout=120000)
    assert page.current.kind == "mixed_structured" and page.current.status.value in ("ok", "warning")
    out = page.output.toPlainText()
    assert "Fixed effects" in out and "Fitted model equation" in out
