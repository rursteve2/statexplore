"""Generate docs/v1.7.0/EXCEL_CHECKLIST_v1.7.0.md (owner bundle part C, the real-Excel item §2.23) and its evidence JSON.

    python docs/v1.7.0/make_excel_checklist_v170.py [--check] [--json <out.json>]

Every expected line is PRODUCED here, not typed: each case's workbook is written with openpyxl (genuine date cells or
literal text cells, as the owner will type them), imported with statexplore.core.importers.import_xlsx and inspected
twice through the real LongitudinalInspectorDialog (offscreen); the quoted lines are read from that report and the
script refuses when an expected fragment is missing or the two presses differ. Cases C1..C5 are the v1.6.3 checklist
(docs/v1.6.3/EXCEL_CHECKLIST_v1.6.3.md; re-derived on this tree, the v1.6.3 fragments must still hold); C6 is new for
the internal v1.6.4 correction AUD163-001 (offset minutes validated before normalisation: the review workbook +01:60 is
refused with a typed error and no write, the +02:00 control gives 3,600 seconds). AUD163-002 (fold-aware instants) has
no Excel entry path (Excel stores no time-zone fold); it stays covered by tests/test_v164_aud163.py only.
Synthetic values only. --check: exit 1 when the committed checklist differs from the regeneration.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = Path(__file__).resolve().parent
OUT = HERE / "EXCEL_CHECKLIST_v1.7.0.md"
RID = "[d03.reshape.invalid_spec]"


def _workbook(path: Path, rows) -> Path:
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active
    ws.append(["pid", "t", "y"])
    for r in rows:
        ws.append(list(r))
    wb.save(path)
    return path


def _inspect(app, path: Path, kind: str, units: str, origin: str) -> tuple[str, str]:
    from PySide6.QtCore import Qt
    from statexplore.core.importers import import_xlsx
    from statexplore.gui.longitudinal_dialogs import LongitudinalInspectorDialog
    ds = import_xlsx(path)
    dlg = LongitudinalInspectorDialog(ds)
    dlg.time.setCurrentIndex(dlg.time.findData("t"))
    dlg.kind.setCurrentIndex(dlg.kind.findData(kind))
    dlg.units.setText(units)
    dlg.origin.setText(origin)
    for i in range(dlg.values.count()):
        if dlg.values.item(i).data(Qt.UserRole) == "y":
            dlg.values.item(i).setCheckState(Qt.Checked)
    dlg.run_inspect(); a = dlg.report.toPlainText()
    app.processEvents()
    dlg.run_inspect(); b = dlg.report.toPlainText()
    dlg.deleteLater()
    return a, b


D = dt.datetime
CASES = [   # id, title, rows, kind, units, origin, fragments that must appear (quoted in the checklist)
    ("C1a", "AUD161-001 blank Excel date, numeric coding", [(1, D(2020, 1, 1), 5), (1, None, 6)], "numeric", "days", "",
     ["Refused:", "numeric coding would use their internal storage ticks as times", RID]),
    ("C1b", "AUD161-001 blank Excel date, date coding", [(1, D(2020, 1, 1), 5), (1, None, 6)], "datetime", "days", "2020-01-01",
     ["Rows with a missing time value (excluded from the visit checks below): 1",
      "Duplicate (person, time) cells: 0 (ties with different values: 0)",
      "Persons with >= 2 distinct observed visits (repeated-measures eligible): y 0 -- no person is eligible"]),
    ("C2", "AUD162-001 the text \"now\" twice", [(1, "now", 5), (1, "now", 6)], "datetime", "seconds", "2020-01-01",
     ["Refused:", "a time value is text that is not a fixed, complete date ('now')", RID]),
    ("C3", "the same fixed date twice (duplicate control)", [(1, D(2020, 1, 1), 5), (1, D(2020, 1, 1), 6)], "datetime", "seconds",
     "2020-01-01", ["Duplicate (person, time) cells: 1 (ties with different values: 1)",
                    "Persons with >= 2 distinct observed visits (repeated-measures eligible): y 0 -- no person is eligible"]),
    ("C4", "two distinct dates (positive control)", [(1, D(2020, 1, 1), 5), (1, D(2020, 1, 3), 6)], "datetime", "days", "2020-01-01",
     ["Duplicate (person, time) cells: 0 (ties with different values: 0)",
      "Singletons (one row): 0; persons with irregular gaps: 0 (gaps between distinct times 2 to 2)",
      "Persons with >= 2 distinct observed visits (repeated-measures eligible): y 1"]),
    ("C5a", "clock-dependent origin \"now\"", [(1, D(2020, 1, 1), 5), (1, D(2020, 1, 3), 6)], "datetime", "days", "now",
     ["Refused:", "datetime origin 'now' is not a fixed, complete ISO date / time", RID]),
    ("C5b", "clock-dependent origin \"today\"", [(1, D(2020, 1, 1), 5), (1, D(2020, 1, 3), 6)], "datetime", "days", "today",
     ["Refused:", "datetime origin 'today' is not a fixed, complete ISO date / time", RID]),
    ("C6a", "AUD163-001 invalid offset minute +01:60 (review workbook)",
     [(1, "2025-11-02T05:30:00Z", 5), (1, "2025-11-02T08:30:00+01:60", 6)], "datetime", "seconds", "2025-11-02T05:30:00Z",
     ["Refused:", "'+01:60'", RID]),
    ("C6b", "AUD163-001 invalid offset +00:99 (compact form -0060 alike)",
     [(1, "2025-11-02T05:30:00Z", 5), (1, "2025-11-02T08:30:00+00:99", 6)], "datetime", "seconds", "2025-11-02T05:30:00Z",
     ["Refused:", "'+00:99'", RID]),
    ("C6c", "AUD163-001 valid +02:00 control (3,600 seconds)",
     [(1, "2025-11-02T05:30:00Z", 5), (1, "2025-11-02T08:30:00+02:00", 6)], "datetime", "seconds", "2025-11-02T05:30:00Z",
     ["gaps between distinct times 3600 to 3600", "Persons with >= 2 distinct observed visits (repeated-measures eligible): y 1"]),
]


def _line(text: str, frag: str) -> str:
    for ln in text.splitlines():
        if frag in ln:
            return ln.strip()
    raise SystemExit(f"expected fragment not in the report: {frag!r}\n{text}")


def run() -> dict:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    out = {}
    with tempfile.TemporaryDirectory(prefix="sx170xl_") as td:
        for cid, title, rows, kind, units, origin, frags in CASES:
            a, b = _inspect(app, _workbook(Path(td) / f"{cid}.xlsx", rows), kind, units, origin)
            if a != b:
                raise SystemExit(f"{cid}: the two Inspect presses differ")
            for f in frags:
                if f not in a:
                    raise SystemExit(f"{cid}: expected fragment missing: {f!r}\n{a}")
            refused = a.startswith("Refused:")
            out[cid] = {"title": title, "kind": kind, "units": units, "origin": origin, "refused": refused, "report": a,
                        "quoted": ([a.strip()] if refused else [_line(a, f) for f in frags])}
    return out


def _rows_text(rows) -> str:
    def cell(v):
        if v is None:
            return "(leave empty)"
        if isinstance(v, dt.datetime):
            return f"{v:%Y-%m-%d} (genuine date)"
        return f"{v}"
    return "; ".join(" | ".join(cell(x) for x in r) for r in rows)


KIND_LABEL = {"numeric": "Numeric time (declare units)", "datetime": "Date / time (units and origin)"}


def render(res: dict) -> str:
    L = ["# StatExplore 1.7.0 — real Excel checklist §2.23 (owner-run, part C of the owner bundle SX170OB)", "",
         "Generated by `docs/v1.7.0/make_excel_checklist_v170.py`; do not edit. Every quoted line below was produced by the same",
         "workbook, `import_xlsx` and the real Inspect dialog (offscreen) on the source tree of the candidate; the owner repeats it",
         "in **Microsoft Excel (desktop)** with the **final v1.7.0 portable** (window title `StatExplore 1.7.0`). Status of every",
         "case: **PENDING** until the owner has run it on the final Windows portable.", "",
         "Synthetic data only. Save every workbook, screenshot and note in the bundle folder `evidence\\excel\\`. Any other result",
         "is a FAIL of that case on the frozen portable; record it exactly as shown, do not retry until it passes.", "",
         "**Common steps for every case**", "",
         "1. In Excel create a new workbook; type `pid`, `t`, `y` in A1:C1 and the case's rows from row 2. A *genuine date* is",
         "   typed as a date (Excel right-aligns it, number format `Date`); every other `t` value is typed as **text** (start it",
         "   with an apostrophe, e.g. `'2025-11-02T08:30:00+01:60`, Excel left-aligns it). Save as `<case>.xlsx` in",
         "   `evidence\\excel\\`; note the number format Excel shows for column `t`.",
         "2. Start StatExplore, **File > Import Dataset…** (Ctrl+I), choose the workbook in the native file dialog.",
         "3. **Mixed & Longitudinal Models** > **Inspect / long → wide…**: **Person key** `pid`, **Group** `(none)`, **Time",
         "   variable** `t`, the case's **Time coding** / **Units** / **Origin**, **Duplicates** left at `None: refuse duplicate",
         "   (person, time) cells`, tick `y` under **Value variables**.",
         "4. Press **Inspect**, read the report; press **Inspect** again after a few seconds: the text must be identical. One",
         "   screenshot of the dialog with the report. For a refusal, also press **long → wide**: nothing may be created (no",
         "   preview question, no new dataset).", ""]
    for cid, title, rows, kind, units, origin, _f in CASES:
        r = res[cid]
        L += [f"**{cid} — {title}**", "",
              f"Rows: {_rows_text(rows)}. **Time coding** `{KIND_LABEL[kind]}`, **Units** `{units}`, **Origin** "
              f"`{origin or '(empty)'}`.", "",
              ("Expected (the whole report pane, identical on both presses):" if r["refused"] else "Expected lines, identical on both presses:")]
        L += [f"- `{q}`" for q in r["quoted"]]
        L += [""]
    L += ["After C5a / C5b set **Origin** back to `2020-01-01` and press **Inspect**: the C4 report must reappear unchanged (a",
          "refusal leaves nothing behind). After C6a / C6b re-open the workbook in Excel: the cells are unchanged (no write).", "",
          "AUD163-002 (the two New York 2025-11-02 01:30 folds) has no Excel path: Excel stores no time-zone fold. It is verified",
          "by the source suite (`tests/test_v164_aud163.py`) only and is not a part-C case.", "",
          "**Record for each case** (in `evidence\\excel\\EXCEL_RESULTS.txt`): case id, PASS / FAIL, the window title, the number",
          "format of column `t`, whether both presses gave identical text, and the screenshot file name. No crash and no error",
          "dialog may appear in any case.", ""]
    return "\n".join(L)


def main(argv) -> int:
    sys.path.insert(0, str(HERE.parents[1] / "src"))
    res = run()
    txt = render(res)
    if "--json" in argv:
        Path(argv[argv.index("--json") + 1]).write_text(json.dumps(res, indent=1), encoding="utf-8")
    if "--check" in argv:
        ok = OUT.is_file() and OUT.read_text(encoding="utf-8") == txt
        print("EXCEL_CHECKLIST_v1.7.0.md equals its regeneration" if ok else "EXCEL_CHECKLIST_v1.7.0.md STALE")
        return 0 if ok else 1
    OUT.write_bytes(txt.encode("utf-8"))
    print("written", OUT, len(CASES), "cases")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
