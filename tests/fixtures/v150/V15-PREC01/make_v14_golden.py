"""V15-PREC01 generator: the v1.4.0 text produced by the inherited display / export formatters, as a golden reference
for the v1.4 text profile (stored and exported text must stay byte-identical).

Run with the v1.4.0 build tree's source FIRST on the path (independent of the v1.5 code):
    python make_v14_golden.py <v1.4.0 src dir> <out.json>
Deterministic: fixed value list, fixed synthetic results (fixed ids and timestamps), no R."""
from __future__ import annotations

import json
import math
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, sys.argv[1])
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def enc(v):
    if isinstance(v, float):
        return {"f": repr(v)}
    return v


VALUES = [None, True, False, 0, 7, 12345, -3, 0.0, -0.0, 1.0, 2.0, 25000.0, 1e12, 3e12, float("nan"), math.inf,
          -math.inf, 0.5, 0.123456, -0.123456, 12.3456, 1234.5678, 0.0123456, 0.00056789, 0.001, 0.000999,
          1.23456e-05, 1234567.89, 999999.9, 3.57e45, -1.5, 0.99996, 0.049996, 1e-310, 5e-324, 1e-300, 1e-200,
          0.0001, 0.00009999, 0.9999999, 37.4823, 0.04, 1 / 3, -2 / 3, 1e-4, 0.00012, 123.4565, 0.0005]
LOGS = [None, -412.345, -310.0, -math.inf, -2.0, float("nan")]


def synthetic():
    from statexplore.core.schema import AnalysisResult, EngineInfo, Table

    eng = EngineInfo("R", "R version 4.6.2 (synthetic)", {})
    a = AnalysisResult(kind="anova_oneway", title="One-way ANOVA (synthetic)", engine=eng, script="# none",
                       inputs={"options": {"conf": 0.95}}, n_used=60, id="prec01a", created_at="2026-12-11T00:00:00",
                       tables=[Table("ANOVA", ["term", "df", "F", "p", "eta2"],
                                     [["g", 2, 4.123456, 0.0213456, 0.1234567], ["Residuals", 57, None, None, None]]),
                               Table("Group descriptives", ["group", "n", "mean", "sd"],
                                     [["a", 20, 10.123456, 2.0], ["b", 20, 0.00056789, 1234567.89],
                                      ["c", 20, -0.0, 25000.0]])],
                       values={"supplement": {"eta2_ci_low": 0.0123456, "eta2_ci_high": 0.31234567,
                                              "eta2_ci_method": "noncentral F"}})
    b = AnalysisResult(kind="lm", title="Linear regression (synthetic)", engine=eng, script="# none",
                       inputs={"options": {"conf": 0.95}}, n_used=100, id="prec01b", created_at="2026-12-11T00:00:00",
                       tables=[Table("Coefficients", ["term", "estimate", "se", "t", "p", "ci_low", "ci_high"],
                                     [["(Intercept)", 1.23451, 0.0123, 100.37, 0.0, 1.23449, 1.2346],
                                      ["x", -0.000123456, 1.2e-05, -10.288, 1e-310, -0.0001472, -0.0000997],
                                      ["z", 0.99996, 0.5, 1.99992, 0.049996, -0.0001, 1.99992]]),
                               Table("Model fit", ["R2", "adj_R2", "F", "df1", "df2", "p", "n"],
                                     [[0.99996, 0.9999, 5000.5, 2, 97, 1e-200, 100]])],
                       values={"interpretation": "stored text (not regenerated)"})
    return [a, b]


def main():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])  # noqa: F841
    from statexplore.analysis import reporting as rep
    from statexplore.gui import models, result_view
    from statexplore.export import exporters

    out = {"generator": "make_v14_golden.py", "source": "v1.4.0 build tree", "values": [enc(v) for v in VALUES]}
    out["fmt_cell"] = [[enc(v), pc, result_view.fmt_cell(v, pc)] for v in VALUES for pc in (False, True)
                       if not (pc and (v is None or isinstance(v, bool)))]
    out["fmt_number"] = [[enc(v), rep.fmt_number(v)] for v in VALUES]
    out["fmt_p_text"] = [[enc(v), enc(lg), rep.fmt_p_text(v, lg)] for v in VALUES for lg in LOGS
                         if isinstance(v, float) and not isinstance(v, bool) and (v != v or 0 <= v <= 1) or v is None]
    out["models_fmt_p"] = [[enc(v), enc(lg), models.fmt_p(v, None if lg is None else lg * math.log(10))]
                           for v in VALUES for lg in LOGS if isinstance(v, float) and v == v and 0 <= v <= 1]
    out["models_fmt"] = [[enc(v), d, models.fmt(v, d)] for v in VALUES for d in (3, 4, 6)]
    from PySide6.QtGui import QTextDocument

    res = synthetic()
    out["build_html"] = [result_view.build_html(QTextDocument(), r, {}) for r in res]
    out["eta2_interval_text"] = result_view.eta2_interval_text(res[0])
    out["report_text"] = []
    for r in res:
        for lvl in rep.LEVELS:
            for st in rep.STYLES:
                try:
                    out["report_text"].append([r.id, lvl, st, rep.render(r, lvl, st).text()])
                except Exception as e:  # noqa: BLE001
                    out["report_text"].append([r.id, lvl, st, f"ERROR {type(e).__name__}: {e}"])
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.docx"
        exporters.write_docx(res, {}, p)
        from docx import Document

        doc = Document(str(p))
        out["docx_paragraphs"] = [para.text for para in doc.paragraphs]
        out["docx_cells"] = [[c.text for c in row.cells] for t in doc.tables for row in t.rows]
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", sys.argv[2], {k: len(v) for k, v in out.items() if isinstance(v, list)})


if __name__ == "__main__":
    main()
