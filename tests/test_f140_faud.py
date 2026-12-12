"""v1.4.0 final, corrections of the independent phase-1 audit of 5c08d39 (FAUD-01..04, FAUD-12 P4 lost wake-up).

- FAUD-01 (P3): the F140-OD-02 notice flagged CORRECT current lm interpretations when a predictor's display name looks
  like a call ('height(cm)'): basis rows must come from the model's own term structure, as in the writer.
- FAUD-02 (P3): the alias legend could state a wrong mapping (a variable NAME of alias form, DHS-style 'v012') or a
  cut-off level ('10:00' -> '10'): levels are no longer restated; alias-shaped names make the legend list the recorded
  map without resolving.
- FAUD-03 / FAUD-04 (P4): damaged records must never make the display or an export fail.
Synthetic data only.
"""
from __future__ import annotations

import copy
import os
import shutil
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table  # noqa: E402
from statexplore.discovery import validate as V  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
HIST_VAL = FIX / "f140_val" / "f140_beta3_validation.sxp"


def _lm(labels, text, design=None):
    vals = {"interpretation": text}
    if design is not None:
        vals["plot_data"] = {"design": {"status": "ok", "term_labels": [t[0] if len(t) == 1 else ":".join(t)
                                                                         for t in design],
                                        "term_vars": design}}
    return AnalysisResult(kind="lm", title="t", engine=EngineInfo("R", "R"), script="", status=Status.OK, inputs={},
                          tables=[Table("Coefficients", ["term", "estimate", "p"], [[lab, 0.1, 0.5] for lab in labels])],
                          values=vals)


# ==== FAUD-01 ==========================================================================================================
def test_faud_01_call_shaped_display_name_with_stored_structure_is_not_flagged():
    """A predictor whose display name is 'height(cm)' is an ordinary column in R's term structure (alias v002): the
    corrected writer says 'per unit' without exceptions, and the notice must not contradict it. Positive control: a
    real spline term in the stored structure is still flagged."""
    from statexplore.analysis.interpret import historical_interpretation_notice

    text = "Predictors ... Coefficients are in the outcome's units per unit of the predictor (a factor level: ...)."
    assert historical_interpretation_notice(_lm(["(Intercept)", "height(cm)", "x"], text, [["v002"], ["v003"]])) == ""
    assert historical_interpretation_notice(_lm(["(Intercept)", "log(income)"], text, [["v002"]])) == ""
    spline = _lm(["(Intercept)", "splines::ns(x, df = 2)1", "splines::ns(x, df = 2)2"], text,
                 [["splines::ns(v002, df = 2)"]])
    # v1.5 (A07, F140-OD-01): basis rows are identified only from a design that reproduces R's design columns (the
    # full record R writes: variables, types, levels, coding, model.matrix column names)
    spline.values["plot_data"]["design"].update(
        variables=["v002"], types=["numeric"], levels=[[]], term_coding=[[1]], intercept=1, contrasts={},
        X_names=["(Intercept)", "splines::ns(v002, df = 2)1", "splines::ns(v002, df = 2)2"])
    spline.inputs = {"variables": {"nonlinear": [{"name": "x", "alias": "v002"}]}}
    assert "splines::ns(x, df = 2)" in historical_interpretation_notice(spline)


@pytest.mark.r
def test_faud_01_current_lm_with_call_shaped_name_gets_no_notice(r_session, tmp_path):
    """Real fit: columns 'height(cm)' and 'log(income)' in an ordinary lm. The current interpretation and the notice
    agree (no notice); the stored structure is R's own (alias variables, no call)."""
    import numpy as np
    import pandas as pd

    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.analysis.interpret import stored_interpretation_notes
    from statexplore.core.importers import import_file

    rng = np.random.default_rng(1401)
    df = pd.DataFrame({"height(cm)": rng.normal(170, 10, 80).round(2), "log(income)": rng.normal(10, 1, 80).round(3)})
    df["y"] = (0.05 * df["height(cm)"] + 0.4 * df["log(income)"] + rng.normal(size=80)).round(3)
    p = tmp_path / "names.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("height(cm)", "log(income)", "y"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    res, _ = run_analysis(r_session, ds, BY_KEY["lm"], {"dependent": ["y"], "predictors": ["height(cm)", "log(income)"]},
                          {})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    text = res.values["interpretation"]
    assert "per unit of the predictor" in text and "the exceptions are the coefficients of" not in text, text
    assert stored_interpretation_notes(res) == []


# ==== FAUD-02 ==========================================================================================================
def _hist(tmp_path):
    p = tmp_path / HIST_VAL.name
    shutil.copyfile(HIST_VAL, p)
    return Project.open(p).searches[0].validation_runs[0]


def test_faud_02_legend_names_variables_only_and_never_restates_a_level(tmp_path):
    v = _hist(tmp_path)
    before = copy.deepcopy(v)
    note = V.historical_label_notes(v)[0]
    assert "Alias legend (from the alias map recorded with this validation): v002 = x; v003 = g." in note, note
    assert "followed by one of its factor levels" in note and "level 3" not in note and "level 2" not in note
    assert v == before


def test_faud_02_alias_shaped_variable_names_are_not_resolved(tmp_path):
    """A recorded variable NAME of alias form (DHS-style 'v003'): shown labels are ambiguous, so the map is listed and
    no token is resolved."""
    v = _hist(tmp_path)
    script = v["reproduce_script"]
    line = next(ln for ln in script.splitlines() if ln.startswith("sx_alias <- "))
    w = dict(v, reproduce_script=script.replace(line, 'sx_alias <- c(v001 = "y", v002 = "v003", v003 = "g")'))
    note = V.historical_label_notes(w)[0]
    assert "ambiguous" in note and "Alias legend" not in note
    assert "Alias map recorded with this validation: v001 = y; v002 = v003; v003 = g." in note


def test_faud_02_level_with_colon_is_not_cut_into_a_wrong_level(tmp_path):
    v = _hist(tmp_path)
    w = copy.deepcopy(v)
    for r in w["stability"]:
        r["coefficient"] = "x:v00310:00"          # alias v003 + level '10:00' (beta.3 relabelling shape)
    note = V.historical_label_notes(w)[0]
    assert "level 10" not in note and "v003 = g" in note


# ==== FAUD-03 / FAUD-04 ================================================================================================
@pytest.mark.parametrize("rows", [[[]], [None], [["x"]], [[None, 1, 2]]])
def test_faud_03_damaged_coefficient_table_never_breaks_the_display(rows):
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication

    from statexplore.analysis.interpret import stored_interpretation_notes
    from statexplore.gui.result_view import build_html

    QApplication.instance() or QApplication([])
    r = _lm(["x"], "x. The model contains interactions, so ...")
    r.tables = [Table("Coefficients", ["term", "estimate", "p"], rows)]
    assert isinstance(stored_interpretation_notes(r), list)
    if rows != [None]:          # a None ROW also breaks the inherited table renderer (result_view, as in fe5f5a8)
        assert "Interpretation." in build_html(QTextDocument(), r, {})


@pytest.mark.parametrize("script", [None, 12, b"bytes", ["sx_alias <- c()"]])
def test_faud_04_damaged_reproduce_script_never_breaks_the_panel_note(tmp_path, script):
    v = _hist(tmp_path)
    notes = V.historical_label_notes(dict(v, reproduce_script=script))
    assert len(notes) == 1 and "No alias map was recorded" in notes[0]
    assert isinstance(V.historical_label_notes(dict(v, stability=None, bootstrap=None)), list)   # damaged: no crash
