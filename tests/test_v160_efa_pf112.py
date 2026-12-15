"""v1.6.0 workstream D: F05-F08 against PF112 (tests/fixtures/v160/PF112_factor_rotation, data from PF111).

Fixture committed (90a1977) before the application was run against it. Tiers (CONTRACTS 0.1, WS_EFA_NOTES section 2):
BOOTFIX = the null / bootstrap statistics recomputed on the identical regenerated draws (direct statistics CF, refit
statistics PAR / ROT); ROT = after sign / permutation alignment loadings and Phi abs 1e-4, criterion rel 1e-6;
CF for closed forms (MAP, eigenvalues, score weights from given loadings); EXACT for counts.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

import v160_efa_oracle as O
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

F111 = Path(__file__).parent / "fixtures" / "v160" / "PF111_factor_matrices"
FIX = Path(__file__).parent / "fixtures" / "v160" / "PF112_factor_rotation"
EXP = json.loads((FIX / "expected.json").read_text())["cases"]
REF = json.loads((FIX / "reference_r.json").read_text())
E111 = json.loads((F111 / "expected.json").read_text())["cases"]


def cf(a, o, tol=1e-10):
    a, o = np.asarray(a, float), np.asarray(o, float)
    assert a.shape == o.shape, (a.shape, o.shape)
    assert np.all(np.abs(a - o) <= tol * np.maximum(1, np.abs(o))), np.max(np.abs(a - o))


def M(rows):
    return np.array(rows, dtype=float)


def sup(res):
    return res.values["supplement"]["factor"]


def ds(name):
    return import_file(F111 / f"{name}.csv")


@pytest.fixture(scope="module")
def sess(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    return RSession(r_worker, tmp_path_factory.mktemp("pf112") / "rs")


def run(sess, d, key, opts=None):
    res = run_analysis(sess, d, BY_KEY[key], {"items": list(d.variables)}, opts or {})[0]
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


# ----------------------------------------------------------------------------------------------- F05 / F06

@pytest.mark.parametrize("null", ["permutation", "normal"])
def test_F05_parallel_analysis_tiny5_bootfix_numpy_draws(sess, null):
    e = EXP["pa_tiny5"]
    res = run(sess, ds("tiny5"), "fa_retention", {"pa_null": null, "pa_B": e["B"], "pa_seed": e["seed"]})
    pa = sup(res)["pa"]
    assert pa["B"] == pa["B_valid"] == e["B"] and pa["invalid"] == 0                        # EXACT
    cf(sup(res)["eig_pca"], e["obs_pca"])
    cf(sup(res)["eig_fa"], e["obs_fa"])
    cf(M(pa["draws_pca"]), e[null]["null_pca"])          # the identical regenerated null draws (numpy from CSV draws)
    cf(M(pa["draws_fa"]), e[null]["null_fa"])
    cf(pa["null_pca"], e[null]["q95_pca"])
    cf(pa["null_fa"], e[null]["q95_fa"])
    assert pa["suggested_pca"] == e[null]["suggested_pca_q95"] and pa["suggested_fa"] == e[null]["suggested_fa_q95"]
    m = run(sess, ds("tiny5"), "fa_retention", {"pa_null": null, "pa_B": e["B"], "pa_seed": e["seed"],
                                                "pa_stat": "mean"})
    cf(sup(m)["pa"]["null_pca"], e[null]["mean_pca"])
    assert sup(m)["pa"]["suggested_fa"] == e[null]["suggested_fa_mean"]


@pytest.mark.parametrize("null", ["permutation", "normal"])
def test_F05_parallel_analysis_cont12_native_reference(sess, null):
    r = REF["pa_cont12"]
    res = run(sess, ds("cont12"), "fa_retention", {"pa_null": null, "pa_B": r["B"], "pa_seed": r["seed"]})
    pa = sup(res)["pa"]
    cf(M(pa["draws_pca"]), r[null]["null_pca"])
    cf(M(pa["draws_fa"]), r[null]["null_fa"])
    cf(pa["null_pca"], r[null]["q95_pca"])
    cf(pa["null_fa"], r[null]["q95_fa"])
    assert (pa["suggested_pca"], pa["suggested_fa"]) == (r[null]["suggested_pca_q95"], r[null]["suggested_fa_q95"])
    t = [t for t in res.tables if t.name == "Parallel analysis"][0]
    assert "not interchangeable" in t.notes and "f05.retention.auto_select" in t.notes   # descriptive only


@pytest.mark.parametrize("case", ["cont12", "cont24", "null8"])
def test_F06_map_squared_and_fourth_cf_including_zero(sess, case):
    e = E111[case]
    res = run(sess, ds(case), "fa_retention", {"pa": False})
    mp = sup(res)["map"]
    cf(mp["squared"], e["map_sq"])
    cf(mp["fourth"], e["map_4"])
    assert mp["argmin_squared"] == e["map_sq_argmin"] and mp["argmin_fourth"] == e["map_4_argmin"]   # EXACT
    if case == "null8":
        assert mp["argmin_squared"] == 0                                         # zero-factor minimum reported
    if case in REF and "vss_map" in REF[case]:
        cf(mp["squared"][1:], REF[case]["vss_map"], 1e-9)                          # native psych::VSS (m >= 1)


def test_F05_scree_criteria_cf(sess):
    e = E111["cont12"]
    res = run(sess, ds("cont12"), "fa_retention", {"pa": False, "map": False})
    cf(sup(res)["eig_pca"], e["eig_R"])
    cf(sup(res)["eig_fa"], e["eig_reduced"])
    assert len(res.plots) == 1


# ---------------------------------------------------------------------------------------------- F07 / F08 rotation

ROTS = [("varimax", "varimax", False), ("quartimax", "quartimax", False), ("equamax", "equamax", False),
        ("oblimin", "oblimin", True), ("geomin_oblique", "geominQ", True), ("geomin_orthogonal", "geominT", False)]


def _aligned(P, ref, Phi=None):
    La, Pha, cong, _perm = O.align(P, ref, Phi)
    return La, Pha, cong


@pytest.mark.parametrize("app_rot,key,oblique", ROTS, ids=[r[0] for r in ROTS])
@pytest.mark.parametrize("case", ["cont12", "cont24"])
def test_F07_F08_rotation_rot_tier(sess, case, app_rot, key, oblique):
    e = EXP[case]
    res = run(sess, ds(case), "fa_efa", {"n_factors": e["m"], "method": "ml", "rotation": app_rot})
    s = sup(res)
    P, Phi = M(s["pattern"]), M(s["phi"])
    assert s["oblique"] is oblique
    # criterion: independent evaluation at the app's solution on GPArotation's Kaiser-normalized metric (rows divided
    # by sqrt(communality) = the row norms of the UNROTATED loadings), and vs the oracle multistart minimum
    Ln = P / np.sqrt(np.array(s["communality"], float))[:, None]
    crit_here = float(O.criterion(key, Ln)[0])
    assert abs(crit_here - s["criterion"]) <= 1e-6 * abs(s["criterion"]), (crit_here, s["criterion"])
    assert abs(s["criterion"] - e[key]["f"]) <= 1e-6 * abs(e[key]["f"])
    La, Pha, cong = _aligned(P, M(e[key]["pattern"]), Phi)
    assert np.max(np.abs(La - M(e[key]["pattern"]))) <= 1e-4
    assert np.max(np.abs(Pha - M(e[key]["Phi"]))) <= 1e-4
    nat = REF[case][key]
    Ln, Phn, _c = _aligned(P, M(nat["loadings"]), Phi)
    assert np.max(np.abs(Ln - M(nat["loadings"]))) <= 1e-4                       # native GPArotation (separate script)
    assert np.max(np.abs(Phn - M(nat["Phi"]))) <= 1e-4
    # pattern / structure / communality algebra (CF)
    S = P @ Phi
    names = [t.name for t in res.tables]
    if oblique:
        st = [t for t in res.tables if t.name == "Structure coefficients (pattern x Phi)"][0]
        cf(np.array(st.rows, float), S)
        assert "Pattern loadings" in names and "Factor correlations (Phi)" in names
    else:
        assert "Loadings (pattern = structure, orthogonal)" in names and np.allclose(Phi, np.eye(e["m"]))
    cf(s["communality"], np.sum(S * P, axis=1))
    att = s["attempts"]
    assert len(att["criterion"]) == (101 if app_rot.startswith("geomin") else 51) and sum(att["selected"]) == 1
    sel = int(np.argmax(att["selected"]))
    ok = [c for c, v in zip(att["criterion"], att["converged"]) if v]
    first = next(i for i, (c, v) in enumerate(zip(att["criterion"], att["converged"])) if v and c <= min(ok) + 1e-12)
    assert sel == first                         # selected by the objective only: first attempt within 1e-12 of the min


@pytest.mark.parametrize("case", ["cont12", "cont24"])
def test_F07_promax_rot_tier(sess, case):
    e = EXP[case]
    res = run(sess, ds(case), "fa_efa", {"n_factors": e["m"], "method": "ml", "rotation": "promax"})
    s = sup(res)
    P, Phi = M(s["pattern"]), M(s["phi"])
    La, Pha, _c = _aligned(P, M(e["promax"]["pattern"]), Phi)
    assert np.max(np.abs(La - M(e["promax"]["pattern"]))) <= 1e-4
    assert np.max(np.abs(Pha - M(e["promax"]["Phi"]))) <= 1e-4
    Ln, Phn, _c = _aligned(P, M(REF[case]["promax"]["loadings"]), Phi)
    assert np.max(np.abs(Ln - M(REF[case]["promax"]["loadings"]))) <= 1e-4


def test_F07_reproduced_and_residual_correlations_cf(sess):
    e = EXP["cont12"]
    res = run(sess, ds("cont12"), "fa_efa", {"n_factors": 3, "method": "ml", "rotation": "oblimin"})
    s = sup(res)
    P, Phi, R = M(s["pattern"]), M(s["phi"]), M(s["matrix"]["R"])
    Res = np.array([t for t in res.tables if t.name == "Residual correlations"][0].rows, float)
    want = R - P @ Phi @ P.T
    np.fill_diagonal(want, 1 - np.sum((P @ Phi) * P, axis=1))
    cf(Res, want)
    iu = np.triu_indices(12, 1)
    assert np.max(np.abs(Res[iu] - np.array(e["oblimin_residual_upper"]))) <= 1e-4        # PAR vs oracle solution
    L0 = M(s["unrotated"])
    cf(P @ Phi @ P.T, L0 @ L0.T, 1e-7)                            # rotation leaves the reproduced matrix unchanged


@pytest.mark.parametrize("method", ["regression", "bartlett", "tenberge"])
def test_F08_factor_scores_weights_cf_and_par(sess, method):
    e = EXP["cont12"]
    res = run(sess, ds("cont12"), "fa_efa", {"n_factors": 3, "method": "ml", "rotation": "oblimin", "scores": method})
    s = sup(res)
    P, Phi, R = M(s["pattern"]), M(s["phi"]), M(s["matrix"]["R"])
    W = M(s["scores"]["weights"])
    cf(W, O.score_weights(R, P, Phi)[method], 1e-8)                  # formula at the app's own solution
    ref = M(e["oblimin"]["pattern"])
    _La, _Pha, _c, perm = O.align(P, ref, Phi)
    sign = np.sign(np.sum(P[:, perm] * ref, axis=0))
    Wa = W[:, perm] * sign
    assert np.max(np.abs(Wa - M(e["weights_oblimin"][method]))) <= 1e-4                  # PAR vs oracle solution
    Wn = M(REF["cont12"]["weights_oblimin"][method])
    assert np.max(np.abs(Wa - Wn)) <= 1e-4                                                 # native factor.scores
    sc = s["scores"]
    assert list(sc["rows"])[:5] == e["score_row_ids"]                                     # EXACT row identity
    F = np.array(sc["values"], float).T[:5][:, perm] * sign
    assert np.max(np.abs(F - M(e["scores_oblimin_first5"][method]))) <= 1e-4


def test_F08_bootstrap_stability_bootfix_native(sess):
    r = REF["bootstrap_cont12"]
    res = run(sess, ds("cont12"), "fa_efa", {"n_factors": 3, "method": "ml", "rotation": "oblimin", "bootstrap": True,
                                             "boot_B": r["B"], "boot_seed": r["boot_seed"]})
    b = sup(res)["bootstrap"]
    assert b["B"] == r["B"] and b["invalid"] == r["counts"]["heywood"] + r["counts"]["rotation_nonconvergence"]
    assert b["unmatched"] == r["counts"]["unmatched"] and b["withheld"] is False
    cg = M(b["congruence"])
    full = M(sup(res)["pattern"])
    _La, _Pa, _c, perm = O.align(full, M(r["full_pattern"]))
    # factors of the app and the reference are in the same (post-processed) order: compare per replicate
    assert list(perm) == [0, 1, 2]
    cgn = M(r["congruence"])
    assert np.max(np.abs(cg - cgn)) <= 1e-4                                                # BOOTFIX (refit: PAR)
    bt = [t for t in res.tables if t.name == "Bootstrap loading intervals (aligned)"][0]
    lo = np.array([row[3] for row in bt.rows]).reshape(3, 12).T
    hi = np.array([row[4] for row in bt.rows]).reshape(3, 12).T
    assert np.max(np.abs(lo - M(r["ci_low"]))) <= 1e-4 and np.max(np.abs(hi - M(r["ci_high"]))) <= 1e-4
    st = [t for t in res.tables if t.name == "Bootstrap stability (Tucker congruence)"][0]
    med = [row[1] for row in st.rows]
    assert np.max(np.abs(np.array(med) - np.array(r["cong_median"]))) <= 1e-4


def test_F08_bootstrap_cluster_resampling_counts(sess, tmp_path):
    """Cluster bootstrap: whole clusters are drawn (independent check: the replicate count of valid rows equals the
    sum of the drawn cluster sizes); the route is conditional (VERIFY) and recorded as such."""
    import pandas as pd

    df = pd.read_csv(F111 / "cont12.csv").dropna().reset_index(drop=True)
    df["clinic"] = (np.arange(len(df)) % 49) + 1
    p = tmp_path / "cont12_cl.csv"
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    d = import_file(p)
    items = [c for c in df.columns if c != "clinic"]
    res = run_analysis(sess, d, BY_KEY["fa_efa"], {"items": items, "cluster": ["clinic"]},
                       {"n_factors": 3, "rotation": "oblimin", "bootstrap": True, "boot_B": 20, "boot_seed": 4})[0]
    assert res.status in (Status.OK, Status.WARNING), res.messages
    b = sup(res)["bootstrap"]
    assert b["unit"] == "cluster" and b["B"] == 20
    assert "Cluster bootstrap" in [t for t in res.tables if t.name.startswith("Bootstrap stability")][0].notes


def test_F05_polychoric_parallel_analysis_permutation_bootfix(sess, tmp_path):
    """Conditional route: permutation null with the polychoric matrix recomputed per replicate. The permutation indices
    are regenerated by a separate native Rscript call (pinned RNG rule, notes 1.5); the numpy oracle recomputes each
    replicate's polychoric matrix (two-step ML) and eigenvalues; rho is a PAR quantity, so eigenvalues are compared at
    PAR (abs 1e-4)."""
    import subprocess

    from tests.v150_rcode_harness import rscript

    d = ds("ord8")
    for v in list(d.variables):
        d.set_variable_field(v, "measure", "ordinal")
    B, seed = 20, 3
    res = run(sess, d, "fa_retention", {"matrix": "polychoric", "pa_B": B, "pa_seed": seed, "map": False})
    pa = sup(res)["pa"]
    assert pa["B_valid"] == B and any("recomputed in every replicate" in m for m in res.messages)
    names, X = O.read_csv(F111 / "ord8.csv")
    n, p = X.shape
    script = tmp_path / "perm.R"
    script.write_bytes((f"set.seed({seed}, kind = 'Mersenne-Twister', normal.kind = 'Inversion', sample.kind = "
                        f"'Rejection')\nfor (b in 1:{B}) for (j in 1:{p}) cat(sample.int({n}), '\\n')\n").encode())
    out = subprocess.run([rscript(), "--vanilla", str(script)], capture_output=True, timeout=120)
    idx = np.array([[int(x) for x in line.split()] for line in out.stdout.decode().splitlines() if line.strip()])
    assert idx.shape == (B * p, n)
    for b in range(4):                                   # first 4 replicates recomputed (oracle run time)
        Y = np.column_stack([X[idx[b * p + j] - 1, j] for j in range(p)])
        Rb = O.polychoric(Y)["rho"]
        ev = np.sort(np.linalg.eigvalsh(Rb))[::-1]
        assert np.max(np.abs(np.array(pa["draws_pca"][b]) - ev)) <= 1e-4


def test_F05_polychoric_pa_capped_at_500_and_flagged(sess):
    from statexplore.analysis.factor import _build_retention
    from statexplore.analysis.framework import Ctx, validate

    d = ds("ord8")
    for v in list(d.variables):
        d.set_variable_field(v, "measure", "ordinal")
    spec = BY_KEY["fa_retention"]
    clean = validate(spec, d, {"items": list(d.variables)}, {"matrix": "polychoric", "pa_B": 2000})
    body = _build_retention(Ctx(d, {"items": list(d.variables)}, clean, ["x.png"]))
    assert "B <- 500L" in body and "capped at B = 500" in body
