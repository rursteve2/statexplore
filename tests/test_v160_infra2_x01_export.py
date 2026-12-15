"""v1.6.0 X01 / INT-160-01: Word / PDF (HTML) / report-text exports default to the X01 report profile; the v1.4 profile
is a warned legacy option only.

Oracle: tests/fixtures/v160/X01_EXPORT/oracle_x01.py (no app import; exact decimal arithmetic on the binary values):
every p cell equals the oracle's recomputed text, every other number is within half a unit of its last digit, no
probability shown at a bound it does not equal, no 'p = 0' / '= <' text, every report 'p = x' is the oracle text of a
stored p. The golden (report_profile_golden.json) was written by make_report_profile_golden.py only after that oracle
accepted it, and the oracle is re-applied here. The superseded v1.4 golden (V15-PREC01) stays the reference of the
explicit legacy rendering (tests/test_v150_prec_v14_profile.py)."""
from __future__ import annotations

import importlib.util
import json
from dataclasses import replace
from pathlib import Path

import pytest

from statexplore.core import numfmt as nf
from statexplore.core.numfmt import Policy

FIX = Path(__file__).parent / "fixtures" / "v160" / "X01_EXPORT"
GOLD = json.loads((FIX / "report_profile_golden.json").read_text(encoding="utf-8"))
V14 = json.loads((Path(__file__).parent / "fixtures/v150/V15-PREC01/v14_text_golden.json").read_text(encoding="utf-8"))
POLICIES = [Policy(), Policy(mode="significant", sig=2), Policy(mode="fixed", decimals=1)]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ORC = _load("oracle_x01", FIX / "oracle_x01.py")


def _synthetic():
    return _load("v14gen", Path(__file__).parent / "fixtures/v150/V15-PREC01/make_v14_golden.py").synthetic()


def _tables(res):
    return [(t.columns, t.rows, t.row_names) for r in res for t in r.tables]


def _pvals(res):
    return [v for cols, rows, _ in _tables(res) for row in rows for c, v in zip(cols, row)
            if ORC.is_p_col(c) and isinstance(v, float) and 0 <= v <= 1]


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


def _docx(tmp_path, name="x.docx"):
    from docx import Document

    from statexplore.export import exporters

    p = tmp_path / name
    exporters.write_docx(_synthetic(), {}, p)
    doc = Document(str(p))
    return [x.text for x in doc.paragraphs], [[c.text for c in row.cells] for t in doc.tables for row in t.rows]


# ---- oracle sanity: positive and adverse controls --------------------------------------------------------------------
def test_X01_INT_160_01_oracle_accepts_golden_and_rejects_v14_defaults():
    res = _synthetic()
    assert ORC.check_cells(_tables(res), GOLD["docx_cells"]) == []
    assert ORC.check_report_p([x[3] for x in GOLD["report_text"]], _pvals(res)) == []
    bad = ORC.check_cells(_tables(res), V14["docx_cells"])           # adverse: the v1.4 default output
    assert any("0.049996" in b and "'0.0500'" in b for b in bad)     # rounded onto alpha .05
    assert any("1e-310" in b for b in bad)                           # p below the floor shown as a number
    assert any("R2" in b and "bound" in b for b in bad)              # 0.99996 shown as 1.000
    assert ORC.check_report_p([x[3] for x in V14["report_text"]], _pvals(res))
    assert ORC.malformed("p = < 1e-300") and ORC.malformed("p = 0") and ORC.malformed("p = .000")
    assert not ORC.malformed("p = 0.0213") and not ORC.malformed("p < 1e-300")
    # exact oracle spot checks (written out by hand)
    assert ORC.expected_p(0.0499996) == "0.0499996" and ORC.expected_p(0.0213456) == "0.0213"
    assert ORC.expected_p(0.99996) == "0.99996" and ORC.expected_p(1e-200) == "1.00e-200"
    assert ORC.expected_p(0.0) == "< 1e-300" and ORC.expected_p(0.00999996) == "0.00999996"


# ---- the new default ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("pol", POLICIES)
def test_X01_INT_160_01_word_default_is_report_profile_golden(qapp, tmp_path, pol):
    """Default Word export = the oracle-checked golden, whatever the display policy or exact view."""
    nf.set_policy(pol)
    nf.set_exact_view(True)
    assert nf.export_profile_id() == nf.REPORT_PROFILE
    paras, cells = _docx(tmp_path)
    assert paras == GOLD["docx_paragraphs"] and cells == GOLD["docx_cells"]
    assert ORC.check_cells(_tables(_synthetic()), cells) == []
    assert nf.LEGACY_WARNING not in paras
    # historical stored text is exported byte for byte (INT-151-08: stored bytes unchanged)
    assert "Interpretation. stored text (not regenerated)" in paras


@pytest.mark.parametrize("pol", POLICIES)
def test_X01_INT_160_01_pdf_html_and_report_text_default(qapp, tmp_path, monkeypatch, pol):
    from statexplore.export import exporters
    from statexplore.gui import result_view

    nf.set_policy(pol)
    nf.set_exact_view(True)
    seen, real = [], result_view.build_html

    def spy(*a, **k):
        seen.append((nf.v14_active(), nf.show_exact(), nf._active()))
        html = real(*a, **k)
        seen.append(html)
        return html

    monkeypatch.setattr(result_view, "build_html", spy)
    exporters.write_pdf(_synthetic(), {}, tmp_path / "x.pdf")
    assert seen[0] == (False, False, Policy()) and seen[2] == (False, False, Policy())
    assert [seen[1], seen[3]] == GOLD["build_html"]
    assert (tmp_path / "x.pdf").stat().st_size > 1000
    for h in GOLD["build_html"]:
        assert not ORC.malformed(h) and nf.LEGACY_WARNING not in h


def test_X01_INT_160_01_report_text_export_default_and_legacy(qapp):
    from statexplore.gui.widgets.report_view import ReportDialog

    res = _synthetic()
    nf.set_policy(Policy(mode="fixed", decimals=1))
    for r in res:
        dlg = ReportDialog(r)
        lvl, st = dlg.level.currentData(), dlg.style_box.currentData()
        want = next(x[3] for x in GOLD["report_text"] if x[:3] == [r.id, lvl, st])
        assert dlg.export_text() == want
        assert ORC.check_report_p([dlg.export_text()], _pvals(res)) == []
        nf.set_export_legacy(True, acknowledged=True)
        old = next(x[3] for x in V14["report_text"] if x[:3] == [r.id, lvl, st])
        assert dlg.export_text() == f"{nf.LEGACY_WARNING}\n\n{old}"
        nf.set_export_legacy(False)
        dlg.deleteLater()


def test_X01_INT_160_01_opt_in_display_policy_still_honoured(qapp, tmp_path):
    nf.set_policy(Policy(mode="significant", sig=2, apply_to_exports=True))
    assert nf.export_profile_id() == nf.DISPLAY_EXPORT_PROFILE
    _paras, cells = _docx(tmp_path)
    assert cells != GOLD["docx_cells"] and ["g", "2", "4.1", "0.0213", "0.12"] in cells
    assert ["Residuals", "57", "—", "—", "—"] in cells        # a missing cell is never 'n/e'


# ---- the warned legacy option -------------------------------------------------------------------------------------------
def test_X01_INT_160_01_legacy_needs_acknowledgment_and_is_warned(qapp, tmp_path, monkeypatch):
    from statexplore.export import exporters
    from statexplore.gui import result_view

    with pytest.raises(ValueError):
        nf.set_export_legacy(True)                              # refused without acknowledgment
    assert nf.export_legacy() is False
    nf.set_export_legacy(True, acknowledged=True)
    nf.set_policy(Policy(mode="significant", sig=2, apply_to_exports=True))   # legacy wins over the opt-in
    assert nf.export_profile_id() == nf.LEGACY_PROFILE
    paras, cells = _docx(tmp_path)
    assert paras == V14["docx_paragraphs"][:2] + [nf.LEGACY_WARNING] + V14["docx_paragraphs"][2:]
    assert cells == V14["docx_cells"]
    seen, real = [], result_view.build_html
    monkeypatch.setattr(result_view, "build_html", lambda *a, **k: seen.append(nf.v14_active()) or real(*a, **k))
    import html as _h

    captured = {}
    from PySide6.QtGui import QTextDocument

    orig = QTextDocument.setHtml
    monkeypatch.setattr(QTextDocument, "setHtml", lambda self, h: (captured.setdefault("h", h), orig(self, h))[1])
    exporters.write_pdf(_synthetic(), {}, tmp_path / "x.pdf")
    assert seen == [True, True] and _h.escape(nf.LEGACY_WARNING) in captured["h"]


def test_X01_INT_160_01_gui_legacy_checkbox_confirms_and_persists(qapp, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.gui import preferences
    from statexplore.gui.widgets.precision import PrecisionSettings

    s = QSettings(str(tmp_path / "p.ini"), QSettings.IniFormat)
    w = PrecisionSettings(s)
    w.confirm_legacy = lambda: False                            # user declines the warning
    w.legacy.setChecked(True)
    assert not w.legacy.isChecked() and nf.export_legacy() is False and preferences.load_export_legacy(s) is False
    w.confirm_legacy = lambda: True
    w.legacy.setChecked(True)
    assert nf.export_legacy() is True and preferences.load_export_legacy(s) is True
    assert not w.exports.isEnabled()                            # the opt-in is inert while legacy is chosen
    nf.set_export_legacy(False)
    preferences.apply_display_policy(s)                         # start-up restores the acknowledged choice
    assert nf.export_legacy() is True
    w.legacy.setChecked(False)
    assert nf.export_legacy() is False and preferences.load_export_legacy(s) is False
    for bad in ("{", json.dumps({"schema": "other", "legacy_v14": True, "acknowledged": True}),
                json.dumps({"schema": preferences.EXPORT_LEGACY_SCHEMA, "legacy_v14": True})):
        s.setValue(preferences.EXPORT_LEGACY_KEY, bad)
        assert preferences.load_export_legacy(s) is False       # damaged / unacknowledged -> report profile
    assert "apply_to_exports" in preferences._DISPLAY_FIELDS and not hasattr(Policy(), "legacy_exports")
    w.deleteLater()


def test_X01_INT_160_01_policy_fields_unchanged_for_ata_219():
    """The legacy choice is kept outside Policy: ATA-219 pins the default policy dict exactly."""
    import dataclasses

    assert dataclasses.asdict(Policy()) == {"mode": "adaptive", "sig": 4, "max_sig": 8, "decimals": 3,
                                            "sci_small": 1e-4, "sci_large": 1e6, "p_floor": 1e-300,
                                            "floor_decimals": 3, "apply_to_exports": False}
    assert replace(Policy(), apply_to_exports=True).apply_to_exports is True


def test_X01_INT_160_01_report_profile_context_is_isolated():
    nf.set_policy(Policy(mode="fixed", decimals=1))
    nf.set_exact_view(True)
    with nf.v14_profile():
        with nf.report_profile():
            assert nf.v14_active() is False and nf.show_exact() is False
            assert nf.fmt_num(0.0213456) == nf.fmt_num(0.0213456, policy=Policy())
        assert nf.v14_active() is True
    assert nf.fmt_num(0.0213456) == nf.fmt_num(0.0213456, policy=Policy(mode="fixed", decimals=1))
