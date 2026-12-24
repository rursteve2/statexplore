"""v1.7.0 independent oracle: internal consistency of the frozen references (fast, no R, no statexplore).

The references in tests/fixtures/v170/oracle were produced by tools/oracle170 (pure NumPy/SciPy).  These tests
re-check them from the stored numbers: provenance hashes, saturated / implied-matrix identities, gradient at the
optimum, fit-index formulas, hand calculations and exact algebra.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from scipy import special, stats

ROOT = Path(__file__).resolve().parents[1]
ORA = ROOT / "tests" / "fixtures" / "v170" / "oracle"
TOOLS = ROOT / "tools" / "oracle170"
INPUTS_ORACLE = ROOT / "tests" / "fixtures" / "v170" / "inputs_oracle"
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
# owner handoff (optional, read-only): its folder is given by SX170_FIXTURES on the development machine (no host path
# in the source, review H-2)
DELIVERED = Path(os.environ["SX170_FIXTURES"]) if os.environ.get("SX170_FIXTURES") else INPUTS / "_no_handoff"

FILES = ["fixture_regeneration.json", "b01_d01_population.json", "b02_continuous.json", "b03_missing.json",
         "b04_ordinal.json", "d03_ordinal_shift.json", "b07_nested.json", "c05_paths.json",
         "c06_latent_mediation.json", "d04_group_structural.json", "b06_b08_models.json"]


def load(name):
    return json.loads((ORA / name).read_text(encoding="utf-8"))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rel(a, b):
    return abs(a - b) / max(1.0, abs(b))


# ------------------------------------------------------------------------------------------------ provenance
def effective_script_sha256(prov):
    """The frozen tool hashes with the append-only re-pin revisions applied in order (v170/fix2, review H-2: a revision
    may only replace a hash it names as `previous`; the reference values themselves are never regenerated)."""
    eff = dict(prov["script_sha256"])
    for rev in prov.get("script_sha256_revisions", []):
        for fname, ch in rev["script_sha256"].items():
            assert eff[fname] == ch["previous"], (rev["revision"], fname)
            eff[fname] = ch["current"]
    return eff


@pytest.mark.parametrize("name", FILES)
def test_provenance_matches_committed_generators(name):
    d = load(name)
    prov = d["provenance"]
    assert prov["independence"].startswith("pure NumPy/SciPy")
    for fname, h in effective_script_sha256(prov).items():
        assert sha(TOOLS / fname) == h, f"{name}: {fname} changed after the reference was frozen"
    for key, inp in prov["inputs"].items():
        found = [base / inp["file"] for base in (INPUTS_ORACLE, INPUTS, DELIVERED) if (base / inp["file"]).is_file()]
        for p in found:
            assert sha(p) == inp["sha256"], f"{name}: input {p} differs from the frozen hash"
        if inp["file"].startswith(("b06_", "b08_", "c06_", "d04_")):
            assert found, f"oracle-generated input {inp['file']} missing"


def test_fixture_regeneration_identical():
    d = load("fixture_regeneration.json")
    assert d["generator_returncode"] == 0 and d["all_identical"] is True
    assert len(d["files"]) == 6 and all(f["delivered_sha256"] == f["regenerated_sha256"] for f in d["files"])


def test_privacy_no_user_paths_in_references():
    for name in FILES:
        text = (ORA / name).read_text(encoding="utf-8")
        assert "Users\\" not in text and "/mnt/c/" not in text and "Desktop" not in text


# ------------------------------------------------------------------------------------------------ B01 / D01
def test_b01_population_matrix_and_d01_measurement_quality():
    d = load("b01_d01_population.json")
    assert d["all_entries_exact"] and len(d["entries_lower_triangle"]) == 21
    assert Fraction(d["a1_a2"]) == Fraction("0.56") and Fraction(d["a1_b1"]) == Fraction("0.272")
    lam = [0.8, 0.7, 0.6, 0.85, 0.75, 0.65]
    S = np.array(d["implied_matrix_float"])
    for i in range(6):
        for j in range(6):
            exp = 1.0 if i == j else lam[i] * lam[j] * (1 if i // 3 == j // 3 else 0.4)
            assert abs(S[i, j] - exp) < 1e-15
    assert Fraction(d["factor_A"]["ave_exact"]) == (Fraction("0.64") + Fraction("0.49") + Fraction("0.36")) / 3
    assert Fraction(d["factor_A"]["omega_composite_reliability_exact"]) == Fraction(441, 592)
    assert Fraction(d["factor_B"]["ave_exact"]) == (Fraction("0.7225") + Fraction("0.5625") + Fraction("0.4225")) / 3
    h = d["htmt"]
    assert Fraction(h["mean_heterotrait_exact"]) == Fraction(21, 100)
    assert abs(h["htmt"] ** 2 - float(Fraction(h["htmt_squared_exact"]))) < 1e-15
    assert abs(h["htmt"] - h["htmt_matrix_route"]) < 1e-14 and abs(h["htmt2_geometric"] - 0.4) < 1e-14
    est = d["cfa_on_matrix_stdlv"]["estimates"]
    assert abs(est["psi_B_A"] - 0.4) < 1e-10 and abs(est["th_a3"] - 0.64) < 1e-10
    assert abs(d["cfa_on_matrix_stdlv"]["chisq"]) < 1e-9


# ------------------------------------------------------------------------------------------------ helpers
def check_ml_report(r, p=6):
    """Generic identities for a complete-data ML report."""
    G = len(r["n_per_group"])
    assert r["convergence"]["grad_max_abs_per_N"] < 1e-10
    assert r["convergence"]["neg_hessian_min_eig"] > 0
    assert rel(r["chisq"], 2 * (r["loglik_saturated"] - r["loglik"])) < 1e-12
    assert rel(sum(r["chisq_per_group"]), r["chisq"]) < 1e-9
    assert r["df"] == G * (p * (p + 1) // 2 + p) - r["npar"]
    # recompute loglik from stored implied and sample moments
    ll = 0.0
    for imp, smp, n in zip(r["implied"], r["sample"], r["n_per_group"]):
        Sig, mu = np.array(imp["Sigma"]), np.array(imp["mu"])
        S, yb = np.array(smp["S_divisor_n"]), np.array(smp["ybar"])
        Si = np.linalg.inv(Sig)
        dd = yb - mu
        ll += -0.5 * n * (p * math.log(2 * math.pi) + np.linalg.slogdet(Sig)[1] + np.trace(Si @ S) + dd @ Si @ dd)
    assert rel(ll, r["loglik"]) < 1e-12
    T, df, Tb, dfb, N = r["chisq"], r["df"], r["baseline_chisq"], r["baseline_df"], r["N"]
    if df > 0:
        assert rel(r["cfi"], 1 - max(T - df, 0) / max(T - df, Tb - dfb, 0)) < 1e-12
        assert rel(r["tli"], (Tb / dfb - T / df) / (Tb / dfb - 1)) < 1e-12
        assert rel(r["rmsea_N"], math.sqrt(max(T - df, 0) / (df * N)) * math.sqrt(G)) < 1e-12
        ci = r["rmsea_N_ci90"]
        if ci["lambda_upper"] > 0:
            assert abs(stats.ncx2.cdf(T, df, ci["lambda_upper"]) - 0.05) < 1e-9
        if ci["lambda_lower"] > 0:
            assert abs(stats.ncx2.cdf(T, df, ci["lambda_lower"]) - 0.95) < 1e-9
        assert ci["lower"] <= r["rmsea_N"] <= ci["upper"]
    z = stats.norm.ppf(0.975)
    for prm in r["parameters"]:
        lo, hi = prm["ci95_expected"]
        assert abs(lo - (prm["est"] - z * prm["se_expected"])) < 1e-12
        assert abs(hi - (prm["est"] + z * prm["se_expected"])) < 1e-12
        assert prm["se_expected"] > 0 and prm["se_observed"] > 0
    k = r["npar"]
    assert rel(r["aic_all_params"], -2 * r["loglik"] + 2 * k) < 1e-12
    assert rel(r["bic_all_params"], -2 * r["loglik"] + k * math.log(N)) < 1e-12
    for st, imp in zip(r["standardized"], r["implied"]):
        Sig = np.array(imp["Sigma"])
        for c in st["std_all"]:
            if c["matrix"] == "TE" and c["cell"][0] == c["cell"][1]:
                v = c["cell"][0]
                name = list(st["r2_observed"])[v] if st["r2_observed"] else None
                if name:
                    assert abs(st["r2_observed"][name] - (1 - c["est"] / Sig[v, v])) < 1e-12
                    assert abs(c["std_all"] - c["est"] / Sig[v, v]) < 1e-12


# ------------------------------------------------------------------------------------------------ B02 / B07
def test_b02_single_group_ml_mlr():
    d = load("b02_continuous.json")
    m, s = d["single_marker"], d["single_stdlv"]
    for r in (m, s):
        check_ml_report(r)
        assert r["N"] == 1200 and r["df"] == 8 and r["npar_meanstructure_false"] == 13
        assert rel(r["aic_meanstructure_false"], -2 * r["loglik"] + 26) < 1e-12
    assert abs(m["loglik"] - s["loglik"]) < 1e-8 and abs(m["chisq"] - s["chisq"]) < 1e-8
    assert np.max(np.abs(np.array(m["implied"][0]["Sigma"]) - np.array(s["implied"][0]["Sigma"]))) < 1e-9
    # std.all of loadings identical under both scalings
    sm = {tuple(c["cell"]): c["std_all"] for c in m["standardized"][0]["std_all"] if c["matrix"] == "LY"}
    ss = {tuple(c["cell"]): c["std_all"] for c in s["standardized"][0]["std_all"] if c["matrix"] == "LY"}
    assert sm.keys() == ss.keys() and all(abs(sm[k] - ss[k]) < 1e-8 for k in sm)
    # marker loading = ratio of std.lv loadings
    pm = {p["label"]: p["est"] for p in m["parameters"]}
    ps = {p["label"]: p["est"] for p in s["parameters"]}
    assert abs(pm["l_A_a2"] - ps["l_A_a2"] / ps["l_A_a1"]) < 1e-8
    assert abs(pm["psi_A"] - ps["l_A_a1"] ** 2) < 1e-8
    for v in m["mlr"]["scaling_variants"].values():
        assert rel(v["chisq_scaled"], m["chisq"] / v["scaling_factor"]) < 1e-12
        assert 0.9 < v["scaling_factor"] < 1.1
        assert abs(v["trace_UGamma"] - (v["trace_h1"] - v["trace_h0"])) < 1e-9
    # DEV-170-03 (oracle correction, v170/cfa): lavaan's yuan.bentler.mplus variant. Its h1 term is the saturated trace
    # at the sample moments, i.e. exactly the old unstructured variant's h1 term; its h0 term (observed-Hessian E)
    # differs from every old variant, which are labelled as not lavaan's statistic
    sv, notes = m["mlr"]["scaling_variants"], m["mlr"]["variant_notes"]
    lv = sv["lavaan_yb_mplus"]
    assert rel(lv["trace_h1"], sv["h1_unstructured_A1_expected"]["trace_h1"]) < 1e-12
    assert all(abs(lv["trace_h0"] - v["trace_h0"]) > 1e-4 for k, v in sv.items() if k != "lavaan_yb_mplus")
    assert all("not lavaan" in notes[k] for k in sv if k != "lavaan_yb_mplus")


@pytest.mark.parametrize("level,df", [("configural", 16), ("metric", 20), ("scalar", 24), ("strict", 30)])
def test_b02_multigroup_sequence(level, df):
    r = load("b02_continuous.json")["mg_" + level]
    check_ml_report(r)
    assert r["df"] == df and r["n_per_group"] == [600, 600] and r["groups"] == ["A", "B"]


def test_b07_nested_lr_and_sb2001():
    d = load("b02_continuous.json")
    b = load("b07_nested.json")
    for key, c in b["comparisons"].items():
        r0, r1 = d["mg_" + c["restricted"]], d["mg_" + c["unrestricted"]]
        assert rel(c["lr_chisq"], r0["chisq"] - r1["chisq"]) < 1e-12
        assert rel(c["lr_chisq"], c["lr_from_loglik"]) < 1e-9
        assert c["df"] == r0["df"] - r1["df"] > 0
        assert "lavaan_yb_mplus" in c["sb2001"]                      # DEV-170-03 variant carried into B07
        for vn, v in c["sb2001"].items():
            c0 = r0["mlr"]["scaling_variants"][vn]["scaling_factor"]
            c1 = r1["mlr"]["scaling_variants"][vn]["scaling_factor"]
            cd = (r0["df"] * c0 - r1["df"] * c1) / c["df"]
            assert rel(v["cd"], cd) < 1e-12 and rel(v["T_scaled_diff"], c["lr_chisq"] / cd) < 1e-12


# ------------------------------------------------------------------------------------------------ B03
def test_b03_missing_counts_and_fiml():
    d = load("b03_missing.json")
    c = d["counts"]
    assert c["listwise_N"] == 1080 and c["listwise_per_group"] == {"A": 540, "B": 540}
    assert c["fiml_usable_N"] == 1200 and c["missing_by_variable"]["a1"] == 120
    for key in ("single_fiml_ML", "two_group_fiml_ML"):
        r = d[key]
        assert r["N"] == 1200
        s = r["saturated_fiml"]
        assert abs(s["loglik_newton"] - s["loglik_em"]) < 1e-8 and s["max_abs_diff_em_vs_newton"] < 1e-9
        assert rel(r["chisq"], 2 * (s["loglik_newton"] - r["loglik"])) < 1e-12
        assert r["convergence"]["grad_max_abs_per_N"] < 1e-10
        assert sum(b["n"] for b in r["n_patterns_blocks"]) == 1200
    assert d["single_listwise_ML"]["N"] == 1080 and d["single_fiml_ML"]["df"] == 8


# ------------------------------------------------------------------------------------------------ B04 / D03
def test_b04_lavaan_convention_variant_self_consistent():
    """DEV-170-B02 (v170/cfa review round 1): the lavaan-convention variant shares the outer variant's NACOV, estimates
    and U Gamma traces; its test statistics are exactly (N-1)/N times the outer ones; its SEs differ only through the
    observed-Hessian bread and the N - 1 divisor (so not by one constant factor)."""
    v = load("b04_ordinal.json")["wlsmv_variants"]
    o, lv = v["outer"], v["lavaan_wlsmv_observed_bread"]
    n = 1200
    assert rel(lv["chisq"], o["chisq_standard_N"] * (n - 1) / n) < 1e-12
    assert rel(lv["baseline"]["chisq"], o["baseline"]["chisq_standard"] * (n - 1) / n) < 1e-12
    assert rel(lv["scaled_shifted"]["a"], o["scaled_shifted"]["a"]) < 1e-12
    assert rel(lv["scaled_shifted"]["shift"], o["scaled_shifted"]["shift"]) < 1e-12
    assert rel(lv["scaled_shifted"]["chisq"], lv["scaled_shifted"]["a"] * lv["chisq"] + lv["scaled_shifted"]["shift"]) \
        < 1e-12
    est_o = [p["est"] for p in o["parameters_stdlv"]]
    assert [p["est"] for p in lv["parameters_stdlv"]] == est_o
    ratios = [a["se_robust"] / b["se_robust"] for a, b in zip(lv["parameters_stdlv"], o["parameters_stdlv"])]
    assert max(ratios) - min(ratios) > 1e-3 and lv["observed_minus_expected_bread_max_abs"] > 1e-3
    notes = load("b04_ordinal.json")["wlsmv_variant_notes"]
    assert "not lavaan" in notes["outer"] and "not lavaan" in notes["hessian"]


def test_b04_thresholds_polychorics_dwls():
    d = load("b04_ordinal.json")
    assert d["phi2_selfcheck"]["max_abs_vs_exact_origin_formula"] < 1e-14
    for v, t in d["thresholds_pooled"].items():
        cnt = np.array(t["counts"])
        assert len(cnt) == 5 and cnt.min() > 0 and t["ordered"]
        assert np.max(np.abs(np.array(t["tau"]) - special.ndtri(np.cumsum(cnt)[:-1] / cnt.sum()))) < 1e-14
    for g, lv in d["levels_present_by_group"].items():
        assert all(x == [1, 2, 3, 4, 5] for x in lv.values())
    for name, v in ((k, x) for k, x in d["wlsmv_variants"].items() if k in ("outer", "hessian")):   # classic variants
        assert v["dwls_grad_max_abs"] < 1e-12 and v["df"] == 8
        a = math.sqrt(v["df"] / v["trace_UGamma2"])
        assert rel(v["scaled_shifted"]["a"], a) < 1e-12
        assert rel(v["scaled_shifted"]["chisq"], a * v["chisq_standard_N"] + v["df"] - a * v["trace_UGamma"]) < 1e-12
        lam = [p["est"] for p in v["parameters_stdlv"][:6]]
        assert all(0 < x < 1 for x in lam)
        # polychorics re-implied: residual weighted sum reproduces T
        pol = list(d["polychoric_pooled"].values())
        phi = v["parameters_stdlv"][6]["est"]
        pairs = [(i, j) for j in range(6) for i in range(j + 1, 6)]
        res = [pol[q]["rho"] - lam[i] * lam[j] * (1 if i // 3 == j // 3 else phi) for q, (i, j) in enumerate(pairs)]
        T = 1200 * float(np.sum(np.array(v["dwls_weights_rho"]) * np.array(res) ** 2))
        assert rel(T, v["chisq_standard_N"]) < 1e-10
    for pc in d["polychoric_pooled"].values():
        assert abs(pc["score_at_rho"]) < 1e-8


def test_d03_shift_only_a2_group_b():
    d = load("d03_ordinal_shift.json")
    f = d["file_comparison"]
    assert f["same_ids_and_order"] and f["all_unmodified_fields_identical"] and f["a2_group_A_identical"]
    assert list(f["changed_cells_by_column_group"]) == ["a2|B"] and f["a2_group_B_never_lower"]
    per = d["per_group"]
    for g in ("A", "B"):
        for v in ("a1", "a2", "a3", "b1", "b2", "b3"):
            same = per["ordinal"][g][v]["tau"] == per["ordinal_shift"][g][v]["tau"]
            assert same == (not (g == "B" and v == "a2"))
    assert all(-1.0 < s < -0.6 for s in d["a2_group_B_threshold_shift"])


# ------------------------------------------------------------------------------------------------ C05
def test_c05_exact_algebra_and_ml():
    d = load("c05_paths.json")
    e = {k: Fraction(v) for k, v in d["exact_rational"].items()}
    assert (e["a"], e["b"], e["direct"], e["indirect"], e["total_regression_y_on_x"]) == \
        (Fraction(1, 2), Fraction(2, 5), Fraction(1, 10), Fraction(1, 5), Fraction(3, 10))
    est = {p["label"]: p for p in d["ml"]["parameters"]}
    for lab, val in (("a", 0.5), ("b", 0.4), ("c", 0.1)):
        assert abs(est[lab]["est"] - val) < 1e-10
    assert abs(d["ml"]["defined"]["indirect"]["est"] - 0.2) < 1e-10
    assert abs(d["ml"]["defined"]["total"]["est"] - 0.3) < 1e-10
    se2 = {k: float(Fraction(v)) for k, v in d["exact_more"]["ml_se_squared_exact"].items()}
    assert abs(est["a"]["se_expected"] ** 2 - se2["a"]) < 1e-12 and abs(est["b"]["se_expected"] ** 2 - se2["b"]) < 1e-12
    assert abs(d["sobel_se_indirect_expected"] - math.sqrt(se2["sobel_indirect"])) < 1e-12
    assert abs(d["delta_se_indirect_expected"] - d["sobel_se_indirect_expected"]) < 1e-12
    assert d["ml"]["df"] == 0 and abs(d["ml"]["chisq"]) < 1e-9


# ------------------------------------------------------------------------------------------------ C06 / D04
def test_c06_defined_effects_are_products_and_sums():
    d = load("c06_latent_mediation.json")
    for key in ("parallel_lavaan_default", "parallel_with_M1_M2_residual_cov", "serial_lavaan_default"):
        r = d[key]
        p = {x["label"]: x["est"] for x in r["parameters"]}
        df_ = r["defined"]
        assert abs(df_["ind_M1"]["est"] - p["b_M1_X"] * p["b_Y_M1"]) < 1e-12
        assert abs(df_["ind_M2"]["est"] - p["b_M2_X"] * p["b_Y_M2"]) < 1e-12
        ind = df_["ind_M1"]["est"] + df_["ind_M2"]["est"] + (df_["ind_serial"]["est"] if "ind_serial" in df_ else 0)
        if "ind_serial" in df_:
            assert abs(df_["ind_serial"]["est"] - p["b_M1_X"] * p["b_M2_M1"] * p["b_Y_M2"]) < 1e-12
        assert abs(df_["indirect_total"]["est"] - ind) < 1e-12
        assert abs(df_["total"]["est"] - ind - p["b_Y_X"]) < 1e-12
        assert r["convergence"]["grad_max_abs_per_N"] < 1e-10
        # parallel model: Sobel-type SE (no a-b covariance) close to the delta SE
        se = {x["label"]: x["se_expected"] for x in r["parameters"]}
        sob = math.sqrt(p["b_Y_M1"] ** 2 * se["b_M1_X"] ** 2 + p["b_M1_X"] ** 2 * se["b_Y_M1"] ** 2)
        assert abs(sob - df_["ind_M1"]["se_expected"]) / sob < 0.05
    assert d["parallel_lavaan_default"]["df"] - d["parallel_with_M1_M2_residual_cov"]["df"] == 1


def test_d04_structural_equality_tests():
    d = load("d04_group_structural.json")
    lr = d["lr_beta_equal"]
    assert rel(lr["chisq_diff"], d["beta_equal"]["chisq"] - d["beta_free"]["chisq"]) < 1e-12
    assert rel(lr["chisq_diff"], 2 * (lr["loglik_free"] - lr["loglik_equal"])) < 1e-9
    assert d["beta_equal"]["df"] - d["beta_free"]["df"] == 1
    for k in ("expected", "observed"):
        w = d[f"wald_beta_equal_{k}"]
        assert rel(w["wald_chisq"], w["diff"] ** 2 / w["var_diff"]) < 1e-12
    p = {x["label"]: x["est"] for x in d["beta_free"]["parameters"]}
    assert abs(d["wald_beta_equal_expected"]["diff"] - (p["b_Y_X.g1"] - p["b_Y_X.g2"])) < 1e-12


# ------------------------------------------------------------------------------------------------ B06 / B08
def test_b06_designed_failures():
    d = load("b06_b08_models.json")
    h = d["b06_heywood"]
    assert h["df"] == 0 and h["theta_x1_ml"] < 0
    assert abs(h["theta_x1_ml"] - h["sample_closed_form"]["theta1_raw"]) < 1e-9
    assert abs(h["sample_closed_form"]["theta1_std"] - (-0.28)) < 1e-7      # 8-decimal rounding of the CSV
    u = d["b06_underidentified"]
    assert u["df"] == -1 and u["information_rank"] == u["n_params_incl_intercepts"] - 1
    n = d["b06_nonpd"]
    assert n["exact_linear_dependency_v4_eq_v1_plus_v2"] and n["numerical_rank_1e-10"] == 3


def test_b08_additional_models():
    d = load("b06_b08_models.json")
    so = d["b08_second_order"]
    check_ml_report(so["second_order"], p=9)
    assert abs(so["second_order"]["chisq"] - so["correlated_first_order_equivalent"]["chisq"]) < 1e-7
    assert so["second_order"]["df"] == so["correlated_first_order_equivalent"]["df"] == 24
    for key, sub in (("b08_cross_loading", "with_cross_loading"), ("b08_residual_cov", "with_residual_cov")):
        r = d[key][sub]
        check_ml_report(r)
        assert r["df"] == 7 and d[key][sub.replace("with_", "without_")]["df"] == 8
