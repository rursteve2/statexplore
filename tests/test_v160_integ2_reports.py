"""v1.6.0 workstream J (integ2): full scientific reporting of every v1.6.0 result kind (02 "Full scientific reporting",
07 integration: Reports / Word / PDF / HTML and the report text).

Every v1.6.0 analysis key runs through its production route on its PF127 worked example, is stored in a project and
exported by the Reports orchestration (exporters.export, Word + PDF). Checks:
- the "Scientific report (v1.6.0)" block is in the Word report and in the PDF / on-screen HTML, with every section
  (Method, Estimand, Sample, Missing data, Uncertainty, Estimation and variance convention, Model for model-based kinds,
  Results, Warnings and flags, Interpretation);
- INDEPENDENT text oracles (tests/fixtures/v160/X01_EXPORT/oracle_x01.py, no app import): no 'p = 0' / '= <' /
  malformed bound; every 'p = x' is the exact oracle text of a stored p (never rounded onto / across alpha or a
  conventional level); every interval 'L% CI a to b' has the recorded level, a <= b and its estimate inside;
- statistical oracles written here (numpy / scipy, not the app): Bland-Altman SD of the differences with denominator
  n - 1; raw alpha from the item covariance; EFA communality = diag(P Phi P') and uniqueness = 1 - h2;
- the teaching report text (analysis.reporting.render) of every kind uses the same sections and carries no
  'statistic = not available' filler; a mixed model never reports the 'rows are not independent ... use a mixed model'
  check (red on the baseline, see WS_INTEG2_NOTES).
"""
from __future__ import annotations

import importlib.util
import re
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from statexplore.analysis import report_v160 as RV
from statexplore.core.project import Project

from test_v160_integ2_studio import _keys, run_key  # noqa: E402 (tests/ is on sys.path: rootdir-relative import)

_ORACLE = Path(__file__).parent / "fixtures" / "v160" / "X01_EXPORT" / "oracle_x01.py"
_spec = importlib.util.spec_from_file_location("oracle_x01_integ2", _ORACLE)
OR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(OR)

MODEL_KINDS = {"mixed_structured", "mixed_longitudinal", "mlmed_mediation", "mlmed_moderation"}
_CI = re.compile(r"(?:^|[\s(:=])(-?[0-9][0-9.e+-]*) \(([0-9.]+)% CI (-?[0-9][0-9.e+-]*) to (-?[0-9][0-9.e+-]*)")


def _stored_p(res, rec) -> list[float]:
    out = []
    for t in res.tables:
        for c in t.columns:
            if OR.is_p_col(c):
                j = t.columns.index(c)
                out += [r[j] for r in t.rows if isinstance(r[j], (int, float)) and not isinstance(r[j], bool)
                        and r[j] == r[j]]

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "p" and isinstance(v, (int, float)) and not isinstance(v, bool):
                    out.append(v)
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(rec or {})
    return out


def _intervals_ok(text: str, levels: set[str]) -> list[str]:
    bad = []
    for est, lev, lo, hi in _CI.findall(text):
        a, b, e = (Decimal(x) for x in (lo, hi, est))
        if lev not in levels:
            bad.append(f"level {lev}% not recorded ({sorted(levels)})")
        if a > b:
            bad.append(f"reversed interval {lo} to {hi}")
        if not a <= e <= b:
            bad.append(f"estimate {est} outside {lo} to {hi}")
    return bad


def _export(res, ds, tmp_path):
    from docx import Document

    from statexplore.export import exporters

    proj = Project(ds)
    proj.add_result(res, {})
    folder = exporters.export(proj, [res.id], tmp_path / "out", {"docx", "pdf"})[-1].parent
    doc = Document(str(folder / "statexplore_report.docx"))
    return proj, folder, [p.text for p in doc.paragraphs], [[c.text for c in r.cells] for t in doc.tables for r in t.rows]


@pytest.mark.r
@pytest.mark.parametrize("key", _keys())
def test_J_R_every_v160_kind_reports_full_scientific_content(key, r_session, tmp_path, qtbot):
    from statexplore.analysis import reporting as rep
    from statexplore.core import typed_result as T
    from statexplore.gui.result_view import build_html
    from PySide6.QtGui import QTextDocument

    ds, res = run_key(key, r_session, tmp_path)
    proj, folder, paras, cells = _export(res, ds, tmp_path)
    assert (folder / "statexplore_report.pdf").stat().st_size > 1000
    assert RV.HEADING in paras
    i = paras.index(RV.HEADING)
    block = [p for p in paras[i + 1:] if p.split(". ", 1)[0] in RV.SECTIONS or p.startswith("Typed record")]
    labels = [p.split(". ", 1)[0] for p in block]
    want = [s for s in RV.SECTIONS if s != "Model" or key in MODEL_KINDS]
    assert [x for x in labels if x in RV.SECTIONS] == want, labels
    text = "\n".join(block)
    # independent oracles over the whole report block
    assert OR.malformed(text) == [], OR.malformed(text)
    rec, _how = T.resolve(res, proj.typed.get(res.id))
    assert OR.check_report_p([text], _stored_p(res, rec)) == []
    conf = (res.inputs.get("options") or {}).get("conf")
    levels = {f"{float(conf) * 100:g}"} if conf else {"95"}
    for c in (((rec or {}).get("descriptives") or {}).get("coefficients") or []):
        if c.get("conf"):
            levels.add(f"{float(c['conf']) * 100:g}")
    assert _intervals_ok(text, levels) == []
    for bad in ("None", " nan", "statistic = not available", "use a mixed model (Phase 5)"):
        assert bad not in text, (key, bad)
    assert "Typed record. derived now" not in text        # the Reports export reads the STORED typed record
    # the same block on screen / in the PDF HTML
    html = build_html(QTextDocument(), res, {}, project=proj)
    assert RV.HEADING in html and "Interpretation." in html
    # the teaching report text of the result
    rp = rep.render(res, "intermediate", "apa")
    for s in rep.REPORT_SECTIONS:
        assert rp.sections[s].strip(), s
    body = rp.text()
    assert "statistic = not available" not in body and OR.malformed(body) == []
    assert OR.check_report_p([body], _stored_p(res, rec)) == []
    assert "Estimand:" in rp.sections["Methods"] and "Missing data:" in rp.sections["Methods"]


def _section(paras, name):
    """A section of the v1.6.0 scientific-report block (after its heading; the stored interpretation above it is
    a different paragraph)."""
    i = paras.index(RV.HEADING)
    return next(p.split(". ", 1)[1] for p in paras[i + 1:] if p.startswith(name + ". "))


@pytest.mark.r
def test_J_R_bland_altman_sd_is_the_n_minus_1_sd_of_the_differences(r_session, tmp_path):
    ds, res = run_key("agree_ba", r_session, tmp_path)
    proj, _f, paras, _c = _export(res, ds, tmp_path)
    ag = res.values["supplement"]["agreement"]
    d = np.asarray(ag["difference"], float)
    sd = float(np.std(d, ddof=1))
    assert abs(ag["sd"] - sd) < 1e-12 and abs(float(np.std(d, ddof=0)) - sd) > 1e-6
    txt = _section(paras, "Results")
    shown = re.search(r"SD of the differences = ([0-9]+(?:\.[0-9]+)?)", txt).group(1)
    assert OR.number_ok(shown, sd) is None
    assert "denominator n − 1" in _section(paras, "Estimation and variance convention")


@pytest.mark.r
def test_J_R_alpha_matches_the_item_covariance_oracle(r_session, tmp_path):
    ds, res = run_key("rel_alpha", r_session, tmp_path)
    _p, _f, paras, _c = _export(res, ds, tmp_path)
    items = [v["name"] for v in res.inputs["variables"]["items"]]
    X = ds.analysis_frame(items).dropna().to_numpy(float)
    S = np.cov(X, rowvar=False)
    k = X.shape[1]
    alpha = k / (k - 1) * (1 - np.trace(S) / S.sum())
    shown = re.search(r"Raw alpha = ([0-9]+(?:\.[0-9]+)?) \(95% CI", _section(paras, "Results")).group(1)
    assert OR.number_ok(shown, alpha) is None


@pytest.mark.r
def test_J_R_efa_publication_tables_are_labelled_and_consistent(r_session, tmp_path):
    ds, res = run_key("fa_efa", r_session, tmp_path)
    _p, _f, paras, cells = _export(res, ds, tmp_path)
    heads = [p for p in paras if p.startswith("Publication table")]
    assert heads == ["Publication table: pattern coefficients", "Publication table: structure coefficients",
                     "Publication table: factor correlations"]
    tabs = RV.publication_tables(res)
    P = np.array([r[1:4] for r in tabs[0].rows], float)
    S = np.array([r[1:4] for r in tabs[1].rows], float)
    Phi = np.array([r[1:4] for r in tabs[2].rows], float)
    h2 = np.array([r[4] for r in tabs[0].rows], float)
    np.testing.assert_allclose(S, P @ Phi, atol=1e-12)
    np.testing.assert_allclose(h2, np.einsum("ij,jk,ik->i", P, Phi, P), atol=1e-12)
    np.testing.assert_allclose([r[5] for r in tabs[0].rows], 1 - h2, atol=1e-12)
    stored = [r[:3] for r in next(t for t in res.tables if t.name == "Pattern loadings").rows]
    np.testing.assert_allclose(P, np.array(stored, float), atol=1e-12)
    for t in tabs:
        assert "matrix: Pearson" in t.notes and "n = 400" in t.notes
    assert "PATTERN" in tabs[0].notes and "STRUCTURE" in tabs[1].notes
    # the Word cells of the pattern table state the stored values honestly
    start = next(i for i, r in enumerate(cells) if r[:2] == ["item", "F1"])
    for row, want in zip(cells[start + 1:start + 1 + len(P)], tabs[0].rows):
        for txt, v in zip(row[1:], want[1:]):
            assert OR.number_ok(txt, v) is None, (txt, v)


@pytest.mark.r
def test_J_R_model_and_no_causal_claims(r_session, tmp_path):
    for key, needle in (("mixed_structured", "falls ~ programme + staffing"),
                        ("mlmed_moderation", "E[exhaustion | u] ="),
                        ("mlmed_mediation", "indirect = a(")):
        ds, res = run_key(key, r_session, tmp_path / key)
        _p, _f, paras, _c = _export(res, ds, tmp_path / key)
        assert needle in _section(paras, "Model"), key
        interp = _section(paras, "Interpretation")
        assert "not" in interp and ("causal" in interp or "cause" in interp), key
        assert "practical" in interp or "substantive" in interp, key


@pytest.mark.r
def test_J_R_mixed_longitudinal_has_no_false_independence_warning(r_session, tmp_path):
    """Red on the baseline (aa8e211): the Analysis Builder route stored 'rows are not independent ... use a mixed
    model' for a mixed model (framework.independence_check); green: the structured / longitudinal kinds handle
    repeated rows themselves."""
    _ds, res = run_key("mixed_longitudinal", r_session, tmp_path)
    assert not any("are not independent" in m for m in res.messages)


def test_J_R_pooled_mi_reports_state_m_methods_and_pooling_rule(tmp_path, qtbot):
    """A pooled MI result (inherited kind mi_pooled) states m (and the planned m), the imputation methods and the
    pooling rule in the Word report and in the PDF / on-screen HTML, read from its SEALED record only."""
    from docx import Document
    from PySide6.QtGui import QTextDocument

    from statexplore.core.schema import AnalysisResult, EngineInfo, Status
    from statexplore.export.exporters import write_docx
    from statexplore.gui.result_view import build_html

    sealed = {"m": 5, "identity": {"m_planned": 5, "method_summary": "y: pmm, x: norm"},
              "df_convention": "Barnard-Rubin", "pooling_version": "sx-mi-pooling/1"}
    res = AnalysisResult("mi_pooled", "Pooled MI: lm (MI-R01, m = 5)", EngineInfo("R", "R 4.6.2"), "", {},
                         Status.OK, 100, values={"mi_pooled": sealed})
    write_docx([res], {}, tmp_path / "r.docx")
    text = "\n".join(p.text for p in Document(str(tmp_path / "r.docx")).paragraphs)
    html = build_html(QTextDocument(), res, {})
    for t in (text, html):
        assert "m = 5 completed data sets" in t and "y: pmm, x: norm" in t and "Rubin" in t and "Barnard-Rubin" in t
    # no MI line for other kinds
    other = AnalysisResult("describe", "d", EngineInfo("R", "R"), "", {}, Status.OK, 3)
    write_docx([other], {}, tmp_path / "o.docx")
    assert "completed data sets" not in "\n".join(p.text for p in Document(str(tmp_path / "o.docx")).paragraphs)
