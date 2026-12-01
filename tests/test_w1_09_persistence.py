"""W1.09 persistence (Milestone B-08): validated atomic saves, rolling backups, autosave recovery copies.

Fault injection: failures while writing, during read-back validation and at the final replace must leave the previous
project file byte-identical and no temporary file behind. Oracles: file bytes / SHA-256 and directory listings, never the
application's own report of success.
"""
from __future__ import annotations

from conftest import close_main_window  # noqa: E402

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
    (kept,) = persistence.recoverable()                        # kept until the recovered work is saved / autosaved
    assert kept["session"] == "crashed-session"
    w.state.dirty = True
    w._autosave()
    (now,) = persistence.recoverable()                         # this session's copy replaced the crashed one
    assert now["session"] == w._session and _sha(f) == before
    assert w._save_to(f)
    assert persistence.recoverable() == [] and Project.open(f).settings["changed"] == 1
    close_main_window(w, qtbot)


# ------------------------------------------------------------------------------------------- ALPHA3-AUD4B corrections

@pytest.mark.parametrize("folder", ["a#b", "50%x", "sp ace"])
def test_aud4b_06_paths_with_hash_percent_space_save_and_open(tmp_path, folder):
    p = _project(tmp_path)
    d = tmp_path / folder
    d.mkdir()
    f = d / "p#1.sxp"
    p.save(f, backups=2)
    p.save(f, backups=2)
    assert len(Project.open(f).results) == 2
    assert sorted(x.name for x in tmp_path.iterdir()) == sorted([folder, "d.csv"])   # no stray file next to the folder


def test_aud4b_07_recovered_old_project_still_gets_its_migration_backup(tmp_path, monkeypatch, qtbot):
    from PySide6.QtWidgets import QMessageBox

    from statexplore.gui.main_window import MainWindow

    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "recovery"))
    f = tmp_path / "old.sxp"
    shutil.copy2(Path(__file__).parent / "fixtures" / "v1_0_project.sxp", f)
    original = _sha(f)
    p = Project.open(f)
    p.settings["edited"] = 1
    persistence.autosave(p, f, "crashed")
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    w.recover_dialog()
    assert w._save_to(f)
    mig = tmp_path / "old.v1-backup.sxp"
    assert mig.is_file() and _sha(mig) == original
    close_main_window(w, qtbot)


def test_aud4b_08_another_session_never_touches_a_crashed_sessions_copy(tmp_path, monkeypatch):
    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "recovery"))
    p = _project(tmp_path)
    f = tmp_path / "p.sxp"
    p.save(f)
    persistence.autosave(p, f, "crashed")
    persistence.autosave(p, f, "second")                       # same file, later session
    persistence.clear_autosave(f, "second")                    # the later session saves / discards
    (left,) = persistence.recoverable()
    assert left["session"] == "crashed"


def test_aud4b_09_failed_saves_keep_the_backup_history(tmp_path, monkeypatch):
    p = _project(tmp_path)
    f = tmp_path / "p.sxp"
    for i in range(4):
        p.settings["i"] = i
        p.save(f, backups=3)
    history = [_sha(b) for b in persistence.backups(f)]
    real = os.replace
    monkeypatch.setattr(os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError("locked"))
                        if str(b).endswith("p.sxp") else real(a, b))
    for _ in range(3):
        with pytest.raises(PermissionError):
            p.save(f, backups=3)
    assert [_sha(b) for b in persistence.backups(f)] == history


def test_aud4b_10_a_truncated_data_blob_is_caught_before_replacing(tmp_path, monkeypatch):
    p = _project(tmp_path)
    f = tmp_path / "p.sxp"
    p.save(f)
    before = _sha(f)
    real_write = Project._write

    def bad(self, con):
        real_write(self, con)
        con.execute("UPDATE data SET parquet = substr(parquet, 1, 40) WHERE id = 1")

    monkeypatch.setattr(Project, "_write", bad)
    with pytest.raises(persistence.SaveValidationError):
        p.save(f)
    assert _sha(f) == before


def test_aud4b_11_damaged_sidecars_are_skipped(tmp_path, monkeypatch):
    monkeypatch.setenv("STATEXPLORE_RECOVERY_DIR", str(tmp_path / "recovery"))
    p = _project(tmp_path)
    persistence.autosave(p, None, "a")
    persistence.autosave(p, tmp_path / "x.sxp", "b")
    infos = sorted((tmp_path / "recovery").glob("*.json"))
    infos[0].write_text("null", encoding="utf-8")
    import json

    meta = json.loads(infos[1].read_text(encoding="utf-8"))
    meta["saved_at"] = 12345                                    # mixed types must not break the sort
    infos[1].write_text(json.dumps(meta), encoding="utf-8")
    assert len(persistence.recoverable()) == 1
