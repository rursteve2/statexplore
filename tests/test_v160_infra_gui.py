"""v1.6.0 D01 / D02 GUI surfaces: derive confirmation, lineage panel, scale scoring tab (offscreen Qt)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("pytestqt")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QDialog  # noqa: E402

from statexplore.core.dataset import Dataset, SourceInfo  # noqa: E402
from statexplore.core.derive import DerivedSpec  # noqa: E402
from statexplore.core.importers import _infer_meta  # noqa: E402
from statexplore.core.project import Project  # noqa: E402
from statexplore.gui.state import AppState  # noqa: E402

PF = Path(__file__).resolve().parent / "fixtures" / "v160" / "PF105_scale_scoring"


def _state() -> AppState:
    df = pd.read_csv(PF / "data.csv", dtype={"pid": str})
    ds = Dataset(df, [_infer_meta(i, c, df[c]) for i, c in enumerate(df.columns)], SourceInfo("pf105.csv", "csv"))
    st = AppState()
    st.set_project(Project(ds))
    return st


def test_D01_gui_confirm_dialog_previews_and_lineage_panel_rederives(qtbot, monkeypatch):
    from statexplore.gui import derive_dialogs as D

    st = _state()
    ds = st.dataset
    spec = DerivedSpec("z1", "zscore", ["q01"])
    values, _s, flags = ds.preview_derived(spec)
    assert "z1" not in ds.variables                        # preview installs nothing
    dlg = D.ConfirmDeriveDialog(ds, spec, values, flags)
    qtbot.addWidget(dlg)
    assert dlg.preview.rowCount() == 12 and dlg.preview.columnCount() == 2
    ds.add_derived(spec, confirmed=True)
    changed = ds.raw.copy()
    changed.loc[0, "q01"] = 5.0
    ds.raw = changed
    panel = D.LineageDialog(ds, state=st)
    qtbot.addWidget(panel)
    row = [panel.table.item(r, 0).text() for r in range(panel.table.rowCount())].index("z1")
    assert panel.table.item(row, 4).text() == "stale" and panel.table.item(row, 6).text() == "yes"
    panel.table.selectRow(row)
    monkeypatch.setattr(D.ConfirmDeriveDialog, "exec", lambda self: QDialog.Accepted)
    panel._rederive()
    assert ds.lineage.node("z1").version == 2 and panel.table.item(row, 4).text() == "current"
    assert "v1" in panel.history.text() and "v2" in panel.history.text()


def test_D01_gui_derive_dialog_offers_v160_ops(qtbot):
    from statexplore.gui.derive_dialogs import DeriveDialog

    st = _state()
    dlg = DeriveDialog(st.dataset)
    qtbot.addWidget(dlg)
    ops = [dlg.op.itemData(i) for i in range(dlg.op.count())]
    assert {"reverse", "group_mean", "center_grand", "center_within", "between_grand"} <= set(ops)
    assert "scale_score" not in ops
    dlg.op.setCurrentIndex(ops.index("center_within"))
    dlg.name.setText("q01_w")
    dlg.group_var.setCurrentIndex(dlg.group_var.findData("employed"))
    for i in range(dlg.sources.count()):
        if dlg.sources.item(i).data(Qt.UserRole) == "q01":
            dlg.sources.item(i).setCheckState(Qt.Checked)
    dlg._accept()
    assert dlg.spec.params == {"eligible": [], "group": "employed"} and dlg.spec.op == "center_within"


def test_D02_gui_scale_tab_preview_confirm(qtbot):
    from statexplore.gui.pages.scale import ScalePage

    st = _state()
    page = ScalePage(st)
    qtbot.addWidget(page)
    page.name_edit.setText("A")
    for i in range(page.item_list.count()):
        it = page.item_list.item(i)
        if it.data(Qt.UserRole) in ("q01", "q02", "q03"):
            it.setCheckState(Qt.Checked)
    assert page.items.rowCount() == 3
    page.items.item(2, 3).setCheckState(Qt.Checked)               # q03 reversed (declared)
    page.preview()
    assert page.confirm_btn.isEnabled() and "scored" in page.message.text()
    page.confirm()
    ds = st.dataset
    assert "A_v1" in ds.variables and ds.lineage.node("A_v1").confirmed_by_user
    assert ds.scales["A"][0].confirmed_by_user and ds.scales["A"][0].item("q03").reverse
    page.items.item(0, 4).setText("2")                             # weight on one item only -> refused
    page.preview()
    assert "d02.score.weights_implicit" in page.message.text() and not page.confirm_btn.isEnabled()


def test_D01_gui_explorer_has_lineage_and_scale_tab(qtbot):
    from statexplore.gui.pages.dataset_explorer import DatasetExplorerPage

    st = _state()
    page = DatasetExplorerPage(st)
    qtbot.addWidget(page)
    tabs = [page.tabs.tabText(i) for i in range(page.tabs.count())]
    assert tabs[-1] == "Scale scoring" and json.dumps(tabs)


def test_D03_gui_inspector_and_long_to_wide(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from statexplore.gui.longitudinal_dialogs import LongitudinalInspectorDialog

    pf = Path(__file__).resolve().parent / "fixtures" / "v160" / "PF106_longitudinal"
    df = pd.read_csv(pf / "long.csv", dtype={"site": str, "pid": str, "date": str})
    ds = Dataset(df, [_infer_meta(i, c, df[c]) for i, c in enumerate(df.columns)], SourceInfo("long.csv", "csv"))
    dlg = LongitudinalInspectorDialog(ds)
    qtbot.addWidget(dlg)
    dlg.person.setCurrentIndex(dlg.person.findData("pid"))
    dlg.time.setCurrentIndex(dlg.time.findData("visit"))
    dlg.kind.setCurrentIndex(dlg.kind.findData("ordered_visit"))
    dlg.levels.setText("1, 2, 3, 4, 5")
    for i in range(dlg.values.count()):
        if dlg.values.item(i).data(Qt.UserRole) == "y":
            dlg.values.item(i).setCheckState(Qt.Checked)
    dlg.run_inspect()
    assert "300 persons" in dlg.report.toPlainText() and "absent" in dlg.report.toPlainText()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    dlg.run_wide()
    assert dlg.result_dataset is not None and len(dlg.result_dataset.raw) == 300
    assert dlg.result_dataset.provenance[-1]["confirmed_by_user"]
    dlg2 = LongitudinalInspectorDialog(ds)
    qtbot.addWidget(dlg2)
    dlg2.person.setCurrentIndex(dlg2.person.findData("local_id"))
    dlg2.group.setCurrentIndex(dlg2.group.findData("site"))
    dlg2.time.setCurrentIndex(dlg2.time.findData("visit"))
    dlg2.values.item([dlg2.values.item(i).data(Qt.UserRole) for i in range(dlg2.values.count())].index("y")
                     ).setCheckState(Qt.Checked)
    dlg2.units.setText("visits")
    dlg2.run_wide()
    assert "d03.keys.ambiguous_nesting" in dlg2.report.toPlainText() and dlg2.result_dataset is None
