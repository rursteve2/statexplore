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
