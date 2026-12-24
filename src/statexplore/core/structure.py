"""Assisted data-structure detection (§15.1) and wide-to-long restructuring.

Suggestions only: the user confirms them by setting variable roles.
"""
from __future__ import annotations

import datetime as _dt
import math
import numbers
import re
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .dataset import Dataset, SourceInfo
from .variables import Measure, Role, Storage, VariableMeta, make_alias

ID_HINT = re.compile(r"(^|_)(id|pid|subj|subject|participant|person|respondent|case)(_|$)|hhidpn|^id", re.I)
TIME_HINT = re.compile(r"wave|time|visit|occasion|session|week|month|day|year|period|phase|^t$", re.I)


@dataclass
class Suggestion:
    variable: str
    role: str          # "id" | "time" | "cluster"
    score: float
    reason: str


def suggest_structure(ds: Dataset, max_rows: int = 200_000) -> list[Suggestion]:
    frame = ds.analysis_frame(ds.names(), filtered=False)
    if len(frame) > max_rows:
        frame = frame.sample(max_rows, random_state=0)
    n = len(frame)
    out: list[Suggestion] = []
    ids: list[tuple[str, int]] = []
    for name in frame.columns:
        v = ds.var(name)
        col = frame[name].dropna()
        if col.empty or v.storage is Storage.DATETIME:
            continue
        k = col.nunique()
        if 2 <= k <= n / 1.5:
            counts = col.value_counts()
            share_repeated = (counts >= 2).mean()
            integer_like = v.storage is Storage.STRING or np.all(np.mod(col.to_numpy(float), 1) == 0)
            if integer_like and share_repeated > 0.8 and k >= 10:
                score = share_repeated + (0.5 if ID_HINT.search(name) else 0) - (0.3 if v.is_categorical and k < 50 else 0)
                ids.append((name, k))
                out.append(Suggestion(name, "id", score, f"{k:,} distinct values, {share_repeated:.0%} repeat "
                                      f"(median {int(counts.median())} rows each)"))
    best_ids = sorted((s for s in out if s.role == "id"), key=lambda s: -s.score)
    if best_ids:
        id_name = best_ids[0].variable
        id_col = frame[id_name]
        for name in frame.columns:
            if name == id_name:
                continue
            v = ds.var(name)
            col = frame[name]
            k = col.nunique()
            if v.storage is Storage.NUMERIC and 2 <= k <= 60 and not v.label.lower().startswith("dummy"):
                pairs = frame[[id_name, name]].dropna()
                unique_pairs = 1 - pairs.duplicated().mean() if len(pairs) else 0
                varies = pairs.groupby(id_name)[name].nunique().mean() if len(pairs) else 0
                if unique_pairs > 0.95 and varies > 1.5:
                    score = unique_pairs + (0.5 if TIME_HINT.search(name) else 0)
                    out.append(Suggestion(name, "time", score, f"{k} distinct values; varies within participant "
                                          f"(mean {varies:.1f} per participant); participant × value pairs are unique"))
            # cluster: each participant belongs to exactly one value, and there are fewer clusters than participants
            if (v.is_categorical or v.storage is Storage.STRING or ID_HINT.search(name)) and 2 <= k < id_col.nunique():
                per_id = frame[[id_name, name]].dropna().groupby(id_name)[name].nunique()
                if len(per_id) and (per_id <= 1).all() and k >= 5:
                    out.append(Suggestion(name, "cluster", 0.5 + (k / id_col.nunique()),
                                          f"{k:,} groups; each participant belongs to one (participants nested within it)"))
    order = {"id": 0, "time": 1, "cluster": 2}
    return sorted(out, key=lambda s: (order[s.role], -s.score))


# ---- wide -> long -----------------------------------------------------------------

@dataclass
class ReshapeSpec:
    id_var: str | None                           # existing participant ID, or None to number rows
    measures: dict[str, list[str]]               # new variable -> wide columns in time order
    time_values: list[Any]                       # one value per occasion
    time_name: str = "time"
    keep: list[str] | None = None                # time-constant variables to carry (default: all others)
    # v1.6.0 D03: structurally absent cells [id, time value] (no long row is created for them; a missing value keeps
    # its row) and the explicit time coding, both recorded in the provenance
    absent: list[list[Any]] | None = None
    time_coding: dict[str, Any] | None = None


def wide_to_long(ds: Dataset, spec: ReshapeSpec) -> Dataset:
    """Return a NEW dataset in long format; the source dataset is untouched."""
    if not spec.time_values:     # v1.6.0 D03: the schedule is declared, never taken from the column / row order
        _refuse("d03.time.row_order_inferred")
    # v1.6.3 TIME-D2: numpy numbers are numbers (they were stored as text labels "0", "7")
    time_values = [v.item() if isinstance(v, (np.integer, np.floating)) else v for v in spec.time_values]
    k = len(time_values)
    if k < 2:
        raise ValueError("At least two occasions are needed.")
    # v1.6.1 AUD160-003: a declared numeric time must be finite (NaN / +/-inf would become a missing or unbounded time)
    # (review G5-01: also a missing declared time -- None / pd.NA / NaT -- and a non-finite Decimal)
    if any(_is_missing(tv) or (isinstance(tv, numbers.Number) and not isinstance(tv, bool)
                               and not _finite_number(tv)) for tv in time_values):
        _refuse("d03.reshape.invalid_spec", "declared time values must be finite numbers or labels, never missing")
    # v1.6.2: a declared time coding is binding -- the declared time values are validated under it before any dataset
    # is returned (invalid numeric values: d03.reshape.invalid_spec; irregular values under an occasion index:
    # d03.time.equidistant_substitution). The values are stored as declared; without a coding they stay plain labels.
    if spec.time_coding is not None:
        tc = spec.time_coding
        if isinstance(tc, dict):
            try:
                tc = TimeCoding(**tc)
            except TypeError as e:
                _refuse("d03.reshape.invalid_spec", f"time coding {spec.time_coding!r} ({e})")
        if not isinstance(tc, TimeCoding):
            _refuse("d03.reshape.invalid_spec", f"time coding {spec.time_coding!r} (declare a TimeCoding)")
        declared = tc.encode(pd.Series(list(time_values), dtype=object, name=spec.time_name))
        same = declared[declared.duplicated(keep=False)]
        if len(same):       # v1.6.3 REV1-P3-2: two occasions at one time would make every person a duplicate cell
            _refuse("d03.reshape.invalid_spec", f"the declared time values {[time_values[i] for i in same.index][:4]} "
                                                "are the same time under the declared time coding; declare each "
                                                "occasion once")
    else:
        keys = [_lv(v) for v in time_values]
        # v1.6.3 REV1-P3-2 / final audit: compare the values as they will be STORED too -- e.g. [1, 1.0], [1, "1", 2]
        # (stored as text '1', '1') or [True, 1, 2] (stored as 1.0, 1.0)
        numeric = all(isinstance(t, (int, float)) for t in time_values)
        stored_as = pd.Series(list(time_values), dtype=object).astype(float if numeric else "string")
        if len(set(keys)) != len(keys) or stored_as.duplicated().any():
            _refuse("d03.reshape.invalid_spec", "two declared time values are the same value; declare each occasion "
                                                "once")
    for new, cols in spec.measures.items():
        if len(cols) != k:
            raise ValueError(f"{new}: {len(cols)} columns for {k} occasions.")
        for c in cols:
            ds.var(c)
    used = {c for cols in spec.measures.values() for c in cols}
    keep = spec.keep if spec.keep is not None else [n for n in ds.variables if n not in used and n != spec.id_var]
    raw = ds.analysis_frame(list(ds.variables), filtered=False)
    id_name = spec.id_var or "row_id"
    ids = raw[spec.id_var] if spec.id_var else pd.Series(np.arange(1, len(raw) + 1), index=raw.index, dtype=float)
    taken = set(raw.columns) | {id_name, spec.time_name} | set(spec.measures) | set(keep)
    order_col, declared_col = "_order", "_declared"     # v1.6.3 final audit: helper names never shadow a variable
    while order_col in taken or declared_col in taken:
        order_col, declared_col = "_" + order_col, "_" + declared_col
    blocks = []
    for j, tv in enumerate(time_values):
        b = pd.DataFrame({id_name: ids.to_numpy()})
        b[spec.time_name] = tv
        for new, cols in spec.measures.items():
            b[new] = raw[cols[j]].to_numpy()
        for kname in keep:
            b[kname] = raw[kname].to_numpy()
        b[order_col] = np.arange(len(raw))
        b[declared_col] = j                 # v1.6.3: which declared time value the row carries (read-back check)
        blocks.append(b)
    try:
        long = pd.concat(blocks, ignore_index=True).sort_values([order_col, spec.time_name], kind="stable")
    except TypeError:      # v1.6.3 AUD162-002: e.g. a date and a number -- a typed refusal, never a raw TypeError
        _refuse("d03.reshape.invalid_spec", "the declared time values mix types that cannot be ordered (e.g. a date "
                                            "and a number); declare them all as numbers or all as text labels")
    if spec.absent:
        drop = {(_lv(a[0]), _lv(a[1])) for a in spec.absent}
        gone = long.apply(lambda r: (_lv(r[id_name]), _lv(r[spec.time_name])) in drop, axis=1)
        if int(gone.sum()) != len(drop):
            _refuse("d03.reshape.invalid_spec", "a declared absent cell does not match one (id, time) cell")
        if long.loc[gone, list(spec.measures)].notna().any(axis=None):
            _refuse("d03.reshape.invalid_spec", "a cell declared structurally absent holds a value")
        long = long[~gone]
    declared_pos = long[declared_col].to_numpy()
    long = long.drop(columns=[order_col, declared_col]).reset_index(drop=True)
    variables: list[VariableMeta] = []
    for i, name in enumerate(long.columns):
        src = ds.variables.get(name) or (ds.var(spec.measures[name][0]) if name in spec.measures else None)
        if name == spec.time_name:
            storage = Storage.NUMERIC if all(isinstance(t, (int, float)) for t in time_values) else Storage.STRING
            long[name] = long[name].astype(float) if storage is Storage.NUMERIC else long[name].astype("string")
            meta = VariableMeta(name=name, alias=make_alias(i), storage=storage,
                                measure=Measure.ORDINAL if storage is Storage.NUMERIC else Measure.NOMINAL,
                                label="Occasion (created by wide-to-long restructuring)", role=Role.TIME)
        elif src is not None:
            meta = VariableMeta(name=name, alias=make_alias(i), storage=src.storage, measure=src.measure,
                                label=src.label, value_labels=dict(src.value_labels),
                                role=Role.ID if name == id_name else Role.NONE)
        else:
            meta = VariableMeta(name=name, alias=make_alias(i), storage=Storage.NUMERIC, measure=Measure.NOMINAL,
                                label="Row number of the wide dataset", role=Role.ID)
        variables.append(meta)
    if spec.time_coding is not None:
        # v1.6.3 AUD162-002: the STORED time column must read back under the declared coding exactly as the declared
        # values did (same types, same encoded times), or no dataset is returned -- replay of the result never refuses
        try:
            got = tc.encode(long[spec.time_name])
        except Exception as e:  # noqa: BLE001 - any failure to read the stored column back is a refusal
            _refuse("d03.reshape.invalid_spec", f"the stored time column does not read back under the declared time "
                                                f"coding ({e})")
        exp = declared.to_numpy(float)[declared_pos]
        if not np.array_equal(got.to_numpy(float), exp):
            _refuse("d03.reshape.invalid_spec", "the stored time column would not reproduce the declared times under "
                                                "the declared time coding; declare the time values in their final form")
    recorded = _recorded(time_values)
    stored = long[spec.time_name].tolist()
    for j in range(k):          # REV1-P4: the provenance spells each declared time as the stored column does
        rows = np.flatnonzero(declared_pos == j)
        if len(rows) and isinstance(stored[rows[0]], str) and not isinstance(time_values[j], str):
            recorded[j] = stored[rows[0]]
    by_key = {_lv(time_values[j]): recorded[j] for j in range(k)}
    absent_rec = [[_recorded([a[0]])[0], by_key.get(_lv(a[1]), _recorded([a[1]])[0])] + list(a[2:])
                  for a in spec.absent or []]
    source = SourceInfo(
        path=ds.source.path, format=f"{ds.source.format}+reshaped",
        options={"reshape": {"id_var": spec.id_var, "measures": spec.measures, "time_values": recorded,
                             "time_name": spec.time_name, "keep": keep}, "original_options": ds.source.options},
        sha256=ds.source.sha256, size_bytes=ds.source.size_bytes,
        imported_at=_dt.datetime.now().isoformat(timespec="seconds"),
    )
    new = Dataset(long, variables, source)
    new.provenance = list(getattr(ds, "provenance", [])) + [{
        "schema": RESHAPE_SCHEMA, "op": "wide_to_long", "id_var": spec.id_var, "measures": spec.measures,
        "time_values": recorded, "time_name": spec.time_name, "keep": keep,
        "absent": absent_rec, "time_coding": spec.time_coding,
        "n_source_rows": int(len(raw)), "created": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")}]
    return new


def _recorded(values: list[Any]) -> list[Any]:
    """v1.6.3 TIME-D2: the declared values as the provenance records them (JSON, saved with the project): date / time
    objects as ISO text (the form the Date / time coding reads back identically), numpy numbers as Python numbers."""
    out = []
    for v in values:
        if isinstance(v, (np.integer, np.floating)):
            v = v.item()
        elif isinstance(v, (_dt.date, np.datetime64)) and not _is_missing(v):
            v = v.isoformat() if type(v) is _dt.date else pd.Timestamp(v).isoformat()
        out.append(v)
    return out


# ---- v1.6.0 D03: explicit time coding, long -> wide, reversible reshape with provenance -------------------------------

RESHAPE_SCHEMA = "sx-reshape/1"
TIME_KINDS = ("numeric", "datetime", "ordered_visit", "occasion_index")
TIME_UNITS = {"seconds": 1.0, "minutes": 60.0, "hours": 3600.0, "days": 86400.0, "weeks": 604800.0}
AGGREGATES = ("mean", "first", "last")


def _refuse(rid: str, detail: str = "") -> None:
    from .derive import DeriveRefused

    raise DeriveRefused(rid, detail)


def _lv(v: Any) -> tuple[str, Any]:
    """Comparison key of a visit level: numbers by value (1 == 1.0), text by its exact string."""
    if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
        return ("n", float(v))
    return ("s", str(v))


def _temporal_type(col: pd.Series) -> str | None:
    """v1.6.2 AUD161-001: "date" for calendar dates / times (any resolution, time-zone aware or not, periods), "duration"
    for elapsed times, None otherwise. Judged on the dtype, or for an object column on its non-missing values."""
    dt = col.dtype
    if isinstance(dt, pd.PeriodDtype) or pd.api.types.is_datetime64_any_dtype(dt):
        return "date"
    if pd.api.types.is_timedelta64_dtype(dt):
        return "duration"
    if pd.api.types.is_object_dtype(dt):
        inferred = pd.api.types.infer_dtype(col, skipna=True)
        if inferred in ("datetime64", "datetime", "date", "period", "time"):
            return "date"
        if inferred in ("timedelta64", "timedelta"):
            return "duration"
    return None


def _refuse_temporal(col: pd.Series, coding: str) -> None:
    """v1.6.2 AUD161-001: numeric / occasion-index coding of a date or duration would read the storage ticks (and the
    missing-date sentinel, -2**63) as times; refuse before any numeric conversion. No origin is ever inferred."""
    kind = _temporal_type(col)
    if kind is None:
        return
    name = f"{col.name}: " if col.name is not None else ""
    if kind == "date":
        _refuse("d03.reshape.invalid_spec",
                f"{name}the time values are calendar dates / times ({col.dtype}); {coding} coding would use their "
                "internal storage ticks as times. Choose the Date / time coding with explicit units (e.g. days) and "
                "an origin date (e.g. 2020-01-01)")
    _refuse("d03.reshape.invalid_spec",
            f"{name}the time values are durations ({col.dtype}); {coding} coding would use their internal storage "
            "ticks as times. Convert the durations to a number in declared units first (e.g. a computed variable "
            "in days) and code that variable")


def _finite_times(col: pd.Series, non_numeric: str) -> pd.Series:
    """v1.6.1 AUD160-003: numeric time values of `col`; missing stays missing, while a non-missing value that is not a
    number or is +/-infinity is refused (it would otherwise become a missing time or a rank / gap of its own).
    v1.6.2 AUD161-001: dates and durations are refused before conversion, and the converted values must keep the
    original missing mask exactly (no missingness introduced or lost)."""
    _refuse_temporal(col, "occasion-index" if "occasion" in non_numeric else "numeric")
    name = f"{col.name}: " if col.name is not None else ""
    try:
        x = pd.to_numeric(col, errors="coerce").astype(float)
    except OverflowError:        # review G5-05: an integer beyond the float range is a typed refusal, not a crash
        _refuse("d03.reshape.invalid_spec", f"{name}a time value is outside the floating-point range; a time must "
                                            "be a finite number or missing")
    nonnum = x.isna() & col.notna()
    if nonnum.any():
        _refuse("d03.reshape.invalid_spec", f"{name}{non_numeric} ({int(nonnum.sum())} value(s), e.g. "
                                            f"{col[nonnum].iloc[0]!r})")
    inf = np.isinf(x.to_numpy(float))
    if inf.any():
        _refuse("d03.reshape.invalid_spec", f"{name}{int(inf.sum())} non-finite time value(s) (+/-infinity, e.g. "
                                            f"{col[inf].iloc[0]!r}); a time must be a finite number or missing")
    if (x.notna() & col.isna()).any():       # v1.6.2: a missing input never becomes a number
        _refuse("d03.reshape.invalid_spec", f"{name}a missing time value was converted to a number")
    return x


def equally_spaced(gaps: Any) -> bool:
    """v1.6.2 G5-04: the shared spacing tolerance of the occasion index and the inspector -- gaps that differ only by
    floating-point representation error (e.g. 0.1 vs 0.09999999999999998) are equal."""
    g = np.asarray(gaps, dtype=float)
    return not len(g) or bool(np.allclose(g, g[0], rtol=0, atol=1e-12 * max(1.0, abs(g[0]))))


# v1.6.3 AUD162-001: the only date / time text the Date / time coding reads -- a fixed, fully specified ISO 8601 date
# (YYYY-MM-DD), optionally with a time of day (HH:MM, HH:MM:SS or fractional seconds) and, with a time, an explicit UTC
# offset (Z or +HH:MM). Relative words ("now", "today"), time-only text, partial dates ("2020-01"), locale forms
# ("01/02/2020") and anything else pandas would guess at are refused before parsing, so no value depends on the clock,
# the locale or a silently inherited date.
_FIXED_DATETIME = re.compile(      # REV1-P4: ASCII digits only
    r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,9})?)?(?P<offset>Z|[+-]\d{2}:?\d{2})?)?", re.ASCII)
_FIXED_HINT = ("write each date as a fixed, complete ISO date such as 2020-01-31, optionally with a time "
               "(2020-01-31 14:30 or 2020-01-31T14:30:00+01:00)")
_OFFSET_HINT = ("a UTC offset is Z or a sign with hours 00-23 and minutes 00-59, as +HH:MM or +HHMM (e.g. +02:00, "
                "-0530)")


def _offset_problem(m: re.Match) -> str | None:
    """v1.6.4 AUD163-001: the signed UTC offset fields of fixed ISO text are validated BEFORE parsing -- pandas
    normalised an invalid minute field into the hour (+01:60 -> +02:00, +00:99 -> +01:39, -0060 -> -01:00), so an
    invalid offset became a valid, shifted time. Hours 00-23 (the range a UTC offset can represent) and minutes 00-59,
    both signs, compact (+HHMM) and colon (+HH:MM) forms; Z is UTC."""
    off = m.group("offset")
    if not off or off == "Z":
        return None
    hours, minutes = int(off[1:3]), int(off[-2:])
    if hours > 23 or minutes > 59:
        return (f"text with an invalid UTC offset {off!r} ({m.string!r}; "
                + ("minutes must be 00-59" if minutes > 59 else "hours must be 00-23")
                + f"); {_OFFSET_HINT}")
    return None


def _fixed_timestamp(v: Any) -> pd.Timestamp | str:
    """v1.6.3 AUD162-001 / AUD162-002: the Timestamp of one non-missing value under the Date / time coding, or the
    reason it is refused. Accepted: date / datetime objects (Excel, SAV, pandas) and fixed ISO text (above). Refused:
    numbers and booleans (never read as nanoseconds), durations, time-of-day objects (they would inherit today's date),
    relative or partial text and other types."""
    if isinstance(v, (bool, np.bool_)):
        return f"a true / false value ({v!r}), not a date"
    if isinstance(v, numbers.Number) and not isinstance(v, np.datetime64):
        return f"a number ({v!r}), not a date; use numeric coding with its units"
    if isinstance(v, (_dt.timedelta, np.timedelta64)):
        return f"a duration ({v!r}), not a date; convert it to a number in declared units and use numeric coding"
    if isinstance(v, _dt.time):
        return f"a time of day without a date ({v!r}); it would take today's date"
    if isinstance(v, pd.Period):
        return pd.Timestamp(v.start_time)
    if _aware_datetime(v):
        # v1.6.4 AUD163-002: the instant is Python's own (utcoffset honours fold). Review R164-02 / R164-03: no
        # round trip back into the zone -- a spring-gap wall time keeps the v1.6.3 instant (the proposal to refuse it is
        # owner question OWN-164-02) and a tzinfo whose dst() is None encodes as in v1.6.3. An instant Python cannot
        # express in UTC (year 1 / 9999 at the range end) keeps the v1.6.3 pandas reading (pd.Timestamp honours fold).
        try:
            return pd.Timestamp(v.astimezone(_dt.timezone.utc))
        except (OverflowError, ValueError):
            pass
        try:
            return pd.Timestamp(v)
        except (OverflowError, ValueError):
            return f"a date outside the representable range ({v!r})"
    if isinstance(v, (_dt.date, np.datetime64)):       # datetime / Timestamp are dates too
        t = pd.Timestamp(v)
        return f"a missing date ({v!r})" if pd.isna(t) else t
    if isinstance(v, str):
        s = v.strip()
        m = _FIXED_DATETIME.fullmatch(s)
        if not m:
            return f"text that is not a fixed, complete date ({v!r}); {_FIXED_HINT}"
        bad_offset = _offset_problem(m)
        if bad_offset:
            return bad_offset
        try:
            return pd.Timestamp(s)
        except (ValueError, TypeError, OverflowError):
            return f"text that is not a valid calendar date ({v!r})"
    return f"a value of type {type(v).__name__} ({v!r}), not a date"


def _aware_datetime(v: Any) -> bool:
    """A plain Python datetime (not a pandas Timestamp, not NaT -- review R164-08) that carries a time zone / UTC
    offset."""
    return (isinstance(v, _dt.datetime) and not isinstance(v, pd.Timestamp) and v is not pd.NaT
            and v.utcoffset() is not None)


def _instant_key(v: Any) -> tuple:
    """v1.6.4 AUD163-002: the cache key of one time value under the Date / time coding. Python equality treats the two
    repeated wall times of a fall-back night as equal when they share one tzinfo (fold is ignored), so (type, value)
    merged 01:30 EDT (fold 0) and 01:30 EST (fold 1) into whichever came first. A plain aware datetime is keyed by its
    wall time (microseconds kept), its UTC offset (which honours fold) and its tzinfo object (the key lives only for one
    encoding, so the id is stable), so distinct instants never share an entry; one instant written in two zones gets
    two entries with the same seconds. Text, date objects, naive datetimes and pandas Timestamps (compared as instants,
    nanoseconds included) keep the type-qualified value key; naive values are never given a zone."""
    if _aware_datetime(v):
        return (type(v), "aware", v.replace(tzinfo=None, fold=0), v.utcoffset(), id(v.tzinfo))
    return (type(v), v)


def _finite_number(v: Any) -> bool:
    try:
        return math.isfinite(float(v))
    except (OverflowError, TypeError, ValueError):
        return False


def _is_missing(v: Any) -> bool:
    try:
        return v is None or bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


@dataclass
class TimeCoding:
    """Explicit time coding (D03): numeric (with units), datetime (units + ISO origin), ordered visit (declared
    levels in order) or occasion index (allowed only for equally spaced times). Never inferred from row order."""
    kind: str
    units: str = ""
    origin: str | None = None
    levels: list[Any] | None = None
    continuous: bool = True

    def validate(self) -> None:
        if self.kind not in TIME_KINDS:
            _refuse("d03.reshape.invalid_spec", f"time coding {self.kind!r} (declare one of {TIME_KINDS})")
        if self.kind == "numeric" and not str(self.units).strip():
            _refuse("d03.reshape.invalid_spec", "numeric time needs its units (e.g. days, weeks, visits)")
        if self.kind == "datetime":
            if self.units not in TIME_UNITS:
                _refuse("d03.reshape.invalid_spec", f"datetime units must be one of {sorted(TIME_UNITS)} (months and "
                                                    "years have no fixed length)")
            # v1.6.3 AUD162-001: a fixed, fully specified origin ("now" / "today" / partial dates are refused before
            # any parsing, so the origin never depends on the clock)
            why = self._origin_timestamp()
            if isinstance(why, str) and why.startswith("text with an invalid UTC offset"):   # v1.6.4 AUD163-001
                _refuse("d03.reshape.invalid_spec", f"datetime origin {self.origin!r} is {why}")
            if isinstance(why, str):
                _refuse("d03.reshape.invalid_spec", f"datetime origin {self.origin!r} is not a fixed, complete ISO "
                                                    f"date / time; {_FIXED_HINT}")
        if self.kind == "ordered_visit":
            lv = list(self.levels or [])
            if len(lv) < 2 or len(set(map(_lv, lv))) != len(lv):
                _refuse("d03.reshape.invalid_spec", "an ordered visit coding lists every visit once, in order")

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "units": self.units, "origin": self.origin,
                "levels": None if self.levels is None else list(self.levels), "continuous": self.continuous}

    def encode(self, col: pd.Series) -> pd.Series:
        """Numeric time values of `col` under this coding (missing stays missing)."""
        self.validate()
        if self.kind == "numeric":
            return _finite_times(col, "numeric time coding of a non-numeric time variable")
        if self.kind == "datetime":
            return self._encode_datetime(col)
        if self.kind == "ordered_visit":
            pos = {_lv(v): i + 1 for i, v in enumerate(self.levels or [])}
            # v1.6.1 (review R1-F1): a plain list, so pandas "string" columns (text imports) and pd.NA work; a
            # missing visit stays missing
            keys = [None if _is_missing(v) else _lv(v) for v in col.tolist()]
            unknown = sorted({k for k in keys if k is not None and k not in pos})
            if unknown:
                _refuse("d03.reshape.invalid_spec", f"time values not among the declared visits: {unknown[:5]}")
            return pd.Series([np.nan if k is None else float(pos[k]) for k in keys], index=col.index, dtype=float)
        # occasion index: only when the observed times are equally spaced (else a silent equidistant substitution);
        # v1.6.1 AUD160-003: a non-numeric or non-finite value is refused before ranking, never turned into a gap
        x = _finite_times(col, "occasion-index coding of a non-numeric time value")
        vals = np.sort(x.dropna().unique())
        if not equally_spaced(np.diff(vals)):
            _refuse("d03.time.equidistant_substitution", f"observed times {list(vals[:6])} are not equally spaced")
        rank = {v: i + 1 for i, v in enumerate(vals)}
        return x.map(lambda v: rank.get(v, np.nan)).astype(float)

    def _encode_datetime(self, col: pd.Series) -> pd.Series:
        """(t - origin) in the declared units. v1.6.2 AUD161-001: numbers and durations are not dates (a number would
        be read as nanoseconds since 1970); time-zone aware dates need a time-zone aware origin and vice versa (never
        assumed); missing dates stay missing and every observed date gives a finite value."""
        name = f"{col.name}: " if col.name is not None else ""
        kind = _temporal_type(col)
        if kind == "duration":
            _refuse("d03.reshape.invalid_spec", f"{name}the time values are durations ({col.dtype}), not dates; "
                                                "convert them to a number in declared units and use numeric coding")
        if kind is None and (pd.api.types.is_numeric_dtype(col.dtype) or pd.api.types.is_bool_dtype(col.dtype)):
            _refuse("d03.reshape.invalid_spec", f"{name}the time values are numbers ({col.dtype}), not dates; use "
                                                "numeric coding with their units")
        origin = self._origin_timestamp()
        if isinstance(col.dtype, pd.PeriodDtype):
            col = col.dt.start_time
        if pd.api.types.is_datetime64_any_dtype(col.dtype):
            t = col
            tz_col = getattr(t.dt, "tz", None)
            self._check_tz(name, tz_col, origin)
            try:
                out = ((t - origin).dt.total_seconds() / TIME_UNITS[self.units]).astype(float)
            except (OverflowError, pd.errors.OutOfBoundsDatetime, pd.errors.OutOfBoundsTimedelta):
                _refuse("d03.reshape.invalid_spec", f"{name}a date is too far from the origin to be represented")
            missing = t.isna()
        else:
            # v1.6.3 AUD162-001 / AUD162-002: text, object and categorical columns are judged value by value BEFORE any
            # parsing -- each non-missing value must be a date object or fixed ISO text (no clock, locale or date
            # inheritance); numbers, booleans, durations and mixtures are refused (pandas would read a number as
            # nanoseconds since 1970 or fail with a raw TypeError)
            values = col.tolist()           # categorical / string / object: the stored Python values
            missing = pd.Series([_is_missing(v) for v in values], index=col.index, dtype=bool)
            cache: dict[Any, pd.Timestamp] = {}
            stamps: list[pd.Timestamp | None] = []
            for v, m in zip(values, missing.tolist()):
                if m:
                    stamps.append(None)
                    continue
                key = _instant_key(v)           # never merge e.g. a date object with equal-hashing text / numbers
                try:
                    ts = cache.get(key)
                except TypeError:               # an unhashable value (e.g. a list) is no date
                    _refuse("d03.reshape.invalid_spec", f"{name}a time value of type {type(v).__name__} is not a date")
                if ts is None:
                    ts = _fixed_timestamp(v)
                    if isinstance(ts, str):
                        n_bad = sum(1 for x in values if type(x) is type(v) and _instant_key(x) == key)
                        _refuse("d03.reshape.invalid_spec", f"{name}a time value is {ts} ({n_bad} row(s)); the Date / "
                                                            "time coding reads only fixed, complete dates")
                    cache[key] = ts
                stamps.append(ts)
            aware = {ts.tz is not None for ts in cache.values()}
            if len(aware) > 1:
                _refuse("d03.reshape.invalid_spec", f"{name}some dates carry a time zone / UTC offset and others do not; "
                                                    "a time zone is never assumed -- give every value in the same form")
            self._check_tz(name, "UTC offset" if aware == {True} else None, origin)
            # declared offsets are honoured exactly (aware values and the aware origin are compared as instants)
            try:
                secs = {k: ((ts - origin) if ts.tz is None else (ts.tz_convert("UTC") - origin.tz_convert("UTC")))
                        .total_seconds() for k, ts in cache.items()}
            except (OverflowError, pd.errors.OutOfBoundsDatetime, pd.errors.OutOfBoundsTimedelta):
                _refuse("d03.reshape.invalid_spec", f"{name}a date is too far from the origin to be represented")
            by_ts = {id(ts): secs[k] for k, ts in cache.items()}
            out = pd.Series([np.nan if ts is None else by_ts[id(ts)] for ts in stamps], index=col.index,
                            dtype=float) / TIME_UNITS[self.units]
        if not np.isfinite(out[~missing].to_numpy(float)).all() or (out.notna() != ~missing).any():
            _refuse("d03.reshape.invalid_spec", f"{name}a date could not be converted to a finite time")
        return out

    def _origin_timestamp(self) -> pd.Timestamp | str:
        """v1.6.3 AUD162-001: the fixed origin (or the refusal reason)."""
        o = self.origin
        return _fixed_timestamp(o) if not _is_missing(o) else f"a missing origin ({o!r})"

    @staticmethod
    def _check_tz(name: str, tz_col: Any, origin: pd.Timestamp) -> None:
        if (tz_col is None) != (origin.tz is None):
            _refuse("d03.reshape.invalid_spec",
                    f"{name}the dates are " + (f"time-zone aware ({tz_col})" if tz_col is not None else
                                               "without a time zone")
                    + " but the origin is " + ("not" if origin.tz is None else f"time-zone aware ({origin.tz})")
                    + "; give the origin in the same form (e.g. 2020-01-01T00:00+00:00 for aware dates)")


@dataclass
class LongToWideSpec:
    person: list[str]                       # declared person key (composite allowed, e.g. [site, local_id])
    time: str                               # declared time variable (never the row order)
    values: list[str]                       # time-varying variables to spread
    time_coding: TimeCoding | None = None   # how time values are ordered / labelled (default: numeric as-is)
    aggregate: str | None = None            # None (default): duplicate (person, time) cells are refused
    keep: list[str] | None = None           # time-constant variables carried (must be constant within person)
    group: str | None = None                # optional higher level (site); with reused local ids declare `nested`
    nested: bool = False


def _key_tuples(frame: pd.DataFrame, cols: list[str]) -> list[tuple]:
    return list(zip(*[frame[c].tolist() for c in cols]))


def _label(v: Any) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    return str(v)


def long_to_wide(ds: Dataset, spec: LongToWideSpec, *, confirmed: bool = False) -> Dataset:
    """D03: a NEW wide dataset (one row per declared person key, one column per value x time); the source is
    untouched. Missing visits (row present, value missing) and structurally absent visits (no row) are kept distinct
    in the recorded provenance, so `restore_long` reverses the reshape exactly."""
    if spec.time is None or spec.time == "" or spec.time == "row_order":
        _refuse("d03.time.row_order_inferred")
    names = list(spec.person) + [spec.time] + list(spec.values) + list(spec.keep or []) + \
        ([spec.group] if spec.group else [])
    for n in names:
        if n not in ds.variables:
            _refuse("d03.reshape.invalid_spec", f"unknown variable {n!r}")
    if not spec.person or not spec.values or len(set(names)) != len(names):
        _refuse("d03.reshape.invalid_spec", "declare the person key, the time variable and the value variables "
                                            "(each variable in one role)")
    if spec.aggregate not in (None,) + AGGREGATES:
        _refuse("d03.reshape.invalid_spec", f"aggregation must be one of {AGGREGATES} or none")
    key = list(spec.person)
    if spec.group:
        from ..analysis.structure_checks import check_nesting

        check_nesting(ds, spec.person, spec.group, spec.nested)
        if spec.nested:
            key = [spec.group] + key
    frame = ds.analysis_frame(list(dict.fromkeys(key + [spec.time] + list(spec.values) + list(spec.keep or []))),
                              filtered=True)
    if frame[key].isna().any(axis=None):
        _refuse("d03.reshape.invalid_spec", f"{int(frame[key].isna().any(axis=1).sum())} row(s) without a person key")
    if frame[spec.time].isna().any():
        _refuse("d03.reshape.invalid_spec", f"{int(frame[spec.time].isna().sum())} row(s) without a time value")
    coding = spec.time_coding or TimeCoding("numeric", units="(as recorded)")
    order_val = coding.encode(frame[spec.time])
    persons = list(dict.fromkeys(_key_tuples(frame, key)))
    times = sorted({(o, _label(t)) for o, t in zip(order_val, frame[spec.time])}, key=lambda p: p[0])
    if coding.kind == "ordered_visit":                   # declared visits are columns even when empty
        times = [(float(i + 1), _label(v)) for i, v in enumerate(coding.levels or [])]
    else:
        # v1.6.3 TIME-D1: two differently written time values with ONE encoded time (e.g. "2020-01-01" and
        # "2020-01-01T00:00", or "1" and "01") made a second, empty visit column recorded as absent for everyone, and
        # restore_long relabelled the rows; refuse, naming both values
        first: dict[float, str] = {}
        for o, lab in times:
            if o in first:
                _refuse("d03.reshape.invalid_spec", f"the time values {first[o]!r} and {lab!r} give the same "
                                                    "time under the declared time coding (written differently, or "
                                                    "closer together than the coded time can represent); write each "
                                                    "time in one form, or choose finer units")
            first[o] = lab
    labels = [lab for _o, lab in times]
    if len(set(labels)) != len(labels):
        _refuse("d03.reshape.invalid_spec", "two time values share one label")
    cell = pd.Series(list(zip(_key_tuples(frame, key), order_val)), index=frame.index)
    counts = cell.value_counts()
    dup = counts[counts > 1]
    if len(dup) and spec.aggregate is None:
        ex = ", ".join(f"{k[0]} @ {labels[[o for o, _ in times].index(k[1])]} ({n} rows)" for k, n in
                       list(dup.items())[:5])
        _refuse("d03.reshape.duplicate_cell", f"{len(dup)} cell(s): {ex}")
    keep = list(spec.keep or [])
    for kname in keep:
        per = frame.groupby(key, sort=False, dropna=False)[kname].nunique(dropna=False)
        if (per > 1).any():
            _refuse("d03.reshape.invalid_spec", f"{kname} varies within a person; spread it as a value instead")
    pos = {p: i for i, p in enumerate(persons)}
    tpos = {o: j for j, (o, _l) in enumerate(times)}
    out = {c: [p[i] for p in persons] for i, c in enumerate(key)}
    for kname in keep:
        first = frame.groupby(key, sort=False, dropna=False)[kname].first()
        out[kname] = [first.loc[p if len(key) > 1 else p[0]] for p in persons]
    columns, present = [], np.zeros((len(persons), len(times)), dtype=bool)
    rows_p = [pos[k] for k in _key_tuples(frame, key)]
    rows_t = [tpos[o] for o in order_val]
    present[rows_p, rows_t] = True
    used = set(out)
    for v in spec.values:
        storage = ds.var(v).storage
        grid = np.full((len(persons), len(times)), np.nan, dtype=object)
        vals = frame[v].tolist()
        if spec.aggregate is None:
            for i, j, x in zip(rows_p, rows_t, vals):
                grid[i, j] = x
        else:
            buckets: dict[tuple[int, int], list[Any]] = {}
            for i, j, x in zip(rows_p, rows_t, vals):
                buckets.setdefault((i, j), []).append(x)
            for (i, j), xs in buckets.items():
                if spec.aggregate == "mean":
                    if storage is not Storage.NUMERIC:
                        _refuse("d03.reshape.invalid_spec", f"{v}: a mean needs a numeric variable")
                    ok = [float(x) for x in xs if x is not None and not pd.isna(x)]
                    grid[i, j] = sum(ok) / len(ok) if ok else np.nan
                else:
                    grid[i, j] = xs[0] if spec.aggregate == "first" else xs[-1]
        for j, (_o, lab) in enumerate(times):
            col = f"{v}_{lab}"
            if col in used:
                _refuse("d03.reshape.invalid_spec", f"column name {col!r} would collide")
            used.add(col)
            out[col] = list(grid[:, j])
            columns.append([v, lab, float(times[j][0]), col])
    wide = pd.DataFrame(out)
    variables = []
    for i, c in enumerate(wide.columns):
        src = ds.variables.get(c) or ds.var(next(v for v, _l, _o, col in columns if col == c))
        if src.storage is Storage.NUMERIC:
            wide[c] = pd.to_numeric(wide[c], errors="coerce").astype(float)
        else:
            wide[c] = wide[c].astype(object).where(wide[c].notna(), None)
        variables.append(VariableMeta(name=c, alias=make_alias(i), storage=src.storage, measure=src.measure,
                                      label=src.label, value_labels=dict(src.value_labels),
                                      role=Role.ID if c in key else Role.NONE))
    absent = [[*[_plain(x) for x in persons[i]], _label_time(times[j])] for i, j in zip(*np.nonzero(~present))]
    try:
        from .identity import content_id

        cid = content_id(ds)
    except Exception:  # noqa: BLE001 - recorded as unavailable, never guessed
        cid = None
    prov = {"schema": RESHAPE_SCHEMA, "op": "long_to_wide", "person_key": key, "time": spec.time,
            "time_coding": coding.to_dict(), "values": list(spec.values), "keep": keep, "aggregate": spec.aggregate,
            "aggregated_cells": int(len(dup)) if spec.aggregate else 0, "columns": columns,
            "times": [[o, lab] for o, lab in times], "absent": absent, "n_source_rows": int(len(frame)),
            "source_content_id": cid, "source_filtered": bool(ds.filters or ds.holdout),
            "created": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
            "confirmed_by_user": bool(confirmed)}
    source = SourceInfo(path=ds.source.path, format=f"{ds.source.format}+reshaped",
                        options={"reshape": prov, "original_options": ds.source.options}, sha256=ds.source.sha256,
                        size_bytes=ds.source.size_bytes, imported_at=_dt.datetime.now().isoformat(timespec="seconds"))
    new = Dataset(wide, variables, source)
    new.provenance = list(getattr(ds, "provenance", [])) + [prov]
    return new


def _plain(x: Any) -> Any:
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    return x


def _label_time(t: tuple[float, str]) -> str:
    return t[1]


def restore_long(wide: Dataset) -> pd.DataFrame:
    """The exact inverse of the recorded long_to_wide (D03 round trip): rows (person key, time label, values) for
    every cell that had a row in the long data -- absent cells are not recreated, missing visits keep a row."""
    prov = next((p for p in reversed(getattr(wide, "provenance", [])) if p.get("op") == "long_to_wide"), None)
    if prov is None or prov.get("schema") != RESHAPE_SCHEMA:
        _refuse("d03.reshape.invalid_spec", "the dataset has no recorded long-to-wide provenance")
    key, absent = prov["person_key"], {tuple(a) for a in prov["absent"]}
    frame = wide.analysis_frame(list(wide.variables), filtered=False)
    rows = []
    for _, r in frame.iterrows():
        k = tuple(_plain(r[c]) for c in key)
        for _o, lab in prov["times"]:
            if (*k, lab) in absent:
                continue
            rows.append({**dict(zip(key, k)), prov["time"]: lab,
                         **{v: r[f"{v}_{lab}"] for v in prov["values"]}})
    return pd.DataFrame(rows, columns=key + [prov["time"]] + list(prov["values"]))
