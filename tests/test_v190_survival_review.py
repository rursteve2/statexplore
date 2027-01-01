"""v1.9.0 survival: one test per finding of the independent review of commit 145bcb2e."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from test_v190_survival import SPEC, data, run, table

from statexplore.analysis.framework import AnalysisInputError, validate

pytestmark = pytest.mark.r
NET = {"net_confirmed": True}
PLAIN = {"competing": None}


def test_P1_1_no_interval_where_none_exists(r_session, tmp_path):
    d = {"day": [1, 2, 2, 3, 4, 4, *range(5, 11)], "status": [1, 0, 1, 0, 0, 1, 1, 0, 1, 0, 0, 0], "group": [0, 1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1]}
    r, _ = run(r_session, data(tmp_path, d), "surv_km", PLAIN, group="group")
    c = table(r, "Survival curve")
    c = c[c.group == "1"]
    assert (c.estimate == 1).all() and c.ci_low.isna().all() and c.ci_high.isna().all()
    d = {"day": [1, 2, 3, 4, 5, 6, 1, 2, 3, 4, 5, 6], "status": [1] * 6 + [1, 2, 0, 1, 2, 0], "group": [0] * 6 + [1] * 6}
    r, _ = run(r_session, data(tmp_path, d), "surv_cif", group="group")
    s = table(r, "Cumulative incidence summary").iloc[0]
    assert s.cumulative_incidence == 1 and pd.isna(s.ci_low) and pd.isna(s.ci_high)
    assert not any("NaN" in m for m in r.messages)


def test_P1_2_stratum_without_events(r_session, tmp_path):
    g = np.random.default_rng(1)
    d = {"day": g.integers(1, 20, 60), "status": [1, 0] * 20 + [0] * 20, "x": g.normal(size=60).round(2), "st": ["a"] * 20 + ["b"] * 20 + ["c"] * 20}
    r, _ = run(r_session, data(tmp_path, d, ("status", "st")), "surv_cox", PLAIN, predictors="x", strata="st")
    assert len(table(r, "Coefficients")) == 1
    assert not any("stratum c" in x for x in table(r, "Adjusted survival curves").group)


def test_P1_3_everybody_has_the_event(r_session, tmp_path):
    d = {"day": range(1, 21), "status": [1] * 20, "group": [0, 1] * 10}
    o = {"censored": None, "competing": None}
    r, _ = run(r_session, data(tmp_path, d), "surv_km", o, group="group")
    assert table(r, "Survival curve").estimate.iloc[-1] == 0
    r, _ = run(r_session, data(tmp_path, d), "surv_cox", o, predictors="group")
    assert table(r, "Model fit").events[0] == 20
    d = {"day": [1, 2, 3, None], "status": [0, 0, 0, 1]}              # the only event has no time
    with pytest.raises(AnalysisInputError, match="s01.events.none"):
        validate(SPEC["surv_km"], data(tmp_path, d), {"time": ["day"], "status": ["status"]}, {"event": 1, "censored": 0, "competing": None})


def test_P1_4_adjusted_curves_with_a_competing_event_say_net(r_session, tmp_path):
    from statexplore.core.project import Project
    from statexplore.viz import typed_viz as TV

    d = pd.read_csv("tests/fixtures/v190/survival/cohort.csv")
    ds = data(tmp_path, d, ("status", "group", "unit"))
    r, art = run(r_session, ds, "surv_cox", predictors="group")
    note = next(t for t in r.tables if t.name == "Adjusted survival curves").notes
    assert "imagined setting" in note
    p = Project(ds)
    p.add_result(r, art)
    assert any("without the competing event" in x.title for x in TV.payloads(r, p))


def test_P1_5_interactions_are_explained_everywhere(r_session, tmp_path):
    from statexplore.analysis.interpret import brief

    d = pd.read_csv("tests/fixtures/v190/survival/cohort.csv")
    ds = data(tmp_path, d, ("status", "group", "unit"))
    for key, o in (("surv_cox", {}), ("surv_fg", {}), ("surv_aft", NET)):
        r, _ = run(r_session, ds, key, {**o, "interactions": "two_way"}, predictors=["group", "age"])
        assert "holds only where the other predictors are 0" in next(t for t in r.tables if t.name == "Coefficients").notes
        text = brief(r)
        assert "holds only where" in text and " ratio " in text and "not recorded" not in text
        r, _ = run(r_session, ds, key, o, predictors=["group"])
        assert "interactions" not in brief(r)


def test_P2_1_no_log_rank_test_without_a_comparison(r_session, tmp_path):
    d = {"day": [1, 2, 1, 2, 5, 6, 7, 8], "status": [0, 0, 0, 0, 1, 1, 0, 1], "group": [0] * 4 + [1] * 4}
    r, _ = run(r_session, data(tmp_path, d), "surv_km", PLAIN, group="group")
    assert all(t.name != "Log-rank test" for t in r.tables) and any("No log-rank test" in m for m in r.messages)


def test_P2_2_skewed_predictor_gives_different_profiles(r_session, tmp_path):
    g = np.random.default_rng(3)
    x = np.r_[np.zeros(70), g.uniform(0.5, 9, 30).round(2)]
    d = {"day": g.integers(1, 40, 100), "status": g.integers(0, 2, 100), "x": x}
    r, _ = run(r_session, data(tmp_path, d, ("status",)), "surv_cox", PLAIN, predictors="x")
    c = table(r, "Adjusted survival curves")
    assert not c.duplicated(["group", "time"]).any()


def test_P2_3_duplicate_labels_of_the_status(r_session, tmp_path):
    ds = data(tmp_path, {"day": range(1, 13), "status": [0, 1, 2] * 4})
    ds.var("status").value_labels = {0: "Left", 1: "Event", 2: "Left"}
    r, _ = run(r_session, ds, "surv_cif")
    assert table(r, "Cumulative incidence summary").events.tolist() == [4, 4]


def test_P2_6_no_confirmation_is_claimed_without_competing_rows(r_session, tmp_path):
    ds = data(tmp_path, {"day": range(1, 13), "status": [0, 1, 2] * 4})
    from statexplore.core.derive import FilterSpec

    ds.add_filter(FilterSpec("status", "!=", 2))
    r, _ = run(r_session, ds, "surv_km")
    assert not any("as you confirmed" in m for m in r.messages)


def test_P3_strata_are_not_limited_to_twelve_and_different_ends_are_mentioned(r_session, tmp_path):
    g = np.random.default_rng(5)
    d = {"day": g.integers(1, 30, 300), "status": g.integers(0, 2, 300), "x": g.normal(size=300).round(2), "w": [f"w{i % 15:02d}" for i in range(300)]}
    r, _ = run(r_session, data(tmp_path, d, ("status", "w")), "surv_cox", PLAIN, predictors="x", strata="w")
    assert len(table(r, "Coefficients")) == 1
    d = {"day": [1, 2, 3, 4, 5, 6, 7, 8], "status": [1, 2, 0, 1, 2, 0, 1, 0], "group": [0] * 4 + [1] * 4}
    r, _ = run(r_session, data(tmp_path, d), "surv_cif", group="group")
    assert any("last time differs" in m for m in r.messages)
