"""v1.5.0 M06 / migui item 6: projects with imputation sets are saved as format 3; save / reopen / autosave / recovery /
migration-on-copy through the GUI; projects without sets stay format 2 and old projects open unchanged. Real mice runs.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import hashlib  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402

from tests.test_v150_migui_gui import SECTION, _freeze_and_plan, _open, _pooled_lm, _run  # noqa: E402

pytestmark = pytest.mark.r
# v1.6.0 OWN-160-14: the sanitized replacement of the v1.3.4 Test50 fixture (identical except the stored import
# path prefix, which carried a third-party user-folder name)
FIX = Path(__file__).parent / "fixtures" / "v160" / "OWN160_14_sanitized" / "StatExplore_Test50S_Reproducibility.sxp"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.fixture
def windows(qtbot, tmp_path, monkeypatch):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "recovery"))
    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    made = []

    def make():
        w = MainWindow(AppState())
        made.append(w)
        return w

    yield make
    for w in made:
        page = w.pages[SECTION]
        qtbot.waitUntil(lambda: page.running is None, timeout=120000)
        w.state.wait_idle(120000)
        w.state.dirty = False
        w.state.shutdown_r()
        w.close()


def test_M06_format3_migration_on_copy_autosave_recovery_and_reopen(windows, qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core import persistence
    from statexplore.core.project import Project

    w = windows()
    page = _open(w, tmp_path)
    path = tmp_path / "study.sxp"
    assert w._save_to(path) and persistence.file_version(path) == 2          # no sets: format 2 unchanged
    v2_sha = _sha(path)
    assert w.open_project(str(path)) and w.state.project.loaded_version == 2
    _freeze_and_plan(page)
    s = _run(page, qtbot)
    res = _pooled_lm(page, qtbot)
    # autosave: a recovery copy (never the user's file) that holds the set and the pooled result
    w._autosave()
    assert _sha(path) == v2_sha
    (entry,) = persistence.recoverable()
    copy = Project.open(entry["file"])
    assert s.set_id in copy.imputation_sets.entries and any(r.id == res.id for r in copy.results)
    assert copy.imputation_sets.get(s.set_id).manifest_sha256 == s.manifest_sha256
    # recovery in a NEW session window (crash simulated: the first window's copy is left behind)
    w2 = windows()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    w2.recover_dialog()
    p2 = w2.state.project
    assert p2 is not None and s.set_id in p2.imputation_sets.entries and p2.path == path
    page2 = w2.pages[SECTION]
    assert page2.sets_table.rowCount() == 1 and page2.sets_table.item(0, 1).text() == "complete"
    assert page2.history.findData(res.id) >= 0
    # saving over the v2 file migrates on copy: the old file is kept as a backup, the new file is format 3
    assert w2._save_to(path)
    backup = tmp_path / "study.v2-backup.sxp"
    assert backup.is_file() and _sha(backup) == v2_sha and persistence.file_version(path) == 3
    old = Project.open(backup)                                             # the old project opens unchanged
    assert old.loaded_version == 2 and len(old.imputation_sets) == 0
    # reopen through the GUI: the set (trust root verified) and the dependent result are back
    assert w2.open_project(str(path))
    p3 = w2.state.project
    assert p3.loaded_version == 3 and p3.imputation_sets.get(s.set_id).completed(2).equals(s.completed(2))
    assert page2.sets_table.rowCount() == 1


def test_M06_old_v134_project_opens_unchanged_and_the_workspace_is_empty(windows, qtbot, tmp_path):
    import shutil

    from statexplore.core import persistence

    f = tmp_path / "old.sxp"
    shutil.copy(FIX, f)
    before = _sha(f)
    w = windows()
    assert w.open_project(str(f))
    page = w.pages[SECTION]
    assert len(w.state.project.imputation_sets) == 0 and page.sets_table.rowCount() == 0
    assert "[UI-MI-NO-SET]" in page.pool_note.text() and page.history.count() == 0
    assert _sha(f) == before and persistence.file_version(f) == w.state.project.loaded_version <= 2
