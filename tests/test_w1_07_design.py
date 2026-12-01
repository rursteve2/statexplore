"""W1.07 Research Design engine (Milestone B-02, P01-P12): power, minimal integer n, MDE, recruitment, clusters.

R0 anchors: PF007 (10 designs x 9 archived metrics at the archive's per-key tolerance) and PF015 (overall regression
k = 3 / 6, signed lower / upper one-sample t, three cluster design-effect cases). Cross-language checks: R's native
stats::power.t.test / power.anova.test (strict two-sided) in a fresh Rscript. Invariants on random specifications:
power(previous n) < target <= power(min n); power(MDE) = target. The generated base-R design script is executed in a
fresh Rscript and must reproduce the minimal n and the recruitment count.
"""
from __future__ import annotations

import csv
import hashlib
import math
import os
import subprocess
from pathlib import Path

import numpy as np
import pytest

from statexplore.design.power import DesignError, DesignSpec, cluster, mde, power, r_code, report, solve_n

FIX = Path(__file__).parent / "fixtures" / "a3" / "PF004_007"
PINS = {"PF007_Power_Cases.csv": "f5a776e61769d462c718bc886ef0007ab3696c2e7e235c5ca098fc8817d4ba1f",
        "PF007_expected.csv": "dcf33abc93d67fc133f610133b9b6a2e2939f76caaa61258f5a688c9fb53550f"}
METHOD = {"one_t": "one_t", "two_t": "two_t", "correlation": "correlation", "anova": "anova",
          "regression": "regression_incremental", "chi": "chi_square", "one_prop": "one_prop", "two_prop": "two_prop"}


def test_pf007_fixture_files_are_the_pinned_bytes():
    for name, sha in PINS.items():
        assert hashlib.sha256((FIX / name).read_bytes()).hexdigest() == sha, name


def _spec(r: dict) -> DesignSpec:
    m = r["method"]
    design = "paired_t" if r["case"] == "paired_t" else METHOD[m]
    eff = float(r["effect"])
    if m in ("one_prop", "two_prop"):
        eff = float(r["p1"])
    if m == "anova":
        eff = float(r["effect"])
    return DesignSpec(design=design, effect=eff, alpha=float(r["alpha"]), target=float(r["target"]), sides=int(r["sides"]),
                      ratio=float(r["ratio"]), p0=float(r["p0"]) if m in ("one_prop", "two_prop") else 0.5,
                      k=int(r["k"]), u=int(r["u"]), attrition=float(r["attrition"]))


def _ok(got, kind, value, atol, rtol):
    if kind == "integer":
        return got == value
    return abs(got - value) <= atol + rtol * abs(value)


def test_pf007_every_archived_key():
    cases = list(csv.DictReader(open(FIX / "PF007_Power_Cases.csv", encoding="utf-8")))
    exp: dict[str, dict[str, tuple]] = {}
    for r in csv.DictReader(open(FIX / "PF007_expected.csv", encoding="utf-8")):
        exp.setdefault(r["case"], {})[r["metric"]] = (r["kind"], float(r["value"]), float(r["abs_tol"]), float(r["rel_tol"]))
    assert len(cases) == 10 and sum(len(v) for v in exp.values()) == 86
    for r in cases:
        spec = _spec(r)
        n = int(r["n"])
        ss = solve_n(spec)
        got = {"power_at_n": power(spec, n), "min_n": ss.min_n, "power_at_min": ss.power_at_min,
               "power_previous": ss.power_previous, "min_n2": ss.counts["n2"],
               "total_analyzable": ss.counts["total_analyzable"], "recruited": ss.counts["recruited"]}
        if spec.design not in ("one_prop", "two_prop"):
            e, p = mde(spec, n)
            got.update(mde=e, power_at_mde=p)
        for metric, (kind, value, atol, rtol) in exp[r["case"]].items():
            assert metric in got, (r["case"], metric)
            assert _ok(got[metric], kind, value, atol, rtol), f"{r['case']} {metric}: {got[metric]!r} vs {value!r}"


def test_pf015_regression_signed_t_and_clusters():
    want = {("overall_k3", "n"): 141, ("overall_k3", "power"): 0.80239104440952169, ("overall_k3", "previous_power"): 0.79919119735925637,
            ("overall_k3", "power_at_100"): 0.63433454952680335, ("overall_k3", "mde_f2"): 0.11356235084176083,
            ("overall_k6", "n"): 98, ("overall_k6", "power"): 0.80352887401220885, ("overall_k6", "previous_power"): 0.79839859125940482,
            ("overall_k6", "power_at_100"): 0.81347980120905761, ("overall_k6", "mde_f2"): 0.14567733987519019}
    # values transcribed from PF015 (PF013_018/evidence/expected.csv; tolerance 1e-8 abs + 2e-7 rel there)
    for k, f2 in ((3, 0.08), (6, 0.15)):
        s = DesignSpec("regression_overall", f2, k=k)
        ss = solve_n(s)
        c = f"overall_k{k}"
        assert ss.min_n == want[c, "n"]
        for got, key in ((ss.power_at_min, "power"), (ss.power_previous, "previous_power"), (power(s, 100), "power_at_100"),
                         (mde(s, 100)[0], "mde_f2")):
            assert got == pytest.approx(want[c, key], rel=2e-7, abs=1e-8), (c, key)
    for d in (-0.35, 0.35):                                   # signed one-sided powers are equal by symmetry
        assert power(DesignSpec("one_t", d, sides=1), 45) == pytest.approx(0.74750744366210387, rel=2e-7)
    for m, icc, de, clusters, participants, eff in ((8, 0.0, 1.0, 15, 120, 120.0), (8, 0.05, 1.35, 21, 168, 124.44444444444444),
                                                    (20, 0.1, 2.9, 18, 360, 124.13793103448275)):
        c = cluster(DesignSpec("one_t", 0.5, cluster_size=m, icc=icc), 120)
        assert c["design_effect"] == pytest.approx(de, rel=1e-12) and (c["clusters"], c["participants"]) == (clusters, participants)
        assert c["effective_n"] == pytest.approx(eff, rel=1e-12)


def _rscript(code: str, tmp_path: Path) -> str:
    from statexplore.rbridge.locate import find_rscript

    rs = find_rscript()
    if rs is None:
        pytest.skip("R is not installed")
    (tmp_path / "p.R").write_text(code, encoding="utf-8")
    run = subprocess.run([str(rs), "--vanilla", "p.R"], cwd=tmp_path, capture_output=True, text=True, timeout=300,
                         env=dict(os.environ))
    assert run.returncode == 0, run.stderr[-2000:]
    return run.stdout


def test_cross_language_r_native_power_functions(tmp_path):
    cases = [("one.sample", 0.45, 30, 2), ("one.sample", 0.3, 50, 1), ("two.sample", 0.5, 40, 2), ("paired", 0.35, 40, 1)]
    code = "".join(
        f'cat(sprintf("%.17g\\n", power.t.test(n = {n}, delta = {d}, sd = 1, sig.level = 0.05, type = "{t}", '
        f'alternative = "{"two.sided" if s == 2 else "one.sided"}", strict = TRUE)$power))\n' for t, d, n, s in cases)
    code += 'cat(sprintf("%.17g\\n", power.anova.test(groups = 4, n = 25, between.var = 0.25^2 * 4 / 3, within.var = 1)$power))\n'
    out = [float(x) for x in _rscript(code, tmp_path).split()]
    mine = [power(DesignSpec("one_t", 0.45), 30), power(DesignSpec("one_t", 0.3, sides=1), 50),
            power(DesignSpec("two_t", 0.5), 40), power(DesignSpec("paired_t", 0.35, sides=1), 40),
            power(DesignSpec("anova", 0.25, k=4), 100)]
    for a, b in zip(mine, out):
        assert a == pytest.approx(b, rel=1e-6)          # R pt(ncp) / pf(ncp) series vs SciPy (Boost): same quantity


@pytest.mark.parametrize("seed", range(6))
def test_minimal_n_and_mde_invariants(seed):
    rng = np.random.default_rng(seed)
    specs = [DesignSpec("one_t", float(rng.uniform(0.2, 1.0)), sides=int(rng.integers(1, 3)), attrition=0.1),
             DesignSpec("two_t", float(rng.uniform(0.2, 1.0)), ratio=float(rng.uniform(0.5, 3)), alpha=0.01, target=0.9),
             DesignSpec("correlation", float(rng.uniform(0.15, 0.6))),
             DesignSpec("anova", float(rng.uniform(0.15, 0.5)), k=int(rng.integers(2, 6))),
             DesignSpec("regression_incremental", float(rng.uniform(0.02, 0.2)), k=6, u=int(rng.integers(1, 6))),
             DesignSpec("chi_square", float(rng.uniform(0.15, 0.5)), u=int(rng.integers(1, 6))),
             DesignSpec("two_prop", float(rng.uniform(0.35, 0.6)), p0=0.25, ratio=float(rng.uniform(0.5, 2)))]
    for s in specs:
        ss = solve_n(s)
        assert ss.power_previous < s.target <= ss.power_at_min, s
        if s.design != "two_prop":
            e, p = mde(s, ss.min_n)
            assert p == pytest.approx(s.target, abs=1e-9) and 0 < abs(e) <= abs(s.effect) + 1e-9, s


@pytest.mark.parametrize("kw,match", [
    (dict(design="one_t", effect=0.5, alpha=0.6), "alpha"), (dict(design="one_t", effect=0.5, target=0.04), "Target"),
    (dict(design="one_t", effect=0.0), "not be 0"), (dict(design="two_t", effect=0.5, ratio=0.0), "ratio"),
    (dict(design="one_prop", effect=0.3, p0=0.3), "equals"), (dict(design="one_prop", effect=1.0, p0=0.3), "strictly"),
    (dict(design="correlation", effect=1.0), "between -1 and 1"), (dict(design="anova", effect=0.3, k=1), "k >= 2"),
    (dict(design="regression_incremental", effect=0.1, k=3, u=4), "Tested predictors"),
    (dict(design="one_t", effect=0.5, attrition=1.0), "Attrition"), (dict(design="one_t", effect=float("nan")), "finite"),
    (dict(design="anova", effect=0.3, k=3, sides=1), "omnibus"), (dict(design="nope", effect=0.3), "Unknown design"),
])
def test_invalid_designs_are_refused(kw, match):
    with pytest.raises(DesignError, match=match):
        solve_n(DesignSpec(**kw))


def test_unreachable_target_is_refused_not_truncated():
    with pytest.raises(DesignError, match="not reached"):
        solve_n(DesignSpec("one_t", 0.0005))


def test_one_sided_wrong_direction_has_power_below_alpha():
    s = DesignSpec("one_t", 0.4, sides=1)
    assert power(s, 50, effect=-0.4) == pytest.approx(power(s, 50, effect=0.4))   # signed: the "less" alternative
    assert power(DesignSpec("two_prop", 0.2, p0=0.35, sides=1), 100) > 0.05       # p2 below p1: lower-tail power


def test_report_is_one_consistent_calculation():
    rep = report(DesignSpec("two_t", 0.5, ratio=1.5, attrition=0.15), n=60)
    ss = rep["sample_size"]
    assert ss["counts"]["n2"] == math.ceil(1.5 * ss["min_n"]) and rep["mde"]["power"] == pytest.approx(0.8, abs=1e-9)
    xs = [n for n, _ in rep["curve"]]
    assert xs == sorted(set(xs)) and all(0 < p < 1 for _, p in rep["curve"])
    assert dict(rep["curve"]).get(ss["min_n"], ss["power_at_min"]) == pytest.approx(ss["power_at_min"])


@pytest.mark.parametrize("spec", [DesignSpec("two_t", 0.4, ratio=1.5, attrition=0.15), DesignSpec("anova", 0.25, k=4, attrition=0.15),
                                  DesignSpec("one_prop", 0.45, p0=0.3, attrition=0.15),
                                  DesignSpec("regression_incremental", 0.1, k=5, u=2), DesignSpec("chi_square", 0.3, u=3)])
def test_generated_r_design_script_reproduces_n_and_recruitment(tmp_path, spec):
    out = _rscript(r_code(spec, n=None), tmp_path)
    ss = solve_n(spec)
    line = next(x for x in out.splitlines() if x.startswith("minimal n:"))
    assert int(line.split()[2]) == ss.min_n
    rec = next(x for x in out.splitlines() if x.startswith("recruit:"))
    assert int(rec.split()[1]) == ss.counts["recruited"]


def test_large_noncentrality_never_returns_nan():
    """SciPy's noncentral t returns NaN at large noncentrality; the engine falls back to exact quadrature."""
    import scipy.stats as st

    from statexplore.design.power import _nct_tail

    for x, df, nc in ((2.0, 30, 3.0), (-1.7, 12, 1.2), (2.6, 99, 9.5)):       # both routes finite: they must agree
        assert _nct_tail(x, df, nc, True) == pytest.approx(st.nct.sf(x, df, nc), rel=1e-9)
    p = power(DesignSpec("one_t", 3.0), 500)
    assert math.isfinite(p) and p == pytest.approx(1.0, abs=1e-12)
    e, pw = mde(DesignSpec("two_t", 0.5, ratio=2.0), 4000)
    assert math.isfinite(e) and pw == pytest.approx(0.8, abs=1e-9)


# ------------------------------------------------------------------------------------------- workspace (GUI)

def test_research_design_page_calculates_without_a_dataset(qtbot):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from statexplore.gui.pages.research_design import ResearchDesignPage
    from statexplore.gui.state import AppState

    page = ResearchDesignPage(AppState())
    qtbot.addWidget(page)
    assert page.state.dataset is None and not page.code_btn.isEnabled()
    page.design.setCurrentIndex(page.design.findData("two_t"))
    page.effect.setValue(0.4)
    page.ratio.setValue(1.5)
    page.attrition.setValue(0.15)
    page.use_n.setChecked(True)
    page.n.setValue(50)
    page.calc.click()
    ss = page.last["sample_size"]
    ref = solve_n(DesignSpec("two_t", 0.4, ratio=1.5, attrition=0.15))
    assert (ss["min_n"], ss["counts"]["n2"], ss["counts"]["recruited"]) == (83, 125, 246) == (ref.min_n, ref.counts["n2"], ref.counts["recruited"])
    assert "83" in page.out.toPlainText() and page.code_btn.isEnabled() and "minimal n" not in page.out.toPlainText()
    assert page.curve.mark == 83 and len(page.curve.points) > 2
    assert "Minimal analysable n = 83" in page.summary_text() and "Recruit 246" in page.summary_text()
    page.design.setCurrentIndex(page.design.findData("anova"))     # omnibus: one-sided is not selectable
    assert not page.sides.isEnabled() and page.k.isVisible() is not None
    page.design.setCurrentIndex(page.design.findData("one_prop"))
    page.p0.setValue(0.3)
    page.effect.setValue(0.3)                                      # p1 = p0: refused with the reason, nothing stale shown
    page.calc.click()
    assert page.last is None and "Not calculated" in page.out.toPlainText() and not page.code_btn.isEnabled()


# ------------------------------------------------------------------------------------------- ALPHA3-AUD4B corrections

@pytest.mark.parametrize("spec", [DesignSpec("two_t", 0.5, ratio=1.0, attrition=0.1, cluster_size=10, icc=0.05),
                                  DesignSpec("anova", 0.3, k=4, attrition=0.1, cluster_size=8, icc=0.1)])
def test_aud4b_01_clusters_are_whole_per_arm(tmp_path, spec):
    ss = solve_n(spec)
    de = 1 + (spec.cluster_size - 1) * spec.icc
    if spec.design == "two_t":
        arms = [math.ceil(ss.min_n / (1 - spec.attrition)), math.ceil(ss.counts["n2"] / (1 - spec.attrition))]
    else:
        arms = [math.ceil((ss.min_n // spec.k) / (1 - spec.attrition))] * spec.k
    want = [math.ceil(a * de / spec.cluster_size) for a in arms]
    assert ss.cluster["clusters_per_arm"] == want and ss.cluster["clusters"] == sum(want)
    assert sum(want) >= math.ceil(sum(arms) * de / spec.cluster_size)       # never fewer than the pooled rounding
    out = _rscript(r_code(spec), tmp_path)
    line = next(x for x in out.splitlines() if x.startswith("clusters:"))
    assert int(line.split()[1]) == ss.cluster["clusters"]


def test_aud4b_02_04_previous_n_and_planned_n_and_mde_failure():
    ss = solve_n(DesignSpec("one_t", 3.0))                   # reached at the smallest valid n
    assert ss.min_n == 4 and math.isnan(ss.power_previous)
    with pytest.raises(DesignError, match="multiple of k"):
        report(DesignSpec("anova", 0.3, k=4), n=101)
    rep = report(DesignSpec("correlation", 0.5, target=0.99), n=4)   # no r < 1 reaches .99 at n = 4
    assert "unavailable" in rep["mde"] and rep["sample_size"]["min_n"] > 4  # the minimal n survives


def test_aud4b_05_r_script_mde_keeps_the_sign(tmp_path):
    spec = DesignSpec("one_t", -0.4, sides=1)
    out = _rscript(r_code(spec, n=40), tmp_path)
    m = float(next(x for x in out.splitlines() if x.startswith("MDE at n")).split()[-1])
    e, _ = mde(spec, 40)
    assert e < 0 and m == pytest.approx(e, rel=1e-6)


def test_aud4b_02_page_states_no_smaller_n(qtbot):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from statexplore.gui.pages.research_design import ResearchDesignPage
    from statexplore.gui.state import AppState

    page = ResearchDesignPage(AppState())
    qtbot.addWidget(page)
    page.design.setCurrentIndex(page.design.findData("one_t"))
    page.effect.setValue(3.0)
    page.calc.click()
    txt = page.out.toPlainText()
    assert "nan" not in txt.lower() and "smallest valid n" in txt
