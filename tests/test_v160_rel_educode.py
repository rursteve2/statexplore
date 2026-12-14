"""v1.6.0 T04 for workstream B: every reliability 'Your analysis in R' route, generated from the recorded result,
exported with consent and run in a FRESH ordinary Rscript (bundled library only); its numbers must agree with the
stored result at the route's tier (CF 1e-10 for direct formulas; identical factanal / psych calls give the same values),
so the EXACT_EQUIVALENT claim is evidence-based. Inputs: PF107 / PF108 fixture data."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tests import v150_rcode_harness as H
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.importers import import_file

pytestmark = pytest.mark.r
F7 = Path(__file__).parent / "fixtures" / "v160" / "PF107_reliability"
F8 = Path(__file__).parent / "fixtures" / "v160" / "PF108_omega_ordinal"


def _tab(res, name, col):
    t = [t for t in res.tables if t.name == name][0]
    return pd.DataFrame(t.rows, columns=t.columns)[col].to_numpy(float)


def _sup(res):
    return res.values["supplement"]["reliability"]


CASES = [
    ("alpha_feldt", F7 / "tau300.csv", "rel_alpha", {"ci": "feldt"}, (), {
        "raw": ("rel$total$raw_alpha", lambda r: _tab(r, "Reliability coefficients", "estimate")[:1]),
        "std": ("rel$total$std.alpha", lambda r: _tab(r, "Reliability coefficients", "estimate")[1:]),
        "rdrop": ("rel$item.stats$r.drop", lambda r: _tab(r, "Item statistics", "item_rest_r")),
        "adrop": ("rel$alpha.drop$raw_alpha", lambda r: _tab(r, "Item statistics", "alpha_if_deleted")),
        "feldt": ("feldt", lambda r: [_tab(r, "Reliability coefficients", "ci_low")[0],
                                      _tab(r, "Reliability coefficients", "ci_high")[0]])}),
    ("alpha_bca", F7 / "cong50.csv", "rel_alpha", {"ci": "bca", "boot": 500, "seed": 7}, (), {
        "ci": ("ci_raw", lambda r: [_tab(r, "Reliability coefficients", "ci_low")[0],
                                    _tab(r, "Reliability coefficients", "ci_high")[0]])}),
    ("omega", F8 / "one500.csv", "rel_omega", {"ci": "percentile", "boot": 200, "seed": 3, "if_deleted": False}, (), {
        "obs": ("omega_obs", lambda r: [_sup(r)["omega_obs"]]),
        "model": ("omega_model", lambda r: [_sup(r)["omega_model"]]),
        "ci": ("ci_omega", lambda r: [_tab(r, "Omega coefficients", "ci_low")[0],
                                      _tab(r, "Omega coefficients", "ci_high")[0]])}),
    ("omega_h_sl", F8 / "hier3.csv", "rel_omega_h", {"groups": 3}, (), {
        "oh": ("omega_h", lambda r: [_sup(r)["omega_h"]])}),
    ("omega_h_bif", F8 / "bif3.csv", "rel_omega_h", {"groups": 3, "method": "bifactor"}, (), {
        "oh": ("omega_h", lambda r: [_sup(r)["omega_h"]])}),
    ("split_user_bca", F7 / "cong50.csv", "rel_split_half", {"split": "user", "half_a": "1, 4, 5", "boot": 400,
                                                             "seed": 9}, (), {
        "fit": ("c(r, spearman_brown, flanagan_rulon)", lambda r: [_sup(r)["r"], _sup(r)["spearman_brown"],
                                                                   _sup(r)["flanagan_rulon"]]),
        "ci": ("ci_sb", lambda r: [_tab(r, "Split-half reliability", "ci_low")[0],
                                   _tab(r, "Split-half reliability", "ci_high")[0]])}),
    ("split_random", F7 / "tau300.csv", "rel_split_half", {"split": "random", "split_seed": 99, "ci": "none"}, (), {
        "sb": ("spearman_brown", lambda r: [_sup(r)["spearman_brown"]])}),
    ("kr", F7 / "rasch300.csv", "rel_kr", {"ci": "feldt"}, (), {
        "kr": ("c(kr20, kr21)", lambda r: _tab(r, "KR coefficients", "estimate"))}),
    ("ordinal", F8 / "ord4.csv", "rel_ordinal", {}, ("ordinal",), {
        "est": ("c(ordinal_alpha, omega_latent, green_yang)", lambda r: _tab(r, "Ordinal reliability", "estimate"))}),
    ("compare", F7 / "tau300.csv", "rel_compare", {"version_b": "1-5", "boot": 300, "seed": 4}, (), {
        "d": ("diff_ab(X)", lambda r: [_tab(r, "Scale comparison (same respondents)", "estimate")[2]]),
        "ci": ("ci_diff", lambda r: [_tab(r, "Scale comparison (same respondents)", "ci_low")[2],
                                     _tab(r, "Scale comparison (same respondents)", "ci_high")[2]])}),
]


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_T04_reliability_route_agrees_in_fresh_R(case, r_session, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.static import check

    name, path, key, opts, measure, probes = case
    ds = import_file(path)
    if measure:
        for v in list(ds.variables):
            ds.set_variable_field(v, "measure", measure[0])
    res, _ = run_analysis(r_session, ds, BY_KEY[key], {"items": list(ds.variables)}, opts)
    assert res.status.value in ("ok", "warning"), res.messages
    edu = for_result(res)
    assert edu.status == EXACT_EQUIVALENT, edu.reason
    assert check(edu.code) == []
    folder = edu_data.export(edu, res, ds, tmp_path / "out", include_data=True, name="export")
    run = H.run_fresh(folder, {k: v[0] for k, v in probes.items()})
    assert run.returncode == 0, run.stderr[-2000:]
    for k, (_expr, want) in probes.items():
        got = run.values[k]
        assert not isinstance(got, str), got
        w = np.asarray(want(res), float)
        assert np.allclose(np.asarray(got, float), w, rtol=0, atol=1e-10), (k, got, w)


def test_T04_cluster_bootstrap_and_weighted_omega_point_to_full_code(r_session, tmp_path):
    from statexplore.export.edu_code import NOT_AVAILABLE, for_result

    ds = import_file(F8 / "one500.csv")
    res, _ = run_analysis(r_session, ds, BY_KEY["rel_omega"], {"items": list(ds.variables)},
                          {"ci": "none", "weights": "1,1,1,2,2,2", "if_deleted": False})
    edu = for_result(res)
    assert edu.status == NOT_AVAILABLE and "Full reproducibility code" in edu.reason
