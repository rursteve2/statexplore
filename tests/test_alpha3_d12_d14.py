"""Alpha.3 mandatory corrections W0-D12, W0-D13, W0-D14 (owner W0 acceptance / W1 authorization, section 3).

Every test here drives only production entry points that also exist on the faulty alpha.2 baseline (import, worker
input file, run_analysis, export), so the same file is run red on the baseline and green on the correction.

Oracles are independent of R and of the application: SciPy / numpy on frames built here; pandas and a fresh Rscript
as STANDARD readers of the written files. Expected values are never copied from application output.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st
from scipy import integrate, optimize, special

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import AnalysisInputError, run_analysis
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

REL = 1e-9


def _csv(tmp_path: Path, df: pd.DataFrame, name: str) -> Path:
    p = tmp_path / name
    df.to_csv(p, index=False)
    return p


def _load(tmp_path, df, name="d.csv"):
    ds = import_file(_csv(tmp_path, df, name))
    for v in df.columns:
        if pd.api.types.is_numeric_dtype(df[v]) and ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _fit(r_session, ds, key, opts=None, **vars_):
    res, _ = run_analysis(r_session, ds, BY_KEY[key], {k: [v] for k, v in vars_.items()}, opts or {})
    return res


def _rscript_env():
    lib = Path(__file__).resolve().parents[1] / "r" / "library"
    return dict(os.environ, R_LIBS=str(lib), R_LIBS_USER=str(lib), OPENBLAS_NUM_THREADS="1")


def _fresh_r(code: str, cwd: Path) -> str:
    from statexplore.rbridge.locate import find_rscript

    (cwd / "probe.R").write_text(code, encoding="utf-8")
    run = subprocess.run([str(find_rscript()), "--vanilla", "probe.R"], cwd=cwd, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=300, env=_rscript_env())
    assert run.returncode == 0, run.stderr[-2000:]
    return run.stdout


# ============================================================================================ W0-D12

def _probe(r_session, ds):
    """Rows and missing values R's load script sees in the worker input file, and the text values."""
    res, raw = r_session.run(ds, kind="probe", title="probe", packages=[], inputs={},
                             body="sx_result <- list(n = nrow(dat), na = sum(is.na(dat[[1]])), "
                                  "v = as.character(dat[[1]]), cols = paste(names(dat), collapse = \"|\"))\n")
    assert res.status is Status.OK, res.messages
    return raw


@pytest.mark.parametrize("values", [
    [1.5, np.nan, 4.0, np.nan],                                   # numeric: read.csv failed ("scan() expected 'a real'")
    ["a", None, "b", None],                                       # text: rows silently dropped
    ['a\n"\nb', None, "c"],                                       # text with a line that is only a quote (W1-AUD-04)
    ['say ""hi""', None, '"', "x,y"],                             # quotes and a comma inside values
])
def test_d12_one_column_worker_input_keeps_every_row(r_session, tmp_path, values):
    ds = import_file(_csv(tmp_path, pd.DataFrame({"c": values}), "one.csv"))
    expect = ds.analysis_frame(["c"], filtered=False)["c"]       # what the dataset holds after import (oracle side)
    raw = _probe(r_session, ds)
    assert raw["n"] == len(values) and raw["na"] == int(expect.isna().sum())
    assert raw["cols"] == ds.var("c").alias                    # no helper column reaches the analysis
    if not pd.api.types.is_numeric_dtype(expect):
        got = [None if v is None else v for v in raw["v"]]
        assert got == [None if pd.isna(v) else v for v in expect]


def test_d12_one_column_data_file_is_read_whole_by_standard_readers(r_session, tmp_path):
    """The worker / bundle data file of a one-column dataset with missing values is read with ALL rows by pandas,
    StatExplore's own importer and R's default read.csv (W1-AUD-05: an empty line was dropped by all three)."""
    from statexplore.analysis.session import export_data

    df = pd.DataFrame({"y": [2.5, np.nan, 4.0, 3.5, np.nan, 5.5]})
    ds = _load(tmp_path, df)
    out = tmp_path / "out.csv"
    export_data(ds, out)
    assert b'""' not in out.read_bytes() and b"\n\n" not in out.read_bytes()
    back = pd.read_csv(out)
    assert len(back) == 6 and back[ds.var("y").alias].isna().sum() == 2
    re = import_file(out)
    assert re.n_rows == 6
    txt = _fresh_r('d <- utils::read.csv("out.csv"); cat(nrow(d), sum(is.na(d[[1]])), "\\n")', tmp_path)
    assert txt.split() == ["6", "2"]


def test_d12_unaffected_files_are_byte_identical(tmp_path):
    """Historical input hashes stay valid: files with 2+ columns, and one-column files without an empty field, are
    written exactly as before."""
    from statexplore.analysis.session import export_data

    ds2 = import_file(_csv(tmp_path, pd.DataFrame({"y": [1.5, np.nan, 4.0], "z": [1.25, 2.5, np.nan]}), "two.csv"))
    export_data(ds2, tmp_path / "two_out.csv")
    assert (tmp_path / "two_out.csv").read_bytes() == b"v001,v002\n1.5,1.25\n,2.5\n4.0,\n"
    ds1 = import_file(_csv(tmp_path, pd.DataFrame({"y": [1.5, 2.0, 4.0]}), "one.csv"))
    export_data(ds1, tmp_path / "one_out.csv")
    assert (tmp_path / "one_out.csv").read_bytes() == b"v001\n1.5\n2.0\n4.0\n"


@pytest.mark.parametrize("two_columns", [False, True])
def test_d12_one_column_bundle_replays_in_fresh_r(r_session, tmp_path, two_columns):
    """Runnable bundle of a one-variable analysis whose column has missing values: on a one-column dataset, and on a
    two-column dataset whose bundle data file is pruned to the one analysis column. Fresh Rscript, SciPy oracle."""
    from statexplore.core.project import Project
    from statexplore.export.exporters import export

    rng = np.random.default_rng(16)
    df = pd.DataFrame({"y": rng.normal(3, 1, 12).round(3)})
    if two_columns:
        df["g"] = ["a", "b"] * 6
    df.loc[[4, 11], "y"] = np.nan
    ds = _load(tmp_path, df)
    res = _fit(r_session, ds, "t_one_sample", {"mu": 2.5}, dependent="y")
    assert res.status in (Status.OK, Status.WARNING), res.messages
    pr = Project(ds)
    pr.add_result(res)
    out = export(pr, [res.id], tmp_path / "ex", {"R"}, include_history=False, include_data=True)
    script = next(p for p in out if p.suffix == ".R" and "not_runnable" not in p.name)
    data = next(p for p in out if p.name.endswith("_data.csv"))
    assert len(pd.read_csv(data)) == 12                            # every row survives a standard reader
    run = subprocess.run([str(_rscript()), "--vanilla", script.name], cwd=script.parent, capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=600, env=_rscript_env())
    assert run.returncode == 0, run.stderr[-2000:]
    got = json.loads((script.parent / f"result_{res.id}.json").read_text(encoding="utf-8"))
    x = df.y.dropna().to_numpy()
    ref = st.ttest_1samp(x, 2.5)
    tab = next(t for t in got["tables"] if t["name"] == "One-sample t-test")["data"]
    assert got["n_used"] == 10 and got["n_excluded"] == 2 and tab["n"] == [10]
    assert tab["t"][0] == pytest.approx(ref.statistic, rel=REL) and tab["p"][0] == pytest.approx(ref.pvalue, rel=REL)


def _rscript():
    from statexplore.rbridge.locate import find_rscript

    return find_rscript()


# ============================================================================================ W0-D13

@pytest.mark.parametrize("key,opts", [
    ("t_one_sample", {"mu": float("nan")}), ("t_one_sample", {"mu": float("inf")}),
    ("t_one_sample", {"mu": float("-inf")}), ("t_one_sample", {"mu": 10 ** 400}),
    ("t_one_sample", {"mu": True}), ("t_one_sample", {"mu": "1.5"}), ("t_one_sample", {"mu": "nan"}),
    ("t_one_sample", {"conf": float("nan")}), ("t_one_sample", {"conf": float("inf")}),
    ("t_welch", {"conf": float("nan")}), ("t_independent", {"conf": "0.95"}), ("t_paired", {"conf": float("nan")}),
])
def test_d13_nonfinite_or_non_numeric_t_test_options_are_refused_before_r(r_session, tmp_path, key, opts):
    rng = np.random.default_rng(3)
    df = pd.DataFrame({"y": rng.normal(0, 1, 20), "g": ["a", "b"] * 10, "pre": rng.normal(0, 1, 20)})
    df["post"] = df["pre"] + rng.normal(0.3, 1, 20)
    ds = _load(tmp_path, df)
    roles = {"t_one_sample": {"dependent": "y"}, "t_welch": {"dependent": "y", "group": "g"},
             "t_independent": {"dependent": "y", "group": "g"}, "t_paired": {"first": "post", "second": "pre"}}[key]
    calls = []
    real = r_session.run
    r_session.run = lambda *a, **k: calls.append(1) or real(*a, **k)
    try:
        with pytest.raises(AnalysisInputError):
            run_analysis(r_session, ds, BY_KEY[key], {k: [v] for k, v in roles.items()}, opts)
    finally:
        r_session.run = real
    assert calls == []                                               # nothing reached the R session


def test_d13_valid_numeric_options_still_run(r_session, tmp_path):
    x = np.array([2.1, 3.4, 1.9, 4.2, 3.3, 2.8])
    ds = _load(tmp_path, pd.DataFrame({"y": x}))
    res = _fit(r_session, ds, "t_one_sample", {"mu": 2, "conf": 0.9}, dependent="y")   # int mu: a valid number
    tab = next(t for t in res.tables if t.name == "One-sample t-test")
    row = dict(zip(tab.columns, tab.rows[0]))
    ref = st.ttest_1samp(x, 2.0)
    assert row["t"] == pytest.approx(ref.statistic, rel=REL)
    assert row["ci_low"] == pytest.approx(ref.confidence_interval(0.9).low, rel=REL)


# ============================================================================================ W0-D14

def _ncp_bounds(t: float, df: float, conf: float) -> tuple[float, float]:
    """Noncentrality interval for an observed t: SciPy's noncentral-t CDF (Boost), inverted by Brent's method."""
    if t < 0:     # exact symmetry P(T <= t; ncp) = P(T >= -t; -ncp) (SciPy's CDF returns NaN for some t < 0)
        lo, hi = _ncp_bounds(-t, df, conf)
        return -hi, -lo
    lo_p, hi_p = 1 - (1 - conf) / 2, (1 - conf) / 2
    w = 10 * math.sqrt(1 + t * t / (2 * df)) + 5
    f = lambda nc, p: st.nct.cdf(t, df, nc) - p
    return (optimize.brentq(f, t - w, t + w, args=(lo_p,), xtol=1e-14, rtol=1e-15),
            optimize.brentq(f, t - w, t + w, args=(hi_p,), xtol=1e-14, rtol=1e-15))


def _quad_cdf(t: float, df: float, ncp: float) -> float:
    """Second oracle for the CDF: E[Phi(t sqrt(V/df) - ncp)], V ~ chi-square(df), by SciPy adaptive quadrature."""
    g = lambda v: st.norm.cdf(t * math.sqrt(v / df) - ncp) * st.chi2.pdf(v, df)
    center = df * (ncp / t) ** 2 if t else df
    pts = sorted({st.chi2.ppf(1e-15, df), center, st.chi2.ppf(1 - 1e-15, df)})
    return sum(integrate.quad(g, a, b, epsabs=1e-17, epsrel=1e-12, limit=500)[0] for a, b in zip(pts, pts[1:]))


def _J(df: float) -> float:
    return math.exp(special.gammaln(df / 2) - math.log(math.sqrt(df / 2)) - special.gammaln((df - 1) / 2))


def _effects(res):
    tab = next(t for t in res.tables if t.name == "Effect size")
    return {r[tab.columns.index("measure")]: dict(zip(tab.columns, r)) for r in tab.rows}


def _check_d_g(res, d, t, df, hn, conf=0.95):
    lo, hi = _ncp_bounds(t, df, conf)
    p_lo, p_hi = 1 - (1 - conf) / 2, (1 - conf) / 2
    # the oracle's bounds are themselves verified by the independent quadrature CDF (on |t|, by symmetry)
    qt_, qlo, qhi = (-t, -hi, -lo) if t < 0 else (t, lo, hi)
    assert _quad_cdf(qt_, df, qlo) == pytest.approx(p_lo, abs=1e-9)
    assert _quad_cdf(qt_, df, qhi) == pytest.approx(p_hi, abs=1e-9)
    e = _effects(res)
    J = _J(df)
    want = {"Cohen's d": (d, lo * math.sqrt(hn), hi * math.sqrt(hn)),
            "Hedges' g": (J * d, J * lo * math.sqrt(hn), J * hi * math.sqrt(hn))}
    for m, (est, low, high) in want.items():
        assert e[m]["estimate"] == pytest.approx(est, rel=REL), m
        assert e[m]["ci_low"] == pytest.approx(low, rel=1e-8), (m, "low")
        assert e[m]["ci_high"] == pytest.approx(high, rel=1e-8), (m, "high")


def _scaled(z: np.ndarray, mean: float, sd: float) -> np.ndarray:
    z = (z - z.mean()) / z.std(ddof=1)
    return np.round(mean + sd * z, 10)


@pytest.mark.parametrize("mean", [1.6, 0.9, 0.3, -1.25])          # t about 67, 38 (boundary), 13, -53
def test_d14_one_sample_d_g_interval_exact_at_large_t(r_session, tmp_path, mean):
    x = _scaled(np.random.default_rng(40).normal(size=40), mean, 0.15)
    ds = _load(tmp_path, pd.DataFrame({"y": x}))
    res = _fit(r_session, ds, "t_one_sample", {"mu": 0.0}, dependent="y")
    n, s = len(x), x.std(ddof=1)
    t = x.mean() / (s / math.sqrt(n))
    _check_d_g(res, x.mean() / s, t, n - 1, 1 / n)


@pytest.mark.parametrize("welch", [False, True])
@pytest.mark.parametrize("shift", [-1.9, 0.4])                    # t about -48 / +10
def test_d14_two_sample_d_g_interval_exact_at_large_t(r_session, tmp_path, welch, shift):
    rng = np.random.default_rng(41)
    a = _scaled(rng.normal(size=25), shift, 0.2)
    b = _scaled(rng.normal(size=31), 0.0, 0.3 if welch else 0.2)
    df = pd.DataFrame({"y": np.r_[a, b], "g": ["a"] * 25 + ["b"] * 31})
    res = _fit(r_session, _load(tmp_path, df), "t_welch" if welch else "t_independent", dependent="y", group="g")
    n1, n2, v1, v2 = len(a), len(b), a.var(ddof=1), b.var(ddof=1)
    diff = a.mean() - b.mean()
    if welch:     # effectsize pooled_sd = FALSE convention (unchanged by D14): RMS SD, Welch t and df
        s = math.sqrt((v1 + v2) / 2)
        hn = 2 * (n2 * v1 + n1 * v2) / (n1 * n2 * (v1 + v2))
        se = math.sqrt(v1 / n1 + v2 / n2)
        dfw = se ** 4 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
        _check_d_g(res, diff / s, diff / se, dfw, hn)
    else:
        s = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2))
        hn = 1 / n1 + 1 / n2
        _check_d_g(res, diff / s, diff / (s * math.sqrt(hn)), n1 + n2 - 2, hn)


def test_d14_paired_d_z_unchanged(r_session, tmp_path):
    """C04 d_z (owner decision W0-Q01) keeps its interval: control for the shared inversion code."""
    rng = np.random.default_rng(42)
    pre = rng.normal(10, 2, 30)
    post = pre + _scaled(rng.normal(size=30), 2.0, 0.25)
    res = _fit(r_session, _load(tmp_path, pd.DataFrame({"pre": pre, "post": post})), "t_paired", first="post", second="pre")
    d = post - pre
    n = len(d)
    t = d.mean() / (d.std(ddof=1) / math.sqrt(n))
    lo, hi = _ncp_bounds(t, n - 1, 0.95)
    e = _effects(res)["Cohen's d_z"]
    assert e["ci_low"] == pytest.approx(lo / math.sqrt(n), rel=1e-8) and e["ci_high"] == pytest.approx(hi / math.sqrt(n), rel=1e-8)
