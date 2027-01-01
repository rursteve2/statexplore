"""v1.9.0 survival: one test per finding of the independent review of commit 145bcb2e."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_v190_survival import SPEC, data, run, table

from statexplore.analysis.framework import AnalysisInputError, run_analysis, validate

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


# ---- second review (commit c6af606d): Fine-Gray, start-stop, late entry, accelerated failure time ---------------------------

REVIEW = Path(__file__).parent / "fixtures" / "v190" / "review"


@pytest.mark.parametrize("name,b,scale", [("aft38", (-0.047, -0.073), 0.671), ("nullbad", (0.104, None), 0.83)])
def test_R2_P0_1_weibull_never_shows_a_failed_start(r_session, tmp_path, name, b, scale):
    d = pd.read_csv(REVIEW / f"{name}.csv")
    ds = data(tmp_path, d, ("e", "g"))
    for dist in ("weibull", "lognormal"):
        r, _ = run(r_session, ds, "surv_aft", {**PLAIN, "dist": dist}, time="t", status="e", predictors=["g", "x"])
        c = table(r, "Distributions compared").set_index("distribution")
        assert (abs(c.AIC - c.AIC["exponential"]) < 20).all()
        if dist == "weibull":
            t = table(r, "Coefficients")
            for got, want in zip(t.B[1:], b):
                assert want is None or abs(got - want) < 0.002
            assert abs(table(r, "Time distribution").scale[0] - scale) < 0.006 and table(r, "Model fit").lr_chi2[0] > -1e-9


def test_R2_P0_1_many_small_data_sets(r_session, tmp_path):
    g, shown = np.random.default_rng(11), 0
    for _ in range(40):
        n = int(g.integers(40, 150))
        t = np.round(30 * g.weibull(1.3, n), 1) + 0.1
        end = g.uniform(1, 12)
        d = {"day": np.minimum(t, round(end, 1)), "status": (t <= end).astype(int), "g": g.integers(0, 2, n), "x": g.normal(size=n).round(2)}
        if d["status"].sum() < 4:
            continue
        ds = data(tmp_path, d, ("status", "g"))
        try:
            r, _ = run_analysis(r_session, ds, SPEC["surv_aft"], {"time": ["day"], "status": ["status"], "predictors": ["g", "x"]}, {"event": 1, "censored": 0})
        except AnalysisInputError:
            continue                                              # a group without events
        if r.status.value == "failed":
            assert "Withheld" in " ".join(r.messages)
            continue
        shown += 1
        s = table(r, "Time distribution")
        assert 0.1 < s.scale[0] < 10 and s.se_log_scale[0] > 1e-3 and table(r, "Model fit").lr_chi2[0] > -1e-6
    assert shown > 25


def test_R2_P2_1_solvable_data_are_not_refused_and_the_reason_is_right(r_session, tmp_path):
    d = pd.read_csv(REVIEW / "heavy.csv")
    r, _ = run(r_session, data(tmp_path, d, ("status", "g")), "surv_aft", PLAIN, predictors=["g", "x"])
    assert abs(table(r, "Model fit").log_likelihood[0] + 27.99) < 0.01
    d = {"day": [5] * 6 + [1, 2, 3, 4], "status": [1] * 6 + [0] * 4, "x": [1, 2, 3, 4, 5, 6, 3, 2, 5, 1]}
    r, _ = run_analysis(r_session, data(tmp_path, d, ("status",)), SPEC["surv_aft"], {"time": ["day"], "status": ["status"], "predictors": ["x"]}, {"event": 1, "censored": 0})
    assert r.status.value == "failed" and "all events at one time" in " ".join(r.messages)


@pytest.mark.parametrize("late", [True, False])
def test_R2_P1_1_groups_that_were_never_at_risk_together(r_session, tmp_path, late):
    d = {"day": [3, 4, 5, 6, 13, 14, 15, 16], "entry": [0] * 4 + [10] * 4, "status": [1, 1, 0, 1, 1, 1, 0, 1], "group": list("aaaabbbb")}
    if not late:
        d = {"day": [5] * 4 + [3] * 4, "status": [1] * 4 + [0] * 4, "group": list("aabbaabb")}
    r, _ = run(r_session, data(tmp_path, d), "surv_km", PLAIN, group="group", **({"entry": "entry"} if late else {}))
    assert len(table(r, "Survival summary")) == 2 and any("No log-rank test" in m for m in r.messages)


def test_R2_P1_2_rows_with_missing_predictors(r_session, tmp_path):
    d = pd.DataFrame({"id": list("AAABBCCDEF"), "start": [1, 4, 9, 0, 3, 0, 2, 0, 0, 0], "stop": [4, 9, 12, 3, 8, 2, 6, 7, 5, 9],
                      "status": [1, 0, 1, 0, 1, 0, 0, 1, 1, 0], "x": [None, 1, 2, 3, 1, 2, 2, 4, 3, 1]})
    v = {"entry": ["start"], "time": ["stop"], "status": ["status"], "id": ["id"], "predictors": ["x"]}
    o = {"event": 1, "censored": 0, "competing": None, "known_confirmed": True}
    with pytest.raises(AnalysisInputError, match="s05.ss.after_end"):
        validate(SPEC["surv_cox_ss"], data(tmp_path, d, ("status", "id")), v, o)
    d2 = d.assign(status=[0, 0, 1, 0, 1, 0, 0, 1, 1, 0], start=[1, 3, 9, 0, 3, 0, 2, 0, 0, 0])
    with pytest.raises(AnalysisInputError, match="s05.ss.overlap"):
        validate(SPEC["surv_cox_ss"], data(tmp_path, d2, ("status", "id")), v, o)
    d3 = d.assign(status=[0, 0, 1, 0, 1, 0, 0, 1, 1, 0], x=[2, 1, None, 3, 1, 2, 2, 4, 3, 1])
    r, _ = run(r_session, data(tmp_path, d3, ("status", "id")), "surv_cox_ss", {**PLAIN, "known_confirmed": True}, entry="start", time="stop", id="id", predictors="x")
    assert any("a predictor is missing: 1 (persons: 1; rows with the event: 1)" in m for m in r.messages), r.messages
    d4 = d3.assign(x=1.5, status=[0, 0, None, 0, 1, 0, 0, 1, 1, 0]).assign(x=[2, 1, 4, 3, 1, 2, 2, 4, 3, 1])
    r, _ = run(r_session, data(tmp_path, d4, ("status", "id")), "surv_cox_ss", {**PLAIN, "known_confirmed": True}, entry="start", time="stop", id="id", predictors="x")
    assert any("Rows without a known start, end or ending: 1 (persons: 1)" in m for m in r.messages), r.messages


def test_R2_P2_2_rounding_noise_in_times(r_session, tmp_path):
    g = np.random.default_rng(6)
    k = g.integers(1, 30, 120)
    noisy = [0.1 * i if j % 2 else i / 10 for j, i in enumerate(k)]
    base = {"status": g.integers(0, 3, 120), "x": g.normal(size=120).round(2), "group": g.integers(0, 2, 120)}
    a, b = (data(tmp_path, {"day": t, "zero": [0] * 120, **base}) for t in (noisy, [i / 10 for i in k]))
    for key, o, v, t in (("surv_fg", {}, {"predictors": "x"}, "Coefficients"), ("surv_km", NET, {"group": "group", "entry": "zero"}, "Log-rank test"),
                         ("surv_km", NET, {"group": "group"}, "Log-rank test"), ("surv_cox", {}, {"predictors": "x"}, "Coefficients")):
        x, y = (table(run(r_session, d, key, o, **v)[0], t) for d in (a, b))
        assert np.allclose(x.select_dtypes("number"), y.select_dtypes("number"), rtol=0, atol=1e-10), key
    d = data(tmp_path, {"id": [1, 1, 2, 3], "start": [0, 0.3, 0, 0], "stop": [0.1 + 0.2, 1, 0.8, 0.6], "status": [0, 1, 1, 0], "x": [1, 1, 2, 3]}, ("status",))
    validate(SPEC["surv_cox_ss"], d, {"entry": ["start"], "time": ["stop"], "status": ["status"], "id": ["id"], "predictors": ["x"]}, {"event": 1, "censored": 0})


def test_R2_P2_3_changing_strata_need_confirmation(tmp_path):
    d = {"id": [1, 1, 2, 3], "start": [0, 3, 0, 0], "stop": [3, 7, 5, 6], "status": [0, 1, 1, 0], "x": [1, 1, 2, 3], "s": ["a", "b", "a", "b"]}
    v = {"entry": ["start"], "time": ["stop"], "status": ["status"], "id": ["id"], "predictors": ["x"], "strata": ["s"]}
    with pytest.raises(AnalysisInputError, match="s05.ss.future"):
        validate(SPEC["surv_cox_ss"], data(tmp_path, d, ("status", "s")), v, {"event": 1, "censored": 0})


def test_R2_P2_4_weights_that_fall_to_zero(r_session, tmp_path):
    g = np.random.default_rng(8)
    t = np.r_[g.integers(1, 4, 40), g.integers(1, 31, 60)]
    s = np.r_[g.choice([1, 2], 30), [0] * 10, g.integers(0, 3, 60)]
    t[30:40] = 3
    r, _ = run(r_session, data(tmp_path, {"day": t, "status": s, "c": ["a"] * 40 + ["b"] * 60, "x": g.normal(size=100).round(2)}, ("status", "c")),
               "surv_fg", predictors="x", censor_group="c")
    w = table(r, "Weights").iloc[0]
    assert w.weight_falls_to_0 == int((s[:30] == 2).sum()) and w.smallest_weight == 0 and any("no longer count" in m for m in r.messages)


def test_R2_P3_texts(r_session, tmp_path):
    from statexplore.analysis.interpret import brief

    d = pd.read_csv("tests/fixtures/v190/survival/cohort.csv")
    ds = data(tmp_path, d.assign(e=(d.day * 0.5).round() + 1).assign(day=d.day + 20), ("status", "group", "unit"))
    r, _ = run(r_session, ds, "surv_km", NET, entry="e")
    assert any("Nobody was observed before time" in m for m in r.messages) and "net results" in brief(r)
    with pytest.raises(AnalysisInputError, match="s06.aft.competing"):
        validate(SPEC["surv_aft"], ds, {"time": ["day"], "status": ["status"], "predictors": ["age"]}, {"event": 1, "censored": 0, "competing": 2})
    ds = data(tmp_path, {"day": range(1, 13), "status": [0, 1, 2] * 4})
    ds.var("status").value_labels = {0: "Left", 1: "Ended", 2: "Ended"}
    r, _ = run(r_session, ds, "surv_cif")
    assert table(r, "Cumulative incidence summary").outcome.nunique() == 2


# ---- check of the corrections (commit 1b4d7f21) ----------------------------------------------------------------------------

def test_R3_1_time_ratios_with_predictors_of_large_mean(r_session, tmp_path):
    d = pd.read_csv(REVIEW / "ref_birthyear.csv")
    y = next(c for c in d if "year" in c.lower() or c in ("x", "by"))
    t, e = next(c for c in d if c in ("day", "t", "time")), next(c for c in d if c in ("status", "e", "event"))
    for dist in ("weibull", "exponential", "lognormal"):
        a, b = (run(r_session, data(tmp_path, d.assign(**{y: d[y] - k}), (e,)), "surv_aft", {**PLAIN, "dist": dist}, time=t, status=e, predictors=y)[0] for k in (0, 1950))
        x, z = (table(r, "Coefficients").iloc[1] for r in (a, b))
        assert np.allclose([x.B, x.se, x.p], [z.B, z.se, z.p], rtol=1e-5) and (table(a, "Distributions compared").remark == "").all()
    g = np.random.default_rng(3)
    n = 120
    d = pd.DataFrame({"g": g.integers(0, 2, n), "year": g.integers(2010, 2026, n), "bp": g.normal(135, 15, n).round()})
    d["t"] = (20 * np.exp(0.3 * d.g + 0.02 * (d.year - 2018)) * g.weibull(1.4, n)).round(2) + 0.01
    d["e"] = (g.random(n) < 0.7).astype(int)
    for dist in ("weibull", "lognormal"):
        run(r_session, data(tmp_path, d, ("e", "g")), "surv_aft", {**PLAIN, "dist": dist, "interactions": "full"}, time="t", status="e", predictors=["g", "year", "bp"])


def test_R3_4_infinite_ratio_check_uses_rounded_times(r_session, tmp_path):
    d = {"day": [3.3, 1.1 + 2.2, 1, 2, 2.5, 5, 6], "status": [0, 1, 1, 1, 1, 0, 0], "x": [1, 0, 1, 1, 1, 0, 0]}
    r, _ = run(r_session, data(tmp_path, d, ("status",)), "surv_cox", PLAIN, predictors="x")
    assert table(r, "Coefficients").hazard_ratio[0] == pytest.approx(4.34, abs=0.01)


def test_R3_5_late_entry_messages(r_session, tmp_path):
    d = {"entry": [0, 0, 0, 5, 5, 5, 5], "day": [2, 3, 5, 7, 8, 9, 10], "status": [1, 0, 1, 1, 0, 1, 0]}
    r, _ = run(r_session, data(tmp_path, d, ("status",)), "surv_km", PLAIN, entry="entry")
    assert not any("nobody was at risk just after" in m for m in r.messages)
    d = {"entry": [0] * 5 + [10] * 5, "day": [3, 11, 12, 14, 15, 11, 13, 14, 16, 17], "status": [1] * 10, "group": list("aaaaabbbbb")}
    r, _ = run(r_session, data(tmp_path, d), "surv_km", {**PLAIN, "censored": None}, entry="entry", group="group")
    assert any("before time 10 in group b" in m for m in r.messages) and not any("in group a" in m for m in r.messages)
