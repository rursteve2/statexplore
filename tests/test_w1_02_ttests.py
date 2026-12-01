"""W1.02 PROVISIONAL slice 1 (SX-REV4-W0W1-02 track 2): C01-C04 t-tests -- native fit / sample verification on adverse
inputs, explicit contrast orientation, descriptives, typed diagnostics and non-estimable / invalid execution status.

Evidence label: PROVISIONAL_W0_DEPENDENCY. Depends on W1.01 (registry / typed record), whose independent audit is pending.
Oracles: SciPy / numpy on the frame built here (independent of R and of the application). Expected values are written
from the Milestone A C01-C04 contracts, never copied from application output. Tolerance: rel 1e-9 for t / p / CI / df /
means (double-precision formula agreement between R and SciPy; slice-1 calibration), exact for counts and labels.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.core.importers import import_file
from statexplore.core.schema import Status
from statexplore.core.typed_result import typed_record

REL = 1e-9


def load(tmp_path, df, name="d.csv"):
    p = tmp_path / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("y", "pre", "post"):   # few distinct values import as nominal: the user's explicit project-level choice
        if v in df and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def fit(r_session, ds, key, opts=None, **vars_):
    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: [v] for k, v in vars_.items()}, opts or {})
    return res


def check_two_sample(rec, a, b, equal, alternative="two-sided", conf=0.95):
    ref = st.ttest_ind(a, b, equal_var=equal, alternative=alternative)
    h = rec["hypotheses"][0]
    assert h["estimate"] == pytest.approx(a.mean() - b.mean(), rel=REL)
    assert h["statistic"]["value"] == pytest.approx(ref.statistic, rel=REL)
    assert h["distribution"]["df"] == pytest.approx(ref.df, rel=REL)
    assert h["p_raw"] == pytest.approx(ref.pvalue, rel=REL)
    ci = ref.confidence_interval(conf)
    for side, want in (("low", ci.low), ("high", ci.high)):
        if np.isfinite(want):
            assert h["ci"][side] == pytest.approx(want, rel=REL), side
        else:
            assert h["ci"][side] is None and h["ci"]["unbounded"] == side


# ---------------------------------------------------------------------------------------------------- C02 / C03

def test_welch_unequal_n_and_variance_and_explicit_orientation(r_session, tmp_path):
    rng = np.random.default_rng(11)
    a, b = rng.normal(3.0, 0.5, 7), rng.normal(2.2, 4.0, 19)        # small group with small SD vs large noisy group
    df = pd.DataFrame({"y": np.r_[a, b], "g": ["ctl"] * 7 + ["trt"] * 19})
    rec = typed_record(fit(r_session, load(tmp_path, df), "t_welch", dependent="y", group="g"))
    check_two_sample(rec, a, b, equal=False)
    assert rec["contrast"] == {"type": "two independent groups", "variable": "y", "group": "g", "first": "ctl",
                               "second": "trt", "difference": "first level minus second level"}
    groups = rec["descriptives"]["groups"]
    assert [g["level"] for g in groups] == ["ctl", "trt"] and [g["n"] for g in groups] == [7, 19]
    assert groups[1]["sd"] == pytest.approx(b.std(ddof=1), rel=REL)
    d = next(e for e in rec["effects"] if e["measure"] == "Cohen's d")
    assert d["estimate"] == pytest.approx((a.mean() - b.mean()) / np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2), rel=REL)
    assert d["ci"]["status"] == "proposed"                            # C03: unpooled interval method not established


def test_level_order_decides_the_sign_not_row_order(r_session, tmp_path):
    rng = np.random.default_rng(12)
    a, b = rng.normal(5, 1, 12), rng.normal(6, 1, 12)
    # rows of group "b" come FIRST in the file; the factor level order is alphabetical: a before b
    df = pd.DataFrame({"y": np.r_[b, a], "g": ["b"] * 12 + ["a"] * 12})
    for key, equal in (("t_independent", True), ("t_welch", False)):
        rec = typed_record(fit(r_session, load(tmp_path, df), key, dependent="y", group="g"))
        assert (rec["contrast"]["first"], rec["contrast"]["second"]) == ("a", "b")
        check_two_sample(rec, a, b, equal)                           # a - b: negative here
        assert rec["hypotheses"][0]["estimate"] < 0


@pytest.mark.parametrize("alternative, scipy_alt", [("less", "less"), ("greater", "greater")])
def test_student_one_sided_with_missing_rows(r_session, tmp_path, alternative, scipy_alt):
    rng = np.random.default_rng(13)
    df = pd.DataFrame({"y": rng.normal(0, 1, 30), "g": ["p", "q"] * 15})
    df.loc[[0, 5], "y"] = np.nan
    df.loc[[8, 9], "g"] = np.nan
    df.loc[[0], "g"] = np.nan                                         # overlapping missing row: counted once
    keep = df.dropna()
    a, b = keep.y[keep.g == "p"].to_numpy(), keep.y[keep.g == "q"].to_numpy()
    rec = typed_record(fit(r_session, load(tmp_path, df), "t_independent", {"alternative": alternative, "conf": 0.9},
                           dependent="y", group="g"))
    check_two_sample(rec, a, b, equal=True, alternative=scipy_alt, conf=0.9)
    assert rec["sample"]["n_used"] == len(keep) == 26 and rec["sample"]["n_excluded"] == 4
    assert rec["estimand"]["alternative"] == alternative and rec["estimand"]["confidence_level"] == 0.9
    sp = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    d = next(e for e in rec["effects"] if e["measure"] == "Cohen's d")
    assert d["estimate"] == pytest.approx((a.mean() - b.mean()) / sp, rel=REL)
    assert d["ci"]["sides"] == "two.sided"                           # effect CI two-sided, labelled separately


def test_welch_with_one_constant_group_is_estimable(r_session, tmp_path):
    a = np.array([4.0, 4.0, 4.0, 4.0, 4.0])
    b = np.array([1.0, 2.5, 3.0, 2.0, 4.5, 3.5])
    df = pd.DataFrame({"y": np.r_[a, b], "g": ["a"] * 5 + ["b"] * 6})
    rec = typed_record(fit(r_session, load(tmp_path, df), "t_welch", dependent="y", group="g"))
    assert rec["status"] in ("ok", "warning")
    check_two_sample(rec, a, b, equal=False)                         # df = n_b - 1 exactly when s_a = 0
    assert rec["hypotheses"][0]["distribution"]["df"] == pytest.approx(len(b) - 1, rel=REL)


@pytest.mark.parametrize("key", ["t_independent", "t_welch"])
def test_both_groups_constant_is_nonestimable_without_numbers(r_session, tmp_path, key):
    df = pd.DataFrame({"y": [2.5] * 4 + [3.75] * 4, "g": ["a"] * 4 + ["b"] * 4})
    res = fit(r_session, load(tmp_path, df), key, dependent="y", group="g")
    rec = typed_record(res)
    assert res.status is Status.FAILED
    assert rec["status"] == "nonestimable" and "zero variance" in rec["unavailable_reason"]
    assert rec["hypotheses"] == [] and rec["effects"] == [] and rec["test_id"] is None


def test_three_groups_is_invalid_input(r_session, tmp_path):
    df = pd.DataFrame({"y": [1.0, 2.0, 3.0, 4.0, 5.0, 6.5], "g": list("aabbcc")})
    rec = typed_record(fit(r_session, load(tmp_path, df), "t_welch", dependent="y", group="g"))
    assert rec["status"] == "invalid" and "exactly 2" in rec["unavailable_reason"]
    assert rec["hypotheses"] == []


# ---------------------------------------------------------------------------------------------------- C01

def test_one_sample_boundary_n3_and_n2(r_session, tmp_path):
    x = np.array([1.5, 2.25, 4.0])
    df = pd.DataFrame({"y": np.r_[x, np.nan]})
    rec = typed_record(fit(r_session, load(tmp_path, df), "t_one_sample", {"mu": 1.0}, dependent="y"))
    ref = st.ttest_1samp(x, 1.0)
    h = rec["hypotheses"][0]
    assert h["statistic"]["value"] == pytest.approx(ref.statistic, rel=REL) and h["distribution"]["df"] == 2
    assert h["p_raw"] == pytest.approx(ref.pvalue, rel=REL)
    assert h["estimate"] == pytest.approx(x.mean(), rel=REL)          # raw mean; the null value is separate
    assert rec["estimand"]["null"] == 1.0 and rec["contrast"]["test_value"] == 1.0
    assert rec["descriptives"] == {"n": 3, "mean": pytest.approx(x.mean(), rel=REL), "sd": pytest.approx(x.std(ddof=1), rel=REL)}
    assert rec["sample"]["n_excluded"] == 1
    d = next(e for e in rec["effects"] if e["measure"] == "Cohen's d")
    assert d["estimate"] == pytest.approx((x.mean() - 1.0) / x.std(ddof=1), rel=REL)
    two = typed_record(fit(r_session, load(tmp_path, pd.DataFrame({"y": [1.5, 2.75, np.nan]}), "e.csv"), "t_one_sample",
                           dependent="y"))
    assert two["status"] == "invalid" and "Fewer than 3" in two["unavailable_reason"]
    assert two["hypotheses"] == [] and two["effects"] == []


def test_one_sample_constant_is_refused_before_fitting(r_session, tmp_path):
    from statexplore.analysis.framework import AnalysisInputError

    with pytest.raises(AnalysisInputError, match="same value in every row"):   # no p value is ever produced
        fit(r_session, load(tmp_path, pd.DataFrame({"y": [7.25] * 6})), "t_one_sample", {"mu": 7.25}, dependent="y")


# ---------------------------------------------------------------------------------------------------- one-column data
# W1-DEF-01 = W0-D12: superseded by tests/test_alpha3_d12_d14.py (row-number column instead of empty lines; worker
# input, standard readers, byte identity of unaffected files, pruned and one-column bundles in fresh R).


# ---------------------------------------------------------------------------------------------------- C04

def test_paired_missing_in_either_column_and_orientation(r_session, tmp_path):
    rng = np.random.default_rng(14)
    pre = rng.normal(20, 4, 16)
    post = pre + rng.normal(-1.5, 2, 16)
    df = pd.DataFrame({"pre": pre, "post": post})
    df.loc[2, "pre"] = np.nan
    df.loc[[5, 2], "post"] = np.nan                                 # row 2 missing in both: one pair lost, not two
    keep = df.dropna()
    for first, second in (("post", "pre"), ("pre", "post")):
        rec = typed_record(fit(r_session, load(tmp_path, df), "t_paired", first=first, second=second))
        d = (keep[first] - keep[second]).to_numpy()
        ref = st.ttest_rel(keep[first], keep[second])
        h = rec["hypotheses"][0]
        assert rec["sample"]["n_used"] == len(d) == 14 and rec["sample"]["n_excluded"] == 2
        assert rec["contrast"]["first"] == first and rec["contrast"]["second"] == second
        assert h["estimate"] == pytest.approx(d.mean(), rel=REL)
        assert h["statistic"]["value"] == pytest.approx(ref.statistic, rel=REL)
        assert h["p_raw"] == pytest.approx(ref.pvalue, rel=REL)
        assert rec["descriptives"]["sd_difference"] == pytest.approx(d.std(ddof=1), rel=REL)
        assert rec["effects"][0]["estimate"] == pytest.approx(d.mean() / d.std(ddof=1), rel=REL)


def test_paired_constant_difference_is_nonestimable(r_session, tmp_path):
    pre = np.array([3.0, 5.0, 8.0, 1.0, 4.0])
    df = pd.DataFrame({"pre": pre, "post": pre + 2.0})                # every difference = 2: SD 0
    rec = typed_record(fit(r_session, load(tmp_path, df), "t_paired", first="post", second="pre"))
    assert rec["status"] == "nonestimable" and rec["effects"] == []


# ---------------------------------------------------------------------------------------------------- diagnostics

def test_diagnostics_are_typed_as_screening_not_proof(r_session, tmp_path):
    rng = np.random.default_rng(15)
    a, b = rng.normal(0, 1, 20), rng.normal(0, 3, 25)
    df = pd.DataFrame({"y": np.r_[a, b], "g": ["a"] * 20 + ["b"] * 25})
    rec = typed_record(fit(r_session, load(tmp_path, df), "t_independent", dependent="y", group="g"))
    lev, sw_a, sw_b = rec["diagnostics"]           # Levene, then per-group Shapiro-Wilk (W1-AUD-14)
    for sw, x, lvl in ((sw_a, a, "a"), (sw_b, b, "b")):
        ref_sw = st.shapiro(x)
        assert sw["check"].endswith(f"group {lvl}") and "never changes the test" in sw["interpretation"]
        assert sw["statistic"]["value"] == pytest.approx(ref_sw.statistic, rel=1e-6)
        assert sw["p"] == pytest.approx(ref_sw.pvalue, rel=1e-4, abs=1e-6)
    ref = st.levene(a, b, center="median")                           # Brown-Forsythe, independent implementation
    assert lev["statistic"]["value"] == pytest.approx(ref.statistic, rel=REL) and lev["p"] == pytest.approx(ref.pvalue, rel=REL)
    assert lev["df"] == [1, 43] and "never changes the test" in lev["interpretation"]
    assert rec["capability_id"] == "C02"                             # the diagnostic did not switch Student to Welch
    rec1 = typed_record(fit(r_session, load(tmp_path, df, "o.csv"), "t_one_sample", dependent="y"))
    (sw,) = rec1["diagnostics"]
    ref1 = st.shapiro(df.y)
    # same algorithm (Royston AS R94) in two independent implementations (R C code, SciPy Fortran): close, not bit-equal
    assert sw["statistic"]["value"] == pytest.approx(ref1.statistic, rel=1e-6)
    assert sw["p"] == pytest.approx(ref1.pvalue, rel=1e-4, abs=1e-6)


def test_paired_with_a_constant_measurement_runs(r_session, tmp_path):
    """Inherited validator refused any constant variable; a constant FIRST or SECOND column is valid for C04 (the test
    uses the differences). Reported by the W1.03 implementation (PF002-style data with a constant Pre)."""
    post = np.array([3.1, 4.6, 2.2, 5.0, 3.7, 4.1, 2.9])
    df = pd.DataFrame({"pre": [2.0] * 7, "post": post})
    rec = typed_record(fit(r_session, load(tmp_path, df), "t_paired", first="post", second="pre"))
    ref = st.ttest_rel(post, np.full(7, 2.0))
    assert rec["status"] == "ok" and rec["hypotheses"][0]["statistic"]["value"] == pytest.approx(ref.statistic, rel=REL)
    both = pd.DataFrame({"pre": [2.0] * 7, "post": [3.0] * 7})               # constant differences: nonestimable
    assert typed_record(fit(r_session, load(tmp_path, both, "b.csv"), "t_paired", first="post", second="pre"))["status"] \
        == "nonestimable"
