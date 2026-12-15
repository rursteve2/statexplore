"""PF114 - GLMM expansion and diagnostics (v1.6.0 workstream E). Synthetic data, seed 114001.
Writes the CSVs; expected.py computes the independent oracle values (glmm_oracle.py)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import norm

HERE = Path(__file__).parent
SEED = 114001


def base(rng, k=40, m=8, d=1, G=None):
    g = np.repeat(np.arange(k), m)
    x = rng.normal(size=k * m).round(6)
    if d == 1:
        u = rng.normal(0, 0.6, k)[g]
        return g, x, u, np.zeros_like(x)
    U = rng.multivariate_normal([0, 0], G, k)
    return g, x, U[g, 0], U[g, 1]


def main() -> None:
    rng = np.random.default_rng(SEED)
    out = {}
    g, x, u, _ = base(rng)
    e = rng.uniform(0.5, 3, g.size).round(4)
    out["pois_ri"] = dict(g=g + 1, x=x, e=e, y=rng.poisson(e * np.exp(0.2 + 0.4 * x + u)))
    g, x, u, _ = base(rng)
    e = rng.uniform(0.5, 3, g.size).round(4)
    mu = e * np.exp(0.5 + 0.3 * x + u)
    out["nb2_ri"] = dict(g=g + 1, x=x, e=e, y=rng.negative_binomial(2.0, 2.0 / (2.0 + mu)))
    g, x, u, _ = base(rng)
    out["gamma_ri"] = dict(g=g + 1, x=x, y=rng.gamma(3.0, np.exp(0.5 + 0.3 * x + u) / 3.0).round(8))
    g, x, u, s = base(rng, d=2, G=np.array([[0.4, 0.1], [0.1, 0.09]]))
    out["pois_rs"] = dict(g=g + 1, x=x, y=rng.poisson(np.exp(0.3 + 0.5 * x + u + s * x)))
    g, x, u, s = base(rng, d=2, G=np.array([[0.4, 0.1], [0.1, 0.09]]))
    mu = np.exp(0.6 + 0.4 * x + u + s * x)
    out["nb2_rs"] = dict(g=g + 1, x=x, y=rng.negative_binomial(3.0, 3.0 / (3.0 + mu)))
    g, x, u, _ = base(rng, k=50, m=10)
    out["bin_probit"] = dict(g=g + 1, x=x, y=(rng.random(g.size) < norm.cdf(-0.2 + 0.6 * x + u)).astype(int))
    g, x, u, _ = base(rng, k=50, m=10)
    out["bin_cloglog"] = dict(g=g + 1, x=x, y=(rng.random(g.size) < 1 - np.exp(-np.exp(-0.5 + 0.5 * x + u))).astype(int))
    g, x, u, _ = base(rng)
    n = rng.integers(1, 8, g.size)
    out["bin_trials"] = dict(g=g + 1, x=x, n=n, k=rng.binomial(n, expit(-0.3 + 0.5 * x + u)))
    g, x, u, s = base(rng, k=50, m=10, d=2, G=np.array([[0.8, 0.1], [0.1, 0.25]]))
    out["bin_rs"] = dict(g=g + 1, x=x, y=(rng.random(g.size) < expit(0.1 + 0.7 * x + u + s * x)).astype(int))
    g, x, u, _ = base(rng, k=50, m=8)
    lat = 0.8 * x + u + rng.logistic(size=g.size)
    out["ordinal"] = dict(g=g + 1, x=x, y=np.digitize(lat, [-1.0, 0.0, 1.2]) + 1)
    g, x, u, _ = base(rng, k=20, m=8)
    out["separation"] = dict(g=g + 1, x=x, y=(x > 0).astype(int))
    g, x, u, _ = base(rng)
    out["nb2_poisson"] = dict(g=g + 1, x=x, y=rng.poisson(np.exp(0.4 + 0.3 * x + u)))
    for k, v in out.items():
        (HERE / f"{k}.csv").write_bytes(pd.DataFrame(v).to_csv(index=False, lineterminator="\n").encode())


if __name__ == "__main__":
    main()
