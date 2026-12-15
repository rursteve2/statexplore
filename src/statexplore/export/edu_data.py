"""Optional, consented export of the PREPARED analysis data for 'Your analysis in R' (contract 05 §2, R02 / R06).

The export is one new staged folder (export/bundle.py transaction): the educational script exactly as shown
(`analysis.R`), an input manifest (`input_manifest.json`: required columns, types, category levels, the recorded view,
relative file names) and - ONLY with explicit consent - the prepared data (`analysis_data.csv`). Without consent no
row-level data is written (the bundle is code-only and the manifest says which file is needed). Paths are relative;
nothing user-specific is written.

The prepared rows come from the RECORDED analysis view, never from the current project state: the project's data must
have the recorded content identity, the view (derived variables, filters, holdout, codings) is rebuilt from the
result's snapshot, analysis-specific treatments are re-applied, and the rebuilt worker input must match the recorded
input SHA-256 (export/historical rules). Otherwise the data export is refused with the reason.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from pathlib import Path
from typing import Any, Callable

MAX_CELLS = 5_000_000
ROW_ID = "row_in_view"          # a larger prepared file is refused (large export) unless the caller raises the limit
SCRIPT_NAME = "analysis.R"
MANIFEST_NAME = "input_manifest.json"
MANIFEST_SCHEMA = 1


class PreparedDataError(ValueError):
    """The prepared data cannot be produced faithfully (reason in the message)."""


class ExportCancelled(RuntimeError):
    pass


def _norm(code: Any) -> Any:
    if isinstance(code, bool):
        return code
    if isinstance(code, (int, float)):
        return float(code)
    return str(code)


def prepared_frame(result: Any, dataset: Any, columns: list[str], scratch: Path):
    """(DataFrame with original column names and label-coded categories, rows). Raises PreparedDataError."""
    import pandas as pd

    from ..analysis.measurement import TreatmentError, apply_treatments, as_treatments
    from ..discovery.history import SnapshotMismatch, rebuild
    from .edu_code_routes.record import RecordError, read
    from .historical import input_sha256, provenance

    if dataset is None:
        raise PreparedDataError("no project data are open")
    try:
        rv = read(result)
    except RecordError as e:
        raise PreparedDataError(str(e)) from None
    p = provenance(result)
    snap = p.get("snapshot") or {}
    if not snap or not p.get("input_sha256"):
        raise PreparedDataError("this result has no recorded data view (results of StatExplore 1.3.5 or earlier): the "
                                "analysed rows cannot be proven")
    try:
        view = rebuild(dataset, snap)
    except SnapshotMismatch as e:
        raise PreparedDataError(f"the project's data are not the data this result analysed ({e})") from None
    try:
        view = apply_treatments(view, as_treatments(rv.treatments))
    except TreatmentError as e:
        raise PreparedDataError(f"the recorded variable treatment cannot be re-applied ({e})") from None
    if input_sha256(view, scratch) != p["input_sha256"]:
        raise PreparedDataError("the rebuilt analysis view does not reproduce the recorded input (SHA-256 mismatch)")
    names = [c for c in columns]
    missing = [c for c in names if c not in view.variables]
    if missing:
        raise PreparedDataError(f"columns not in the recorded view: {', '.join(missing)}")
    frame = view.analysis_frame(names, filtered=True).reset_index(drop=True)
    out = pd.DataFrame(index=frame.index)
    rid = ROW_ID
    while rid in names:
        rid += "_"
    out[rid] = range(1, len(frame) + 1)       # row identity in the recorded view (also keeps no line empty)
    for c in names:
        v = rv.var(c)
        col = frame[c]
        if v.categorical:
            m = {_norm(code): lab for code, lab in zip(v.codes, v.labels)}
            out[c] = [None if (x is None or (isinstance(x, float) and math.isnan(x))) else m.get(_norm(x)) for x in col]
        else:
            out[c] = pd.to_numeric(col, errors="raise")
    return out, rv


def csv_bytes(frame) -> bytes:
    """RFC-4180 CSV (UTF-8, \\n), missing = empty field, numbers in shortest round-trip form; values are data, never
    altered (no spreadsheet-formula protection: the file is read by R)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    w.writerow(list(frame.columns))
    cols = list(frame.columns)
    for row in frame.itertuples(index=False, name=None):
        cells = []
        for x in row:
            if x is None or (isinstance(x, float) and math.isnan(x)):
                cells.append("")
            elif isinstance(x, float):
                cells.append(repr(int(x)) if x.is_integer() and abs(x) < 1e15 else repr(x))
            else:
                cells.append(str(x))
        w.writerow(cells)
    del cols
    return buf.getvalue().encode("utf-8")


def manifest(edu: Any, result: Any, rv: Any, columns: list[str], data_sha: str | None, n_rows: int | None,
             consent: bool) -> dict[str, Any]:
    from .. import __version__

    cols = []
    for c in columns:
        v = rv.var(c)
        cols.append({"name": c, "type": "categorical" if v.categorical else "numeric",
                     "levels": v.levels if v.categorical else None})
    return {"manifest_schema": MANIFEST_SCHEMA, "statexplore": __version__, "result_id": getattr(result, "id", ""),
            "route_id": edu.route_id, "status": edu.status, "script": SCRIPT_NAME,
            "data_file": edu.meta.get("data_file", "analysis_data.csv"), "data_included": bool(data_sha),
            "data_consent": consent, "data_sha256": data_sha, "rows": n_rows, "columns": cols,
            "recorded_view": {"source_file": rv.source_file, "filters": rv.filters, "derived": rv.derived,
                              "treatments": [t.get("description", "") for t in rv.treatments]},
            "analysed_n": rv.n_used, "paths": "relative to this folder",
            "packages": [{"package": p, "tested_version": v} for p, v in edu.packages]}


def export(edu: Any, result: Any, dataset: Any, parent: str | Path, *, include_data: bool, name: str = "R_code",
           max_cells: int = MAX_CELLS, cancelled: Callable[[], bool] | None = None) -> Path:
    """Write the staged export folder and return its final path. `include_data` must be an explicit bool (consent)."""
    import tempfile

    from .bundle import ExportError, export_transaction

    if type(include_data) is not bool:
        raise ExportError("explicit data consent (True / False) is required")
    if not getattr(edu, "available", False):
        raise ExportError("there is no educational code to export for this result")
    columns = list(edu.meta.get("data_columns") or [])
    data_name = edu.meta.get("data_file", "analysis_data.csv")
    frame = rv = None
    src = edu.meta.get("data_record") or result     # v1.6.0: Compare approaches reads its first fit's data view
    scratch = Path(tempfile.mkdtemp(prefix="sx_edu_scratch_"))
    try:
        if columns:
            from .edu_code_routes.record import read

            rv = read(src)
            if include_data:
                frame, rv = prepared_frame(src, dataset, columns, scratch)
                if frame.shape[0] * max(1, frame.shape[1]) > max_cells:
                    raise ExportError(f"the prepared data have {frame.shape[0]:,} rows x {frame.shape[1]} columns, "
                                      f"more than the {max_cells:,} cells this export writes; export the code only")
        if cancelled is not None and cancelled():
            raise ExportCancelled("export cancelled")
        with export_transaction(parent, name, include_data, planned=(SCRIPT_NAME, MANIFEST_NAME, data_name)) as tx:
            tx.write_bytes(SCRIPT_NAME, edu.code.encode("utf-8"), "script")
            sha = None
            if include_data and frame is not None:
                data = csv_bytes(frame)
                sha = hashlib.sha256(data).hexdigest()
                tx.write_data(data_name, lambda p: Path(p).write_bytes(data))
                tx.bundle_kind = "runnable"
            else:
                tx.bundle_kind = "code-only"
            if cancelled is not None and cancelled():
                raise ExportCancelled("export cancelled")
            if rv is not None:
                man = manifest(edu, result, rv, columns, sha, None if frame is None else int(frame.shape[0]),
                               include_data)
                tx.write_text(MANIFEST_NAME, json.dumps(man, indent=1, ensure_ascii=False), "manifest")
            tx.notes.append("educational R code (copy / export only; never run by StatExplore)")
        return tx.final
    finally:
        import shutil

        shutil.rmtree(scratch, ignore_errors=True)
