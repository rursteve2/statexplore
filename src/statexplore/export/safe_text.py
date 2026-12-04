"""Spreadsheet-formula neutralisation of exported / copied TEXT (AUD11-05).

A stored label that starts with '=', '+', '-', '@', a tab or a carriage return would be evaluated as a formula when a
CSV / TSV file or pasted text is opened in a spreadsheet. Exported and copied text gets a leading apostrophe on such
TEXT cells (numbers are never touched); the stored values themselves are unchanged. Workbooks (.xlsx) are written
with such cells typed as text instead, so their content is exactly the stored text.
"""
from __future__ import annotations

import math
import re
from typing import Any

FORMULA_START = ("=", "+", "-", "@", "\t", "\r")
NOTE = ("Spreadsheet safety: in CSV / TSV files and copied text (column headers included), a text cell that starts "
        "with = or @ (or a tab / carriage return), or with + / - when it is not a plain number, is written with a "
        "leading apostrophe so a spreadsheet cannot run it as a formula; in .xlsx "
        "workbooks such cells are stored as text. Leading white space does not hide a formula. In copied (tab-separated) "
        "tables a tab or line break inside a text cell becomes a space, so every cell keeps its own column and row. "
        "Numbers are written exactly and never prefixed. The stored results, the original data and exact replay "
        "files (data.csv, validation evidence) are unchanged.")


_PLAIN_NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?", re.ASCII)


def _numeric(text: str) -> bool:
    """A plain ASCII decimal number as a spreadsheet reads it (AUD17-04: not inf / nan / 1_000 / non-ASCII digits,
    and not a number that overflows a double)."""
    if not _PLAIN_NUMBER.fullmatch(text):
        return False
    try:
        return math.isfinite(float(text))
    except ValueError:
        return False


def neutralize(value: Any) -> Any:
    """Only TEXT is changed: '=' / '@' / tab / CR always; '+' / '-' unless the text is a plain number such as a level
    label '-1' or '+2' (AUD14-03: a spreadsheet reads those as the number, not as a formula)."""
    if not isinstance(value, str) or not value.startswith(FORMULA_START):
        return value
    if value[0] in "+-" and _numeric(value):
        return value
    return "'" + value


def as_text_cells(workbook) -> int:
    """Turn every formula cell of an openpyxl workbook into a text cell holding the same string; returns the count."""
    n = 0
    for ws in workbook.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"
                    n += 1
    return n


# ---- EXT-A3-02 / OWNER-DQ-01: ONE spreadsheet-facing cell / table writer for every copy path and presentation CSV ---------
# Exact replay data (the worker's data.csv, validation evidence CSVs, original data exports) never goes through these
# functions: they write the stored values losslessly and are labelled as such where they are offered.

_FORMULA_CHARS = ("=", "+", "-", "@")
_BREAKS = ("\r\n", "\r", "\n", "\t", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")


def _protect(text: str) -> str:
    """Leading apostrophe on a formula-looking TEXT cell. Like `neutralize`, but the test also looks past leading
    white space / control characters (EXT-A3-02: '\\n=cmd' or ' =cmd' must not become an unprotected formula)."""
    out = neutralize(text)
    if out != text:
        return out
    core = text.lstrip(" \t\r\n\v\f\x00\x1c\x1d\x1e\x85\u2028\u2029\u00a0")
    if core != text and core.startswith(_FORMULA_CHARS) and not (core[0] in "+-" and _numeric(core)):
        return "'" + text
    return text


def cell_text(value: Any, *, flatten: bool = False) -> str:
    """The spreadsheet-facing text of one stored cell (EXT-A3-02 / OWNER-DQ-01).

    * missing (None / NaN / pandas NA) -> "";
    * numbers stay numbers at full precision: int -> str, finite float -> repr (round-trips exactly; negative numbers
      are never prefixed); +-inf are text and therefore protected ("'-inf");
    * text gets a leading apostrophe when a spreadsheet would read it as a formula (also after leading white space);
    * flatten=True (tab-separated clipboard text): tabs and line breaks inside a cell become one space each, so a
      cell can never spill into another column or row.
    The stored value itself is never changed."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    try:
        import numpy as np

        if isinstance(value, np.generic):
            value = value.item()
    except ImportError:                                    # pragma: no cover
        pass
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value != value:
            return ""
        if math.isinf(value):
            return "'" + ("inf" if value > 0 else "-inf")
        return repr(value)
    try:
        import pandas as pd

        if value is pd.NA or value is pd.NaT:
            return ""
    except ImportError:                                    # pragma: no cover
        pass
    text = str(value)
    if flatten:
        for b in _BREAKS:
            if b in text:
                text = text.replace(b, " ")
    return _protect(text)


def tsv_text(rows, *, trailing_newline: bool = False) -> str:
    """Tab-separated clipboard text of `rows` (each an iterable of stored cells): exactly one line per row and one
    column per cell, numbers exact, formula-looking text protected."""
    out = "\n".join("\t".join(cell_text(v, flatten=True) for v in row) for row in rows)
    return out + "\n" if trailing_newline and out else out


def _csv_field(text: str) -> str:
    """RFC 4180 quoting. Python's csv writer (lineterminator "\\n") leaves a lone carriage return unquoted, which a
    spreadsheet reads as a row break (EXT-A3-02): every field holding , " CR or LF is quoted here."""
    if any(ch in text for ch in ',"\r\n'):
        return '"' + text.replace('"', '""') + '"'
    return text


def csv_text(rows) -> str:
    """Presentation CSV: RFC 4180 quoting keeps embedded commas / quotes / line breaks inside their cell, numbers
    exact, formula-looking text protected; "\\n" line ends. Not for exact replay data."""
    out = []
    for row in rows:
        line = ",".join(_csv_field(cell_text(v)) for v in row)
        out.append((line if line or len(row) != 1 else '""') + "\n")    # a lone empty cell is not a blank line
    return "".join(out)


def frame_rows(frame, *, header: bool = True, index: bool = False):
    """Rows of a pandas DataFrame for tsv_text / csv_text: stored values, never pandas' string formatting."""
    cols = list(frame.columns)
    if header:
        yield ([frame.index.name or ""] if index else []) + [str(c) for c in cols]
    for rec in frame.itertuples(index=index, name=None):
        yield list(rec)


def frame_csv(frame, *, index: bool = False) -> str:
    """A DataFrame as a protected presentation CSV (see csv_text)."""
    return csv_text(frame_rows(frame, index=index))
