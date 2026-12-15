"""v1.6.0 workstream G - multilevel mediation M01-M04 against the PF117 independent oracles (expected.json /
expected_addendum.json: numpy REML, stacked GLS and OLS, no statexplore import; reference_r.json /
reference_addendum_r.json: native lme4 / lmerTest / nlme in a separate session). Tiers predeclared in
docs/v1.6.0/WS_MED_NOTES.md 1.7 (CONTRACTS.md 0.1): PAR, CF, BOOTFIX, EXACT."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis import mlmed as MED
from statexplore.core.importers import import_file

pytestmark = pytest.mark.r


@pytest.fixture(autouse=True)
def _random_paths_for_verification(monkeypatch):
    """The random-path route ships refused (OWN-160-09, m01.random_slopes.unverified); its implementation is still
    verified here against the oracles as developer evidence."""
    monkeypatch.setattr(MED, "RANDOM_PATHS_VERIFIED", True)
FIX = Path(__file__).parent / "fixtures" / "v160" / "PF117_mlmed"
E = json.loads((FIX / "expected.json").read_text())
EA = json.loads((FIX / "expected_addendum.json").read_text())
REF = json.loads((FIX / "reference_r.json").read_text())
REFA = json.loads((FIX / "reference_addendum_r.json").read_text())
V = dict(outcome=["y"], predictor=["x"], mediator=["m"], cluster=["cluster"])
RSCRIPT = r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe"

sys.path.insert(0, str(FIX))
import med_oracle as O  # noqa: E402


def load(tmp_path, name, df=None):
    df = pd.read_csv(FIX / f"{name}.csv") if df is None else df
    p = tmp_path / f"{name}.csv"
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(p)
    for c in df.columns:
        ds.set_variable_field(c, "measure", "nominal" if c == "cluster" else "continuous")
    return ds, df


def run(r_session, ds, vars_=None, **opts):
    o = dict(B=200, R=2000)
    o.update(opts)
    res, _ = MED.run(r_session, ds, MED.KIND_MED, vars_ or V, o)
    assert res.status.value in ("ok", "warning"), res.messages
    return res


def table(res, name):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)


def par(a, o, k=1e-4):
    a, o = np.asarray(a, float), np.asarray(o, float)
    assert np.all(np.abs(a - o) <= k * np.maximum(1, np.abs(o))), (a, o)


def rel(a, o, r=1e-3):
    a, o = np.asarray(a, float), np.asarray(o, float)
    assert np.all(np.abs(a - o) <= r * np.abs(o)), (a, o)


def cf(a, o):
    par(a, o, 1e-10)


def paths(res, eq):
    p = table(res, "Path coefficients")
    return p[p.equation == eq].reset_index(drop=True)


def q(res):
    return res.values["mlmed"]["quantities"]


def rscript(code: str, tmp_path) -> str:
    f = tmp_path / "oracle.R"
    f.write_text(code, encoding="utf-8")
    out = subprocess.run([RSCRIPT, "--vanilla", str(f)], capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stderr
    return out.stdout


# --------------------------------------------------------------------------------------------- M01 fixed paths

def test_M01_within_between_paths_and_products_vs_oracle(r_session, tmp_path):
    ds, d = load(tmp_path, "med111_opp")
    res = run(r_session, ds, interval="mc_independent")
    o = E["med111_opp"]
    for eq in ("M", "Y"):
        p = paths(res, eq)
        assert p.term.tolist() == o[eq]["names"]
        par(p.estimate, o[eq]["beta"])
        rel(p.se, o[eq]["se"])
        rel(p.df, o[eq]["df"])
        par(p.estimate, REF["med111_opp"][eq]["beta"])
    a_w, a_b = paths(res, "M").estimate[1:3]
    b_w, b_b = paths(res, "Y").estimate[1:3]
    cf([q(res)["ind.within"], q(res)["ind.between"]], [a_w * b_w, a_b * b_b])     # level-specific products
    par([q(res)["ind.within"], q(res)["ind.between"]], [o["ind_within"], o["ind_between"]])
    assert np.sign(q(res)["ind.within"]) == -np.sign(q(res)["ind.between"])           # opposite-sign control
    mm = res.values["mlmed"]
    assert (mm["n_obs"], mm["n_clusters"]) == (o["n_obs"], o["n_clusters"]) == (414, 40)
    assert res.values["routes"][:2] == ["M01.med111.fixed.within", "M01.med111.fixed.between"]
    t = table(res, "Level-specific indirect estimates")
    assert t.estimand.tolist() == ["a_w b_w", "a_b b_b"]


def test_M01_decomposition_helper_equals_D04_twin(r_session, tmp_path):
    """The R decomposition inside the route (sx_mm_decomp) equals D04 center_within / between_grand(weight person)
    computed by core.derive on the same rows (CF)."""
    from statexplore.analysis.mlmed_r import MLMED_R
    from statexplore.core.derive import DerivedSpec, compute

    ds, d = load(tmp_path, "med111_opp")
    a = {n: ds.var(n).alias for n in ("x", "cluster")}
    body = MLMED_R + (f"k <- sx_mm_decomp(as.numeric(dat${a['x']}), factor(as.character(dat${a['cluster']})))\n"
                      "sx_result <- list(values = list(w = I(k$w), b = I(k$b)))\n")
    r, raw = r_session.run(ds, kind="x", title="x", body=body, packages=[], inputs={})
    w_app, b_app = np.array(raw["values"]["w"]), np.array(raw["values"]["b"])
    cw = compute(DerivedSpec("xw", "center_within", ["x"], {"group": "cluster", "eligible": [],
                                                            "weight": "observation"}), ds.analysis_column)
    bg = compute(DerivedSpec("xb", "between_grand", ["x"], {"group": "cluster", "eligible": [], "weight": "person"}),
                 ds.analysis_column)
    cf(w_app, np.asarray(cw, float))
    cf(b_app, np.asarray(bg, float))
    cf(w_app[:5], E["med111_opp"]["decomposition"]["xw_first5"])


def test_M01_stacked_fixed_paths_equal_separate_equations(r_session, tmp_path):
    """mc_joint with fixed paths: stacked nlme with independent intercepts = the separate REML equations (addendum
    oracle; PAR) and a block-diagonal joint covariance."""
    ds, d = load(tmp_path, "med111_opp")
    res = run(r_session, ds, interval="mc_joint")
    o = EA["med111_opp"]
    p = pd.concat([paths(res, "M"), paths(res, "Y")])
    par(p.estimate, o["beta"])
    rel(p.se, o["se"])
    par(p.estimate, REFA["med111_opp"]["beta"])
    par(p.estimate, E["med111_opp"]["M"]["beta"] + E["med111_opp"]["Y"]["beta"])
    iv = res.values["mlmed"]["interval"]
    Vb = np.array(iv["vcov_b"]).reshape(8, 8)
    assert np.allclose(Vb[:3, 3:], 0, atol=1e-12)


# --------------------------------------------------------------------------------------------- M01 random paths

def test_M01_random_paths_stacked_vs_oracle(r_session, tmp_path):
    ds, d = load(tmp_path, "med111_rs")
    res = run(r_session, ds, paths="random", interval="mc_joint", R=20000)
    o = EA["med111_rs"]
    p = pd.concat([paths(res, "M"), paths(res, "Y")])
    par(p.estimate, o["beta"])
    rel(p.se, o["se"])
    par(p.estimate, REFA["med111_rs"]["beta"])
    G = np.array(o["G"]).reshape(4, 4)                  # oracle order (I_M, I_Y, a_j, b_j)
    rp = table(res, "Random path covariance")
    est = dict(zip(rp.quantity, rp.estimate))
    par([est["SD of a_j"], est["SD of b_j"]], np.sqrt([G[2, 2], G[3, 3]]), 1e-3)     # SD scale, PAR
    par(est["sigma_ab = Cov(a_j, b_j)"], o["sigma_ab"], 1e-3)
    par(q(res)["ind.within"], o["E_ab"], 1e-3)
    cf(q(res)["ind.within"], est["a_w * b_w"] + est["sigma_ab = Cov(a_j, b_j)"])
    par(o["E_ab"], REFA["med111_rs"]["E_ab"], 1e-4)                                    # oracle vs native
    iv = res.values["mlmed"]["interval"]
    cf(iv["sab_check"][0], iv["sab_check"][1])          # natural-parameter map reproduces getVarCov
    # Var(sigma_ab) from the app's apVar (delta method) vs the oracle's numerical Hessian: rel 2e-2 (predeclared)
    nat = np.array(iv["var_pars"])
    Vn = np.array(iv["var_cov"]).reshape(len(nat), len(nat))
    g = O.grad(O.sab_blocked, nat)
    assert abs(g @ Vn @ g / o["var_sigma_ab"] - 1) <= 2e-2
    vc = table(res, "Variance components")
    assert vc.sd.tolist()[:2] == pytest.approx(np.sqrt([G[0, 0], G[1, 1]]).tolist(), abs=1e-3)
    assert res.values["routes"][0] == "M01.med111.random_slopes.stacked"
    t = table(res, "Level-specific indirect estimates")
    assert "sigma_ab" in t.estimand[0]


def test_M04_mc_joint_bootfix_draws_regenerated_in_native_R(r_session, tmp_path):
    """BOOTFIX: the joint MC draws are regenerated in a fresh native R session from the stored seed (L'Ecuyer-CMRG,
    fixed effects first, then the variance parameters); quantities and percentile endpoints recomputed in numpy (CF)."""
    ds, d = load(tmp_path, "med111_rs")
    res = run(r_session, ds, paths="random", interval="mc_joint", R=4000, seed=4242)
    mm = res.values["mlmed"]
    iv = mm["interval"]
    b = np.array(iv["mean_b"])
    Vb = np.array(iv["vcov_b"]).reshape(len(b), len(b))
    nat = np.array(iv["var_pars"])
    Vn = np.array(iv["var_cov"]).reshape(len(nat), len(nat))
    out = rscript(f"RNGkind(\"L'Ecuyer-CMRG\"); set.seed(4242L)\nZ1 <- matrix(rnorm(4000 * {len(b)}), 4000)\n"
                  f"Z2 <- matrix(rnorm(4000 * {len(nat)}), 4000)\n"
                  "cat(format(c(as.vector(Z1), as.vector(Z2)), digits = 17), sep = '\\n')\n", tmp_path)
    z = np.array([float(x) for x in out.split()])
    Z1 = z[:4000 * len(b)].reshape(len(b), 4000).T
    Z2 = z[4000 * len(b):].reshape(len(nat), 4000).T
    Db = b + Z1 @ np.linalg.cholesky(Vb).T
    Dv = nat + Z2 @ np.linalg.cholesky(Vn).T
    names = iv["names_b"]
    ix = {n: i for i, n in enumerate(names)}
    sab = np.exp(Dv[:, 0]) * np.exp(Dv[:, 1]) * np.tanh(Dv[:, 2] / 2)
    ind_w = Db[:, ix["M_xw"]] * Db[:, ix["Y_mw"]] + sab
    ind_b = Db[:, ix["M_xb"]] * Db[:, ix["Y_mb"]]
    for k, v in (("ind.within", ind_w), ("ind.between", ind_b)):
        lo, hi = np.quantile(v, [0.025, 0.975])          # numpy 'linear' = R type 7
        assert abs(mm["ci_low"][k] - lo) <= 1e-8 * max(1, abs(lo)) and abs(mm["ci_high"][k] - hi) <= 1e-8 * max(1, abs(hi))


def test_M04_mc_independent_bootfix(r_session, tmp_path):
    ds, d = load(tmp_path, "med111_opp")
    res = run(r_session, ds, interval="mc_independent", R=3000, seed=77)
    mm = res.values["mlmed"]
    iv = mm["interval"]
    bm, by = np.array(iv["mean_m"]), np.array(iv["mean_y"])
    Vm = np.array(iv["vcov_m"]).reshape(len(bm), len(bm))
    Vy = np.array(iv["vcov_y"]).reshape(len(by), len(by))
    out = rscript(f"RNGkind(\"L'Ecuyer-CMRG\"); set.seed(77L)\nZ1 <- matrix(rnorm(3000 * {len(bm)}), 3000)\n"
                  f"Z2 <- matrix(rnorm(3000 * {len(by)}), 3000)\n"
                  "cat(format(c(as.vector(Z1), as.vector(Z2)), digits = 17), sep = '\\n')\n", tmp_path)
    z = np.array([float(x) for x in out.split()])
    Dm = bm + z[:3000 * len(bm)].reshape(len(bm), 3000).T @ np.linalg.cholesky(Vm).T
    Dy = by + z[3000 * len(bm):].reshape(len(by), 3000).T @ np.linalg.cholesky(Vy).T
    iw, ib = Dm[:, 1] * Dy[:, 1], Dm[:, 2] * Dy[:, 2]
    for k, v in (("ind.within", iw), ("ind.between", ib)):
        lo, hi = np.quantile(v, [0.025, 0.975])
        assert abs(mm["ci_low"][k] - lo) <= 1e-8 and abs(mm["ci_high"][k] - hi) <= 1e-8
    assert iv["names_m"] == ["(Intercept)", "xw", "xb"] and iv["names_y"][:3] == ["(Intercept)", "mw", "mb"]


# --------------------------------------------------------------------------------------------- M04 bootstrap

def test_M04_cluster_bootstrap_bootfix(r_session, tmp_path):
    """BOOTFIX: index matrix regenerated in a fresh native R from the stored seed (SHA-256 EXACT); three replicates
    refitted by the numpy oracle on the relabelled clusters (PAR); percentile endpoints recomputed from the stored
    replicate estimates (CF, type 7); counts EXACT."""
    ds, d = load(tmp_path, "med111_opp")
    res = run(r_session, ds, interval="bootstrap", B=200, seed=99)
    iv = res.values["mlmed"]["interval"]
    J = 40
    out = rscript("RNGkind(\"L'Ecuyer-CMRG\"); set.seed(99L)\n"
                  f"idx <- matrix(sample.int({J}L, {J}L * 200L, replace = TRUE), nrow = 200L, byrow = TRUE)\n"
                  "cat(apply(idx, 1, paste, collapse = ','), sep = '\\n')\n", tmp_path)
    lines = out.strip().splitlines()
    assert hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest() == iv["index_sha256"]
    idx = np.array([[int(v) for v in ln.split(",")] for ln in lines])
    assert iv["B"] == 200 and iv["valid"] + iv["invalid_error"] + iv["invalid_convergence"] == 200
    lv = sorted(d.cluster.astype(str).unique())                   # R factor levels of the character cluster ids
    reps = iv["replicates"]
    for b in (0, 57, 199):
        rows = [d[d.cluster.astype(str) == lv[k - 1]] for k in idx[b]]
        db = pd.concat([r.assign(cluster=i + 1) for i, r in enumerate(rows)], ignore_index=True)
        g = db.cluster.to_numpy()
        xw, xb = O.decomp(db.x, g)
        mw, mb = O.decomp(db.m, g)
        fm = O.ClusterLMM(db.m, np.column_stack([np.ones(len(db)), xw, xb]), np.ones(len(db)), g).fit()
        fy = O.ClusterLMM(db.y, np.column_stack([np.ones(len(db)), mw, mb, xw, xb]), np.ones(len(db)), g).fit()
        par(reps["ind.within"][b], fm["beta"][1] * fy["beta"][1])
        par(reps["ind.between"][b], fm["beta"][2] * fy["beta"][2])
    bad = set(iv["invalid_ids"])
    for k in ("ind.within", "ind.between"):
        v = np.array([x for i, x in enumerate(reps[k], 1) if i not in bad], float)
        lo, hi = np.quantile(v, [0.025, 0.975])
        cf([res.values["mlmed"]["ci_low"][k], res.values["mlmed"]["ci_high"][k]], [lo, hi])
    t = table(res, "Bootstrap replicates")
    assert t.attempted[0] == 200 and t.index_sha256[0] == iv["index_sha256"]


# --------------------------------------------------------------------------------------------- M02 / M03

def test_M02_211_between_path_vs_oracle(r_session, tmp_path):
    ds, d = load(tmp_path, "med211")
    res = run(r_session, ds, design="211", interval="mc_independent")
    o = E["med211"]
    for eq in ("M", "Y"):
        p = paths(res, eq)
        assert p.term.tolist() == o[eq]["names"]
        par(p.estimate, o[eq]["beta"])
        rel(p.se, o[eq]["se"])
        rel(p.df, o[eq]["df"])
    par(q(res)["ind.between"], o["ind_between"])
    assert set(q(res)) == {"ind.between"}                     # no within indirect effect in 2-1-1
    assert res.values["routes"][0] == "M02.med211.between"
    res2 = run(r_session, ds, design="211", interval="mc_joint")
    par(pd.concat([paths(res2, "M"), paths(res2, "Y")]).estimate, EA["med211"]["beta"])


@pytest.mark.parametrize("name", ["med221", "med221_ics"])
def test_M03_221_cluster_vs_observation_weighting(r_session, tmp_path, name):
    ds, d = load(tmp_path, name)
    o = E[name]
    out = {}
    for w in ("cluster", "observation"):
        res = run(r_session, ds, design="221", weight=w, interval="mc_independent")
        pm = paths(res, "M")
        cf(pm.estimate, o[f"a_{w}"]["beta"])
        cf(pm.se, o[f"a_{w}"]["se"])
        assert pm.df.tolist() == [o[f"a_{w}"]["df"]] * 2
        par(paths(res, "Y").estimate, o["Y"]["beta"])
        par(q(res)["ind.between"], o[f"ind_{w}"])
        out[w] = q(res)["ind.between"]
        dr = dict(table(res, "Mediation design").values.tolist())
        assert dr["cluster-level weighting"].startswith("each cluster" if w == "cluster" else "weighted")
    if name == "med221_ics":                                   # informative cluster sizes: the weighting matters
        assert abs(out["cluster"] - out["observation"]) > 0.02


# --------------------------------------------------------------------------------------------- M04 moderated mediation

def test_M04_first_stage_conditional_indirect_index_contrasts(r_session, tmp_path):
    ds, d = load(tmp_path, "modmed_first")
    v = dict(V, moderator=["w"])
    res = run(r_session, ds, v, stage="first", w_values="-1, 0, 1", interval="bootstrap", B=200)
    o = E["modmed_first"]
    par(paths(res, "M").estimate, o["M"]["beta"])
    par(paths(res, "Y").estimate, o["Y"]["beta"])
    Q = q(res)
    par([Q["cond.1"], Q["cond.2"], Q["cond.3"]], o["cond"])
    par(Q["index"], o["index"])
    par([Q["contrast.1"], Q["contrast.2"]], o["contrasts"])
    reps = res.values["mlmed"]["interval"]["replicates"]          # aligned: every quantity from the same replicate
    for b in range(0, 200, 37):
        if reps["index"][b] is None:
            continue
        assert reps["cond.3"][b] - reps["cond.1"][b] == pytest.approx(2 * reps["index"][b], abs=1e-12)
    t = table(res, "Level-specific indirect estimates")
    assert t[t.quantity == "cond.1"].w.iloc[0] == -1
    assert set(res.values["routes"]) >= {"M04.modmed.first_stage", "M04.cond_indirect.at_values", "M04.index_modmed"}
    res2 = run(r_session, ds, v, stage="first", interval="mc_independent")
    assert res2.values["mlmed"]["wvals"] == pytest.approx(o["default_wvals"], rel=1e-12)


def test_M04_second_stage_level1_moderator(r_session, tmp_path):
    ds, d = load(tmp_path, "modmed_second")
    res = run(r_session, ds, dict(V, moderator=["w"]), stage="second", w_values="-0.5, 0, 0.5",
              interval="mc_independent")
    o = E["modmed_second"]
    py = paths(res, "Y")
    assert py.term.tolist() == ["(Intercept)", "mw", "mb", "xw", "xb", "ww", "wb", "int"]
    par(py.estimate, o["Y"]["beta"])
    par([q(res)[f"cond.{k}"] for k in (1, 2, 3)], o["cond"])
    par(q(res)["index"], o["index"])
    res2 = run(r_session, ds, dict(V, moderator=["w"]), stage="second", interval="mc_independent")
    assert res2.values["mlmed"]["wvals"] == pytest.approx(o["default_wvals"], rel=1e-12)


# --------------------------------------------------------------------------------------------- M05 report / causal text

CAUSAL_CLAIM = re.compile(r"\b(causes?|caused|effect of|leads? to|mediates)\b|indirect effect", re.IGNORECASE)


def test_M05_report_assumptions_and_no_causal_claims(r_session, tmp_path):
    ds, d = load(tmp_path, "med111_opp")
    res = run(r_session, ds, interval="mc_independent")
    a = table(res, "Assumptions")
    assert {"temporal_order", "no_conf_xm", "no_conf_xy", "no_conf_my", "no_exposure_induced",
            "consistency_positivity", "manifest_means", "level_specific"} <= set(a.id)
    assert (a[a.id == "no_conf_my"].status == "not declared - required for a causal reading").all()
    text = res.values["interpretation"]
    assert "indirect association" in text and not CAUSAL_CLAIM.search(text)
    t = next(t for t in res.tables if t.name == "Level-specific indirect estimates")
    assert "indirect association" in t.notes and not CAUSAL_CLAIM.search(t.notes)
    res2 = run(r_session, ds, interval="mc_independent", identification="assumptions_declared",
               note="Workload affects burnout through stress; the effect of workload is mediated by stress.")
    assert "under the declared assumptions" in res2.values["interpretation"]
    assert (table(res2, "Assumptions").status.str.startswith("declared")).sum() >= 5
    res3 = run(r_session, ds, interval="mc_independent", order="concurrent")
    assert [f["id"] for f in res3.values["flags"]] == ["m04.concurrent"]
    assert (table(res3, "Assumptions").query("id == 'temporal_order'").status.iloc[0]).startswith("NOT established")
