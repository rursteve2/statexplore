"""v1.9.0 counts and diagnostic accuracy: one test per finding of the independent review of commit c6af606d."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_v190_counts import FX, REASON, SPEC, load, near, run
from test_v190_survival import data, table

from statexplore.analysis import accuracy as A
from statexplore.analysis.counts import infinite_parts
from statexplore.analysis.framework import AnalysisInputError, run_analysis, validate

pytestmark = pytest.mark.r
DX = {s.key: s for s in A.specs()}
REVIEW = Path(__file__).parent / "fixtures" / "v190" / "review"
PARTS = {"cnt_zi": "Extra-zero part", "cnt_hurdle": "Any-event part"}


@pytest.mark.parametrize("key,dist", [("cnt_zi", "poisson"), ("cnt_zi", "nb2"), ("cnt_hurdle", "poisson"), ("cnt_hurdle", "nb2"), ("cnt_trunc", "nb2")])
@pytest.mark.parametrize("shift,scale", [(900, 400), (2020, 3), (0, 1e-4)])
def test_P0_1_P1_1_results_do_not_depend_on_the_units_of_a_predictor(r_session, tmp_path, key, dist, shift, scale):
    d = pd.read_csv(FX / ("truncated.csv" if key == "cnt_trunc" else "counts2.csv"))
    zero = ["x"] if key != "cnt_trunc" else []
    a, _ = run(r_session, data(tmp_path, d, ("group", "unit")), key, dist, ["group", "x"], zero)
    b, _ = run(r_session, data(tmp_path, d.assign(x=shift + scale * d.x), ("group", "unit")), key, dist, ["group", "x"], zero)
    for t in ("Count part", *([PARTS[key]] if zero else [])):
        x, y = table(a, t), table(b, t)
        near(x.z[1:], y.z[1:], 1e-5), near(x.B[1:-1], y.B[1:-1], 1e-6), near([x.B.iloc[-1]], [y.B.iloc[-1] * scale], 1e-6), near([x.se.iloc[-1]], [y.se.iloc[-1] * scale], 1e-6)
    near(table(a, "Predicted means")["mean"], table(b, "Predicted means")["mean"], 1e-6)
    near(table(a, "Influence").largest_change_in_se[:1], table(b, "Influence").largest_change_in_se[:1], 0.6)


def test_P1_1_year_and_products_of_large_predictors(r_session, tmp_path):
    g = np.random.default_rng(4)
    n = 500
    d = pd.DataFrame({"year": g.integers(2015, 2025, n), "age": g.normal(50, 15, n).round(), "bmi": g.normal(27, 5, n).round(1)})
    d["count"] = np.where(g.random(n) < 0.3, 0, g.poisson(g.gamma(2, np.exp(0.5 + 0.02 * (d.age - 50)) / 2)))
    ds = data(tmp_path, d, ())
    for v, o in ((["year"], {}), (["age", "bmi"], {"interactions": "two_way"})):
        for k in ("cnt_zi", "cnt_hurdle"):
            r, _ = run_analysis(r_session, ds, SPEC[k], {"dependent": ["count"], "predictors": v}, {"dist": "nb2", **o})
            assert r.status.value in ("ok", "warning"), (k, v, r.messages)


def test_P1_2_predicted_means_are_for_the_median_exposure(r_session, tmp_path):
    ds = load(tmp_path, "counts2")
    a, _ = run(r_session, ds, "cnt_hurdle", "nb2", ["group"], [], unit=1)
    b, _ = run(r_session, ds, "cnt_hurdle", "nb2", ["group"], [], unit=1000)
    for c in ("mean", "overall_ratio", "probability_of_zero"):
        near(table(a, "Predicted means")[c].dropna(), table(b, "Predicted means")[c].dropna(), 1e-6)
    assert table(a, "Predicted means").exposure[0] == pd.read_csv(FX / "counts2.csv").hours.median()
    assert "the median" in next(t for t in a.tables if t.name == "Predicted means").notes


def test_P1_3_scores_at_a_decimal_cutoff(r_session, tmp_path):
    k = np.arange(40) % 8
    d = pd.DataFrame({"reference": [1, 0] * 20, "s": 0.1 * k, "t": k})                # 0.1 * 3 is not 0.3 in binary
    ds = data(tmp_path, d, ("reference",))
    v = {"reference": ["reference"]}
    for o, c in (("lower", 3), ("higher", 3), ("higher", 6), ("lower", 7)):
        a, _ = run_analysis(r_session, ds, DX["dx_table"], {**v, "score": ["s"]}, {"case": 1, "noncase": 0, "cutoff": f"0.{c}", "direction": o})
        b, _ = run_analysis(r_session, ds, DX["dx_table"], {**v, "score": ["t"]}, {"case": 1, "noncase": 0, "cutoff": str(c), "direction": o})
        assert table(a, "Test against reference").equals(table(b, "Test against reference"))
    d["sum"] = d.s + 0.1 * (k[::-1])
    d["whole"] = k + k[::-1]
    ds = data(tmp_path, d, ("reference",))
    a, b = (run_analysis(r_session, ds, DX["dx_roc"], {**v, "score": [x]}, {"case": 1, "noncase": 0})[0] for x in ("sum", "whole"))
    assert len(table(a, "ROC curve")) == len(table(b, "ROC curve")) and table(a, "Area under the curve").auc[0] == table(b, "Area under the curve").auc[0]


def test_P2_1_exposure_may_explain_any_event(r_session, tmp_path):
    r, _ = run(r_session, load(tmp_path, "counts2"), "cnt_hurdle", "nb2", ["group"], ["hours"])
    assert table(r, "Any-event part").term[1] == "hours"
    with pytest.raises(AnalysisInputError, match="exposure cannot be a predictor of the count part"):
        validate(SPEC["cnt_hurdle"], load(tmp_path, "counts2"), {"dependent": ["count"], "predictors": ["hours"], "exposure": ["hours"]}, {})


def test_P2_2_a_better_solution_elsewhere_is_found(r_session, tmp_path):
    d = pd.read_csv(REVIEW / "localmax_81.csv")
    y = "count" if "count" in d else "y"
    r, _ = run_analysis(r_session, data(tmp_path, d, ("gr",)), SPEC["cnt_zi"], {"dependent": [y], "predictors": ["gr", "x"], "zero_predictors": ["x"]}, {"dist": "nb2"})
    assert r.status.value == "failed" and "Withheld" in " ".join(r.messages) or table(r, "Model fit").log_likelihood[0] > -120.47


def test_P2_3_no_bootstrap_limits_without_variance(r_session, tmp_path):
    d = pd.DataFrame({"reference": [1, 0, 0, 0], "s": [3, 1, 2, 2]})
    r, _ = run_analysis(r_session, data(tmp_path, d, ("reference",)), DX["dx_roc"], {"reference": ["reference"], "score": ["s"]}, {"case": 1, "noncase": 0, "boot": 200})
    b = table(r, "Bootstrap").iloc[0]
    assert b.estimate == 1 and pd.isna(b.ci_low) and pd.isna(b.ci_high)


def test_P2_5_P3_notes_and_messages(r_session, tmp_path):
    r, _ = run(r_session, load(tmp_path, "truncated"), "cnt_trunc", "poisson", ["group"], reason=REASON)
    assert "counts of 1 or more" in next(t for t in r.tables if t.name == "Predicted means").notes
    d = pd.DataFrame({"count": [0, 0, 0, 0, 3, 0, 2, 1, 4, 0], "x": range(10), "unit": ["A"] * 4 + ["B"] * 6})
    assert "extra-zero part (a group has only zeros)" in infinite_parts("cnt_zi", data(tmp_path, d, ("unit",)),
                                                                       {"dependent": ["count"], "predictors": ["x"], "zero_predictors": ["unit"]}, {})
    d = pd.DataFrame({"reference": [1, 0] * 10, "s": [1, 1, 2, 2] * 5})
    r, _ = run_analysis(r_session, data(tmp_path, d, ("reference",)), DX["dx_roc"], {"reference": ["reference"], "score": ["s"]}, {"case": 1, "noncase": 0})
    assert any("largest Youden index is 0" in m for m in r.messages)
    d = pd.DataFrame({"reference": [1] * 10 + [0] * 10, "s": [5] * 8 + [1] * 12})
    r, _ = run_analysis(r_session, data(tmp_path, d, ("reference",)), DX["dx_table"], {"reference": ["reference"], "score": ["s"]},
                        {"case": 1, "noncase": 0, "cutoff": "1.23456789", "prevalence": "2"})
    assert "not certain" in table(r, "Predictive values at an assumed prevalence").remark[0] and "1.23456789" in next(t for t in r.tables if t.name == "Test against reference").notes


def test_P3_6_large_counts_are_shown_in_classes(r_session, tmp_path):
    g = np.random.default_rng(2)
    y = np.where(g.random(400) < 0.3, 0, g.negative_binomial(3, 3 / 403, 400))
    r, _ = run_analysis(r_session, data(tmp_path, {"count": y, "x": g.normal(size=400).round(2)}, ()), SPEC["cnt_zi"], {"dependent": ["count"], "predictors": ["x"]}, {})
    t = table(r, "Observed and fitted counts")
    assert t["count"][0] == "0" and " to " in t["count"][2] and t.observed.iloc[-1] < 0.15
    assert t.observed.sum() == pytest.approx(1) and t.fitted.sum() == pytest.approx(1) and abs(t.observed - t.fitted).max() < 0.06


# ---- check of the corrections (commit 1b4d7f21) ----------------------------------------------------------------------------

@pytest.mark.parametrize("key", ["cnt_zi", "cnt_hurdle"])
def test_R2_3_products_of_predictors_far_from_zero(r_session, tmp_path, key):
    g = np.random.default_rng(4)
    n = 600
    d = pd.DataFrame({"age": g.normal(60, 15, n).round(), "year": g.integers(2015, 2025, n)})
    d["count"] = np.where(g.random(n) < 0.3, 0, g.poisson(g.gamma(2, np.exp(0.6 + 0.01 * (d.age - 60)) / 2)))
    a, b = (run_analysis(r_session, data(tmp_path, x, ()), SPEC[key], {"dependent": ["count"], "predictors": ["age", "year"]}, {"dist": "nb2", "interactions": "two_way"})[0]
            for x in (d, d.assign(age=d.age - 60, year=d.year - 2020)))
    assert a.status.value in ("ok", "warning"), a.messages
    x, y = table(a, "Count part").iloc[-1], table(b, "Count part").iloc[-1]
    assert np.allclose([x.B, x.se], [y.B, y.se], rtol=1e-4)


def test_R2_4_starting_values_are_quiet_and_quick(r_session, tmp_path):
    import time

    g, said = np.random.default_rng(12), 0
    t = time.perf_counter()
    for _ in range(8):
        n = 400
        x, z = g.normal(size=n).round(2), g.normal(size=n).round(2)
        y = np.where(g.random(n) < 1 / (1 + np.exp(0.8 - 0.8 * z)), 0, g.poisson(g.gamma(2, np.exp(0.9 + 0.3 * x) / 2)))
        r, _ = run_analysis(r_session, data(tmp_path, {"count": y, "x": x, "z": z}, ()), SPEC["cnt_zi"],
                            {"dependent": ["count"], "predictors": ["x", "z"], "zero_predictors": ["x", "z"]}, {"dist": "nb2"})
        said += any("starting values" in m for m in r.messages)
    assert said <= 1 and (time.perf_counter() - t) / 8 < 5


def test_R2_P3_median_exposure_is_named_once(r_session, tmp_path):
    r, _ = run(r_session, load(tmp_path, "counts2"), "cnt_hurdle", "nb2", ["group"], ["hours"])
    h = pd.read_csv(FX / "counts2.csv").hours.median()
    assert f"hours = {h:g}" in next(t for t in r.tables if t.name == "Predicted means").notes


# ---- last check (commit ea87d7ff) -------------------------------------------------------------------------------------------

def test_R3_1_group_of_zeros_in_the_count_part_of_a_hurdle_model(tmp_path):
    g = np.random.default_rng(1)
    d = pd.DataFrame({"count": np.r_[g.poisson(1.2, 185), np.zeros(15)], "unit": ["A"] * 100 + ["B"] * 85 + ["C"] * 15})
    v = {"dependent": ["count"], "predictors": ["unit"]}
    assert infinite_parts("cnt_hurdle", data(tmp_path, d, ("unit",)), v, {}) == ["count part (a group has only zeros)"]
    assert infinite_parts("cnt_hurdle", data(tmp_path, d[d.unit != "C"], ("unit",)), v, {}) == []


def test_R3_2_no_short_script_for_a_solution_from_special_starting_values(r_session, tmp_path):
    from statexplore.export.edu_code import NOT_AVAILABLE, for_result

    r, _ = run(r_session, load(tmp_path, "counts2"), "cnt_zi", "nb2", ["group"], [])
    assert for_result(r).status != NOT_AVAILABLE
    r.messages.append("Check: The usual starting values led to a worse solution than others; the best one found is used.")
    e = for_result(r)
    assert e.status == NOT_AVAILABLE and "starting values" in e.reason
