"""V15-PF08 (M09 / M10; MI-R06 - R11): conditional routes on the production fits of fixed completions against the
pinned native (plain R + mice / mitml / emmeans / sandwich) and numpy / scipy oracles, plus the aliasing adverse
control and refusals of unverified options."""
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

FX = Path(__file__).parent / "fixtures" / "v150" / "V15-PF08"
EXP: dict[str, dict[str, tuple[float, str]]] = {}
for _r in csv.DictReader((FX / "expected.csv").open(encoding="utf-8")):
    EXP.setdefault(_r["config"], {})[_r["key"]] = (float(_r["expected"]), _r["tolerance_class"])
ADV = {c["id"]: c for c in json.loads((FX / "adverse.json").read_text(encoding="utf-8"))}

CONFIGS = {
    "G1": R.MIAnalysisSpec("glm_nb2", {"dependent": ["ynb"], "predictors": ["x1", "grp"], "exposure": ["time"]}),
    "G2": R.MIAnalysisSpec("glm_quasipoisson", {"dependent": ["ynb"], "predictors": ["x1", "grp"],
                                                "exposure": ["time"]}, joint_tests={"all": ["x1", "grp=B"]}),
    "G3": R.MIAnalysisSpec("glm_gamma", {"dependent": ["ygam"], "predictors": ["x1", "grp"]}),
    "H1": R.MIAnalysisSpec("lm_robust", {"dependent": ["y"], "predictors": ["x1", "grp", "arm3"]}, {"hc_type": "HC3"},
                           contrasts={"arm3High-arm3Low": {"arm3=High": 1, "arm3=Low": -1}},
                           joint_tests={"arm3": ["arm3=Low", "arm3=High"]}),
    "H2": R.MIAnalysisSpec("lm_robust", {"dependent": ["y"], "predictors": ["x1", "grp", "arm3"]}, {"hc_type": "HC1"},
                           contrasts={"arm3High-arm3Low": {"arm3=High": 1, "arm3=Low": -1}},
                           joint_tests={"arm3": ["arm3=Low", "arm3=High"]}),
    "O1": R.MIAnalysisSpec("ordinal_reg", {"dependent": ["yord"], "predictors": ["x1", "grp"]}),
    "N1": R.MIAnalysisSpec("multinom_reg", {"dependent": ["ynom"], "predictors": ["x1", "grp"]}),
    "A1": R.MIAnalysisSpec("anova_factorial", {"dependent": ["y"], "factors": ["grp", "arm3"]}, {"ss_type": "3"}),
    "A2": R.MIAnalysisSpec("anova_oneway", {"dependent": ["y"], "factors": ["arm3"]}),
    "R1": R.MIAnalysisSpec("cor_pair", {"x": ["x1"], "y": ["y"]}, {"method": "pearson"}),
    "P1": R.MIAnalysisSpec("prop_one", {"outcome": ["ynom"]}, {"event": 3, "p0": 0.3}),
    "X1": R.MIAnalysisSpec("assoc_table", {"row": ["ynom"], "col": ["arm3"]}, {"test": "chisq"}),
    "E1": R.MIAnalysisSpec("equivalence_tost", {"dependent": ["y"], "group": ["grp"]},
                           {"design": "welch", "lower": -1.0, "upper": 1.0, "alpha": 0.05}),
    "E2": R.MIAnalysisSpec("noninferiority", {"dependent": ["y"], "group": ["grp"]},
                           {"design": "welch", "margin": -1.0, "direction": "higher_better", "alpha": 0.05}),
}
SCALAR = {"G1", "G2", "G3", "H1", "H2", "O1", "N1", "A1", "A2", "R1", "P1", "E1", "E2"}
TOLS = {"fit": 1e-9, "pool": 1e-9, "fit_opt": 1e-5, "pool_opt": 1e-5}


def _dataset(tmp_path, src=FX / "PF08_data.csv", labels=None):
    p = tmp_path / src.name
    p.write_bytes(src.read_bytes())
    ds = import_file(p)
    labels = {"grp": {1: "A", 2: "B"}, "arm3": {1: "Control", 2: "Low", 3: "High"}} if labels is None else labels
    for v in ds.variables:
        if v in labels:
            ds.set_variable_field(v, "measure", "nominal")
            ds.var(v).value_labels = dict(labels[v])
        elif v == "yord":
            ds.set_variable_field(v, "measure", "ordinal")
        elif v == "ynom":
            ds.set_variable_field(v, "measure", "nominal")
        elif ds.var(v).storage.value == "numeric":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _completed(ds, path=FX / "PF08_completions.csv"):
    long = pd.read_csv(path)
    out = []
    for i in sorted(long[".imp"].unique()):
        f = long[long[".imp"] == i].drop(columns=[".imp", ".id"]).reset_index(drop=True)
        f.index = ds.raw.index
        out.append(f)
    return out


def _native(ds, term_r: str) -> str:
    amap = {v.alias: v.name for v in ds.variables.values()}
    return re.sub(r"v\d{3,4}", lambda m: amap.get(m.group(0), m.group(0)), term_r)


@pytest.fixture(scope="module")
def results(r_worker, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pf08")
    ds = _dataset(tmp)
    comp = _completed(ds)
    return ds, {cid: R.run(r_worker, ds, spec, comp, R.SetIdentity(set_id="PF08"), workdir=tmp / cid)
                for cid, spec in CONFIGS.items()}


def _close(got, key_exp, scale=None):
    want, cls = key_exp
    got = math.inf if got == "Inf" else float(got)
    tol = TOLS[cls]
    return abs(got - want) <= tol * (scale if scale is not None else max(abs(want), 1e-300))


@pytest.mark.parametrize("cid", sorted(SCALAR))
def test_MI_R06_R11_conditional_routes_match_native(results, cid):
    ds, out = results
    rec = out[cid]
    assert rec["status"] in ("ok", "warning"), (rec.get("reason"), rec.get("message"))
    exp = EXP[cid]
    n = 0
    for t in rec["terms"]:
        name = _native(ds, t["term_r"])
        if f"pooled.{name}.se" not in exp:
            continue
        se = exp[f"pooled.{name}.se"][0]
        for p in rec["per_imputation"]:
            i = p["imputation"]
            ise = math.sqrt(exp[f"imp{i}.cov[{name},{name}]"][0])
            assert _close(p["estimates"][t["term"]], exp[f"imp{i}.{name}.est"], ise), (name, i)
            assert _close(p["se"][t["term"]], (ise, exp[f"imp{i}.{name}.est"][1]), ise)
        for k in ("qbar", "ubar", "b", "t", "df", "riv", "lambda", "fmi", "se", "ci_low", "ci_high"):
            sc = se if k in ("qbar", "ci_low", "ci_high") else None
            assert _close(t[k], exp[f"pooled.{name}.{k}"], sc), (cid, name, k, t[k], exp[f"pooled.{name}.{k}"])
            n += 1
        lp, cls = exp[f"pooled.{name}.logp"]
        assert abs(t["log_p"] - lp) <= max(TOLS[cls] * abs(lp), 1e-12)
        if f"pooled.{name}.back_est" in exp:
            for k, kk in (("estimate", "back_est"), ("ci_low", "back_low"), ("ci_high", "back_high")):
                assert _close(t["ratio"][k], exp[f"pooled.{name}.{kk}"]), (name, k)
    assert n >= 11, n


def test_MI_R06_quasi_gamma_dispersion_theta_reported_not_pooled(results):
    ds, out = results
    for p in out["G1"]["per_imputation"]:
        assert p["auxiliary"]["theta"] == pytest.approx(EXP["G1"][f"imp{p['imputation']}.theta"][0], rel=1e-9)
    for cid in ("G2", "G3"):
        rec = out[cid]
        assert all(p["auxiliary"]["dispersion"] > 0 for p in rec["per_imputation"])
        assert rec["df_com"] == EXP[cid]["dfcom_declared"][0]
        assert "mi.metric.lrt_quasi" in {m["capability_id"] for m in rec["metric_refusals"]}
    j = out["G2"]["joint_tests"][0]
    assert j["method"] == "D1" and _close(j["F"], EXP["G2"]["D1[all].F"]) and _close(j["df2"], EXP["G2"]["D1[all].df2"])
    assert out["G1"]["ratio_name"] == "rate_ratio" and out["G3"]["ratio_name"] == "mean_ratio"


def test_MI_R07_robust_contrast_and_joint_use_hc_covariance(results):
    _ds, out = results
    for cid in ("H1", "H2"):
        rec = out[cid]
        con = rec["contrasts"][0]
        e = EXP[cid]
        assert _close(con["qbar"], e["pooled.arm3High-arm3Low.qbar"], e["pooled.arm3High-arm3Low.se"][0])
        assert _close(con["t"], e["pooled.arm3High-arm3Low.t"]) and _close(con["df"], e["pooled.arm3High-arm3Low.df"])
        j = rec["joint_tests"][0]
        for k in ("F", "df2", "riv"):
            assert _close(j[k], e[f"D1[arm3].{k}"]), (cid, k)
    assert out["H1"]["terms"][1]["t"] != out["H2"]["terms"][1]["t"]       # HC3 vs HC1: different covariances


def test_MI_R09_anova_term_tests_and_marginal_means(results):
    ds, out = results
    for cid, terms in (("A1", ("grp", "arm3", "grp:arm3")), ("A2", ("arm3",))):
        rec = out[cid]
        e = EXP[cid]
        got = {t["term"]: t for t in rec["term_tests"]}
        for lab in terms:
            t = got[lab]
            for k in ("F", "df1", "df2", "riv"):
                assert _close(t[k], e[f"D1[{lab}].{k}"]), (cid, lab, k)
            assert abs(t["log_p"] - e[f"D1[{lab}].logp"][0]) <= 1e-9 * abs(e[f"D1[{lab}].logp"][0])
        mm = next(m for m in rec["marginal_means"] if m["factor"] == "arm3")
        for row in mm["means"]:
            key = f"pooled.emm.{row['category']}"
            se = e[f"{key}.se"][0]
            for k in ("qbar", "t", "df", "fmi", "ci_low", "ci_high"):
                assert _close(row[k], e[f"{key}.{k}"], se if k in ("qbar", "ci_low", "ci_high") else None), (key, k)
        for row in mm["pairwise"]:
            key = "pooled.pair." + row["contrast"].replace(" ", "")
            assert _close(row["qbar"], e[f"{key}.qbar"], e[f"{key}.se"][0]) and _close(row["df"], e[f"{key}.df"])
            assert row["p_holm"] == pytest.approx(e["pair." + row["contrast"].replace(" ", "") + ".p_holm"][0],
                                                  rel=1e-8)
        assert "mi.metric.omnibus_f_average" in {m["capability_id"] for m in rec["metric_refusals"]}


def test_MI_R10_chisq_D2_matches_mice(results):
    _ds, out = results
    rec = out["X1"]
    e = EXP["X1"]
    for p in rec["per_imputation"]:
        assert _close(p["statistic"], e[f"imp{p['imputation']}.chisq"])
    t = rec["joint_tests"][0]
    assert t["method"] == "D2"
    for k in ("F", "df1", "df2", "riv", "F_untruncated"):
        assert _close(t[k], e[f"D2.{k}"]), k
    assert abs(t["log_p"] - e["D2.logp"][0]) <= 1e-9 * abs(e["D2.logp"][0])


def test_MI_R11_tost_and_noninferiority_from_pooled_effect(results):
    _ds, out = results
    m1 = out["E1"]["margin_test"]
    e = EXP["E1"]
    assert m1["log_p_lower"] == pytest.approx(e["tost.logp_lower"][0], rel=1e-9)
    assert m1["log_p_upper"] == pytest.approx(e["tost.logp_upper"][0], rel=1e-9)
    se = e["pooled.difference.se"][0]
    assert _close(m1["ci_low"], e["tost.ci_low"], se) and _close(m1["ci_high"], e["tost.ci_high"], se)
    assert m1["equivalent"] == (m1["p_lower"] < 0.05 and m1["p_upper"] < 0.05)
    m2 = out["E2"]["margin_test"]
    assert m2["log_p"] == pytest.approx(EXP["E2"]["ni.logp"][0], rel=1e-9)
    assert _close(m2["decision_bound"], EXP["E2"]["ni.bound"], se)
    assert out["E1"]["df_com"] == pytest.approx(e["dfcom_declared"][0], rel=1e-12)


def test_MI_R08_category_specific_terms_and_thresholds(results):
    _ds, out = results
    o = [t["term_r"] for t in out["O1"]["terms"]]
    assert o[:3] == ["1|2", "2|3", "3|4"]
    n = [t["term_r"] for t in out["N1"]["terms"]]
    assert n[0] == "2:(Intercept)" and any(x.startswith("3:") for x in n)


def test_MI_R03_alias_in_one_imputation_withholds_pool(r_worker, tmp_path):
    case = ADV["AL"]
    ds = _dataset(tmp_path, FX / "adverse" / case["data"], labels={})
    comp = _completed(ds, FX / "adverse" / case["file"])
    rec = R.run(r_worker, ds, R.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x1", "x2"]}), comp,
                workdir=tmp_path / "al")
    assert (rec["status"], rec["reason"]) == (case["status"], case["reason"])
    assert rec["failed_imputations"] == case["failed_imputations"]
    assert case["error_contains"] in rec["per_imputation"][0]["error"]


@pytest.mark.parametrize("spec,cap", [
    (R.MIAnalysisSpec("anova_factorial", {"dependent": ["y"], "factors": ["grp", "arm3"]}, {"ss_type": "2"}),
     "mi.option.ss_type"),
    (R.MIAnalysisSpec("assoc_table", {"row": ["ynom"], "col": ["arm3"]}, {"test": "fisher"}), "mi.option.exact_test"),
    (R.MIAnalysisSpec("cor_pair", {"x": ["x1"], "y": ["y"]}, {"method": "spearman"}), "mi.option.method"),
    (R.MIAnalysisSpec("anova_rm", {"dependent": ["y"], "id": ["id"], "within": ["arm3"]}), "mi.route.r22.refused"),
    (R.MIAnalysisSpec("lm_hierarchical", {"dependent": ["y"], "block1": ["x1"], "block2": ["grp"]}),
     "mi.route.r22.refused"),
])
def test_MI_R09_R10_unverified_options_refused_with_capability(tmp_path, spec, cap):
    ds = _dataset(tmp_path)
    rec = R.run(None, ds, spec, _completed(ds))
    assert rec["status"] == "refused" and rec["capability_id"] == cap and rec["message"]
