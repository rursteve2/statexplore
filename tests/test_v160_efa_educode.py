"""v1.6.0 T04 for workstream D: every PCA / EFA 'Your analysis in R' route, generated from the recorded result,
exported with consent and run in a FRESH ordinary Rscript (bundled library only, --vanilla); its numbers must agree with
the stored result (CF 1e-10 for direct formulas and identical package calls; rotations use the same seeded starts and
selection rule; identical seeded null draws for parallel analysis), so the EXACT_EQUIVALENT claim is evidence-based.
Configurations outside the concise code point to the Full reproducibility code (NOT_AVAILABLE with the reason).
Inputs: PF111 fixture data."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from tests import v150_rcode_harness as H
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.importers import import_file

pytestmark = pytest.mark.r
F = Path(__file__).parent / "fixtures" / "v160" / "PF111_factor_matrices"


def _sup(r):
    return r.values["supplement"]["factor"]


def _flat(rows):
    return np.array(rows, float).ravel()


def _flat_t(rows):
    """R matrices are column-major when flattened by unlist(): compare with the transposed stored rows."""
    return np.array(rows, float).T.ravel()


CASES = [
    ("matrix_pearson", "cont12", "fa_matrix", {}, (), {
        "R": ("R", lambda r: _flat_t(_sup(r)["matrix"]["R"])),
        "kmo": ("kmo$MSA", lambda r: [_sup(r)["kmo"]["overall"]]),
        "msa": ("kmo$MSAi", lambda r: _sup(r)["kmo"]["msa"]),
        "bart": ("bart$chisq", lambda r: [_sup(r)["bartlett"]["chi2"]])}),
    ("matrix_polychoric", "ord8", "fa_matrix", {"matrix": "polychoric"}, ("ordinal",), {
        "R": ("R", lambda r: _flat_t(_sup(r)["matrix"]["R"]))}),
    ("pca_cor_scores", "cont12", "fa_pca", {"scores": "standardized", "n_comp": 3, "rotate": "varimax"}, (), {
        "lam": ("lambda", lambda r: _sup(r)["eigenvalues"]),
        "load": ("cor_loadings", lambda r: np.array(_sup(r)["loadings_corr"], float)[:, :3].T.ravel()),
        "rot": ("rotated", lambda r: _flat_t(_sup(r)["rotated"])),
        "scores": ("scores", lambda r: np.array(_sup(r)["scores"]["values"], float).ravel())}),
    ("pca_cov", "cont12", "fa_pca", {"basis": "covariance"}, (), {
        "load": ("cor_loadings", lambda r: _flat_t(_sup(r)["loadings_corr"]))}),
    ("efa_ml_oblimin_scores", "cont12", "fa_efa", {"n_factors": 3, "rotation": "oblimin", "scores": "tenberge"}, (), {
        "P": ("P", lambda r: _flat_t(_sup(r)["pattern"])),
        "Phi": ("Phi", lambda r: _flat_t(_sup(r)["phi"])),
        "h2": ("communality", lambda r: _sup(r)["communality"]),
        "scores": ("scores", lambda r: np.array(_sup(r)["scores"]["values"], float).ravel())}),
    ("efa_pa_promax", "cont12", "fa_efa", {"n_factors": 3, "method": "pa", "rotation": "promax"}, (), {
        "P": ("P", lambda r: _flat_t(_sup(r)["pattern"])), "Phi": ("Phi", lambda r: _flat_t(_sup(r)["phi"]))}),
    ("efa_minres_geomin_bartlett", "cont24", "fa_efa", {"n_factors": 4, "method": "minres",
                                                       "rotation": "geomin_orthogonal", "scores": "bartlett"}, (), {
        "P": ("P", lambda r: _flat_t(_sup(r)["pattern"])),
        "scores": ("scores", lambda r: np.array(_sup(r)["scores"]["values"], float).ravel())}),
    ("efa_equamax", "cont24", "fa_efa", {"n_factors": 4, "rotation": "equamax", "scores": "regression"}, (), {
        "P": ("P", lambda r: _flat_t(_sup(r)["pattern"])),
        "scores": ("scores", lambda r: np.array(_sup(r)["scores"]["values"], float).ravel())}),
    ("retention_perm", "cont12", "fa_retention", {"pa_B": 60, "pa_seed": 5}, (), {
        "fa": ("ev_fa", lambda r: _sup(r)["eig_fa"]),
        "map": ("map", lambda r: np.column_stack([_sup(r)["map"]["squared"], _sup(r)["map"]["fourth"]]).ravel()),
        "null": ("c(null_pca, null_fa)", lambda r: list(_sup(r)["pa"]["null_pca"]) + list(_sup(r)["pa"]["null_fa"]))}),
    ("retention_normal_mean", "cont12", "fa_retention", {"pa_B": 40, "pa_null": "normal", "pa_stat": "mean",
                                                         "map": False}, (), {
        "null": ("c(null_pca, null_fa)", lambda r: list(_sup(r)["pa"]["null_pca"]) + list(_sup(r)["pa"]["null_fa"]))}),
]


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_T04_factor_route_agrees_in_fresh_R(case, r_session, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.static import check

    name, data, key, opts, measure, probes = case
    ds = import_file(F / f"{data}.csv")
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
        w = np.asarray(want(res), float).ravel()
        g = np.asarray(got, float).ravel()
        assert g.shape == w.shape, (k, g.shape, w.shape)
        assert np.allclose(g, w, rtol=0, atol=1e-10), (k, np.max(np.abs(g - w)))


@pytest.mark.parametrize("opts,why", [({"n_factors": 3, "bootstrap": True, "boot_B": 20}, "bootstrap stability"),
                                      ({"matrix": "pearson_pairwise", "n_factors": 3}, "pearson_pairwise matrix")])
def test_T04_uncovered_configurations_point_to_full_code(r_session, opts, why):
    from statexplore.export.edu_code import NOT_AVAILABLE, for_result

    ds = import_file(F / "cont12.csv")
    res, _ = run_analysis(r_session, ds, BY_KEY["fa_efa"], {"items": list(ds.variables)}, opts)
    edu = for_result(res)
    assert edu.status == NOT_AVAILABLE and "Full reproducibility code" in edu.reason and why in edu.reason
