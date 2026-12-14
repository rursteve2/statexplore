"""v1.5.1 workstream teach: Teaching Studio simulations SIM11 (SX150-AUD-016) and SIM10 (SX150-AUD-017).

Oracles: native R `t.test(var.equal = TRUE, conf.level = 1 - 2 alpha)` on the same simulated first sample (SIM11), and
the expected complete-case bias of the SIM10 data-generating process by adaptive quadrature (scipy.integrate.quad on the
normal density; the app uses Gauss-Hermite), never the simulation's own output.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from pathlib import Path

import numpy as np
import pytest
from scipy import integrate, stats

from statexplore.teaching_library import simulate as sim


def _rscript(code: str, tmp_path: Path) -> dict:
    from statexplore.rbridge.locate import find_rscript

    rs = find_rscript()
    if rs is None:
        pytest.fail("R is required for the native R reference")
    lib = (Path(__file__).resolve().parents[1] / "r" / "library").as_posix()
    (tmp_path / "ref.R").write_text(f'.libPaths("{lib}")\n' + code, encoding="utf-8")
    out = subprocess.run([str(rs), "--vanilla", "ref.R"], cwd=tmp_path, capture_output=True, text=True, timeout=120,
                         env=dict(os.environ))
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _rvec(v) -> str:
    return "c(" + ", ".join(repr(float(x)) for x in v) + ")"


ALPHAS = [0.0001, 0.001, 0.01, 0.025, 0.05, 0.1, 0.2, 0.25, 0.4, 0.4999]


def test_SX150_AUD_016_sim11_interval_level_matches_native_R_for_every_alpha(tmp_path):
    """The first simulated sample's interval is the 100(1 - 2 alpha)% pooled-t interval (native R t.test), and the
    result carries that level explicitly with a matching label (v1.5.0: keys 'ci90_*' at every alpha)."""
    n, reps, seed = 12, 100, 7
    g = np.random.Generator(np.random.PCG64(seed))         # the documented seeded stream: first chunk, first row
    xs, ys = g.normal(0, 1.0, (reps, n)), g.normal(0.2, 1.0, (reps, n))
    x, y = xs[0], ys[0]
    code = "cat(jsonlite::toJSON(list(" + ", ".join(
        f"a{i} = t.test({_rvec(y)}, {_rvec(x)}, var.equal = TRUE, conf.level = {1 - 2 * a!r})$conf.int"
        for i, a in enumerate(ALPHAS)) + "), digits = I(17)))"
    ref = _rscript(code, tmp_path)
    for i, a in enumerate(ALPHAS):
        r = sim.run("SIM11", {"n": n, "delta": 0.2, "alpha": a, "reps": reps}, seed=seed)
        o = r.one_sample
        assert "ci90_low" not in o and "ci90_high" not in o
        assert o["ci_level"] == pytest.approx(1 - 2 * a, abs=1e-15)
        assert o["ci_low"] == pytest.approx(ref[f"a{i}"][0], rel=1e-10, abs=1e-12)
        assert o["ci_high"] == pytest.approx(ref[f"a{i}"][1], rel=1e-10, abs=1e-12)
        pct = f"{round(100 * (1 - 2 * a), 10):g}%"
        assert pct in r.labels["ci_low"] and pct in r.labels["ci_high"]
        assert pct in r.labels["equivalence_declared_TOST"]
        assert any(pct in note for note in r.notes)
        assert not any("90%" in v for v in r.labels.values()) or a == 0.05


@pytest.mark.parametrize("alpha", [0.5, 0.50001, 0.6])
def test_SX150_AUD_016_sim11_degenerate_alpha_refused(alpha):
    with pytest.raises(sim.SimError) as e:
        sim.run("SIM11", {"alpha": alpha, "reps": 100}, seed=1)
    assert "alpha" in str(e.value) and "< 0.5" in str(e.value)


def test_SX150_AUD_016_sim11_title_matches_tost_scope_and_fixed_ordinary_alpha():
    spec = sim.CATALOG["SIM11"]
    assert "noninferiority" not in spec.title.lower() and "TOST" in spec.title
    assert "Noninferiority" in spec.assumptions and "not simulated here" in spec.assumptions
    assert "FIXED 0.05" in spec.assumptions
    r = sim.run("SIM11", {"alpha": 0.1, "reps": 100}, seed=3)
    assert "fixed" in r.labels["nonsignificant_ordinary_t"]


def test_SX150_AUD_016_sim11_decisions_unchanged_positive_control():
    """Positive control: same seed -> identical decisions and interval values as before (only labels changed)."""
    r = sim.run("SIM11", {"reps": 100}, seed=7)
    assert r.one_sample["ci_low"] == pytest.approx(-0.0005034555216257286, rel=1e-12)   # v1.5.0 'ci90_low' value
    assert r.one_sample["ci_high"] == pytest.approx(0.8047956467215494, rel=1e-12)


def test_SX150_AUD_016_gui_shows_dynamic_level(qtbot, tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QSettings

    from statexplore.gui.pages.teaching_studio import TeachingStudio2Page
    from statexplore.gui.state import AppState

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    page = TeachingStudio2Page(AppState())
    qtbot.addWidget(page)
    page._sim_done(sim.run("SIM11", {"alpha": 0.1, "reps": 100}, seed=7))
    txt = page.sim_text.toPlainText()
    assert "80% interval" in txt and "ci90" not in txt and "90% interval" not in txt


# ---- SIM10 -----------------------------------------------------------------------------------------------------------

def _expected_cc_bias(mech: str, strength: float, rho: float, frac: float) -> float:
    """Independent: solve the intercept by brentq on a quad expectation, then E[Y | observed] by quad."""
    from scipy.optimize import brentq

    if mech == "MCAR" or strength == 0:
        return 0.0
    expit = lambda z: 1 / (1 + math.exp(-z))  # noqa: E731
    pm = lambda g0: integrate.quad(lambda v: stats.norm.pdf(v) * expit(g0 + strength * v), -12, 12)[0]  # noqa: E731
    g0 = brentq(lambda g: pm(g) - frac, -60, 60, xtol=1e-13)
    num = integrate.quad(lambda v: v * stats.norm.pdf(v) * (1 - expit(g0 + strength * v)), -12, 12)[0]
    den = integrate.quad(lambda v: stats.norm.pdf(v) * (1 - expit(g0 + strength * v)), -12, 12)[0]
    return (rho if mech == "MAR" else 1.0) * num / den


SIM10_CASES = [(m, rho, s) for m in ("MCAR", "MAR", "MNAR") for rho in (0.6, -0.6, 0.0) for s in (1.5, -1.0, 0.0)]


@pytest.mark.parametrize("mech,rho,strength", SIM10_CASES)
def test_SX150_AUD_017_sim10_note_is_conditional_on_the_setting(mech, rho, strength):
    r = sim.run("SIM10", {"mechanism": mech, "rho": rho, "strength": strength, "n": 100, "m": 3, "reps": 60}, seed=5)
    text = " ".join(r.notes)
    # v1.5.0 asserted unconditionally: "the complete-case mean is biased; under MNAR both are biased"
    assert "complete-case mean is biased; under MNAR both are biased" not in text
    cc_zero = mech == "MCAR" or strength == 0 or (mech == "MAR" and rho == 0)
    if cc_zero:
        assert "expected to be biased in this setting" not in text and "are expected to be biased" not in text
        assert "not expected to be biased" in text.lower() or "neither" in text.lower()
    else:
        assert "expected to be biased" in text
    assert "Monte Carlo" in text and "MCSE" in text


@pytest.mark.parametrize("mech,rho,strength", [("MAR", 0.6, 1.5), ("MAR", -0.6, 1.5), ("MAR", 0.0, 1.5),
                                               ("MNAR", 0.0, 1.5), ("MNAR", 0.6, -1.0), ("MCAR", 0.6, 1.5),
                                               ("MAR", 0.6, 0.0)])
def test_SX150_AUD_017_sim10_expected_cc_bias_reference_and_mc_agreement(mech, rho, strength):
    r = sim.run("SIM10", {"mechanism": mech, "rho": rho, "strength": strength, "n": 200, "m": 3, "reps": 400},
                seed=1017)
    want = _expected_cc_bias(mech, strength, rho, 0.3)
    assert r.reference["expected_bias_complete_case"]["value"] == pytest.approx(want, abs=1e-9)
    cc = r.empirical["bias_complete_case"]
    assert abs(cc["estimate"] - want) <= 4.5 * cc["mc_se"]          # simulation agrees within Monte Carlo error
    if want == 0.0:
        assert abs(cc["estimate"]) <= 4.5 * cc["mc_se"]


def test_SX150_AUD_017_audit_counterexample_rho0_mar():
    """The audit run (seed 7, 200 reps, m = 5, rho 0, MAR): the CC bias is consistent with 0 and the note says so."""
    r = sim.run("SIM10", {"rho": 0.0, "mechanism": "MAR", "reps": 200, "m": 5}, seed=7)
    cc = r.empirical["bias_complete_case"]
    assert abs(cc["estimate"]) <= 2 * cc["mc_se"]
    assert r.reference["expected_bias_complete_case"]["value"] == 0.0
    assert any("NOT expected to be biased" in n for n in r.notes)
