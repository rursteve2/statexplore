"""Project files (.sxp): a single SQLite database holding everything needed to
reopen and reproduce a session — a project-local copy of the data, variable
metadata, the change log, and analysis results with their artifacts.

The original source file is referenced (path + SHA-256) but never modified.
"""
from __future__ import annotations

import io
import json
import logging
import os
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd

from .dataset import Change, Dataset, HoldoutSpec, SourceInfo
from .derive import DerivedSpec, FilterSpec
from .schema import AnalysisResult, ResultSchemaError
from .variables import VariableMeta

log = logging.getLogger(__name__)

PROJECT_FORMAT = "statexplore-project"
PROJECT_VERSION = 2     # 2 = v1.1: measurement review fields, analysis treatments, outcome families (additive)

_DDL = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE variables (position INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, meta TEXT NOT NULL);
CREATE TABLE changes (seq INTEGER PRIMARY KEY, change TEXT NOT NULL);
CREATE TABLE data (id INTEGER PRIMARY KEY CHECK (id = 1), parquet BLOB NOT NULL);
CREATE TABLE results (seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, result TEXT NOT NULL);
CREATE TABLE artifacts (key TEXT PRIMARY KEY, content BLOB NOT NULL);
CREATE TABLE searches (seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, meta TEXT NOT NULL, rows BLOB NOT NULL);
CREATE TABLE typed_results (result_id TEXT PRIMARY KEY, schema TEXT NOT NULL, record TEXT NOT NULL);
"""
# W1.01 (provisional): typed result records are an ADDITIVE table. The results table and its JSON are unchanged, so an
# older StatExplore opens the file exactly as before (it ignores the table). A project without the table (any older
# file) gets no stored records: typed views of its results are derived on demand and labelled "migrated"
# (core.typed_result.resolve); nothing is written into the old file. A format-version bump with its backup is left to
# the persistence group (W1.09).



class UnreadableRecord(str):
    """A typed_results cell that is not valid JSON (W1-AUD-07). The table is auxiliary: the project still opens, the
    record is refused on use (core.typed_result.verify_stored: not an object) and written back unchanged on save, with
    its schema column (AUD-A3-06)."""
    schema: str = ""


def _typed_cell(text: str, schema: str = "") -> Any:
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        rec = UnreadableRecord(text)
        rec.schema = schema
        return rec

class ProjectError(Exception):
    pass


class Project:
    """A dataset plus its analysis history. Artifacts are stored as bytes keyed by name."""

    def __init__(self, dataset: Dataset):
        self.dataset = dataset
        self.results: list[AnalysisResult] = []
        self.artifacts: dict[str, bytes] = {}
        self.searches: list = []  # discovery.engine.DiscoveryRun
        self.models: list = []    # analysis.models.ModelSpec (comparison set)
        self.settings: dict[str, Any] = {}   # per-project presentation preferences (e.g. discovery highlighting)
        self.path: Path | None = None
        self.loaded_version = PROJECT_VERSION   # format version of the file this project was opened from
        self.backup_path: Path | None = None
        # result id -> stored typed record, kept VERBATIM (also records this version cannot read: never overwritten)
        self.typed: dict[str, Any] = {}
        # result id -> why no typed record was made (added in this session, or a defect found by typed_error() for a
        # reopened project's result); not persisted: derived again after reopening
        self.typed_errors: dict[str, str] = {}
        self._typed_checked: set[str] = set()   # results whose derivation typed_error() already tried (no defect)

    def add_result(self, result: AnalysisResult, artifacts: dict[str, bytes] | None = None) -> None:
        from .typed_result import TypedRecordDefect, TypedResultError, typeable, typed_record

        if typeable(result.kind):
            try:   # typed at fit time; a result that cannot be typed exactly stays an ordinary (untyped) result
                self.typed[result.id] = typed_record(result, origin="at_fit")
            except TypedResultError as e:   # recorded with its reason (shown by the result page and named in
                self.typed_errors[result.id] = str(e)   # exports), never dropped silently
                if isinstance(e, TypedRecordDefect):
                    log.error("typed record of result %s: %s", result.id, e, exc_info=e)
        self.results.append(result)
        if artifacts:
            self.artifacts.update(artifacts)

    def assessment(self, result: AnalysisResult) -> dict[str, Any] | None:
        """B-01 assumption assessment of a result: from its verified typed record, or (mixed models / GEE, survey)
        derived from the stored result; None when neither exists."""
        from .assessment import UNTYPED_ASSESSED, assess_untyped

        if result.kind in UNTYPED_ASSESSED:
            return assess_untyped(result)
        rec, _how = self.typed_record(result)
        return None if rec is None else {"result_id": result.id, "kind": result.kind, "fit": rec.get("test_id"),
                                         "items": rec.get("assessment") or []}

    def typed_error(self, result: AnalysisResult) -> str | None:
        """Why this result has no typed record, when that must be shown: the reason recorded when it was added in this
        session, or -- for a result of a reopened project that has no stored record -- a PROGRAM DEFECT found by deriving
        the record now (typed_result.TypedRecordDefect). Derived, not persisted: a corrected program shows no stale note,
        and an ordinary refusal of an old result (e.g. computed before data identities) stays as quiet as before."""
        from .typed_result import TypedRecordDefect, TypedResultError, typeable, typed_record

        if result.id in self.typed_errors:
            return self.typed_errors[result.id]
        if result.id in self.typed or result.id in self._typed_checked or not typeable(result.kind):
            return None
        self._typed_checked.add(result.id)
        try:
            typed_record(result, origin="migrated")
        except TypedRecordDefect as e:
            self.typed_errors[result.id] = str(e)
            log.error("typed record of result %s: %s", result.id, e, exc_info=e)
            return str(e)
        except TypedResultError:
            pass
        return None

    def typed_record(self, result: AnalysisResult) -> tuple[dict[str, Any] | None, str]:
        """(verified stored record | migrated record | None, how / reason); see core.typed_result.resolve."""
        from .typed_result import resolve

        return resolve(result, self.typed.get(result.id))

    # ---- save -------------------------------------------------------
    def save(self, path: str | os.PathLike, *, backups: int = 0, as_copy: bool = False) -> None:
        """Atomically write the project: build a temporary file in the same folder, flush it, VALIDATE it by reading it
        back, then replace (core.persistence). Overwriting a file written by an older StatExplore first keeps a copy of
        it (reversible migration). `backups` > 0 keeps that many rolling copies of the replaced file. `as_copy` writes
        a copy (autosave recovery) without changing the project's own path or format state."""
        from . import persistence

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not as_copy and self.loaded_version < PROJECT_VERSION and path.is_file() and self.path is not None \
                and path.resolve() == self.path.resolve():
            import shutil

            backup = path.with_name(f"{path.stem}.v{self.loaded_version}-backup{path.suffix}")
            if not backup.exists():   # AUD6-01: written under a temporary name and renamed only when complete
                part = backup.with_name(f".{backup.name}.partial")
                try:
                    shutil.copy2(path, part)
                    os.replace(part, backup)
                finally:
                    part.unlink(missing_ok=True)
            self.backup_path = backup
        fd, tmp = tempfile.mkstemp(suffix=".sxp.tmp", dir=path.parent)
        os.close(fd)
        try:
            con = sqlite3.connect(tmp)
            try:
                con.executescript(_DDL)
                self._write(con)
                con.commit()
            finally:
                con.close()
            persistence.fsync_file(Path(tmp))
            ids = {r.id for r in self.results}
            persistence.validate_written(Path(tmp), {
                "results": len(self.results), "variables": len(self.dataset.variables),
                "typed_results": sum(1 for rid in self.typed if rid in ids), "searches": len(self.searches),
                "artifacts": len(self.artifacts), "changes": len(self.dataset.changes),
                "data_rows": len(self.dataset.raw)}, PROJECT_FORMAT, PROJECT_VERSION)
            copy = persistence.copy_backup(path, backups) if backups and not as_copy else None
            try:
                os.replace(tmp, path)
            except BaseException:
                if copy is not None:      # AUD4B-09: a failed save leaves the backup history exactly as it was
                    copy.unlink(missing_ok=True)
                raise
            if backups and not as_copy:
                persistence.prune_backups(path, backups)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        persistence.clean_stale_temps(path.parent)
        if not as_copy:
            self.loaded_version = PROJECT_VERSION
            self.path = path

    def _write(self, con: sqlite3.Connection) -> None:
        ds = self.dataset
        meta = {
            "format": PROJECT_FORMAT,
            "version": PROJECT_VERSION,
            "source": ds.source.to_dict(),
            "derived": [d.to_dict() for d in ds.derived.values()],
            "filters": [f.to_dict() for f in ds.filters],
            "models": [m.to_dict() for m in self.models],
            "holdout": ds.holdout.to_dict() if ds.holdout else None,
            "settings": self.settings,
        }
        con.executemany("INSERT INTO meta VALUES (?, ?)", [(k, json.dumps(v)) for k, v in meta.items()])
        con.executemany(
            "INSERT INTO variables VALUES (?, ?, ?)",
            [(i, v.name, json.dumps(v.to_dict())) for i, v in enumerate(ds.variables.values())],
        )
        con.executemany(
            "INSERT INTO changes VALUES (?, ?)",
            [(i, json.dumps(c.to_dict())) for i, c in enumerate(ds.changes)],
        )
        buf = io.BytesIO()
        ds.raw.to_parquet(buf, engine="pyarrow", index=False)
        con.execute("INSERT INTO data VALUES (1, ?)", (buf.getvalue(),))
        con.executemany(
            "INSERT INTO results VALUES (?, ?, ?)",
            [(i, r.id, json.dumps(r.to_dict())) for i, r in enumerate(self.results)],
        )
        con.executemany("INSERT INTO artifacts VALUES (?, ?)", list(self.artifacts.items()))
        ids = {r.id for r in self.results}
        con.executemany(   # only records of results in this project; stored verbatim (no re-derivation on save)
            "INSERT INTO typed_results VALUES (?, ?, ?)",
            [(rid, rec.schema if isinstance(rec, UnreadableRecord) else str(rec.get("schema") if isinstance(rec, dict) else ""),
              str(rec) if isinstance(rec, UnreadableRecord) else json.dumps(rec))
             for rid, rec in self.typed.items() if rid in ids])
        for i, run in enumerate(self.searches):
            buf = io.BytesIO()
            pd.DataFrame([_flat_row(r) for r in run.rows]).to_parquet(buf, engine="pyarrow", index=False)
            con.execute("INSERT INTO searches VALUES (?, ?, ?, ?)",
                        (i, run.id, json.dumps(run.meta_dict()), buf.getvalue()))

    # ---- load -------------------------------------------------------
    @classmethod
    def open(cls, path: str | os.PathLike) -> "Project":
        path = Path(path)
        if not path.is_file():
            raise ProjectError(f"Project file not found: {path}")
        # Read-only URI so opening can never alter the project file.
        from .persistence import ro_uri

        con = sqlite3.connect(ro_uri(path), uri=True)   # encoded: '#', '%', spaces, UNC paths (AUD4B-06)
        try:
            meta = {k: json.loads(v) for k, v in con.execute("SELECT key, value FROM meta")}
            if meta.get("format") != PROJECT_FORMAT:
                raise ProjectError("Not a StatExplore project file.")
            if meta.get("version", 0) > PROJECT_VERSION:
                raise ProjectError("Project was saved by a newer StatExplore version.")
            variables = [VariableMeta.from_dict(json.loads(m)) for (m,) in
                         con.execute("SELECT meta FROM variables ORDER BY position")]
            (blob,) = con.execute("SELECT parquet FROM data WHERE id = 1").fetchone()
            raw = pd.read_parquet(io.BytesIO(blob), engine="pyarrow")
            derived = [DerivedSpec.from_dict(d) for d in meta.get("derived", [])]
            derived_names = {d.name for d in derived}
            base = [v for v in variables if v.name not in derived_names]
            ds = Dataset(raw, base, SourceInfo(**meta["source"]))
            ds.restore_derived(derived, [v for v in variables if v.name in derived_names])
            # restore the saved variable order (derived variables may be interleaved after undo)
            ds.variables = {v.name: ds.variables[v.name] for v in variables}
            ds.filters = [FilterSpec.from_dict(f) for f in meta.get("filters", [])]
            if meta.get("holdout"):
                ds.restore_holdout(HoldoutSpec(**meta["holdout"]))
            ds.changes = [Change(**json.loads(c)) for (c,) in
                          con.execute("SELECT change FROM changes ORDER BY seq")]
            project = cls(ds)
            try:
                project.results = [AnalysisResult.from_dict(json.loads(r)) for (r,) in
                                   con.execute("SELECT result FROM results ORDER BY seq")]
            except ResultSchemaError as e:
                raise ProjectError(f"Project contains a result this version cannot read: {e}") from None
            if con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'typed_results'").fetchone():
                project.typed = {rid: _typed_cell(rec, schema) for rid, schema, rec in
                                 con.execute("SELECT result_id, schema, record FROM typed_results")}
            project.artifacts = dict(con.execute("SELECT key, content FROM artifacts"))
            project.searches = _load_searches(con)
            from ..analysis.models import ModelSpec

            project.models = [ModelSpec.from_dict(m) for m in meta.get("models", [])]
            project.settings = dict(meta.get("settings") or {})
        except sqlite3.DatabaseError as e:
            raise ProjectError(f"Project file is damaged or unreadable: {e}") from e
        finally:
            con.close()
        project.path = path
        project.loaded_version = int(meta.get("version", 1))
        return project


# discovery rows: nested fields kept as JSON text inside the parquet (v1.2 tests / inter; v1.3.2 identity, diagnostics)
NESTED_ROW_FIELDS = ("tests", "inter", "identity", "diagnostics")


def _flat_row(r: dict[str, Any]) -> dict[str, Any]:
    out = dict(r)
    for k in NESTED_ROW_FIELDS:
        if k in out and not isinstance(out[k], str):
            out[k] = json.dumps(out[k], default=float)
    return out


def _load_searches(con: sqlite3.Connection) -> list:
    from ..discovery.engine import DiscoveryRun

    has = con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'searches'").fetchone()
    if not has:
        return []
    runs = []
    for meta, blob in con.execute("SELECT meta, rows FROM searches ORDER BY seq"):
        frame = pd.read_parquet(io.BytesIO(blob), engine="pyarrow")
        rows = []
        for rec in frame.to_dict("records"):
            rec["focal"] = list(rec.get("focal", []))
            rec["covariates"] = list(rec.get("covariates", []))
            for k in NESTED_ROW_FIELDS:
                if isinstance(rec.get(k), str):
                    rec[k] = json.loads(rec[k])
            rows.append({k: (None if isinstance(v, float) and v != v else v) for k, v in rec.items()})
        runs.append(DiscoveryRun.from_meta(json.loads(meta), rows))
    return runs


def source_status(ds: Dataset) -> dict[str, Any]:
    """Whether the original source file still exists and is unchanged."""
    from .importers import file_sha256

    p = Path(ds.source.path)
    if not p.is_file():
        return {"exists": False, "unchanged": None}
    return {"exists": True, "unchanged": file_sha256(p) == ds.source.sha256}
