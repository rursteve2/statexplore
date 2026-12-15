"""A11: stored and exported text keeps the v1.4 profile (V15-PREC01 golden, produced by the v1.4.0 build tree's own code
with tests/fixtures/v150/V15-PREC01/make_v14_golden.py), whatever the user's display policy or exact view.

Hard rule (handoff 10, master spec section 4): historical exports immutable; new display policy view-time only or
opt-in. The golden is the independent reference: it was generated from the v1.4.0 source, not from this tree."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from statexplore.core import numfmt as nf
from statexplore.core.numfmt import Policy

GOLD = json.loads((Path(__file__).parent / "fixtures/v150/V15-PREC01/v14_text_golden.json").read_text(encoding="utf-8"))
POLICIES = [Policy(), Policy(mode="significant", sig=2), Policy(mode="fixed", decimals=1)]


def dec(v):
    return float(v["f"]) if isinstance(v, dict) else v


@pytest.fixture(autouse=True)
def _restore():
    old = nf.get_policy()
    yield
    nf.set_policy(old)
    nf.set_exact_view(False)
    nf.set_export_legacy(False)


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _synthetic():
    import importlib.util

    spec = importlib.util.spec_from_file_location("v14gen", Path(__file__).parent / "fixtures/v150/V15-PREC01/make_v14_golden.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.synthetic()


@pytest.mark.parametrize("pol", POLICIES)
def test_A11_v14_profile_result_cells_reports_byte_identical(pol):
    from statexplore.analysis import reporting as rep
    from statexplore.gui import models, result_view

    nf.set_policy(pol)
    nf.set_exact_view(True)          # the exact view is view-time only: never reaches stored / exported text
    with nf.v14_profile():
        assert [result_view.fmt_cell(dec(v), pc) for v, pc, _ in GOLD["fmt_cell"]] == [w for *_, w in GOLD["fmt_cell"]]
        assert [rep.fmt_number(dec(v)) for v, _ in GOLD["fmt_number"]] == [w for _, w in GOLD["fmt_number"]]
        assert [rep.fmt_p_text(dec(v), dec(lg)) for v, lg, _ in GOLD["fmt_p_text"]] == [w for *_, w in GOLD["fmt_p_text"]]
    # gui.models.fmt_p / fmt keep their v1.4 contract (imported by other modules) in every profile
    got = [models.fmt_p(dec(v), None if dec(lg) is None else dec(lg) * math.log(10)) for v, lg, _ in GOLD["models_fmt_p"]]
    assert got == [w for *_, w in GOLD["models_fmt_p"]]
    assert [models.fmt(dec(v), d) for v, d, _ in GOLD["models_fmt"]] == [w for *_, w in GOLD["models_fmt"]]


@pytest.mark.parametrize("pol", POLICIES)
def test_A11_v14_profile_build_html_and_report_text(qapp, pol):
    from PySide6.QtGui import QTextDocument

    from statexplore.analysis import reporting as rep
    from statexplore.gui import result_view

    nf.set_policy(pol)
    res = _synthetic()
    with nf.v14_profile():
        assert [result_view.build_html(QTextDocument(), r, {}) for r in res] == GOLD["build_html"]
        assert result_view.eta2_interval_text(res[0]) == GOLD["eta2_interval_text"]
        got = [[r.id, lvl, st, rep.render(r, lvl, st).text()] for r in res for lvl in rep.LEVELS for st in rep.STYLES]
    assert got == GOLD["report_text"]


@pytest.mark.parametrize("pol", POLICIES)
def test_A11_word_export_text_unchanged_by_display_policy(qapp, tmp_path, pol):
    # Superseded default (v1.6.0 INT-160-01): the v1.4 golden is now the reference of the explicit, warned LEGACY
    # rendering; the new default is tests/test_v160_infra2_x01_export.py::test_X01_INT_160_01_word_default_is_report_profile_golden.
    # Only change here: the legacy choice is made explicitly and its warning paragraph is the one added paragraph.
    from docx import Document

    from statexplore.export import exporters

    nf.set_policy(pol)
    nf.set_exact_view(True)
    nf.set_export_legacy(True, acknowledged=True)
    p = tmp_path / "x.docx"
    exporters.write_docx(_synthetic(), {}, p)
    doc = Document(str(p))
    assert [para.text for para in doc.paragraphs] == \
        GOLD["docx_paragraphs"][:2] + [nf.LEGACY_WARNING] + GOLD["docx_paragraphs"][2:]
    assert [[c.text for c in row.cells] for t in doc.tables for row in t.rows] == GOLD["docx_cells"]


def test_A11_word_export_opt_in_uses_display_policy(qapp, tmp_path):
    from docx import Document

    from statexplore.export import exporters

    nf.set_policy(Policy(mode="significant", sig=2, apply_to_exports=True))
    p = tmp_path / "x.docx"
    exporters.write_docx(_synthetic(), {}, p)
    cells = [[c.text for c in row.cells] for t in Document(str(p)).tables for row in t.rows]
    assert cells != GOLD["docx_cells"]
    assert ["g", "2", "4.1", "0.0213", "0.12"] in cells


def test_A11_pdf_export_uses_v14_html(qapp, tmp_path, monkeypatch):
    # Superseded default (v1.6.0 INT-160-01): v1.4 HTML only under the explicit, warned legacy choice; the new default
    # is tests/test_v160_infra2_x01_export.py::test_X01_INT_160_01_pdf_html_and_report_text_default.
    from statexplore.export import exporters
    from statexplore.gui import result_view

    nf.set_policy(Policy(mode="fixed", decimals=1))     # first: a policy change re-renders other live views
    nf.set_export_legacy(True, acknowledged=True)
    seen = []
    real = result_view.build_html

    def spy(*a, **k):
        seen.append(nf.v14_active())
        return real(*a, **k)

    monkeypatch.setattr(result_view, "build_html", spy)
    exporters.write_pdf(_synthetic(), {}, tmp_path / "x.pdf")
    assert seen == [True, True]
