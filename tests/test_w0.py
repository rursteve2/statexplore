"""W0 (v1.4.0 Rev4) corrective regressions found by the Application Testing Adapter contracts.

W0-D02: the GEE coefficient table copied geepack's summary column `Pr(>|W|)`, which geepack computes as
`1 - pchisq(W, 1)`: below ~1e-16 the subtraction cancels to an exact 0 (ATA-008 'Time': p shown 0, true 3.29e-92;
the term-test table, computed with lower.tail = FALSE, already showed 3.29e-92).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from statexplore.analysis import mixed as MX
from statexplore.core.importers import import_file


def _gee_data(seed=7, n=150, k=5):
    rng = np.random.default_rng(seed)
    idx = np.repeat(np.arange(1, n + 1), k)
    t = np.tile(np.arange(k, dtype=float), n)
    x = rng.normal(size=n * k)
    y = 2.0 + 1.5 * t + 0.02 * x + rng.normal(0, 0.8, n)[idx - 1] + rng.normal(0, 1.0, n * k)
    return pd.DataFrame({"id": idx.astype(float), "t": t, "x": x, "y": y})


@pytest.mark.r
@pytest.mark.parametrize("family", ["gaussian", "binomial"])
def test_w0_d02_gee_coefficient_p_is_upper_tail_not_one_minus(tmp_path, r_session, family):
    df = _gee_data()
    if family == "binomial":
        df["y"] = (df["y"] > df["y"].median()).astype(float)
    p = tmp_path / "gee.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    ds.set_variable_field("id", "role", "id")
    for v in ("t", "x"):
        ds.set_variable_field(v, "measure", "continuous")
    if family == "binomial":
        ds.set_variable_field("y", "measure", "binary")
    else:
        ds.set_variable_field("y", "measure", "continuous")
    kw = dict(event=1.0) if family == "binomial" else {}
    res, _ = MX.run(r_session, ds, MX.MixedSpec(outcome="y", id="id", time="t", predictors=["x"], interactions="none",
                                                 terms=[["t"], ["x"]], time_type="continuous", random="none",
                                                 residual="independent", family=family, estimator="gee",
                                                 gee_corstr="independence", **kw))
    assert res.status.value in ("ok", "warning"), res.messages
    t = next(t for t in res.tables if t.name.startswith("Coefficients"))
    rows = {r[t.columns.index("term")]: dict(zip(t.columns, r)) for r in t.rows}
    for term, row in rows.items():
        w = row["Wald_chi2"]
        exact = stats.chi2.sf(w, 1)                      # upper tail, no cancellation
        assert row["p"] == pytest.approx(exact, rel=1e-9, abs=0), (term, row["p"], exact)
    # the case that exposed the defect: an upper tail far below 1e-16 that is still a normal double
    small = [r for r in rows.values() if 0 < stats.chi2.sf(r["Wald_chi2"], 1) < 1e-20]
    assert small, "fixture must contain a coefficient with p < 1e-20"
    assert all(r["p"] > 0 for r in small)
