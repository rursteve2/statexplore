"""R01 / R06 through the real code window: three modes (educational analysis tab is the default), copy / save /
packages / explanation / consented export by clicking the real buttons, visible == saved bytes, no execution route,
no data by default, refusal after a real project switch; the inherited exact views are unchanged."""
from __future__ import annotations

import json

import pytest

from tests import v150_rcode_harness as H

pytestmark = pytest.mark.r


@pytest.fixture
def dialog(qtbot, r_session, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox, QWidget

    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.project import Project
    from statexplore.gui.pages.eda import CodeDialog
    from statexplore.gui.state import AppState

    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    ds = H.dataset(tmp_path, "basic")
    res, _ = run_analysis(r_session, ds, BY_KEY["t_welch"], {"dependent": ["score (pre)"], "group": ["grp:a"]}, {})
    st = AppState()
    st.set_project(Project(ds))
    owner = QWidget()
    owner.state = st
    qtbot.addWidget(owner)
    dlg = CodeDialog(res, owner, dataset=ds, project=st.project)
    yield dlg, res, ds, st
    dlg.close()
    del owner


def test_R01_three_modes_educational_default_exact_views_retained(dialog):
    from statexplore.export.code_views import VIEW_ORDER
    from statexplore.gui.edu_code_panel import TAB_ANALYSIS, TAB_FULL, TAB_TEMPLATE

    dlg, res, ds, st = dialog
    tabs = dlg.code_tabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == [TAB_ANALYSIS, TAB_TEMPLATE, TAB_FULL]
    assert tabs.currentIndex() == 0 and tabs.currentWidget() is dlg.edu_panel
    assert dlg.edu_panel.text.toPlainText().startswith("# Your analysis in R: Welch t-test")
    assert "Exact equivalent" in dlg.edu_panel.status_label.text()           # status shown before any copy
    assert [dlg.mode.itemData(i) for i in range(dlg.mode.count())] == list(VIEW_ORDER)
    assert dlg.text.toPlainText() == res.script                                # exact view unchanged
    assert "ILLUSTRATIVE TEMPLATE" in dlg.template_panel.text.toPlainText()


def test_R06_no_run_button_or_console_route(dialog):
    from PySide6.QtWidgets import QAbstractButton

    dlg = dialog[0]
    texts = [b.text().lower() for b in dlg.findChildren(QAbstractButton)]
    assert not any("run" in t or "console" in t or "execute" in t for t in texts), texts


def test_R06_copy_save_packages_explanation_by_clicking(dialog, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication, QFileDialog

    dlg = dialog[0]
    p = dlg.edu_panel
    p.copy_btn.click()
    assert QApplication.clipboard().text() == p.text.toPlainText() == p.edu.code
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(tmp_path / "mine.R"), ""))
    p.save_btn.click()
    assert (tmp_path / "mine.R").read_bytes() == p.text.toPlainText().encode("utf-8")   # visible == saved bytes
    p.pkg_btn.click()
    assert QApplication.clipboard().text().startswith("# Tested with: car 3.1-5")
    assert not p.explanation.isVisible()
    p.expl_btn.click()
    assert p.expl_btn.isChecked() and "Status: Exact equivalent" in p.explanation.toPlainText()


def test_R06_export_default_is_code_only_and_consent_adds_separate_data(dialog, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    dlg = dialog[0]
    p = dlg.edu_panel
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(tmp_path / "exp"))
    choice = {"text": None}

    def answer(box):              # the consent question: press the default (code only) or the consent button
        btn = box.defaultButton() if choice["text"] is None else next(
            b for b in box.buttons() if b.text() == choice["text"])
        btn.click()
        return 0
    monkeypatch.setattr(QMessageBox, "exec", answer)
    p.export_btn.click()
    out = sorted((tmp_path / "exp").iterdir())
    assert len(out) == 1 and sorted(f.name for f in out[0].iterdir()) == ["analysis.R", "bundle_inventory.json",
                                                                          "input_manifest.json"]
    assert (out[0] / "analysis.R").read_bytes() == p.text.toPlainText().encode("utf-8")
    choice["text"] = "Include data (I consent)"
    p.export_btn.click()
    new = [d for d in (tmp_path / "exp").iterdir() if d != out[0]]
    assert len(new) == 1 and (new[0] / "analysis_data.csv").is_file()
    man = json.loads((new[0] / "input_manifest.json").read_text(encoding="utf-8"))
    assert man["data_consent"] and man["data_file"] == "analysis_data.csv" and man["rows"] == 90
    run = H.run_fresh(new[0], {"t": "test$statistic"})
    assert run.returncode == 0 and H.close(run.values["t"][0], H.table_value(dialog[1], "Welch", "t"), 1e-9)


def test_R06_actions_refused_after_a_real_project_switch(dialog, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    from statexplore.core.project import Project

    dlg, res, ds, st = dialog
    calls = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: calls.append(1) or (str(tmp_path / "x.R"), ""))
    st.set_project(Project(H.dataset(tmp_path, "long")))
    dlg.edu_panel.save_btn.click()
    assert not (tmp_path / "x.R").exists() and calls == []
    assert dlg.edu_panel.export(folder=str(tmp_path / "e"), include_data=True) is None
    assert not (tmp_path / "e").exists()
