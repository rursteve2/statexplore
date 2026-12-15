"""PF117 expected values from the independent numpy oracle (med_oracle.py; PF113 lmm_oracle.py for Satterthwaite df).
No statexplore import. Run: python expected.py  -> expected.json (17 significant digits)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import med_oracle as O  # noqa: E402


def _pf113():
    p = HERE.parent / "PF113_struct_lmm" / "lmm_oracle.py"
    s = importlib.util.spec_from_file_location("pf113_lmm_oracle_for_pf117", p)
    m = importlib.util.module_from_spec(s)
    sys.modules[s.name] = m
    s.loader.exec_module(m)
    return m


L13 = _pf113()


def lst(a):
    return [float(v) for v in np.ravel(a)]


def ri_fit(y, cols: dict, g, satt=True):
    X = np.column_stack([np.ones(len(y))] + list(cols.values()))
    f = O.ClusterLMM(y, X, np.ones(len(y)), g).fit()
    out = dict(names=["(Intercept)"] + list(cols), beta=lst(f["beta"]), se=lst(np.sqrt(np.diag(f["vcov"]))),
               sd_cluster=float(np.sqrt(f["G"][0, 0])), sd_resid=float(np.sqrt(f["s2"][0])), logLik=f["logLik"])
    if satt:
        lm = L13.LMM(y, X, [L13.Block(np.asarray(g), np.ones((len(y), 1)))])
        phi = lm.phi_of([f["G"]], float(f["s2"][0]))
        out["df"] = [float(lm.satterthwaite(phi, np.eye(X.shape[1])[i], True)) for i in range(X.shape[1])]
    out["_vcov"] = f["vcov"]
    return out


def strip(d):
    return {k: v for k, v in d.items() if not k.startswith("_")}


def main() -> None:
    E: dict = {}
    # ---- 1-1-1 opposite sign, separate equations + stacked (fixed paths) ----
    d = pd.read_csv(HERE / "med111_opp.csv")
    g = d.cluster.to_numpy()
    xw, xb = O.decomp(d.x, g)
    mw, mb = O.decomp(d.m, g)
    fm = ri_fit(d.m.to_numpy(float), {"xw": xw, "xb": xb}, g)
    fy = ri_fit(d.y.to_numpy(float), {"mw": mw, "mb": mb, "xw": xw, "xb": xb}, g)
    E["med111_opp"] = dict(M=strip(fm), Y=strip(fy), ind_within=fm["beta"][1] * fy["beta"][1],
                           ind_between=fm["beta"][2] * fy["beta"][2], n_obs=len(d), n_clusters=int(d.cluster.nunique()),
                           decomposition=dict(xw_first5=lst(xw[:5]), xb_first5=lst(xb[:5]), mw_first5=lst(mw[:5]),
                                              mb_first5=lst(mb[:5])))
    z, X, Z, gg, rg, names = O.stacked(d, {"xw": xw, "xb": xb}, {"mw": mw, "mb": mb, "xw": xw, "xb": xb})
    st = O.ClusterLMM(z, X, Z, gg, rg).fit()
    bs = dict(zip(names, st["beta"]))
    E["med111_opp"]["stacked"] = dict(names=names, beta=lst(st["beta"]), se=lst(np.sqrt(np.diag(st["vcov"]))),
                                      G=lst(st["G"]), sd_resid=lst(np.sqrt(st["s2"])), logLik=st["logLik"],
                                      ind_within=bs["M_xw"] * bs["Y_mw"], ind_between=bs["M_xb"] * bs["Y_mb"])
    # ---- 1-1-1 random a / b paths, stacked (Bauer et al. 2006) ----
    d = pd.read_csv(HERE / "med111_rs.csv")
    g = d.cluster.to_numpy()
    xw, xb = O.decomp(d.x, g)
    mw, mb = O.decomp(d.m, g)
    z, X, Z, gg, rg, names = O.stacked(d, {"xw": xw, "xb": xb}, {"mw": mw, "mb": mb, "xw": xw, "xb": xb},
                                       random_slopes=(("M", "xw"), ("Y", "mw")))
    model = O.ClusterLMM(z, X, Z, gg, rg)
    st = model.fit()
    bs = dict(zip(names, st["beta"]))
    nat, Vn = model.natural_cov(st["G"], st["s2"])
    sab = float(st["G"][2, 3])
    gr = O.grad(lambda v: O.sab_of_natural(v), nat)
    E["med111_rs"] = dict(names=names, beta=lst(st["beta"]), se=lst(np.sqrt(np.diag(st["vcov"]))), G=lst(st["G"]),
                          sd_resid=lst(np.sqrt(st["s2"])), logLik=st["logLik"], sigma_ab=sab,
                          natural=lst(nat), var_sigma_ab=float(gr @ Vn @ gr),
                          ab=bs["M_xw"] * bs["Y_mw"], E_ab=bs["M_xw"] * bs["Y_mw"] + sab,
                          ind_between=bs["M_xb"] * bs["Y_mb"], n_obs=len(d), n_clusters=int(d.cluster.nunique()))
    # ---- 2-1-1 ----
    d = pd.read_csv(HERE / "med211.csv")
    g = d.cluster.to_numpy()
    mw, mb = O.decomp(d.m, g)
    fm = ri_fit(d.m.to_numpy(float), {"x": d.x.to_numpy(float)}, g)
    fy = ri_fit(d.y.to_numpy(float), {"mw": mw, "mb": mb, "x": d.x.to_numpy(float)}, g)
    E["med211"] = dict(M=strip(fm), Y=strip(fy), ind_between=fm["beta"][1] * fy["beta"][2], n_obs=len(d),
                       n_clusters=int(d.cluster.nunique()))
    z, X, Z, gg, rg, names = O.stacked(d, {"x": d.x.to_numpy(float)}, {"mw": mw, "mb": mb, "x": d.x.to_numpy(float)})
    st = O.ClusterLMM(z, X, Z, gg, rg).fit()
    bs = dict(zip(names, st["beta"]))
    E["med211"]["stacked"] = dict(names=names, beta=lst(st["beta"]), se=lst(np.sqrt(np.diag(st["vcov"]))),
                                  ind_between=bs["M_x"] * bs["Y_mb"])
    # ---- 2-2-1 (cluster and observation weighting) + informative cluster sizes ----
    for name in ("med221", "med221_ics"):
        d = pd.read_csv(HERE / f"{name}.csv")
        g = d.cluster.to_numpy()
        cl = d.groupby("cluster", sort=False).agg(x=("x", "first"), m=("m", "first"), n=("y", "size"))
        Xc = np.column_stack([np.ones(len(cl)), cl.x])
        a_c = O.ols(cl.m, Xc)
        a_o = O.ols(cl.m, Xc, cl.n)
        fy = ri_fit(d.y.to_numpy(float), {"m": d.m.to_numpy(float), "x": d.x.to_numpy(float)}, g)
        E[name] = dict(a_cluster=dict(beta=lst(a_c["beta"]), se=lst(np.sqrt(np.diag(a_c["vcov"]))), df=a_c["df"]),
                       a_observation=dict(beta=lst(a_o["beta"]), se=lst(np.sqrt(np.diag(a_o["vcov"]))), df=a_o["df"]),
                       Y=strip(fy), ind_cluster=a_c["beta"][1] * fy["beta"][1],
                       ind_observation=a_o["beta"][1] * fy["beta"][1], n_obs=len(d), n_clusters=len(cl),
                       mean_a_unweighted=None)
    # ---- moderated mediation, first stage (level-2 W), declared values -1, 0, 1 ----
    d = pd.read_csv(HERE / "modmed_first.csv")
    g = d.cluster.to_numpy()
    xw, xb = O.decomp(d.x, g)
    mw, mb = O.decomp(d.m, g)
    w = d.w.to_numpy(float)
    fm = ri_fit(d.m.to_numpy(float), {"xw": xw, "xb": xb, "w": w, "int": xw * w}, g)
    fy = ri_fit(d.y.to_numpy(float), {"mw": mw, "mb": mb, "xw": xw, "xb": xb}, g)
    a, a3, b = fm["beta"][1], fm["beta"][4], fy["beta"][1]
    wv = [-1.0, 0.0, 1.0]
    E["modmed_first"] = dict(M=strip(fm), Y=strip(fy), wvals=wv, cond=[(a + a3 * v) * b for v in wv], index=a3 * b,
                             contrasts=[a3 * b * (wv[k + 1] - wv[k]) for k in range(2)],
                             ind_between=fm["beta"][2] * fy["beta"][2])
    # default W values (level 2: over clusters)
    cw = d.groupby("cluster", sort=False).w.first()
    E["modmed_first"]["default_wvals"] = [float(cw.mean() - cw.std(ddof=1)), float(cw.mean()),
                                          float(cw.mean() + cw.std(ddof=1))]
    # ---- moderated mediation, second stage (level-1 W -> W_w) ----
    d = pd.read_csv(HERE / "modmed_second.csv")
    g = d.cluster.to_numpy()
    xw, xb = O.decomp(d.x, g)
    mw, mb = O.decomp(d.m, g)
    ww, wb = O.decomp(d.w, g)
    fm = ri_fit(d.m.to_numpy(float), {"xw": xw, "xb": xb}, g)
    fy = ri_fit(d.y.to_numpy(float), {"mw": mw, "mb": mb, "xw": xw, "xb": xb, "ww": ww, "wb": wb, "int": mw * ww}, g)
    a, b, b3 = fm["beta"][1], fy["beta"][1], fy["beta"][7]
    wv = [-0.5, 0.0, 0.5]
    E["modmed_second"] = dict(M=strip(fm), Y=strip(fy), wvals=wv, cond=[a * (b + b3 * v) for v in wv], index=a * b3,
                              default_wvals=[-float(np.std(ww, ddof=1)), 0.0, float(np.std(ww, ddof=1))])
    # ---- M05 cross-level moderation: y ~ x * w + (1 + x | cluster), REML; within-level y2 ~ x * w1 + (1 | cluster) ----
    d = pd.read_csv(HERE / "mod_cross.csv")
    g = d.cluster.to_numpy()
    x, w = d.x.to_numpy(float), d.w.to_numpy(float)
    X = np.column_stack([np.ones(len(d)), x, w, x * w])
    f = O.ClusterLMM(d.y.to_numpy(float), X, np.column_stack([np.ones(len(d)), x]), g).fit()
    wv = [-1.0, 0.0, 1.0]
    Ls = [np.array([0, 1, 0, v]) for v in wv] + [np.array([0, 0, 0, wv[-1] - wv[0]])]
    lm = L13.LMM(d.y.to_numpy(float), X, [L13.Block(g, np.column_stack([np.ones(len(d)), x]))])
    phi = lm.phi_of([f["G"]], float(f["s2"][0]))
    E["mod_cross"] = dict(beta=lst(f["beta"]), se=lst(np.sqrt(np.diag(f["vcov"]))), G=lst(f["G"]),
                          sigma=float(np.sqrt(f["s2"][0])), wvals=wv,
                          cond=[float(Lc @ f["beta"]) for Lc in Ls], cond_se=[float(np.sqrt(Lc @ f["vcov"] @ Lc)) for Lc in Ls],
                          cond_df=[float(lm.satterthwaite(phi, Lc, True)) for Lc in Ls])
    w1 = d.w1.to_numpy(float)
    X2 = np.column_stack([np.ones(len(d)), x, w1, x * w1])
    f2 = O.ClusterLMM(d.y2.to_numpy(float), X2, np.ones(len(d)), g).fit()
    L2 = [np.array([0, 1, 0, v]) for v in wv]
    E["mod_within"] = dict(beta=lst(f2["beta"]), se=lst(np.sqrt(np.diag(f2["vcov"]))),
                           cond=[float(Lc @ f2["beta"]) for Lc in L2],
                           cond_se=[float(np.sqrt(Lc @ f2["vcov"] @ Lc)) for Lc in L2])
    (HERE / "expected.json").write_bytes(json.dumps(E, indent=1, default=float).encode())


if __name__ == "__main__":
    main()
