"""Imputation sets: separate, lossless, checksummed, compressed storage of multiply imputed data (v1.5.0, M06 / OD13 /
OD23).

An `ImputationSet` persists the observed originals of the frozen view ONCE (plan variables, original row ids, cell
states) plus, per imputation, only the imputed cells. Completed datasets are reconstructed on demand and verified
against the completed-data SHA-256 recorded at creation. The archive is a ZIP (deflate) with an exact member inventory:

    manifest.json        versioned manifest (schema sx-mi-set/2; sx-mi-set/1 sets are read unchanged); its SHA-256 is
                         the set's trust root
    original.parquet     plan variables of the frozen view (observed cells; every other cell missing), exactly the
                         user's column names and nothing else (schema 1: + an internal `row_id` column, see below)
    row_ids.bin          original row ids (int64 LE, view order; schema 2)
    states.bin           int8 cell states (n x p, row-major)
    where.json           imputed cell positions per imputed variable (0-based view rows)
    imp_NNNN.bin         imputed cells of imputation NNNN: per imputed variable in visit order, float64 LE values
                         (numeric) or int32 LE 0-based level indices (categorical)
    chains.json          per-chain logs: iteration traces, logged events, methods actually used, warnings

Reading validates (fail closed, capability `mi.store.integrity` / `mi.store.size_limit`): the exact inventory, the
declared and the actual uncompressed size of every member (bounded decompression), each member's SHA-256 against the
manifest, the manifest's SHA-256 against the trust root the caller holds (project table / returned at creation),
dimensions, level ranges and finiteness. A status other than "complete" (cancelled, failed, crashed, needs review) is
never eligible for pooling. Writes are atomic (temporary file in the same folder, fsync, read-back validation,
replace). Row-level export requires explicit consent (`ExportConsent`) and goes through the spreadsheet-safe CSV writer.

Internal names never share the user's column namespace (v1.5.1, SX150-AUD-020 / -021): schema 2 keeps the row ids in
their own member (schema 1 wrote them as a `row_id` column next to the user's columns, so a user variable `row_id` could
not be stored); export metadata columns (`.imp`, `.id`) take a collision-free name (`export_metadata_names`) that is
recorded in the export record, and user columns are never renamed or overwritten.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import io
import json
import os
import struct
import tempfile
import uuid
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping

import numpy as np
import pandas as pd

from ..core.identity import _column_bytes, canonical
from ..core.numfmt import fmt_num
from . import defaults as D
from .capabilities import MIRefusal
from .missingness import CellState, FrozenView

try:                                           # pyarrow decoding errors of a malformed (self-consistent) member
    from pyarrow import ArrowException as _ArrowError
except ImportError:                            # pragma: no cover - pyarrow is a pinned dependency
    class _ArrowError(Exception):
        pass

SET_SCHEMA = "sx-mi-set/2"            # v1.5.1: row ids in their own member (SX150-AUD-020)
SET_SCHEMA_V1 = "sx-mi-set/1"         # v1.5.0 layout: read (and re-sealed) unchanged
READABLE_SCHEMAS = (SET_SCHEMA_V1, SET_SCHEMA)
ROW_IDS_MEMBER = "row_ids.bin"
EXPORT_METADATA = (("imputation", ".imp"), ("row_id", ".id"))     # mice's long-format names (default)
STATUSES = ("complete", "incomplete", "failed", "needs_review")
PRIVACY_NOTE = ("Imputation sets contain row-level data (original observed values and imputed values). They are never "
                "exported, copied or embedded in teaching code, plots or archives without an explicit export consent.")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def manifest_bytes(manifest: Mapping[str, Any]) -> bytes:
    return json.dumps(manifest, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def frame_sha256(frame: pd.DataFrame) -> str:
    """Typed, bit-exact SHA-256 of a frame (row ids, column names, each column's values; core.identity encoding)."""
    h = hashlib.sha256()
    h.update(np.asarray(frame.index, dtype="<i8").tobytes())
    for c in frame.columns:
        sub = hashlib.sha256()
        kind = _column_bytes(frame[c].reset_index(drop=True), sub)
        h.update(canonical([str(c), kind, sub.hexdigest()]).encode("utf-8"))
    return h.hexdigest()


def column_sha256(col: pd.Series) -> str:
    sub = hashlib.sha256()
    kind = _column_bytes(col.reset_index(drop=True), sub)
    return _sha(canonical([kind, sub.hexdigest()]).encode())


@dataclass(frozen=True)
class ExportConsent:
    """Explicit consent for a row-level export (OD13). `include_original` adds the `.imp = 0` original data."""

    row_level: bool
    include_original: bool = False
    note: str = ""


@dataclass
class ImputationSet:
    """A (complete or explicitly incomplete) set of imputations bound to one plan and frozen view.

    Public API for pooled analyses: `m`, `completed(i)` (1-based), `completed_all()`, `manifest`, `is_complete`,
    `eligible_for_pooling`, `r_list_script(...)`."""

    manifest: dict[str, Any]
    original: pd.DataFrame                    # plan variables (view order), index = row ids; non-observed cells missing
    states: np.ndarray                        # n x p int8 cell states of the plan variables
    where: dict[str, np.ndarray]              # imputed variable -> 0-based view row positions
    imputed: list[dict[str, np.ndarray]]      # per completed imputation: variable -> values (float64) / level idx (int32)
    chains: list[dict[str, Any]] = field(default_factory=list)
    _verified: set[int] = field(default_factory=set, repr=False)

    # ---- identity / status
    @property
    def set_id(self) -> str:
        return self.manifest["set_id"]

    @property
    def manifest_sha256(self) -> str:
        return _sha(manifest_bytes(self.manifest))

    @property
    def status(self) -> str:
        return self.manifest["status"]

    @property
    def m(self) -> int:
        """Number of completed imputations available in this set."""
        return len(self.imputed)

    @property
    def is_complete(self) -> bool:
        mf = self.manifest
        return mf["status"] == "complete" and mf["m_completed"] == mf["m_planned"] == len(self.imputed) \
            and mf["m_failed"] == 0

    @property
    def eligible_for_pooling(self) -> bool:
        """Complete and (when mice logged events) explicitly reviewed; m >= 2."""
        rv = self.manifest.get("review") or {}
        return self.is_complete and self.m >= D.M_MIN_POOLED and (not rv.get("required") or bool(rv.get("acknowledged")))

    def require_poolable(self) -> None:
        if not self.eligible_for_pooling:
            raise MIRefusal("mi.store.incomplete", f"status {self.status}, {self.m} of {self.manifest['m_planned']} "
                            "imputations" + (", logged events need review" if (self.manifest.get("review") or {})
                                             .get("required") and not self.manifest["review"].get("acknowledged") else ""))

    @property
    def variables(self) -> list[dict[str, Any]]:
        return self.manifest["variables"]

    def _var(self, name: str) -> dict[str, Any]:
        for v in self.variables:
            if v["name"] == name:
                return v
        raise KeyError(name)

    # ---- completed data
    def completed(self, i: int, *, categorical: bool = False, verify: bool = True) -> pd.DataFrame:
        """Completed dataset i (1-based): the original plan columns in view order with their original dtypes and codes,
        imputed cells filled, structural / unimputed cells left missing; index = original row ids ("row_id").
        `categorical=True` returns categorical columns as pandas Categoricals over the declared codes (ordinal:
        ordered). The reconstruction is checked against the completed-data SHA-256 recorded at creation."""
        if not isinstance(i, (int, np.integer)) or isinstance(i, bool) or not 1 <= i <= self.m:
            raise MIRefusal("mi.store.index", f"imputation {i!r} of {self.m}")
        df = self.original.copy(deep=True)
        imp = self.imputed[i - 1]
        for name, pos in self.where.items():
            v = self._var(name)
            vals = imp[name]
            if v["levels"] is not None and _text_levels(v):
                col = df[name].astype(object).to_numpy().copy()
                for p_, k in zip(pos, vals):
                    col[p_] = v["levels"][int(k)]
                df[name] = pd.Series(col, index=df.index, dtype=object).where(pd.notna(col), None)
            else:
                col = df[name].to_numpy(dtype="float64").copy()
                col[pos] = np.asarray(v["levels"], dtype="float64")[vals] if v["levels"] is not None else vals
                df[name] = col
        if verify and i not in self._verified:
            want = self.manifest["imputations"][i - 1]["completed_sha256"]
            if frame_sha256(df) != want:
                raise MIRefusal("mi.store.integrity", f"completed dataset {i} does not reproduce its recorded hash")
            self._verified.add(i)
        if categorical:
            for v in self.variables:
                if v["levels"] is not None:
                    df[v["name"]] = pd.Categorical(df[v["name"]], categories=v["levels"],
                                                   ordered=v["measure"] == "ordinal")
        return df

    def completed_all(self, **kw: Any) -> list[pd.DataFrame]:
        return [self.completed(i, **kw) for i in range(1, self.m + 1)]

    def row_ids(self) -> np.ndarray:
        return self.original.index.to_numpy(dtype="int64")

    # ---- export (explicit consent)
    @property
    def export_columns(self) -> dict[str, str]:
        """The names of the export metadata columns for this set (see `export_metadata_names`)."""
        return export_metadata_names([v["name"] for v in self.variables])

    def export_individual(self, folder: str | os.PathLike, consent: ExportConsent | None,
                          which: Iterable[int] | None = None) -> dict[str, Any]:
        """One CSV per imputation: the row-id metadata column (`.id`, or its collision-free name) first, then the
        user's columns unchanged."""
        _require_consent(consent)
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        from ..export.safe_text import frame_csv

        files = {}
        idx = list(which) if which is not None else list(range(1, self.m + 1))
        if consent.include_original:
            files["imputation_0_original.csv"] = _write_text(folder / "imputation_0_original.csv",
                                                             frame_csv(self._export_frame(None)))
        for i in idx:
            name = f"imputation_{i}.csv"
            files[name] = _write_text(folder / name, frame_csv(self._export_frame(i)))
        return self._export_record("individual", files, consent)

    def export_long(self, path: str | os.PathLike, consent: ExportConsent | None) -> dict[str, Any]:
        """Long format: `.imp` (1..m; 0 = original only when consented) and `.id` (original row id) first (each under
        its collision-free name, recorded in the export record). The rows are m copies of the same participants: never
        analyse the stacked file as independent observations."""
        _require_consent(consent)
        from ..export.safe_text import frame_csv

        parts = ([self._export_frame(None, imp=0)] if consent.include_original else []) + \
                [self._export_frame(i, imp=i) for i in range(1, self.m + 1)]
        long = pd.concat(parts, ignore_index=True)
        sha = _write_text(Path(path), frame_csv(long))
        return self._export_record("long", {Path(path).name: sha}, consent)

    def _export_frame(self, i: int | None, imp: int | None = None) -> pd.DataFrame:
        meta = self.export_columns
        df = (self.original.copy() if i is None else self.completed(i)).reset_index(drop=True)
        df.insert(0, meta["row_id"], self.row_ids())
        if imp is not None:
            df.insert(0, meta["imputation"], np.full(len(df), imp, dtype="int64"))
        return df

    def _export_record(self, kind: str, files: dict[str, str], consent: ExportConsent) -> dict[str, Any]:
        meta = self.export_columns
        cols = {key: meta[key] for key, _ in EXPORT_METADATA if kind == "long" or key == "row_id"}
        rec = {"set_id": self.set_id, "manifest_sha256": self.manifest_sha256, "kind": kind, "files": files,
               "include_original": consent.include_original, "note": consent.note,
               "at": _dt.datetime.now().isoformat(timespec="seconds"),
               "warning": "row-level data exported with explicit consent; stacked rows are not independent",
               "metadata_columns": cols}
        moved = {dflt: meta[key] for key, dflt in EXPORT_METADATA if key in cols and meta[key] != dflt}
        if moved:
            rec["metadata_note"] = metadata_note(moved)
        return rec

    # ---- R hand-off for within-imputation fits (pool workstream)
    def r_list_script(self, csv_path: str, var_name: str = "sx_mi_data", ds: Any = None) -> tuple[str, pd.DataFrame]:
        """(R script, long frame to write at `csv_path`): the script reads the long CSV of the m completed datasets
        (alias columns, `.imp`, `.id`; numeric values as exact C99 hex text) and assigns `var_name` = list of m
        data.frames, one per imputation, with every categorical variable a factor over the declared codes labelled
        like the app's data load (codegen.level_labels when `ds` is given). Requires a poolable set."""
        self.require_poolable()
        from ..rbridge.codegen import r_str, r_vec, unique_labels

        rows = []
        for i in range(1, self.m + 1):
            df = self.completed(i)
            out = pd.DataFrame({".imp": i, ".id": df.index.to_numpy()})
            for v in self.variables:
                col = df[v["name"]]
                if v["levels"] is None:
                    out[v["alias"]] = [("" if not np.isfinite(x) else float(x).hex()) for x in col.to_numpy(float)]
                else:
                    idx = {(_key(c)): k + 1 for k, c in enumerate(v["levels"])}
                    out[v["alias"]] = ["" if (x is None or (isinstance(x, float) and x != x)) else str(idx[_key(x)])
                                       for x in col]
            rows.append(out)
        long = pd.concat(rows, ignore_index=True)
        lines = [f"# ---- StatExplore: completed datasets of imputation set {self.set_id} "
                 f"(m = {self.m}, plan {self.manifest['plan']['plan_id'][:12]}) ----",
                 f"sx_mi_long <- utils::read.csv({r_str(csv_path)}, colClasses = \"character\", na.strings = \"\", "
                 "check.names = FALSE)",
                 f"{var_name} <- lapply(seq_len({self.m}), function(sx_i) {{",
                 "  sx_d <- sx_mi_long[sx_mi_long$.imp == as.character(sx_i), , drop = FALSE]",
                 "  data.frame(",
                 "    sx_id = as.integer(sx_d$.id),"]
        cols = []
        for v in self.variables:
            a = v["alias"]
            if v["levels"] is None:
                cols.append(f"    {a} = as.numeric(sx_d${a})")
            else:
                if ds is not None:
                    from ..rbridge.codegen import level_labels

                    labs = level_labels(ds, v["name"], list(v["levels"]))
                else:
                    labs = unique_labels(list(v["level_labels"]))
                cols.append(f"    {a} = factor(as.integer(sx_d${a}), levels = seq_len({len(labs)}), "
                            f"labels = {r_vec(labs)})")
        lines.append(",\n".join(cols))
        lines += ["  , check.names = FALSE)", "})"]
        return "\n".join(lines) + "\n", long

    # ---- archive
    def seal(self) -> None:
        """Record the member inventory (sizes, SHA-256) in the manifest; done once when the set is built."""
        self.manifest["members"] = {k: {"sha256": _sha(v), "size": len(v)} for k, v in self._members().items()}

    def to_bytes(self, limits: D.ResourceLimits | None = None) -> bytes:
        limits = limits or D.ResourceLimits()
        members = self._members()
        mf = self.manifest
        if mf.get("members") != {k: {"sha256": _sha(v), "size": len(v)} for k, v in members.items()}:
            raise MIRefusal("mi.store.integrity", "the set's data no longer match its sealed manifest")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            z.writestr(_info("manifest.json"), manifest_bytes(mf))
            for k in sorted(members):
                z.writestr(_info(k), members[k])
        data = buf.getvalue()
        if len(data) > limits.max_archive_bytes:
            raise MIRefusal("mi.store.size_limit", f"archive {fmt_num(len(data), kind='count')} bytes > {fmt_num(limits.max_archive_bytes, kind='count')}")
        return data

    def _members(self) -> dict[str, bytes]:
        v1 = self.manifest.get("schema") == SET_SCHEMA_V1
        orig = self.original.reset_index(drop=not v1)        # schema 1: the v1.5.0 `row_id` column, bytes unchanged
        buf = io.BytesIO()
        orig.to_parquet(buf, engine="pyarrow", index=False)
        out = {"original.parquet": buf.getvalue(),
               "states.bin": np.ascontiguousarray(self.states, dtype="<i1").tobytes(),
               "where.json": json.dumps({k: v.tolist() for k, v in self.where.items()}, sort_keys=True).encode(),
               "chains.json": json.dumps(self.chains, sort_keys=True, allow_nan=False).encode()}
        if not v1:
            out[ROW_IDS_MEMBER] = np.ascontiguousarray(self.row_ids(), dtype="<i8").tobytes()
        for rec, imp in zip(self.manifest["imputations"], self.imputed):
            out[rec["member"]] = _imp_bytes(imp, self.manifest["layout"])
        return out

    def save(self, path: str | os.PathLike, limits: D.ResourceLimits | None = None) -> str:
        """Atomic write: temporary file in the same folder, fsync, read-back validation, replace. Returns the
        manifest SHA-256 (the trust root to keep)."""
        data = self.to_bytes(limits)
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(suffix=".sxmi.tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            check = Path(tmp).read_bytes()
            from_bytes(check, self.manifest_sha256, limits)          # read-back validation before replacing
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        return self.manifest_sha256


def _info(name: str) -> zipfile.ZipInfo:
    zi = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))     # fixed time: archives are reproducible
    zi.compress_type = zipfile.ZIP_DEFLATED
    return zi


def _text_levels(v: Mapping[str, Any]) -> bool:
    return any(isinstance(c, str) for c in (v["levels"] or []))


def _key(c: Any) -> Any:
    if isinstance(c, str):
        return ("s", c)
    return ("n", float(c))


def _imp_bytes(imp: Mapping[str, np.ndarray], layout: list[dict[str, Any]]) -> bytes:
    parts = []
    for item in layout:
        a = imp[item["name"]]
        parts.append(np.asarray(a, dtype="<f8" if item["dtype"] == "f8" else "<i4").tobytes())
    return b"".join(parts)


def _write_text(path: Path, text: str) -> str:
    data = text.encode("utf-8")
    tmp = path.with_name(f".{path.name}.partial")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return _sha(data)


def export_metadata_names(user_columns: Iterable[Any]) -> dict[str, str]:
    """Collision-free export metadata column names (SX150-AUD-021): {"imputation": ..., "row_id": ...}. mice's `.imp`
    / `.id` unless a user column already has that exact name; then `.sx_imp` / `.sx_id`, `.sx_imp_2`, ... (the first
    name no user column and no other metadata column uses). User columns are never renamed, dropped or overwritten."""
    used = {str(c) for c in user_columns}
    out: dict[str, str] = {}
    for key, default in EXPORT_METADATA:
        alt = ".sx_" + default[1:]
        cand, k = default, 1
        while cand in used:
            k += 1
            cand = alt if k == 2 else f"{alt}_{k - 1}"
        used.add(cand)
        out[key] = cand
    return out


def metadata_note(moved: Mapping[str, str]) -> str:
    return ("Your data already have a column named " + " and ".join(f"'{d}'" for d in moved) + ", so the export's "
            + "; ".join(f"'{d}' metadata column is named '{n}'" for d, n in moved.items())
            + ". Your columns are exported unchanged under their own names.")


def _require_consent(consent: ExportConsent | None) -> None:
    if not isinstance(consent, ExportConsent) or consent.row_level is not True:
        raise MIRefusal("mi.store.export_consent")


# ---- read ---------------------------------------------------------------------------------------------------------------

# Low-level errors of a damaged ZIP container or member (SX150-AUD-023): CRC mismatch / bad headers (BadZipFile),
# corrupt deflate stream (zlib.error), truncated member (EOFError), unsupported compression or encryption
# (NotImplementedError / RuntimeError), malformed header fields (struct.error, ValueError, OverflowError), I/O-level
# failures (OSError, which also covers lzma / bz2 errors). They are refused as `mi.store.integrity`; nothing is kept.
# v1.5.1 (G5-N7): malformed member records of the manifest are checked explicitly in `_read_container`, so the
# programming-error classes (KeyError / TypeError / AttributeError) are no longer caught here: a defect in this code
# propagates as itself instead of being reported as a damaged archive (fail closed either way: no set is returned).
_CONTAINER_ERRORS = (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError, struct.error,
                     ValueError, OverflowError, OSError)


def _read_member(z: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> bytes:
    if info.file_size > limit:
        raise MIRefusal("mi.store.size_limit", f"{info.filename}: declared {fmt_num(info.file_size, kind='count')} bytes > {fmt_num(limit, kind='count')}")
    with z.open(info) as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise MIRefusal("mi.store.size_limit", f"{info.filename}: more than {fmt_num(limit, kind='count')} bytes when decompressed")
    return data


def from_bytes(data: bytes, expected_manifest_sha256: str | None = None,
               limits: D.ResourceLimits | None = None) -> ImputationSet:
    """Read and VERIFY an archive (fail closed). `expected_manifest_sha256` is the trust root recorded outside the
    archive (project table, creation result); without it the archive is only self-consistent."""
    limits = limits or D.ResourceLimits()
    if len(data) > limits.max_archive_bytes:
        raise MIRefusal("mi.store.size_limit", f"archive {fmt_num(len(data), kind='count')} bytes")
    try:
        mf, raw = _read_container(data, expected_manifest_sha256, limits)
    except MIRefusal:
        raise
    except _CONTAINER_ERRORS as e:
        raise MIRefusal("mi.store.integrity", f"damaged archive ({type(e).__name__}: {e})") from None
    return _assemble(mf, raw, limits)


def _read_container(data: bytes, expected_manifest_sha256: str | None,
                    limits: D.ResourceLimits) -> tuple[dict[str, Any], dict[str, bytes]]:
    """The manifest and the checksum-verified member bytes (low-level ZIP errors propagate to `from_bytes`)."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise MIRefusal("mi.store.integrity", f"not a readable archive ({e})") from None
    with z:
        infos = {i.filename: i for i in z.infolist()}
        if len(infos) != len(z.infolist()) or "manifest.json" not in infos:
            raise MIRefusal("mi.store.integrity", "manifest missing or duplicate member names")
        mraw = _read_member(z, infos["manifest.json"], limits.max_member_uncompressed_bytes)
        if expected_manifest_sha256 is not None and _sha(mraw) != expected_manifest_sha256:
            raise MIRefusal("mi.store.integrity", "the manifest does not match the recorded trust root")
        try:
            mf = json.loads(mraw)
        except ValueError:
            raise MIRefusal("mi.store.integrity", "manifest is not JSON") from None
        if not isinstance(mf, dict) or mf.get("schema") not in READABLE_SCHEMAS:
            raise MIRefusal("mi.store.schema", f"{mf.get('schema') if isinstance(mf, dict) else type(mf).__name__!r}")
        if manifest_bytes(mf) != mraw:
            raise MIRefusal("mi.store.integrity", "manifest is not in canonical form")
        declared = mf.get("members") or {}
        if not isinstance(declared, dict) or not all(
                isinstance(r, dict) and type(r.get("size")) is int and isinstance(r.get("sha256"), str)
                for r in declared.values()):
            raise MIRefusal("mi.store.integrity", "member inventory is malformed")
        if set(infos) != set(declared) | {"manifest.json"}:
            extra = sorted(set(infos) - set(declared) - {"manifest.json"})
            missing = sorted(set(declared) - set(infos))
            raise MIRefusal("mi.store.integrity", f"inventory mismatch (missing {missing}, undeclared {extra})")
        raw: dict[str, bytes] = {}
        for name, rec in declared.items():
            b = _read_member(z, infos[name], limits.max_member_uncompressed_bytes)
            if len(b) != rec["size"] or _sha(b) != rec["sha256"]:
                raise MIRefusal("mi.store.integrity", f"member {name} does not match its checksum")
            raw[name] = b
    return mf, raw


def _assemble(mf: dict[str, Any], raw: Mapping[str, bytes], limits: D.ResourceLimits) -> ImputationSet:
    try:
        if mf["status"] not in STATUSES:
            raise MIRefusal("mi.store.integrity", f"status {mf['status']!r}")
        recs = mf["imputations"]
        v1 = mf["schema"] == SET_SCHEMA_V1
        expected = {"original.parquet", "states.bin", "where.json", "chains.json"} | {r["member"] for r in recs} \
            | (set() if v1 else {ROW_IDS_MEMBER})
        if set(raw) != expected:
            raise MIRefusal("mi.store.integrity", "members do not match the imputation index")
        if mf["m_completed"] != len(recs) or (mf["status"] == "complete" and (
                mf["m_completed"] != mf["m_planned"] or mf["m_failed"] != 0)):
            raise MIRefusal("mi.store.integrity", "status and imputation counts disagree")
        orig = pd.read_parquet(io.BytesIO(raw["original.parquet"]), engine="pyarrow")
        names = [v["name"] for v in mf["variables"]]
        if v1:
            if list(orig.columns) != ["row_id"] + names:
                raise MIRefusal("mi.store.integrity", "original columns do not match the manifest")
            orig = orig.set_index("row_id")
        else:
            if list(orig.columns) != names:
                raise MIRefusal("mi.store.integrity", "original columns do not match the manifest")
            rid = raw[ROW_IDS_MEMBER]
            if len(rid) != 8 * len(orig):
                raise MIRefusal("mi.store.integrity", "row ids do not match the number of rows")
            orig.index = pd.Index(np.frombuffer(rid, dtype="<i8").astype("int64"), name="row_id")
            if not orig.index.is_unique:
                raise MIRefusal("mi.store.integrity", "row ids are not unique")
        for v in mf["variables"]:
            if v["levels"] is not None and _text_levels(v):
                orig[v["name"]] = orig[v["name"]].astype(object).where(orig[v["name"]].notna(), None)
            elif not pd.api.types.is_float_dtype(orig[v["name"]]):
                orig[v["name"]] = orig[v["name"]].astype("float64")
        n, p = len(orig), len(names)
        if n != mf["n_rows"] or frame_sha256(orig) != mf["original_sha256"]:
            raise MIRefusal("mi.store.integrity", "original data do not match the manifest")
        st = np.frombuffer(raw["states.bin"], dtype="<i1")
        if st.size != n * p:
            raise MIRefusal("mi.store.integrity", "state matrix has the wrong size")
        st = st.reshape(n, p).astype("int8")
        where_raw = {k: np.asarray(v, dtype="int64") for k, v in json.loads(raw["where.json"]).items()}
        layout = mf["layout"]
        # where.json is written with sorted keys; the layout is in visit order (v1.5.0 migui fix: a visit order that
        # is not alphabetical made every such set unreadable). Same names and counts required; visit order restored.
        if sorted(x["name"] for x in layout) != sorted(where_raw) or len(layout) != len(where_raw) \
                or any(len(where_raw[x["name"]]) != x["count"] for x in layout):
            raise MIRefusal("mi.store.integrity", "imputed cell layout does not match the positions")
        where = {x["name"]: where_raw[x["name"]] for x in layout}
        for x in layout:
            pos = where[x["name"]]
            j = names.index(x["name"])
            if len(pos) and (pos.min() < 0 or pos.max() >= n or not (np.isin(st[pos, j],
                                                                              [int(s) for s in (CellState.BLANK,
                                                                                                CellState.DECLARED)])).all()):
                raise MIRefusal("mi.store.integrity", f"{x['name']}: imputed positions are not eligible missing cells")
        imputed = []
        size = sum(x["count"] * (8 if x["dtype"] == "f8" else 4) for x in layout)
        for r in recs:
            b = raw[r["member"]]
            if len(b) != size:
                raise MIRefusal("mi.store.integrity", f"{r['member']} has the wrong size")
            imp, off = {}, 0
            for x in layout:
                w = 8 if x["dtype"] == "f8" else 4
                a = np.frombuffer(b[off: off + w * x["count"]], dtype="<f8" if w == 8 else "<i4").copy()
                off += w * x["count"]
                v = next(vv for vv in mf["variables"] if vv["name"] == x["name"])
                if w == 8 and not np.isfinite(a).all():
                    raise MIRefusal("mi.store.integrity", f"{x['name']}: nonfinite imputed value")
                if w == 4 and (a.min(initial=0) < 0 or a.max(initial=0) >= len(v["levels"] or [])):
                    raise MIRefusal("mi.store.integrity", f"{x['name']}: level index out of range")
                imp[x["name"]] = a
            imputed.append(imp)
        chains = json.loads(raw["chains.json"])
    except MIRefusal:
        raise
    except (KeyError, TypeError, ValueError, StopIteration, IndexError, AttributeError, OSError, NotImplementedError,
            _ArrowError) as e:
        raise MIRefusal("mi.store.integrity", f"malformed set ({type(e).__name__}: {e})") from None
    return ImputationSet(mf, orig, st, where, imputed, chains)


def load(path: str | os.PathLike, expected_manifest_sha256: str | None = None,
         limits: D.ResourceLimits | None = None) -> ImputationSet:
    limits = limits or D.ResourceLimits()
    p = Path(path)
    if p.stat().st_size > limits.max_archive_bytes:
        raise MIRefusal("mi.store.size_limit", f"{fmt_num(p.stat().st_size, kind='count')} bytes")
    return from_bytes(p.read_bytes(), expected_manifest_sha256, limits)


# ---- building a set (engine) --------------------------------------------------------------------------------------------

def build(*, plan: Any, view: FrozenView, chains: list[dict[str, Any]], status: str, status_reason: str,
          engine_info: Mapping[str, Any], inputs: Mapping[str, str], estimate: Mapping[str, Any],
          elapsed_s: float, lineage: Mapping[str, Any] | None = None, failures: list[dict[str, Any]] | None = None,
          base: ImputationSet | None = None, set_id: str | None = None) -> ImputationSet:
    """Assemble a set from verified chain results (engine). `base`: an existing set whose imputations are kept
    unchanged, first (extension with new streams)."""
    names = list(plan.variables)
    original = view.values[names].copy()
    original.index = pd.Index(np.asarray(view.row_ids, dtype="int64"), name="row_id")
    for n in names:
        if pd.api.types.is_numeric_dtype(original[n]):
            original[n] = original[n].astype("float64")
    states = np.column_stack([view.state(n) for n in names]).astype("int8")
    imputed_names = plan.visit_sequence()
    where = {n: np.flatnonzero(view.missing_mask(n)).astype("int64") for n in imputed_names}
    vinfo = []
    for n in names:
        v = view.var(n)
        vinfo.append({"name": n, "alias": v.alias, "display_name": v.display_name, "measure": v.measure,
                      "storage": v.storage, "role": plan.role(n), "view_role": v.role,
                      "levels": list(v.levels) if v.levels is not None else None,
                      "level_labels": list(v.level_labels) if v.level_labels is not None else None,
                      "method": plan.method_of(n)})
    layout = [{"name": n, "dtype": "i4" if view.var(n).is_categorical else "f8", "count": int(len(where[n]))}
              for n in imputed_names]
    imputations, imputed, chain_logs = [], [], []
    if base is not None:
        for i in range(1, base.m + 1):
            imputations.append(dict(base.manifest["imputations"][i - 1], member=f"imp_{i:04d}.bin"))
            imputed.append(base.imputed[i - 1])
        chain_logs = list(base.chains)
    for ch in chains:
        if ch.get("status") != "ok":
            continue
        i = len(imputed) + 1
        imputed.append(ch["imputed"])
        imputations.append({"index": i, "stream": ch["stream"], "member": f"imp_{i:04d}.bin",
                            "elapsed_s": ch.get("elapsed_s")})
        chain_logs.append({k: v for k, v in ch.items() if k not in ("imputed",)})
    failures = list(failures or []) + [{"stream": c["stream"], "error": c.get("error", "")} for c in chains
                                       if c.get("status") != "ok"]
    m_planned = int(plan.m)
    review_events = [e for c in chain_logs for e in (c.get("logged_events") or [])]
    mf: dict[str, Any] = {
        "schema": SET_SCHEMA, "set_id": set_id or uuid.uuid4().hex,
        "created_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "status": status, "status_reason": status_reason,
        "plan": plan.statistical_content() | {"plan_id": plan.plan_id}, "plan_rationale": [list(r) for r in plan.rationale],
        "scenario_hash": plan.scenario_hash,
        "view": view.describe(), "n_rows": int(view.n_rows), "variables": vinfo, "layout": layout,
        "masks": {n: {"imputed_cells": int(len(where[n])),
                      "where_sha256": _sha(np.asarray(where[n], dtype="<i8").tobytes()),
                      "structural_cells": int((view.state(n) == CellState.STRUCTURAL).sum())} for n in imputed_names},
        "engine": dict(engine_info), "inputs": dict(inputs), "estimate": dict(estimate),
        "actual": {"elapsed_s": float(elapsed_s)},
        "m_planned": m_planned, "m_completed": len(imputed), "m_failed": len(failures), "failures": failures,
        "streams": [r["stream"] for r in imputations],
        "lineage": dict(lineage or {"created_by": "run"}),
        "review": {"required": bool(review_events), "events": review_events, "acknowledged": None},
        "privacy": {"contains_row_level_data": True, "note": PRIVACY_NOTE},
        "original_sha256": "", "imputations": imputations,
    }
    if len(set(mf["streams"])) != len(mf["streams"]):
        raise MIRefusal("mi.store.integrity", "duplicate RNG stream in one set")
    if mf["status"] == "complete" and (mf["m_completed"] != m_planned or failures):
        mf["status"], mf["status_reason"] = "incomplete", f"{mf['m_completed']} of {m_planned} imputations completed"
    if mf["status"] == "complete" and review_events:
        mf["status"], mf["status_reason"] = "needs_review", "mice logged events that change the imputation model"
    s = ImputationSet(mf, original, states, where, imputed, chain_logs)
    mf["original_sha256"] = frame_sha256(original)
    for i in range(1, s.m + 1):                      # completed-data identities (recorded once, verified on read)
        df = s.completed(i, verify=False)
        rec = mf["imputations"][i - 1]
        rec["completed_sha256"] = frame_sha256(df)
        rec["imputed_cells_sha256"] = _sha(_imp_bytes(imputed[i - 1], layout))
        rec["columns_sha256"] = {c: column_sha256(df[c]) for c in df.columns}
    s.seal()
    return s


def acknowledge_review(s: ImputationSet, note: str) -> ImputationSet:
    """Explicit review of logged mice events (a NEW manifest, hence a new trust root): the set becomes complete and
    eligible if every imputation completed. The events stay recorded."""
    if not note.strip():
        raise MIRefusal("mi.store.incomplete", "a review note is required")
    mf = json.loads(manifest_bytes(s.manifest))
    mf["review"]["acknowledged"] = {"note": note, "at": _dt.datetime.now().isoformat(timespec="seconds")}
    if mf["status"] == "needs_review" and mf["m_completed"] == mf["m_planned"] and mf["m_failed"] == 0:
        mf["status"], mf["status_reason"] = "complete", "logged events reviewed and acknowledged"
    mf["lineage"] = dict(mf["lineage"], reviewed_from=s.manifest_sha256)
    out = ImputationSet(mf, s.original, s.states, s.where, s.imputed, s.chains)
    out.seal()
    return out


# ---- project integration (OD13 / OD23) ----------------------------------------------------------------------------------

PROJECT_TABLE_DDL = ("CREATE TABLE imputation_sets (seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, "
                     "manifest_sha256 TEXT NOT NULL, status TEXT NOT NULL, archive BLOB, tombstone TEXT)")


@dataclass
class StoredSet:
    """A project's entry for one set: the archive bytes and the trust root, or a deletion tombstone."""

    set_id: str
    manifest_sha256: str
    status: str
    archive: bytes | None
    tombstone: dict[str, Any] | None = None


class ProjectSets:
    """The imputation sets of a project (separate from the original data, which is never modified).

    Verification is lazy but never skipped (SX150-AUD-022): opening a project reads the table only (a damaged set
    never blocks opening the project or its other history), and every use - `get`, and `replay_status` before it
    advertises a replay - runs the full fail-closed check of `from_bytes` against the trust root once per archive
    (bounded by the resource limits). The outcome is cached per archive bytes; a refusal is kept with its reason."""

    def __init__(self) -> None:
        self.entries: dict[str, StoredSet] = {}
        self._cache: dict[str, ImputationSet] = {}
        self._refused: dict[str, tuple[bytes, D.ResourceLimits, str, str]] = {}

    def __len__(self) -> int:
        return len(self.entries)

    def total_bytes(self) -> int:
        return sum(len(e.archive or b"") for e in self.entries.values())

    def add(self, s: ImputationSet, limits: D.ResourceLimits | None = None) -> str:
        limits = limits or D.ResourceLimits()
        data = s.to_bytes(limits)
        if self.total_bytes() + len(data) > limits.max_project_mi_bytes:
            raise MIRefusal("mi.store.size_limit", "project imputation storage limit")
        if s.set_id in self.entries:
            raise MIRefusal("mi.store.integrity", "a set with this id already exists")
        self.entries[s.set_id] = StoredSet(s.set_id, s.manifest_sha256, s.status, data)
        return s.manifest_sha256

    def get(self, set_id: str, limits: D.ResourceLimits | None = None) -> ImputationSet:
        e = self.entries.get(set_id)
        if e is None:
            raise MIRefusal("mi.store.integrity", f"unknown set {set_id}")
        if e.archive is None:
            raise MIRefusal("mi.store.deleted", f"deleted {e.tombstone.get('deleted_at') if e.tombstone else ''}")
        if set_id not in self._cache:
            limits = limits or D.ResourceLimits()
            hit = self._refused.get(set_id)
            if hit is not None and hit[0] is e.archive and hit[1] == limits:
                raise MIRefusal(hit[2], hit[3])
            try:
                self._cache[set_id] = from_bytes(e.archive, e.manifest_sha256, limits)
            except MIRefusal as ex:
                self._refused[set_id] = (e.archive, limits, ex.capability_id, ex.detail)
                raise
            self._refused.pop(set_id, None)
        return self._cache[set_id]

    def replay_status(self, set_id: str, limits: D.ResourceLimits | None = None) -> dict[str, Any]:
        """Replay availability of a stored set: available only after the archive passed verification against its trust
        root (`verified`: True). A damaged set is reported unavailable with the refusal's capability id and reason;
        its project entry (and every dependent historical result) is kept unchanged."""
        e = self.entries.get(set_id)
        if e is None:
            return {"available": False, "verified": False, "capability_id": "mi.store.integrity",
                    "reason": "set not in this project"}
        if e.archive is None:
            from .capabilities import reason

            return {"available": False, "verified": False, "capability_id": "mi.store.deleted",
                    "reason": reason("mi.store.deleted"), "tombstone": e.tombstone}
        try:
            s = self.get(set_id, limits)
        except MIRefusal as ex:
            return {"available": False, "verified": False, "capability_id": ex.capability_id, "reason": ex.reason,
                    "manifest_sha256": e.manifest_sha256, "recorded_status": e.status}
        return {"available": True, "verified": True, "manifest_sha256": e.manifest_sha256, "status": s.status}

    def delete(self, set_id: str, dependents: list[str], *, confirm: bool = False, reason_text: str = "") -> dict[str, Any]:
        """Explicit deletion. With dependent results, `confirm=True` is required; results stay viewable and their
        replay is marked unavailable (tombstone), the set is never recreated silently."""
        e = self.entries.get(set_id)
        if e is None or e.archive is None:
            raise MIRefusal("mi.store.deleted" if e is not None else "mi.store.integrity", set_id)
        if dependents and not confirm:
            raise MIRefusal("mi.store.delete_dependents", f"{len(dependents)} dependent result(s)",
                            dependents=dependents)
        tomb = {"deleted_at": _dt.datetime.now().isoformat(timespec="seconds"), "dependents": list(dependents),
                "manifest_sha256": e.manifest_sha256, "reason": reason_text}
        self.entries[set_id] = StoredSet(set_id, e.manifest_sha256, "deleted", None, tomb)
        self._cache.pop(set_id, None)
        self._refused.pop(set_id, None)
        return tomb

    # -- SQLite (core.project) --
    def write(self, con: Any) -> None:
        con.execute(PROJECT_TABLE_DDL)
        con.executemany("INSERT INTO imputation_sets VALUES (?, ?, ?, ?, ?, ?)",
                        [(i, e.set_id, e.manifest_sha256, e.status, e.archive,
                          json.dumps(e.tombstone) if e.tombstone else None)
                         for i, e in enumerate(self.entries.values())])

    @classmethod
    def read(cls, con: Any) -> "ProjectSets":
        out = cls()
        if not con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'imputation_sets'").fetchone():
            return out
        for sid, sha, status, archive, tomb in con.execute(
                "SELECT id, manifest_sha256, status, archive, tombstone FROM imputation_sets ORDER BY seq"):
            out.entries[sid] = StoredSet(sid, sha, status, bytes(archive) if archive is not None else None,
                                         json.loads(tomb) if tomb else None)
        return out


def dependents(project: Any, set_id: str) -> list[str]:
    """Results that depend on a set: result.values["imputation_set"]["set_id"] (convention for pooled results)."""
    out = []
    for r in getattr(project, "results", []):
        ref = (r.values or {}).get("imputation_set") if isinstance(getattr(r, "values", None), dict) else None
        if isinstance(ref, dict) and ref.get("set_id") == set_id:
            out.append(r.id)
    return out


def attach(project: Any, s: ImputationSet, limits: D.ResourceLimits | None = None) -> str:
    """Store a set in the project (saved with it, atomically, with backups / autosave); returns the trust root. The set
    must have been made from this project's imported data (content identity); its own frozen view is kept even when
    the project's filters change later."""
    from ..core.identity import content_id

    if s.manifest["view"]["content_id"] != content_id(project.dataset):
        raise MIRefusal("mi.plan.view_mismatch", "the set was made from other data than this project's")
    return project.imputation_sets.add(s, limits)


def delete_set(project: Any, set_id: str, *, confirm: bool = False, reason_text: str = "") -> dict[str, Any]:
    """Explicit deletion with a dependency check (results stay viewable; their replay is marked unavailable)."""
    return project.imputation_sets.delete(set_id, dependents(project, set_id), confirm=confirm, reason_text=reason_text)


def replay_status(project: Any, set_id: str) -> dict[str, Any]:
    return project.imputation_sets.replay_status(set_id)
