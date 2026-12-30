"""Versioned data identities (v1.3.6, AUD135-06; realized-view identity schema 4 since v1.4.0-alpha.1, AUD136-01).

Three identities, never confused with each other:

1. Source file SHA-256 (`SourceInfo.sha256`): provenance of the file that was opened. It is NOT proof of the analysed
   content: one workbook holds several sheets, and a parser change can read the same bytes differently.
2. Content identity (`content_id`): SHA-256 over the imported, normalised values themselves - column names and order,
   each column's canonical kind, every value bit-exactly (little-endian float64 bits, int64 datetimes, length-prefixed
   UTF-8 text), the null mask, the row count and index - plus the parse context (source format, sheet / delimiter /
   encoding / reshape options and, conservatively, the source file SHA-256). Same sheet re-imported -> same identity;
   another sheet, an edited value, a reordered row -> another identity.
3. View identity (`view_id`): content identity + variable metadata (measures, codes, labels, user-missing, order,
   treatments) + derived-variable and filter specifications + holdout specification + the REALIZED filter mask, holdout
   assignment, the derived values and the effective coding (category levels in order). This is what a search or an
   analysis actually saw; `discovery.engine.data_signature` is this identity.

Schema `IDENTITY_SCHEMA` is recorded with every search, snapshot and analysis result. Records with an older schema
(v1.3.5 and earlier: source hash + metadata only) are UNVERIFIED: they stay viewable, but never qualify for cache reuse,
resume, rebuilding or a runnable reproduction.

AUD136-01 (schema 4): the realized part of a view identity is computed from the ACTUAL objects of that dataset every
time (filter mask, holdout mask, derived values, levels; a few ms on 100k rows plus about 1-2 ms per categorical
variable for its levels). There is no memo keyed by the nominal
specification: two datasets with the same content and specifications but different realized masks (a different numpy
permutation, a stale or injected mask) get different identities. Schema-3 identities (v1.3.6) were computed through such
a memo, so they cannot be proven to describe the realized view: schema-3 records are treated like every older record
(viewable, not reused, resumed, rebuilt or reproduced).

The raw frame of a Dataset is immutable, and this is ENFORCED, not assumed (AUD136-01): `freeze` installs a private
deep copy of the frame and makes every numpy buffer of the copy read-only when it is installed in a Dataset (an in-place
write raises - unless pandas copy-on-write first copies the block because a column view is alive; then the storage
object changes). The copy matters (AUD140A1-01): with pandas 2.x and copy-on-write off, the imported frame already held
writeable aliases of its buffers (Series in its item cache, a writeable base array under a block view), and setting
the flag on the block view left those aliases writeable. Views made from the frozen copy are read-only. The value digest
cache is guarded by the identity of every storage object of the frame (blocks and the inner arrays of extension arrays,
e.g. Arrow text, and the index / column label arrays) plus the read-only flags of each numpy buffer AND of every
array it is a view of; a storage kind whose buffers are not known (e.g. sparse) is never cached. Any edit that pandas
performs by replacing storage changes the guard, and the digest is recomputed; a frame with a writeable buffer is
never cached. So the digest is computed once per imported revision, not per candidate or refresh, and never describes
values that are no longer there.
pandas 2.x only: some pandas I/O and joins (`to_csv`, `merge`, `concat(axis=1)`, `memory_usage(deep=True)`) need a
writeable object buffer and raise on a frozen python-string column; use `analysis_frame()` or a copy for those (all
production code does).
"""
from __future__ import annotations

import hashlib
import json
import math
import weakref
from typing import Any

import numpy as np
import pandas as pd

IDENTITY_SCHEMA = 4
_TAG = "statexplore-identity-4"


def legacy_identity(schema: int, what: str = "this search") -> str:
    """Why a record of an older identity schema is unverified ('' for the current schema)."""
    schema = int(schema or 2)
    if schema >= IDENTITY_SCHEMA:
        return ""
    if schema == 3:
        return (f"{what} was recorded with data identity schema 3 (StatExplore 1.3.6), whose realized-view part (filter "
                "and holdout masks, derived values) was taken from a cache keyed by the nominal specification "
                "(AUD136-01), so it cannot prove which realized rows were analysed; its results stay viewable as "
                "history, but they are not reused, resumed or reproduced as verified")
    return (f"{what} was recorded with data identity schema {schema} (StatExplore 1.3.5 or earlier: source file hash + "
            "metadata), which cannot prove which imported values it analysed (for example which worksheet of a "
            "workbook); its results stay viewable as history, but they are not reused, resumed or reproduced as "
            "verified")


class IdentityError(ValueError):
    """The content cannot be given a verified identity (unsupported storage): callers refuse rather than guess."""


# ---- canonical JSON (strict: no default=str) -------------------------------------------------------------------------

def _plain(x: Any) -> Any:
    if x is None or isinstance(x, (bool, str)):
        return x
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        f = float(x)
        if math.isnan(f):
            return {"$float": "nan"}
        if math.isinf(f):
            return {"$float": "inf" if f > 0 else "-inf"}
        return {"$float": f.hex()} if not f.is_integer() or abs(f) >= 2 ** 53 else f
    if isinstance(x, dict):
        return {"$map": sorted([[canonical(k), _plain(v)] for k, v in x.items()])}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if hasattr(x, "value") and type(x).__module__.startswith("statexplore"):   # enums
        return _plain(x.value)
    raise IdentityError(f"value of type {type(x).__name__} has no canonical identity encoding")


def canonical(x: Any) -> str:
    """Deterministic JSON text of `x` (typed floats, sorted maps; raises on unsupported types)."""
    return json.dumps(_plain(x), ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(x: Any) -> str:
    return hashlib.sha256(canonical(x).encode("utf-8")).hexdigest()


# ---- value digest of a raw frame --------------------------------------------------------------------------------------

def _kind(col: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(col):
        return "bool"
    if pd.api.types.is_datetime64_any_dtype(col):
        return "datetime"
    if pd.api.types.is_numeric_dtype(col):
        return "number"
    if pd.api.types.is_string_dtype(col) or col.dtype == object:
        return "text"
    raise IdentityError(f"column storage {col.dtype} has no verified identity encoding")


def _column_bytes(col: pd.Series, h: "hashlib._Hash") -> str:
    kind = _kind(col)
    n = len(col)
    if kind in ("number", "bool"):
        arr = col.to_numpy(dtype="float64", na_value=np.nan).copy()
        null = np.isnan(arr)
        arr[null] = 0.0
        h.update(np.packbits(null).tobytes())
        h.update(arr.astype("<f8").tobytes())
        return kind
    if kind == "datetime":
        s = col
        if getattr(s.dt, "tz", None) is not None:
            raise IdentityError("time-zone aware datetimes need a separately versioned encoding")
        null = s.isna().to_numpy()
        try:
            vals = s.dt.as_unit("ns").to_numpy(dtype="datetime64[ns]").astype("<i8").copy()
        except (OverflowError, ValueError, pd.errors.OutOfBoundsDatetime):
            text = [("" if m else pd.Timestamp(v).isoformat()) for v, m in zip(s, null)]
            h.update(b"iso")
            h.update(np.packbits(null).tobytes())
            enc = [t.encode("utf-8") for t in text]
            h.update(np.array([len(e) for e in enc], dtype="<u4").tobytes())
            h.update(b"".join(enc))
            return kind
        vals[null] = 0
        h.update(np.packbits(null).tobytes())
        h.update(vals.tobytes())
        return kind
    # text (pandas string dtypes or an object column of str): exact UTF-8, missing separate from ""
    vals = col.to_numpy(dtype=object)
    null = np.fromiter((v is None or v is pd.NA or (isinstance(v, float) and math.isnan(v)) for v in vals),
                       dtype=bool, count=n)
    enc = []
    for v, m in zip(vals, null):
        if m:
            enc.append(b"")
        elif isinstance(v, str):
            enc.append(v.encode("utf-8"))
        else:
            raise IdentityError(f"text column holds a {type(v).__name__} value")
    h.update(np.packbits(null).tobytes())
    h.update(np.array([len(e) for e in enc], dtype="<u4").tobytes())
    h.update(b"".join(enc))
    return kind


class _Unrecognised:
    """Placeholder in a storage list for an extension array whose value buffers are not known (e.g. SparseArray,
    IntervalArray): such a frame cannot be proven frozen, so its digest is never cached (fail closed, review F2)."""

    __slots__ = ()


_UNRECOGNISED = _Unrecognised()
_EA_BUFFERS = ("_ndarray", "_data", "_mask", "_pa_array")


def _axis_storage(ax: pd.Index) -> list[Any]:
    """An axis and, unless it is a RangeIndex (no buffer; reading `_data` would materialize one), its value array."""
    out: list[Any] = [ax]
    if not isinstance(ax, pd.RangeIndex):
        data = getattr(ax, "_data", None)
        if data is not None:
            out.append(data)
            out.extend(getattr(data, a) for a in _EA_BUFFERS if getattr(data, a, None) is not None)
    return out


def _storage(raw: pd.DataFrame) -> list[Any]:
    """Every object that holds values of `raw`: the index and column labels (and their arrays), each block's values
    and the inner arrays of extension arrays (numpy data / mask, Arrow chunked array). Compared by identity (`is`),
    never by address alone. An extension array with none of the known buffers adds `_UNRECOGNISED`."""
    out: list[Any] = _axis_storage(raw.index) + _axis_storage(raw.columns)
    for blk in raw._mgr.blocks:
        v = blk.values
        out.append(v)
        if isinstance(v, np.ndarray):
            continue
        inner = [getattr(v, a) for a in _EA_BUFFERS if getattr(v, a, None) is not None]
        out.extend(inner if inner else [_UNRECOGNISED])
    return out


def _numpy_buffers(objs: list[Any]) -> list[np.ndarray]:
    return [o for o in objs if isinstance(o, np.ndarray)]


def freeze(raw: pd.DataFrame) -> pd.DataFrame:
    """A frozen private copy of `raw` (AUD136-01, AUD140A1-01): its numpy buffers - values, index and column labels -
    are owned by the copy and read-only, so an in-place edit raises instead of silently changing the values behind a
    cached identity, and no writeable alias made before freezing (a cached column Series, a base array, the index of
    the frame handed in) shares them. Arrow storage is immutable already (an edit replaces the array object)."""
    out = raw.copy(deep=True)
    out.index = out.index.copy(deep=True)       # DataFrame.copy(deep=True) shares the axes' arrays (views)
    out.columns = out.columns.copy(deep=True)
    for a in _numpy_buffers(_storage(out)):
        a.flags.writeable = False
    return out


def _guard(raw: pd.DataFrame) -> tuple:
    return (raw.shape, tuple(map(str, raw.columns)), tuple(str(d) for d in raw.dtypes))


def _read_only(a: Any) -> bool:
    """`a` and every numpy array it is a view of are read-only (a writeable base can change a read-only view)."""
    while isinstance(a, np.ndarray):
        if a.flags.writeable:
            return False
        a = a.base
    return True


def _frozen(objs: list[Any]) -> bool:
    return not any(o is _UNRECOGNISED for o in objs) and all(_read_only(a) for a in _numpy_buffers(objs))


_VALUES: dict[int, tuple[weakref.ref, tuple, list[Any], str]] = {}


def values_digest(raw: pd.DataFrame) -> str:
    """SHA-256 of the canonical typed values of `raw`. Cached per live frame object only while every storage object of
    the frame is the same object and read-only (see the module docstring); recomputed otherwise."""
    key = id(raw)
    hit = _VALUES.get(key)
    g = _guard(raw)
    objs = _storage(raw)
    if hit is not None and hit[0]() is raw and hit[1] == g and len(hit[2]) == len(objs) \
            and all(a is b for a, b in zip(hit[2], objs)) and _frozen(objs):
        return hit[3]
    if raw.columns.has_duplicates:
        raise IdentityError("duplicate column names")
    if not raw.index.is_unique:
        raise IdentityError("duplicate row index")
    h = hashlib.sha256()
    idx = raw.index
    if isinstance(idx, pd.RangeIndex):
        ix = ["range", int(idx.start), int(idx.stop), int(idx.step)]
    elif pd.api.types.is_integer_dtype(idx):
        ix = ["int", hashlib.sha256(idx.to_numpy().astype("<i8").tobytes()).hexdigest()]
    else:
        raise IdentityError("row index of this type has no verified identity encoding")
    kinds = []
    for name in raw.columns:
        sub = hashlib.sha256()
        kinds.append([str(name), _column_bytes(raw[name], sub), sub.hexdigest()])
    h.update(canonical([_TAG, "values", len(raw), ix, kinds]).encode("utf-8"))
    out = h.hexdigest()
    if not _frozen(objs):      # a writeable buffer can change in place: never cached
        _VALUES.pop(key, None)
        return out
    try:
        ref = weakref.ref(raw, lambda _r, k=key: _VALUES.pop(k, None))
    except TypeError:          # not weak-referenceable: never cached
        return out
    _VALUES[key] = (ref, g, objs, out)
    return out


# ---- dataset identities ----------------------------------------------------------------------------------------------

_VOLATILE_SOURCE = ("path", "imported_at")


def source_context(ds: Any) -> dict[str, Any]:
    """The parse context that, with the values, defines the imported content (never the file path or time). The record of
    written decimals (core.cell_decimals) is a note about the file: datasets of earlier versions keep their identity."""
    s = ds.source.to_dict()
    return {k: _without_decimals(v) if k == "options" else v for k, v in s.items() if k not in _VOLATILE_SOURCE}


def _without_decimals(options: Any) -> Any:
    """Also inside `original_options`, which a reshaped dataset keeps of its source."""
    if not isinstance(options, dict):
        return options
    return {k: _without_decimals(v) if k == "original_options" else v for k, v in options.items() if k != "cell_decimals"}


def content_id(ds: Any) -> str:
    """Identity of the imported content (values + parse context), schema IDENTITY_SCHEMA."""
    return digest([_TAG, "content", values_digest(ds.raw), source_context(ds)])


def _holdout_spec(ds: Any) -> dict[str, Any] | None:
    return {k: v for k, v in (ds.holdout.to_dict() if ds.holdout else {}).items() if k != "evaluations"} or None


def view_metadata(ds: Any) -> list[Any]:
    """Everything of a view that is not a value: variable metadata (incl. treatments), derived / filter / holdout specs."""
    return [[v.to_dict() for v in ds.variables.values()], [d.to_dict() for d in ds.derived.values()],
            [f.to_dict() for f in ds.filters], _holdout_spec(ds)]


# The v1.3.6 cross-dataset memo of realized digests is gone (AUD136-01). This empty, never-read name is kept only so the
# independent auditor's v1.3.6 probe (which clears it) runs unchanged against this build.
_REALIZED: dict[Any, str] = {}


def _mask_bytes(mask: Any) -> bytes:
    return np.packbits(np.asarray(mask, dtype=bool)).tobytes()


def _level(x: Any) -> Any:
    if x is None or isinstance(x, (bool, str, int, float, np.generic)):
        return _plain(x)
    return ["$level", type(x).__name__, str(x)]


def realized_parts(ds: Any) -> dict[str, str]:
    """AUD136-01: digests of what the specifications ACTUALLY produced on this dataset object, computed from its own
    objects every time (no memo across datasets): the filter mask, the holdout assignment, every derived variable's
    values (typed, nulls separate) and the effective coding (ordered category levels of every categorical variable).
    The ordered row ids are part of the content identity (index digest)."""
    out: dict[str, str] = {}
    n = len(ds.raw)
    keep = ds.row_mask("all").to_numpy(dtype=bool)
    if len(keep) != n:
        raise IdentityError("the filter mask does not match the rows")
    out["filter"] = hashlib.sha256(b"F" + _mask_bytes(keep)).hexdigest()
    hm = getattr(ds, "_holdout_mask", None)
    if hm is not None:
        hv = hm.to_numpy(dtype=bool)
        if len(hv) != n or not hm.index.equals(ds.raw.index):
            raise IdentityError("the holdout assignment does not match the rows")
        out["holdout"] = hashlib.sha256(b"H" + _mask_bytes(hv)).hexdigest()
    else:
        out["holdout"] = "none"
    der = hashlib.sha256()
    for name in ds.derived:
        col = ds.column(name)
        if len(col) != n or not col.index.equals(ds.raw.index):
            raise IdentityError(f"derived variable {name!r} does not match the rows")
        sub = hashlib.sha256()
        kind = _column_bytes(col, sub)
        der.update(canonical([name, kind, sub.hexdigest()]).encode("utf-8"))
    out["derived"] = der.hexdigest()
    coding = []
    for v in ds.variables.values():
        if getattr(v, "is_categorical", False):
            coding.append([v.name, [_level(x) for x in ds.levels(v.name)]])
    out["coding"] = digest(coding)
    return out


def view_id(ds: Any) -> str:
    """Identity of the analysed data view (content + metadata + realized masks, derived values and coding)."""
    cid = content_id(ds)
    meta_text = canonical(view_metadata(ds))
    return digest([_TAG, "view", cid, meta_text, realized_parts(ds)])


def file_sha256(path: Any) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
