"""v1.7.1 workstream pre: SEM data preflight (AUD170-001 item coverage, AUD170-002 units of measurement), no R.

The owner's seven cases (v170/test_preflight_171.py of the corrective handoff) with explicit issue ids, variables and
groups, and the cases around them. Which parameters an absent item leaves undetermined is checked against the
likelihood itself (independent oracle engine tools/oracle170/semcore.py: rank of the expected information of the
observed patterns), not against the application's own table.
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import preflight as PF
from statexplore.core.importers import import_file
from statexplore.core.variables import Measure
from statexplore.gui.sem.preflight_panel import preflight_html

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
ITEMS = ["a1", "a2", "a3", "b1", "b2", "b3"]
FIML = dict(missing="fiml", group="group")
STRICT = ("loadings", "intercepts", "residuals")
CLEAN = "No zero-variance"


def frame(name="continuous.csv") -> pd.DataFrame:
    return pd.read_csv(INPUTS / name)


def absent(df, item="a1", group="B", keep=0):
    ix = df.index[df.group == group]
    df.loc[ix[keep:], item] = np.nan
    return df


def overlap(df):
    for i, item in enumerate(ITEMS):
        df.loc[df.index % 6 == i, item] = np.nan
    return df


def disjoint(df, a="a1", b="b1", group="B"):
    ix = np.array(df.index[df.group == group])
    df.loc[ix[::2], a] = np.nan
    df.loc[ix[1::2], b] = np.nan
    return df


def run(tmp_path, df, syntax=CFA, **options):
    path = tmp_path / "input.csv"
    df.to_csv(path, index=False)
    ds = import_file(path)
    model = parse(syntax, SemOptions(**{**FIML, **options}))
    before = ds.raw.copy(deep=True)
    with warnings.catch_warnings():
        warnings.simplefilter("error")                 # no overflow / invalid-value warning in a diagnostic
        page = preflight_html(ds, model)
        pre = E.prepare(ds, model)[2]
    pd.testing.assert_frame_equal(before, ds.raw)      # the source values are never changed
    return pre, page


def issue(pre, rid):
    hits = [i for i in pre.issues if i.rid == rid]
    assert len(hits) == 1, (rid, [(i.rid, i.detail) for i in pre.issues])
    return hits[0]


def rids(pre):
    return [i.rid for i in pre.issues]


# ---- the owner's seven cases -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("case", ["baseline", "ordinary_scale"])
def test_PRE_owner_controls_are_clean(case, tmp_path):
    df = frame()
    if case == "ordinary_scale":
        df["a1"] *= 10
    pre, page = run(tmp_path, df)
    assert pre.analysis_n == 1200 and pre.issues == [] and CLEAN in page and pre.identification is None
    assert all(c["observed"] == c["rows"] == 600 for c in pre.item_coverage) and len(pre.item_coverage) == 12


def test_PRE_owner_overlap_without_one_complete_row_is_clean(tmp_path):
    pre, page = run(tmp_path, overlap(frame()))
    assert pre.analysis_n == 1200 and not pre.blocked and pre.issues == [] and pre.identification is None
    assert [g["complete"] for g in pre.per_group] == [0, 0]                    # a complete-row count of zero ...
    assert {c["observed"] for c in pre.item_coverage} == {500}                 # ... with every item 5/6 observed
    assert [p["least_pair_rows"] for p in pre.pair_coverage] == [400, 400]
    assert CLEAN in page and "covariance matrix was not checked for A: too few complete rows (0)" in page


def test_PRE_owner_one_observed_value_is_blocked(tmp_path):
    df = frame()
    df.loc[df.index > 600, "a1"] = np.nan
    pre, page = run(tmp_path, df)
    i = issue(pre, "sem.data.zero_variance")
    assert i.severity == "block" and (i.facts["variable"], i.facts["group"]) == ("a1", "B") and CLEAN not in page


def test_PRE_owner_item_absent_in_a_group_is_refused_by_name(tmp_path):
    pre, page = run(tmp_path, absent(frame()))
    i = issue(pre, "sem.data.item_not_observed")
    assert i.severity == "block" and pre.blocked
    assert (i.facts["variable"], i.facts["group"], i.facts["observed"], i.facts["rows"]) == ("a1", "B", 0, 600)
    # a1 is the marker: without it the factor has no scale in B, so its loadings and (co)variance are lost as well
    assert set(i.facts["parameters"]) == {"a1 ~~ a1 (B)", "a1 ~ 1 (B)", "A =~ a2 (B)", "A =~ a3 (B)", "A ~~ A (B)",
                                          "A ~~ B (B)"}
    assert "a1 in group B (0 of 600 values observed)" in i.detail and i.detail in page and CLEAN not in page
    cov = {(c["group"], c["variable"]): c["observed"] for c in pre.item_coverage}
    assert cov == {(g, v): 0 if (g, v) == ("B", "a1") else 600 for g in "AB" for v in ITEMS}


@pytest.mark.parametrize("factor", [1e200, 1e-200])
def test_PRE_owner_extreme_units_are_refused_as_units(factor, tmp_path):
    df = frame()
    df["a1"] *= factor
    pre, page = run(tmp_path, df)
    i = issue(pre, "sem.data.scale_unsupported")
    assert i.severity == "block" and i.facts["variable"] == "a1" and i.detail.startswith("a1 ")
    assert rids(pre) == ["sem.data.scale_unsupported"] and "sem.data.scale_unsupported" in page
    assert {c["status"] for c in pre.covariance} == {"positive definite"}


# ---- coverage and identification ------------------------------------------------------------------------------------

@pytest.mark.parametrize("item,equal,partial,scaling,lost", [
    ("a1", (), (), "marker", {"a1 ~~ a1", "a1 ~ 1", "A =~ a2", "A =~ a3", "A ~~ A", "A ~~ B"}),
    ("a2", (), (), "marker", {"a2 ~~ a2", "a2 ~ 1", "A =~ a2"}),
    ("a1", ("loadings",), (), "marker", {"a1 ~~ a1", "a1 ~ 1"}),
    ("a1", ("loadings", "intercepts"), (), "marker", {"a1 ~~ a1"}),
    ("a1", STRICT, ("a1 ~~ a1",), "marker", {"a1 ~~ a1"}),
    ("a1", STRICT, ("a1 ~ 1",), "marker", {"a1 ~ 1"}),
    ("a2", STRICT, ("A =~ a2",), "marker", {"A =~ a2"}),
    ("a1", STRICT, (), "marker", set()),
    ("a1", STRICT, (), "unit_variance", set()),
    ("a1", (), (), "unit_variance", {"a1 ~~ a1", "a1 ~ 1", "A =~ a1"}),
])
def test_PRE_absent_item_follows_identification(item, equal, partial, scaling, lost, tmp_path):
    pre, page = run(tmp_path, absent(frame(), item), group_equal=equal, group_partial=partial, scaling=scaling)
    if lost:
        i = issue(pre, "sem.data.item_not_observed")
        assert i.severity == "block" and set(i.facts["parameters"]) == {f"{x} (B)" for x in lost}
    else:
        i = issue(pre, "sem.data.item_not_observed_constrained")
        assert i.severity == "warn" and not pre.blocked and i.facts["parameters"] == []
        assert pre.identification["npar"] == 24 and pre.identification["moments"] == 27 + 20
        assert "sem.data.item_not_observed_constrained" in page
    assert (i.facts["variable"], i.facts["group"]) == (item, "B") and CLEAN not in page


def _oracle_rank(equal_residuals: bool, equal: bool, df: pd.DataFrame) -> tuple[int, int]:
    """(rank, parameters) of the expected information of the observed patterns, by the independent oracle engine."""
    sys.path.insert(0, str(ROOT / "tools" / "oracle170"))
    try:
        import semcore as sc
    finally:
        sys.path.pop(0)
    fac = {"A": ITEMS[:3], "B": ITEMS[3:]}
    groups = [sc.cfa_group(ITEMS, fac, gtag=".A", shared=None)]
    keep = [f"l_{f}_{i}" for f in fac for i in fac[f]] + [f"nu_{i}" for i in ITEMS] if equal else []
    keep += [f"th_{i}" for i in ITEMS] if equal_residuals else []
    groups.append(sc.cfa_group(ITEMS, fac, gtag=".B", shared={k: k + ".A" for k in keep}, fix_mean=not equal))
    m = sc.Model(groups)
    X = [df.loc[df.group == g, ITEMS].to_numpy(float) for g in "AB"]
    info = sc.expected_info(m, m.start + np.linspace(0.01, 0.09, m.K), sc.blocks_fiml(X))
    d = np.sqrt(np.where(np.diag(info) > 0, np.diag(info), 1.0))
    ev = np.linalg.eigvalsh(info / np.outer(d, d))
    return int((ev > 1e-10).sum()), m.K


@pytest.mark.parametrize("equal,residuals,refused", [(False, False, 6), (True, False, 1), (True, True, 0)])
def test_PRE_identification_agrees_with_the_information_rank_of_the_oracle(equal, residuals, refused, tmp_path):
    df = absent(frame())
    rank, k = _oracle_rank(residuals, equal, df)
    opt = STRICT if residuals else STRICT[:2] if equal else ()
    pre, _ = run(tmp_path, df, group_equal=opt)
    blocked = [i for i in pre.issues if i.severity == "block"]
    assert bool(blocked) == (rank < k) and pre.identification["npar"] == k
    assert sum(len(i.facts["parameters"]) for i in blocked) == refused


def test_PRE_absent_item_with_labels_and_fixed_values(tmp_path):
    fixed = "A =~ 1*a1 + a2 + a3\nB =~ b1 + b2 + b3\na1 ~~ c(NA, 0.4)*a1\na1 ~ c(NA, 0)*1\n"
    pre, _ = run(tmp_path, absent(frame()), fixed)            # a1 itself is fixed, but the factor scale in B is lost
    assert set(issue(pre, "sem.data.item_not_observed").facts["parameters"]) == {
        "A =~ a2 (B)", "A =~ a3 (B)", "A ~~ A (B)", "A ~~ B (B)"}
    tied = "A =~ a1 + c(l2, l2)*a2 + a3\nB =~ b1 + b2 + b3\na1 ~~ c(t, t)*a1\na1 ~ c(n, n)*1\n"
    pre, _ = run(tmp_path, absent(frame()), tied)             # one equal loading gives the factor its scale back
    assert issue(pre, "sem.data.item_not_observed_constrained").facts["variable"] == "a1" and not pre.blocked


def test_PRE_item_absent_in_every_group_is_never_rescued_by_equality(tmp_path):
    df = frame()
    gone = absent(absent(df.copy(), group="A"), group="B")
    df = pd.concat([gone, df[df.group == "B"].assign(group="C")])
    pre, _ = run(tmp_path, df, group_equal=STRICT, group_levels=("A", "B"))          # a1 observed in C only
    hits = [i for i in pre.issues if i.rid == "sem.data.item_not_observed"]
    assert {i.facts["group"] for i in hits if i.facts["variable"] == "a1"} == {"A", "B"} and all(i.severity == "block" for i in hits)


def test_PRE_absent_item_without_groups(tmp_path):
    from statexplore.core.derive import FilterSpec

    path = tmp_path / "f.csv"
    absent(frame(), "a2").to_csv(path, index=False)
    ds = import_file(path)
    ds.add_filter(FilterSpec("group", "in", ["B"]))
    i = issue(E.prepare(ds, parse(CFA).with_options(missing="fiml"))[2], "sem.data.item_not_observed")
    assert i.severity == "block" and (i.facts["variable"], i.facts["group"], i.facts["rows"]) == ("a2", "", 600)
    assert set(i.facts["parameters"]) == {"a2 ~~ a2", "a2 ~ 1", "A =~ a2"}


@pytest.mark.parametrize("keep,low", [(2, True), (5, True), (59, True), (60, False), (300, False)])
def test_PRE_few_and_many_observed_values(keep, low, tmp_path):
    pre, page = run(tmp_path, absent(frame(), keep=keep))
    assert not pre.blocked
    if low:
        i = issue(pre, "sem.data.low_item_coverage")
        assert (i.severity, i.facts["variable"], i.facts["group"], i.facts["observed"]) == ("warn", "a1", "B", keep)
        assert CLEAN not in page
    else:
        assert pre.issues == [] and f"<td>{keep}</td>" in page


def test_PRE_pair_never_observed_together(tmp_path):
    pre, page = run(tmp_path, disjoint(frame()))
    i = issue(pre, "sem.data.pair_not_observed_identified")
    assert i.severity == "warn" and i.facts["group"] == "B" and i.facts["pairs"] == [["a1", "b1"]]
    assert pre.identification["df"] == 15 and not pre.blocked and CLEAN not in page
    pre, _ = run(tmp_path, disjoint(frame()), CFA + "a1 ~~ b1\n")             # a parameter that IS that covariance
    i = issue(pre, "sem.data.pair_not_observed")
    assert i.severity == "block" and i.facts["parameters"] == ["a1 ~~ b1 (B)"] and i.facts["pairs"] == [["a1", "b1"]]
    pre, _ = run(tmp_path, disjoint(frame()), CFA + "a1 ~~ b2\n")
    assert not pre.blocked


def test_PRE_routes_that_need_the_saturated_model_are_refused(tmp_path):
    pre, _ = run(tmp_path, disjoint(frame()), estimator="MLR")
    assert "MLR" in issue(pre, "sem.data.no_saturated_model").detail and pre.blocked
    pre, _ = run(tmp_path, overlap(frame()), estimator="MLR")
    assert pre.issues == []


def test_PRE_listwise_names_the_absent_item_first(tmp_path):
    pre, page = run(tmp_path, absent(frame()), missing="listwise")
    first = pre.blockers()[0]
    assert first.rid == "sem.data.item_not_observed"
    assert (first.facts["variable"], first.facts["group"], first.facts["rows"]) == ("a1", "B", 600)
    assert "sem.data.empty_group" in rids(pre) and first.detail in page


def test_PRE_predictor_absent_in_a_group_under_fiml(tmp_path):
    pre, _ = run(tmp_path, absent(frame(), "b1"), "a2 ~ a1 + b1\n")
    first = pre.blockers()[0]
    assert first.rid == "sem.data.item_not_observed" and "missing predictor" in first.detail
    assert (first.facts["variable"], first.facts["group"]) == ("b1", "B") and pre.per_group[1]["analysis_n"] == 0


def test_PRE_large_model_is_judged_quickly(tmp_path):
    import time

    rng, k = np.random.default_rng(5), 36
    f = rng.normal(size=(800, 6))
    df = pd.DataFrame({f"q{i}": f[:, i // 6] * 0.8 + rng.normal(size=800) * 0.6 for i in range(k)})
    df["group"] = ["A", "B"] * 400
    df.loc[df.group == "B", ["q3", "q9", "q15", "q21"]] = np.nan
    text = "".join(f"F{j} =~ " + " + ".join(f"q{i}" for i in range(6 * j, 6 * j + 6)) + "\n" for j in range(6))
    t = time.perf_counter()
    pre, _ = run(tmp_path, df, text, group_equal=STRICT[:2])
    assert time.perf_counter() - t < 30
    assert {(i.facts["variable"], tuple(i.facts["parameters"])) for i in pre.blockers()} == {
        (v, (f"{v} ~~ {v} (B)",)) for v in ("q3", "q9", "q15", "q21")}


def test_PRE_ordered_item_absent_in_a_group(tmp_path):
    df = absent(frame("ordinal.csv"), "a2")
    path = tmp_path / "o.csv"
    df.to_csv(path, index=False)
    ds = import_file(path)
    for n in ITEMS:
        ds.set_variable_field(n, "measure", Measure.ORDINAL)
    model = parse(CFA, SemOptions(estimator="WLSMV", group="group", ordered=tuple(ITEMS)))
    first = E.prepare(ds, model)[2].blockers()[0]
    assert first.rid == "sem.data.item_not_observed" and (first.facts["variable"], first.facts["group"]) == ("a2", "B")


def test_PRE_filter_decides_the_coverage(tmp_path):
    """a1 of group B is observed only on rows that a filter removes."""
    from statexplore.core.derive import FilterSpec

    df = frame()
    df["wave"] = np.where(df.index % 2 == 0, 1.0, 2.5)
    df.loc[(df.group == "B") & (df.wave == 1.0), "a1"] = np.nan
    path = tmp_path / "f.csv"
    df.to_csv(path, index=False)
    ds = import_file(path)
    model = parse(CFA).with_options(**FIML)
    pre = E.prepare(ds, model)[2]
    assert not pre.blocked and {(c["group"], c["observed"]) for c in pre.item_coverage if c["variable"] == "a1"} == {
        ("A", 600), ("B", 300)}
    ds.add_filter(FilterSpec("wave", "==", 1.0))
    pre = E.prepare(ds, model)[2]
    i = issue(pre, "sem.data.item_not_observed")
    assert (i.facts["variable"], i.facts["group"], i.facts["rows"]) == ("a1", "B", 300)


def test_PRE_values_reserved_as_holdout_are_not_coverage(tmp_path):
    from statexplore.core.dataset import HoldoutSpec

    df, path = frame(), tmp_path / "h.csv"
    df.to_csv(path, index=False)
    ds = import_file(path)
    ds.set_holdout(HoldoutSpec(0.25, 3))
    train = ds.row_mask("train").to_numpy()
    df.loc[train & (df.group == "B").to_numpy(), "a1"] = np.nan          # group B: a1 only on holdout rows
    df.to_csv(path, index=False)
    ds = import_file(path)
    ds.set_holdout(HoldoutSpec(0.25, 3))
    i = issue(E.prepare(ds, parse(CFA).with_options(**FIML))[2], "sem.data.item_not_observed")
    assert (i.facts["variable"], i.facts["group"], i.facts["observed"]) == ("a1", "B", 0) and i.facts["rows"] < 600


# ---- duplicates and singularity ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("missing", ["fiml", "listwise"])
def test_PRE_duplicate_column_confined_to_one_group(missing, tmp_path):
    df = frame()
    df.loc[df.group == "B", "a2"] = df.loc[df.group == "B", "a1"]
    pre, page = run(tmp_path, df, missing=missing)
    i = issue(pre, "sem.data.duplicate_columns")
    assert i.severity == "block" and i.facts == {"variables": ["a1", "a2"], "group": "B"} and CLEAN not in page


def test_PRE_duplicate_columns_missing_on_different_rows(tmp_path):
    df = frame()
    df["a2"] = df["a1"]
    df.loc[df.index % 5 == 0, "a2"] = np.nan
    df.loc[df.index % 7 == 0, "a1"] = np.nan
    pre, _ = run(tmp_path, df)
    hits = [i for i in pre.issues if i.rid == "sem.data.duplicate_columns"]
    assert [i.facts["group"] for i in hits] == ["A", "B"] and all(i.severity == "block" for i in hits)


@pytest.mark.parametrize("unit", [1.0, 1e3, 1e-2, 1e200, 1e-200])
def test_PRE_genuine_singularity_is_found_in_any_units(unit, tmp_path):
    df = frame()
    df["a3"] = (df["a1"] + df["a2"]) * unit
    pre, _ = run(tmp_path, df, missing="listwise")
    hits = [i for i in pre.issues if i.rid == "sem.data.not_positive_definite"]
    assert [i.facts["group"] for i in hits] == ["A", "B"] and all(i.severity == "block" for i in hits)
    assert all(set(i.facts["variables"]) == {"a1", "a2", "a3"} for i in hits)
    assert ("sem.data.scale_unsupported" in rids(pre)) == (unit in (1e200, 1e-200))


def test_PRE_rescaled_copy_and_constant_are_found(tmp_path):
    df = frame()
    df["a2"] = df["a1"] * 1e-150
    pre, _ = run(tmp_path, df, missing="listwise")
    assert {tuple(i.facts["variables"]) for i in pre.issues if i.rid == "sem.data.not_positive_definite"} == {
        ("a1", "a2")}
    df = overlap(frame())                                         # not one complete row: judged on the common rows
    df["a2"] = (frame()["a1"] * 3).where(df["a2"].notna())
    pre, _ = run(tmp_path, df)
    assert [i.facts["variables"] for i in pre.issues if i.rid == "sem.data.not_positive_definite"] == [["a1", "a2"]] * 2
    df = frame()
    df.loc[df.group == "B", "a1"] = 1e300
    pre, _ = run(tmp_path, df)
    i = issue(pre, "sem.data.zero_variance")
    assert (i.facts["variable"], i.facts["group"]) == ("a1", "B") and "sem.data.scale_unsupported" not in rids(pre)


# ---- units -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("factor", [2e7, 5e-5, 1e30, 1e-30, 1e100, 1e-100, 1e300, 1e-300])
@pytest.mark.parametrize("missing", ["fiml", "listwise"])
def test_PRE_units_outside_the_qualified_range_name_the_column(factor, missing, tmp_path):
    df = frame()
    df["b2"] *= factor
    pre, _ = run(tmp_path, df, missing=missing)
    assert rids(pre) == ["sem.data.scale_unsupported"] and pre.issues[0].facts["variable"] == "b2"


@pytest.mark.parametrize("change", [{"a1": 700}, {"a1": 2e-4}, {"a1": 9e6}, {"a1": 100, "a2": 0.01},
                                    {"b1": 8000, "a2": 1e-3}])
def test_PRE_units_inside_the_qualified_range_raise_nothing(change, tmp_path):
    df = frame()
    for k, v in change.items():
        df[k] *= v
    pre, page = run(tmp_path, df)
    assert pre.issues == [] and CLEAN in page


def test_PRE_mean_far_from_zero(tmp_path):
    df = frame()
    df["a2"] += 9e5
    assert run(tmp_path, df)[0].issues == []
    df["a2"] += 1e8
    i = issue(run(tmp_path, df)[0], "sem.data.scale_unsupported")
    assert i.severity == "block" and i.facts["variable"] == "a2" and "subtract a constant" in i.detail
    df = frame()                                      # an observed predictor: intercept and slope become collinear
    df["a1"] += 1.9e3
    text = "a3 ~ a1\nb3 ~ a3\n"
    assert run(tmp_path, df, text, group=None)[0].issues == []
    df["a1"] += 9e4
    i = issue(run(tmp_path, df, text, group=None)[0], "sem.data.scale_unsupported")
    assert i.facts["variable"] == "a1" and "2,000 for a predictor" in i.detail


def test_PRE_mixed_extremes_near_limit_values_and_all_columns(tmp_path):
    df = frame()
    top = np.finfo(float).max / np.abs(df["a1"]).max() * 0.99
    df["a1"] *= top
    df["a2"] *= 1e-300
    pre, _ = run(tmp_path, df)
    assert rids(pre) == ["sem.data.scale_unsupported"] * 2 and {i.facts["variable"] for i in pre.issues} == {"a1", "a2"}
    df = frame()
    df[ITEMS] *= 1e30
    pre, _ = run(tmp_path, df)
    assert [i.facts["variable"] for i in pre.issues] == ITEMS and set(rids(pre)) == {"sem.data.scale_unsupported"}


def test_PRE_pair_observed_together_in_one_row(tmp_path):
    """Review F5: a covariance that rests on one row is named, above all when it is a parameter."""
    df = disjoint(frame())
    df.loc[df.index[df.group == "B"][0], ["a1", "b1"]] = [0.3, -0.2]
    pre, page = run(tmp_path, df, CFA + "a1 ~~ b1\n")
    i = issue(pre, "sem.data.low_pair_coverage")
    assert i.severity == "warn" and i.facts["group"] == "B" and i.facts["pairs"] == [["a1", "b1", 1]]
    assert rids(pre) == [i.rid] and "a1 and b1 (1 of 600 rows) in group B" in page and CLEAN not in page


def test_PRE_linear_combination_without_a_complete_row(tmp_path):
    """Review F6: a3 = a1 + a2, every row lacks one of a1, a2, b1."""
    df = frame()
    df["a3"] = df["a1"] + df["a2"]
    for i, item in enumerate(["a1", "a2", "b1"]):
        df.loc[df.index % 3 == i, item] = np.nan
    pre, page = run(tmp_path, df)
    hits = [i for i in pre.issues if i.rid == "sem.data.possible_linear_dependence"]
    assert [i.facts["group"] for i in hits] == ["A", "B"] and all(i.severity == "warn" for i in hits)
    assert all(set(i.facts["variables"]) == {"a1", "a2", "a3"} for i in hits) and CLEAN not in page


def test_PRE_two_highly_correlated_items_are_no_linear_combination(tmp_path):
    """Round 2 (R2-5): r = .97 between two items gives a small eigenvalue too."""
    df = frame()
    z = lambda s: (s - s.mean()) / s.std()  # noqa: E731
    noise = np.random.default_rng(1719).normal(size=len(df))
    df["a2"] = 0.97 * z(df["a1"]) + np.sqrt(1 - 0.97 ** 2) * noise
    for i, item in enumerate(["a3", "b2", "b1"]):
        df.loc[df.index % 3 == i, item] = np.nan
    pre, _page = run(tmp_path, df)
    assert "sem.data.possible_linear_dependence" not in rids(pre)


def test_PRE_group_with_fewer_rows_than_items(tmp_path):
    """Review F7."""
    df = frame()
    df = pd.concat([df[df.group == "A"], df[df.group == "B"].head(3)])
    pre, page = run(tmp_path, df)
    i = issue(pre, "sem.data.few_rows_for_items")
    assert (i.severity, i.facts["group"], i.facts["rows"], i.facts["variables"]) == ("warn", "B", 3, 6)
    assert CLEAN not in page


def test_PRE_new_ids_are_declared_and_old_contracts_read(tmp_path):
    from statexplore.analysis.sem import refusals as R

    new = {"sem.data.item_not_observed", "sem.data.item_not_observed_constrained", "sem.data.pair_not_observed",
           "sem.data.pair_not_observed_identified", "sem.data.low_item_coverage", "sem.data.no_saturated_model",
           "sem.data.scale_unsupported", "sem.data.low_pair_coverage", "sem.data.few_rows_for_items",
           "sem.data.possible_linear_dependence"}
    assert new <= set(R.definitions())
    assert PF.coverage_lines({"per_group": []}) == []                  # a v1.7.0 result has no coverage record
