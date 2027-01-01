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


# ---------------------------------------------------------------------------------------------- task 4: OWN-160-18

def test_OWN_160_18_every_known_property_is_in_its_lesson_and_the_document():
    import json
    import re
    from pathlib import Path

    from statexplore.core import known_properties as K
    from statexplore.teaching_library import load

    root = Path(__file__).resolve().parents[1]
    doc = (root / "docs" / "v1.6.0" / "KNOWN_ESTIMATOR_PROPERTIES.md").read_text(encoding="utf-8")
    assert set(K.PROPERTIES) == {"P4-R08-ALPHA-BIAS", "P4-PF112-C2-PHI", "P4-P02-GEE-NULL", "P4-I03-RANDOM-SLOPE"}
    lib = load()
    for pid, p in K.PROPERTIES.items():
        assert re.search(rf"^\| {re.escape(pid)} \|", doc, re.M), pid            # one table row per property
        assert f"**{pid}:**" in doc                                             # and its evidence paragraph
        for lid in p["lessons"]:
            assert K.note(pid) in lib.lesson(lid)["limitations"], (pid, lid)
    # the evidence files inside the repository exist (raw E: evidence is packaged by the integrator)
    for rel in re.findall(r"`(tests/fixtures/v160/[^`]+?)`", doc):
        base = rel.split(" ")[0]
        assert (root / base).exists() or (root / "tests/fixtures/v160/PF112_factor_rotation/mc" / base).exists(), rel
    # the four owner-decision numbers are stated (no tolerance changed: the texts only disclose)
    txt = json.dumps({k: K.note(k) for k in K.PROPERTIES})
    for num in ("-0.004", "0.006 to 0.011", "0.071", "0.919"):
        assert num in txt


@pytest.mark.r
def test_OWN_160_18_alpha_and_phi_disclosed_in_result_notes(r_session, tmp_path):
    from statexplore.core import known_properties as K
    from statexplore.teaching_library import examples as X

    def notes(res, prefix):
        t = [t for t in res.tables if t.name.startswith(prefix)]
        return t[0].notes if t else None

    a = X.run_example(X.EXAMPLES["ex.R01"], r_session, tmp_path / "a")
    assert K.note("P4-R08-ALPHA-BIAS") in notes(a, "Reliability coefficients")
    ob = X.run_example(X.EXAMPLES["ex.F02"], r_session, tmp_path / "b")                 # oblimin: Phi table
    assert K.note("P4-PF112-C2-PHI") in notes(ob, "Factor correlations (Phi)")
    vm = X.run_example(X.EXAMPLES["ex.F08"], r_session, tmp_path / "c")                 # varimax: no Phi table
    assert notes(vm, "Factor correlations (Phi)") is None
    assert not any(K.note("P4-PF112-C2-PHI") in (t.notes or "") for t in vm.tables)    # adverse: not misplaced
    assert not any(K.LEAD in (t.notes or "") for t in a.tables if not t.name.startswith("Reliability coefficients"))


@pytest.mark.r
def test_OWN_160_18_gee_power_and_random_slope_pooling_disclosed(tmp_path, r_worker):
    import json
    from pathlib import Path

    from statexplore.core import known_properties as K
    from statexplore.design import simulate as S
    from statexplore.mi import pooled_mixed as PM
    from statexplore.mi import routes as R
    from tests.test_v160_mi_pooled_mixed import PLAN_2L, _completed, _ds, _model

    des = json.loads((Path(__file__).parent / "fixtures" / "v160" / "PF119_refit_power" / "designs.json").read_text())
    for name, want in (("gee_bin_null", True), ("bin_null", False)):
        sc = des["scenarios"][name]
        r = S.run(S.SimSpec(S.DGP.from_dict(sc["dgp"]), S.Analysis.from_dict(sc["analysis"])), tmp_path / name,
                  S.MCSettings(mode="fixed", replicates=10, batch=10, seed=sc["seed"]))
        assert (K.note("P4-P02-GEE-NULL") in r.messages) is want, (name, r.messages)
    ds = _ds(tmp_path)
    comp = _completed(ds)
    ident = R.SetIdentity(set_id="x", plan_id="fixture", m_planned=6)
    slope = PM.run(r_worker, ds, _model("REML"), comp, ident, set_plan=PLAN_2L, workdir=tmp_path / "s")   # (1 + x | g)
    flat = PM.run(r_worker, ds, _model("ML"), comp, ident, set_plan=PLAN_2L, workdir=tmp_path / "f")      # (1 | g)
    assert slope["status"] in ("ok", "warning") and K.note("P4-I03-RANDOM-SLOPE") in slope["notes"]
    assert flat["status"] in ("ok", "warning") and K.note("P4-I03-RANDOM-SLOPE") not in flat["notes"]


# ---------------------------------------------------------------------------------------------- task 4: OWN-160-19

@pytest.mark.r
def test_OWN_160_19_smoothed_matrix_downstream_refusals_state_sensitivity_only(r_session, tmp_path):
    """OWN-160-19: consented smoothing is a sensitivity display only; KMO / Bartlett / EFA on the smoothed matrix stay
    refused with a clear reason. RED on aa8e211: the smoothed run said 'Nothing was smoothed.' and the EFA refusal told
    the user to consent to smoothing (which they had done and which cannot enable extraction)."""
    from pathlib import Path

    import numpy as np
    import pandas as pd

    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.core.importers import import_file
    from statexplore.core.refusals import lookup
    from statexplore.core.schema import Status

    fx = Path(__file__).parent / "fixtures" / "v160" / "PF111_factor_matrices"
    df = pd.read_csv(fx / "pairwise_npd.csv")
    extra = pd.DataFrame(np.round(np.random.default_rng(111).normal(size=(5, df.shape[1])), 6), columns=df.columns)
    p = tmp_path / "npd5s.csv"
    p.write_bytes(pd.concat([df, extra]).to_csv(index=False, lineterminator="\n").encode())
    d = import_file(p)
    items = {"items": list(d.variables)}
    smooth = {"matrix": "pearson_pairwise", "smooth": "eigen_consented", "smooth_consent": True}
    key = "sensitivity display only (owner decision OWN-160-19)"
    res = run_analysis(r_session, d, BY_KEY["fa_matrix"], items, dict(smooth))[0]
    f = res.values["supplement"]["factor"]
    assert f["matrix"]["smoothed"] is True
    ref = {r["id"]: r["detail"] for r in f["refusals"]}
    assert list(ref) == ["f04.kmo.singular"] and key in ref["f04.kmo.singular"]
    assert any(key in m and "[f04.kmo.singular]" in m for m in res.messages)
    assert not any("Nothing was smoothed" in m for m in res.messages)              # no contradictory statement
    assert {t.name for t in res.tables} >= {"Smoothing sensitivity", "Original (unsmoothed) matrix"}   # display kept
    assert "Sampling adequacy (KMO)" not in {t.name for t in res.tables}
    efa = run_analysis(r_session, d, BY_KEY["fa_efa"], items, dict(smooth, n_factors=1, method="minres"))[0]
    assert efa.status is Status.INVALID and efa.values["refusal"]["id"] == "f02.efa.non_pd"
    assert key in efa.values["refusal"]["detail"]
    alt = lookup("f02.efa.non_pd").alternative
    assert "does not enable factor extraction" in alt and "OWN-160-19" in alt
    # control: the same matrix without smoothing keeps the inherited wording (scripts byte-identical)
    plain = run_analysis(r_session, d, BY_KEY["fa_matrix"], items, {"matrix": "pearson_pairwise"})[0]
    assert any("Nothing was smoothed" in m for m in plain.messages)
    assert not any("OWN-160-19" in m for m in plain.messages)


# ---------------------------------------------------------------------------------------------- task 5: v1.6.0 register

def _capreg():
    import importlib.util
    from pathlib import Path

    p = Path(__file__).resolve().parents[1] / "docs" / "v1.6.0" / "make_capability_register.py"
    spec = importlib.util.spec_from_file_location("make_capability_register_v160", p)
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    return g


def _missing_live_ids(rows) -> set:
    """Every live capability / refusal id (v1.5.1 families + v1.6.0 hooks), computed here from the registries."""
    from statexplore import extensions as ext
    from statexplore.core import registry as R
    from statexplore.core import typed_result as TR
    from statexplore.core.refusals import definitions
    from statexplore.export import edu_code_routes as E
    from statexplore.mi.capabilities import MI_CAPABILITIES
    from statexplore.mi.route_capabilities import METRIC_REFUSALS, ROUTE_IDS, ROUTE_REFUSAL_IDS

    live = (set(R.UI_REFUSALS) | set(MI_CAPABILITIES) | set(METRIC_REFUSALS) | set(ROUTE_IDS.values())
            | set(ROUTE_REFUSAL_IDS.values()) | {f"mi_pool:{k}" for k in R.registry()}
            | {r.route_id for r in E.routes().values() if r.status == "NOT_AVAILABLE"}
            | set(definitions()) | {f"cap:{k}" for _m, d in ext._values("CAPABILITIES") for k in d}
            | {f"cap:{k}" for k, tk in TR.ext_kinds().items() if tk.capability is not None}
            | {r.route_id for r in ext.extension_routes(E.Route)})
    return live - {r["id"] for r in rows} - _capreg().later_ids()      # v1.9.0 successor: reviewed new ids have their own register (test_v190_records.py)


def test_V160_capability_register_is_generated_and_has_every_live_id():
    import csv
    import io
    from pathlib import Path

    g = _capreg()
    root = Path(__file__).resolve().parents[1]
    committed = (root / "docs" / "v1.6.0" / "capability_register_v1.6.0.csv").read_bytes()
    assert g.render(g.build()).encode("utf-8") == committed           # the generator's output, never hand-edited
    rows = list(csv.DictReader(io.StringIO(committed.decode("utf-8"))))
    assert len({r["id"] for r in rows}) == len(rows)
    assert not _missing_live_ids(rows), sorted(_missing_live_ids(rows))
    assert _missing_live_ids([r for r in rows if r["id"] != "m01.random_slopes.unverified"]) == \
        {"m01.random_slopes.unverified"}                                # adverse control: a dropped id is detected
    old = list(csv.DictReader((root / "docs" / "v1.5.1" / "capability_register_v1.5.1.csv").open(encoding="utf-8")))
    have = {r["id"]: r for r in rows}
    for r in old:                                                       # v1.5.1 carried (history kept verbatim)
        c = have[r["id"]]
        assert c["v160_kind"] == "CARRIED_V151" and c["v151_status"] == r["v151_status"], r["id"]
        assert c["v151_capability"] == r["capability"] and c["v151_status_text"] == r["status"], r["id"]
    roster = list(csv.DictReader((root / "docs" / "v1.6.0" / "binding" / "ROUTE_ROSTER.csv").open(encoding="utf-8")))
    for r in rows:                                                      # statuses per route roster
        if r["family"] == "V160_REFUSAL":
            want = sorted({x["planned_disposition"].split(" ")[0] for x in roster
                           if r["id"] in x["refusal_or_flag_id"].replace(";", " ").split()})
            assert want and r["roster_disposition"] == "; ".join(want), (r["id"], r["roster_disposition"])
        if r["family"] == "V160_CAPABILITY":
            assert r["roster_disposition"] and r["live_status"], r["id"]
    for k, want in (("m01.random_slopes.unverified", "REFUSE_WITH_REASON"), ("m03.few_clusters", "IMPLEMENT"),
                    ("i04.pool.unsupported_model", "REFUSE_WITH_REASON")):
        assert have[k]["roster_disposition"] == want
    assert {"cap:amd_structured_search", "cap:mlmed_mediation", "cap:rel_alpha"} <= set(have)
    assert not any("PASS" in r["live_status"] or "PASS" in r["roster_disposition"] for r in rows)   # no G claims


# ---------------------------------------------------------------------------------------------- task 6: stale texts

STALE3 = {   # lesson -> (version now, a stale phrase that must be gone, the 1.6 pointer that must be there)
    "mi.MI09": (3, None, "Update (StatExplore 1.6.0):** pooled fixed effects of linear and binomial / Poisson mixed"),
    "concept.power_planning": (2, "is the general approach and is planned for a later release", "method.P01"),
    "concept.repeated_data": (2, "(later release).", "method.L06"),
    "crosscutting.VAL": (2, "(refused with a capability id)\"", "method.V02"),
    "crosscutting.X09": (2, "is deferred in this release", "method.V02"),
    "method.C47": (2, "with interactions are not in this release.", "method.M01"),
    "method.C49": (2, "No count mixed models in this release.", "method.L04"),
    "power.P12": (2, "does not implement (unsupported.advanced_multilevel).", "method.P01"),
}


@pytest.mark.parametrize("lid", sorted(STALE3))
def test_INT3_stale_lessons_versioned_and_point_to_the_v160_routes(lid):
    """RED on aa8e211: these inherited lessons said the method is planned / refused although v1.6.0 provides it."""
    import json

    from statexplore.teaching_library import load

    ver, gone, there = STALE3[lid]
    les = load().lesson(lid)
    txt = json.dumps(les, ensure_ascii=False)
    assert les["version"] == ver and les["reviewed"] == "2026-12-15"
    assert there in txt and "1.6" in txt
    if gone:
        assert gone not in txt
    if lid == "mi.MI09":                    # the v1.5 statement is kept (history) and qualified
        assert "MI-R12 to MI-R16, MI-R18 to MI-R20 and MI-R22 are refused" in txt
        assert "OWN-160-17" in txt and "mi.MI18" in txt and "mi.MI16" in txt and "MI-R15" in txt


def test_INT3_inherited_amd_deferral_texts_point_to_structured_discovery():
    from statexplore.core import registry as REG
    from statexplore.mi import amd_mi

    for cap in REG.AMD_VALIDATION_DEFERRED:
        txt = REG.amd_validation_deferred_text(cap)
        assert "42A-02" in txt and "scope deferral, not a verified result" in txt and "deferred from v1.4" in txt
        if cap == "amd.validation.survey":
            assert "StatExplore 1.6" not in txt                              # nothing changed for survey
        else:
            assert "StatExplore 1.6" in txt and "Structured" in txt
    assert "NEW clusters" in REG.amd_validation_deferred_text("amd.validation.family.clmm")
    assert "NEW subjects" in REG.amd_validation_deferred_text("amd.validation.mmrm")
    assert "v02.validation.glmm.uncalibrated" in REG.amd_validation_deferred_text("amd.validation.family.glmm")
    assert amd_mi.deferrals_unchanged()                                      # the deferral set itself is unchanged
    _cap, why = amd_mi.refusal("validation")
    assert "polr and polyreg" in why and "method.V03" in why and "v03.mi.ignore_categorical_leak" in why


# ---------------------------------------------------------------------------------------------- round 3 extra (J)

@pytest.mark.r
def test_INT3_agree_ba_repeated_typed_record_builds_and_verifies(r_session, tmp_path):
    """RED on c194497: typed_record raised "non-numeric value 'interval_method'" (A08 MOVER label, round 1)."""
    import json

    from statexplore.core import typed_result as TR
    from statexplore.teaching_library import examples as X

    res = X.run_example(X.EXAMPLES["ex.A08"], r_session, tmp_path)
    rec = TR.typed_record(res, "at_fit")
    ag = rec["descriptives"]["agreement"]
    assert rec["schema"] == "sx-typed-result/0.12" and ag["interval_method"] == "mover"
    assert ag["bias"] == res.values["supplement"]["agreement"]["bias"]
    stored = json.loads(json.dumps(rec))
    assert TR.verify_stored(stored, res)
    stored["descriptives"]["agreement"]["interval_method"] = "cluster_bootstrap"     # adverse: edited label refused
    with pytest.raises(TR.TypedResultError):
        TR.verify_stored(stored, res)


@pytest.mark.r
def test_INT3_mixed_longitudinal_fixed_effects_show_readable_basis_terms(r_session, tmp_path):
    """RED on c194497: the Analysis Builder Fixed effects table showed R basis names such as sx_B_3d5226b74d(week)."""
    from statexplore.analysis import long_basis as LB
    from statexplore.teaching_library import examples as X

    e = X.EXAMPLES["ex.W07"]                                     # Analysis Builder mixed_longitudinal, piecewise
    assert e.surface == "registry" and e.key == "mixed_longitudinal"
    res = X.run_example(e, r_session, tmp_path)
    fx = next(t for t in res.tables if t.name == "Fixed effects")
    terms = [r[fx.columns.index("term")] for r in fx.rows]
    ids = [r[fx.columns.index("column_id")] for r in fx.rows]
    assert not any("sx_B_" in str(c) for t in res.tables for r in t.rows for c in r)
    hinge = [t for t, i in zip(terms, ids) if "gp@" in i]
    assert hinge and all(t.endswith(")₊") and "−" in t for t in hinge), terms        # e.g. (week − 4)₊
    assert any(i.startswith("col:gp@") for i in ids)                                 # stored ids unchanged
    # the label is the documented token text, not a re-derivation
    tf = ids[[i for i, x in enumerate(ids) if "gp@" in x][0]].split("col:", 1)[1].split("(", 1)[0]
    assert hinge[0] == LB.text(tf, "week")


@pytest.mark.r
@pytest.mark.parametrize("kind", ["mixed_structured", "mixed_longitudinal"])
def test_INT3_workspace_structured_results_get_typed_records(r_session, tmp_path, kind):
    """Kit W16.mixed.typed / W16.long.typed. RED on ab272e3: a page fit stores its StructOptions (diagnostics, plots,
    influence, vpc, contrasts, long, ...) as options and registry.configured refused them -> no typed 0.12 record."""
    import copy
    import json

    from statexplore.analysis import long_struct as LS
    from statexplore.analysis import mixed_struct as MS
    from statexplore.analysis import model_builder as MB
    from statexplore.core import typed_result as TR

    ds, _fix = _amd_ds(tmp_path)
    if kind == "mixed_structured":
        m = MB.guided("y", predictors=["trt", "time"], groups=[{"group": ["subj"]}], family="gaussian", method="REML",
                      inference="satterthwaite")
        res, _ = MS.run(r_session, ds, m, MS.StructOptions(diagnostics=True, plots=False, influence=False, vpc=True))
    else:
        m = LS.build(ds, "y", time="time", units="visits", subject="subj", form="linear", covariates=["trt"],
                     random="intercept", method="REML", inference="satterthwaite")
        res, _ = LS.run(r_session, ds, m, MS.StructOptions(plots=False, long={"times": [1.0, 3.0], "traces": 0}))
    assert res.kind == kind and {"diagnostics", "plots", "long"} <= set(res.inputs["options"])
    rec = TR.typed_record(res, "at_fit")
    assert rec["schema"] == "sx-typed-result/0.12" and rec["production_key"] == kind and rec["test_id"]
    assert TR.verify_stored(json.loads(json.dumps(rec)), res)
    bad = copy.deepcopy(res)
    bad.inputs["options"]["not_a_struct_option"] = 1                 # any other undeclared key is still refused
    with pytest.raises(TR.TypedResultError):
        TR.typed_record(bad, "at_fit")
    other = copy.deepcopy(res)
    other.inputs["options"]["plots"] = True                            # presentation keys stay in the test identity
    assert TR.test_identity(other, rec["config_id"]) != rec["test_id"]
