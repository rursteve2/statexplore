"""PF114 expected values: independent optimisation of the oracle likelihoods (glmm_oracle.py). No statexplore import.
AGHQ cases: integrated likelihood by adaptive GH with Q = 30 nodes per dimension (node convergence vs Q = 60 recorded).
Laplace cases: the lme4 / PIRLS Laplace convention (expected-information Hessian; = observed for canonical links)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from glmm_oracle import GLMM, Family  # noqa: E402

CASES = {
    # id: (csv, family, link, phi start, slopes?, offset?, trials?, method)
    "pois_ri_aghq": ("pois_ri", "poisson", "log", None, False, "e", None, "aghq"),
    "pois_ri_laplace": ("pois_ri", "poisson", "log", None, False, "e", None, "laplace_pirls"),
    "nb2_ri_aghq": ("nb2_ri", "nb2", "log", 1.0, False, "e", None, "aghq"),
    "nb2_ri_laplace": ("nb2_ri", "nb2", "log", 1.0, False, "e", None, "laplace_pirls"),
    "gamma_ri_aghq": ("gamma_ri", "gamma", "log", 1.0, False, None, None, "aghq"),
    "gamma_ri_laplace": ("gamma_ri", "gamma", "log", 1.0, False, None, None, "laplace_pirls"),
    "pois_rs_aghq": ("pois_rs", "poisson", "log", None, True, None, None, "aghq"),
    "pois_rs_laplace": ("pois_rs", "poisson", "log", None, True, None, None, "laplace_pirls"),
    "nb2_rs_aghq": ("nb2_rs", "nb2", "log", 1.0, True, None, None, "aghq"),
    "bin_probit_laplace": ("bin_probit", "binomial", "probit", None, False, None, None, "laplace_pirls"),
    "bin_cloglog_laplace": ("bin_cloglog", "binomial", "cloglog", None, False, None, None, "laplace_pirls"),
    "bin_trials_laplace": ("bin_trials", "binomial", "logit", None, False, None, "n", "laplace_pirls"),
    "bin_trials_aghq": ("bin_trials", "binomial", "logit", None, False, None, "n", "aghq"),
    "bin_rs_laplace": ("bin_rs", "binomial", "logit", None, True, None, None, "laplace_pirls"),
}


def model(case):
    csv, fam, link, phi, rs, off, tr, method = CASES[case]
    d = pd.read_csv(HERE / f"{csv}.csv")
    y = d["k" if tr else "y"].to_numpy(float)
    X = np.column_stack([np.ones(len(d)), d.x])
    Z = X.copy() if rs else np.ones((len(d), 1))
    return GLMM(y, X, Z, d.g, Family(fam, link, phi), None if off is None else np.log(d[off]),
                None if tr is None else d[tr]), method


def main() -> None:
    out = {"oracle": "glmm_oracle.py (numpy " + np.__version__ + ")", "cases": {}}
    for case in CASES:
        m, method = model(case)
        f = m.fit(method, Q=30)
        rec = dict(f, method=method)
        if method == "aghq":
            rec["node_check_Q60"] = abs(m.loglik(f["beta"], f["G"], "aghq", 60) - f["logLik"])
        out["cases"][case] = rec
        print(case, f["logLik"], flush=True)
    (HERE / "expected.json").write_bytes((json.dumps(out, indent=1) + "\n").encode())


if __name__ == "__main__":
    main()
