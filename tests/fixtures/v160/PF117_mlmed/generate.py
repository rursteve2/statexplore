"""PF117 - multilevel mediation / moderation fixtures (v1.6.0 workstream G).

Synthetic data only. Run with the project venv: python generate.py  (writes the CSVs next to this file).
Generators, seeds and true parameters are fixed here. The DGPs are "manifest" DGPs: the level-1 variable's between
component is its OBSERVED cluster mean, so the regression estimands of the app (manifest decomposition) are the true
values. expected.json comes from expected.py (independent numpy oracle, no statexplore import); reference_r.json from
reference.R (native lme4 / lmerTest / nlme / lavaan in a separate R session, written independently of the app).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
SEED = 117001

TRUTH = {
    "med111_opp": dict(a_w=0.5, b_w=0.4, a_b=-0.6, b_b=0.5, c_w=0.1, c_b=0.2, sd_u=0.5, sd_v=0.5),
    "med111_rs": dict(a_w=0.4, b_w=0.4, a_b=0.3, b_b=0.3, c_w=0.1, c_b=0.1, sd_a=0.3, sd_b=0.3, cor_ab=0.6,
                      sd_u=0.5, sd_v=0.5),
    "med211": dict(a=0.5, b_w=0.3, b_b=0.4, c=0.2, sd_u=0.5, sd_v=0.5),
    "med221": dict(a=0.5, b=0.4, c=0.1, sd_d=1.0, sd_v=0.5),
    "modmed_first": dict(a_w=0.3, a_wW=0.2, a_b=0.2, b_w=0.4, b_b=0.3, gW=0.1, c_w=0.1, c_b=0.1),
    "modmed_second": dict(a_w=0.5, a_b=0.2, b_w=0.3, b_wW=0.15, b_b=0.3, gW=0.1, c_w=0.1, c_b=0.1),
    "mod_cross": dict(b0=1.0, bx=0.4, bw=0.3, bxw=0.25, sd_u=0.6, sd_slope=0.35),
    "mod_glmm": dict(b0=-0.3, bx=0.5, bw=0.2, bxw=0.3, sd_u=0.7),
    "med221_ics": dict(a_small=0.2, a_large=0.8, b=0.4),
}


def _sizes(rng, J, lo, hi):
    return rng.integers(lo, hi + 1, J)


def _decomp(v, g):
    s = pd.Series(v).groupby(g)
    cm = s.transform("mean").to_numpy()
    means = s.mean().to_numpy()
    return v - cm, cm - means.mean()


def med111(rng, J, t, random=False):
    n = _sizes(rng, J, 6, 14)
    g = np.repeat(np.arange(1, J + 1), n)
    x = rng.normal(0, 1, J)[g - 1] + rng.normal(0, 1, len(g))
    xw, xb = _decomp(x, g)
    if random:
        C = np.array([[t["sd_a"] ** 2, t["cor_ab"] * t["sd_a"] * t["sd_b"]],
                      [t["cor_ab"] * t["sd_a"] * t["sd_b"], t["sd_b"] ** 2]])
        ab = rng.multivariate_normal([t["a_w"], t["b_w"]], C, J)
        aj, bj = ab[:, 0][g - 1], ab[:, 1][g - 1]
    else:
        aj, bj = t["a_w"], t["b_w"]
    m = aj * xw + t["a_b"] * xb + rng.normal(0, t["sd_u"], J)[g - 1] + rng.normal(0, 1, len(g))
    mw, mb = _decomp(m, g)
    y = bj * mw + t["b_b"] * mb + t["c_w"] * xw + t["c_b"] * xb + rng.normal(0, t["sd_v"], J)[g - 1] + \
        rng.normal(0, 1, len(g))
    return pd.DataFrame(dict(cluster=g, x=x.round(6), m=m.round(6), y=y.round(6)))


def med211(rng, J, t):
    n = _sizes(rng, J, 5, 15)
    g = np.repeat(np.arange(1, J + 1), n)
    X = rng.normal(0, 1, J)[g - 1]
    m = t["a"] * X + rng.normal(0, t["sd_u"], J)[g - 1] + rng.normal(0, 1, len(g))
    mw, mb = _decomp(m, g)
    y = t["b_w"] * mw + t["b_b"] * mb + t["c"] * X + rng.normal(0, t["sd_v"], J)[g - 1] + rng.normal(0, 1, len(g))
    return pd.DataFrame(dict(cluster=g, x=X.round(6), m=m.round(6), y=y.round(6)))


def med221(rng, J, t, ics=False):
    n = _sizes(rng, J, 4, 20)
    g = np.repeat(np.arange(1, J + 1), n)
    Xc = rng.normal(0, 1, J)
    if ics:   # informative cluster size: the a path is larger in large clusters
        aj = np.where(n >= 12, t["a_large"], t["a_small"])
        Mc = aj * Xc + rng.normal(0, 0.5, J)
    else:
        Mc = t["a"] * Xc + rng.normal(0, t["sd_d"], J)
    c = t.get("c", 0.1)
    y = t["b"] * Mc[g - 1] + c * Xc[g - 1] + rng.normal(0, t.get("sd_v", 0.5), J)[g - 1] + rng.normal(0, 1, len(g))
    return pd.DataFrame(dict(cluster=g, x=Xc[g - 1].round(6), m=Mc[g - 1].round(6), y=y.round(6)))


def modmed_first(rng, J, t):
    """1-1-1 with a level-2 moderator W of the within a path: M = (a_w + a_wW W) X_w + a_b X_b + g W + u + e."""
    n = _sizes(rng, J, 6, 14)
    g = np.repeat(np.arange(1, J + 1), n)
    W = rng.normal(0, 1, J)[g - 1]
    x = rng.normal(0, 1, J)[g - 1] + rng.normal(0, 1, len(g))
    xw, xb = _decomp(x, g)
    m = (t["a_w"] + t["a_wW"] * W) * xw + t["a_b"] * xb + t["gW"] * W + rng.normal(0, 0.5, J)[g - 1] + \
        rng.normal(0, 1, len(g))
    mw, mb = _decomp(m, g)
    y = t["b_w"] * mw + t["b_b"] * mb + t["c_w"] * xw + t["c_b"] * xb + rng.normal(0, 0.5, J)[g - 1] + \
        rng.normal(0, 1, len(g))
    return pd.DataFrame(dict(cluster=g, x=x.round(6), m=m.round(6), y=y.round(6), w=W.round(6)))


def modmed_second(rng, J, t):
    """1-1-1 with a level-1 moderator W of the within b path (W_w x M_w), W varying within and between clusters."""
    n = _sizes(rng, J, 6, 14)
    g = np.repeat(np.arange(1, J + 1), n)
    w = rng.normal(0, 1, J)[g - 1] * 0.7 + rng.normal(0, 1, len(g))
    ww, wb = _decomp(w, g)
    x = rng.normal(0, 1, J)[g - 1] + rng.normal(0, 1, len(g))
    xw, xb = _decomp(x, g)
    m = t["a_w"] * xw + t["a_b"] * xb + rng.normal(0, 0.5, J)[g - 1] + rng.normal(0, 1, len(g))
    mw, mb = _decomp(m, g)
    y = (t["b_w"] + t["b_wW"] * ww) * mw + t["b_b"] * mb + t["gW"] * ww + 0.1 * wb + t["c_w"] * xw + \
        t["c_b"] * xb + rng.normal(0, 0.5, J)[g - 1] + rng.normal(0, 1, len(g))
    return pd.DataFrame(dict(cluster=g, x=x.round(6), m=m.round(6), y=y.round(6), w=w.round(6)))


def mod_cross(rng, J, t):
    n = _sizes(rng, J, 6, 14)
    g = np.repeat(np.arange(1, J + 1), n)
    W = rng.normal(0, 1, J)[g - 1]
    x = rng.normal(0, 1, len(g))                     # level 1, no between component in the DGP
    slope = t["bx"] + t["bxw"] * W + rng.normal(0, t["sd_slope"], J)[g - 1]
    y = t["b0"] + slope * x + t["bw"] * W + rng.normal(0, t["sd_u"], J)[g - 1] + rng.normal(0, 1, len(g))
    w1 = rng.normal(0, 1, len(g))                    # a level-1 moderator for the within-level control
    y2 = t["b0"] + 0.4 * x + 0.3 * w1 + 0.2 * x * w1 + rng.normal(0, t["sd_u"], J)[g - 1] + rng.normal(0, 1, len(g))
    return pd.DataFrame(dict(cluster=g, x=x.round(6), w=W.round(6), y=y.round(6), w1=w1.round(6), y2=y2.round(6)))


def mod_glmm(rng, J, t):
    n = _sizes(rng, J, 8, 16)
    g = np.repeat(np.arange(1, J + 1), n)
    W = rng.normal(0, 1, J)[g - 1]
    x = rng.normal(0, 1, len(g))
    eta = t["b0"] + t["bx"] * x + t["bw"] * W + t["bxw"] * x * W + rng.normal(0, t["sd_u"], J)[g - 1]
    y = (rng.random(len(g)) < 1 / (1 + np.exp(-eta))).astype(int)
    return pd.DataFrame(dict(cluster=g, x=x.round(6), w=W.round(6), y=y))


def main() -> None:
    rng = np.random.default_rng(SEED)
    out = {
        "med111_opp": med111(rng, 40, TRUTH["med111_opp"]),
        "med111_rs": med111(rng, 80, TRUTH["med111_rs"], random=True),
        "med211": med211(rng, 50, TRUTH["med211"]),
        "med221": med221(rng, 60, TRUTH["med221"]),
        "med221_ics": med221(rng, 60, TRUTH["med221_ics"], ics=True),
        "modmed_first": modmed_first(rng, 60, TRUTH["modmed_first"]),
        "modmed_second": modmed_second(rng, 60, TRUTH["modmed_second"]),
        "mod_cross": mod_cross(rng, 50, TRUTH["mod_cross"]),
        "mod_glmm": mod_glmm(rng, 60, TRUTH["mod_glmm"]),
    }
    few = out["med111_opp"][out["med111_opp"].cluster <= 8].copy()          # 8 clusters (refusal control)
    out["few_clusters"] = few
    out["med111_opp_binm"] = out["med111_opp"].assign(m=(out["med111_opp"].m > 0).astype(int))   # binary mediator
    for name, df in out.items():
        (HERE / f"{name}.csv").write_bytes(df.to_csv(index=False, lineterminator="\n").encode())


if __name__ == "__main__":
    main()
