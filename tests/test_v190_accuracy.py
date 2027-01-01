"""v1.9.0 group C (diagnostic accuracy) against independent values (tests/fixtures/v190/accuracy: numpy only, written before this code),
and the refusals. Tolerance 1e-10 (direct formulas)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_v190_survival import data, table

from statexplore.analysis.accuracy import _ROC, prevalences, specs
from statexplore.analysis.framework import AnalysisInputError, run_analysis, validate

FX = Path(__file__).parent / "fixtures" / "v190" / "accuracy"
REF = json.loads((FX / "expected.json").read_text(encoding="utf-8"))
SPEC = {s.key: s for s in specs()}
CODES = {"case": 1, "noncase": 0}


def near(a, b, tol=1e-10):
    a, b = (np.array([np.nan if x is None else x for x in np.atleast_1d(np.asarray(v, object))], float) for v in (a, b))
    assert a.shape == b.shape and (np.isnan(a) == np.isnan(b)).all() and np.nanmax(np.abs(a - b), initial=0) <= tol, (a, b)


def load(tmp_path, name, **kw):
    return data(tmp_path, pd.read_csv(FX / f"{name}.csv").assign(**kw), ("reference", "sample", "result"))


def run(s, ds, key, _raw=False, **o):
    v = {"reference": ["reference"], **{k: [o.pop(k)] for k in ("score", "score2", "group", "result", "id") if k in o}}
    r, art = run_analysis(s, ds, SPEC[key], v, {**CODES, **o})
    assert r.status.value in ("ok", "warning"), r.messages
    return r


def compare_2x2(r, ref):
    t = table(r, "Test against reference")
    assert [t.condition_present[0], t.condition_present[1], t.condition_absent[0], t.condition_absent[1]] == [ref[k] for k in ("TP", "FN", "FP", "TN")]
    a = table(r, "Accuracy")
    for i, k in enumerate(("sensitivity", "specificity", "ppv", "npv", "accuracy")):
        assert (a["count"][i], a["of"][i]) == (ref[k]["numerator"], ref[k]["denominator"])
        near([a.estimate[i], a.ci_low[i], a.ci_high[i]], [ref[k]["estimate"], ref[k]["lower"], ref[k]["upper"]])
    lr = table(r, "Likelihood ratios")
    for i, k in enumerate(("lr_positive", "lr_negative", "diagnostic_odds_ratio")):
        x = ref[k]
        if x["estimate"] == "inf":
            assert pd.isna(lr.estimate[i]) and lr.remark[i].startswith("infinite")
        elif x["estimate"] is None:
            assert pd.isna(lr.estimate[i]) and lr.remark[i].startswith("undefined")
        else:
            near([lr.estimate[i], lr.ci_low[i], lr.ci_high[i]], [x["estimate"], x["lower"], x["upper"]])
    if ref.get("at_prevalence"):
        p = table(r, "Predictive values at an assumed prevalence")
        for i, x in enumerate(ref["at_prevalence"].values()):
            near([p.positive_predictive_value[i], p.ppv_ci_low[i], p.ppv_ci_high[i]], [x["ppv"]["estimate"], x["ppv"]["lower"], x["ppv"]["upper"]])
            near([p.negative_predictive_value[i], p.npv_ci_low[i], p.npv_ci_high[i]], [x["npv"]["estimate"], x["npv"]["lower"], x["npv"]["upper"]])


@pytest.mark.r
@pytest.mark.parametrize("name,block,rule", [("screen", "screen", k) for k in REF["screen"]["cutoffs"]] + [("roc200", "roc200", k) for k in REF["roc200"]["cutoffs_own_rows"]])
def test_D01_to_D04_one_cutoff(r_session, tmp_path, name, block, rule):
    score, sign, cut = rule.split()
    ref = REF[block]["cutoffs" if name == "screen" else "cutoffs_own_rows"][rule]
    r = run(r_session, load(tmp_path, name), "dx_table", score=score, cutoff=cut, direction="higher" if sign == ">=" else "lower", prevalence="1, 10, 35")
    compare_2x2(r, ref)


@pytest.mark.r
@pytest.mark.parametrize("case", list(REF["edges"]["zero_cells"]))
def test_D11_zero_cells(r_session, tmp_path, case):
    ref = REF["edges"]["zero_cells"][case]
    rows = [(1, "pos")] * ref["TP"] + [(1, "neg")] * ref["FN"] + [(0, "pos")] * ref["FP"] + [(0, "neg")] * ref["TN"]
    d = pd.DataFrame(rows, columns=["reference", "result"])
    ds = data(tmp_path, d, ("reference", "result"))
    if {ref["TP"] + ref["FN"], ref["FP"] + ref["TN"]} & {0}:
        with pytest.raises(AnalysisInputError, match="d01.class.empty|same value"):
            run(r_session, ds, "dx_table", result="result", positive="pos", negative="neg")
        return
    if d.result.nunique() == 1:                                    # everybody has the same result: use a score instead of categories
        ds = data(tmp_path, d.assign(s=(d.result == "pos").astype(int)), ("reference",))
        r = run(r_session, ds, "dx_table", score="s", cutoff="1")
    else:
        r = run(r_session, ds, "dx_table", result="result", positive="pos", negative="neg")
    compare_2x2(r, {k: v for k, v in ref.items() if k != "at_prevalence"})


def compare_auc(t, i, ref):
    a = ref["auc"]
    assert (t.with_condition[i], t.without_condition[i]) == (a["n_cases"], a["n_controls"])
    near([t.auc[i], t.se[i]], [a["auc"], a["se"] or None])
    w, g = a["wald_clipped"] or [None, None], a["logit"] or [None, None]
    near([t.ci_low[i], t.ci_high[i], t.logit_ci_low[i], t.logit_ci_high[i]], [*w, *g])


def compare_curve(r, label, ref):
    c = table(r, "ROC curve")
    c = c[c.curve == label]
    near(c.cutoff, [x["threshold"] for x in ref["roc"]])
    assert c.true_positive.tolist() == [x["TP"] for x in ref["roc"]] and c.false_positive.tolist() == [x["FP"] for x in ref["roc"]]
    near(c.specificity, [x["specificity"] for x in ref["roc"]])
    y = table(r, "Cutoffs with the largest Youden index")
    near(y[y.curve == label].cutoff, ref["youden"]["cutoffs"])


@pytest.mark.r
def test_D05_D06_two_scores_of_the_same_people(r_session, tmp_path):
    for name, a, b in (("screen", "scoreA", "scoreB"), ("roc200", "scoreA_common_rows", "scoreB_common_rows")):
        r = run(r_session, load(tmp_path, name), "dx_roc", score="scoreA", score2="scoreB", id="id")
        t, p = table(r, "Area under the curve"), REF[name]["paired"]
        for i, k in enumerate((a, b)):
            compare_auc(t, i, REF[name][k]), compare_curve(r, ("scoreA", "scoreB")[i], REF[name][k])
        c = table(r, "Comparison").iloc[0]
        near([c.difference, c.se, c.z, c.p, c.ci_low, c.ci_high], [p[k] for k in ("difference", "se", "z", "p", "lower", "upper")])


@pytest.mark.r
def test_D07_direction_is_used_and_never_changed(r_session, tmp_path):
    r = run(r_session, load(tmp_path, "screen"), "dx_roc", score="scoreA", direction="lower")
    compare_auc(table(r, "Area under the curve"), 0, REF["screen"]["scoreA_low_is_positive"])
    compare_curve(r, "scoreA", REF["screen"]["scoreA_low_is_positive"])
    assert any("below 0.5" in m for m in r.messages)


@pytest.mark.r
def test_D08_two_groups_of_different_people(r_session, tmp_path):
    r = run(r_session, load(tmp_path, "unpaired"), "dx_roc", score="score", group="sample", id="id")
    for i, g in enumerate(("S1", "S2")):
        compare_auc(table(r, "Area under the curve"), i, REF["unpaired"][g])
    c, p = table(r, "Comparison").iloc[0], REF["unpaired"]["comparison"]
    near([c.difference, c.se, c.z, c.p, c.ci_low, c.ci_high], [p[k] for k in ("difference", "se", "z", "p", "lower", "upper")])


@pytest.mark.r
def test_D10_no_interval_without_variance(r_session, tmp_path):
    for name, k in (("edge_perfect", "perfect"), ("edge_constant", "constant"), ("edge_one_case", "one_case")):
        r = run(r_session, load(tmp_path, name), "dx_roc", score="score")
        compare_auc(table(r, "Area under the curve"), 0, REF["edges"][k])
        assert any("no interval" in m for m in r.messages)
    with pytest.raises(AnalysisInputError, match="d01.class.empty|same value|not a category"):
        run(r_session, load(tmp_path, "edge_no_cases"), "dx_roc", score="score")
    d = pd.read_csv(FX / "screen.csv")
    r = run(r_session, data(tmp_path, d.assign(copy=d.scoreA * 2), ("reference",)), "dx_roc", score="scoreA", score2="copy")
    c = table(r, "Comparison").iloc[0]
    assert c.difference == 0 and pd.isna(c.p) and c.remark.startswith("no test")


@pytest.mark.r
def test_D12_everybody_is_counted_with_a_reason(r_session, tmp_path):
    d = pd.read_csv(FX / "roc200.csv")
    r = run(r_session, load(tmp_path, "roc200"), "dx_roc", score="scoreA", score2="scoreB")
    t, x = table(r, "People used and left out").set_index("reason"), REF["roc200"]["exclusions"]
    assert t.people["used"] == x["n_used_paired"] == r.n_used and t.people.sum() == len(d)
    assert t.people["reference missing"] == len(x["missing_reference_ids"])
    left = ", ".join(t["rows"][1:]).split(", ")
    assert sorted(int(i) for i in left if i) == sorted(x["excluded_from_paired_ids"])


@pytest.mark.r
def test_D13_all_best_cutoffs(r_session, tmp_path):
    r = run(r_session, load(tmp_path, "youden_tie"), "dx_roc", score="score")
    compare_curve(r, "score", REF["youden_tie"])
    assert len(table(r, "Cutoffs with the largest Youden index")) == 2 and any("do not prefer one" in m for m in r.messages)


@pytest.mark.r
def test_D14_bootstrap(r_session, tmp_path):
    """The statistic on the stored resamples equals the reference; people are drawn within the classes; the seed gives the same limits."""
    b = REF["roc200"]["bootstrap"]
    (tmp_path / "x").mkdir()
    for n in ("roc200", "boot_indices"):
        (tmp_path / "x" / f"{n}.csv").write_bytes((FX / f"{n}.csv").read_bytes())
    p = (tmp_path / "x").as_posix()
    got = r_session.worker.run(f"""{_ROC}
d <- read.csv("{p}/roc200.csv"); i <- as.matrix(read.csv("{p}/boot_indices.csv")[, -1])
sx_result <- list(v = apply(i, 1, function(k) sx_auc(d$scoreA[k], d$reference[k]) - sx_auc(d$scoreB[k], d$reference[k])))""", packages=["stats"], isolate=True).result["v"]
    near(got, b["auc_differences"])
    ds = load(tmp_path, "roc200")
    a, c, e = (table(run(r_session, ds, "dx_roc", score="scoreA", score2="scoreB", boot=500, seed=s), "Bootstrap") for s in (7, 7, 8))
    assert a.equals(c) and not a.equals(e) and (a.valid == 500).all() and (a.failed == 0).all()
    assert abs(a.bootstrap_se[2] - REF["roc200"]["paired"]["se"]) < 0.006


@pytest.mark.parametrize("change,opts,rid", [
    (lambda d: d.assign(reference=[2, *d.reference[1:]]), {}, "d01.reference.unmapped"), (lambda d: d.assign(id=[2, *d.id[1:]]), {}, "d01.rows.repeated"),
    (lambda d: d, {"cutoff": ""}, "d02.cutoff.missing"), (lambda d: d, {"prevalence": "10, 120"}, "d04.prevalence.invalid")])
def test_refusals(tmp_path, change, opts, rid):
    ds = data(tmp_path, change(pd.read_csv(FX / "screen.csv")), ("reference",))
    with pytest.raises(AnalysisInputError, match=rid):
        validate(SPEC["dx_table"], ds, {"reference": ["reference"], "score": ["scoreA"], "id": ["id"]}, {**CODES, "cutoff": "6", **opts})


def test_D09_person_in_both_groups(tmp_path):
    d = pd.read_csv(FX / "unpaired.csv")
    d.loc[d.index[-1], "id"] = d.id[0]
    with pytest.raises(AnalysisInputError, match="d01.rows.repeated") as e:
        validate(SPEC["dx_roc"], data(tmp_path, d, ("reference", "sample")), {"reference": ["reference"], "score": ["score"], "group": ["sample"], "id": ["id"]}, dict(CODES))
    assert "1 persons are in more than one group" in str(e.value)


@pytest.mark.r
def test_D15_unfinished_follow_up_is_never_absent(r_session, tmp_path):
    d = pd.read_csv(FX / "screen.csv")
    d.loc[[0, 9], "reference"] = 9
    ds = data(tmp_path, d, ("reference",))
    r = run(r_session, ds, "dx_table", score="scoreA", cutoff="6", unclear=9)
    t = table(r, "People used and left out")
    assert t.people.tolist() == [14, 2] and "follow-up not finished" in t.reason[1] and t["rows"][1] == "1, 10"
    assert table(r, "Accuracy")["of"][4] == 14


def test_prevalences():
    assert prevalences("1; 10 , 35%") == [0.01, 0.1, 0.35] and prevalences("") == [] and prevalences(None) == []
    with pytest.raises(AnalysisInputError, match="decimal point"):
        prevalences("2,5")
