"""v1.6.0 integration (ifix) task 4: F08 factor scores saved as D01 derived variables (op factor_score, bound to the
stored solution id / digest) and the framework pairwise-validation opt-out for F03 pairwise matrices.

Oracles: numpy recomputation of the regression (Thurstone) weights W = R^-1 P Phi from the stored pattern / Phi tables
and the complete-case correlation matrix, the training means / SDs from the data, scores = Z W (explicit loops);
numpy pairwise Pearson correlations. Adverse: edited digest, changed data, wrong factor, result without scores,
listwise matrix on data without a complete row (default unchanged).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import AnalysisInputError, run_analysis, validate
from statexplore.core import factor_scores as FS
from statexplore.core.dataset import DerivedRefused
from statexplore.core.importers import import_file
from statexplore.core.schema import Status
from statexplore.teaching_library import datasets as D

ABI = ["vocabulary", "reading", "verbal_analogies", "arithmetic", "number_series", "geometry"]


def _ability(tmp_path: Path, holes: bool = True, edit: bool = False):
    df = D.DATASETS["ds.efa_ability6"].frame()
    if holes:                                   # a few missing items: those rows get no score
        for i, c in ((3, "reading"), (17, "geometry"), (40, "arithmetic")):
            df.loc[i, c] = np.nan
    if edit:
        df.loc[5, "vocabulary"] += 1.0
    p = tmp_path / ("abi_edit.csv" if edit else "abi.csv")
    df.to_csv(p, index=False)
    return import_file(p), df


def _efa(sess, ds, **o):
    opts = {"n_factors": 2, "method": "ml", "rotation": "oblimin", "scores": "regression", **o}
    res = run_analysis(sess, ds, BY_KEY["fa_efa"], {"items": ABI}, opts)[0]
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


def _tab(res, name):
    t = [t for t in res.tables if t.name.startswith(name)]
    assert len(t) == 1, [x.name for x in res.tables]
    return t[0]


def _oracle_scores(res, df):
    """Regression weights from the stored pattern / Phi and the complete-case R (numpy), applied to the data."""
    X = df[ABI].to_numpy(float)
    ok = ~np.isnan(X).any(axis=1)
    Xc = X[ok]
    mu = Xc.mean(axis=0)
    sd = Xc.std(axis=0, ddof=1)
    R = np.corrcoef(Xc, rowvar=False)
    pt = _tab(res, "Pattern")
    fac = [c for c in pt.columns if c.startswith("ML")]
    P = np.array([[r[list(pt.columns).index(f)] for f in fac] for r in pt.rows], float)
    ph = _tab(res, "Factor correlations")
    Phi = np.array([[r[list(ph.columns).index(f)] for f in fac] for r in ph.rows], float)
    W = np.linalg.solve(R, P @ Phi)
    out = np.full((len(X), len(fac)), np.nan)
    for i in np.where(ok)[0]:
        for j in range(len(fac)):
            out[i, j] = sum((X[i, k] - mu[k]) / sd[k] * W[k, j] for k in range(len(ABI)))
    return fac, out


@pytest.mark.r
def test_D01_F08_factor_score_variable_matches_numpy_oracle_and_stored_scores(r_session, tmp_path):
    ds, df = _ability(tmp_path)
    res = _efa(r_session, ds)
    fac, want = _oracle_scores(res, df)
    sol = FS.solution_from_result(res)
    assert sol["factors"] == fac and sol["items"] == ABI and sol["result_id"] == res.id
    for j, f in enumerate(fac):
        FS.add_factor_score(ds, res, f, f"{f}_score", confirmed=True)
        got = ds.column(f"{f}_score").to_numpy(float)
        assert np.array_equal(np.isnan(got), np.isnan(want[:, j]))          # rows with a missing item: no score
        m = ~np.isnan(want[:, j])
        assert np.allclose(got[m], want[m, j], rtol=1e-7, atol=1e-9)        # independent weights (solve tolerance)
        stored = np.array(FS.scores_block(res)["values"][j], float)
        rows = np.array(FS.scores_block(res)["rows"], int) - 1
        assert np.allclose(got[rows], stored, rtol=1e-10, atol=1e-12)       # binding: the stored scores
    assert int(np.isnan(ds.column(f"{fac[0]}_score").to_numpy(float)).sum()) == 3


@pytest.mark.r
def test_D01_F08_lineage_node_binds_solution_id_and_digest(r_session, tmp_path):
    ds, _ = _ability(tmp_path)
    res = _efa(r_session, ds)
    FS.add_factor_score(ds, res, "ML1", "f1", confirmed=True)
    node = ds.lineage.node("f1")
    p = node.params
    assert node.op == "factor_score" and node.confirmed_by_user
    assert p["solution"]["result_id"] == res.id and p["solution_digest"] == FS.solution_digest(p["solution"])
    assert len(node.source_ids) == len(ABI)
    status, reasons = ds.lineage_status("f1")
    assert status.lower() == "current" and not reasons, (status, reasons)
    ds.require_current(["f1"])                                             # usable in a new fit


@pytest.mark.r
def test_D01_F08_R_twin_matches_python(r_session, tmp_path):
    ds, _ = _ability(tmp_path)
    res = _efa(r_session, ds)
    FS.add_factor_score(ds, res, "ML2", "f2", confirmed=True)
    r_session.ensure_data(ds)
    a = ds.var("f2").alias
    out = r_session.worker.run(f'sx_result <- list(v = I(dat[["{a}"]]))').result
    r_vals = np.array([np.nan if v is None else v for v in out["v"]], float)
    py = ds.column("f2").to_numpy(float)
    assert np.array_equal(np.isnan(r_vals), np.isnan(py))
    m = ~np.isnan(py)
    assert np.allclose(r_vals[m], py[m], rtol=1e-12, atol=1e-12)


@pytest.mark.r
def test_D01_F08_refusals_digest_data_factor_and_unavailable(r_session, tmp_path):
    ds, _ = _ability(tmp_path)
    res = _efa(r_session, ds)
    spec = FS.factor_score_spec(res, "ML1", "f1")
    spec.params["solution"]["weights"][0][0] += 1e-6                         # edited solution, old digest
    with pytest.raises(DerivedRefused) as e:
        ds.add_derived(spec)
    assert e.value.rid == "d01.derive.factor_solution_mismatch"
    with pytest.raises(DerivedRefused) as e:
        FS.add_factor_score(ds, res, "ML9", "f9")
    assert e.value.rid == "d01.derive.factor_solution_mismatch"
    ds2, _ = _ability(tmp_path, edit=True)                                 # not the data the solution was fitted on
    with pytest.raises(DerivedRefused) as e:
        FS.add_factor_score(ds2, res, "ML1", "f1")
    assert e.value.rid == "d01.derive.factor_solution_mismatch"
    assert "f1" not in ds2.variables
    none = _efa(r_session, ds, scores="none")
    with pytest.raises(DerivedRefused) as e:
        FS.solution_from_result(none)
    assert e.value.rid == "d01.derive.factor_scores_unavailable"
    pca = run_analysis(r_session, ds, BY_KEY["fa_pca"], {"items": ABI}, {"n_comp": 2})[0]
    with pytest.raises(DerivedRefused) as e:
        FS.solution_from_result(pca)
    assert e.value.rid == "d01.derive.factor_scores_unavailable"
    from statexplore.core import refusals

    for rid in ("d01.derive.factor_solution_mismatch", "d01.derive.factor_scores_unavailable"):
        r = refusals.lookup(rid)
        assert r is not None


def test_D01_F08_digest_is_canonical_and_sensitive():
    sol = {"schema": FS.SCHEMA, "result_id": "abc", "method": "regression", "items": ["a", "b"], "factors": ["F1"],
           "center": [1.0, 2.0], "scale": [1.0, 2.0], "weights": [[0.5], [0.25]]}
    d = FS.solution_digest(sol)
    assert d == FS.solution_digest(dict(reversed(list(sol.items()))))        # key order irrelevant
    assert d != FS.solution_digest({**sol, "weights": [[0.5], [0.250000001]]})
    with pytest.raises(Exception):
        FS.check_solution({**sol, "scale": [1.0, 0.0]}, d, ["a", "b"], "F1")


def test_D01_F08_derive_dialog_does_not_offer_factor_score(qtbot, tmp_path):
    from statexplore.gui.derive_dialogs import DeriveDialog

    ds, _ = _ability(tmp_path, holes=False)
    dlg = DeriveDialog(ds)
    qtbot.addWidget(dlg)
    ops = [dlg.op.itemData(i) for i in range(dlg.op.count())]
    assert "factor_score" not in ops and "reverse" in ops


def test_D01_F08_factor_page_has_save_scores_button(qtbot):
    from statexplore.gui.pages.factor import FactorPage
    from statexplore.gui.state import AppState

    page = FactorPage(AppState())
    qtbot.addWidget(page)
    assert page.save_scores.text().startswith("Save factor scores") and not page.save_scores.isEnabled()


# ------------------------------------------------------------------------------------------- pairwise opt-out (F03)

def _no_complete_row(tmp_path):
    g = np.random.default_rng(16003)
    n = 60
    z = g.normal(size=(n, 3)) @ np.linalg.cholesky(np.array([[1, .5, .3], [.5, 1, .4], [.3, .4, 1]])).T
    df = pd.DataFrame(np.round(z * 10 + 50, 2), columns=["x1", "x2", "x3"])
    for i in range(n):
        df.iloc[i, i % 3] = np.nan                  # every row misses exactly one item: no complete row
    p = tmp_path / "pairwise.csv"
    df.to_csv(p, index=False)
    return import_file(p), df


def test_F03_pairwise_optout_spec_flag_declared_and_default_unchanged():
    for k in ("fa_matrix", "fa_pca", "fa_retention", "fa_efa"):
        assert BY_KEY[k].pairwise_when == ("matrix", "pearson_pairwise")
    assert sum(1 for s in BY_KEY.values() if s.pairwise_when is not None) == 4      # nobody else opted out


def test_F03_listwise_still_refused_without_complete_rows(tmp_path):
    ds, _ = _no_complete_row(tmp_path)
    with pytest.raises(AnalysisInputError):
        validate(BY_KEY["fa_matrix"], ds, {"items": ["x1", "x2", "x3"]}, {"matrix": "pearson"})


@pytest.mark.r
def test_F03_pairwise_matrix_without_complete_rows_runs_and_matches_numpy(r_session, tmp_path):
    """RED on dev/v160 884d4d4 (framework.validate refused: no complete case); GREEN with the opt-out."""
    ds, df = _no_complete_row(tmp_path)
    vars_ = {"items": ["x1", "x2", "x3"]}
    validate(BY_KEY["fa_matrix"], ds, vars_, {"matrix": "pearson_pairwise"})
    res = run_analysis(r_session, ds, BY_KEY["fa_matrix"], vars_, {"matrix": "pearson_pairwise"})[0]
    assert res.status in (Status.OK, Status.WARNING, Status.INVALID), res.messages
    t = _tab(res, "Analysed correlation matrix")
    cols = list(t.columns)
    for i, a in enumerate(["x1", "x2", "x3"]):
        for b in ["x1", "x2", "x3"]:
            m = df[[a, b]].dropna()
            want = 1.0 if a == b else float(np.corrcoef(m[a], m[b])[0, 1])
            assert math.isclose(t.rows[i][cols.index(b)], want, rel_tol=1e-10, abs_tol=1e-12), (a, b)
