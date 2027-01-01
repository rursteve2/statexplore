"""Binds a Dataset to an R worker: exports data once, runs analysis scripts,
and packages responses as AnalysisResult objects."""
from __future__ import annotations

import hashlib
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..core.dataset import Dataset
from ..core.schema import AnalysisResult, EngineInfo, Status
from ..core.variables import Storage
from ..rbridge.codegen import data_load_parts
from ..rbridge.worker import (MARK_PREPARED_R, MARK_READ_R, RESET_ALL_R, RESET_TO_READ_R, RScriptError,
                              RWorker)

ANALYSIS_HEADER = "\n# ---- StatExplore: analysis ----\n"
PROVENANCE_SCHEMA = 1     # v1.3.6 (AUD135-07): result.values["analysis_provenance"]


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _text_sha256(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


class RSession:
    def __init__(self, worker: RWorker, workdir: str | Path):
        self.worker = worker
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        (self.workdir / "plots").mkdir(exist_ok=True)
        self._signature: str | None = None
        self._data_signature: str | None = None
        self._generation = -1
        self._load_script = ""
        self._input_sha256 = ""
        self._input_rows = 0
        self._bound: dict[str, Any] | None = None

    # ---- data -------------------------------------------------------
    @staticmethod
    def _metadata_signature(ds: Dataset) -> str:
        """Everything the worker's prepared `dat` depends on: the CSV inputs (below) plus every variable's metadata
        (coding, treatments), derived variables and filters. AUD135-06: keyed by the CONTENT identity of the raw
        values, never by the process-local address of the frame. AUD136-01: and by the realized VIEW identity
        (filter / holdout masks, derived values, coding computed from this dataset's own objects), so two datasets
        with the same nominal specifications but different realized views never share a prepared worker state."""
        from ..core.identity import content_id, view_id

        return RSession._prepare_signature(ds, content_id(ds), view_id(ds))

    @staticmethod
    def _prepare_signature(ds: Dataset, cid: str, vid: str) -> str:
        from ..core.identity import canonical, view_metadata

        return hashlib.sha256(canonical(["prepare", cid, vid, view_metadata(ds)]).encode()).hexdigest()

    @staticmethod
    def _data_signature_of(ds: Dataset) -> str:
        """What the exported CSV depends on: the data (content identity), which columns are exported with which
        storage and user-missing codes, and the REALIZED holdout split (the sx_split column). Measures and treatments
        are not part of it (they only change the R-side coding)."""
        from ..core.identity import content_id

        return RSession._csv_signature(ds, content_id(ds))

    @staticmethod
    def _csv_signature(ds: Dataset, cid: str) -> str:
        from ..core.identity import canonical

        base = [[v.alias, v.storage.value, v.missing_values, v.missing_ranges]
                for v in ds.variables.values() if not ds.is_derived(v.name)]
        hold = {k: v for k, v in (ds.holdout.to_dict() if ds.holdout else {}).items() if k != "evaluations"}
        labels = ds.holdout_labels()
        realized = hashlib.sha256(np.packbits((labels == "holdout").to_numpy(dtype=bool)).tobytes()).hexdigest() \
            if labels is not None else None
        return hashlib.sha256(canonical(["csv", cid, base, hold or None, realized]).encode()).hexdigest()

    def export_csv(self, ds: Dataset, path: Path) -> None:
        export_data(ds, path)

    def ensure_data(self, ds: Dataset) -> None:
        """Make the worker's `dat` match `ds` (including any analysis-specific treatment).
        Two cached steps: the CSV read (data signature) and the coding (metadata signature),
        so a treatment change re-codes the data without re-reading it. The SHA-256 of the CSV bytes the worker read
        is kept (`input_sha256`): it is the fit-time proof of the analysed input (AUD135-07).

        AUD136-01: the worker is reused only when ALL hold - same live worker generation, the same data signature
        (CSV) AND the same prepare signature (realized view). Both signatures are cleared before any reload and set
        only after that step succeeded, so a failed read / prepare never leaves a signature that claims it. The state
        that was synchronized is captured (`bound`) and is what `provenance` records."""
        from ..core.identity import content_id, view_id

        cid, vid = content_id(ds), view_id(ds)
        sig = self._prepare_signature(ds, cid, vid)
        dsig = self._csv_signature(ds, cid)
        fresh = self.worker.alive and self.worker.generation == self._generation
        if fresh and self._signature is not None and sig == self._signature and dsig == self._data_signature:
            return
        csv_path = self.workdir / "data.csv"
        read, prepare = data_load_parts(ds, csv_path.as_posix())
        self._signature = None
        self._bound = None
        if dsig != self._data_signature or not fresh:
            self._data_signature = None
            self._input_sha256 = ""
            self._input_rows = 0
            self.export_csv(ds, csv_path)
            sha = _file_sha256(csv_path)
            # persistent by design: the synchronized data state. B3-MAN-01: a fresh read starts from an EMPTY session
            # and records what it created (housekeeping lines around the recorded `read`, never part of the record)
            self.worker.run(RESET_ALL_R + read + MARK_READ_R, timeout=300, isolate=False)
            self._data_signature, self._input_sha256 = dsig, sha
            self._input_rows = int(len(ds.raw))
            self._generation = self.worker.generation
        # persistent by design: `dat` of this view. B3-MAN-01: prepared from the read state only, and the result is
        # recorded as the baseline every isolated request starts from (housekeeping lines, not part of the record)
        try:
            self.worker.run(RESET_TO_READ_R + prepare + MARK_PREPARED_R, timeout=300, isolate=False)
        except Exception:
            self._data_signature = None         # the next isolated script removes the read state, so read it again
            raise
        self._signature, self._load_script = sig, read + prepare
        self._bound = {"content_id": cid, "view_id": vid, "prepare_signature": sig,
                       "data_signature": dsig, "input_sha256": self._input_sha256, "input_rows": self._input_rows,
                       "load_script": self._load_script, "generation": self._generation}

    @property
    def load_script(self) -> str:
        """The data-load script currently executed in the worker (call ensure_data first)."""
        return self._load_script

    @property
    def bound(self) -> dict[str, Any] | None:
        """The view state the worker was last synchronized with (None after an invalidation or a failed load)."""
        return dict(self._bound) if self._bound else None

    def invalidate(self) -> None:
        self._signature = None
        self._data_signature = None
        self._input_sha256 = ""
        self._bound = None

    def provenance(self, ds: Dataset, script: str) -> dict[str, Any]:
        """AUD135-07: the immutable analysis-view provenance of a result, captured at fit time right after
        `ensure_data` (the worker, its CSV and the view are synchronized): content and view identities, the SHA-256 of
        the exact CSV bytes R read (before any projection or pseudonymization), the script, and the snapshot needed to
        rebuild the view later. Historical exports reproduce a result only when this proof can be re-established.

        AUD136-01: the identities come from the state captured when the worker was synchronized (`bound`), never from
        a later live view; a view that is not that state is refused (no provenance can be claimed for it)."""
        from ..core.identity import IDENTITY_SCHEMA, view_id
        from ..discovery.history import snapshot

        b = self._bound
        if not b or not (self.worker.alive and self.worker.generation == b["generation"]):
            raise RuntimeError("no synchronized worker state: call ensure_data before recording provenance")
        if view_id(ds) != b["view_id"]:
            raise RuntimeError("the data view changed after the worker was synchronized; provenance refused")
        return {"schema": PROVENANCE_SCHEMA, "identity_schema": IDENTITY_SCHEMA, "content_id": b["content_id"],
                "view_id": b["view_id"], "input_sha256": b["input_sha256"], "input_rows": b["input_rows"],
                "input_file": "data.csv", "load_script_sha256": _text_sha256(b["load_script"]),
                "script_sha256": _text_sha256(script), "snapshot": snapshot(ds),
                "treatments": [dict(t.to_dict(), description=d) for t, d in getattr(ds, "treatments", [])]}

    def new_plot_path(self) -> Path:
        return self.workdir / "plots" / f"{uuid.uuid4().hex[:12]}.png"

    # ---- analysis ---------------------------------------------------
    def run(self, ds: Dataset, *, kind: str, title: str, body: str, packages: list[str],
            inputs: dict[str, Any], timeout: float = 300.0) -> tuple[AnalysisResult, Any]:
        """Run `body` after the data-load script. Returns (result shell, raw R result).

        The recorded script is exactly what the worker evaluated: the data
        load script (run when the data/metadata last changed) followed by `body`.
        B3-MAN-01: `body` runs isolated (`RWorker.run(isolate=True)`): the session is first reset to the data-load
        baseline, so the body sees only the synchronized data state - the same as a fresh R session running the
        recorded script; nothing an earlier request created (optional outputs, fits, tables, hooks) can be inherited.
        """
        self.ensure_data(ds)
        script = self._load_script + ANALYSIS_HEADER + body
        prov = self.provenance(ds, script)
        t0 = time.perf_counter()
        try:
            resp = self.worker.run(body, packages=packages, timeout=timeout, isolate=True)
        except RScriptError as e:
            versions = self.worker.request("versions", {"packages": packages}).result
            failed = AnalysisResult(
                kind=kind, title=title, engine=_engine(versions), script=script, inputs=inputs,
                status=Status.FAILED, messages=[f"R error: {e}"] + explain_r_error(str(e)),
                elapsed_s=time.perf_counter() - t0,
            )
            failed.values["analysis_provenance"] = prov
            return failed, None
        result = AnalysisResult(
            kind=kind, title=title, engine=_engine(resp.versions), script=script, inputs=inputs,
            status=Status.WARNING if resp.warnings else Status.OK,
            messages=[f"R warning: {w}" for w in resp.warnings],
            elapsed_s=resp.elapsed,
        )
        result.values["analysis_provenance"] = prov
        return result, resp.result


ROW_COLUMN = "sx_row"


def csv_frame(ds: Dataset, aliases: set[str] | None = None) -> pd.DataFrame:
    """The frame `export_data` writes. A file with ONE column cannot tell an empty field from an empty line: pandas
    quotes it (\"\"), which R's read.csv refused for numbers and silently dropped for text, while a bare empty line is
    dropped by every default reader (W0-D12). So a one-column frame with an empty field also carries the row number
    (`sx_row`, 1..n): every line then has a comma, no reader can skip it, and R's load script drops the column right
    after reading (codegen.data_load_parts). Files that had no empty field, and all files with 2+ columns, are
    byte-identical to earlier versions (historical input hashes still verify)."""
    base = [n for n in ds.variables if not ds.is_derived(n)
            and (aliases is None or ds.var(n).alias in aliases)]
    frame = ds.analysis_frame(base, filtered=False)
    frame.columns = [ds.var(n).alias for n in frame.columns]
    for n in ds.variables.values():
        if n.storage is Storage.DATETIME and n.alias in frame.columns:
            col = frame[n.alias]
            frame[n.alias] = col.map(lambda x: "" if pd.isna(x) else pd.Timestamp(x).isoformat())
    labels = ds.holdout_labels()
    if labels is not None:
        frame["sx_split"] = labels  # train/holdout assignment computed in Python (seeded)
    if frame.shape[1] == 1:
        col = frame.iloc[:, 0]
        if bool((col.isna() | col.map(lambda x: isinstance(x, str) and x == "")).any()):
            frame[ROW_COLUMN] = range(1, len(frame) + 1)
    return frame


def row_column_needed(ds: Dataset, aliases: set[str] | None = None) -> bool:
    """Does the data file for these columns carry the `sx_row` column (see csv_frame)?"""
    base = [n for n in ds.variables if not ds.is_derived(n) and (aliases is None or ds.var(n).alias in aliases)]
    if len(base) + bool(ds.holdout) != 1:
        return False
    return ROW_COLUMN in csv_frame(ds, aliases).columns


def export_data(ds: Dataset, path: Path, aliases: set[str] | None = None) -> None:
    """Source variables only, unfiltered: derived variables and filters are applied by
    the R load script itself so the recorded code reproduces them. `aliases` limits the columns."""
    # Default float formatting is repr(), so values round-trip exactly.
    csv_frame(ds, aliases).to_csv(path, index=False, na_rep="", encoding="utf-8", lineterminator="\n")


R_ERROR_HINTS = [
    ("contrasts can be applied only to factors with 2 or more levels",
     "A categorical variable has only one category in the rows analysed (after removing missing values). "
     "Remove it, or check filters and missing data."),
    ("0 (non-NA) cases", "No rows are complete on all the variables used. Check missing data and filters."),
    ("not identifiable", "Some coefficients cannot be estimated: variables are redundant (perfectly related) "
     "or a combination of categories has no data."),
    ("cannot allocate vector", "Not enough memory: the model is too large (often a categorical variable with "
     "very many categories)."),
    ("new levels", "A category appears in the evaluation data but not in the data used to fit the model."),
    ("Hessian is not positive definite", "Standard errors could not be computed: usually a random-effect variance is "
     "(near) zero, or the data are too sparse for this model. Simplify the random effects, or fit the model without "
     "random effects (e.g. Ordinal logistic regression in the Analysis Builder)."),
    ("Hessian is numerically singular", "Standard errors could not be computed: some parameters are not identified "
     "(sparse categories, separation, or redundant predictors)."),
]


def explain_r_error(message: str) -> list[str]:
    return [f"What this means: {hint}" for pattern, hint in R_ERROR_HINTS if pattern in message]


def _engine(versions: dict[str, Any]) -> EngineInfo:
    pk = {k: (v or "not installed") for k, v in (versions.get("packages") or {}).items()}
    return EngineInfo(engine="R", version=versions.get("r_version", "unknown"), packages=pk)
