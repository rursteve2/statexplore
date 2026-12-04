"""Alpha.5 integration regressions (defects found while integrating the four correction workstreams)."""
from __future__ import annotations

import pytest

from tests.test_v135 import _legacy_run, fx


@pytest.mark.r
@pytest.mark.slow
@pytest.mark.timeout(3600)
def test_a5_d01_validation_fit_cap_does_not_outlive_its_chunk(r_session):
    """A capped validation chunk (forced to stop at 10 fits) must leave the persistent R session without a cap:
    otherwise every later ordinary fit in the session (mixed models count their optimizer attempts) is refused."""
    from statexplore.discovery import validate as V

    d = fx("Test55L_LegacyUnderflow")
    run = _legacy_run(d)
    v = V.ValidationRunner(r_session, d, run, V.ValidationConfig(target="rows", modes=["holdout"], seed=3,
                                                                  max_fits=10_000))
    v.budget["cap"] = 2
    out = v.execute()
    assert out["status"] == "partial" and any("fit budget reached" in p for p in out["problems"])
    res = r_session.worker.run("sx_result <- list(capped = exists('sx_fit_budget') && is.finite(sx_fit_budget$cap))")
    assert res.result["capped"] is False


@pytest.mark.r
def test_a5_d02_cronbach_alpha_scores_ordinal_items_by_their_codes_and_refuses_nominal(r_session, tmp_path):
    """Ordinal items reach R as labelled factors: psych::alpha failed ("non-numeric argument"). They are now scored by
    their numeric codes (oracle: Cronbach's formula on the codes; codes 1/2/10 make a factor-index mapping detectable),
    and a nominal item is refused before R."""
    import numpy as np
    import pandas as pd

    from statexplore.analysis.framework import AnalysisInputError
    from tests.test_analyses import load, run, tab

    rng = np.random.default_rng(11)
    true = rng.normal(size=150)
    codes = np.array([1, 2, 10])
    df = pd.DataFrame({f"i{k}": codes[np.digitize(true + rng.normal(size=150), [-0.5, 0.5])] for k in range(4)})
    ds = load(tmp_path, df)
    for c in df.columns:
        ds.set_variable_field(c, "measure", "ordinal")
    res, _ = run(r_session, ds, "alpha", items=list(df.columns))
    X = df.to_numpy(float)
    k = X.shape[1]
    alpha = k / (k - 1) * (1 - X.var(axis=0, ddof=1).sum() / X.sum(axis=1).var(ddof=1))
    assert tab(res, "Reliability").iloc[0]["raw_alpha"] == pytest.approx(alpha, rel=1e-9)
    ds.set_variable_field("i0", "measure", "nominal")
    with pytest.raises(AnalysisInputError, match="nominal"):
        run(r_session, ds, "alpha", items=list(df.columns))
