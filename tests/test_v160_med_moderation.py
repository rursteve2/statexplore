"""v1.6.0 workstream G - M05 multilevel moderation (E's structured mixed model reused + explicit conditional effects)
against PF117 oracles: numpy REML conditional slopes L b, SE sqrt(L V L') and PF113's Satterthwaite oracle
(expected.json), native lmerTest / glmer (reference_r.json), and CF recomputation of L b / L V L' from the app's
stored beta and V (independent of the R contrast code)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from statexplore.analysis import mlmed as MED
from tests.test_v160_med_mediation import load, par, rel, table

pytestmark = pytest.mark.r
FIX = Path(__file__).parent / "fixtures" / "v160" / "PF117_mlmed"
E = json.loads((FIX / "expected.json").read_text())
REF = json.loads((FIX / "reference_r.json").read_text())
MV = dict(outcome=["y"], predictor=["x"], moderator=["w"], cluster=["cluster"])
BASE = dict(family="gaussian", inference="satterthwaite", random_slope=True, w_level="auto", w_values="-1, 0, 1",
            identification="none", note="", conf=0.95)
CE = "Conditional effects of X (simple slopes)"


def mod(r_session, ds, vars_=MV, **kw):
    res, _ = MED.run(r_session, ds, MED.KIND_MOD, vars_, dict(BASE, **kw))
    assert res.status.value in ("ok", "warning"), res.messages
    return res


def test_M05_cross_level_conditional_effects_vs_oracle(r_session, tmp_path):
    ds, d = load(tmp_path, "mod_cross")
    res = mod(r_session, ds)
    ce = table(res, CE)
    o = E["mod_cross"]
    par(ce.estimate, o["cond"])
    rel(ce.se, o["cond_se"])
    rel(ce.df, o["cond_df"])
    par(ce.estimate, REF["mod_cross"]["cond"])
    rel(ce.df, REF["mod_cross"]["cond_df"])
    assert ce.w.tolist()[:3] == [-1.0, 0.0, 1.0]
    mo = res.values["moderation"]
    assert (mo["kind"], mo["x_level"], mo["w_level"]) == ("cross-level", "L1", "L2")
    assert res.values["routes"] == ["M05.moderation.cross_level", "M05.report.assumptions"]
    # CF from the stored fit (R names: x, w, x:w): slope at w = beta_x + w beta_x:w, SE sqrt(L V L')
    fit = res.values["supplement"]
    names = list(fit["beta_names"])
    b = np.array(list(fit["beta"].values()) if isinstance(fit["beta"], dict) else fit["beta"], float)   # model order
    Vm = np.array(fit["V"], float)
    ixw = [i for i, n in enumerate(names) if ":" in n]
    assert len(ixw) == 1
    ixw = ixw[0]
    ixx = names.index(names[ixw].split(":")[0])
    for k, w in enumerate((-1.0, 0.0, 1.0)):
        L = np.zeros(len(b))
        L[ixx], L[ixw] = 1.0, w
        assert ce.estimate[k] == pytest.approx(L @ b, abs=1e-10)
        assert ce.se[k] == pytest.approx(np.sqrt(L @ Vm @ L), rel=1e-10)
    L = np.zeros(len(b))
    L[ixw] = 2.0
    assert ce.estimate[3] == pytest.approx(L @ b, abs=1e-10)
    assert ce.se[3] == pytest.approx(np.sqrt(L @ Vm @ L), rel=1e-10)


def test_M05_within_level_and_default_values(r_session, tmp_path):
    ds, d = load(tmp_path, "mod_cross")
    v = dict(outcome=["y2"], predictor=["x"], moderator=["w1"], cluster=["cluster"])
    res = mod(r_session, ds, v, random_slope=False)
    ce = table(res, CE)
    o = E["mod_within"]
    par(ce.estimate[:3], o["cond"])
    rel(ce.se[:3], o["cond_se"])
    assert res.values["moderation"]["kind"] == "within-level"
    assert res.values["routes"][0] == "M05.moderation.within_level"
    assert "m05.uncentred_level1" in [f["id"] for f in res.values["flags"]]   # raw level-1 x, w1 vary between too
    res2 = mod(r_session, ds, v, random_slope=False, w_values="")
    w1 = d.w1.to_numpy(float)
    exp = [w1.mean() - w1.std(ddof=1), w1.mean(), w1.mean() + w1.std(ddof=1)]
    assert res2.values["moderation"]["wvals"] == pytest.approx(exp, rel=1e-12)
    assert res2.values["moderation"]["rule"].endswith("over observations")


def test_M05_glmm_link_scale_conditional_effects_vs_native(r_session, tmp_path):
    ds, d = load(tmp_path, "mod_glmm")
    ds.set_variable_field("y", "measure", "nominal")
    res = mod(r_session, ds, family="binomial", random_slope=False)
    ce = table(res, CE)
    r = REF["mod_glmm"]
    par(ce.estimate[:3], r["cond"])
    rel(ce.se[:3], r["cond_se"])
    assert ce.df[:3].isna().all()                          # Wald z on the link scale (no df)
    assert res.values["routes"][0] == "M05.moderation.glmm"
    assert "log-odds (link) scale" in next(t for t in res.tables if t.name == CE).notes


def test_M05_report_text_and_typed_record(r_session, tmp_path):
    ds, d = load(tmp_path, "mod_cross")
    res = mod(r_session, ds)
    assert "not causal effects" in res.values["interpretation"]
    a = table(res, "Assumptions")
    assert set(a.id) == {"association", "level_specific", "conditional_main_effects"}
    cap = MED.capabilities()[MED.KIND_MOD]
    body = MED.typed_body(res, cap, BASE)
    assert [e["estimate"] for e in body["effects"]][:3] == table(res, CE).estimate[:3].tolist()
    assert body["estimand"]["kind"] == "cross-level"
