"""Decimals of the imported cells (v1.8.1, A180-02).

A number keeps its value but not how it was written: "2.00" and "2" are the same float. Whether rounding can explain an
off-center confidence interval depends on the written digits, so small tables record them when the file is read. The record
lies in the source options of the dataset and is saved with the project. It is a note about the file, not a value: it is not
part of the content identity (core.identity), and a column whose values are not the recorded ones any more has no record.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

import numpy as np
import pandas as pd

KEY = "cell_decimals"
UNKNOWN = -1                       # the cell was a number in the file (Excel), not a text
MAX_DECIMALS = 400
MAX_ROWS, MAX_CELLS = 10_000, 250_000          # study tables; a larger table has no record, and its decimals are "not known"
_NUMBER = re.compile(r"\s*[+-]?(?:\d+(?:\.(\d*))?|\.(\d+))(?:[eE]([+-]?\d{1,6}))?\s*$")


def _count(x: Any) -> int | None:
    if x is None or x is pd.NA or x != x:
        return None
    m = _NUMBER.match(x)
    return UNKNOWN if m is None else min(MAX_DECIMALS, max(0, len(m[1] or m[2] or "") - int(m[3] or 0)))


def count(tokens: pd.Series) -> list[int | None]:
    """Decimals of number texts ("2.00" and "2.00e0": 2, "1.5e-3": 4); None for a missing cell, UNKNOWN for other text."""
    return [_count(x) for x in tokens.astype("string").to_numpy(dtype=object)]


def _digest(col: pd.Series) -> str:
    h = hashlib.sha256()
    if pd.api.types.is_numeric_dtype(col):
        a = np.array(col, dtype="<f8")
        a[np.isnan(a)] = np.nan
        h.update(a.tobytes())
    else:
        for x in col:
            h.update(b"\x00" if pd.isna(x) else str(x).encode("utf-8", "surrogatepass") + b"\x01")
    return h.hexdigest()[:32]


def record(before: pd.DataFrame, typed: pd.DataFrame, is_text: list[Any] | None = None) -> dict[str, Any]:
    """`before`: the cells as text; `typed`: the same columns after typing. `is_text`: per column a mask of the cells that were
    text in the file, or None for a column of numbers; not given: every cell was text (CSV)."""
    if len(typed) > MAX_ROWS or typed.size > MAX_CELLS:
        return {}
    out: dict[str, Any] = {}
    for i, c in enumerate(typed.columns):
        mask = None if is_text is None else is_text[i]
        numeric = pd.api.types.is_numeric_dtype(typed[c])
        if (is_text is not None and mask is None) or pd.api.types.is_datetime64_any_dtype(typed[c]):
            continue
        if not numeric and mask is None:
            continue                                   # CSV: the texts themselves are kept
        d = count(before[c])
        if mask is not None:
            d = [x if x is None or m else UNKNOWN for x, m in zip(d, mask)]
        known = {x for x in d if x is not None}
        if known:
            out[c] = {"d": known.pop() if len(known) == 1 else d, "of": _digest(typed[c])}
    return out


def records(ds: Any) -> dict[str, Any]:
    o = getattr(getattr(ds, "source", None), "options", None)
    r = o.get(KEY) if isinstance(o, dict) else None
    return r if isinstance(r, dict) else {}


def text_is_as_written(ds: Any) -> bool:
    """A workbook column with numbers and texts is stored as text, but its numbers never had a written form."""
    f = str(getattr(getattr(ds, "source", None), "format", ""))
    return not ("xlsx" in f or "console" in f)


def of(ds: Any, name: str) -> list[int | None] | None:
    """The recorded decimals of a column by row position, or None: nothing is recorded, or the values were replaced."""
    rec = records(ds).get(name)
    if not isinstance(rec, dict) or name not in ds.raw.columns or ds.is_derived(name):
        return None
    d, n = rec.get("d"), len(ds.raw)
    d = [d] * n if isinstance(d, int) else d
    if not isinstance(d, list) or len(d) != n or not all(
            x is None or (type(x) is int and UNKNOWN <= x <= MAX_DECIMALS) for x in d):
        return None                                    # damaged: decimals not known
    return d if rec.get("of") == _digest(ds.raw[name]) else None
