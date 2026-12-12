"""V15-PF07 (M09 / M10 / M13; MI-R01 - R05): the production analysis fitted in each fixed completed dataset by the
SAME production R body, per-imputation estimates / covariances / df against plain-R and numpy oracles, pooled values
against native mice 3.20.0 / mitml, and the adverse controls (failed fit, different sample, invalid category,
separation, offset twice, observed values changed, exposure changed, m = 1)."""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

import pandas as pd
import pytest

from statexplore.core.importers import import_file
from statexplore.mi import routes as R

FX = Path(__file__).parent / "fixtures" / "v150" / "V15-PF07"
EXP: dict[str, dict[str, float]] = {}
for _r in csv.DictReader((FX / "expected.csv").open(encoding="utf-8")):
    EXP.setdefault(_r["config"], {})[_r["key"]] = float(_r["expected"])
ADVERSE = {c["id"]: c for c in json.loads((FX / "adverse.json").read_text(encoding="utf-8"))}

CONFIGS = {
    "C01": R.MIAnalysisSpec("t_one_sample", {"dependent": ["y"]}, {"mu": 0.0}),
    "C02": R.MIAnalysisSpec("t_independent", {"dependent": ["y"], "group": ["grp"]}),
    "C03": R.MIAnalysisSpec("t_welch", {"dependent": ["y"], "group": ["grp"]}),
    "C04": R.MIAnalysisSpec("t_paired", {"first": ["post"], "second": ["pre"]}),
    "C05": R.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x1", "x2", "grp", "arm3"]},
                            contrasts={"arm3High-arm3Low": {"arm3=High": 1, "arm3=Low": -1}},
                            joint_tests={"arm3": ["arm3=Low", "arm3=High"],
                                         "all": ["x1", "x2", "grp=B", "arm3=Low", "arm3=High"]}),
    "C06": R.MIAnalysisSpec("ancova", {"dependent": ["y"], "factors": ["arm3"], "covariates": ["x1"]},
                            contrasts={"arm3High-arm3Low": {"arm3=High": 1, "arm3=Low": -1}},
                            joint_tests={"arm3": ["arm3=Low", "arm3=High"]}),
    "C07": R.MIAnalysisSpec("logistic", {"dependent": ["ybin"], "predictors": ["x1", "grp"]},
                            joint_tests={"all": ["x1", "grp=B"]}),
    "C08": R.MIAnalysisSpec("glm_poisson", {"dependent": ["count"], "predictors": ["x1", "grp"],
                                            "exposure": ["time"]}),
    "C09": R.MIAnalysisSpec("glm_poisson", {"dependent": ["count"], "predictors": ["x1", "grp"]}),
}


def _dataset(tmp_path, path=FX / "PF07_data.csv"):
    p = tmp_path / path.name
    p.write_bytes(path.read_bytes())
    ds = import_file(p)
    labels = {"grp": {1: "A", 2: "B"}, "arm3": {1: "Control", 2: "Low", 3: "High"}, "ybin": {0: "No", 1: "Yes"}}
    for v in ds.variables:
        if v in labels:
            ds.set_variable_field(v, "measure", "nominal")
            ds.var(v).value_labels = dict(labels[v])
        elif ds.var(v).storage.value == "numeric":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _completed(ds, path=FX / "PF07_completions.csv"):
    long = pd.read_csv(path, keep_default_na=True)
    out = []
    for i in sorted(long[".imp"].unique()):
        f = long[long[".imp"] == i].drop(columns=[".imp", ".id"]).reset_index(drop=True)
        f.index = ds.raw.index
        out.append(f)
    return out


def _native_name(ds, term_r: str) -> str:
    """R coefficient name in alias form -> the oracle's plain-R name (variable name + level label, no '=')."""
    amap = {v.alias: v.name for v in ds.variables.values()}
    return re.sub(r"v\d{3,4}", lambda m: amap.get(m.group(0), m.group(0)), term_r)


@pytest.fixture(scope="module")
def results(r_worker, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pf07")
    ds = _dataset(tmp)
    comp = _completed(ds)
    ident = R.SetIdentity(set_id="PF07-fixed", plan_id="fixture", plan_hash="n/a", m_planned=5)
    out = {}
    for cid, spec in CONFIGS.items():
        out[cid] = R.run(r_worker, ds, spec, comp, ident, workdir=tmp / cid)
    return ds, out


def _scale_err(actual, expected, scale):
    return abs(actual - expected) / scale


@pytest.mark.parametrize("cid", list(CONFIGS))
def test_MI_R01_R05_core_routes_per_imputation_fits_match_native(results, cid):
    ds, out = results
    rec = out[cid]
    assert rec["status"] in ("ok", "warning"), (rec.get("reason"), rec.get("message"))
    exp = EXP[cid]
    n = 0
    for p in rec["per_imputation"]:
        i = p["imputation"]
        assert p["status"] == "ok" and p["n"] == exp[f"imp{i}.n"]
        dfc = p["df_com"]
        assert (math.inf if dfc == "Inf" else float(dfc)) == pytest.approx(exp[f"imp{i}.dfcom"], rel=1e-12)
    # per-imputation estimates and SEs (stored per imputation); covariances through the pooled ubar
    for t in rec["terms"]:
        name = t["term_r"] if cid in ("C01", "C02", "C03", "C04") else _native_name(ds, t["term_r"])
        for p in rec["per_imputation"]:
            i = p["imputation"]
            se = math.sqrt(exp[f"imp{i}.cov[{name},{name}]"])
            assert _scale_err(p["estimates"][t["term"]], exp[f"imp{i}.{name}.est"], se) <= 1e-9, (name, i)
            assert _scale_err(p["se"][t["term"]], se, se) <= 1e-9
            n += 2
    assert n >= 10


POOLED = ("qbar", "ubar", "b", "t", "df", "riv", "lambda", "fmi", "se", "ci_low", "ci_high")


@pytest.mark.parametrize("cid", list(CONFIGS))
def test_MI_R01_R05_core_routes_pooled_match_mice(results, cid):
    ds, out = results
    rec = out[cid]
    exp = EXP[cid]
    checked = 0
    for t in rec["terms"]:
        name = t["term_r"] if cid in ("C01", "C02", "C03", "C04") else _native_name(ds, t["term_r"])
        se = exp[f"pooled.{name}.se"]
        for k in POOLED:
            got = t[k]
            got = math.inf if got == "Inf" else float(got)
            want = exp[f"pooled.{name}.{k}"]
            if k in ("qbar", "ci_low", "ci_high"):
                assert _scale_err(got, want, se) <= 1e-9, (name, k, got, want)
            else:
                assert abs(got - want) <= 1e-9 * abs(want), (name, k, got, want)
            checked += 1
        lp = exp[f"pooled.{name}.logp"]
        assert abs(t["log_p"] - lp) <= max(1e-9 * abs(lp), 1e-12)
        if f"pooled.{name}.ratio" in exp:
            for k, kk in (("estimate", "ratio"), ("ci_low", "ratio_low"), ("ci_high", "ratio_high")):
                want = exp[f"pooled.{name}.{kk}"]
                assert abs(math.log(t["ratio"][k]) - math.log(want)) <= 1e-9 * max(1.0, se), (name, k)
    assert checked >= 11
    assert rec["native_crosscheck"].startswith("mice::pool.scalar agrees")
    assert rec["identity"]["set_id"] == "PF07-fixed" and rec["m"] == 5


def test_MI_R03_contrasts_and_D1_joint_tests_match_mitml(results):
    ds, out = results
    for cid in ("C05", "C06"):
        rec = out[cid]
        exp = EXP[cid]
        con = next(c for c in rec["contrasts"] if c["name"] == "arm3High-arm3Low")
        se = exp["pooled.arm3High-arm3Low.se"]
        assert _scale_err(con["qbar"], exp["pooled.arm3High-arm3Low.qbar"], se) <= 1e-9
        for k in ("t", "df", "fmi"):
            assert con[k] == pytest.approx(exp[f"pooled.arm3High-arm3Low.{k}"], rel=1e-9)
        j = next(x for x in rec["joint_tests"] if x["name"] == "arm3")
        for k in ("F", "df1", "df2", "riv"):
            assert j[k] == pytest.approx(exp[f"D1[arm3].{k}"], rel=1e-9), (cid, k)
        assert j["log_p"] == pytest.approx(exp["D1[arm3].logp"], rel=1e-9)
        # the model-term test of arm3 is the same D1 (Type III-like Wald of the factor's columns)
        tt = next(x for x in rec["term_tests"] if x["term"] == "arm3")
        assert tt["F"] == pytest.approx(j["F"], rel=1e-12) and tt["method"] == "D1"
    j = next(x for x in out["C05"]["joint_tests"] if x["name"] == "all")
    assert j["F"] == pytest.approx(EXP["C05"]["D1[all].F"], rel=1e-9)
    assert j["df2"] == pytest.approx(EXP["C05"]["D1[all].df2"], rel=1e-9)
    j = next(x for x in out["C07"]["joint_tests"] if x["name"] == "all")
    assert j["F"] == pytest.approx(EXP["C07"]["D1[all].F"], rel=1e-9)
    assert j["df2"] == pytest.approx(EXP["C07"]["D1[all].df2"], rel=1e-9)


def test_MI_R03_ancova_intercept_not_pooled(results):
    _ds, out = results
    rec = out["C06"]
    assert "(Intercept)" not in [t["term_r"] for t in rec["terms"]]
    assert any("centring constant" in n for n in rec["notes"])


def test_MI_R04_R05_ratio_scale_and_declared_df(results):
    _ds, out = results
    for cid, ratio in (("C07", "odds_ratio"), ("C08", "rate_ratio"), ("C09", "count_ratio")):
        rec = out[cid]
        assert rec["ratio_name"] == ratio and rec["df_com"] == "Inf"
        for t in rec["terms"]:
            r = t["ratio"]
            assert r["ci_low"] < r["estimate"] < r["ci_high"]
            assert r["estimate"] == pytest.approx(math.exp(t["qbar"]), rel=1e-15)
            # never the mean of exponentiated per-imputation estimates
            mean_exp = sum(math.exp(v) for v in [p["estimates"][t["term"]] for p in rec["per_imputation"]]) / 5
            assert mean_exp != r["estimate"]
    assert out["C03"]["df_com"] == pytest.approx(EXP["C03"]["dfcom_declared"], rel=1e-12)
    assert any("minimum of the per-imputation Welch df" in n for n in out["C03"]["notes"])
    assert any("offset(log(exposure))" in n for n in out["C08"]["notes"])


def test_M13_pooled_record_carries_per_imputation_and_variance_components(results):
    _ds, out = results
    rec = out["C05"]
    assert rec["schema"] == R.RESULT_SCHEMA and rec["route_id"] == "MI-R03" and rec["capability_id"] == "mi.route.r03"
    assert len(rec["per_imputation"]) == 5 and len(rec["data_hashes"]) == 5
    assert rec["sample_flow"]["complete_cases_original"] < rec["sample_flow"]["rows_in_view"] == 160
    cov = rec["covariance"]
    k = len(cov["terms"])
    assert len(cov["T"]) == k and all(len(r) == k for r in cov["T"])
    assert {m["capability_id"] for m in rec["metric_refusals"]} >= {"mi.metric.r_squared",
                                                                    "mi.metric.information_criteria"}
    assert "sx_mi_body <- quote({" in rec["script"]


# ------------------------------------------------------------------------------------------------- adverse

def _adverse_completed(ds, case):
    return _completed(ds, FX / "adverse" / case["file"])


def test_MI_R05_failed_fit_withholds_pool(r_worker, tmp_path):
    ds = _dataset(tmp_path)
    case = ADVERSE["AD1"]
    rec = R.run(r_worker, ds, CONFIGS["C08"], _adverse_completed(ds, case), workdir=tmp_path / "ad1")
    assert (rec["status"], rec["reason"]) == (case["status"], case["reason"])
    assert rec["failed_imputations"] == case["failed_imputations"]
    assert "terms" not in rec and "counts must be" in rec["per_imputation"][2]["error"]


@pytest.mark.parametrize("aid,cid", [("AD2", "C05"), ("AD3", "C07"), ("AD6", "C05"), ("AD7", "C08")])
def test_MI_R03_R05_adverse_inputs_refused_before_fitting(tmp_path, aid, cid):
    ds = _dataset(tmp_path)
    case = ADVERSE[aid]
    rec = R.run(None, ds, CONFIGS[cid], _adverse_completed(ds, case))       # refused before any R call
    assert (rec["status"], rec["reason"]) == (case["status"], case["reason"]), rec["message"]
    assert rec["message"]


def test_MI_R04_separation_in_one_imputation_withholds_pool(r_worker, tmp_path):
    case = ADVERSE["AD4"]
    p = tmp_path / "sep.csv"
    p.write_bytes((FX / "adverse" / case["data"]).read_bytes())
    ds = import_file(p)
    ds.set_variable_field("x", "measure", "continuous")
    ds.set_variable_field("ybin", "measure", "nominal")
    comp = _completed(ds, FX / "adverse" / case["file"])
    rec = R.run(r_worker, ds, R.MIAnalysisSpec("logistic", {"dependent": ["ybin"], "predictors": ["x"]}), comp,
                workdir=tmp_path / "ad4")
    assert (rec["status"], rec["reason"]) == (case["status"], case["reason"])
    assert rec["affected_imputations"] == case["affected_imputations"]


def test_MI_R05_offset_twice_and_m1_refused(tmp_path):
    ds = _dataset(tmp_path)
    comp = _completed(ds)
    spec = R.MIAnalysisSpec("glm_poisson", {"dependent": ["count"], "predictors": ["x1", "grp"],
                                            "exposure": ["time"]}, rhs_override="v004 + offset(log(v010))")
    rec = R.run(None, ds, spec, comp)
    assert (rec["status"], rec["reason"], rec["capability_id"]) == ("refused", "offset_twice", "mi.option.offset_twice")
    rec = R.run(None, ds, CONFIGS["C05"], comp[:1])
    assert (rec["status"], rec["reason"]) == ("refused", "m_lt_2")


def test_MI_R22_unsupported_key_refused_with_capability(tmp_path):
    ds = _dataset(tmp_path)
    rec = R.run(None, ds, R.MIAnalysisSpec("mann_whitney", {"dependent": ["y"], "group": ["grp"]}), _completed(ds))
    assert rec["status"] == "refused" and rec["capability_id"] == "mi.route.r22.refused"
    assert "rank method" in rec["message"]
    cap, why = R.refusal_text("anova_rm")
    assert cap == "mi.route.r22.refused" and "repeated-measures" in why
    assert R.mi_pool_allowed("lm") and not R.mi_pool_allowed("mediation")
