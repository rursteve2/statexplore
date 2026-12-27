"""Generate docs/v1.8.0/EXCEL_CHECKLIST_v1.8.0.md: the owner's real-Excel checks for v1.8.0.

    python docs/v1.8.0/make_excel_checklist_v180.py [--check]

Cases C1 to C6 are those of v1.7.1 (docs/v1.7.1/make_excel_checklist_v171.py, unchanged), produced again on this tree. Cases M1 to M6 are
new: study tables for the meta-analysis typed in Excel. Every expected line is PRODUCED here: the workbook is written with openpyxl,
read by the application's importer and checked by analysis/meta/check.py. Synthetic values only. A changed text makes --check fail.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = Path(__file__).resolve().parent
OUT = HERE / "EXCEL_CHECKLIST_v1.8.0.md"

COUNTS = ("study", "event_T", "total_T", "event_C", "total_C")
WARDS = [("Ward-01", 12, 90, 21, 95), ("Ward-02", 18, 110, 24, 112), ("Ward-03", 7, 80, 16, 86), ("Ward-04", 23, 125, 21, 120),
         ("Ward-05", 9, 75, 19, 81)]
RATIOS = ("study", "rr", "low", "high")
# id, title, rows, what to type, included studies, refusal id or ""
CASES = [
    ("M1", "whole numbers (control)", [COUNTS, *WARDS], "numbers as numbers", 5, ""),
    ("M2", "a count typed as text", [COUNTS, ("Ward-01", "12", 90, 21, 95), *WARDS[1:]], "`'12` with an apostrophe in B2", 5, ""),
    ("M3", "a letter in a count", [COUNTS, ("Ward-01", "1o", 90, 21, 95), *WARDS[1:]], "`1o` (letter o) in B2", 4, "meta.row.not_finite"),
    ("M4", "an empty cell is not zero", [COUNTS, ("Ward-01", None, 90, 21, 95), *WARDS[1:]], "B2 left empty", 4, "meta.row.missing"),
    ("M5", "a percentage instead of a count", [COUNTS, ("Ward-01", 0.13, 90, 21, 95), *WARDS[1:]], "`13%` in B2 (Excel stores 0.13)", 4, "meta.row.count"),
    ("M6", "a published risk ratio with an interval that rounding cannot explain", [RATIOS, ("A", 0.70, 0.50, 0.87), ("B", 0.80, 0.60, 1.07), ("C", 0.90, 0.70, 1.16)],
     "numbers with the format 0.00 (0.70 stays 0.7 in the file)", 2, "meta.row.ci_asymmetric"),
]


def _v171():
    spec = importlib.util.spec_from_file_location("make_excel_checklist_v171_for_v180", HERE.parent / "v1.7.1" / "make_excel_checklist_v171.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def meta_cases() -> dict:
    from openpyxl import Workbook
    from statexplore.analysis.meta import check
    from statexplore.analysis.meta.model import Synthesis
    from statexplore.core.importers import import_xlsx

    counts = Synthesis(columns=dict(zip(("study", "event_t", "total_t", "event_c", "total_c"), COUNTS)), direction_confirmed=True)
    ratios = Synthesis(kind="generic", measure="GEN", scale="ratio", uncertainty="ci", ci_normal_confirmed=True, direction_confirmed=True,
                       columns={"study": "study", "yi": "rr", "ci_low": "low", "ci_high": "high"})
    out = {}
    with tempfile.TemporaryDirectory(prefix="sx180xl_") as td:
        for cid, _t, rows, _how, k, rid in CASES:
            wb = Workbook()
            for r in rows:
                wb.active.append(list(r))
            wb.save(Path(td) / f"{cid}.xlsx")
            c = check.run(import_xlsx(Path(td) / f"{cid}.xlsx"), ratios if rows[0] is RATIOS else counts)
            got = [i for i in c.issues if i.level == "block"]
            if c.k != k or [i.rid for i in got] != ([rid] if rid else []):
                raise SystemExit(f"{cid}: {c.k} studies, {[i.rid for i in got]}; expected {k}, {rid!r}")
            out[cid] = [i.text() for i in got]
    return out


def render() -> str:
    g = _v171()
    text = g.render(g.run())
    for a, b in (("1.7.1", "1.8.0"), ("SX171OB", "SX180OB"), ("make_excel_checklist_v171.py", "make_excel_checklist_v180.py")):
        text = text.replace(a, b)
    cut = text.index("**Record for each case**")
    lines = ["## Study tables for the meta-analysis (M1 to M6)", "",
             "1. Type the rows in a new Excel workbook, headings in row 1. Save it as `<case>.xlsx` in `evidence\\excel\\` and close Excel.",
             "2. Import it (**File > Import Dataset…**), open the page **Meta-analysis** and assign the columns: `_T` is the intervention, `_C` the",
             "   comparison, measure risk ratio. For M6 choose published ratios with confidence limits and confirm normal limits.",
             "3. Look at the check of the studies before running anything.", "",
             "| Case | Type this | Studies ready to use | Expected message (the page may add the study's name) |", "|---|---|---|---|"]
    meta = meta_cases()
    for cid, title, rows, how, k, _rid in CASES:
        lines.append(f"| {cid} | {title}: {how} | {k} of {len(rows) - 1} | {' '.join(meta[cid]) or 'none; the analysis can run'} |")
    lines += ["", "Rows for M1 to M5 (`study`, `event_T`, `total_T`, `event_C`, `total_C`): " + "; ".join(" ".join(map(str, w)) for w in WARDS) + ". M2 to M5 change only B2.",
              "Rows for M6 (`study`, `rr`, `low`, `high`): A 0.70 0.50 0.87; B 0.80 0.60 1.07; C 0.90 0.70 1.16.", "",
              "Then run M1 and export the result as an Excel workbook. In Excel: the file opens without a repair message, numbers are numbers (left-aligned text is",
              "a FAIL), a very small p value is not shown as 0, and the study names are complete. Open M3 to M6 again: their cells are unchanged.", ""]
    return text[:cut] + "\n".join(lines) + "\n" + text[cut:]


def main(argv) -> int:
    sys.path.insert(0, str(HERE.parents[1] / "src"))
    txt = render()
    if "--check" in argv:
        ok = OUT.is_file() and OUT.read_text(encoding="utf-8") == txt
        print("EXCEL_CHECKLIST_v1.8.0.md", "equals its regeneration" if ok else "STALE")
        return 0 if ok else 1
    OUT.write_bytes(txt.encode("utf-8"))
    print("written", OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
