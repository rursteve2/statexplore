"""v1.7.0 integration: committed versions of the review C probes (P4-3) for group C's routes.

* covariate-adjusted parallel mediation with correlated mediator residuals vs independent NumPy ML algebra (OLS with
  the N divisor; the delta SE of ind_total needs cov(a1, a2) through the correlated residuals), 1e-6;
* std_all of the defined effects = est * sd(x) / sd(y) (N divisor), 1e-6;
* the bootstrap block restores the caller's RNG kind and .Random.seed (lesson A5-D01), checked in a fresh
  `Rscript --vanilla` run of the recorded script with an L'Ecuyer-CMRG state set before it.
Reference: NumPy algebra on synthetic data generated here (seeded); no lavaan in the reference.
"""
from __future__ import annotations

import math
import os
import subprocess

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import mediation as MED
from statexplore.core.importers import import_file

@pytest.fixture(scope="module")
def _own_worker():
    """A worker of this module only (stopped at its end): the session-wide conftest worker would outlive the module
    and count as an R descendant in the E03 stress tests' process checks."""
    from statexplore.rbridge.locate import find_rscript
    from statexplore.rbridge.worker import RWorker

    if find_rscript() is None:
        pytest.skip("R is not installed")
    w = RWorker()
    w.start()
    yield w
    w.stop()


@pytest.fixture
def r_session(_own_worker, tmp_path):
    from statexplore.analysis.session import RSession

    return RSession(_own_worker, tmp_path / "rsession")


TOL = 1e-6


def _ols(Y, Xs):
    X = np.column_stack([np.ones(len(Y))] + Xs)
    XtX = X.T @ X
    beta = np.linalg.solve(XtX, X.T @ Y)
    r = Y - X @ beta
    return beta[1:], r @ r / len(Y), np.linalg.inv(XtX)[1:, 1:], r


@pytest.fixture
def cov_data(tmp_path):
    rng = np.random.default_rng(20261224)
    n = 300
    x = rng.normal(size=n)
    z = 0.4 * x + rng.normal(size=n)
    e = rng.normal(size=n)
    m1 = 0.5 * x + 0.3 * z + e
    m2 = 0.3 * x - 0.2 * z + 0.5 * e + 0.6 * rng.normal(size=n)            # residuals of m1, m2 correlate
    y = 0.4 * m1 + 0.3 * m2 + 0.1 * x + 0.2 * z + rng.normal(size=n)
    p = tmp_path / "cov.csv"
    pd.DataFrame({"x": x, "z": z, "m1": m1, "m2": m2, "y": y}).round(8).to_csv(p, index=False)
    return p


@pytest.mark.r
def test_INTEG_C05_covariate_adjusted_parallel_mediation_and_std_all_vs_numpy(r_session, cov_data):
    d = pd.read_csv(cov_data)
    res, _ = E.fit(r_session, import_file(cov_data),
                   MED.build(MED.MediationSpec("x", ("m1", "m2"), "y", covariates=("z",), mediator_covariances=True)))
    assert res.status.value == "ok", res.messages
    c = res.values["sem"]
    eff = {r["name"]: r for r in c["blocks"]["defined_effects"]["effects"]}
    P = {(q["lhs"], q["op"], q["rhs"]): q for q in c["parameters"]}
    n = len(d)
    ba1, s1, V1, r1 = _ols(d.m1.values, [d.x.values, d.z.values])
    ba2, s2, V2, r2 = _ols(d.m2.values, [d.x.values, d.z.values])
    bb, sy, Vy, _ = _ols(d.y.values, [d.m1.values, d.m2.values, d.x.values, d.z.values])
    a1, a2, b1, b2, cc = ba1[0], ba2[0], bb[0], bb[1], bb[2]
    va1, va2, ca12 = s1 * V1[0, 0], s2 * V2[0, 0], (r1 @ r2 / n) * V1[0, 0]
    Vb = sy * Vy
    g = np.array([b1, b2, a1, a2])
    Vfull = np.zeros((4, 4))
    Vfull[:2, :2] = [[va1, ca12], [ca12, va2]]
    Vfull[2:, 2:] = Vb[:2, :2]
    se_it = math.sqrt(g @ Vfull @ g)
    se_it_nocov = math.sqrt(g @ np.diag(np.diag(Vfull)) @ g)
    g2 = np.append(g, 1.0)
    V2f = np.zeros((5, 5))
    V2f[:4, :4] = Vfull
    V2f[2, 4] = V2f[4, 2] = Vb[0, 2]
    V2f[3, 4] = V2f[4, 3] = Vb[1, 2]
    V2f[4, 4] = Vb[2, 2]
    sdx, sdy = d.x.std(ddof=0), d.y.std(ddof=0)
    want = {("est", "ind_1"): a1 * b1, ("est", "ind_2"): a2 * b2, ("est", "ind_total"): a1 * b1 + a2 * b2,
            ("est", "total"): cc + a1 * b1 + a2 * b2,
            ("se", "ind_1"): math.sqrt(b1 ** 2 * va1 + a1 ** 2 * Vb[0, 0]),
            ("se", "ind_2"): math.sqrt(b2 ** 2 * va2 + a2 ** 2 * Vb[1, 1]),
            ("se", "ind_total"): se_it, ("se", "total"): math.sqrt(g2 @ V2f @ g2),
            ("std_all", "ind_1"): a1 * b1 * sdx / sdy, ("std_all", "total"): (cc + a1 * b1 + a2 * b2) * sdx / sdy}
    for (k, name), v in want.items():
        assert abs(eff[name][k] - v) <= TOL, (k, name, eff[name][k], v)
    assert abs(se_it - se_it_nocov) > 100 * TOL          # negative control: cov(a1, a2) matters for this SE
    assert abs(P[("m1", "~", "x")]["est"] - a1) <= TOL and abs(P[("y", "~", "x")]["est"] - cc) <= TOL
    assert abs(P[("m1", "~", "x")]["se"] - math.sqrt(va1)) <= TOL
    assert c["blocks"]["defined_effects"]["verified"] is True
    assert abs(c["blocks"]["defined_effects"]["reduced_form_total"]["value"] - want[("est", "total")]) <= 1e-10


@pytest.mark.r
def test_INTEG_C07_bootstrap_restores_the_callers_rng_state_in_fresh_r(r_session, cov_data, tmp_path):
    from statexplore.rbridge.locate import find_rscript, r_library, r_libs_env

    res, _ = E.fit(r_session, import_file(cov_data),
                   parse("m1 ~ a*x\ny ~ b*m1 + cp*x\nind := a*b", SemOptions(bootstrap=20, seed=31337)))
    assert res.status.value in ("ok", "warning") and res.values["sem"]["blocks"]["bootstrap"]["retained"] == 20
    script = tmp_path / "rng.R"
    script.write_text("RNGkind(\"L'Ecuyer-CMRG\"); set.seed(5); sx_before <- .Random.seed\n" + res.script +
                      "\ncat('RNG', identical(sx_before, .Random.seed), RNGkind()[1], '\\n')\n", encoding="utf-8")
    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    done = subprocess.run([str(find_rscript()), "--vanilla", str(script)], env=env, capture_output=True, text=True,
                          timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "RNG TRUE L'Ecuyer-CMRG" in done.stdout
