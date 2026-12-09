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


def ro_uri(path: Path) -> str:
    """Read-only SQLite URI for any local or UNC path; '#', '%', '?' and spaces are percent-encoded (AUD4B-06: an
    unencoded '#' cut the path and created a stray file)."""
    from urllib.parse import quote

    s = Path(path).resolve().as_posix()
    return "file:" + quote(("//" + s) if s.startswith("//") else s, safe="/:") + "?mode=ro"


def fsync_file(path: Path) -> None:
    fd = os.open(str(path), os.O_RDWR | getattr(os, "O_BINARY", 0))   # Windows fsync needs a writable handle
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def validate_written(tmp: Path, expect: dict[str, int], fmt: str, version: int) -> None:
    """Read the just-written file back before it may replace anything."""
    try:
        con = sqlite3.connect(ro_uri(tmp), uri=True)
        try:
            (ok,) = con.execute("PRAGMA quick_check").fetchone()
            meta = {k: json.loads(v) for k, v in con.execute("SELECT key, value FROM meta")}
            counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in expect if t != "data_rows"}
            if "data_rows" in expect:   # AUD4B-10: the data blob itself must be a readable table of the right size
                import io

                import pyarrow.parquet as pq

                (blob,) = con.execute("SELECT parquet FROM data WHERE id = 1").fetchone()
                counts["data_rows"] = pq.read_table(io.BytesIO(blob)).num_rows   # every page decodes (AUD4B-10)
                for table, col in (("results", "result"), ("variables", "meta"), ("changes", "change")):
                    for (text,) in con.execute(f"SELECT {col} FROM {table}"):
                        json.loads(text)                                     # every stored JSON row parses
        finally:
            con.close()
    except Exception as e:  # noqa: BLE001 - any read-back failure (SQLite, parquet, JSON) is a failed save
        raise SaveValidationError(f"the written project could not be read back ({e}); the original file is unchanged") from e
    if ok != "ok" or meta.get("format") != fmt or meta.get("version") != version:
        raise SaveValidationError("the written project failed its integrity check; the original file is unchanged")
    if counts != expect:
        raise SaveValidationError(f"the written project has {counts}, expected {expect}; the original file is unchanged")


def file_version(path: Path) -> int | None:
    """The format version stored in a project file (None if it cannot be read)."""
    try:
        con = sqlite3.connect(ro_uri(path), uri=True)
        try:
            row = con.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()
        finally:
            con.close()
        v = json.loads(row[0]) if row else None
        return v if isinstance(v, int) and not isinstance(v, bool) else None
    except Exception:  # noqa: BLE001
        return None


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


def copy_backup(path: Path, keep: int) -> Path | None:
    """Copy the current `path` into its backup folder (before a save replaces it). Best effort: a folder that cannot be
    created or written never blocks the save (AUD4B-12); returns the copy, or None."""
    path = Path(path)
    if keep <= 0 or not path.is_file():
        return None
    try:
        d = backup_dir(path)
        d.mkdir(exist_ok=True)
        ts = _dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        dest = d / f"{path.stem}.{ts}.sxp"
        part = d / f".{dest.name}.partial"          # never matched by backups(): a failed copy cannot prune history
        try:
            shutil.copy2(path, part)
            os.replace(part, dest)                   # AUD5-04: a backup appears only when it is complete
        except OSError:
            part.unlink(missing_ok=True)
            return None
        return dest
    except OSError:
        return None


def prune_backups(path: Path, keep: int) -> None:
    """Keep the newest `keep` rolling backups -- only after a save succeeded (AUD4B-09: failed saves pruned history)."""
    for old in backups(path)[:-keep] if keep > 0 else []:
        try:
            old.unlink(missing_ok=True)
        except OSError:
            pass


def rotate_backups(path: Path, keep: int) -> Path | None:
    dest = copy_backup(path, keep)
    prune_backups(path, keep)
    return dest


def clean_stale_temps(folder: Path, hours: float = 24.0) -> None:
    """Remove our own '*.sxp.tmp' files left by a crash during a save, once they are a day old (AUD4B-12). Each entry
    is judged on its own (B2-HIST-D01): a folder with that name, or a stale file that cannot be removed (read-only,
    locked), is skipped and never stops the cleaning of the others."""
    import time

    try:
        found = list(Path(folder).glob("tmp*.sxp.tmp"))
    except OSError:
        return
    for t in found:
        try:
            if t.is_file() and time.time() - t.stat().st_mtime > hours * 3600:
                t.unlink(missing_ok=True)
        except OSError:
            continue


# ---- autosave / recovery ---------------------------------------------------------------------------------------

def recovery_dir() -> Path:
    env = os.environ.get("STATEXPLORE_RECOVERY_DIR")
    if env:
        return Path(env)
    from .profile import profile_dir

    prof = profile_dir()
    if prof is not None:            # alpha.6 isolated profile
        return prof / "recovery"
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) / "StatExplore" / "recovery") if base else Path.home() / ".statexplore" / "recovery"


def _key(original: Path | None, session: str) -> str:
    """Per path AND per session (AUD4B-08): another session working on the same file can never overwrite or delete a
    crashed session's recovery copy."""
    text = (str(Path(original).resolve()).lower() if original else "untitled") + f"|{session}"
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
            "statexplore": __version__, "results": len(project.results), "session": session, "pid": os.getpid(),
            "loaded_version": int(getattr(project, "loaded_version", 0) or 0)}   # AUD4B-07: migration backup still due
    tmp = d / f"{key}.json.tmp"
    tmp.write_text(json.dumps(info, indent=1), encoding="utf-8")
    os.replace(tmp, d / f"{key}.json")
    return target


def clear_autosave(original: Path | None, session: str) -> None:
    d = recovery_dir()
    key = _key(original, session)
    for suffix in (".sxp", ".json"):
        (d / f"{key}{suffix}").unlink(missing_ok=True)


def recoverable(exclude_session: str | None = None) -> list[dict[str, Any]]:
    """Recovery copies left by another session (one that did not end normally, or another open window), newest first;
    `exclude_session` hides the running session's own copies (AUD5-08)."""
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
        if isinstance(meta, dict) and f.is_file() and (exclude_session is None or meta.get("session") != exclude_session):
            pid = meta.get("pid")
            # AUD7-02: a running process with that pid MAY be another open window (or a reused pid): such copies are
            # still offered, labelled, and can be opened or kept but never deleted from the dialog
            live = isinstance(pid, int) and not isinstance(pid, bool) and pid > 0 and pid != os.getpid() and _pid_alive(pid)
            out.append({**meta, "file": f, "info": info, "possibly_live": live})   # AUD4B-11: damaged ones skipped
    return sorted(out, key=lambda m: str(m.get("saved_at") or ""), reverse=True)


def _pid_alive(pid: int) -> bool:
    """Is that process still running? (another open StatExplore window: its copy is live, not left over; AUD5-08)"""
    try:
        return _pid_alive_raw(pid)
    except Exception:  # noqa: BLE001 - unknown means "not known to be alive"
        return False


def _pid_alive_raw(pid: int) -> bool:
    if os.name == "nt":
        import ctypes

        h = ctypes.windll.kernel32.OpenProcess(0x00100000, False, pid)   # SYNCHRONIZE
        if not h:
            return False
        try:
            return ctypes.windll.kernel32.WaitForSingleObject(h, 0) == 0x102   # WAIT_TIMEOUT: still running
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def discard(entry: dict[str, Any]) -> None:
    for k in ("file", "info"):
        Path(entry[k]).unlink(missing_ok=True)
