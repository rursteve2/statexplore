"""v1.5.1 fixes from the independent diff review / findings-closure audit of candidate 86f4f34 (SX151-FIX2-*).

Oracles are independent of the code under test: exact decimal arithmetic of the level (Decimal), the decision relation
of the unrounded p against alpha, a genuine StatExplore 1.5.0 sealed record (fixture fix2_hist_alt, produced by the
v1.5.0 source) with the symmetry of the t reference (one-sided p = two-sided p / 2), the production option defaults
read from the analysis definition, fresh Rscript output for the generated educational code, and the storage types of
the synthetic data.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
from statexplore.mi import pooling as P
from statexplore.mi import records
from statexplore.mi import routes as R

FIX = Path(__file__).parent / "fixtures" / "v151" / "fix2_hist_alt"
RSCRIPT = r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe"


def _pct(level: str) -> str:
    """Independent oracle: the level as an exact decimal percentage ('0.975' -> '97.5%')."""
    v = (Decimal(level) * 100).normalize()
    return f"{v:f}%"


def _mt_record(mt: dict, key: str, level: float = 0.95) -> dict:
    return {"schema": R.RESULT_SCHEMA, "production_key": key, "m": 5, "status": "ok", "level": level,
            "terms": [], "margin_test": mt}


def _noninf(alpha: str, p: float = 0.01) -> dict:
    a = float(alpha)
    return {"status": "ok", "test": "noninferiority", "margin": -1.0, "direction": "higher_better", "alpha": a,
            "log_p": math.log(p), "p": p, "bound_level": 1 - a, "decision_bound": 0.25, "noninferior": p < a,
            "result": "reject" if p < a else "not_rejected", "decision": "x"}


def _tost(alpha: str, pl: float = 0.01, pu: float = 0.02) -> dict:
    a = float(alpha)
    return {"status": "ok", "test": "TOST", "lower_margin": -1.0, "upper_margin": 1.0, "alpha": a,
            "log_p_lower": math.log(pl), "log_p_upper": math.log(pu), "p_lower": pl, "p_upper": pu,
            "p_tost": max(pl, pu), "ci_level": 1 - 2 * a, "ci_low": -0.5, "ci_high": 0.5, "lower_test": "reject",
            "upper_test": "reject", "equivalent": True, "decision": "x"}


# ------------------------------------------------------------------------------------------- F4: exact level labels
@pytest.mark.parametrize("alpha", ["0.025", "0.005", "0.05", "0.01", "0.001", "0.1"])
def test_SX151_FIX2_F4_noninferiority_bound_header_states_exact_level(alpha):
    cols = records.display(_mt_record(_noninf(alpha), "noninferiority"))["margin_test"]["columns"]
    want = _pct(str(Decimal(1) - Decimal(alpha)))
    assert cols[5] == f"{want} one-sided lower bound", (alpha, cols[5])


@pytest.mark.parametrize("alpha", ["0.0125", "0.001", "0.025", "0.05", "0.005"])
def test_SX151_FIX2_F4_tost_ci_header_states_exact_level(alpha):
    cols = records.display(_mt_record(_tost(alpha), "equivalence_tost"))["margin_test"]["columns"]
    want = _pct(str(Decimal(1) - 2 * Decimal(alpha)))
    assert cols[7] == f"{want} CI (1 - 2 alpha)", (alpha, cols[7])


@pytest.mark.parametrize("level", ["0.975", "0.995", "0.95", "0.9", "0.999"])
def test_SX151_FIX2_F4_pooled_ci_header_and_route_note_agree(level):
    rec = {"schema": R.RESULT_SCHEMA, "production_key": "t_one_sample", "m": 5, "status": "ok", "level": float(level),
           "terms": [{"term": "mean", "status": "ok", "qbar": 1.0, "se": 0.1, "ci_low": 0.8, "ci_high": 1.2,
                      "df": 30.0, "fmi": 0.1, "p": 0.01, "log_p": math.log(0.01), "ubar": 0.01, "b": 0.001,
                      "t": 0.0112, "riv": 0.1, "lambda": 0.1}]}
    want = _pct(level)
    assert records.display(rec)["pooled"]["columns"][3] == f"{want} CI"
    assert f"one-sided {want} lower confidence bound" in R.interval_label("greater", float(level))


def test_SX151_FIX2_F4_sim11_level_label_sibling_exact():
    from statexplore.teaching_library import simulate

    for alpha in ("0.0125", "0.05", "0.001", "0.2"):
        assert simulate.level_text(1 - 2 * float(alpha)) == _pct(str(Decimal(1) - 2 * Decimal(alpha)))


# ----------------------------------------------------------------- F2: margin-test p never rounded onto the alpha
@pytest.mark.parametrize("p", [0.02499996, 0.02500004, 0.0249996, 0.0250004])
def test_SX151_FIX2_F2_noninferiority_p_text_keeps_side_of_alpha(p):
    rows = records.display(_mt_record(_noninf("0.025", p), "noninferiority"))["margin_test"]["rows"]
    shown = float(rows[0][4])
    assert (shown < 0.025) == (p < 0.025) and (shown > 0.025) == (p > 0.025), (p, rows[0][4])


@pytest.mark.parametrize("pl,pu", [(0.02499996, 0.001), (0.001, 0.02500004)])
def test_SX151_FIX2_F2_tost_p_texts_keep_side_of_alpha(pl, pu):
    row = records.display(_mt_record(_tost("0.025", pl, pu), "equivalence_tost"))["margin_test"]["rows"][0]
    for txt, p in ((row[4], pl), (row[5], pu), (row[6], max(pl, pu))):
        shown = float(txt.lstrip("<> "))
        assert (shown < 0.025) == (p < 0.025) and (shown > 0.025) == (p > 0.025), (p, txt)


# --------------------------------------------------- F7: v1.5.0 one-sided records: read-time notice, values unchanged
def _v150_record() -> dict:
    return json.loads((FIX / "record_v150.json").read_text(encoding="utf-8"))


def test_SX151_FIX2_F7_v150_one_sided_record_gets_read_time_notice_values_unchanged():
    raw = _v150_record()
    assert raw["routes_version"] == "v1.5.0-pool-1" and raw.get("alternative") is None
    rec = records.verify(raw)                                   # digest intact: the stored record is not edited
    d = records.display(rec)
    notes = [n for n in d["notes"] if "1.5.0" in n and "one-sided" in n]
    assert len(notes) == 1 and "'greater'" in notes[0] and "TWO-SIDED" in notes[0]
    assert rec["terms"][0]["p"] == raw["terms"][0]["p"] == 0.1776833325334735      # stored value, as stored
    assert "routes v1.5.0-pool-1" in d["provenance"]


def test_SX151_FIX2_F7_new_records_carry_a_distinct_routes_version_and_one_sided_p():
    assert R.ROUTES_VERSION != "v1.5.0-pool-1"
    old = _v150_record()
    q = [0.9, 1.3, 1.1, 0.7, 1.25]
    u = [0.40, 0.42, 0.39, 0.45, 0.41]
    raw = pd.DataFrame({"y": [3., 4, 5, 6, 7, 2, 3, 4, 5, np.nan, 6, 7], "g": ["A"] * 6 + ["B"] * 6})
    ds = Dataset(raw, [VariableMeta("y", make_alias(0), Storage.NUMERIC, Measure.CONTINUOUS),
                       VariableMeta("g", make_alias(1), Storage.STRING, Measure.NOMINAL)],
                 SourceInfo(path="synthetic.csv", format="csv"))
    fits = [{"status": "ok", "rows": list(map(str, range(12))), "n": 12, "est": [a], "V": [[b]], "df_com": 10,
             "levels": {"g": ["A", "B"]}} for a, b in zip(q, u)]
    spec = R.MIAnalysisSpec("t_independent", {"dependent": ["y"], "group": ["g"]}, {"alternative": "greater"})
    new = records.seal(R.assemble(ds, spec, R.route_for("t_independent"), {"fits": fits}, R.SetIdentity(), 5,
                                  df_rule=R._df_rule(spec)))
    assert new["routes_version"] == R.ROUTES_VERSION and new["alternative"] == "greater"
    # oracle: the t reference is symmetric and qbar > 0, so the one-sided p is exactly half the two-sided p stored
    # by v1.5.0 for the same fits
    assert new["terms"][0]["p"] == pytest.approx(old["terms"][0]["p"] / 2, rel=1e-12)
    assert not [n for n in records.display(new)["notes"] if "Read-time notice" in n]


def test_SX151_FIX2_F7_v150_two_sided_record_has_no_notice():
    rec = _v150_record()
    rec["spec"]["options"] = {}
    rec.pop("record_digest")
    assert not [n for n in records.display(records.seal(rec))["notes"] if "Read-time notice" in n]


# ------------------------------------------------------------- F-3: one-sided interval brackets open at infinity
def test_SX151_FIX2_AF3_one_sided_interval_open_bracket_at_infinity():
    for alt, lo, hi, first, last in (("greater", 0.8, math.inf, "[", ")"), ("less", -math.inf, 1.2, "(", "]")):
        rec = {"schema": R.RESULT_SCHEMA, "production_key": "t_one_sample", "m": 5, "status": "ok", "level": 0.95,
               "alternative": alt,
               "terms": [{"term": "mean", "status": "ok", "qbar": 1.0, "se": 0.1, "ci_low": lo, "ci_high": hi,
                          "df": 30.0, "fmi": 0.1, "p": 0.01, "log_p": math.log(0.01), "ubar": 0.01, "b": 0.001,
                          "t": 0.0112, "riv": 0.1, "lambda": 0.1}]}
        cell = records.display(records.seal(rec))["pooled"]["rows"][0][3]
        assert cell[0] == first and cell[-1] == last and "∞" in cell, (alt, cell)


# --------------------------------------------- F-2 (closure): an omitted margin option uses the production default
def _pool():
    return P.pool_scalar([0.9, 1.3, 1.1, 0.7, 1.25], [0.40, 0.42, 0.39, 0.45, 0.41], 10.0)


def _default(key: str, opt: str):
    from statexplore.analysis.builders import SPECS

    return next(o.default for o in next(s for s in SPECS if s.key == key).options if o.key == opt)


def test_SX151_FIX2_AF2_tost_omitted_lower_margin_uses_production_default():
    s = _pool()
    got = R.margin_test(R.MIAnalysisSpec("equivalence_tost", {}, {"design": "welch", "upper": 1.0}), s)
    want = R.margin_test(R.MIAnalysisSpec("equivalence_tost", {}, {"design": "welch", "upper": 1.0,
                                                                   "lower": _default("equivalence_tost", "lower"),
                                                                   "alpha": _default("equivalence_tost", "alpha")}), s)
    assert got == want and got["lower_margin"] == 0.0


def test_SX151_FIX2_AF2_noninferiority_omitted_margin_and_direction_are_typed():
    s = _pool()
    # the omitted margin takes the production default (0.0), which production prepare() refuses as invalid_margin;
    # the pooled test now refuses it the same way (review D3; was "ok" with margin 0 in 9287574)
    assert _default("noninferiority", "margin") == 0.0
    got = R.margin_test(R.MIAnalysisSpec("noninferiority", {}, {"direction": "higher_better"}), s)
    assert got["status"] == "invalid" and got["reason"] == "invalid_margin"
    got = R.margin_test(R.MIAnalysisSpec("noninferiority", {}, {"direction": "higher_better", "margin": -1.0}), s)
    assert got["status"] == "ok" and got["margin"] == -1.0 and got["alpha"] == _default("noninferiority", "alpha")
    got = R.margin_test(R.MIAnalysisSpec("noninferiority", {}, {"margin": -1.0}), s)
    assert got["status"] == "invalid" and got["reason"] == "direction"     # never a silent 'higher is better'


# ------------------------------------------------------------- F6: user parameters quoted without binary noise
def test_SX151_FIX2_F6_alternative_note_quotes_parameters_as_entered():
    spec = R.MIAnalysisSpec("t_one_sample", {}, {"mu": 0.1 + 0.2, "alternative": "greater"})
    note = R._alternative_note(spec, "greater")
    assert "mean > 0.3)" in note and "0.30000000000000004" not in note
    spec = R.MIAnalysisSpec("prop_one", {}, {"p0": 0.1 + 0.2, "alternative": "less"})
    assert "p0 = 0.3 " in R._alternative_note(spec, "less")


def test_SX151_FIX2_F6_sim10_notes_quote_parameters_as_entered():
    from statexplore.teaching_library import simulate

    notes = " ".join(simulate.sim10_notes("MAR", 0.1 + 0.2, 0.7, 0.1 + 0.2))
    assert "rho = 0.3 " in notes and "delta = 0.3 " in notes and "0.30000000000000004" not in notes


# ---------------------------------------------------- F-8 (closure): one-arm plan table column names (fresh R)
@pytest.mark.skipif(not os.path.exists(RSCRIPT), reason="R 4.6.2 not installed")
@pytest.mark.parametrize("kw", [dict(design="correlation", effect=0.3, attrition=0.2),
                                dict(design="regression_overall", effect=0.15, k=3, attrition=0.1),
                                dict(design="chi_square", effect=0.3, u=3, attrition=0.07, cluster_size=20, icc=0.05),
                                dict(design="one_t", effect=0.5, attrition=0.3)])
def test_SX151_FIX2_AF8_one_arm_plan_table_columns_are_distinct_in_R(tmp_path, kw):
    from statexplore.design.power import DesignSpec, report
    from statexplore.export.edu_code import for_result

    edu = for_result(None, design=report(DesignSpec(**kw)))
    f = tmp_path / "plan.R"
    f.write_text(edu.code + '\ncat("SXCOLS", colnames(plan_at(n)), "\\n")\n', encoding="utf-8")
    out = subprocess.run([RSCRIPT, "--vanilla", str(f)], capture_output=True, text=True, timeout=120, cwd=tmp_path)
    assert out.returncode == 0, out.stderr[-500:]
    cols = next(ln.split()[1:] for ln in out.stdout.splitlines() if ln.startswith("SXCOLS"))
    assert cols == ["participants", "total"], cols


# -------------------------------------- F-6 (closure): a declared code that cannot match is reported, not silent
def _ds():
    raw = pd.DataFrame({"x": [1.0, 99.0, 3.0, 4.0], "c": ["a", "99", "b", "a"]})
    return Dataset(raw, [VariableMeta("x", make_alias(0), Storage.NUMERIC, Measure.CONTINUOUS),
                         VariableMeta("c", make_alias(1), Storage.STRING, Measure.NOMINAL)],
                   SourceInfo(path="synthetic.csv", format="csv"))


def test_SX151_FIX2_AF6_wrong_type_declared_code_is_warned_semantics_unchanged():
    from statexplore.mi import missingness as M

    ds = _ds()
    bad = M.MissingSpec.make(declared={"c": [99.0], "x": ["99"]})
    good = M.MissingSpec.make(declared={"c": ["99"], "x": [99.0]})
    w = M.code_type_warnings(ds, bad)
    assert len(w) == 2 and any(s.startswith("c:") and "stored as text" in s for s in w) \
        and any(s.startswith("x:") and "is numeric" in s for s in w)
    assert M.code_type_warnings(ds, good) == []
    # semantics unchanged (storage-typed identity, SX150-AUD-005): the wrong-type codes match no cell
    ov_bad = M.overview(M.freeze_view(ds, ["x", "c"], bad)).to_dict()
    assert [r["declared"] for r in ov_bad["variables"]] == [0, 0]
    ov_good = M.overview(M.freeze_view(ds, ["x", "c"], good)).to_dict()
    assert [r["declared"] for r in ov_good["variables"]] == [1, 1]


# ================================================ review of d3913fe (fresh-context reviewer, D-ids), SX151-MI-D7 / -C2 /
# -C6 / SX151-FMT-D6 follow-ups. Oracles: the genuine v1.5.0 sealed record (fixture fix2_hist_alt) and its stored
# bytes, production prepare()'s own refusals (analysis/margin.py validation), the storage types of synthetic data
# checked against the real matcher, and exact decimal percentages.
from statexplore.core.schema import AnalysisResult, EngineInfo, Status  # noqa: E402


def _stored_pooled(rec: dict) -> AnalysisResult:
    """A STORED pooled AnalysisResult as StatExplore 1.5.0 saved it: tables / messages rendered at store time."""
    return AnalysisResult(kind="mi_pooled", title="Pooled MI: t_independent (stored by 1.5.0)",
                          engine=EngineInfo("R", "R"), script="", inputs={}, status=Status.OK,
                          values={"mi_pooled": rec}, messages=["stored message"])


def test_SX151_FIX2_D1_v150_notice_reaches_every_read_time_surface(tmp_path):
    from statexplore.export import exporters as X
    from statexplore.gui.result_view import build_html
    from statexplore.mi.results import read_time_notices
    from statexplore.teaching_library import render as TR

    raw = _v150_record()
    res = _stored_pooled(raw)
    before = json.dumps(res.to_dict(), sort_keys=True, default=str)
    notes = read_time_notices(res)
    assert len(notes) == 1 and "1.5.0" in notes[0] and "'greater'" in notes[0] and "TWO-SIDED" in notes[0]
    rows = X._summary_rows(res)                                          # Excel summary sheet
    assert ("Read-time notice", notes[0]) in rows
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    html_text = build_html(QTextDocument(), res, {}, width=600)          # screen view and PDF (same HTML)
    import html as H
    assert H.escape(notes[0]) in html_text
    docx = tmp_path / "r.docx"                                           # Word report
    X.write_docx([res], {}, docx)
    from docx import Document
    assert any(notes[0] in p.text for p in Document(str(docx)).paragraphs)
    assert notes[0] in TR.result_report(res, "general")                  # teaching report text
    # the stored result, record and its digest are unchanged
    assert json.dumps(res.to_dict(), sort_keys=True, default=str) == before
    assert records.verify(res.values["mi_pooled"]) == raw


def test_SX151_FIX2_D1_v151_and_other_results_get_no_notice():
    from statexplore.mi.results import read_time_notices

    rec = _v150_record()
    rec["routes_version"] = R.ROUTES_VERSION
    assert read_time_notices(_stored_pooled(rec)) == []
    other = AnalysisResult(kind="describe", title="d", engine=EngineInfo("R", "R"), script="", inputs={},
                           values={"mi_pooled": _v150_record()})
    assert read_time_notices(other) == []


@pytest.mark.parametrize("mutate", ["refused", "no_ok_terms", "lm_key", "spec_string", "options_list"])
def test_SX151_FIX2_D2_notice_only_where_a_two_sided_p_is_shown_for_an_alternative_analysis(mutate):
    rec = _v150_record()
    rec.pop("record_digest")
    if mutate == "refused":
        rec.update(status="refused", terms=[])
    elif mutate == "no_ok_terms":
        rec["terms"] = [{**rec["terms"][0], "status": "nonestimable"}]
    elif mutate == "lm_key":
        rec["production_key"] = "lm"
    elif mutate == "spec_string":
        rec["spec"] = "t_independent"
    else:
        rec["spec"] = {**rec["spec"], "options": ["greater"]}
    assert records.historical_notices(rec) == []
    d = records.display(rec)                                   # a malformed spec never breaks the display
    assert not [n for n in d["notes"] if "Read-time notice" in n]


def test_SX151_FIX2_D2_alternative_keys_match_the_routes():
    assert tuple(records.V150_ALT_KEYS) == tuple(R._ALT_KEYS)


@pytest.mark.parametrize("key,opts,reason", [
    ("noninferiority", {"design": "welch", "margin": -1.0, "alpha": 0.025}, "direction"),
    ("noninferiority", {"direction": "lower_better"}, "invalid_margin"),
    ("noninferiority", {"direction": "higher_better"}, "invalid_margin"),
    ("noninferiority", {"direction": "higher_better", "margin": -1.0, "alpha": 0.3}, "analysis_input"),
    ("noninferiority", {"direction": "higher_better", "margin": "a"}, "analysis_input"),
    ("equivalence_tost", {}, "invalid_margin"),
    ("equivalence_tost", {"lower": 1.0, "upper": -1.0}, "invalid_margin"),
    ("equivalence_tost", {"lower": -1.0, "upper": 1.0, "alpha": 0.0001}, "analysis_input"),
    ("not_an_analysis", {}, "analysis_input"),
])
def test_SX151_FIX2_D3_margin_test_refuses_what_production_prepare_refuses(key, opts, reason):
    got = R.margin_test(R.MIAnalysisSpec(key, {}, opts), _pool())
    assert got["status"] == "invalid" and got["reason"] == reason and got.get("message")


def test_SX151_FIX2_D3_production_prepare_refuses_the_same_margin_inputs():
    """Oracle: the production analysis' own validation refuses the inputs the pooled test now refuses."""
    from statexplore.analysis.builders import SPECS
    from statexplore.analysis.framework import AnalysisInputError

    spec = next(s for s in SPECS if s.key == "noninferiority")
    raw = pd.DataFrame({"y": [1.0, 2, 3, 4, 5, 6], "g": ["A", "A", "A", "B", "B", "B"]})
    ds = Dataset(raw, [VariableMeta("y", make_alias(0), Storage.NUMERIC, Measure.CONTINUOUS),
                       VariableMeta("g", make_alias(1), Storage.STRING, Measure.NOMINAL)],
                 SourceInfo(path="synthetic.csv", format="csv"))
    for opts in ({"design": "welch", "margin": -1.0, "direction": "unstated"},
                 {"design": "welch", "margin": 0.0, "direction": "higher_better"}):
        with pytest.raises(AnalysisInputError):
            spec.check(ds, {"dependent": ["y"], "group": ["g"]}, {**{o.key: o.default for o in spec.options}, **opts})


def test_SX151_FIX2_D3_invalid_margin_test_makes_the_record_invalid():
    q = [0.9, 1.3, 1.1, 0.7, 1.25]
    u = [0.40, 0.42, 0.39, 0.45, 0.41]
    raw = pd.DataFrame({"y": [3., 4, 5, 6, 7, 2, 3, 4, 5, np.nan, 6, 7], "g": ["A"] * 6 + ["B"] * 6})
    ds = Dataset(raw, [VariableMeta("y", make_alias(0), Storage.NUMERIC, Measure.CONTINUOUS),
                       VariableMeta("g", make_alias(1), Storage.STRING, Measure.NOMINAL)],
                 SourceInfo(path="synthetic.csv", format="csv"))
    fits = [{"status": "ok", "rows": list(map(str, range(12))), "n": 12, "est": [a], "V": [[b]], "df_com": 10,
             "levels": {"g": ["A", "B"]}} for a, b in zip(q, u)]
    spec = R.MIAnalysisSpec("noninferiority", {"dependent": ["y"], "group": ["g"]},
                            {"design": "welch", "margin": -1.0, "alpha": 0.025})
    rec = R.assemble(ds, spec, R.route_for("noninferiority"), {"fits": fits}, R.SetIdentity(), 5,
                     df_rule=R._df_rule(spec))
    assert rec["status"] == "invalid" and rec["reason"] == "direction" and rec["message"]
    spec_ok = R.MIAnalysisSpec("noninferiority", {"dependent": ["y"], "group": ["g"]},
                               {"design": "welch", "margin": -1.0, "alpha": 0.025, "direction": "higher_better"})
    ok = R.assemble(ds, spec_ok, R.route_for("noninferiority"), {"fits": fits}, R.SetIdentity(), 5,
                    df_rule=R._df_rule(spec_ok))
    assert ok["status"] in ("ok", "warning") and ok["margin_test"]["status"] == "ok"       # positive control


def _typed_ds():
    raw = pd.DataFrame({"num": [1.0, 99.0, 3.0], "txt": ["a", "99", "b"],
                        "dt": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
                        "cat_t": pd.Categorical(["a", "99", "b"]), "cat_n": pd.Categorical([1, 99, 3])})
    meta = [VariableMeta(c, make_alias(i), Storage.NUMERIC if c == "num" else Storage.STRING, Measure.NOMINAL)
            for i, c in enumerate(raw)]
    return Dataset(raw, meta, SourceInfo(path="synthetic.csv", format="csv"))


@pytest.mark.parametrize("var,code,want", [
    ("num", "99", "is numeric"), ("num", 99.0, None),
    ("txt", 99.0, "stored as text"), ("txt", "99", None),
    ("cat_t", 99.0, "text categories"), ("cat_t", "99", None),
    ("cat_n", 99.0, "categories are numbers"), ("cat_n", "99", "categories are numbers"),
    ("dt", "2020-01-01", "date/time"), ("dt", 1.0, "date/time"),
])
def test_SX151_FIX2_D4_warning_by_storage_type_agrees_with_the_matcher(var, code, want):
    from statexplore.mi import missingness as M

    ds = _typed_ds()
    w = M.code_type_warnings(ds, M.MissingSpec.make(declared={var: [code]}))
    matched = bool(M._same(ds.column(var), (code,)).any())     # the real matcher; the data contain the code's value
    if want is None:
        assert w == [] and matched
    else:
        assert len(w) == 1 and want in w[0] and not matched     # never warns while a cell actually matches


def test_SX151_FIX2_D5_freeze_warnings_are_plain_text_and_capped():
    from PySide6.QtCore import Qt
    from statexplore.gui.pages import missing_data as MD

    assert MD.WARN_CAP >= 1
    src = Path(MD.__file__).read_text(encoding="utf-8")
    assert "self.status.setTextFormat(Qt.PlainText)" in src and "warn[:WARN_CAP]" in src
    assert Qt.PlainText is not None


@pytest.mark.parametrize("level", ["0.95", "0.975", "0.999", "0.5", "0.123456"])
def test_SX151_FIX2_D6_fmt_level_exact(level):
    from statexplore.core import numfmt

    assert numfmt.fmt_level(float(level)) == _pct(level)


def test_SX151_FIX2_D6_fmt_level_never_100_below_one_and_specials():
    from statexplore.core import numfmt

    for x in (1 - 1e-13, 1 - 1e-15, 0.9999999999999999):
        assert numfmt.fmt_level(x) != "100%" and Decimal(numfmt.fmt_level(x)[:-1]) < 100
    assert numfmt.fmt_level(1.0) == "100%"
    assert numfmt.fmt_level(float("nan")) == numfmt.NONESTIMABLE and numfmt.fmt_level(None) == numfmt.MISSING
    assert numfmt.fmt_param(-0.0) == "0" and numfmt.fmt_param(0.0) == "0"


def test_SX151_FIX2_D7_group_comparison_ci_header_uses_fmt_level():
    from statexplore.gui.pages import missing_data as MD

    src = Path(MD.__file__).read_text(encoding="utf-8")
    assert "int(round(100 * float(gc['conf'].iloc[0])))" not in src and "fmt_level(float(gc['conf'].iloc[0]))" in src
