"""v1.4.0 final, owner decision F140-OD-02 (2026-12-11): display-time correction notice for historical incorrect
interpretations, and an alias legend for historical validation labels. Original stored records are preserved.

- Interpretations stored by 1.4.0-beta.3 and earlier could say "The model contains interactions" for an additive model
  (a ':' in a coefficient label: splines::ns, a level such as 10:00) and call spline / polynomial basis coefficients
  effects "per unit of the predictor" (B3-MAN-02). The corrected code never writes either; stored text is kept and a
  correction notice is shown next to it (screen / PDF, Excel, Word).
- Validation records of 1.3.6 .. beta.3 (record schema < 4) show internal aliases (v002, v0033) in their coefficient
  labels (F140-OBS-06). The Validation panel and the export README add a notice and a legend from the alias map recorded
  with the validation itself.

Fixtures: genuine beta.3 projects (tests/fixtures/f140_od02, f140_val; PROVENANCE.txt). Synthetic data only.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from statexplore.core.project import Project  # noqa: E402
from statexplore.core.schema import Status  # noqa: E402
from statexplore.discovery import validate as V  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
SPLINE = FIX / "f140_od02" / "beta3_od02_spline.sxp"
SLOT = FIX / "f140_od02" / "beta3_od02_slot.sxp"
SHA = {SPLINE: "081d18c93dc0deb9167d723fddf1486df3acd30f2b5aabbb778c3dc0aaebae7c",
       SLOT: "51c0c3ec5b891d4b0b2f224d0151a728620761c3a9b59e3444e03ca010faf2c3"}
HIST_VAL = FIX / "f140_val" / "f140_beta3_validation.sxp"
INTER = "The model contains interactions"
MARK = "B3-MAN-02"
# result id -> (false interaction sentence, per-unit wording on basis rows) as stored by beta.3
EXPECTED = {"9e6b9aa43a55": (True, True),       # lm y ~ g + splines::ns(x, df = 2)
            "82cbe2dfd028": (True, False),      # additive lm, slot levels 10:00 / 11:30
            "0734ac0cd38c": (True, False),      # additive logistic
            "f9c9a5f3e0e4": (True, False),      # lme4 mixed, slot without interaction
            "c0809e7cc102": (False, False),     # control: two-way lm (genuine interaction)
            "ac2b4965d2d1": (False, False)}     # control: additive lm y ~ x + z


def _open(tmp_path: Path, src: Path) -> Project:
    p = tmp_path / src.name
    shutil.copyfile(src, p)
    return Project.open(p)


def _results(tmp_path: Path) -> dict[str, tuple[Project, object]]:
    out = {}
    for f in (SPLINE, SLOT):
        proj = _open(tmp_path, f)
        out.update({r.id: (proj, r) for r in proj.results})
    return out


# ==== interpretations: genuine beta.3 records ==========================================================================
def test_f140_od02_genuine_beta3_interpretations_get_a_correction_notice_never_a_rewrite(tmp_path):
    """Each genuine beta.3 result gets exactly the notices its own model supports; the controls (a genuine interaction,
    a plain additive model) get none. Screen / PDF (build_html), Word and Excel show the notice next to the stored
    interpretation; the record, its saved copy and the fixture bytes are unchanged."""
    from docx import Document
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication

    from statexplore.analysis.interpret import historical_interpretation_notice, stored_interpretation_notes
    from statexplore.export.exporters import write_docx, write_xlsx
    from statexplore.gui.result_view import build_html

    QApplication.instance() or QApplication([])
    for f, sha in SHA.items():
        assert hashlib.sha256(f.read_bytes()).hexdigest() == sha, f
    res = _results(tmp_path)
    assert set(res) == set(EXPECTED)
    for rid, (inter, basis) in EXPECTED.items():
        proj, r = res[rid]
        text = r.values["interpretation"]
        assert (INTER in text) is (inter or rid == "c0809e7cc102"), (rid, text)    # the beta.3 wording is real
        before = json.dumps(r.to_dict(), sort_keys=True, default=str)
        note = historical_interpretation_notice(r)
        assert ("no interaction term" in note) is inter, (rid, note)
        assert ("not effects per unit of that predictor" in note) is basis, (rid, note)
        if not (inter or basis):
            assert note == "" and stored_interpretation_notes(r) == [], rid
            assert MARK not in build_html(QTextDocument(), r, proj.artifacts)
            continue
        assert MARK in note and "kept unchanged" in note and "not affected" in note
        assert stored_interpretation_notes(r) == [note]
        html = build_html(QTextDocument(), r, proj.artifacts)
        assert MARK in html and html.index("Interpretation.") < html.index(MARK)
        write_docx([r], proj.artifacts, tmp_path / f"{rid}.docx")
        assert any(note == p.text for p in Document(str(tmp_path / f"{rid}.docx")).paragraphs)
        write_xlsx([r], tmp_path / f"{rid}.xlsx")
        cells = pd.read_excel(tmp_path / f"{rid}.xlsx", sheet_name=None, header=None)
        assert any(str(v) == note for df in cells.values() for v in df.to_numpy().ravel())
        assert json.dumps(r.to_dict(), sort_keys=True, default=str) == before, rid     # record unchanged
        assert r.values["interpretation"] == text
    # the basis rows are named from the stored labels
    assert "splines::ns(x, df = 2)" in historical_interpretation_notice(res["9e6b9aa43a55"][1])
    # save / reopen keeps the stored text (and the notice)
    proj, r = res["9e6b9aa43a55"]
    proj.save(tmp_path / "again.sxp")
    again = next(x for x in Project.open(tmp_path / "again.sxp").results if x.id == r.id)
    assert again.values["interpretation"] == r.values["interpretation"] and historical_interpretation_notice(again)
    for f, sha in SHA.items():
        assert hashlib.sha256(f.read_bytes()).hexdigest() == sha, f


def test_f140_od02_notice_is_independent_of_the_jn_disclosure():
    """Both read-time notes are collected by one function, in a fixed order; a consistent text gets none. Unit-level
    (no R): a stored text with the false sentence but whose model HAS an interaction is never flagged."""
    from statexplore.analysis.interpret import stored_interpretation_notes
    from statexplore.core.schema import AnalysisResult, EngineInfo, Table

    def res(labels, text):
        return AnalysisResult(kind="logistic", title="t", engine=EngineInfo("R", "R"), script="", status=Status.OK,
                              inputs={}, tables=[Table("Coefficients", ["term", "estimate", "p"],
                                                       [[lab, 0.1, 0.5] for lab in labels])],
                              values={"interpretation": text})
    # v1.5 (A07, F140-OD-01): the structure must come from R (stored terms), never from the displayed labels: labels
    # alone give no notice either way; the same labels with R's stored term structure are flagged
    assert stored_interpretation_notes(res(["g=b", "x"], "x. The model contains interactions, so ...")) == []
    r1 = res(["g=b", "x"], "x. The model contains interactions, so ...")
    r1.values["plot_data"] = {"status": "ok", "design": {"status": "ok", "term_labels": ["v001", "v002"],
                                                         "term_vars": [["v001"], ["v002"]]}}
    assert stored_interpretation_notes(r1) != []
    assert stored_interpretation_notes(res(["g=b", "x", "g=b:x"], "x. The model contains interactions, so ...")) == []
    # a ':' level label without stored structure counts as an interaction: never flagged (no guess)
    assert stored_interpretation_notes(res(["slot=10:00", "x"], "x. The model contains interactions, so ...")) == []
    assert stored_interpretation_notes(res(["g=b", "x"], "")) == []


@pytest.mark.r
def test_f140_od02_current_code_on_the_same_data_writes_consistent_text_and_equal_numbers(r_session, tmp_path):
    """The same analyses run by this version on the datasets embedded in the beta.3 projects: no notice is ever needed
    (the corrected wording), and the coefficient tables equal the stored beta.3 tables (the correction is
    narrative-only)."""
    from statexplore.analysis import mixed
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.analysis.interpret import stored_interpretation_notes

    def fit(ds, key, opts, **v):
        r, _ = run_analysis(r_session, ds, BY_KEY[key], {k: x if isinstance(x, list) else [x] for k, x in v.items()},
                            opts)
        assert r.status in (Status.OK, Status.WARNING), r.messages
        return r

    res = _results(tmp_path)
    sp, sl = res["9e6b9aa43a55"][0], res["82cbe2dfd028"][0]
    new = {"9e6b9aa43a55": fit(sp.dataset, "lm", {"nl_type": "spline"}, dependent="y", predictors=["g"],
                               nonlinear=["x"]),
           "82cbe2dfd028": fit(sl.dataset, "lm", {}, dependent="y", predictors=["slot", "x"]),
           "0734ac0cd38c": fit(sl.dataset, "logistic", {}, dependent="b", predictors=["slot", "x"]),
           "c0809e7cc102": fit(sl.dataset, "lm", {"interactions": "two_way"}, dependent="y",
                               predictors=["slot", "x"]),
           "ac2b4965d2d1": fit(sl.dataset, "lm", {}, dependent="y", predictors=["x", "z"])}
    m, _ = mixed.run(r_session, sl.dataset, mixed.MixedSpec(outcome="y", id="pid", time="t", predictors=["slot"],
                                                            estimator="mixed", interactions="none"))
    assert m.status in (Status.OK, Status.WARNING), m.messages
    new["f9c9a5f3e0e4"] = m
    for rid, r in new.items():
        old = res[rid][1]
        assert stored_interpretation_notes(r) == [], (rid, r.values["interpretation"])
        assert (INTER in r.values["interpretation"]) is (rid == "c0809e7cc102"), rid
        t_new, t_old = r.tables[0], old.tables[0]
        assert t_new.name == t_old.name and t_new.columns == t_old.columns
        assert [x[0] for x in t_new.rows] == [x[0] for x in t_old.rows], rid
        for a, b in zip(t_new.rows, t_old.rows):
            for x, y in zip(a[1:], b[1:]):
                if isinstance(y, float):
                    assert x == pytest.approx(y, rel=1e-9, abs=1e-12), (rid, a, b)


# ==== validation: alias legend for historical records ===================================================================
LEGEND = ("Alias legend (from the alias map recorded with this validation): v002 = x; v003 = g. A shown name that "
          "continues after an alias (v0032, v0033) is that variable followed by one of its factor levels.")


def _hist_validation(tmp_path):
    proj = _open(tmp_path, HIST_VAL)
    shutil.copyfile(FIX / "f140_val" / "f140_hist.csv", tmp_path / "f140_hist.csv")
    run = proj.searches[0]
    return proj, run, run.validation_runs[0]


def test_f140_od02_historical_validation_labels_get_a_legend_from_the_recorded_alias_map(tmp_path):
    """The genuine beta.3 validation record (schema 3) shows x:v0033 / x × v0033 / v002:v003: one notice with the
    legend resolved from its own `sx_alias` line (v003 = g; v0033 = g followed by a level). The record is unchanged."""
    _proj, _run, v = _hist_validation(tmp_path)
    before = copy.deepcopy(v)
    assert v["schema"] == 3
    notes = V.historical_label_notes(v)
    assert len(notes) == 1 and "F140-OD-02" in notes[0] and LEGEND in notes[0], notes
    assert "Not resolvable" not in notes[0] and "kept unchanged" in notes[0]
    assert v == before


def test_f140_od02_legend_edge_cases_never_guess(tmp_path):
    """Variants of the genuine record: a current record (schema 4) gets no note; a record without alias tokens gets
    none; a missing alias map is stated; a token matched by several recorded aliases is listed as not resolvable."""
    _proj, _run, v = _hist_validation(tmp_path)
    script = v["reproduce_script"]
    alias_line = next(ln for ln in script.splitlines() if ln.startswith("sx_alias <- "))
    assert V.historical_label_notes({**v, "schema": 4}) == []

    def scrub(x):
        if isinstance(x, dict):
            return {k: scrub(y) for k, y in x.items()}
        if isinstance(x, list):
            return [scrub(y) for y in x]
        return re.sub(r"v\d{3,}\w*", "g", x) if isinstance(x, str) else x
    clean = {k: scrub(x) if k in ("bootstrap", "stability", "estimands", "coefs") else x for k, x in v.items()}
    assert V.historical_label_notes(clean) == []
    miss = V.historical_label_notes({**v, "reproduce_script": script.replace(alias_line, "sx_none <- 1")})[0]
    assert "No alias map was recorded" in miss and "level" not in miss
    amb = V.historical_label_notes({**v, "reproduce_script": script.replace(
        alias_line, 'sx_alias <- c(v002 = "x", v003 = "g", v0033 = "h")')})[0]
    assert "Not resolvable from the recorded map: v0033." in amb and "v003 = g" in amb


def test_f140_od02_validation_panel_and_export_readme_show_the_legend(qtbot, monkeypatch, tmp_path):
    """The real Validation panel shows the notice with the historical record; the record's export README carries the
    same notice. The record is unchanged."""
    from b2_iso_util import make_window

    from statexplore.discovery.space import view

    proj, run, v = _hist_validation(tmp_path)
    before = copy.deepcopy(v)
    w, st = make_window(monkeypatch, tmp_path)
    st.set_project(proj)
    page = w.pages["Automated Model Discovery"]
    assert page.run is run
    shown = page.validation_panel.view.toPlainText()
    assert "F140-OD-02" in shown and "v003 = g" in shown, shown[:2000]
    folder = tmp_path / "exp"
    folder.mkdir()
    files = V.export(v, str(folder), ds=view(proj.dataset, run.settings), include_data=True)
    readme = (Path(files[-1]).parent / "README.txt").read_text(encoding="utf-8")
    assert LEGEND in readme
    assert v == before
