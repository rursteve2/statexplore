"""v1.9.0 group A: Kaplan-Meier, log-rank, cumulative incidence and Cox. Values of the approved handoff (admissions table) and hand
calculations; the larger independent references are in test_v190_survival_reference.py."""
from __future__ import annotations

import math

import pandas as pd
import pytest

from statexplore.analysis.framework import AnalysisInputError, run_analysis
from statexplore.analysis.survival import monotone, specs
from statexplore.analysis.survival_ext import specs as more
from statexplore.core.importers import import_file
from statexplore.core.schema import Status
from statexplore.core.variables import Measure

SPEC = {s.key: s for s in specs() + more()}
DAY, STATUS = [1, 2, 2, 3, 4, 4, 5, 6, 7, 8, 9, 10], [1, 1, 0, 2, 1, 1, 2, 0, 1, 2, 1, 0]
GROUP = [0, 1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 0]
ADM = {"id": range(1, 13), "day": DAY, "status": STATUS, "group": GROUP}
CODES = {"event": 1, "censored": 0, "competing": 2}


def data(tmp_path, cols, categorical=("status", "group")):
    p = tmp_path / "d.csv"
    pd.DataFrame(cols).to_csv(p, index=False)
    ds = import_file(p)
    for v in ds.names():
        ds.var(v).measure = Measure.NOMINAL if v in categorical else Measure.CONTINUOUS
    return ds


def table(r, name):
    t = next(t for t in r.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)


def run(s, ds, key, opts=None, **v):
    vars_ = {"time": ["day"], "status": ["status"], **{k: [x] if isinstance(x, str) else list(x) for k, x in v.items()}}
    r, art = run_analysis(s, ds, SPEC[key], vars_, {**CODES, **(opts or {})})
    assert r.status in (Status.OK, Status.WARNING), r.messages
    return r, art


@pytest.mark.r
def test_S01_S02_S03_kaplan_meier_risk_sets_and_log_rank(r_session, tmp_path):
    ds = data(tmp_path, ADM)
    r, art = run(r_session, ds, "surv_km", {"net_confirmed": True}, id="id")
    c = table(r, "Survival curve")
    assert list(c.at_risk) == [12, 11, 9, 8, 6, 5, 4, 3, 2, 1] and list(c.events) == [1, 1, 0, 2, 0, 0, 1, 0, 1, 0]
    assert c.estimate.iloc[-1] == pytest.approx(0.234375, abs=1e-10)
    assert table(r, "Survival summary")["median"][0] == 7 and pd.isna(table(r, "Survival summary")["median_ci_high"][0])
    assert any("net risk" in m for m in r.messages) and len(art) == 1
    r, _ = run(r_session, ds, "surv_km", {"net_confirmed": True}, group="group")
    t = table(r, "Log-rank test")
    assert t.chi2[0] == pytest.approx(0.0014483757500517252, abs=1e-10) and t.df[0] == 1
    assert t.p[0] == pytest.approx(math.erfc(math.sqrt(0.0014483757500517252 / 2)), abs=1e-12)


@pytest.mark.r
def test_S06_cumulative_incidence_adds_up_and_differs_from_net_risk(r_session, tmp_path):
    r, _ = run(r_session, data(tmp_path, ADM), "surv_cif")
    c = table(r, "Cumulative incidence curve")
    a, b = c[c.outcome == "1"].reset_index(), c[c.outcome == "2"].reset_index()
    assert a.estimate.iloc[-1] == pytest.approx(0.5833333333333333, abs=1e-10)
    assert b.estimate.iloc[-1] == pytest.approx(0.30092592592592593, abs=1e-10)
    assert ((a.estimate + b.estimate + a.event_free - 1).abs() < 1e-12).all()
    assert table(r, "Cumulative incidence summary").one_minus_km[0] == pytest.approx(0.765625, abs=1e-10)


@pytest.mark.r
@pytest.mark.parametrize("group,ties,b,ll", [
    (GROUP, "efron", -0.0303402206833730, -10.986905578419), (GROUP, "breslow", -0.0303402206833730, -11.1204369710435),
    ([1 if i == 5 else g for i, g in enumerate(GROUP)], "efron", 0.418697654635681, -10.8673410814494),
    ([1 if i == 5 else g for i, g in enumerate(GROUP)], "breslow", 0.382491392069443, -11.0212608775175)])
def test_S04_S05_ties_are_told_apart(r_session, tmp_path, group, ties, b, ll):
    ds = data(tmp_path, {**ADM, "group": group}, ("status",))
    r, _ = run(r_session, ds, "surv_cox", {"ties": ties}, predictors="group")
    c = table(r, "Coefficients")
    assert c.B[0] == pytest.approx(b, abs=1e-6) and c.hazard_ratio[0] == pytest.approx(math.exp(b), abs=1e-6)
    assert table(r, "Model fit").log_likelihood[0] == pytest.approx(ll, abs=1e-6)
    assert any("Cause-specific" in m for m in r.messages)


@pytest.mark.r
def test_S16_hours_instead_of_days_keep_the_hazard_ratio(r_session, tmp_path):
    a, _ = run(r_session, data(tmp_path, ADM, ("status",)), "surv_cox", predictors="group")
    b, _ = run(r_session, data(tmp_path, {**ADM, "day": [24 * d for d in DAY]}, ("status",)), "surv_cox", predictors="group")
    assert table(a, "Coefficients").B[0] == pytest.approx(table(b, "Coefficients").B[0], abs=1e-12)
    x, y = table(a, "Adjusted survival curves"), table(b, "Adjusted survival curves")
    assert list(x.time * 24) == list(y.time) and ((x.estimate - y.estimate).abs() < 1e-12).all()


@pytest.mark.parametrize("change,key,opts,rid,rows", [
    ({"status": [3, *STATUS[1:]]}, "surv_km", {"net_confirmed": True}, "s01.status.unmapped", "row 1."),
    ({"day": [-1, *DAY[1:]]}, "surv_km", {"net_confirmed": True}, "s01.time.invalid", "row 1."),
    ({"id": [1, 1, *range(3, 13)]}, "surv_km", {"net_confirmed": True}, "s01.rows.repeated", "rows 1, 2."),
    ({"status": [0 if s == 1 else s for s in STATUS]}, "surv_cox", {"event": 1}, None, ""),
    ({}, "surv_km", {}, "s01.km.competing", "3 rows"),
    ({"status": [0 if s == 2 else s for s in STATUS]}, "surv_cif", {}, None, "")])
def test_S07_to_S10_refused_before_r_with_the_rows(tmp_path, change, key, opts, rid, rows):
    ds = data(tmp_path, {**ADM, **change})
    vars_ = {"time": ["day"], "status": ["status"], "id": ["id"], **({"predictors": ["group"]} if key == "surv_cox" else {})}
    with pytest.raises(AnalysisInputError) as e:
        run_analysis(None, ds, SPEC[key], vars_, {**CODES, **opts})
    assert (rid is None or rid in str(e.value)) and rows in str(e.value)


@pytest.mark.parametrize("events,infinite", [([1, 1, 1, 0, 0, 0], True), ([1, 1, 0, 0, 1, 0], False)])
def test_S14_infinite_hazard_ratio_is_found_exactly(tmp_path, events, infinite):
    ds = data(tmp_path, {"day": [1, 3, 5, 2, 4, 6], "status": events, "group": [1, 1, 1, 0, 0, 0]})
    v = {"time": ["day"], "status": ["status"], "predictors": ["group"]}
    assert monotone(ds, v, {"event": 1}) is infinite
    if infinite:
        with pytest.raises(AnalysisInputError, match="s03.cox.monotone"):
            run_analysis(None, ds, SPEC["surv_cox"], v, {"event": 1, "censored": 0})


@pytest.mark.parametrize("seed", range(12))
def test_S14_linear_program_agrees_with_brute_force(tmp_path, seed):
    """One predictor: infinite exactly when every event has the largest (or every event the smallest) value at risk."""
    import numpy as np

    g = np.random.default_rng(seed)
    d = {"day": g.integers(1, 6, 8), "status": g.integers(0, 2, 8), "x": g.integers(0, 3, 8)}
    d["status"][0], d["x"][0], d["x"][1] = 1, 0, 2
    t, e, x = d["day"], d["status"], d["x"]
    sets = [(x[t >= t[i]], x[i]) for i in range(8) if e[i]]
    want = any(all(k * v == max(k * r) for r, v in sets) and any(len(set(r)) > 1 for r, _ in sets) for k in (1, -1))
    assert monotone(data(tmp_path, d, ("status",)), {"time": ["day"], "status": ["status"], "predictors": ["x"]}, {"event": 1}) is want
