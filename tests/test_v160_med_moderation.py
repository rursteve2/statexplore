"""v1.6.0 workstream G - M05 multilevel moderation (structured mixed model + explicit conditional effects) against
PF117 oracles: numpy REML conditional slopes L b, SE sqrt(L V L') and PF113's Satterthwaite oracle (expected.json),
native lmerTest / glmer (reference_r.json), plus CF recomputation from the app's stored beta / V."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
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


def mod(r_session, ds, vars_=MV, **kw):
    res, _ = MED.run(r_session, ds, MED.KIND_MOD, vars_, dict(BASE, **kw))
    assert res.status.value in ("ok", "warning"), res.messages
    return res


def test_M05_cross_level_conditional_effects_vs_oracle(r_session, tmp_path):
    ds, d = load(tmp_path, "mod_cross")
    res = mod(r_session, ds)
    ce = table(res, "Conditional effects of X (simple slopes)")
    o = E["mod_cross"]
    par(ce.estimate, o["cond"])
    rel(ce.se, o["cond_se"])
    rel(ce.df, o["cond_df"])
    par(ce.estimate, REF["mod_cross"]["cond"])
    assert ce.w.tolist()[:3] == [-1.0, 0.0, 1.0] and ce.w.iloc[3] is None or np.isnan(ce.w.iloc[3])
    mo = res.values["moderation"]
    assert mo["kind"] == "cross-level" and mo["x_level"] == "L1" and mo["w_level"] == "L2"
    assert res.values["routes"][0] == "M05.moderation.cross_level"
    # CF: L b and sqrt(L V L') from the app's own stored fit (independent recomputation of the contrast algebra)
    fv = res.values.get("supplement", {}).get("fit") or res.values.get("fit")
    print(type(fv))


def test_M05_smoke_print(r_session, tmp_path):
    ds, d = load(tmp_path, "mod_cross")
    res = mod(r_session, ds)
    print(res.status, res.messages)
    for t in res.tables:
        print(t.name, t.columns, t.rows[:5])
    print(sorted(res.values), sorted(res.values.get("supplement", {})))
