"""v1.6.0 integration round 3 (ifix3): registration / routing of the med, amd and mi workstreams, typed records of the
structured model discovery kinds, owner decisions OWN-160-17 / -18 / -19 and the stale-text updates.

Oracles are the stored records / lesson files and the owner decision texts (docs/v1.6.0/OWNER_DECISIONS_CHAT.md); every
check has an adverse control where a check could pass vacuously.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest


# ---------------------------------------------------------------------------------------------- task 1: MI routing

@pytest.mark.parametrize("key,rid,custom,first", [
    ("mixed_lmm", "MI-R12", False, "mi.MI18"), ("mixed_glmm", "MI-R13", False, "mi.MI18"),
    ("mi_alpha", "I05.pool.alpha.transformed", False, "mi.MI18"), ("mi_efa", "I06.efa.aligned_summary", False, "mi.MI18"),
    ("mi_survey_glm", "I08.survey.design_predictors", False, "mi.MI18"), ("lm", "MI-R05", True, "mi.MI16")])
def test_INT3_mi_v160_pooled_records_reach_the_v160_lessons_first(key, rid, custom, first):
    """RED on aa8e211: a pooled mixed model (recorded as MI-R12 / MI-R13) reached only the v1.5 lessons (mi.MI12 /
    mi.MI09, whose text says these routes are refused); custom contrasts did not reach mi.MI16."""
    from statexplore.teaching_library import load, render

    spec = {"production_key": key} | ({"custom": {"contrasts": [{"id": "c1"}]}} if custom else {})
    res = NS(kind="mi_pooled", inputs={"production_key": key, "route_id": rid, "spec": spec}, id="p", title="pooled")
    link = render.lessons_for_result(res, load())
    assert link.specific and link.lessons[0] == first, link.lessons
    assert "mi.MI09" in link.lessons                                   # the v1.5 pooling-route lesson stays listed


def test_INT3_mi_inherited_pooled_record_routes_unchanged():
    from statexplore.teaching_library import render

    res = NS(kind="mi_pooled", inputs={"production_key": "lm", "route_id": "MI-R05", "spec": {"production_key": "lm"}})
    assert render.routes_for_result(res) == ["mi:MI-R05", "mi:MI09", "mi:MI08"]
    res = NS(kind="mi_pooled", inputs={"production_key": "t_one_sample", "route_id": "MI-R01"})
    assert render.routes_for_result(res) == ["mi:MI-R01", "mi:MI09", "mi:MI08"]


# ---------------------------------------------------------------------------------------------- task 1: AMD example

def test_INT3_amd_worked_example_registered_with_the_independent_reference():
    import hashlib
    import json
    from pathlib import Path

    from statexplore.teaching_library import examples as X
    from statexplore.teaching_library import examples_amd as XA
    from statexplore.teaching_library import load

    fx = Path(__file__).parent / "fixtures" / "v160"
    reg = json.loads((fx / "PF127_registry" / "REGISTRY.json").read_text(encoding="utf-8"))
    meta = reg["references"]["PF127_amd_teaching/examples_expected.json"]
    raw = (fx / "PF127_amd_teaching" / "examples_expected.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == meta["sha256"] and meta["examples"] == ["ex.V01"]
    ref = json.loads(raw)["ex.V01"]
    e = X.EXAMPLES["ex.V01"]
    assert e.key == "amd_structured_search" and e.lesson == "method.V01" and e.dataset in reg["datasets"]
    assert "ex.V01" in load().lesson("method.V01")["examples"]
    assert X.expected()["ex.V01"] == ref and {c.name for c in X.checks("ex.V01")} == set(ref)
    assert ref["selected"] == 4 and ref["n"] == 269                       # piecewise + random slope, all 269 rows
    assert XA.SPEC["method"] == "ML" and XA.SPEC["rule"] == "AIC"
    assert X.run_example.__module__ == X.__name__ and "ex.V01" in XA.RUN   # dispatched to the discovery route


# ---------------------------------------------------------------------------------------------- task 3: AMD typed 0.12

def _amd_ds(tmp_path):
    import shutil
    from pathlib import Path

    from statexplore.core.importers import import_file

    fix = Path(__file__).parent / "fixtures" / "v160" / "PF125_amd_group_time"
    p = tmp_path / "long_gauss.csv"
    shutil.copyfile(fix / "long_gauss.csv", p)
    ds = import_file(p)
    for c in ds.variables:
        ds.set_variable_field(c, "measure", "nominal" if c in ("subj", "trt") else "continuous")
    return ds, fix


def test_INT3_V01_V02_typed_kinds_are_workspace_kinds_outside_the_builder_registry():
    from statexplore.analysis.builders import BY_KEY
    from statexplore.core import registry as reg
    from statexplore.core import typed_result as TR

    kinds = TR.ext_kinds()
    for k, cid in (("amd_structured_search", "V01"), ("amd_structured_validation", "V02")):
        tk = kinds[k]
        assert TR.typeable(k) and tk.capability.capability_id == cid and tk.capability.production_key == k
        assert k not in BY_KEY and k not in reg.registry()          # builder parity of the inherited registry kept
        assert "spec" in tk.request_keys
    with pytest.raises(TR.TypedResultError):                       # a capability without request keys is refused
        TR.TypedKind(lambda *a: {}, capability=kinds["amd_structured_search"].capability)


@pytest.mark.r
def test_INT3_V01_search_typed_record_012_native_values_verified_and_tamper_refused(r_session, tmp_path):
    """RED on aa8e211: a search result was not typeable (no record; add_result stored it untyped)."""
    import copy
    import hashlib
    import json

    from statexplore.core import typed_result as TR
    from statexplore.discovery import amd16 as A

    ds, fix = _amd_ds(tmp_path)
    ref = json.loads((fix / "reference_r.json").read_text())["growth_ranking"]    # PF125 native lme4 (independent)
    spec = A.SearchSpec(roster="growth", outcome="y", subject="subj", time="time", units="visits",
                        covariates=("trt", "w"), forms=("linear", "quadratic"), random=("intercept", "linear"),
                        method="ML", rule="AIC")
    res, _ = A.run_search(r_session, ds, spec)
    prov = res.values["analysis_provenance"]
    assert prov["script_sha256"] == hashlib.sha256(res.script.encode("utf-8")).hexdigest()
    assert len(prov["candidate_script_sha256"]) == 4 and prov["view_id"] and prov["content_id"]
    rec = TR.typed_record(res, "at_fit")
    assert rec["schema"] == "sx-typed-result/0.12" and rec["production_key"] == "amd_structured_search"
    assert rec["capability_id"] == "V01" and rec["config_id"] == "V01:amd_structured_search:cfg1" and rec["test_id"]
    native = {1: "lin_ri", 2: "lin_rs", 3: "quad_ri", 4: "quad_rs"}
    for e in rec["effects"]:
        nat = ref[native[e["idx"]]]
        assert abs(e["logLik"] - nat["logLik"]) <= 1e-6 and e["k"] == nat["df"]           # OBJ tier, k exact
        assert abs(e["AIC"] - nat["AIC"]) <= 2e-6 and abs(e["BIC"] - nat["BIC"]) <= 2e-6
    best = min(native, key=lambda i: (ref[native[i]]["AIC"], i))
    assert rec["ranking"]["selected"] == best == rec["ranking"]["order"][0]["idx"]
    stored = json.loads(json.dumps(rec))
    assert TR.verify_stored(stored, res)["effects"] == rec["effects"]
    bad = copy.deepcopy(stored)
    bad["effects"][0]["AIC"] += 1.0
    with pytest.raises(TR.TypedResultError):                                 # edited number
        TR.verify_stored(bad, res)
    other = copy.deepcopy(res)
    other.inputs["spec"]["rule"] = "BIC"                                       # another request: stale record
    assert TR.test_identity(other, rec["config_id"]) != rec["test_id"]
    with pytest.raises(TR.TypedResultError):
        TR.verify_stored(stored, other)
    noprov = copy.deepcopy(res)
    noprov.values.pop("analysis_provenance")
    with pytest.raises(TR.TypedResultError):                                 # no verified data identity: no record
        TR.typed_record(noprov, "at_fit")


@pytest.mark.r
def test_INT3_V02_validation_typed_record_012_verified_and_tamper_refused(r_session, tmp_path):
    import copy
    import json

    import numpy as np

    from statexplore.analysis import long_struct as LS
    from statexplore.core import typed_result as TR
    from statexplore.discovery import amd16_cv as CV

    ds, fix = _amd_ds(tmp_path)
    m = LS.build(ds, "y", time="time", units="visits", subject="subj", form="quadratic", covariates=["trt", "w"],
                 random="linear", method="ML", inference="satterthwaite")
    res, _ = CV.run_validation(r_session, ds, m, CV.ValidationSpec(target="cluster", k=5, seed=125))
    rec = TR.typed_record(res, "at_fit")
    assert rec["schema"] == "sx-typed-result/0.12" and rec["capability_id"] == "V02" and rec["test_id"]
    stored_metrics = res.values["validation"]["metrics"]
    assert len(rec["effects"]) == len(stored_metrics)
    # independent recomputation of the pooled RMSE from the stored held-out predictions and the observed y (CSV)
    import pandas as pd
    P = pd.DataFrame(res.values["validation"]["predictions"])
    y = pd.read_csv(fix / "long_gauss.csv")["y"].to_numpy()
    rmse = float(np.sqrt(np.mean((y[P["row_id"].to_numpy() - 1] - P["predicted"].to_numpy()) ** 2)))
    pooled = [e for e in rec["effects"] if e["part"] == 0]
    assert len(pooled) == 1 and abs(pooled[0]["RMSE"] - rmse) <= 1e-12 * rmse
    assert rec["estimand"]["partition_digest"] == res.values["validation"]["partition_digest"]
    stored = json.loads(json.dumps(rec))
    assert TR.verify_stored(stored, res)
    bad = copy.deepcopy(stored)
    bad["effects"][-1]["RMSE"] *= 0.5
    with pytest.raises(TR.TypedResultError):
        TR.verify_stored(bad, res)
    other = copy.deepcopy(res)
    other.inputs["spec"]["seed"] = 126
    with pytest.raises(TR.TypedResultError):
        TR.verify_stored(stored, other)


# ---------------------------------------------------------------------------------------------- task 4: OWN-160-17

def test_OWN_160_17_I04_mmrm_gee_pooling_is_a_typed_refusal_with_lmm_glmm_alternative(tmp_path):
    """OWN-160-17: MMRM / GEE pooling after MI is not implemented in v1.6.0 -> typed refusal with id, reason and the
    LMM / GLMM alternative. RED on aa8e211: an MMRM model reached validate() as 'exactly one grouping factor'."""
    from statexplore.analysis import long_struct as LS
    from statexplore.core.refusals import lookup
    from statexplore.mi import pooled_mixed as PM

    ds, _fix = _amd_ds(tmp_path)
    mmrm = LS.build(ds, "y", time="time", units="visits", subject="subj", form="linear", covariates=["trt"],
                    random="none", residual="ar1", method="REML", inference="satterthwaite")
    assert mmrm.selected_engine() == "mmrm"
    rid, detail = PM.validate(ds, mmrm, None)
    assert rid == "i04.pool.unsupported_model" and "MMRM" in detail and "OWN-160-17" in detail
    lk = lookup(rid)
    assert "MMRM" in lk.reason and "GEE" in lk.reason
    assert "LMM / GLMM route" in lk.alternative and "two-level imputation" in lk.alternative
    assert set(PM.REFUSED_MODELS) == {"mmrm", "gee"} and all(v[0] == rid for v in PM.REFUSED_MODELS.values())
    lmm = LS.build(ds, "y", time="time", units="visits", subject="subj", form="linear", covariates=["trt"],
                   random="intercept", method="REML", inference="satterthwaite")
    assert lmm.selected_engine() == "lmer" and PM.validate(ds, lmm, None) is None       # positive control


@pytest.mark.r
@pytest.mark.parametrize("fam", ["mmrm", "gee"])
def test_OWN_160_17_gui_shows_the_typed_refusal(qtbot, tmp_path, fam):
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QSettings

    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS, MainWindow
    from statexplore.gui.state import AppState
    from tests.v150_migui_data import dataset

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    w = MainWindow(AppState())
    try:
        w.state.set_project(Project(dataset(tmp_path, 1555, 80)))
        sec = "Missing Data & Imputation"
        w.sidebar.setCurrentRow(SECTIONS.index(sec))
        page = w.pages[sec]
        page.mx_family.setCurrentIndex(page.mx_family.findData(fam))
        page.mx_btn.click()
        txt = page.mx_note.text()
        assert page.running is None and page.mx_note.ids() == ["i04.pool.unsupported_model"]
        assert "[i04.pool.unsupported_model]" in txt and "OWN-160-17" in txt
        assert "Supported alternative: use the LMM / GLMM route" in txt
        assert ("MMRM" if fam == "mmrm" else "GEE") in txt
    finally:
        w.state.wait_idle(120000)
        w.state.dirty = False
        w.state.shutdown_r()
        w.close()
