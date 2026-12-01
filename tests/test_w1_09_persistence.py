"""W1.09 persistence (Milestone B-08): validated atomic saves, rolling backups, autosave recovery copies.

Fault injection: failures while writing, during read-back validation and at the final replace must leave the previous
project file byte-identical and no temporary file behind. Oracles: file bytes / SHA-256 and directory listings, never the
application's own report of success.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from statexplore.core import persistence
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.core.schema import AnalysisResult, EngineInfo

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _project(tmp_path, n_results=2) -> Project:
    csv = tmp_path / "d.csv"
    pd.DataFrame({"y": [1.0, 2.0, 4.0, 7.0], "g": list("aabb")}).to_csv(csv, index=False)
    p = Project(import_file(csv))
    for i in range(n_results):
        p.add_result(AnalysisResult(kind="lm", title=f"r{i}", engine=EngineInfo("R", "R test"), script="x <- 1\n",
                                    inputs={"analysis": "lm", "variables": {}, "options": {}}))
    return p


def _temps(folder: Path) -> list[Path]:
    return [p for p in folder.iterdir() if p.name.endswith(".sxp.tmp")]


def test_save_roundtrip_is_validated(tmp_path):
    p = _project(tmp_path)
    f = tmp_path / "p.sxp"
    p.save(f)
    q = Project.open(f)
    assert [r.id for r in q.results] == [r.id for r in p.results] and not _temps(tmp_path)


@pytest.mark.parametrize("stage", ["write", "validate", "replace"])
def test_failed_save_leaves_previous_file_untouched(tmp_path, monkeypatch, stage):
    p = _project(tmp_path)
    f = tmp_path / "p.sxp"
    p.save(f)
    before = _sha(f)
    p.add_result(AnalysisResult(kind="lm", title="new", engine=EngineInfo("R", "R test"), script="x\n",
                                inputs={"analysis": "lm", "variables": {}, "options": {}}))
    if stage == "write":
        monkeypatch.setattr(Project, "_write", lambda self, con: (_ for _ in ()).throw(OSError("disk full")))
    elif stage == "validate":
        monkeypatch.setattr(persistence, "validate_written",
                            lambda *a, **k: (_ for _ in ()).throw(persistence.SaveValidationError("bad read-back")))
    else:
        real = os.replace
        monkeypatch.setattr(os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError("locked"))
                            if str(b).endswith("p.sxp") else real(a, b))
    with pytest.raises(OSError):
        p.save(f, backups=3)
    assert _sha(f) == before and not _temps(tmp_path)
    assert len(Project.open(f).results) == 2


def test_validation_detects_a_truncated_write(tmp_path, monkeypatch):
    """The real validator (not mocked): a write that silently loses a result row is refused before replacing."""
    p = _project(tmp_path, n_results=3)
    f = tmp_path / "p.sxp"
    p.save(f)
    before = _sha(f)
    real_write = Project._write

    def lossy(self, con):
        real_write(self, con)
        con.execute("DELETE FROM results WHERE seq = 2")

    monkeypatch.setattr(Project, "_write", lossy)
    with pytest.raises(persistence.SaveValidationError, match="expected"):
        p.save(f)
    assert _sha(f) == before and not _temps(tmp_path)


def test_rolling_backups_keep_the_newest_and_the_migration_copy(tmp_path):
    src = Path(__file__).parent / "fixtures" / "v1_0_project.sxp"
    f = tmp_path / "old.sxp"
    shutil.copy2(src, f)
    original = _sha(f)
    p = Project.open(f)
    versions = []
    for i in range(7):
        p.settings["i"] = i
        p.save(f, backups=3)
        versions.append(_sha(f))
    mig = tmp_path / "old.v1-backup.sxp"
    assert mig.is_file() and _sha(mig) == original              # migration copy of the 1.0 file, never pruned
    kept = persistence.backups(f)
    assert len(kept) == 3
    assert [_sha(b) for b in kept] == versions[-4:-1]          # the three versions replaced most recently, in order
    p.save(f, backups=0)
    assert len(persistence.backups(f)) == 3                    # backups disabled: nothing added, nothing pruned


def test_copy_save_never_moves_the_project(tmp_path):
    p = _project(tmp_path)
    f = tmp_path / "p.sxp"
    p.save(f)
    before = _sha(f)
    p.settings["x"] = 1
    copy = tmp_path / "rec" / "c.sxp"
    p.save(copy, as_copy=True, backups=5)
    assert p.path == f and _sha(f) == before and Project.open(copy).settings["x"] == 1
    assert not persistence.backup_dir(f).exists() and not persistence.backup_dir(copy).exists()


def test_autosave_recovery_cycle(tmp_path, monkeypatch):
    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "recovery"))
    p = _project(tmp_path)
    f = tmp_path / "p.sxp"
    p.save(f)
    before = _sha(f)
    p.settings["unsaved"] = True
    rec = persistence.autosave(p, f, "s1")
    assert _sha(f) == before and p.path == f                   # the user's file is never written by autosave
    (entry,) = persistence.recoverable()
    assert entry["original"] == str(f) and entry["results"] == 2 and Path(entry["file"]) == rec
    assert Project.open(rec).settings["unsaved"] is True
    untitled = _project(tmp_path)
    persistence.autosave(untitled, None, "s1")
    assert len(persistence.recoverable()) == 2
    persistence.clear_autosave(f, "s1")
    (left,) = persistence.recoverable()
    assert left["original"] is None
    (Path(left["info"])).write_text("{broken", encoding="utf-8")   # an unreadable sidecar is ignored, not fatal
    assert persistence.recoverable() == []


def test_gui_recovery_opens_as_unsaved_and_saving_is_explicit(tmp_path, monkeypatch, qtbot):
    from PySide6.QtWidgets import QMessageBox

    from statexplore.gui.main_window import MainWindow

    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "recovery"))
    p = _project(tmp_path)
    f = tmp_path / "p.sxp"
    p.save(f)
    before = _sha(f)
    p.settings["changed"] = 1
    persistence.autosave(p, f, "crashed-session")
    w = MainWindow()
    qtbot.addWidget(w)
    assert w.autosave_timer.isActive() == (w.persistence_setting("autosave_minutes") > 0)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    w.recover_dialog()
    assert w.state.project is not None and w.state.project.path == f and w.state.dirty
    assert w.state.project.settings["changed"] == 1 and _sha(f) == before
    assert persistence.recoverable() == []                     # consumed; a new autosave will be written if needed
    w.state.dirty = True
    w._autosave()
    assert len(persistence.recoverable()) == 1 and _sha(f) == before
    assert w._save_to(f)
    assert persistence.recoverable() == [] and Project.open(f).settings["changed"] == 1
    w.state.dirty = False
    w.close()
