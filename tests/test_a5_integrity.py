"""Alpha.5 corrective release, workstream A (integrity): regression tests per external finding ID.

Each test is named after its ID. Red on 4a7ef82 (alpha.4) unless its docstring says otherwise.
"""
from __future__ import annotations

import csv
import io
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402


def _res(tables, kind="x", **kw):
    return AnalysisResult(kind=kind, title=kw.pop("title", "x"), engine=EngineInfo("R", "x"), script="",
                          inputs=kw.pop("inputs", {}), tables=tables, status=Status.OK, **kw)


# ---- EXT-A3-02 / OWNER-DQ-01: spreadsheet-safe clipboard tables and presentation CSV -----------------------------------
_EVIL = Table("Group descriptives", ["group", "n", "mean"],
              [["a\tb", 3, -1.5], ["x\n=HYPERLINK(\"http://e\")", 4, 2.25], ["c\r@SUM(A1)", 5, -0.0],
               [" =1+1", -7, 1e-300], ["-1", 2, float("nan")], ["ok", 1, float("-inf")]],
              row_names=["r1", "r2\tq", "r3", "r4", "r5", "r6"], notes="note line 1\n=note line 2")


def _cells_formula(cells):
    return [c for c in cells if c.lstrip(" \t\r\n").startswith(("=", "@", "+", "-"))
            and c.lstrip(" \t\r\n")[:2] not in ("-1", "-7", "-0", "-1.")]


def test_ext_a3_02_shared_cell_writer_numbers_exact_text_protected():
    from statexplore.export.safe_text import cell_text, tsv_text

    assert cell_text(-1.5) == "-1.5" and cell_text(-7) == "-7" and cell_text(np.float64(-0.1)) == "-0.1"
    assert cell_text(1e-300) == "1e-300" and float(cell_text(0.1 + 0.2)) == 0.1 + 0.2       # round-trips exactly
    assert cell_text(np.int64(-3)) == "-3" and cell_text(None) == "" and cell_text(float("nan")) == ""
    assert cell_text(pd.NA) == "" and cell_text(True) == "True"
    assert cell_text(float("-inf")) == "'-inf"                     # text in a spreadsheet: protected, not a formula
    assert cell_text("-1") == "-1" and cell_text("+2.5") == "+2.5"   # numeric labels untouched (AUD14-03)
    assert cell_text("=1+1") == "'=1+1" and cell_text(" =1+1") == "' =1+1" and cell_text("\n@x") == "'\n@x"
    assert cell_text("a\tb\r\nc", flatten=True) == "a b c"
    assert cell_text("\n=cmd", flatten=True) == "' =cmd"
    text = tsv_text([["h1", "h2"], ["a\tb", "x\n=y"], [-1.5, 2]])
    assert text.split("\n") == ["h1\th2", "a b\tx =y", "-1.5\t2"]


def test_ext_a3_02_tables_tsv_keeps_cell_boundaries(qtbot):
    from statexplore.analysis.interpret import tables_tsv

    tsv = tables_tsv(_res([_EVIL]))
    lines = tsv.split("\n")
    # name, header, 6 rows, note, blank separator = 10 lines; every data line has exactly 4 cells
    assert len(lines) == 10, lines
    body = lines[2:8]
    assert all(len(ln.split("\t")) == 4 for ln in body), body
    cells = [c for ln in lines for c in ln.split("\t")]
    assert not _cells_formula(cells), _cells_formula(cells)
    assert body[0].split("\t")[1:] == ["a b", "3", "-1.5"]
    assert body[3].split("\t")[1:] == ["' =1+1", "-7", "1e-300"]
    assert body[4].split("\t")[1:] == ["-1", "2", ""]
    assert _EVIL.rows[1][0] == "x\n=HYPERLINK(\"http://e\")"               # stored value unchanged


def test_ext_a3_02_result_tables_dialog_copy_and_csv(qtbot):
    from PySide6.QtWidgets import QApplication

    from statexplore.gui.widgets.result_actions import ResultTablesDialog, table_csv

    dlg = ResultTablesDialog(_res([_EVIL]))
    qtbot.addWidget(dlg)
    dlg.copy()
    lines = QApplication.clipboard().text().split("\n")
    assert len(lines) == 7 and all(len(ln.split("\t")) == 4 for ln in lines), lines
    assert not _cells_formula([c for ln in lines for c in ln.split("\t")])
    recs = list(csv.reader(io.StringIO(table_csv(_EVIL))))
    assert len(recs) == 7 and all(len(r) == 4 for r in recs)
    assert not _cells_formula([c for r in recs for c in r])
    assert recs[1][1] == "a\tb" and recs[4][1:] == ["' =1+1", "-7", "1e-300"]   # CSV quoting keeps the text exact


def test_ext_a3_02_plot_panel_csv_and_frame_csv():
    from statexplore.export.safe_text import frame_csv

    df = pd.DataFrame({"model": ["y ~ x", "-x + y", "@a"], "p": [0.5, -1.25, np.nan], "k": [1, -2, 3]})
    recs = list(csv.reader(io.StringIO(frame_csv(df))))
    assert recs == [["model", "p", "k"], ["y ~ x", "0.5", "1"], ["'-x + y", "-1.25", "-2"], ["'@a", "", "3"]]


def test_ext_a3_02_plot_panel_csv_lone_cr_stays_in_cell(qtbot):
    from statexplore.analysis import plots as std
    from statexplore.gui.widgets.plot_view import PlotsDialog

    r = _res([], kind="anova_welch", n_used=4)
    r.values["plot_data"] = {"schema": std.SCHEMA, "status": "ok", "kind": "cells", "analysis": "anova_welch", "n": 4,
                             "conf": 0.95, "factors": ["v002"], "factor_names": ["g"], "levels": [["a\r=1+1", "-1"]],
                             "mean": [1.0, -2.0], "lo": [0.5, -2.5], "hi": [1.5, -1.5], "df": [1.0, 1.0],
                             "raw_n": [2.0, 2.0], "raw_mean": [1.0, -2.0], "interval": "per-group t interval"}
    dlg = PlotsDialog(r)
    qtbot.addWidget(dlg)
    text = dlg.panel_csv()
    recs = list(csv.reader(io.StringIO(text, newline="")))
    assert len(recs) == 3 and len({len(x) for x in recs}) == 1, recs
    assert "a\r=1+1" in recs[1] and "-2.0" in recs[2] and "-1" in recs[2]
    assert "\r" not in text.replace('"a\r=1+1"', "")                     # the CR only inside its quoted cell
