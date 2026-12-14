"""v1.5.1 store workstream through the REAL Missing Data & Imputation workspace (offscreen Qt, real mice runs).

SX150-AUD-022: a genuine v1.5.0 project copy whose stored archive is damaged (trust root unchanged) opens through
MainWindow.open_project; the historical pooled result stays viewable with its stored values, its replay is shown
unavailable with the integrity reason, the sets table shows the set unreadable, and inspect / export are refused with
the reason (deletion stays possible). An intact copy is the positive control.
SX150-AUD-020 / -021: the full GUI flow (freeze, plan, run, pooled analysis, save, reopen, export with consent) on user
columns named row_id / .imp / .id / größe; the exported long file keeps every user column and names its metadata
columns collision-free, as the status line and the export record say.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json  # noqa: E402
import shutil  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402

from tests.test_v150_migui_gui import SECTION, _freeze_and_plan, _run  # noqa: E402
from tests.test_v151_store import EXPECTED, FIX, _blob, _damaged_project, _rezip, _set_blob  # noqa: E402,F401
from tests.v151_store_data import dataset, frame  # noqa: E402

pytestmark = pytest.mark.r


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "recovery"))
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    w = MainWindow(AppState())
    yield w
    page = w.pages[SECTION]
    if page.running is not None:
        page.running["cancel"].set()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    w.state.wait_idle(120000)
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def _goto(w):
    from statexplore.gui.main_window import SECTIONS

    w.sidebar.setCurrentRow(SECTIONS.index(SECTION))
    return w.pages[SECTION]


def _history_html(page, result_id: str) -> str:
    i = page.history.findData(result_id)
    assert i >= 0
    page.history.setCurrentIndex(i)
    page._show_history()
    return page.pooled_view.toPlainText()


@pytest.mark.parametrize("case", ["member_checksum", "flipped_byte"])
def test_SX150_AUD_022_gui_damaged_set_history_kept_replay_unavailable_and_actions_refused(window, tmp_path, case):
    p, sid = _damaged_project(tmp_path, case)
    assert window.open_project(str(p))
    page = _goto(window)
    assert page.sets_table.rowCount() == 1
    assert page.sets_table.item(0, 1).text() == "unreadable [mi.store.integrity]"
    assert page.sets_table.item(0, 6).text() == "unavailable [mi.store.integrity]"
    text = _history_html(page, EXPECTED["result_id"])
    assert "Replay unavailable [mi.store.integrity]" in text and "integrity check" in text
    assert "Replay: available" not in text
    assert "Pooled estimates" in text                                   # the stored values are still shown
    page.sets_table.selectRow(0)
    page.inspect_consent.setChecked(True)
    page.export_consent.setChecked(True)
    page.delete_confirm.setChecked(True)
    page._sync()
    for btn, note in ((page.inspect_btn, page.inspect_note), (page.export_btn, page.export_note)):
        assert not btn.isEnabled() and "[mi.store.integrity]" in note.text()
    assert page.delete_btn.isEnabled()                                  # a damaged set can still be removed
    assert page.inspect() is None and page.export_set(str(tmp_path)) is None


def test_SX150_AUD_022_gui_positive_control_intact_copy_is_available(window, tmp_path):
    p, sid = _damaged_project(tmp_path, "intact")
    assert window.open_project(str(p))
    page = _goto(window)
    assert page.sets_table.item(0, 1).text() == "complete" and page.sets_table.item(0, 6).text() == "available"
    text = _history_html(page, EXPECTED["result_id"])
    assert "Replay: available" in text
    page.sets_table.selectRow(0)
    page.export_consent.setChecked(True)
    page._sync()
    assert page.export_btn.isEnabled()


def test_SX150_AUD_020_021_gui_full_flow_with_reserved_user_names(window, qtbot, tmp_path):
    import pandas as pd

    from statexplore.core.project import Project

    ds = dataset(tmp_path / "data.csv")
    window.state.set_project(Project(ds))
    page = _goto(window)
    _freeze_and_plan(page)
    s = _run(page, qtbot)
    assert s is not None and s.is_complete and s.manifest["schema"] == "sx-mi-set/2", page.run_note.text()
    assert list(s.original.columns) == list(frame().columns)
    page.analysis.setCurrentIndex(page.analysis.findData("lm"))
    dep = page.slot_widgets["dependent"]
    dep.combo.setCurrentIndex(dep.combo.findData("y"))
    page.slot_widgets["predictors"].selector.set_selected(["größe", ".id", "row_id"])
    page._sync()
    assert page.pool_btn.isEnabled(), page.pool_note.text()
    page.pool_btn.click()
    qtbot.waitUntil(lambda: page.running is None, timeout=180000)
    res = page.current_result
    assert res is not None and res.values["mi_pooled"]["status"] == "ok"
    path = tmp_path / "study.sxp"
    assert window._save_to(path)
    assert window.open_project(str(path))
    page = _goto(window)
    assert page.sets_table.item(0, 1).text() == "complete" and page.sets_table.item(0, 6).text() == "available"
    assert "Replay: available" in _history_html(page, res.id)
    out = tmp_path / "exports"
    out.mkdir()
    page.sets_table.selectRow(0)
    page.export_folder.setText(str(out))
    page.export_consent.setChecked(True)
    page.export_original.setChecked(True)
    page._sync()
    assert page.export_btn.isEnabled()
    folder = page.export_set()
    assert folder is not None
    st = page.status.text()
    assert ".sx_imp = 0" in st and "'.sx_imp'" in st and "'.sx_id'" in st and "unchanged" in st
    rec = json.loads((folder / "export_record.json").read_text(encoding="utf-8"))
    assert rec["metadata_columns"] == {"imputation": ".sx_imp", "row_id": ".sx_id"}
    long = pd.read_csv(folder / "imputations_long.csv", encoding="utf-8")
    assert list(long.columns) == [".sx_imp", ".sx_id"] + list(frame().columns)
    orig = frame()
    for k in range(0, s.m + 1):
        part = long[long[".sx_imp"] == k].reset_index(drop=True)
        assert part[".sx_id"].tolist() == list(range(len(orig)))
        assert part["row_id"].tolist() == orig["row_id"].tolist() and part[".imp"].tolist() == orig[".imp"].tolist()
        obs = orig[".id"].notna()
        assert part.loc[obs, ".id"].tolist() == orig.loc[obs, ".id"].tolist()
        if k == 0:
            assert part["y"].isna().tolist() == orig["y"].isna().tolist()       # the original, not imputed
        else:
            assert part["y"].notna().all()
