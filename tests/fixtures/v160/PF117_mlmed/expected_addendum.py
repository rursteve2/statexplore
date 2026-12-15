"""PF117 addendum (append-only, 2026-12-15): oracle values for the RESTRICTED stacked random part adopted before any
calibration run (README addendum): random intercepts of M and Y independent; random paths (a_j, b_j) unstructured and
independent of the intercepts. Fixed-path stacked model: intercepts independent (the stacked REML fit then equals
the two separate REML equations; cross-equation fixed-effect covariance exactly 0). No statexplore import.
Run: python expected_addendum.py -> expected_addendum.json"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import med_oracle as O  # noqa: E402


def lst(a):
    return [float(v) for v in np.ravel(a)]


def main() -> None:
    A: dict = {}
    d = pd.read_csv(HERE / "med111_rs.csv")
    g = d.cluster.to_numpy()
    xw, xb = O.decomp(d.x, g)
    mw, mb = O.decomp(d.m, g)
    z, X, Z, gg, rg, names = O.stacked(d, {"xw": xw, "xb": xb}, {"mw": mw, "mb": mb, "xw": xw, "xb": xb},
                                       random_slopes=(("M", "xw"), ("Y", "mw")))
    model = O.BlockedClusterLMM(z, X, Z, gg, rg, k_sym=2)
    starts = [model.pack(np.diag([0.3, 0.3, 0.05, 0.05]) + np.diag([0, 0, 0, 0.0]), np.array([1.0, 1.0])),
              model.pack(np.diag([0.6, 0.6, 0.1, 0.1]), np.array([0.8, 0.8]))]
    st = model.fit(starts=starts)
    bs = dict(zip(names, st["beta"]))
    nat, Vn = model.natural_cov(st["G"], st["s2"])
    gr = O.grad(O.sab_blocked, nat)
    sab = float(st["G"][2, 3])
    A["med111_rs"] = dict(structure="pdBlocked(pdSymm(a_j, b_j), pdDiag(I_M, I_Y))", names=names,
                          beta=lst(st["beta"]), se=lst(np.sqrt(np.diag(st["vcov"]))), G=lst(st["G"]),
                          sd_resid=lst(np.sqrt(st["s2"])), logLik=st["logLik"], sigma_ab=sab, natural=lst(nat),
                          natural_cov=lst(Vn), var_sigma_ab=float(gr @ Vn @ gr),
                          ab=bs["M_xw"] * bs["Y_mw"], E_ab=bs["M_xw"] * bs["Y_mw"] + sab,
                          ind_between=bs["M_xb"] * bs["Y_mb"])
    for name, mc, yc in (("med111_opp", ("xw", "xb"), ("mw", "mb", "xw", "xb")), ("med211", ("x",), ("mw", "mb", "x"))):
        d = pd.read_csv(HERE / f"{name}.csv")
        g = d.cluster.to_numpy()
        cols = {"x": d.x.to_numpy(float)}
        cols["xw"], cols["xb"] = O.decomp(d.x, g)
        cols["mw"], cols["mb"] = O.decomp(d.m, g)
        z, X, Z, gg, rg, names = O.stacked(d, {k: cols[k] for k in mc}, {k: cols[k] for k in yc})
        m2 = O.BlockedClusterLMM(z, X, Z, gg, rg, k_sym=0)
        st = m2.fit(starts=[m2.pack(np.diag([0.3, 0.3]), np.array([1.0, 1.0]))])
        A[name] = dict(structure="pdDiag(I_M, I_Y)", names=names, beta=lst(st["beta"]),
                       se=lst(np.sqrt(np.diag(st["vcov"]))), vcov=lst(st["vcov"]), logLik=st["logLik"])
    (HERE / "expected_addendum.json").write_bytes(json.dumps(A, indent=1, default=float).encode())


if __name__ == "__main__":
    main()
