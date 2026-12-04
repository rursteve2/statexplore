"""ALPHA3-AUD20 corrections (docs/w1/W1_08_09_REPORT.md, "AUD20 corrections"). AUD20-01 / -02 tests failed on ea74df6
and pass now; the AUD20-03 tests kill the auditor's surviving mutants V01, V02, V05, V07, V08-V12, V16-V18.

Oracles: tampers and synthetic covariances whose conditioning is known by construction; exact rounding by the decimal
module; for the threshold, the measured sweep E:\\sx_a3_work\\ui\\aud20\\sweep20.* (centred refits, fresh Rscript).
"""
from __future__ import annotations

import copy
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pytest  # noqa: E402

from statexplore.analysis import plots as std  # noqa: E402
from test_alpha3_audit19 import _claimed, _fit, _flagged, _frame  # noqa: E402


def _held_ok(v: float, s: str) -> bool:
    xn = ["(Intercept)", "x"]
    pd_ = {"held_names": ["x"], "held": [s], "held_levels": [[]], "traj": {"X_names_raw": xn}}
    bad: list[str] = []
    assert std._check_held(pd_, [[1.0, v]], xn, bad)
    return not bad


# ---- AUD20-02: the unit of the shown text's decade ------------------------------------------------------------------
def test_aud20_02_decade_boundaries():
    for s in ("9.996", "9.997", "9.998", "9.999"):              # 10.0004 shows "10" (unit 0.01)
        assert not _held_ok(10.0004, s), s
    assert not _held_ok(100.04, "99.99") and _held_ok(100.04, "100")
    assert not _held_ok(9.996, "10") and _held_ok(9.996, "9.996")   # the mirror case: a power of ten from below
    assert _held_ok(10.0004, "10") and _held_ok(9.9996, "10") and _held_ok(-100.04, "-100")


def test_aud20_03_v01_v02_tie_slack_and_zero():
    assert not _held_ok(3.0 + 0.0005 * 1.0004, "3")             # V01: 1.0004 half-units off is wrong, not a tie
    assert _held_ok(3.0785, "3.078") and _held_ok(3.0785, "3.079")  # a binary tie: both roundings
    assert _held_ok(0.0, "0")                                   # V02: zero only for zero
    assert not _held_ok(0.0, "0.001") and not _held_ok(0.001, "0")


# ---- AUD20-01: the threshold (1e10) and the reason shown -------------------------------------------------------------
def _cov(sd, seed=4):
    rng = np.random.default_rng(seed)
    return _frame(x=2000 + rng.normal(0, sd, 160))


@pytest.mark.parametrize("kind", ["lme4", "gee"])
def test_aud20_01_covariate_offset_band_drawn_below_threshold(r_session, tmp_path, kind):
    """sd 0.1 (c ~ 2e8, error 4e-5 in the sweep) was withheld at 1e8; sd 0.02 (c ~ 5e9) is the near-threshold case:
    R and Python sum x V x' differently by ~n^2 u c, so it verifies only within the rounding bound (V08)."""
    for sd in (0.1, 0.02):
        res = _fit(r_session, tmp_path, f"cov{kind}{sd}.csv", _cov(sd), kind=kind)
        tr = res.values["plot_data"]["traj"]
        assert all(v is not None for v in tr["lo"] + tr["hi"]), sd
        assert any("interval band from the stored coefficient covariance" in d for d in _claimed(res))
        w = tr["hi"][3] - tr["lo"][3]
        assert _flagged(res, lambda p: p["traj"]["hi"].__setitem__(3, tr["hi"][3] + 1e-3 * w))    # V09
        assert res.values["plot_data"]["cond_max"] == 1e10

        def null(p, keep):
            p["traj"].update(lo=[None] * len(p["traj"]["lo"]), hi=[None] * len(p["traj"]["hi"]))
            if not keep:
                del p["cond_max"]
        if kind == "gee":                       # no trajectory table to null as well
            assert any("missing although" in m for m in _flagged(res, lambda p: null(p, True)))
            # a result saved on ea74df6 (threshold 1e8 in its own script, not stored) withheld this band
            # legitimately: it still verifies. EXT-A3-01: the legacy threshold comes from the fit's script, so deleting
            # cond_max from a CURRENT fit's plot data no longer grants the 1e8 exemption.
            assert _flagged(res, lambda p: null(p, False))
            legacy = copy.deepcopy(res)
            null(legacy.values["plot_data"], False)
            legacy.script = "\n".join(ln for ln in legacy.script.replace("ifelse(a <= 1e+10 * q", "ifelse(a <= 1e+08 * q")
                                       .splitlines() if "cond_max = " not in ln)
            assert std.verify(legacy) == []


def test_aud20_01_withheld_reason_names_the_cause_and_the_plots_window_says_why(r_session, tmp_path, qtbot):
    from statexplore.gui.widgets.plot_view import PlotsDialog

    res = _fit(r_session, tmp_path, "cov_gee.csv", _cov(0.004), kind="gee")       # c ~ 1e11: GEE, no table
    tr = res.values["plot_data"]["traj"]
    assert all(v is None for v in tr["lo"] + tr["hi"])
    dlg = PlotsDialog(res)
    qtbot.addWidget(dlg)
    note = dlg.note.text()
    assert "interval band not drawn at" in note and "a predictor or the time variable" in note
    assert "centre or rescale the time variable" not in note


def test_aud20_03_glmer_predicted_probabilities_withheld(r_session, tmp_path, monkeypatch):
    """V05 / V07: the glmer 'Predicted probabilities' CIs go through sx_pred_var. glmer does not converge on designs
    with c > 1e10 (PIRLS step-halving fails for covariates at mean 2000, sd 0.012..0.005), so the R helper's threshold is
    set to 0 for this fit (every row withheld; the verifier keeps 1e10, hence ok=False)."""
    from statexplore.analysis import mixed
    from statexplore.analysis.covstruct import WALD_COND_MAX

    old = f"ifelse(a <= {WALD_COND_MAX:g} * q, q, NA_real_)"
    assert mixed.MIXED_R_HELPERS.count(old) == 1
    monkeypatch.setattr(mixed, "MIXED_R_HELPERS", mixed.MIXED_R_HELPERS.replace(old, "ifelse(a <= 0 * q, q, NA_real_)"))
    res = _fit(r_session, tmp_path, "glmer_ci.csv", _frame(binary=True), kind="glmer", ok=False)
    tab = next(t for t in res.tables if t.name == "Predicted probabilities")
    assert all(r[tab.columns.index("ci_low")] is None and r[tab.columns.index("ci_high")] is None for r in tab.rows)
    assert all(r[tab.columns.index("conditional")] is not None for r in tab.rows)
    assert "a predictor or the time variable" in (tab.notes or "")


# ---- AUD20-03: the verifier's rounding bound and margins (synthetic covariance, conditioning by construction) -------
def _band(c, scale=1.0, t=1000.0):
    """One grid row x = (1, t) and V with x V x' = e t^2 and sum |x_j V_jk x_k| = 4 + e t^2, so c = (4 + e t^2) / e t^2;
    lo / hi from the verifier's own sum (identity link, eta 0), the variance scaled by `scale`."""
    from statistics import NormalDist

    e = 4.0 / ((c - 1) * t * t)
    V = [[1.0, -1.0 / t], [-1.0 / t, 1.0 / (t * t) + e]]
    x = [1.0, t]
    var = sum(x[j] * V[j][k] * x[k] for j in range(2) for k in range(2)) * scale
    z = NormalDist().inv_cdf(0.975)
    se = var ** 0.5
    from statexplore.analysis.covstruct import WALD_COND_MAX

    return {"conf": 0.95, "cond_max": WALD_COND_MAX}, [x], V, {"lo": [-z * se], "hi": [z * se]}


def _band_check(pd_, X, V, tr):
    bad: list[str] = []
    done: list[str] = []
    assert std._check_band(pd_, X, [0.0, 0.0], lambda v: v, dict(tr, V=V), bad, done)
    return bad, done


def test_aud20_03_rounding_bound_and_margins():
    from statexplore.analysis.covstruct import WALD_COND_MAX as C

    pd_, X, V, tr = _band(0.5 * C)
    assert _band_check(pd_, X, V, tr) == ([], [])                                  # drawn, well conditioned
    # a variance 2e-6 off is inside the rounding bound at c = 5e9 (2.7e-15 c ~ 1.3e-5) but 1e-6 off in lo / hi
    assert _band_check(*_band(0.5 * C, scale=1 + 2e-6))[0] == []                    # V08 (no bound), V12 (no between)
    assert _band_check(*_band(0.5 * C, scale=1 + 1e-2))[0]                          # V09 (bound x 1e6)
    pd_, X, V, tr = _band(0.7 * C)
    bad, _ = _band_check(pd_, X, V, {"lo": [None], "hi": [None]})
    assert any("missing although its Wald variance is well conditioned" in b for b in bad)   # V10 (margin 0.5)
    bad, _ = _band_check(*_band(2 * C))
    assert any("cannot be computed reliably" in b for b in bad)                    # V11 (margin x 10)
    bad, done = _band_check(_band(2 * C)[0], _band(2 * C)[1], _band(2 * C)[2], {"lo": [None], "hi": [None]})
    assert bad == [] and any("absence of the interval band at 1 of 1" in d for d in done)


# ---- AUD20-03: exact-name lookup of predictor levels; held level not found ------------------------------------------
def test_aud20_03_v16_alias_pattern_required():
    """Another column whose display name collides with g=b (not an alias + level) is not g's dummy."""
    pd_ = {"series_variable": "g", "series_levels": ["a", "b"]}
    raw = ["(Intercept)", "v003b", "zzzb"]
    xn = ["(Intercept)", "g=b", "g=b"]
    bad: list[str] = []
    tr = {"X_names_raw": raw, "series": ["a", "b"]}
    assert std._check_series(pd_, [[1, 0, 0], [1, 1, 0]], xn, tr, bad) and bad == []


def test_aud20_03_v17_v18_same_level_names_and_unfound_held_level(r_session, tmp_path):
    res = _fit(r_session, tmp_path, "ab.csv", _frame(glev=("a", "b"), hlev=("a", "b")), predictors=("g", "x", "h"))
    claimed = " ".join(_claimed(res))                                              # V17: g=b and h=b both end in b
    assert "series labels" in claimed and "held-at values" in claimed
    hi = res.values["plot_data"]["held_names"].index("h")
    old = copy.deepcopy(res)
    old.values["plot_data"]["held_levels"][hi] = ["a", "zz"]                       # V18: no design column for zz
    bad, done = std.verify_report(old)
    assert bad == [] and "NOT checked: the held-at values" in done
    assert not any("held-at values" in d for d in done if not d.startswith("NOT"))
