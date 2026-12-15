"""v1.6.0 workstream D: every typed refusal / flag of the F01-F09 roster rows (and the two declared additional ids).

Each refusal is checked for its stable id, the registry reason and an actionable alternative. Refusals decided before
R must never reach the R session (NoR); refusals decided inside the generated script come back as status INVALID with
`values["refusal"]` and no tables. Partial refusals (one statistic of a result, e.g. Bartlett) carry the id in the
table and in values["supplement"]["factor"]["refusals"]. Adverse data are generated here with fixed seeds.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis, validate
from statexplore.analysis.route_refusals import RouteRefusal
from statexplore.core.importers import import_file
from statexplore.core.refusals import lookup
from statexplore.core.schema import Status


class NoR:
    """A refused configuration must never reach the R session."""

    def new_plot_path(self):
        raise AssertionError("plot path requested")

    def run(self, *a, **k):
        raise AssertionError("a refused configuration reached the R session")


def _write(tmp: Path, name: str, df: pd.DataFrame):
    p = tmp / f"{name}.csv"
    p.write_bytes(df.to_csv(index=False, lineterminator="\n").encode("utf-8"))
    return import_file(p)


def _cont(tmp, seed=1, n=200, name="cont"):
    rng = np.random.default_rng(seed)
    F = rng.normal(size=(n, 2))
    X = np.column_stack([F[:, 0] * .7 + rng.normal(size=n) * .7 for _ in range(3)]
                        + [F[:, 1] * .7 + rng.normal(size=n) * .7 for _ in range(3)])
    return _write(tmp, name, pd.DataFrame(np.round(X, 6), columns=[f"x{j + 1}" for j in range(6)]))


def _ordinal(tmp, sparse=False, n=1000, name="ord"):
    rng = np.random.default_rng(3)
    F = rng.normal(size=n)
    Z = np.column_stack([F * .6 + rng.normal(size=n) * .8 for _ in range(4)])
    X = np.digitize(Z, [-1.0, 0.0, 1.0]) + 1
    if not sparse:                                       # positive data: every bivariate cell observed
        assert all((pd.crosstab(X[:, a], X[:, b]).to_numpy() > 0).all() and pd.crosstab(X[:, a], X[:, b]).size == 16
                   for a in range(4) for b in range(a + 1, 4))
    if sparse:
        X = X[:40]
        X[:, 0] = np.where(X[:, 0] == 4, 3, X[:, 0])      # category 4 of item 1 unobserved
    ds = _write(tmp, name, pd.DataFrame(X, columns=[f"o{j + 1}" for j in range(4)]))
    for v in list(ds.variables):
        ds.set_variable_field(v, "measure", "ordinal")
    return ds


def _items(ds):
    return {"items": list(ds.variables)}


def _assert_refusal(e_or_rec, rid):
    rec = e_or_rec.as_dict() if hasattr(e_or_rec, "as_dict") else e_or_rec
    d = lookup(rid)
    assert rec["id"] == rid
    assert rec["reason"] == d.reason and rec["alternative"] == d.alternative
    assert rec["reason"].strip() and rec["alternative"].strip()


def _refused_before_r(ds, key, opts, rid, vars_=None):
    with pytest.raises(RouteRefusal) as ei:
        run_analysis(NoR(), ds, BY_KEY[key], vars_ or _items(ds), opts)
    _assert_refusal(ei.value, rid)
    with pytest.raises(RouteRefusal):                      # the GUI's pre-run validation refuses identically
        validate(BY_KEY[key], ds, vars_ or _items(ds), opts)
    return ei.value


@pytest.fixture(scope="module")
def sess(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    return RSession(r_worker, tmp_path_factory.mktemp("efa_ref") / "rs")


def _run(sess, ds, key, opts=None, internal=None, vars_=None):
    return run_analysis(sess, ds, BY_KEY[key], vars_ or _items(ds), opts or {}, internal=internal)[0]


def _refused_in_r(res, rid):
    assert res.status is Status.INVALID, res.messages
    assert res.tables == []
    _assert_refusal(res.values["refusal"], rid)
    assert any(f"[{rid}]" in m for m in res.messages)


# ------------------------------------------------------------------------------------------- refused before R

def test_F01_refuse_constant_column(tmp_path):
    d = _cont(tmp_path)
    df = d.analysis_frame(list(d.variables)).copy()
    df["x6"] = 3.0
    ds = _write(tmp_path, "const", df)
    for key in ("fa_pca", "fa_efa", "fa_matrix", "fa_retention"):
        e = _refused_before_r(ds, key, {}, "f01.pca.constant_column")
        assert "x6" in e.detail


def test_F01_refuse_matrix_only_scores_and_F08_matrix_only(tmp_path):
    d = _cont(tmp_path)
    R = np.corrcoef(d.analysis_frame(list(d.variables)).to_numpy(float), rowvar=False)
    ds = _write(tmp_path, "mat", pd.DataFrame(R, columns=list(d.variables)))
    base = {"input": "matrix", "matrix_type": "pearson_complete", "n_obs": 200}
    _refused_before_r(ds, "fa_pca", {**base, "scores": "raw"}, "f01.pca.matrix_only_scores")
    _refused_before_r(ds, "fa_efa", {**base, "n_factors": 2, "scores": "regression"}, "f08.scores.matrix_only")


def test_F02_refuse_too_many_factors_ml(tmp_path):
    ds = _cont(tmp_path)
    e = _refused_before_r(ds, "fa_efa", {"n_factors": 4, "method": "ml"}, "f02.efa.too_many_factors")
    assert "p = 6, m = 4" in e.detail


def test_F02_refuse_required_fit_tests_on_invalid_matrix(tmp_path):
    ds = _cont(tmp_path)
    _refused_before_r(ds, "fa_efa", {"n_factors": 2, "method": "pa", "fit_tests": "require"},
                      "f02.efa.fit_tests_invalid_matrix")
    od = _ordinal(tmp_path)
    _refused_before_r(od, "fa_efa", {"n_factors": 1, "matrix": "polychoric", "fit_tests": "require"},
                      "f02.efa.fit_tests_invalid_matrix")


def test_F03_refuse_sparse_cells_and_unobserved_category(tmp_path):
    od = _ordinal(tmp_path, sparse=True, name="sparse")
    for key in ("fa_matrix", "fa_efa"):
        e = _refused_before_r(od, key, {"matrix": "polychoric"}, "f03.polychoric.sparse_cells")
        assert "declared categories observed" in e.detail or "empty cell" in e.detail


def test_F03_refuse_hidden_smoothing_and_unconfirmed_ordinal(tmp_path):
    ds = _cont(tmp_path)
    _refused_before_r(ds, "fa_matrix", {"smooth": "eigen_consented", "smooth_consent": False},
                      "f03.matrix.hidden_smoothing")
    od = _ordinal(tmp_path)
    _refused_before_r(od, "fa_efa", {"matrix": "pearson"}, "f03.matrix.ordinal_unconfirmed")


def test_F05_refuse_normal_null_for_polychoric_and_auto_select(tmp_path):
    od = _ordinal(tmp_path)
    _refused_before_r(od, "fa_retention", {"matrix": "polychoric", "pa_null": "normal"}, "f05.pa.ordinal_normal_null")
    ds = _cont(tmp_path)
    _refused_before_r(ds, "fa_retention", {"auto_select": True}, "f05.retention.auto_select")


def test_F08_refuse_missing_item_scores_and_unaligned_average(tmp_path):
    ds = _cont(tmp_path)
    _refused_before_r(ds, "fa_efa", {"n_factors": 2, "scores": "regression", "score_incomplete": True},
                      "f08.scores.missing_items")
    _refused_before_r(ds, "fa_efa", {"n_factors": 2, "bootstrap": True, "average_unaligned": True},
                      "f08.bootstrap.unaligned")


def test_F09_refuse_auto_delete():
    from statexplore.analysis.factor_compare import FactorSelection
    from statexplore.core.refusals import Refused

    with pytest.raises(Refused) as ei:
        FactorSelection(("a", "b", "c")).auto_delete(threshold=0.3)
    _assert_refusal(ei.value, "f09.auto_delete")


# ------------------------------------------------------------------------------------------- refused inside R

def test_F02_refuse_heywood_and_F08_scores_unidentified(sess, tmp_path):
    rng = np.random.default_rng(6)
    Y = rng.normal(size=(30, 6))
    Y[:, 1] += Y[:, 0]
    Y[:, 3] += Y[:, 2]
    ds = _write(tmp_path, "heywood", pd.DataFrame(np.round(Y, 6), columns=[f"x{j + 1}" for j in range(6)]))
    res = _run(sess, ds, "fa_efa", {"n_factors": 2})
    _refused_in_r(res, "f02.efa.heywood")
    assert "uniqueness 0.005" in res.values["refusal"]["detail"]           # reported, not clipped
    res = _run(sess, ds, "fa_efa", {"n_factors": 2, "scores": "bartlett"})
    _refused_in_r(res, "f08.scores.unidentified")


def test_F02_refuse_nonconvergence(sess, tmp_path):
    ds = _cont(tmp_path)
    res = _run(sess, ds, "fa_efa", {"n_factors": 2, "method": "pa"}, internal={"_paf_max_iter": 2})
    _refused_in_r(res, "f02.efa.nonconvergence")
    assert "limit (2)" in res.values["refusal"]["detail"]
    ok = _run(sess, ds, "fa_efa", {"n_factors": 2, "method": "pa"})             # positive control: default limit
    assert ok.status in (Status.OK, Status.WARNING) and ok.tables


def _npd(tmp_path):
    """Missing-by-design blocks: r12 = r13 ~ .9 but r23 ~ -.9 on disjoint rows -> pairwise R not PD."""
    rng = np.random.default_rng(11)
    rows = []
    for a, b, r in ((0, 1, .9), (0, 2, .9), (1, 2, -.9)):
        z = rng.multivariate_normal([0, 0], [[1, r], [r, 1]], size=40)
        blk = np.full((40, 3), np.nan)
        blk[:, a], blk[:, b] = z[:, 0], z[:, 1]
        rows.append(blk)
    rows.append(rng.normal(size=(5, 3)))      # a few complete rows (the shared input validation checks complete cases)
    return _write(tmp_path, "npd", pd.DataFrame(np.round(np.vstack(rows), 6), columns=["a", "b", "c"]))


def test_F02_refuse_non_pd_pairwise_and_F04_kmo_refused(sess, tmp_path):
    ds = _npd(tmp_path)
    res = _run(sess, ds, "fa_efa", {"n_factors": 1, "matrix": "pearson_pairwise", "method": "minres"})
    _refused_in_r(res, "f02.efa.non_pd")
    m = _run(sess, ds, "fa_matrix", {"matrix": "pearson_pairwise"})
    sup = m.values["supplement"]["factor"]
    assert sup["matrix"]["pd"] is False
    assert {r["id"] for r in sup["refusals"]} == {"f04.kmo.singular"}
    bart = [t for t in m.tables if t.name == "Bartlett's test of sphericity"][0]
    assert dict(zip(bart.columns, bart.rows[0]))["refusal_id"] == "f04.kmo.singular"
    assert any("[f04.kmo.singular]" in x for x in m.messages)
    assert "Pairwise n" in [t.name for t in m.tables]


def test_F04_refuse_bartlett_other_matrix_and_n_unknown(sess, tmp_path):
    od = _ordinal(tmp_path)
    m = _run(sess, od, "fa_matrix", {"matrix": "polychoric"})
    sup = m.values["supplement"]["factor"]
    assert [r["id"] for r in sup["refusals"]] == ["f04.bartlett.invalid_matrix"] and sup["kmo"] is not None
    d = _cont(tmp_path)
    R = np.corrcoef(d.analysis_frame(list(d.variables)).to_numpy(float), rowvar=False)
    mat = _write(tmp_path, "mat_n0", pd.DataFrame(R, columns=list(d.variables)))
    m = _run(sess, mat, "fa_matrix", {"input": "matrix", "matrix_type": "pearson_complete", "n_obs": 0})
    assert [r["id"] for r in m.values["supplement"]["factor"]["refusals"]] == ["f04.bartlett.n_unknown"]
    m = _run(sess, mat, "fa_matrix", {"input": "matrix", "matrix_type": "pearson_complete", "n_obs": 200})
    assert m.values["supplement"]["factor"]["refusals"] == [] and m.values["supplement"]["factor"]["bartlett"]


def _rankdef(tmp_path):
    d = _cont(tmp_path)
    df = d.analysis_frame(list(d.variables)).copy()
    df["x6"] = df["x1"] + df["x2"]
    return _write(tmp_path, "rankdef", df)


def test_F06_refuse_singular_and_F04_singular_and_F01_rank_deficient_flag(sess, tmp_path):
    ds = _rankdef(tmp_path)
    _refused_in_r(_run(sess, ds, "fa_retention", {"pa_B": 20}), "f06.map.singular")
    m = _run(sess, ds, "fa_matrix")
    assert [r["id"] for r in m.values["supplement"]["factor"]["refusals"]] == ["f04.kmo.singular"]
    p = _run(sess, ds, "fa_pca")
    flag = "f01.pca.rank_deficient"
    assert p.status is Status.WARNING and any(f"[{flag}]" in x for x in p.messages)
    assert lookup(flag).reason                                     # declared flag (a warning, never a refusal)
    ev = [t for t in p.tables if t.name == "Eigenvalues and explained variance"][0]
    zero = dict(zip(ev.columns, zip(*ev.rows)))["eigenvalue_zero"]
    assert list(zero) == [False] * 5 + [True]                      # reported as zero, never ridged


def test_F07_refuse_rotation_nonconvergence(sess, tmp_path):
    ds = _cont(tmp_path)
    res = _run(sess, ds, "fa_efa", {"n_factors": 2, "rotation": "oblimin"}, internal={"_rot_maxit": 1})
    _refused_in_r(res, "f07.rot.nonconvergence")
    assert "none of 51 starts converged" in res.values["refusal"]["detail"]


def test_F08_bootstrap_unstable_withholds_intervals(sess, tmp_path):
    rng = np.random.default_rng(15)
    n = 35
    F = rng.normal(size=(n, 2))
    X = np.column_stack([F[:, 0] * .6 + rng.normal(size=n) * .8 for _ in range(3)]
                        + [F[:, 1] * .6 + rng.normal(size=n) * .8 for _ in range(3)])
    ds = _write(tmp_path, "boot_unstable", pd.DataFrame(np.round(X, 6), columns=[f"x{j + 1}" for j in range(6)]))
    res = _run(sess, ds, "fa_efa", {"n_factors": 2, "bootstrap": True, "boot_B": 40})
    sup = res.values["supplement"]["factor"]
    assert [r["id"] for r in sup["refusals"]] == ["f08.bootstrap.unstable"]
    assert sup["bootstrap"]["withheld"] is True
    assert sup["bootstrap"]["invalid"] + sup["bootstrap"]["unmatched"] > 0.05 * 40
    assert "Bootstrap loading intervals (aligned)" not in [t.name for t in res.tables]
    assert any("[f08.bootstrap.unstable]" in m for m in res.messages)


def test_F09_refuse_different_samples_comparison(sess, tmp_path):
    from statexplore.analysis import factor_compare as FC

    ds = _cont(tmp_path)
    a = _run(sess, ds, "fa_efa", {"n_factors": 2})
    ds.add_filter if hasattr(ds, "add_filter") else None
    from statexplore.core.dataset import FilterSpec

    ds.filters.append(FilterSpec("x1", ">", -1.0))
    b = _run(sess, ds, "fa_efa", {"n_factors": 2})
    assert b.n_used < a.n_used
    cmp = FC.compare([FC.solution(a), FC.solution(b)])
    other = cmp["solutions"][1]
    assert other["same_sample"] is False and other["n_difference"] == b.n_used - a.n_used
    _assert_refusal(other["refusal"], "f09.compare.different_samples")


def test_F_every_roster_refusal_id_is_declared_and_tested():
    """Roster ids of workstream D (and the two additional ids) are all declared with reason + alternative."""
    import csv

    roster = Path(__file__).resolve().parents[1] / "docs" / "v1.6.0" / "binding" / "ROUTE_ROSTER.csv"
    ids = {r["refusal_or_flag_id"] for r in csv.DictReader(roster.open(encoding="utf-8"))
           if r["workstream"] == "D" and r["refusal_or_flag_id"]}
    from statexplore.extensions import ws_efa

    assert ids <= set(ws_efa.REFUSALS), ids - set(ws_efa.REFUSALS)
    extra = set(ws_efa.REFUSALS) - ids
    assert extra == {"f03.matrix.ordinal_unconfirmed", "f08.bootstrap.unstable", "f09.compare.different_samples"}
    src = Path(__file__).read_text(encoding="utf-8")
    for rid in ids | extra:
        assert f'"{rid}"' in src, f"{rid} has no test here"
