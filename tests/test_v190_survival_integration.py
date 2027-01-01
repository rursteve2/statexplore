"""v1.9.0 time to an event in the rest of the program: 'Your analysis in R' run in a fresh R session, the Visualization
Studio, the report, the exports and a saved project."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.teaching_library.datasets import to_dataset
from statexplore.teaching_library.examples_surv import CODES, DS
from tests import v150_rcode_harness as H

BASE = {"time": ["day"], "status": ["ending"], "id": ["id"]}


def col(r, table, name):
    t = next(t for t in r.tables if t.name == table)
    return pd.DataFrame(t.rows, columns=t.columns)[name].to_numpy(float)


CASES = {
    "km": ("surv_km", {"group": ["admission"]}, {"net_confirmed": True}, {
        "curve": ("fit$surv", lambda r: col(r, "Survival curve", "estimate")),
        "low": ("ifelse(is.na(fit$lower), -1, fit$lower)", lambda r: np.nan_to_num(col(r, "Survival curve", "ci_low"), nan=-1)),
        "median": ("quantile(fit, 0.5)$quantile", lambda r: col(r, "Survival summary", "median")),
        "logrank": ("logrank$chisq", lambda r: col(r, "Log-rank test", "chi2"))}),
    "km_one": ("surv_km", {}, {"net_confirmed": True, "conf": 0.9}, {"curve": ("fit$surv", lambda r: col(r, "Survival curve", "estimate"))}),
    "cif": ("surv_cif", {"group": ["admission"]}, {}, {
        "est": ("fit$pstate[last, event]", lambda r: col(r, "Cumulative incidence summary", "cumulative_incidence")[[0, 2]]),
        "low": ("fit$lower[last, event]", lambda r: col(r, "Cumulative incidence summary", "ci_low")[[0, 2]]),
        "se": ("fit$std.err[last, event]", lambda r: col(r, "Cumulative incidence summary", "se")[[0, 2]])}),
    "cox": ("surv_cox", {"predictors": ["admission", "age", "unit"]}, {}, {
        "b": ("coef(fit)", lambda r: col(r, "Coefficients", "B")), "se": ("sqrt(diag(vcov(fit)))", lambda r: col(r, "Coefficients", "se")),
        "ph": ("ph$table[, 1]", lambda r: col(r, "Proportional hazards", "chi2"))}),
    "cox_strata": ("surv_cox", {"predictors": ["admission", "age"], "strata": ["unit"]}, {"ties": "breslow", "interactions": "two_way"}, {
        "b": ("coef(fit)", lambda r: col(r, "Coefficients", "B")), "se": ("sqrt(diag(vcov(fit)))", lambda r: col(r, "Coefficients", "se"))}),
}


@pytest.fixture(scope="module")
def ds(tmp_path_factory):
    return to_dataset(DS, tmp_path_factory.mktemp("surv"))


def result(r_session, ds, name):
    key, v, o, _ = CASES[name]
    r = run_analysis(r_session, ds, BY_KEY[key], {**BASE, **v}, {**CODES, **o})[0]
    assert r.status.value in ("ok", "warning"), r.messages
    return r


@pytest.mark.r
@pytest.mark.parametrize("name", CASES)
def test_your_analysis_in_R_gives_the_same_numbers(name, r_session, ds, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.static import check

    r = result(r_session, ds, name)
    edu = for_result(r)
    assert edu.status == EXACT_EQUIVALENT, edu.reason
    assert check(edu.code) == []
    run = H.run_fresh(edu_data.export(edu, r, ds, tmp_path / "out", include_data=True, name="e"),
                      {k: f"unname(as.vector({e}))" for k, (e, _) in CASES[name][3].items()})
    assert run.returncode == 0, run.stderr[-2000:]
    for k, (_, want) in CASES[name][3].items():
        assert np.allclose(np.atleast_1d(np.asarray(run.values[k], float)), want(r), rtol=0, atol=1e-10), k


def test_step_curves_are_declared_and_checked():
    from statexplore.viz import payload as P

    def problems(x, y, steps=True):
        ly = P.Layer("c", "line", "model", "curve", {"x": x, "xd": x, "y": y, "series": ["a"] * len(x)}, steps=steps)
        p = P.Payload("t", "fitted", "t", {}, {}, [ly], series_order=["a"])
        return P.check(p)

    assert problems([0.0, 1.0, 1.0, 2.0], [1.0, 1.0, 0.5, 0.5]) == []
    assert problems([0.0, 1.0, 1.0, 2.0], [1.0, 1.0, 0.5, 0.5], steps=False)     # only for a declared step curve
    assert problems([0.0, 1.0, 1.0, 1.0], [1.0, 0.9, 0.8, 0.7])                  # three heights at one time
    assert problems([0.0, 1.0, 1.0], [1.0, 0.5, 0.5])                            # the same element twice
    assert problems([0.0, 2.0, 1.0], [1.0, 0.9, 0.8])                            # time goes back


def test_a_drawing_with_an_event_at_time_zero_is_valid():
    from statexplore.viz import payload as P
    from statexplore.viz.survival_viz import _steps

    rows = [{"group": "A", "time": t, "estimate": y, "ci_low": lo, "ci_high": hi, "censored": c} for t, y, lo, hi, c in
            [(0, 0.9, 0.6, 0.98, 0), (1, 0.9, 0.6, 0.98, 1), (3, 0.5, 0.2, 0.8, 0), (4, 0.0, None, None, 0)]]
    p = P.Payload("t", "fitted", "t", {}, {}, [])
    _steps(p, rows, 1.0)
    assert P.check(p) == []
    curve = next(x for x in p.layers if x.id == "curve").rows
    assert list(zip(curve["x"], curve["y"])) == [(0, 1), (0, .9), (1, .9), (3, .9), (3, .5), (4, .5), (4, 0)]
