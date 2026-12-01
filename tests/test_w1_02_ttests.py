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
    assert rec["status"] == "invalid_input" and "exactly 2" in rec["unavailable_reason"]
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
    assert two["status"] == "invalid_input" and "Fewer than 3" in two["unavailable_reason"]
    assert two["hypotheses"] == [] and two["effects"] == []


def test_one_sample_constant_is_refused_before_fitting(r_session, tmp_path):
    from statexplore.analysis.framework import AnalysisInputError

    with pytest.raises(AnalysisInputError, match="same value in every row"):   # no p value is ever produced
        fit(r_session, load(tmp_path, pd.DataFrame({"y": [7.25] * 6})), "t_one_sample", {"mu": 7.25}, dependent="y")


# ---------------------------------------------------------------------------------------------------- one-column data

def test_one_column_data_with_missing_values_loads_every_row(r_session, tmp_path):
    """Defect found by the C01 boundary case: a one-column data file wrote a missing value as a quoted "" line; R's
    read.csv failed for numeric ("scan() expected 'a real'") and silently DROPPED the row for text columns."""
    from statexplore.analysis.session import export_data

    for col, values in (("y", [1.5, np.nan, 4.0, np.nan]), ("t", ["a", None, "b", None])):
        ds = import_file(_csv(tmp_path, pd.DataFrame({col: values}), f"{col}.csv"))
        res, raw = r_session.run(ds, kind="probe", title="probe", packages=[], inputs={},
                                 body="sx_result <- list(n = nrow(dat), na = sum(is.na(dat[[1]])))\n")
        assert res.status is Status.OK and (raw["n"], raw["na"]) == (4, 2), col
        export_data(ds, tmp_path / f"{col}_out.csv")
        lines = (tmp_path / f"{col}_out.csv").read_bytes().split(b"\n")
        assert lines[2] == b"" and b'""' not in (tmp_path / f"{col}_out.csv").read_bytes()
    two = pd.DataFrame({"y": [1.5, np.nan, 4.0], "z": [1.25, 2.5, np.nan]})   # 2+ columns: file format unchanged
    ds2 = import_file(_csv(tmp_path, two, "two.csv"))
    export_data(ds2, tmp_path / "two_out.csv")
    assert (tmp_path / "two_out.csv").read_bytes() == b"v001,v002\n1.5,1.25\n,2.5\n4.0,\n"


def _csv(tmp_path, df, name):
    p = tmp_path / name
    df.to_csv(p, index=False)
    return p


def test_one_column_bundle_replays_in_fresh_r(r_session, tmp_path):
    import json
    import os
    import subprocess

    from statexplore.core.project import Project
    from statexplore.export.exporters import export
    from statexplore.rbridge.locate import find_rscript

    rng = np.random.default_rng(16)
    df = pd.DataFrame({"y": rng.normal(3, 1, 12).round(3), "g": ["a", "b"] * 6})
    df.loc[[4, 11], "y"] = np.nan                                     # the analysis column has missing values
    ds = load(tmp_path, df)
    res = fit(r_session, ds, "t_one_sample", {"mu": 2.5}, dependent="y")
    pr = Project(ds)
    pr.add_result(res)
    out = export(pr, [res.id], tmp_path / "ex", {"R"}, include_history=False, include_data=True)
    script = next(p for p in out if p.suffix == ".R" and "not_runnable" not in p.name)
    data = next(p for p in out if p.name.endswith("_data.csv"))
    assert data.read_bytes().count(b"\n") == 13 and b'""' not in data.read_bytes()   # one column, 12 rows
    assert "blank.lines.skip = FALSE" in script.read_text(encoding="utf-8")
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    env = dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")
    run = subprocess.run([str(find_rscript()), "--vanilla", script.name], cwd=script.parent, capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=600, env=env)
    assert run.returncode == 0, run.stderr[-2000:]
    got = json.loads((script.parent / f"result_{res.id}.json").read_text(encoding="utf-8"))
    x = df.y.dropna().to_numpy()
    assert got["n_used"] == 10 and got["n_excluded"] == 2
    tab = next(t for t in got["tables"] if t["name"] == "One-sample t-test")["data"]
    ref = st.ttest_1samp(x, 2.5)
    assert tab["n"] == [10] and tab["t"][0] == pytest.approx(ref.statistic, rel=REL)
    assert tab["p"][0] == pytest.approx(ref.pvalue, rel=REL) and tab["mean"][0] == pytest.approx(x.mean(), rel=REL)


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
    (lev,) = rec["diagnostics"]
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
