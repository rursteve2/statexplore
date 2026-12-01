"""Spreadsheet-formula neutralisation of exported / copied TEXT (AUD11-05).

A stored label that starts with '=', '+', '-', '@', a tab or a carriage return would be evaluated as a formula when a
CSV / TSV file or pasted text is opened in a spreadsheet. Exported and copied text gets a leading apostrophe on such
TEXT cells (numbers are never touched); the stored values themselves are unchanged. Workbooks (.xlsx) are written
with such cells typed as text instead, so their content is exactly the stored text.
"""
from __future__ import annotations

from typing import Any

FORMULA_START = ("=", "+", "-", "@", "\t", "\r")
NOTE = ("Spreadsheet safety: in CSV / TSV files and copied text (column headers included), a text cell that starts "
        "with = or @ (or a tab / carriage return), or with + / - when it is not a plain number, is written with a "
        "leading apostrophe so a spreadsheet cannot run it as a formula; in .xlsx "
        "workbooks such cells are stored as text. The stored results are unchanged.")


def _numeric(text: str) -> bool:
    try:
        float(text.strip())
    except ValueError:
        return False
    return text.strip() != "" and text == text.strip()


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
