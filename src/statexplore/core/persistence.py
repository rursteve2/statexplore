"""Project persistence safety (W1.09, Milestone B-08): validated atomic saves, rolling backups, autosave recovery.

- Save: the project is written to a temporary file in the SAME folder, flushed to disk, then VALIDATED by reading it
  back (SQLite integrity check, format / version, one row per result, variable and typed record) before it atomically
  replaces the target. On any failure the previous file is untouched and the temporary file is removed.
- Backups: before a save replaces an existing project file, the previous version is copied into
  `<name>.backups/<name>.<timestamp>.sxp` next to it; only the newest `keep` (default 5, configurable, 0 = none) are
  kept. Migration backups (`<name>.v<N>-backup.sxp`, written once when an older-format file is first overwritten) live
  outside that folder and are never pruned.
- Autosave: a dirty project is written every few minutes (default 5, configurable, 0 = off) to a RECOVERY copy in the
  per-user recovery folder, never over the user's file, and without changing the project's own path. A normal save or a
  deliberate discard removes the recovery copy; after a crash the next start lists it and offers to reopen it as an
  unsaved project. Nothing is sent anywhere (local files only).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_BACKUPS = 5
DEFAULT_AUTOSAVE_MINUTES = 5
_STAMP = re.compile(r"^(?P<stem>.+)\.(?P<ts>\d{8}-\d{6}-\d{6})\.sxp$")


class SaveValidationError(OSError):
    """The freshly written file did not read back correctly; the original was left untouched."""


def fsync_file(path: Path) -> None:
    fd = os.open(str(path), os.O_RDWR | getattr(os, "O_BINARY", 0))   # Windows fsync needs a writable handle
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def validate_written(tmp: Path, expect: dict[str, int], fmt: str, version: int) -> None:
    """Read the just-written file back before it may replace anything."""
    try:
        con = sqlite3.connect(f"file:{tmp.resolve().as_posix()}?mode=ro", uri=True)
        try:
            (ok,) = con.execute("PRAGMA quick_check").fetchone()
            meta = {k: json.loads(v) for k, v in con.execute("SELECT key, value FROM meta")}
            counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in expect}
        finally:
            con.close()
    except sqlite3.DatabaseError as e:
        raise SaveValidationError(f"the written project could not be read back ({e}); the original file is unchanged") from e
    if ok != "ok" or meta.get("format") != fmt or meta.get("version") != version:
        raise SaveValidationError("the written project failed its integrity check; the original file is unchanged")
    if counts != expect:
        raise SaveValidationError(f"the written project has {counts}, expected {expect}; the original file is unchanged")


def backup_dir(path: Path) -> Path:
    return path.parent / f"{path.stem}.backups"


def backups(path: Path) -> list[Path]:
    """Rolling backups of `path`, oldest first."""
    d = backup_dir(Path(path))
    if not d.is_dir():
        return []
    stem = Path(path).stem
    found = [p for p in d.iterdir() if p.is_file() and (m := _STAMP.match(p.name)) and m.group("stem") == stem]
    return sorted(found, key=lambda p: _STAMP.match(p.name).group("ts"))


def rotate_backups(path: Path, keep: int) -> Path | None:
    """Copy the current `path` into its backup folder and prune to the newest `keep`. Returns the new backup."""
    path = Path(path)
    if keep <= 0 or not path.is_file():
        return None
    d = backup_dir(path)
    d.mkdir(exist_ok=True)
    ts = _dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = d / f"{path.stem}.{ts}.sxp"
    shutil.copy2(path, dest)
    for old in backups(path)[:-keep]:
        old.unlink(missing_ok=True)
    return dest


# ---- autosave / recovery ---------------------------------------------------------------------------------------

def recovery_dir() -> Path:
    env = os.environ.get("STATEXPLORE_RECOVERY_DIR")
    if env:
        return Path(env)
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) / "StatExplore" / "recovery") if base else Path.home() / ".statexplore" / "recovery"


def _key(original: Path | None, session: str) -> str:
    text = str(Path(original).resolve()).lower() if original else f"untitled:{session}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]


def autosave(project: Any, original: Path | None, session: str) -> Path:
    """Write a recovery copy of `project` (never the user's file; the project's own path is unchanged)."""
    d = recovery_dir()
    d.mkdir(parents=True, exist_ok=True)
    key = _key(original, session)
    target = d / f"{key}.sxp"
    project.save(target, as_copy=True)
    from .. import __version__

    info = {"original": str(original) if original else None, "saved_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "statexplore": __version__, "results": len(project.results)}
    tmp = d / f"{key}.json.tmp"
    tmp.write_text(json.dumps(info, indent=1), encoding="utf-8")
    os.replace(tmp, d / f"{key}.json")
    return target


def clear_autosave(original: Path | None, session: str) -> None:
    d = recovery_dir()
    key = _key(original, session)
    for suffix in (".sxp", ".json"):
        (d / f"{key}{suffix}").unlink(missing_ok=True)


def recoverable() -> list[dict[str, Any]]:
    """Recovery copies left by a session that did not end normally, newest first."""
    d = recovery_dir()
    if not d.is_dir():
        return []
    out = []
    for info in d.glob("*.json"):
        f = info.with_suffix(".sxp")
        try:
            meta = json.loads(info.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if f.is_file():
            out.append({**meta, "file": f, "info": info})
    return sorted(out, key=lambda m: m.get("saved_at") or "", reverse=True)


def discard(entry: dict[str, Any]) -> None:
    for k in ("file", "info"):
        Path(entry[k]).unlink(missing_ok=True)
