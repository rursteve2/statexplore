"""SIM13 (v1.6.0 workstream C, T02): interactive ICC / variance-components simulation.

A balanced subjects x raters design y_ij = mu + s_i + r_j + e_ij with s ~ N(0, var_subject), r ~ N(0, var_rater)
(random raters, redrawn per replicate) or fixed rater offsets, e ~ N(0, var_error). Each replicate computes the
McGraw & Wong ICC(A,1) (absolute agreement) and ICC(C,1) (consistency) from the ANOVA mean squares with their
intervals (approximate for agreement, exact F for consistency), so learners see:
  - agreement < consistency whenever raters differ systematically (rater variance / offsets),
  - the spread of the estimates and how often they are negative when the subject variance is small,
  - the empirical coverage of each interval against the known truth (Monte Carlo SE shown).
Registered in simulate.CATALOG / _RUNNERS (simulate.py imports this module) and through extensions/ws_agreement
SIM_IDS. Illustrative: the data are synthetic and the truths known only in the simulation.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

SIM_ID = "SIM13"


def mean_squares(Y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """MSR, MSC, MSE of a batch of n x k matrices (shape (B, n, k))."""
    B, n, k = Y.shape
    gm = Y.mean(axis=(1, 2), keepdims=True)
    rm = Y.mean(axis=2, keepdims=True)
    cm = Y.mean(axis=1, keepdims=True)
    msr = k * ((rm - gm) ** 2).sum(axis=(1, 2)) / (n - 1)
    msc = n * ((cm - gm) ** 2).sum(axis=(1, 2)) / (k - 1)
    mse = ((Y - rm - cm + gm) ** 2).sum(axis=(1, 2)) / ((n - 1) * (k - 1))
    return msr, msc, mse


def icc_a1(msr, msc, mse, n, k, conf):
    r1 = (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)
    a2 = (1 - conf) / 2
    with np.errstate(divide="ignore", invalid="ignore"):
        aa = k * r1 / (n * (1 - r1)); bb = 1 + k * r1 * (n - 1) / (n * (1 - r1))
        v = (aa * msc + bb * mse) ** 2 / ((aa * msc) ** 2 / (k - 1) + (bb * mse) ** 2 / ((n - 1) * (k - 1)))
        fs, fs2 = stats.f.ppf(1 - a2, n - 1, v), stats.f.ppf(1 - a2, v, n - 1)
        lo = n * (msr - fs * mse) / (fs * (k * msc + (k * n - k - n) * mse) + n * msr)
        hi = n * (fs2 * msr - mse) / (k * msc + (k * n - k - n) * mse + n * fs2 * msr)
    return r1, lo, hi


def icc_c1(msr, mse, n, k, conf):
    a2 = (1 - conf) / 2
    df2 = (n - 1) * (k - 1)
    f0 = msr / mse
    fl, fu = f0 / stats.f.ppf(1 - a2, n - 1, df2), f0 * stats.f.ppf(1 - a2, df2, n - 1)
    return (msr - mse) / (msr + (k - 1) * mse), (fl - 1) / (fl + k - 1), (fu - 1) / (fu + k - 1)


def spec():
    from .simulate import _REPS, SimSpec, _c

    return SimSpec(
        SIM_ID, "Intraclass correlation and variance components (agreement vs consistency)",
        "ICC(A,1) vs ICC(C,1), rater variance, negative estimates, interval coverage (McGraw & Wong 1996); used by the "
        "agreement lessons (method.A05, method.A06) and the Agreement workspace.",
        (_c("n", "Subjects", "int", 30, 3, 500), _c("k", "Raters", "int", 4, 2, 20),
         _c("var_subject", "Between-subject variance", "float", 4.0, 0.0, 100.0),
         _c("var_rater", "Rater variance (systematic rater differences)", "float", 0.25, 0.0, 100.0),
         _c("var_error", "Error variance", "float", 1.0, 0.0, 100.0, open_lo=True),
         _c("raters", "Raters", "choice", "random", choices=(("random", "Random (redrawn every replicate)"),
                                                            ("fixed", "Fixed offsets (same raters every replicate)"))),
         _c("conf", "Confidence level", "float", 0.95, 0.5, 0.999), _REPS),
        "Balanced complete subjects x raters; normal subject, rater and error effects; no subject x rater interaction.",
        "Illustrative: synthetic data with known variance components. Real reliability studies must declare the "
        "model, type, unit and rater universe before looking at the data; no universal cut-off applies.")


def run(p, rng, ctl):
    from .simulate import _blank, _hist, _mean_q, _payload, _prop_q, _vline

    n, k, vs, vr, ve, conf = p["n"], p["k"], p["var_subject"], p["var_rater"], p["var_error"], p["conf"]
    fixed = p["raters"] == "fixed"
    base = np.linspace(-1.0, 1.0, k)
    # fixed offsets: centred, scaled so that sum(o^2) / (k - 1) = var_rater (the McGraw & Wong theta^2 of fixed raters)
    offsets = base * math.sqrt(vr / (float((base ** 2).sum()) / (k - 1))) if fixed else None
    true_a = vs / (vs + vr + ve)
    true_c = vs / (vs + ve)
    ea, ec, la, ha, lc, hc = ([] for _ in range(6))
    for b in ctl.chunks():
        s = rng.normal(0.0, math.sqrt(vs), (b, n, 1))
        r = (np.broadcast_to(offsets, (b, 1, k)) if fixed else rng.normal(0.0, math.sqrt(vr), (b, 1, k)))
        Y = 10.0 + s + r + rng.normal(0.0, math.sqrt(ve), (b, n, k))
        msr, msc, mse = mean_squares(Y)
        a, lo, hi = icc_a1(msr, msc, mse, n, k, conf)
        c, clo, chi = icc_c1(msr, mse, n, k, conf)
        ea.append(a); la.append(lo); ha.append(hi); ec.append(c); lc.append(clo); hc.append(chi)
    ea, la, ha, ec, lc, hc = (np.concatenate(x) for x in (ea, la, ha, ec, lc, hc))
    ok_a = np.isfinite(la) & np.isfinite(ha)
    res = _blank()
    res.reps_completed = len(ea)
    res.failures = int((~ok_a).sum())
    if res.failures:
        res.failure_notes.append(f"{res.failures} replicate(s) without a computable agreement interval (estimate 1 "
                                 "or a degenerate mean square); excluded from the agreement coverage, counted.")
    res.one_sample = {"icc_agreement": float(ea[0]), "icc_consistency": float(ec[0]),
                      "agreement_lower": float(la[0]), "agreement_upper": float(ha[0])}
    res.empirical = {"mean_icc_agreement": _mean_q(ea), "mean_icc_consistency": _mean_q(ec),
                     "coverage_agreement": _prop_q((la[ok_a] <= true_a) & (true_a <= ha[ok_a])),
                     "coverage_consistency": _prop_q((lc <= true_c) & (true_c <= hc)),
                     "share_negative_agreement": _prop_q(ea < 0)}
    res.reference = {"true_icc_agreement": {"value": true_a, "kind": "known truth (simulation only)"},
                     "true_icc_consistency": {"value": true_c, "kind": "known truth (simulation only)"},
                     "nominal_coverage": {"value": conf, "kind": "nominal (agreement interval approximate)"}}
    res.labels = {"mean_icc_agreement": "Mean ICC(A,1)", "mean_icc_consistency": "Mean ICC(C,1)",
                  "coverage_agreement": "Coverage of the ICC(A,1) interval",
                  "coverage_consistency": "Coverage of the ICC(C,1) interval",
                  "share_negative_agreement": "Share of negative ICC(A,1) estimates"}
    if fixed:
        res.notes.append("Fixed raters: the rater 'variance' is the McGraw & Wong theta^2 of the fixed offsets; the "
                         "absolute-agreement truth then refers to these raters only.")
    res.payload = _payload(f"ICC(A,1) and ICC(C,1) over {len(ea):,} simulated studies (n = {n}, k = {k})", "ICC",
                           [_hist(ea, label="ICC(A,1) estimates"), _hist(ec, label="ICC(C,1) estimates"),
                            _vline(true_a, "true ICC(A,1)"), _vline(true_c, "true ICC(C,1)")],
                           f"Histograms of {len(ea):,} ICC estimates; true agreement {true_a:.3f}, true consistency "
                           f"{true_c:.3f}.")
    return res


def draws(p) -> int:
    return p["reps"] * (p["n"] * (p["k"] + 1) + p["k"])
