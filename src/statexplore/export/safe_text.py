"""Spreadsheet-formula neutralisation of exported / copied TEXT (AUD11-05).

A stored label that starts with '=', '+', '-', '@', a tab or a carriage return would be evaluated as a formula when a
CSV / TSV file or pasted text is opened in a spreadsheet. Exported and copied text gets a leading apostrophe on such
TEXT cells (numbers are never touched); the stored values themselves are unchanged. Workbooks (.xlsx) are written
with such cells typed as text instead, so their content is exactly the stored text.
"""
from __future__ import annotations

from typing import Any

FORMULA_START = ("=", "+", "-", "@", "\t", "\r")
NOTE = ("Spreadsheet safety: in CSV / TSV files and copied text, a text cell that starts with = + - @ (or a tab / "
        "carriage return) is written with a leading apostrophe so a spreadsheet cannot run it as a formula; in .xlsx "
        "workbooks such cells are stored as text. The stored results are unchanged.")


def neutralize(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(FORMULA_START):
        return "'" + value
    return value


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
