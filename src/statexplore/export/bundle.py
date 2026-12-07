"""Transactional, isolated exports with explicit data consent (v1.3.6, AUD135-03).

Every export action writes ONE new folder that did not exist before: files are staged in a hidden sibling folder
(`.<name>.incomplete-<random>`) and the stage is renamed to the final name only after every file was written and the
inventory check passed. Nothing in the chosen parent folder is ever overwritten or deleted, so an old bundle (its
scripts, data or manifests) can never be mistaken for part of the new export, and an interrupted export never looks
complete (its stage is removed on any error; a process killed mid-export leaves only a clearly named `.incomplete-`
folder).

The transaction's registry is the only way to put files into a bundle:
- `write_text` / `write_bytes` / `register` (files written by a library, e.g. xlsx) with a declared kind;
- analysis DATA only through `write_data`, and only when the user consented for this export (`include_data=True`).
  `exporters.export_data_csv` refuses to write into the stage of a no-consent transaction, whoever calls it.
At `finish` the stage must contain exactly the registered files (an unregistered file fails the export), no symbolic
links, and - without consent - no data file at all (declared or not: `data.csv` / `*_data.csv` are refused by name too).
A `bundle_inventory.json` lists every file with its SHA-256, kind, the consent and the bundle kind:
  results-only   results, reports, metadata and refusal reasons; no runnable reproduction;
  code-only      runnable code that needs the matching data file (verified by SHA-256) placed next to it;
  runnable       code plus the consented analysis data.
Hash scratch for no-consent exports lives in a private temporary folder outside the export.

EXT-A4-14: a failed or cancelled export removes its stage and scratch and VERIFIES that they are gone (read-only files
are made writable, files still held open are retried); if anything remains, a CleanupError names it instead of the
leftovers being ignored. `staged_folder` / `StagedFolder` give the same guarantees to exporters that write files
themselves (e.g. a renderer): write into `.stage`, publish on success.

EXT-A5-06: Windows without long-path support (the `LongPathsEnabled` policy off, or a process without the
long-path-aware manifest) cannot create a file whose full path exceeds 259 characters (directories: 247). The
transaction checks the full length of every staged AND final path BEFORE the file or folder is created (`path_limit`,
`PathTooLongError`): a destination that is too long is refused with the measured lengths and the longest usable folder
length; the stage is removed (verified), so there is no partial export and no data left behind. The machine policy is
never changed. Exporters that know their file names call `ExportTransaction.require_room(rels)` first, so the refusal
normally comes before anything is written.
"""
from __future__ import annotations

import contextvars
import datetime as _dt
import hashlib
import json
import os
import shutil
import sys
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

INVENTORY = "bundle_inventory.json"
INVENTORY_SCHEMA = 1
KINDS = ("data", "script", "manifest", "results", "report", "plot", "metadata", "readme")
BUNDLE_KINDS = {"results-only": "results, reports and metadata only; no runnable reproduction",
                "code-only": "runnable code that needs the matching data file (checked by SHA-256), not included",
                "runnable": "runnable code with the analysis data included (with the user's consent)"}
_DATA_NAMES = ("data.csv",)


class ExportError(RuntimeError):
    pass


class ConsentError(ExportError):
    """Analysis data would be written without the user's consent for this export."""


class PathTooLongError(ExportError):
    """EXT-A5-06: the export's full file paths would exceed what this Windows process can create (no long-path
    support); refused before the file is created, with the measured lengths and the usable folder length."""


WIN_MAX_PATH = 259     # longest full file path without long-path support (MAX_PATH = 260 including the terminator)
WIN_MAX_DIR = 247      # CreateDirectory: MAX_PATH - 12 (room for an 8.3 file name) - terminator
_STAMP_LEN = len("_YYYYmmdd-HHMMSS") + len("_99")      # unique_child suffix, with room for a collision counter


def path_limit() -> int | None:
    """The longest full file path this process can create: None (no practical limit) off Windows or when Windows
    long paths are enabled for this process (`RtlAreLongPathsEnabled`: the machine policy AND a long-path-aware
    executable), else WIN_MAX_PATH. Read only; the policy is never changed."""
    if os.name != "nt":
        return None
    try:
        import ctypes

        f = ctypes.windll.ntdll.RtlAreLongPathsEnabled
        f.argtypes = []
        f.restype = ctypes.c_ubyte          # BOOLEAN: without restype the upper bytes of EAX are garbage
        if f():
            return None
    except (AttributeError, OSError):       # older Windows without the call: the classic limit applies
        pass
    return WIN_MAX_PATH


def _too_long(parent: Path, need: int, parent_len: int, limit: int, what: str,
              room: int | None = None) -> PathTooLongError:
    room = limit - (need - parent_len) if room is None else room
    usable = (f"Choose a destination folder whose full path has at most {room} characters (this one has "
              f"{parent_len}) and export again." if room > 3 else "No destination folder is short enough for this "
              "export: shorten the result titles or enable Windows long paths (an administrator setting).")
    return PathTooLongError(f"Not exported: the destination folder path is too long for Windows. {what} would need a "
                            f"full path of {need} characters, but this Windows allows at most {limit} (long paths are "
                            f"not enabled). {usable} Nothing was exported. (Destination: {parent})")


_ACTIVE: contextvars.ContextVar[tuple["ExportTransaction", ...]] = contextvars.ContextVar("sx_export_tx", default=())


def _looks_like_data(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1].lower()
    return name in _DATA_NAMES or name.endswith("_data.csv")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def unique_child(parent: Path, name: str) -> Path:
    """A child of `parent` that does not exist yet: name_<timestamp>, then _2, _3, ..."""
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = f"{name}_{stamp}"
    cand = parent / base
    i = 2
    while cand.exists() or (parent / f".{cand.name}.reserved").exists():
        cand = parent / f"{base}_{i}"
        i += 1
    return cand


class CleanupError(ExportError):
    """Staging files of a failed or cancelled export could not be removed (EXT-A4-14): the message names them."""


def _safe_name(name: str) -> str:
    """A folder name that stays inside the chosen parent (no separators, no '..', no drive letters)."""
    out = "".join("_" if c in '<>:"/\\|?*' or ord(c) < 32 else c for c in str(name)).strip(". ")[:120]
    return out or "export"


def remove_tree(path: str | os.PathLike, *, attempts: int = 5, delay: float = 0.2) -> list[str]:
    """Remove a staging folder and VERIFY it is gone (EXT-A4-14). Read-only files are made writable first (Windows
    refuses to delete them), and a file still held open by another process (an antivirus scan, a late R child) is
    retried a few times. Returns the paths that could not be removed (empty when the folder is gone). Only `path`
    itself is touched; a symbolic link inside is removed as a link, never followed."""
    import stat
    import time

    root = Path(path)

    def _retry(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD | (stat.S_IEXEC if os.path.isdir(p) else 0))
            func(p)
        except OSError:
            pass

    for i in range(max(1, attempts)):
        if not os.path.lexists(root):
            return []
        if root.is_symlink() or not root.is_dir():
            try:
                os.chmod(root, stat.S_IWRITE | stat.S_IREAD)
            except OSError:
                pass
            try:
                os.unlink(root)
            except OSError:
                pass
        else:
            if sys.version_info >= (3, 12):
                shutil.rmtree(root, onexc=_retry)
            else:
                shutil.rmtree(root, onerror=_retry)
        if not os.path.lexists(root):
            return []
        time.sleep(delay * (i + 1))
    left = [str(root)]
    if root.is_dir() and not root.is_symlink():
        left += [str(p) for p in sorted(root.rglob("*"))]
    return left


def _cleanup_or_raise(path: Path, what: str, cause: BaseException | None) -> None:
    left = remove_tree(path)
    if left:
        shown = ", ".join(left[:6]) + (f" (+{len(left) - 6} more)" if len(left) > 6 else "")
        why = f"The export failed or was cancelled ({type(cause).__name__}: {cause}). " if cause is not None else ""
        raise CleanupError(f"{why}Its {what} could not be removed and may contain sensitive files; delete it by "
                           f"hand: {shown}")


def _stage_len(parent_len: int, name: str) -> int:
    return parent_len + 1 + len(f".{name}.incomplete-") + 8          # tempfile.mkdtemp adds 8 random characters


def _preflight_parent(parent: Path, name: str, rels: tuple[str, ...] = ()) -> None:
    """Refuse (PathTooLongError) BEFORE anything is created when the parent, the stage or the final folder (and any
    planned relative path, including its folders) cannot be created by this process (EXT-A5-06). The message names the
    binding constraint and the longest destination folder that satisfies ALL of them."""
    limit = path_limit()
    if limit is None:
        return
    absp = os.path.abspath(parent)
    plen = len(absp)
    # (full length needed, the limit that applies, what) for the folders and every planned file
    need = [(max(plen, _stage_len(plen, name), plen + 1 + len(name) + _STAMP_LEN), WIN_MAX_DIR, "Its export folder")]
    for rel in rels:
        need.append((_need(plen, name, rel), limit, f"Its longest file ({rel!r})"))
        if "/" in rel:
            d = rel.rsplit("/", 1)[0]
            need.append((_need(plen, name, d), WIN_MAX_DIR, f"Its folder {d!r}"))
    over = [(n - lim, n, lim, what) for n, lim, what in need if n > lim]
    if over:
        _, n, lim, what = max(over)
        room = min(lim2 - (n2 - plen) for n2, lim2, _ in need)
        raise _too_long(Path(absp), n, plen, lim, what, room)


def _need(parent_len: int, name: str, rel: str) -> int:
    """Longest full path of `rel` in the stage or in the final folder."""
    return max(_stage_len(parent_len, name), parent_len + 1 + len(name) + _STAMP_LEN) + 1 + len(rel)


class StagedFolder:
    """One new export folder built in a private stage (EXT-A4-14; shared helper for every staged exporter, e.g. the
    Visualization Studio).

    `stage` is a new hidden-named folder `.<name>.incomplete-<random>` inside `parent`. `publish()` renames it to a
    NEW unique folder `<name>_<timestamp>[_n]` (nothing existing is overwritten) and returns that path. `discard()`
    removes the stage and verifies it is gone (raises CleanupError naming any leftover file). Nothing else in
    `parent` is ever touched. Use `staged_folder()` so failures and cancellation (any BaseException) discard."""

    def __init__(self, parent: str | os.PathLike, name: str):
        self.parent = Path(parent)
        self.name = _safe_name(name)
        _preflight_parent(self.parent, self.name)
        self.parent.mkdir(parents=True, exist_ok=True)
        self.stage = Path(tempfile.mkdtemp(prefix=f".{self.name}.incomplete-", dir=self.parent))
        self.final: Path | None = None

    def publish(self) -> Path:
        if self.final is not None:
            return self.final
        final = unique_child(self.parent, self.name)
        os.rename(self.stage, final)       # same parent folder: an atomic rename on one volume; never overwrites
        self.final = final
        return final

    def discard(self, cause: BaseException | None = None) -> None:
        if self.final is None:
            _cleanup_or_raise(self.stage, "staging folder", cause)


@contextmanager
def staged_folder(parent: str | os.PathLike, name: str) -> Iterator[StagedFolder]:
    """`with staged_folder(parent, name) as sf:` write into `sf.stage`; on normal exit the folder is published
    (`sf.final`); on an exception or cancellation the stage is removed (verified) and the error re-raised (a
    CleanupError chained to it when files could not be removed)."""
    sf = StagedFolder(parent, name)
    try:
        yield sf
        sf.publish()
    except BaseException as e:
        try:
            sf.discard(e)
        except CleanupError as ce:
            raise ce from e
        raise


class ExportTransaction:
    def __init__(self, parent: str | os.PathLike, name: str, include_data: bool, planned: Any = ()):
        if type(include_data) is not bool:
            raise ConsentError("explicit data consent (True / False) is required for every export")
        self.parent = Path(parent)
        self.name = _safe_name(name)
        _preflight_parent(self.parent, self.name, tuple(self._rel(r) for r in planned))   # EXT-A5-06
        self.parent.mkdir(parents=True, exist_ok=True)
        self.include_data = include_data
        self.stage = Path(tempfile.mkdtemp(prefix=f".{self.name}.incomplete-", dir=self.parent))
        self.final: Path | None = None
        self.files: dict[str, str] = {}          # relative posix path -> kind
        self.bundle_kind = "results-only"
        self.notes: list[str] = []
        self._scratch: Path | None = None
        self.done = False

    # ---- registry ----
    def _rel(self, rel: str) -> str:
        rel = Path(rel).as_posix().lstrip("/")
        if not rel or rel.startswith("../") or "/../" in rel or rel == "..":
            raise ExportError(f"invalid bundle path {rel!r}")
        return rel

    def require_room(self, rels: Any) -> None:
        """EXT-A5-06 preflight: refuse (PathTooLongError) before anything is written when one of the planned relative
        paths cannot be created in the stage or in the final folder by this process."""
        _preflight_parent(self.parent, self.name, tuple(self._rel(r) for r in rels))

    def _check_length(self, rel: str) -> None:
        if path_limit() is None:
            return
        _preflight_parent(self.parent, self.name, (rel,))
        limit = path_limit() or WIN_MAX_PATH
        actual = len(os.path.abspath(self.stage / rel))       # the real stage name, should it be longer
        if actual > limit:
            plen = len(os.path.abspath(self.parent))
            raise _too_long(Path(os.path.abspath(self.parent)), actual, plen, limit, f"The file {rel!r}")

    def path(self, rel: str, kind: str) -> Path:
        """Register `rel` (kind) and return its staging path (parent folders created). EXT-A5-06: a path this
        process cannot create is refused before the file or its folder is created."""
        rel = self._rel(rel)
        self._check_length(rel)
        if kind not in KINDS:
            raise ExportError(f"unknown artifact kind {kind!r}")
        if kind == "data" and not self.include_data:
            raise ConsentError(f"{rel}: analysis data are not included in this export (no consent)")
        if kind != "data" and _looks_like_data(rel):
            raise ExportError(f"{rel}: a data file must be written as data (with consent), not as {kind}")
        if rel in self.files and self.files[rel] != kind:
            raise ExportError(f"{rel} registered twice with different kinds")
        self.files[rel] = kind
        p = self.stage / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def register(self, rel: str, kind: str) -> Path:
        return self.path(rel, kind)

    def write_text(self, rel: str, text: str, kind: str) -> Path:
        p = self.path(rel, kind)
        p.write_text(text, encoding="utf-8", newline="\n")
        return p

    def write_bytes(self, rel: str, data: bytes, kind: str) -> Path:
        p = self.path(rel, kind)
        p.write_bytes(data)
        return p

    def write_data(self, rel: str, writer: Any) -> Path:
        """`writer(path)` writes the analysis data file; only with consent."""
        p = self.path(rel, "data")
        writer(p)
        return p

    def scratch(self) -> Path:
        """Private temporary folder OUTSIDE the export (e.g. to hash data that are not included)."""
        if self._scratch is None:
            self._scratch = Path(tempfile.mkdtemp(prefix="sx_export_scratch_"))
        return self._scratch

    def in_stage(self, path: Path) -> bool:
        try:
            Path(path).resolve().relative_to(self.stage.resolve())
            return True
        except ValueError:
            return False

    def final_path(self, rel: str) -> Path:
        if self.final is None:
            raise ExportError("the export has not been published")
        return self.final / self._rel(rel)

    # ---- publish ----
    def _check(self) -> list[dict[str, Any]]:
        inv = []
        on_disk = set()
        for p in sorted(self.stage.rglob("*")):
            if p.is_symlink():
                raise ExportError(f"symbolic link in the export: {p.name}")
            if p.is_file():
                on_disk.add(p.relative_to(self.stage).as_posix())
        unregistered = sorted(on_disk - set(self.files))
        if unregistered:
            raise ExportError("files written outside the export registry: " + ", ".join(unregistered[:5]))
        missing = sorted(set(self.files) - on_disk)
        if missing:
            raise ExportError("registered files were not written: " + ", ".join(missing[:5]))
        if not self.include_data:
            bad = sorted(r for r in on_disk if self.files.get(r) == "data" or _looks_like_data(r))
            if bad:
                raise ConsentError("analysis data in an export without data consent: " + ", ".join(bad))
        for rel in sorted(on_disk):
            p = self.stage / rel
            inv.append({"path": rel, "kind": self.files[rel], "bytes": p.stat().st_size, "sha256": _sha256(p)})
        return inv

    def finish(self) -> Path:
        from .. import __version__

        inv = self._check()
        has_data = any(f["kind"] == "data" for f in inv)
        if self.bundle_kind == "runnable" and not has_data:
            self.bundle_kind = "code-only"
        if has_data and self.bundle_kind != "runnable":
            raise ExportError("data were written into an export that is not a runnable bundle")
        meta = {"inventory_schema": INVENTORY_SCHEMA, "statexplore": __version__,
                "created": _dt.datetime.now().isoformat(timespec="seconds"), "bundle_kind": self.bundle_kind,
                "bundle_kind_label": BUNDLE_KINDS[self.bundle_kind], "data_included": has_data,
                "data_consent": self.include_data, "notes": self.notes, "files": inv,
                "policy": "new folder per export; nothing in the parent folder was overwritten or deleted"}
        (self.stage / INVENTORY).write_text(json.dumps(meta, indent=1), encoding="utf-8", newline="\n")
        final = unique_child(self.parent, self.name)
        os.rename(self.stage, final)       # same parent folder: an atomic rename on one volume
        self.final = final
        self.done = True
        return final

    def abort(self, cause: BaseException | None = None) -> None:
        """Remove the stage of a failed / cancelled export and verify it is gone (EXT-A4-14: it used to be removed
        with errors ignored, so a read-only or still-open file silently stayed behind). Raises CleanupError."""
        if not self.done:
            _cleanup_or_raise(self.stage, "staging folder", cause)

    def close_scratch(self) -> None:
        if self._scratch is not None:
            scratch, self._scratch = self._scratch, None
            _cleanup_or_raise(scratch, "private scratch folder (data hashed for the checksum)", None)

    def published(self, rels: list[str] | None = None) -> list[Path]:
        """Final paths of the registered files (all, or `rels` in that order) plus the inventory."""
        keys = list(self.files) if rels is None else rels
        return [self.final_path(r) for r in keys] + [self.final / INVENTORY]


@contextmanager
def export_transaction(parent: str | os.PathLike, name: str, include_data: bool,
                       planned: Any = ()) -> Iterator[ExportTransaction]:
    """`planned`: relative paths the export can write (EXT-A5-06 preflight before anything is created)."""
    tx = ExportTransaction(parent, name, include_data, planned)
    token = _ACTIVE.set(_ACTIVE.get() + (tx,))
    try:
        try:
            yield tx
            tx.finish()
        except BaseException as e:
            try:
                tx.abort(e)
            except CleanupError as ce:
                raise ce from e
            raise
        finally:
            _ACTIVE.reset(token)
    finally:
        tx.close_scratch()


def guard_data_write(path: Path) -> None:
    """Called by every analysis-data writer: refuse a data file inside the stage of a no-consent export, and any data
    file inside a stage that was not registered as data."""
    for tx in _ACTIVE.get():
        if tx.in_stage(path):
            rel = Path(path).resolve().relative_to(tx.stage.resolve()).as_posix()
            if not tx.include_data:
                raise ConsentError(f"{rel}: analysis data are not included in this export (no consent)")
            if tx.files.get(rel) != "data":
                raise ExportError(f"{rel}: analysis data must be registered with write_data")


def new_id() -> str:
    return uuid.uuid4().hex[:8]
