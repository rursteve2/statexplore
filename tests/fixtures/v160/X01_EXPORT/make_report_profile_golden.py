"""X01_EXPORT generator (v1.6.0 INT-160-01): the Word / PDF (HTML) / report-text export bytes of the default X01 report
profile for the V15-PREC01 synthetic results, written ONLY after the independent oracle (oracle_x01.py, no app import)
accepts every cell and text. Deterministic (fixed synthetic results, no R, no clock).

    python make_report_profile_golden.py <src dir> <out.json>

Run from the candidate tree; the display policy and exact view are set to non-default values first, to show that the
exported bytes do not depend on presentation settings."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, sys.argv[1])
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def synthetic():
    return _load("v14gen", HERE.parent.parent / "v150" / "V15-PREC01" / "make_v14_golden.py").synthetic()


def tables_of(results):
    return [(t.columns, t.rows, t.row_names) for r in results for t in r.tables]


def produce():
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])  # noqa: F841
    from docx import Document

    from statexplore.analysis import reporting as rep
    from statexplore.core import numfmt
    from statexplore.export import exporters
    from statexplore.gui import result_view

    res = synthetic()
    out = {"generator": "make_report_profile_golden.py", "profile": numfmt.REPORT_PROFILE,
           "source": "V15-PREC01 synthetic results (tests/fixtures/v150/V15-PREC01/make_v14_golden.py)",
           "oracle": "oracle_x01.py"}
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.docx"
        exporters.write_docx(res, {}, p)
        doc = Document(str(p))
        out["docx_paragraphs"] = [para.text for para in doc.paragraphs]
        out["docx_cells"] = [[c.text for c in row.cells] for t in doc.tables for row in t.rows]
    with numfmt.export_profile():
        out["build_html"] = [result_view.build_html(QTextDocument(), r, {}) for r in res]
        out["report_text"] = [[r.id, lvl, st, rep.render(r, lvl, st).text()]
                              for r in res for lvl in rep.LEVELS for st in rep.STYLES]
    return out


def check(out) -> list[str]:
    orc = _load("oracle_x01", HERE / "oracle_x01.py")
    probs = orc.check_cells(tables_of(synthetic()), out["docx_cells"])
    pvals = [v for cols, rows, _rn in tables_of(synthetic()) for row in rows for c, v in zip(cols, row)
             if orc.is_p_col(c) and isinstance(v, float) and 0 <= v <= 1]
    probs += orc.check_report_p([x[3] for x in out["report_text"]], pvals)
    for txt in out["docx_paragraphs"] + out["build_html"] + [x[3] for x in out["report_text"]]:
        bad = orc.malformed(txt)
        if bad:
            probs.append(f"malformed p text {bad} in {txt[:80]!r}")
    return probs


def main():
    from statexplore.core import numfmt

    numfmt.set_policy(numfmt.Policy(mode="fixed", decimals=1))
    numfmt.set_exact_view(True)
    out = produce()
    probs = check(out)
    if probs:
        raise SystemExit("oracle rejected the candidate output:\n" + "\n".join(probs))
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", sys.argv[2], {k: len(v) for k, v in out.items() if isinstance(v, list)})


if __name__ == "__main__":
    main()
