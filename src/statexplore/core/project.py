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
# v1.5.0 (workstream mi): a project that holds imputation sets is written as format 3 (additive `imputation_sets`
# table). Format 3 is written ONLY when sets exist, so every other project stays format 2 byte-compatible; an older
# StatExplore refuses a format-3 file ("newer version") instead of silently dropping its sets on its next save.
PROJECT_VERSION_MI = 3
# v1.6.0 (D01-D04): a project whose dataset holds derived-variable lineage, scale definitions or reshape provenance is
# written as format 4 (additive meta key "v160"). Format 4 is written ONLY when such content exists, so every other
# project keeps format 2 / 3 byte-compatible; v1.5.x refuses a format-4 file ("newer version") instead of dropping the
# lineage on its next save. Overwriting an older file keeps a `.v<old>-backup` copy first (save()).
PROJECT_VERSION_V160 = 4
V160_SCHEMA = "sx-project-v160/1"
# v1.7.0 (CFA/SEM infra): a project that holds SEM model slots (analysis.sem.state.SemStore) is written as format 5
# (additive meta key "v170", schema sx-project-v170/1). Format 5 is written ONLY when SEM models exist, so every other
# project keeps its format 2 / 3 / 4 bytes; v1.6.x refuses a format-5 file ("newer version") instead of dropping the
# models on its next save. Overwriting an older file keeps a `.v<old>-backup` copy first (save()).
PROJECT_VERSION_V170 = 5
# v1.8.0 (meta-analysis): a project that holds a synthesis (analysis.meta.state.MetaStore) is written as format 6
# (additive meta key "v180"). Every other project keeps its format 2 - 5 bytes; v1.7.x refuses a format-6 file ("newer
# version") instead of dropping the syntheses. Overwriting an older file keeps a `.v<old>-backup` copy first (save()).
PROJECT_VERSION_V180 = 6
# v1.9.0 (time to an event, counts with many zeros, diagnostic accuracy): a project with a result of these kinds is written as
# format 7. Nothing else in the file changes; every other project keeps its format 2 - 6 bytes. v1.8.x refuses a format-7 file
# ("newer version") instead of showing results it has no reader for. Overwriting an older file keeps a backup copy first (save()).
PROJECT_VERSION_V190 = 7
V190_KINDS = ("surv_", "cnt_", "dx_")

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


# AUD21-02: why a typeable result has no typed record. ONE neutral wording ("Typed record unavailable") for every
# cause; the cause is kept distinct internally (and named in the note): a program defect is reported as such, an
# ordinary refusal is never presented as an error.
TYPED_CAUSES = {"program_defect": "program defect, reported",
                "historical_data_identity": "historical result without a verified data identity",
                "not_typeable": "this result or configuration cannot be typed exactly"}
TYPED_UNAVAILABLE = "Typed record unavailable"
TYPED_RESTRICTIONS = ("no test ID, no typed-record export and no record-based assumption assessment for this result; "
                      "the result itself, its tables, report and history are unchanged")


def _typed_problem(result: AnalysisResult, e: Exception) -> tuple[str, str]:
    from .typed_result import TypedRecordDefect

    if isinstance(e, TypedRecordDefect):
        log.error("typed record of result %s: %s", result.id, e, exc_info=e)
        return "defect", str(e)
    return "refusal", str(e)


def _typed_cause(e: Exception) -> str:
    from .typed_result import TypedRecordDefect, TypedRecordUnverifiedData

    if isinstance(e, TypedRecordDefect):
        return "program_defect"
    if isinstance(e, TypedRecordUnverifiedData):
        return "historical_data_identity"
    return "not_typeable"


def typed_unavailable_text(info: dict[str, Any]) -> str:
    """The neutral note for a result without a typed record (page, export notes, history): the same text in the
    session and after reopening; provenance is stated truthfully (derived from the stored result by this version)."""
    return (f"{TYPED_UNAVAILABLE} ({TYPED_CAUSES.get(info['cause'], info['cause'])}): {info['reason']}. Determined "
            f"from the stored result by StatExplore {info['version']}; {TYPED_RESTRICTIONS}.")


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
        # result id -> ("defect" | "refusal", reason) or None: why a typeable result has no typed record (typed_status);
        # derived, never persisted: the same answer in the session and after reopening (AUD21-02)
        self._typed_status: dict[str, tuple[str, str] | None] = {}
        self._typed_cause: dict[str, str] = {}       # result id -> TYPED_CAUSES key (AUD21-02; derived, not persisted)
        from ..mi.store import ProjectSets

        self.imputation_sets = ProjectSets()         # v1.5 MI: separate imputation sets (original data untouched)
        from ..analysis.sem.state import SemStore

        self.sem = SemStore()                        # v1.7.0: SEM model slots (model, undo, fitted-state binding)
        self._meta = None                            # v1.8.0: MetaStore, created on first use (property meta)

    @property
    def meta(self):
        """The syntheses of this project (v1.8.0, analysis.meta.state.MetaStore)."""
        if self._meta is None:
            self._meta = restore_v180(None)
        return self._meta

    @meta.setter
    def meta(self, store) -> None:
        self._meta = store

    def format_version(self) -> int:
        """The format this project is written in: the lowest one that can hold its content (2 to 7)."""
        if any(str(r.kind).startswith(V190_KINDS) for r in self.results):
            return PROJECT_VERSION_V190
        if self._meta is not None and len(self._meta):
            return PROJECT_VERSION_V180
        if len(getattr(self, "sem", ())):
            return PROJECT_VERSION_V170
        if v160_payload(self.dataset) is not None:
            return PROJECT_VERSION_V160
        return PROJECT_VERSION_MI if len(getattr(self, "imputation_sets", ())) else PROJECT_VERSION

    def add_result(self, result: AnalysisResult, artifacts: dict[str, bytes] | None = None) -> None:
        from .typed_result import TypedResultError, typeable, typed_record

        if typeable(result.kind):
            try:   # typed at fit time; a result that cannot be typed exactly stays an ordinary (untyped) result
                self.typed[result.id] = typed_record(result, origin="at_fit")
            except TypedResultError as e:   # stated by typed_status (page note, export notes), never dropped
                self._typed_status[result.id] = _typed_problem(result, e)
                self._typed_cause[result.id] = _typed_cause(e)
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

    def typed_status(self, result: AnalysisResult) -> tuple[str, str] | None:
        """Why a typeable result has no typed record: ("defect", reason) for a program defect (TypedRecordDefect),
        ("refusal", reason) for an ordinary typed refusal, None when it has a stored record or one can be derived. ONE
        rule for the session and a reopened project (AUD21-02): a result without a stored record is derived again (the
        same derivation add_result ran; cached), so the page note and the export notes are the same before and after
        save / reopen. Not persisted: after a program correction a defect is no longer reported."""
        from .typed_result import TypedResultError, typeable, typed_record

        if result.id in self._typed_status:
            return self._typed_status[result.id]
        if result.id in self.typed or not typeable(result.kind):
            return None
        try:
            typed_record(result, origin="migrated")
            status = None
        except TypedResultError as e:
            status = _typed_problem(result, e)
            self._typed_cause[result.id] = _typed_cause(e)
        self._typed_status[result.id] = status
        return status

    def typed_unavailable(self, result: AnalysisResult) -> dict[str, Any] | None:
        """AUD21-02: None when the result has a stored typed record, one can be derived, or it is not a typed kind;
        otherwise {"status": "unavailable", "cause": TYPED_CAUSES key, "reason", "version", "text"} - one rule and one
        neutral text in the session and after reopening."""
        from .. import __version__

        st = self.typed_status(result)
        if not st:
            return None
        cause = self._typed_cause.get(result.id) or ("program_defect" if st[0] == "defect" else "not_typeable")
        info = {"status": "unavailable", "cause": cause, "reason": st[1], "version": __version__}
        info["text"] = typed_unavailable_text(info)
        return info

    def typed_history_label(self, result: AnalysisResult) -> str:
        """The typed-record column of the analysis history (truthful provenance): the stored record's origin, a
        derivable record, the unavailable cause, or 'not applicable' (no typed adapter for this kind)."""
        from .typed_result import typeable

        if not typeable(result.kind):
            return "not applicable"
        stored = self.typed.get(result.id)
        if isinstance(stored, dict):
            return f"stored ({stored.get('origin') or 'unknown origin'})"
        info = self.typed_unavailable(result)
        if info is None:
            return "not stored (derivable from the stored result)"
        return f"unavailable ({TYPED_CAUSES.get(info['cause'], info['cause'])})"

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
        version = self.format_version()
        if not as_copy and self.loaded_version < version and path.is_file() and self.path is not None \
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
            expect = {
                "results": len(self.results), "variables": len(self.dataset.variables),
                "typed_results": sum(1 for rid in self.typed if rid in ids), "searches": len(self.searches),
                "artifacts": len(self.artifacts), "changes": len(self.dataset.changes),
                "data_rows": len(self.dataset.raw)}
            if len(self.imputation_sets):          # format 3, or format 4 with sets
                expect["imputation_sets"] = len(self.imputation_sets)
            persistence.validate_written(Path(tmp), expect, PROJECT_FORMAT, version)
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
            self.loaded_version = version
            self.path = path

    def _write(self, con: sqlite3.Connection) -> None:
        ds = self.dataset
        meta = {
            "format": PROJECT_FORMAT,
            "version": self.format_version(),
            "source": ds.source.to_dict(),
            "derived": [d.to_dict() for d in ds.derived.values()],
            "filters": [f.to_dict() for f in ds.filters],
            "models": [m.to_dict() for m in self.models],
            "holdout": ds.holdout.to_dict() if ds.holdout else None,
            "settings": self.settings,
        }
        extra = v160_payload(ds)
        if extra is not None:
            meta["v160"] = extra
        if len(getattr(self, "sem", ())):
            meta["v170"] = self.sem.to_payload()
        if self._meta is not None and len(self._meta):
            meta["v180"] = self._meta.to_payload()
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
        if len(self.imputation_sets):
            self.imputation_sets.write(con)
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
            if meta.get("version", 0) > PROJECT_VERSION_V190:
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
            restore_v160(ds, meta.get("v160"))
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
            from ..mi.store import ProjectSets

            project.imputation_sets = ProjectSets.read(con)
            from ..analysis.models import ModelSpec

            project.models = [ModelSpec.from_dict(m) for m in meta.get("models", [])]
            project.settings = dict(meta.get("settings") or {})
            project.sem = restore_v170(meta.get("v170"))
            if meta.get("v180") is not None:
                project.meta = restore_v180(meta["v180"])
        except sqlite3.DatabaseError as e:
            raise ProjectError(f"Project file is damaged or unreadable: {e}") from e
        finally:
            con.close()
        project.path = path
        project.loaded_version = int(meta.get("version", 1))
        return project


def restore_v170(payload: Any):
    """The SEM model slots of a format-5 file; a payload this version cannot read refuses the whole project."""
    from ..analysis.sem.refusals import SemRefused
    from ..analysis.sem.state import SemStore

    try:
        return SemStore.from_payload(payload)
    except (SemRefused, KeyError, TypeError, ValueError) as e:
        raise ProjectError(f"Project holds SEM models this version cannot read: {e}") from None


def restore_v180(payload: Any):
    """The syntheses of a format-6 file. A single unreadable synthesis is kept aside with its reason; only an unknown layout of the
    whole list refuses the project."""
    from ..analysis.meta.refusals import MetaRefused
    from ..analysis.meta.state import MetaStore

    try:
        return MetaStore.from_payload(payload)
    except (MetaRefused, KeyError, TypeError, ValueError) as e:
        raise ProjectError(f"Project holds syntheses this version cannot read: {e}") from None


def v160_payload(ds: Dataset) -> dict[str, Any] | None:
    """The v1.6.0 dataset content (lineage, scale definitions, reshape provenance), or None when there is none."""
    lin = getattr(ds, "lineage", None)
    scales = getattr(ds, "scales", None) or {}
    prov = getattr(ds, "provenance", None) or []
    if not lin and not scales and not prov:
        return None
    return {"schema": V160_SCHEMA, "lineage": lin.to_payload() if lin else None,
            "scales": {k: [d.to_dict() for d in v] for k, v in scales.items()}, "provenance": list(prov)}


def restore_v160(ds: Dataset, payload: Any) -> None:
    """Read the v1.6.0 content of a format-4 file; a payload this version cannot read refuses the whole project
    (never strips it)."""
    if payload is None:
        return
    from .lineage import Lineage, LineageError
    from .derive import DeriveError
    from .scoring import ScaleDefinition

    if not isinstance(payload, dict) or payload.get("schema") != V160_SCHEMA:
        raise ProjectError("Project holds v1.6 data of a newer layout this version cannot read.")
    try:
        if payload.get("lineage") is not None:
            ds.lineage = Lineage.from_payload(payload["lineage"])
        ds.scales = {k: [ScaleDefinition.from_dict(d) for d in v] for k, v in (payload.get("scales") or {}).items()}
    except (LineageError, DeriveError) as e:
        raise ProjectError(f"Project holds v1.6 data this version cannot read: {e}") from None
    ds.provenance = list(payload.get("provenance") or [])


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
