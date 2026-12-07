"""Alpha.6 workstream D (Research Design): owner decision 1 (mean equivalence / noninferiority power, B-02) with its
external reference campaign A6-MEQ-1, EXT-A3-07 (controlled refusal of invalid / huge design inputs) and owner decision
5 / REQ-12 (proportion MDE eligibility heuristic, actual expected counts, calibration note)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import subprocess
from dataclasses import asdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
import scipy.stats as st

from statexplore.design import equivalence as E
from statexplore.design import power as P
from statexplore.design.power import DesignError, DesignSpec

FIX = Path(__file__).parent / "fixtures" / "a6" / "mean_equiv_power"
TOL_TOST = 5e-8      # PowerTOST Owen's Q: integrate(rel.tol = 1e-8) per term, power = difference of two terms (README)
TOL_NONINF = 1e-9    # noncentral t tails (R pt / Boost nct), both ~1e-12 here


def _rows(name):
    with open(FIX / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _spec(r, **extra):
    kw = dict(diff=float(r["theta"]), sd=float(r["sd"]), alpha=float(r["alpha"]), ratio=float(r["ratio"]))
    if r["design"].startswith("equiv"):
        kw.update(lower=float(r["lower"]), upper=float(r["upper"]))
    else:
        kw.update(margin=float(r["margin"]), direction=r["direction"])
    kw.update(extra)
    return E.MeanEquivSpec(r["design"], **kw).validate()


# ============================================================================ owner decision 1: reference campaign

def test_owner_decision_1_reference_fixture_is_pinned_by_its_manifest():
    man = json.loads((FIX / "manifest.json").read_text(encoding="utf-8"))
    assert man["campaign"] == "A6-MEQ-1"
    for name, digest in man["files"].items():
        assert hashlib.sha256((FIX / name).read_bytes()).hexdigest() == digest, name
    assert {"generate_reference.R", "reference_tost.csv", "reference_noninf.csv", "reference_min_n.csv",
            "r_session.tsv"} <= set(man["files"])
    pk = man["reference_library_packages"]
    assert pk["PowerTOST"]["version"] == "1.5-7" and pk["TOSTER"]["version"] == "0.8.6"
    assert all(len(v["sha256"]) == 64 for v in pk.values())
    assert man["r_session"]["R"].startswith("R version 4.6.2")
    # the reference packages never enter the production library
    from statexplore.rbridge.locate import r_library

    lib = r_library()
    if lib is not None and Path(lib).is_dir():
        assert not (Path(lib) / "PowerTOST").exists() and not (Path(lib) / "TOSTER").exists()


def test_owner_decision_1_tost_power_matches_powertost_and_toster_on_the_whole_grid():
    rows = _rows("reference_tost.csv")
    assert len(rows) == 1640
    dev = {"power_powertost": 0.0, "power_toster": 0.0}
    for r in rows:
        s = _spec(r)
        n = int(r["n"])
        assert E.n2_of(s, n) == int(r["n2"])
        df, _ = E.df_se(s, n)
        assert df < 5000                      # PowerTOST's exact method (it approximates above df 5000)
        p = E.power(s, n)
        for k in dev:
            dev[k] = max(dev[k], abs(p - float(r[k])))
    assert max(dev.values()) <= TOL_TOST, dev


def test_owner_decision_1_noninferiority_power_matches_powertost_on_the_whole_grid():
    rows = _rows("reference_noninf.csv")
    assert len(rows) == 2160 and {r["direction"] for r in rows} == {"higher", "lower"}
    worst = max(abs(E.power(_spec(r), int(r["n"])) - float(r["power_powertost"])) for r in rows)
    assert worst <= TOL_NONINF, worst


def test_owner_decision_1_minimal_n_matches_the_reference_scan_and_sampleN_TOST():
    rows = _rows("reference_min_n.csv")
    assert len(rows) == 19
    for r in rows:
        ss = E.solve_n(_spec(r, target=float(r["target"])))
        assert ss["min_n"] == int(r["min_n"]), r["id"]
        assert ss["power_at_min"] == pytest.approx(float(r["power_at_min"]), abs=TOL_TOST)
        assert ss["power_at_min"] >= float(r["target"]) > ss["power_previous"]
        assert ss["power_previous"] == pytest.approx(float(r["power_previous"]), abs=TOL_TOST)
        if r["sampleN_TOST_total"] != "NA":       # PowerTOST's own sample-size routine (total n; balanced designs)
            total = int(r["sampleN_TOST_total"])
            assert total == (2 * ss["min_n"] if r["design"] == "equiv_two" else ss["min_n"]), r["id"]


def test_owner_decision_1_negative_controls_fail_the_reference_tolerance():
    """The tolerance discriminates: the product of the two marginal one-sided powers (a wrong TOST power) and the paired
    route with the SD of the differences misread as PowerTOST's per-measurement CV both fail it."""
    rows = [r for r in _rows("reference_tost.csv") if 10 <= int(r["n"]) <= 200]
    prod_dev, cv_dev = 0.0, 0.0
    for r in rows:
        s = _spec(r)
        n = int(r["n"])
        df, se = E.df_se(s, n)
        t = st.t.isf(s.alpha, df)
        p_lo = st.nct.sf(t, df, (s.diff - s.lower) / se)
        p_hi = st.nct.cdf(-t, df, (s.diff - s.upper) / se)
        prod_dev = max(prod_dev, abs(p_lo * p_hi - float(r["power_powertost"])))
        if r["design"] == "equiv_paired":
            wrong = _spec(r, sd=float(r["sd"]) * math.sqrt(2))
            cv_dev = max(cv_dev, abs(E.power(wrong, n) - float(r["power_powertost"])))
    assert prod_dev > 1e3 * TOL_TOST and cv_dev > 1e3 * TOL_TOST


def test_owner_decision_1_tost_power_is_the_joint_rejection_probability_by_simulation():
    s = E.MeanEquivSpec("equiv_two", diff=0.1, sd=1.0, lower=-0.4, upper=0.6, ratio=1.5).validate()
    n = 30
    df, se = E.df_se(s, n)
    rng = np.random.default_rng(20261207)
    R = 400_000
    d = rng.normal(0.1, se, R)
    sh = se * np.sqrt(rng.chisquare(df, R) / df)
    t = st.t.isf(0.05, df)
    mc = np.mean(((d + 0.4) / sh > t) & ((d - 0.6) / sh < -t))
    assert E.power(s, n) == pytest.approx(mc, abs=4 * math.sqrt(mc * (1 - mc) / R))


def test_owner_decision_1_noninferiority_direction_is_fixed_by_the_design():
    hi = E.MeanEquivSpec("noninf_one", diff=0.2, sd=1, margin=0.3, direction="higher").validate()
    lo = E.MeanEquivSpec("noninf_one", diff=0.2, sd=1, margin=0.3, direction="lower").validate()
    # same positive expected difference: "higher is better" tests theta > -0.3 (shift 0.5), "lower is better" tests
    # theta < 0.3 (shift 0.1): the direction is the declared one, never the sign of the effect
    df, se = E.df_se(hi, 40)
    t = st.t.isf(0.05, df)
    assert E.power(hi, 40) == pytest.approx(st.nct.sf(t, df, 0.5 / se), abs=1e-12)
    assert E.power(lo, 40) == pytest.approx(st.nct.cdf(-t, df, -0.1 / se), abs=1e-12)
    assert E.power(hi, 40) > E.power(lo, 40)


@pytest.mark.parametrize("kw,match", [
    (dict(design="equiv_one", diff=0.5, lower=-0.5, upper=0.5), "not strictly inside"),
    (dict(design="equiv_two", diff=0.7, lower=-0.5, upper=0.5), "impossible target"),
    (dict(design="equiv_paired", diff=0.0, lower=0.5, upper=-0.5), "below the upper"),
    (dict(design="noninf_one", diff=-0.5, margin=0.5, direction="higher"), "null hypothesis"),
    (dict(design="noninf_two", diff=0.6, margin=0.5, direction="lower"), "impossible target"),
    (dict(design="noninf_one", diff=0.0, margin=0.0), "margin must be > 0"),
    (dict(design="noninf_one", diff=0.0, margin=0.5, direction="up"), "direction"),
    (dict(design="equiv_one", diff=0.0, sd=0.0), "must be > 0"),
    (dict(design="equiv_crossover", diff=0.0), "Unknown"),
    (dict(design="equiv_two", diff=0.0, ratio=20.0), "Allocation ratio"),
    (dict(design="equiv_one", diff=0.0, sd=True), "finite number"),
    (dict(design="equiv_one", diff=10 ** 400), "too large"),
    (dict(design="equiv_one", diff=float("nan")), "finite"),
    (dict(design="equiv_one", diff="0"), "finite number"),
    (dict(design="equiv_one", diff=0.0, upper=1e300), "outside the supported range"),
    (dict(design="equiv_one", diff=0.0, alpha=0.6), "alpha"),
    (dict(design="equiv_one", diff=0.0, lower=-1e-4, upper=1e-4, sd=1.0), "not reached below"),
])
def test_owner_decision_1_unsupported_designs_and_impossible_targets_are_refused(kw, match):
    kw = {"sd": 1.0, **kw}
    with pytest.raises(DesignError, match=match):
        E.report(E.MeanEquivSpec(**kw), 50)


@pytest.mark.parametrize("n", [True, 2.5, float("inf"), 10 ** 400, "60", -3, 1, np.array([5])])
def test_owner_decision_1_planned_and_engine_n_refused_with_a_reason(n):
    s = E.MeanEquivSpec("equiv_one", diff=0.0, sd=1.0)
    with pytest.raises(DesignError):
        E.report(s, n)
    with pytest.raises(DesignError):
        E.power(s.validate(), n)


def test_owner_decision_1_report_shape_mde_unavailable_and_no_cluster():
    rep = E.report(E.MeanEquivSpec("equiv_two", diff=0.05, sd=2.0, lower=-1, upper=1, ratio=1.5, attrition=0.1), 80)
    ss = rep["sample_size"]
    assert rep["family"] == "mean_equivalence" and ss["cluster"] is None
    assert ss["counts"]["n2"] == math.ceil(1.5 * ss["min_n"])
    assert ss["counts"]["recruited"] == math.ceil(ss["min_n"] / 0.9) + math.ceil(ss["counts"]["n2"] / 0.9)
    assert "not defined" in rep["mde"]["unavailable"]
    assert rep["power_at_n"]["power"] == pytest.approx(E.power(E.MeanEquivSpec(**rep["spec"]), 80))


def _rscript_out(code: str, tmp_path: Path) -> str:
    from statexplore.rbridge.locate import find_rscript

    rs = find_rscript()
    if rs is None:
        pytest.skip("R is not installed")
    (tmp_path / "design.R").write_text(code, encoding="utf-8")
    run = subprocess.run([str(rs), "--vanilla", "design.R"], cwd=tmp_path, capture_output=True, text=True, timeout=600,
                         env=dict(os.environ))
    assert run.returncode == 0, run.stderr[-2000:]
    return run.stdout


@pytest.mark.r
@pytest.mark.parametrize("spec,n", [
    (E.MeanEquivSpec("equiv_one", diff=0.1, sd=1.0, lower=-0.5, upper=0.5), 60),
    (E.MeanEquivSpec("equiv_paired", diff=0.0, sd=1.0, lower=-3, upper=3), 2),
    (E.MeanEquivSpec("equiv_two", diff=0.1, sd=1.0, lower=-0.5, upper=0.5, ratio=1.5, attrition=0.2), 90),
    (E.MeanEquivSpec("noninf_paired", diff=-0.1, sd=1.5, margin=0.4, direction="lower"), 40),
    (E.MeanEquivSpec("noninf_two", diff=0.0, sd=1.0, margin=0.5, alpha=0.025, ratio=1.5), 200),
    (E.MeanEquivSpec("noninf_one", diff=2.0, sd=1.0, margin=0.5), 300),     # noncentrality beyond R's exact pt()
])
def test_owner_decision_1_generated_r_replays_power_minimal_n_and_curve(tmp_path, spec, n):
    rep = E.report(spec, n)
    out = _rscript_out(rep["r_code"], tmp_path)
    checks = [x for x in out.splitlines() if x.startswith("check ")]
    assert len(checks) >= 6 and all(": OK (" in x for x in checks), checks
    first = next(x for x in out.splitlines() if x.startswith("minimal n:")).split()
    assert int(first[2]) == rep["sample_size"]["min_n"]


def test_owner_decision_1_research_design_page_offers_the_verified_designs(qtbot):
    from statexplore.gui.pages.research_design import ResearchDesignPage
    from statexplore.gui.state import AppState

    page = ResearchDesignPage(AppState())
    qtbot.addWidget(page)
    for key in E.EQ_DESIGNS:
        assert page.design.findData(key) >= 0
    page.design.setCurrentIndex(page.design.findData("equiv_two"))
    assert page.lower.isVisibleTo(page) and not page.margin.isVisibleTo(page) and page.ratio.isVisibleTo(page)
    assert not page.effect.isVisibleTo(page) and not page.sides.isVisibleTo(page) and not page.m.isVisibleTo(page)
    page.diff.setValue(0.1)
    page.sd.setValue(1.0)
    page.lower.setValue(-0.5)
    page.upper.setValue(0.5)
    page.ratio.setValue(1.5)
    page.use_n.setChecked(True)
    page.n.setValue(90)
    page.calc.click()
    want = E.report(page.spec(), 90)
    assert page.last == want
    assert {k: want["spec"][k] for k in ("design", "diff", "sd", "lower", "upper", "ratio")} == dict(
        design="equiv_two", diff=0.1, sd=1.0, lower=-0.5, upper=0.5, ratio=1.5)
    txt = page.out.toPlainText()
    assert str(want["sample_size"]["min_n"]) in txt and "BOTH tests reject" in txt and "A6-MEQ-1" in txt
    assert f"Minimal analysable n = {want['sample_size']['min_n']}" in page.summary_text()
    assert page.code_btn.isEnabled()
    # noninferiority: direction row visible, margins hidden
    page.design.setCurrentIndex(page.design.findData("noninf_paired"))
    assert page.direction.isVisibleTo(page) and not page.lower.isVisibleTo(page) and not page.ratio.isVisibleTo(page)
    page.direction.setCurrentIndex(page.direction.findData("lower"))
    page.diff.setValue(-0.1)
    page.calc.click()
    assert page.last["spec"]["direction"] == "lower" and "lower is better" in page.out.toPlainText()
    # an impossible target is refused on the page
    page.diff.setValue(0.6)
    page.margin.setValue(0.5)
    page.calc.click()
    assert page.last is None and "Not calculated" in page.out.toPlainText()
    # the classic designs keep the frozen DesignSpec request shape (ATA-114 compares asdict exactly)
    page.design.setCurrentIndex(page.design.findData("two_t"))
    assert page.effect.isVisibleTo(page) and not page.diff.isVisibleTo(page) and page.sides.isVisibleTo(page)
    assert isinstance(page.spec(), DesignSpec)
    assert sorted(asdict(page.spec())) == ["alpha", "attrition", "cluster_size", "design", "effect", "icc", "k", "p0",
                                           "ratio", "sides", "target", "u"]


# ============================================================================ EXT-A3-07

BAD = [10 ** 400, -10 ** 400, float("nan"), float("inf"), True, "0.5", None, Decimal("0.5"), np.float64("nan"),
       np.array([0.5, 0.6]), [0.5], complex(1, 0), Fraction(10 ** 400, 3)]
BASE = {"two_t": dict(effect=0.3), "anova": dict(effect=0.3, k=3), "one_prop": dict(effect=0.4, p0=0.5),
        "two_prop": dict(effect=0.4, p0=0.5), "regression_incremental": dict(effect=0.1, k=3, u=1),
        "chi_square": dict(effect=0.3, u=1)}


@pytest.mark.parametrize("design", list(BASE))
@pytest.mark.parametrize("field", ["effect", "alpha", "target", "sides", "ratio", "p0", "k", "u", "attrition",
                                   "cluster_size", "icc"])
def test_ext_a3_07_every_entry_point_refuses_invalid_spec_fields_with_a_design_error(design, field):
    for v in BAD:
        kw = {**BASE[design], field: v}
        for call in (lambda s: s.validate(), P.solve_n, lambda s: P.mde(s, 100), lambda s: P.report(s, 100),
                     lambda s: P.curve(s, 4, 100), lambda s: P.r_code(s, 100)):
            with pytest.raises(DesignError):
                call(DesignSpec(design, **kw))


@pytest.mark.parametrize("design", list(BASE))
def test_ext_a3_07_n_entry_points_refuse_invalid_sizes_before_any_engine(design):
    s = DesignSpec(design, **BASE[design]).validate()
    for v in [b for b in BAD if b is not None] + [3.5, 0, -5, 10 ** 12, -1e308]:   # None = "no planned n"
        for call in (lambda: P.power(s, v), lambda: P.recruitment(s, v), lambda: P.recruited_arms(s, v),
                     lambda: P.mde(s, v), lambda: P.report(s, v), lambda: P.r_code(s, v), lambda: P.planned_n(s, v),
                     lambda: P.prop_expected_counts(s, v, 0.4) if design.endswith("prop") else P.power(s, v)):
            with pytest.raises(DesignError):
                call()


def test_ext_a3_07_huge_integer_effect_is_a_controlled_refusal_not_an_overflow():
    # red on alpha.5: float(10**400) raised OverflowError out of validate / solve_n / mde
    for call in (lambda s: s.validate(), P.solve_n, lambda s: P.mde(s, 50)):
        with pytest.raises(DesignError, match="too large"):
            call(DesignSpec("two_t", 10 ** 400))


def test_ext_a3_07_valid_calculations_and_minimal_n_are_preserved():
    ss = P.solve_n(DesignSpec("two_t", 0.5))
    assert (ss.min_n, ss.previous_n) == (64, 63) and ss.power_previous < 0.8 <= ss.power_at_min
    assert P.solve_n(DesignSpec("one_t", 0.5)).min_n == 34
    assert P.solve_n(DesignSpec("anova", 0.25, k=4)).min_n == 180
    # integral floats and numpy integers stay accepted
    assert P.solve_n(DesignSpec("two_t", 0.5, sides=2.0)).min_n == 64
    assert P.report(DesignSpec("two_t", np.float64(0.5)), np.int64(60))["power_at_n"]["n"] == 60
    assert P.power(DesignSpec("two_t", 0.5).validate(), 64.0) == pytest.approx(ss.power_at_min)


# ============================================================================ owner decision 5 / REQ-12

def _mde_state(spec, n):
    rep = P.report(spec, n)
    m = rep["mde"]
    counts = m.get("expected_counts")
    low = min(min(c["events"], c["non_events"]) for c in counts) if counts else None
    return ("effect" in m), low, m


def test_owner_decision_5_one_proportion_both_sides_of_the_threshold():
    spec = DesignSpec("one_prop", 0.6, p0=0.5)
    states = [(n, *_mde_state(spec, n)) for n in range(8, 60)]
    for n, ok, low, m in states:
        assert low is not None
        assert ok is (low >= P.PROP_MIN_EXPECTED), (n, low, m)
        if not ok:
            assert "outside the validated domain" in m["unavailable"] and "expected non-events" in m["unavailable"]
    flips = [i for i in range(1, len(states)) if states[i][1] != states[i - 1][1]]
    assert flips, "both sides of the threshold must occur in the scanned range"
    i = flips[0]
    assert states[i - 1][2] < 5 <= states[i][2]


def test_owner_decision_5_two_proportions_check_every_group_at_the_null_too():
    """The pooled null proportion of group 2 can be below 5 expected events while every alternative cell is eligible:
    alpha.5 checked only group 1 at p1 and group 2 at the alternative and gave the MDE; it is now refused."""
    found = None
    for n in range(300, 3001, 50):
        spec = DesignSpec("two_prop", 0.2, p0=0.02, ratio=0.1)
        rep = P.report(spec, n)
        counts = rep["mde"].get("expected_counts")
        if not counts:
            continue
        nul = [c for c in counts if c["hypothesis"].startswith("null")]
        alt = [c for c in counts if c["hypothesis"] == "alternative"]
        if min(min(c["events"], c["non_events"]) for c in alt) >= 5 > min(c["events"] for c in nul):
            found = (n, rep)
            break
    assert found, "a case with only a null cell below the threshold exists in the scanned range"
    n, rep = found
    assert "effect" not in rep["mde"] and "group 2 null (pooled) expected events" in rep["mde"]["unavailable"]
    assert rep["power_at_n"]["power"] > 0 and rep["sample_size"]["min_n"] > 0    # the rest of the report stays


def test_owner_decision_5_counts_warning_and_calibration_note_in_the_report():
    rep = P.report(DesignSpec("one_prop", 0.03, p0=0.01), 20)
    dom = rep["prop_domain"]
    assert dom["threshold"] == 5 and "75.79-84.08%" in dom["calibration_note"] and "78.13-81.96%" in dom["calibration_note"]
    assert "not a guarantee" in dom["calibration_note"] and "direction" in dom["direction_note"].lower()
    c = dom["planned"]["expected_counts"]
    assert [x["hypothesis"] for x in c] == ["null", "alternative"] and c[0]["events"] == pytest.approx(0.2)
    assert "outside the validated domain" in dom["planned"]["warning"]
    assert dom["min_n"]["n"] == rep["sample_size"]["min_n"]
    assert rep["mde"]["expected_counts"] and "effect" not in rep["mde"]
    # the t designs are unchanged (no proportion domain block; the frozen ATA-114 report keys stay)
    assert "prop_domain" not in P.report(DesignSpec("two_t", 0.5, attrition=0.15), 60)


@pytest.mark.r
@pytest.mark.parametrize("spec,n", [
    (DesignSpec("one_prop", 0.6, p0=0.5), 40), (DesignSpec("one_prop", 0.6, p0=0.5), 12),
    (DesignSpec("two_prop", 0.2, p0=0.02, ratio=0.1), 1000), (DesignSpec("two_prop", 0.35, p0=0.5, ratio=2.0), 100),
])
def test_owner_decision_5_r_replay_agrees_on_both_sides_of_the_threshold(tmp_path, spec, n):
    rep = P.report(spec, n)
    out = _rscript_out(rep["r_code"], tmp_path)
    checks = [x for x in out.splitlines() if x.startswith("check ")]
    assert checks and all(": OK (" in x for x in checks), checks
    mline = next(x for x in out.splitlines() if x.startswith("MDE at n ="))
    assert ("not available" in mline) is ("effect" not in rep["mde"])
    cl = next(x for x in out.splitlines() if x.startswith("expected counts at the MDE crossing"))
    got = [float(v) for v in cl.split(":", 1)[1].split()]
    m = rep["mde"]["expected_counts"]
    want = [v for c in m if c["hypothesis"].startswith("null") for v in (c["events"], c["non_events"])] + \
           [v for c in m if c["hypothesis"] == "alternative" for v in (c["events"], c["non_events"])]
    assert got == pytest.approx(want, rel=1e-6)


def test_owner_decision_5_page_shows_counts_warning_direction_and_calibration(qtbot):
    from statexplore.gui.pages.research_design import ResearchDesignPage
    from statexplore.gui.state import AppState

    page = ResearchDesignPage(AppState())
    qtbot.addWidget(page)
    page.design.setCurrentIndex(page.design.findData("one_prop"))
    page.p0.setValue(0.01)
    page.effect.setValue(0.03)
    page.use_n.setChecked(True)
    page.n.setValue(20)
    page.calc.click()
    txt = page.out.toPlainText()
    assert "Expected counts at the planned n (n = 20)" in txt and "Warning:" in txt
    assert "75.79-84.08%" in txt and "Direction:" in txt
    assert "Expected counts at the minimum detectable proportion (refused)" in txt


@pytest.mark.r
def test_owner_decision_1_code_views_curve_script_runs_for_mean_equivalence(tmp_path):
    from statexplore.export.code_views import design_views

    rep = E.report(E.MeanEquivSpec("noninf_two", diff=0.0, sd=1.0, margin=0.5, ratio=1.5), 100)
    views = design_views(rep)
    assert views["design"].text == rep["r_code"]
    out = _rscript_out(views["visualization"].text, tmp_path)
    assert "power" in out and all(": OK (" in x for x in out.splitlines() if x.startswith("check "))
