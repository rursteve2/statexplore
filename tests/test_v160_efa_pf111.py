"""v1.6.0 workstream D: F01-F04 against PF111 (tests/fixtures/v160/PF111_factor_matrices).

The fixture (generator, seeds, expected.json from the independent numpy oracle tests/v160_efa_oracle.py, reference_r.json
from a separate native R script) was committed (90a1977) before the application was run against it. Tiers are the
binding ones (CONTRACTS 0.1, WS_EFA_NOTES section 2): CF |a - o| <= 1e-10 max(1, |o|) (p as |log p_a - log p_o| <= 1e-8);
PAR abs <= 1e-4 max(1, |o|); OBJ (oracle objective at the app's estimates rel 1e-9; app objective within 1e-6 of the
oracle optimum, ML in log-likelihood units (n - 1)/2 F); EXACT for counts / ids.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import v160_efa_oracle as O
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import AnalysisInputError, run_analysis
from statexplore.analysis.route_refusals import RouteRefusal
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

FIX = Path(__file__).parent / "fixtures" / "v160" / "PF111_factor_matrices"
EXP = json.loads((FIX / "expected.json").read_text())["cases"]
REF = json.loads((FIX / "reference_r.json").read_text())


def cf(a, o, tol=1e-10):
    a, o = np.asarray(a, float), np.asarray(o, float)
    assert a.shape == o.shape, (a.shape, o.shape)
    assert np.all(np.abs(a - o) <= tol * np.maximum(1, np.abs(o))), np.max(np.abs(a - o))


def par(a, o, tol=1e-4):
    cf(a, o, tol)


def log_p_close(log10_app, log_o, tol=1e-8):
    assert abs(log10_app * math.log(10) - log_o) <= tol, (log10_app * math.log(10), log_o)


def tab(res, name):
    t = [t for t in res.tables if t.name == name]
    assert len(t) == 1, [x.name for x in res.tables]
    return pd.DataFrame(t[0].rows, columns=t[0].columns)


def sup(res):
    return res.values["supplement"]["factor"]


def M(rows):
    return np.array(rows, dtype=float)


def ds(name, ordinal=False):
    d = import_file(FIX / f"{name}.csv")
    if ordinal:
        for v in list(d.variables):
            d.set_variable_field(v, "measure", "ordinal")
    return d


@pytest.fixture(scope="module")
def sess(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    return RSession(r_worker, tmp_path_factory.mktemp("pf111") / "rs")


def run(sess, d, key, opts=None, items=None):
    res = run_analysis(sess, d, BY_KEY[key], {"items": items or list(d.variables)}, opts or {})[0]
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


# ------------------------------------------------------------------------------------------------------- F01 PCA

@pytest.mark.parametrize("case", ["cont12", "cont24"])
def test_F01_pca_correlation_eigen_loadings_cf(sess, case):
    e = EXP[case]
    res = run(sess, ds(case), "fa_pca")
    assert res.n_used == e["n_listwise"]                                                  # EXACT
    assert res.values.get("n_excluded", 0) == e["n_rows"] - e["n_listwise"]
    s = sup(res)
    cf(s["eigenvalues"], e["eig_R"])
    cf(M(s["vectors"]), e["V_R"])                                    # same sign rule: largest |element| positive
    cf(M(s["loadings_corr"]), e["load_corr_R"])
    ev = tab(res, "Eigenvalues and explained variance")
    cf(ev.percent, e["pct_R"])
    cf(ev.cumulative_percent, e["cum_pct_R"])
    cf(tab(res, "Component loadings: variable-component correlations").to_numpy(float), e["load_corr_R"])
    cf(np.array(REF[case]["prcomp_sdev"]) ** 2, s["eigenvalues"], 1e-10)                 # native prcomp


def test_F01_pca_covariance_basis_cf(sess):
    e = EXP["cont12"]
    res = run(sess, ds("cont12"), "fa_pca", {"basis": "covariance"})
    s = sup(res)
    cf(s["eigenvalues"], e["eig_S"])
    cf(M(s["vectors"]), e["V_S"])
    cf(M(s["loadings_corr"]), e["load_corr_S"])
    cf(tab(res, "Eigenvalues and explained variance").percent, e["pct_S"])
    cf(s["sd"], e["sds"])


@pytest.mark.parametrize("kind,key", [("raw", "scores_R"), ("standardized", "scores_std_R")])
def test_F01_pca_scores_row_aligned_cf(sess, kind, key):
    e = EXP["cont12"]
    res = run(sess, ds("cont12"), "fa_pca", {"scores": kind})
    sc = sup(res)["scores"]
    rows = list(sc["rows"])
    assert len(rows) == e["n_listwise"] and rows[:5] == e["score_row_ids"]             # EXACT row identity
    vals = np.array(sc["values"], float).T                                                # n x k
    cf(vals[:5], e[key])
    cf(sc["center"], e["means"])
    cf(sc["scale"], e["sds"])


@pytest.mark.parametrize("alpha", [1, 0])
def test_F01_pca_biplot_explicit_scaling_cf(sess, alpha):
    e = EXP["cont12"]
    res = run(sess, ds("cont12"), "fa_pca", {"scores": "raw", "biplot_alpha": alpha})
    b = sup(res)["biplot"]
    assert b["alpha"] == alpha and ("row principal" if alpha == 1 else "column principal") in b["label"]
    rows = np.array(b["rows"], float).T
    cols = np.array(b["columns"], float).T
    cf(rows[:5], e[f"biplot_alpha{alpha}_rows"])
    cf(cols, e[f"biplot_alpha{alpha}_cols"])
    assert len(res.plots) == 2                                                            # scree + biplot drawn


def test_F01_pca_varimax_rotated_components_criterion(sess):
    res = run(sess, ds("cont12"), "fa_pca", {"n_comp": 3, "rotate": "varimax"})
    s = sup(res)
    P = M(s["rotated"])
    crit = O.criterion_value("varimax", P)                                   # independent criterion at the solution
    assert abs(crit - s["rotation_criterion"]) <= 1e-9 * abs(crit)
    best = O.rotate(M(s["loadings_corr"])[:, :3], "varimax", starts=20, seed=3)       # independent multistart minimum
    assert s["rotation_criterion"] <= best["f"] + 1e-6 * abs(best["f"])
    t = [t for t in res.tables if t.name == "Rotated components (varimax)"][0]
    assert "not common factors" in t.notes


def test_F01_rank_deficient_zero_eigenvalue_reported(sess):
    e = EXP["rankdef"]
    res = run(sess, ds("rankdef"), "fa_pca")
    s = sup(res)
    assert s["rank"] == e["rank"] == 5                                                  # EXACT
    ev = tab(res, "Eigenvalues and explained variance")
    assert list(ev.eigenvalue_zero) == e["zero"]
    cf(s["eigenvalues"][:5], e["eig_R"][:5])
    assert abs(s["eigenvalues"][5]) <= 1e-12                                             # reported (~0), no ridge


# ------------------------------------------------------------------------------------------------ F03 matrices

@pytest.mark.parametrize("case", ["cont12", "cont24"])
def test_F03_F04_pearson_kmo_bartlett_cf(sess, case):
    e = EXP[case]
    res = run(sess, ds(case), "fa_matrix")
    s = sup(res)
    cf(M(s["matrix"]["R"]), e["R"])
    cf(s["matrix"]["eigenvalues"], e["eig_R"])
    cf(s["kmo"]["overall"], e["kmo"])
    cf(s["kmo"]["msa"], e["msa"])
    b = s["bartlett"]
    cf(b["chi2"], e["bartlett"]["chi2"])
    assert b["df"] == e["bartlett"]["df"]
    log_p_close(b["log10_p"], e["bartlett"]["log_p"])
    cf(s["kmo"]["overall"], REF[case]["kmo"])                                            # native psych::KMO
    cf(b["chi2"], REF[case]["bartlett_chi2"])                                            # native cortest.bartlett
    assert s["refusals"] == []


def test_F03_polychoric_thresholds_cf_rho_par(sess):
    e = EXP["ord8"]
    res = run(sess, ds("ord8", ordinal=True), "fa_matrix", {"matrix": "polychoric"})
    s = sup(res)
    cf(M(s["thresholds"]), e["tau"])
    par(M(s["matrix"]["R"]), e["rho"])
    par(M(s["matrix"]["R"]), REF["ord8"]["psych_rho"], 1e-10)                              # same native call
    assert [r["id"] for r in s["refusals"]] == ["f04.bartlett.invalid_matrix"]
    assert "Thresholds (latent-response scale)" in [t.name for t in res.tables]


def test_F03_tetrachoric_thresholds_cf_rho_par(sess):
    e = EXP["bin6"]
    res = run(sess, ds("bin6", ordinal=True), "fa_matrix", {"matrix": "tetrachoric"})
    s = sup(res)
    cf(np.array(s["thresholds"], float).ravel(), np.array(e["tau"], float).ravel())
    par(M(s["matrix"]["R"]), e["rho"])


def test_F03_mixed_matrix_par_adhoc_polyserial(sess):
    e = EXP["mixed"]
    d = ds("mixed")
    for v in e["ordinal"]:
        d.set_variable_field(v, "measure", "ordinal")
    res = run(sess, d, "fa_matrix", {"matrix": "mixed"})
    par(M(sup(res)["matrix"]["R"]), e["R_adhoc_polyserial"])                  # psych::mixedCor = Olsson ad hoc estimator


def test_F03_sparse_cells_refused_with_location():
    e = EXP["sparse"]
    d = ds("sparse", ordinal=True)
    with pytest.raises(RouteRefusal) as ei:
        run_analysis(None, d, BY_KEY["fa_matrix"], {"items": list(d.variables)}, {"matrix": "polychoric"})
    assert ei.value.rid == "f03.polychoric.sparse_cells"
    first = e["first_empty"]
    assert f"{first['item_a']} x {first['item_b']}" in ei.value.detail


def test_F03_pairwise_matrix_per_pair_n_and_pd_check_cf(sess, tmp_path):
    """The fixture has no complete row (n_listwise 0): the shared input validation (framework.validate checks every
    variable on complete cases) refuses it before F03 runs -- documented limitation. Adding 5 complete rows (fixed seed)
    keeps the matrix non-PD; R and the per-pair n then match the oracle's pairwise computation exactly."""
    # v1.6.0 integration (ifix, task 4; docs/v1.6.0/WS_IFIX_NOTES.md): the documented limitation is lifted by the
    # spec-level pairwise-validation opt-out (AnalysisSpec.pairwise_when). Superseded assertion:
    # `pytest.raises(AnalysisInputError)` on this fixture; it now runs and must match the oracle's pairwise matrix.
    d = ds("pairwise_npd")
    r0 = run(sess, d, "fa_matrix", {"matrix": "pearson_pairwise"})
    _n0, X0 = O.read_csv(FIX / "pairwise_npd.csv")
    R0, N0 = O.pairwise_cor(X0)
    cf(M(sup(r0)["matrix"]["R"]), R0)
    assert np.array_equal(M(sup(r0)["pair_n"]), N0)
    df = pd.read_csv(FIX / "pairwise_npd.csv")
    extra = pd.DataFrame(np.round(np.random.default_rng(111).normal(size=(5, df.shape[1])), 6), columns=df.columns)
    p = tmp_path / "npd5.csv"
    p.write_bytes(pd.concat([df, extra]).to_csv(index=False, lineterminator="\n").encode())
    d = import_file(p)
    res = run(sess, d, "fa_matrix", {"matrix": "pearson_pairwise"})
    _names, X = O.read_csv(p)
    R, N = O.pairwise_cor(X)
    s = sup(res)
    cf(M(s["matrix"]["R"]), R)
    assert np.array_equal(M(s["pair_n"]), N)                                              # EXACT per-pair n
    assert s["matrix"]["pd"] is False and min(s["matrix"]["eigenvalues"]) < 0
    assert [r["id"] for r in s["refusals"]] == ["f04.kmo.singular"]


def _cor_smooth(R):
    """Independent numpy twin of psych::cor.smooth (eigenvalues < eps -> 100 eps, rescaled to trace p, cov2cor)."""
    w, V = np.linalg.eigh(R)
    w, V = w[::-1], V[:, ::-1]
    eps = np.finfo(float).eps
    w = np.where(w < eps, 100 * eps, w)
    w = w * R.shape[0] / w.sum()
    S = V @ np.diag(w) @ V.T
    d = np.sqrt(np.diag(S))
    return S / np.outer(d, d)


def test_F03_consented_smoothing_keeps_original_and_sensitivity(sess, tmp_path):
    df = pd.read_csv(FIX / "pairwise_npd.csv")
    extra = pd.DataFrame(np.round(np.random.default_rng(111).normal(size=(5, df.shape[1])), 6), columns=df.columns)
    p = tmp_path / "npd5s.csv"
    p.write_bytes(pd.concat([df, extra]).to_csv(index=False, lineterminator="\n").encode())
    d = import_file(p)
    res = run(sess, d, "fa_matrix", {"matrix": "pearson_pairwise", "smooth": "eigen_consented", "smooth_consent": True})
    s = sup(res)
    _n, X = O.read_csv(p)
    R0, _N = O.pairwise_cor(X)
    assert s["matrix"]["smoothed"] is True and "SMOOTHED" in s["matrix"]["label"]
    cf(M(s["matrix"]["R"]), _cor_smooth(R0), 1e-8)
    names = [t.name for t in res.tables]
    assert "Smoothing sensitivity" in names and "Original (unsmoothed) matrix" in names
    cf(tab(res, "Original (unsmoothed) matrix").to_numpy(float), R0)
    # psych::cor.smooth floors negative eigenvalues at 100 x eps: still numerically singular under the pinned PD
    # tolerance (1e-10 x largest), so KMO / Bartlett / extraction stay refused (stated, never hidden)
    assert min(s["matrix"]["eigenvalues"]) <= 1e-10 * max(s["matrix"]["eigenvalues"])
    assert [r["id"] for r in s["refusals"]] == ["f04.kmo.singular"]
    assert any("still numerically singular" in m for m in res.messages)
    efa = run_analysis(sess, d, BY_KEY["fa_efa"], {"items": list(d.variables)},
                       {"matrix": "pearson_pairwise", "smooth": "eigen_consented", "smooth_consent": True,
                        "n_factors": 1, "method": "minres"})[0]
    assert efa.status is Status.INVALID and efa.values["refusal"]["id"] == "f02.efa.non_pd"


# ---------------------------------------------------------------------------------------- F02 extraction

def _ml_check(res, e, n, p, m):
    s = sup(res)
    R = M(s["matrix"]["R"])
    psi = np.array(s["psi"], float)                       # the estimated uniquenesses (optimizer parameters)
    F_at_app = O.ml_concentrated(psi, R, m)[0]
    assert abs(F_at_app - s["objective"]) <= 1e-9 * abs(s["objective"])                 # OBJ (a)
    assert abs(s["objective"] - e["F"]) * (n - 1) / 2 <= 1e-6                             # OBJ (b): optimum
    par(s["communality"], e["h2"])
    par(psi, e["psi"])
    par(s["uniqueness"], e["psi"])                        # 1 - communality of the reported loadings
    L = M(s["unrotated"])
    par((L @ L.T)[np.triu_indices(p, 1)], e["reproduced_upper"])
    return s


@pytest.mark.parametrize("case", ["cont12", "cont24"])
def test_F02_ml_objective_and_parameters(sess, case):
    e = EXP[case]
    m = e["m"]
    res = run(sess, ds(case), "fa_efa", {"n_factors": m, "method": "ml", "rotation": "none"})
    p = len(e["items"])
    s = _ml_check(res, e["ml"], e["n_listwise"], p, m)
    fit = s["fit"]
    ft = O.ml_fit_stats(s["objective"], e["n_listwise"], p, m, M(s["matrix"]["R"]))     # CF given the objective
    for a, o in (("chi2", "chi2"), ("df", "df"), ("rmsea", "rmsea"), ("tli", "tli"), ("bic", "bic")):
        cf(fit[a], ft[o])
    cf(fit["rmsea_low"], ft["rmsea_lo"], 1e-8)
    cf(fit["rmsea_high"], ft["rmsea_hi"], 1e-8)
    log_p_close(fit["log10_p"], ft["log_p"])
    for a, o in (("chi2", "chi2"), ("rmsea", "rmsea"), ("tli", "tli"), ("bic", "bic")):
        par(fit[a], e["ml"]["fit"][o])                                                    # PAR vs oracle optimum
    par(fit["chi2"], REF[case]["factanal_STATISTIC"])                                     # native factanal
    assert fit["df"] == REF[case]["factanal_dof"]


def test_F02_ml_underfactored_rmsea_ci(sess):
    e = EXP["cont12"]["ml_underfactored"]
    res = run(sess, ds("cont12"), "fa_efa", {"n_factors": e["m"], "method": "ml", "rotation": "none"})
    fit = sup(res)["fit"]
    assert fit["rmsea"] > 0 and fit["rmsea_low"] > 0
    par(fit["rmsea"], e["fit"]["rmsea"])
    par(fit["rmsea_low"], e["fit"]["rmsea_lo"])
    par(fit["rmsea_high"], e["fit"]["rmsea_hi"])
    par(sup(res)["objective"], e["F"], 1e-6)


def test_F02_paf_fixed_point(sess):
    e = EXP["cont12"]
    res = run(sess, ds("cont12"), "fa_efa", {"n_factors": 3, "method": "pa", "rotation": "none"})
    s = sup(res)
    par(s["communality"], e["paf"]["h2"])
    assert s["iterations"] == REF["cont12"]["pa_iterations"] == e["paf"]["iterations"]   # EXACT
    L = M(s["unrotated"])
    R = M(s["matrix"]["R"])
    res_ss = np.sum((R - L @ L.T)[np.tril_indices(12, -1)] ** 2)
    cf(s["objective"], res_ss)
    assert abs(s["objective"] - e["paf"]["rss"]) <= 1e-6
    assert "fit" not in s or s.get("fit") is None
    assert any("f02.efa.fit_tests_invalid_matrix" in n for n in res.values["notes"])


def test_F02_minres_objective(sess):
    e = EXP["cont12"]
    res = run(sess, ds("cont12"), "fa_efa", {"n_factors": 3, "method": "minres", "rotation": "none"})
    s = sup(res)
    psi = np.array(s["psi"], float)
    R = M(s["matrix"]["R"])
    f_at = O.minres_objective(psi, R, 3)
    assert abs(f_at - s["objective"]) <= 1e-9 * abs(s["objective"])                      # OBJ (a)
    assert abs(s["objective"] - e["minres"]["F"]) <= 1e-6                                 # OBJ (b)
    par(s["communality"], e["minres"]["h2"])


def test_F02_matrix_input_with_n(sess):
    e = EXP["corr12_matrix"]
    d = ds("corr12_matrix")
    res = run(sess, d, "fa_efa", {"input": "matrix", "matrix_type": "pearson_complete", "n_obs": e["n_obs"],
                                  "n_factors": 3, "method": "ml", "rotation": "none"})
    s = sup(res)
    assert abs(s["objective"] - e["ml_F_m3"]) * (e["n_obs"] - 1) / 2 <= 1e-6
    assert s["fit"]["chi2"] > 0
    m = run(sess, d, "fa_matrix", {"input": "matrix", "matrix_type": "pearson_complete", "n_obs": e["n_obs"]})
    cf(sup(m)["kmo"]["overall"], e["kmo"])
    cf(sup(m)["bartlett"]["chi2"], e["bartlett"]["chi2"], 1e-9)


def test_F02_heywood_fixture_refused(sess):
    e = EXP["heywood"]
    d = ds("heywood")
    res = run_analysis(sess, d, BY_KEY["fa_efa"], {"items": list(d.variables)}, {"n_factors": e["m"]})[0]
    assert res.status is Status.INVALID and res.values["refusal"]["id"] == "f02.efa.heywood"
    # FINDING (recorded in WS_EFA_NOTES): psych::fa's L-BFGS-B (the engine) ends at a DIFFERENT improper point than
    # factanal and the numpy oracle (i02 vs i01 at the 0.005 bound). Both are Heywood; the refusal is the same. The
    # app reports exactly what the same native psych call gives.
    h2_native = REF["heywood"]["psych_ml_h2"]
    at = [d.var(n).display_name for n, h in zip(d.variables, h2_native) if h >= 1 - 0.005 - 1e-6]
    assert at == ["i02"] and e["items_at_bound"] == ["i01"]
    assert all(f"{it} communality" in res.values["refusal"]["detail"] for it in at)
    assert "uniqueness 0.005" in res.values["refusal"]["detail"]
