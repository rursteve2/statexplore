"""v1.5.1 workstream teach: confirmed content errors found by the focused correctness review of the lessons and
exercises that touch the changed routes (adjacent findings SX151-TEACH-C01..C05).

Oracles: native R (fresh Rscript) for R's own outputs; independent closed-form normal-approximation power (scipy) for
the proportion exercise; the normal / t quantile ratio for the interval exercise.
"""
from __future__ import annotations

import os
import re
import subprocess

import pytest
from scipy import stats

from statexplore.teaching_library import load, render


def _ex(eid: str) -> dict:
    lib = load()
    return next(e for e in lib.exercises if e["id"] == eid) if isinstance(lib.exercises, list) else lib.exercises[eid]


def test_SX151_TEACH_C01_X14_underflow_example_states_what_R_returns(tmp_path):
    """X14 (mathematical): 'the ordinary tail evaluates to p = {{p_naive}}' rendered 'p = < 1e-300' (malformed, and it
    hid the point: R returns exactly 0 for both the underflowed tail and 1 - pnorm(9))."""
    from statexplore.rbridge.locate import find_rscript

    rs = find_rscript()
    if rs is None:
        pytest.skip("R is not installed")
    out = subprocess.run([str(rs), "--vanilla", "-e", "cat(pchisq(1600, 1, lower.tail = FALSE) == 0, 1 - pnorm(9) == 0)"],
                         capture_output=True, text=True, timeout=60, env=dict(os.environ)).stdout.split()
    assert out == ["TRUE", "TRUE"]                                   # native R: both are exactly 0
    txt = " ".join(s.text for s in render.render_lesson("crosscutting.X14", "mathematical").sections)
    assert "evaluates to p = 0 (underflow)" in txt and "1 - pnorm(9) gives 0 (cancellation)" in txt
    assert not re.search(r"=\s*[<>]\s*\d", txt)


def _min_n_one_prop(p0: float, p1: float, alpha: float = 0.05, target: float = 0.8) -> int:
    """Independent normal-approximation power (lesson P04 formula), smallest n from 4 reaching the target."""
    z = stats.norm.isf(alpha / 2)
    for n in range(4, 100000):
        se0, se1 = (p0 * (1 - p0) / n) ** 0.5, (p1 * (1 - p1) / n) ** 0.5
        d = p1 - p0
        pw = stats.norm.sf((z * se0 - d) / se1) + stats.norm.cdf((-z * se0 - d) / se1)
        if pw >= target:
            return n
    raise AssertionError


def test_SX151_TEACH_C02_P04_domain_exercise_premise_holds():
    """exr.P04.domain claimed ~3 expected null events for p0 = 0.05 vs p1 = 0.10; the minimal n is 185 (9.25 events,
    no warning). With p1 = 0.15 the minimal n is 53: 2.65 expected null events (< 5, the app warns)."""
    e = _ex("exr.P04.domain")
    m = re.search(r"p0 = ([0-9.]+) against p1 = ([0-9.]+)", e["prompt"])
    p0, p1 = float(m.group(1)), float(m.group(2))
    n = _min_n_one_prop(p0, p1)
    assert round(n * p0) == 3 and n * p0 < 5                          # "about 3 expected events under the null"
    from statexplore.design.power import DesignSpec, report

    r = report(DesignSpec("one_prop", p1, p0=p0))
    assert r["sample_size"]["min_n"] == n and r["prop_domain"]["min_n"]["warning"]   # the app does warn


def test_SX151_TEACH_C03_nonsig_equiv_exercise_intervals_are_consistent():
    """90% CI -0.9..1.7 (half-width 1.3) and a 95% CI of half-width 1.5 are impossible together: the 95/90 half-width
    ratio is at least z(.975) / z(.95) = 1.1916 for any normal or t interval."""
    e = _ex("exr.nonsig_equiv.outcomes")
    m = re.search(r"90% CI (-?\d+(?:\.\d+)?) to (-?\d+(?:\.\d+)?) and 95% CI (-?\d+(?:\.\d+)?) to (-?\d+(?:\.\d+)?)", e["prompt"])
    l90, h90, l95, h95 = map(float, m.groups())
    ratio = (h95 - l95) / (h90 - l90)
    assert ratio >= stats.norm.ppf(0.975) / stats.norm.ppf(0.95) - 1e-9
    assert ratio <= stats.t.ppf(0.975, 2) / stats.t.ppf(0.95, 2)      # some t interval (df >= 2) gives it
    assert l90 > -2 and h90 < 2 and l95 < 0 < h95 and e["correct"] == [0]   # the keyed answer is unchanged


def test_SX151_TEACH_C04_missing_mechanisms_mnar_claim_is_conditional():
    txt = " ".join(s.text for s in render.render_lesson("concept.missing_mechanisms", "advanced").sections)
    assert "both complete-case analysis and standard MI are biased." not in txt
    assert "generally biased" in txt and "no dependence" in txt


def test_SX151_TEACH_C05_C39_regulatory_bound_side_depends_on_direction():
    txt = " ".join(s.text for s in render.render_lesson("method.C39", "intermediate").sections)
    assert "upper end for lower-is-better" in txt


def test_SX151_TEACH_C06_MI03_pmm_interaction_attenuation_with_product_term():
    """V150-PF17-01 (routes workstream): MI03 implied that putting the interaction in the imputation model avoids the
    attenuation; the PF17 validation found residual attenuation under pmm even with the passive product term. Every
    level now says so, with the validation's own numbers (oracle: docs/v1.5.0/pf17/PF17_RESULTS.md)."""
    from pathlib import Path

    res = (Path(__file__).resolve().parents[1] / "docs" / "v1.5.0" / "pf17" / "PF17_RESULTS.md").read_text(encoding="utf-8")
    row = next(x for x in res.splitlines() if x.startswith("| 3 passive xz"))
    cov, bias = re.search(r"\| ([0-9.]+) \| (−?[0-9.]+) \(", row).groups()
    lib = load()
    level_txt = {lv: " ".join(s.text for s in render.render_lesson("mi.MI03", lv).sections)
                 for lv in ("beginner", "intermediate", "advanced", "mathematical")}
    assert "even when the combination is included" in level_txt["beginner"]
    assert "can still be attenuated" in level_txt["intermediate"]
    adv = level_txt["advanced"]
    assert "even when the product term is in the imputation model" in adv
    assert f"{100 * float(cov):.1f}%" in adv and "-0.06" in adv and round(float(bias.replace("−", "-")), 2) == -0.06
    assert "can remain attenuated" in level_txt["mathematical"]
    for eid in lib.lessons["mi.MI03"]["exercises"]:            # no MI03 exercise claims the product term fixes it
        e = _ex(eid)
        assert "avoid" not in (e["prompt"] + " ".join(e["options"])).lower() or "interaction" not in e["prompt"].lower()
