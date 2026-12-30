"""Builds docs/v1.8.1/EXCEL_CHECKLIST_v1.8.1.md: the generator of 1.8.0 (unchanged) with the new expectation of case M6.

    python docs/v1.8.1/make_excel_checklist_v181.py [--check]

Excel stores 0.70 as 0.7. 1.8.1 therefore asks how many decimals were published before it judges an interval that is off center (A180-02)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "EXCEL_CHECKLIST_v1.8.1.md"
ASKED = ("After that choose for M6 **State how many decimals**, 2 decimals: B and C are included, and only A stays, with the message that rounding does not "
         "explain the interval.")


def render() -> str:
    spec = importlib.util.spec_from_file_location("make_excel_checklist_v180_for_v181", HERE.parent / "v1.8.0" / "make_excel_checklist_v180.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    from openpyxl import Workbook

    m6 = g.CASES[-1]
    assert m6[0] == "M6"
    g.CASES[-1] = (*m6[:4], 0, "meta.row.ci_precision")
    text = g.render()
    for a, b in (("1.8.0", "1.8.1"), ("SX180OB", "SX181OB"), ("make_excel_checklist_v180.py", "make_excel_checklist_v181.py")):
        text = text.replace(a, b)
    # the second step is produced too, not only described
    import tempfile

    from statexplore.analysis.meta import check
    from statexplore.analysis.meta.model import Synthesis
    from statexplore.core.importers import import_xlsx

    with tempfile.TemporaryDirectory(prefix="sx181xl_") as td:
        wb = Workbook()
        for r in m6[2]:
            wb.active.append(list(r))
        wb.save(Path(td) / "M6.xlsx")
        c = check.run(import_xlsx(Path(td) / "M6.xlsx"), Synthesis(
            kind="generic", measure="GEN", scale="ratio", uncertainty="ci", ci_normal_confirmed=True, direction_confirmed=True, ci_decimals=2,
            columns={"study": "study", "yi": "rr", "ci_low": "low", "ci_high": "high"}))
    if [(r.label, r.reason_id) for r in c.rows] != [("A", "meta.row.ci_asymmetric"), ("B", ""), ("C", "")]:
        raise SystemExit("M6, second step: " + str([(r.label, r.reason_id) for r in c.rows]))
    mark = "Rows for M6 ("
    assert text.count(mark) == 1
    return text.replace(mark, ASKED + "\n" + mark)


def main(argv) -> int:
    sys.path.insert(0, str(HERE.parents[1] / "src"))
    t = render().encode("utf-8")
    if "--check" in argv:
        ok = OUT.is_file() and OUT.read_bytes() == t
        print(OUT.name, "equals its regeneration" if ok else "STALE")
        return 0 if ok else 1
    OUT.write_bytes(t)
    print("written", OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
