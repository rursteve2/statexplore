"""v1.6.0 integration (ifix): A08 repeated-measures Bland-Altman MOVER interval (OWN-160-16).

Pinned in tests/fixtures/v160/PF110_icc_ba/mc/PROTOCOL.md amendment 2 (committed before the code). Oracles:
  - `mover_numpy`: an explicit numpy / scipy implementation of the pinned formulas written from the protocol text
    (not from the production R);
  - balanced designs: Zou's (2013) own formulation in terms of the subject-mean variance (s2_dbar, df n - 1) and
    (1 - 1/m) MSW (df N - n), computed from the subject means directly (a different algebraic route);
  - the boundary case: the exact chi-square interval of MSW;
  - MC-A08-MOVER: the committed raw replicate file is re-scored here against the predeclared criterion.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from statexplore.analysis import agreement as AG
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

P110 = Path(__file__).parent / "fixtures" / "v160" / "PF110_icc_ba"
MC = P110 / "mc"
V = {"id": ["subject"], "method_a": ["A"], "method_b": ["B"]}
Z = stats.norm.ppf(0.975)


def _load(path):
    ds = import_file(path)
    for c in ("A", "B"):
        ds.set_variable_field(c, "measure", "continuous")
    return ds


def _run(sess, ds, opts):
    res, _ = AG.run(sess, ds, "agree_ba_repeated", V, {"future_target": "single", **opts})
    assert res.status in (Status.OK, Status.WARNING), res.messages
    return res


def mover_numpy(groups, conf=0.95, level=0.95):
    """Pinned formulas (PROTOCOL.md amendment 2), explicit loops."""
    a = 1 - conf
    z = stats.norm.ppf((1 + level) / 2)
    n = len(groups)
    m = [len(g) for g in groups]
    N = sum(m)
    allv = np.concatenate(groups)
    gm = allv.mean()
    msb = sum(len(g) * (g.mean() - gm) ** 2 for g in groups) / (n - 1)
    msw = sum(((g - g.mean()) ** 2).sum() for g in groups) / (N - n)
    lam = (N * N - sum(x * x for x in m)) / ((n - 1) * N)
    sb = (msb - msw) / lam
    sbp = max(sb, 0.0)
    se = math.sqrt(sbp * sum(x * x for x in m) / N ** 2 + msw / N)
    tq = stats.t.ppf(1 - a / 2, n - 1)
    lb, ub = gm - tq * se, gm + tq * se
    if sb >= 0:
        t1, t2 = msb / lam, (1 - 1 / lam) * msw
        v = t1 + t2
        lv = v - math.hypot(t1 * (1 - (n - 1) / stats.chi2.ppf(1 - a / 2, n - 1)),
                            t2 * (1 - (N - n) / stats.chi2.ppf(1 - a / 2, N - n)))
        uv = v + math.hypot(t1 * ((n - 1) / stats.chi2.ppf(a / 2, n - 1) - 1),
                            t2 * ((N - n) / stats.chi2.ppf(a / 2, N - n) - 1))
    else:
        v = msw
        lv, uv = (N - n) * msw / stats.chi2.ppf(1 - a / 2, N - n), (N - n) * msw / stats.chi2.ppf(a / 2, N - n)
    s, ls, us = math.sqrt(v), math.sqrt(max(lv, 0)), math.sqrt(uv)
    lo, up = gm - z * s, gm + z * s
    return {"bias": gm, "sd": s, "lower": lo, "upper": up,
            "ci": [[lb, lo - math.hypot(gm - lb, z * (us - s)), up - math.hypot(gm - lb, z * (s - ls))],
                   [ub, lo + math.hypot(ub - gm, z * (s - ls)), up + math.hypot(ub - gm, z * (us - s))]],
            "sigma2_ci": (lv, uv), "boundary": sb < 0}


def _groups(path):
    d = pd.read_csv(path)
    d["d"] = d.B - d.A
    return [d.d[d.subject == s].to_numpy() for s in sorted(d.subject.unique(), key=str)]


def cf(a, o, k=1e-10):
    return a is not None and abs(a - o) <= k * max(1.0, abs(o))


def test_A08_mover_is_the_default_interval_for_true_varies(r_session):
    """RED on dev/v160 884d4d4 (default interval = uncalibrated cluster bootstrap), GREEN after OWN-160-16."""
    spec = AG.BY_KEY["agree_ba_repeated"]
    assert {o.key: o.default for o in spec.options}["interval"] == "mover"
    res = _run(r_session, _load(P110 / "ba_replicates.csv"), {"seed": 4})
    ag = res.values["agreement"]
    assert ag["interval_method"] == "mover" and not ag["withheld"]
    assert "MOVER (Zou 2013" in res.tables[0].notes and "Calibrated (MC-A08-MOVER)" in res.tables[0].notes


def test_A08_mover_matches_numpy_oracle_unbalanced(r_session):
    res = _run(r_session, _load(P110 / "ba_replicates.csv"), {"method": "true_varies"})
    ag = res.values["agreement"]
    o = mover_numpy(_groups(P110 / "ba_replicates.csv"))
    for k in ("bias", "sd", "lower", "upper"):
        assert cf(ag[k], o[k]), k
    for i in range(2):
        for j in range(3):
            assert cf(ag["ci"][i][j], o["ci"][i][j]), (i, j, ag["ci"][i][j], o["ci"][i][j])
    t = [dict(zip(res.tables[0].columns, r)) for r in res.tables[0].rows]
    assert [r["ci_low"] for r in t] == [ag["ci"][0][j] for j in range(3)]
    # each interval brackets its estimate; limit intervals are wider than the bias interval
    for j, k in enumerate(("bias", "lower", "upper")):
        assert ag["ci"][0][j] < ag[k] < ag["ci"][1][j]
    assert ag["ci"][1][2] - ag["ci"][0][2] > ag["ci"][1][0] - ag["ci"][0][0]


def test_A08_mover_level_and_conf_options(r_session, tmp_path):
    res = _run(r_session, _load(P110 / "ba_replicates.csv"), {"loa_level": 0.9, "conf": 0.9})
    o = mover_numpy(_groups(P110 / "ba_replicates.csv"), conf=0.9, level=0.9)
    ag = res.values["agreement"]
    assert all(cf(ag["ci"][i][j], o["ci"][i][j]) for i in range(2) for j in range(3))


def test_A08_mover_balanced_equals_zou_subject_mean_formulation(r_session, tmp_path):
    """Balanced (m = 3): the pinned interval equals Zou's (2013) formulation from the subject means s2_dbar (df n - 1)
    and (1 - 1/m) MSW (df N - n), bias interval mean -/+ t s_dbar / sqrt(n) -- a different algebraic route."""
    g = np.random.default_rng(160815)
    rows = []
    for i in range(15):
        b = g.normal(0, 1.2)
        for r in range(3):
            a = g.normal(80, 6)
            rows.append({"subject": i + 1, "A": round(a, 3), "B": round(a + 0.7 + b + g.normal(0, 1.0), 3)})
    p = tmp_path / "bal.csv"
    pd.DataFrame(rows).to_csv(p, index=False)
    res = _run(r_session, _load(p), {})
    ag = res.values["agreement"]
    grp = _groups(p)
    n, m = len(grp), 3
    N = n * m
    dbar = np.array([x.mean() for x in grp])
    s2m = dbar.var(ddof=1)
    sw2 = sum(((x - x.mean()) ** 2).sum() for x in grp) / (N - n)
    assert s2m - sw2 / m >= 0                                       # not the boundary case
    mu, sd2 = dbar.mean(), s2m + (1 - 1 / m) * sw2
    tq = stats.t.ppf(0.975, n - 1)
    lb, ub = mu - tq * math.sqrt(s2m / n), mu + tq * math.sqrt(s2m / n)
    c1, c2 = (1 - 1 / m) * sw2, s2m
    lv = sd2 - math.sqrt((c2 - (n - 1) * c2 / stats.chi2.ppf(.975, n - 1)) ** 2 + (c1 - (N - n) * c1 / stats.chi2.ppf(.975, N - n)) ** 2)
    uv = sd2 + math.sqrt(((n - 1) * c2 / stats.chi2.ppf(.025, n - 1) - c2) ** 2 + ((N - n) * c1 / stats.chi2.ppf(.025, N - n) - c1) ** 2)
    s, ls, us = math.sqrt(sd2), math.sqrt(lv), math.sqrt(uv)
    up = mu + Z * s
    want_up = (up - math.sqrt((mu - lb) ** 2 + Z ** 2 * (s - ls) ** 2), up + math.sqrt((ub - mu) ** 2 + Z ** 2 * (us - s) ** 2))
    assert cf(ag["bias"], mu) and cf(ag["sd"], s)
    assert cf(ag["ci"][0][0], lb) and cf(ag["ci"][1][0], ub)
    assert cf(ag["ci"][0][2], want_up[0]) and cf(ag["ci"][1][2], want_up[1])


def test_A08_mover_boundary_uses_exact_chisquare_of_msw(r_session, tmp_path):
    rows_ = [{"subject": s, "A": 10.0 + s, "B": 10.0 + s + d} for s in range(1, 6) for d in (-1.0, 1.0, 0.0)]
    p = tmp_path / "neg_comp.csv"
    pd.DataFrame(rows_).to_csv(p, index=False)
    res = _run(r_session, _load(p), {})
    ag = res.values["agreement"]
    assert "a08.ba.negative_component" in res.values["agreement_flags"]
    o = mover_numpy(_groups(p))
    assert o["boundary"]
    assert cf(o["sigma2_ci"][0], 10 * 1.0 / stats.chi2.ppf(.975, 10)) and cf(o["sigma2_ci"][1], 10 / stats.chi2.ppf(.025, 10))
    assert all(cf(ag["ci"][i][j], o["ci"][i][j]) for i in range(2) for j in range(3))


def test_A08_mover_undefined_without_replicates_is_withheld_with_flag(r_session, tmp_path):
    p = tmp_path / "single.csv"
    pd.DataFrame({"subject": range(1, 9), "A": [10, 12, 11, 13, 9, 10, 14, 12.0],
                  "B": [10.5, 12.2, 11.9, 13.1, 9.8, 10.1, 15, 12.3]}).to_csv(p, index=False)
    res, _ = AG.run(r_session, _load(p), "agree_ba_repeated", V, {"future_target": "single"})
    ag = res.values.get("agreement") or {}
    if res.status in (Status.OK, Status.WARNING):     # N - n = 0: MSW undefined
        assert "a08.mover.undefined" in res.values["agreement_flags"]
        assert ag["withheld"] and all(x is None for x in ag["ci"][0])
    else:
        assert res.status in (Status.FAILED, Status.INVALID)


@pytest.mark.parametrize("method", ["true_constant", "lmm"])
def test_A08_mover_not_offered_for_uncalibrated_methods(r_session, method):
    res = _run(r_session, _load(P110 / "ba_replicates.csv"), {"method": method})
    ag = res.values["agreement"]
    assert "a08.mover.unverified_method" in res.values["agreement_flags"]
    assert ag["withheld"] and ag["interval_method"] == "withheld"
    assert all(x is None for x in ag["ci"][0]) and all(x is None for x in ag["ci"][1])
    assert all(r[2] is None and r[3] is None for r in res.tables[0].rows)


def test_A08_cluster_bootstrap_still_selectable_and_labelled_uncalibrated(r_session):
    res = _run(r_session, _load(P110 / "ba_replicates.csv"), {"interval": "cluster_bootstrap", "boot_b": 200, "seed": 4})
    ag = res.values["agreement"]
    assert ag["interval_method"] == "cluster_bootstrap"
    assert "a08.ci.bootstrap_uncalibrated" in res.values["agreement_flags"]
    assert "NOT CALIBRATED" in res.tables[0].notes


def test_A08_flags_have_reason_and_alternative():
    for rid in ("a08.ci.bootstrap_uncalibrated", "a08.mover.unverified_method", "a08.mover.undefined"):
        r = AG.REFUSALS[rid]
        assert r.kind == "flag" and r.reason and r.alternative


@pytest.mark.r
def test_T04_A08_mover_education_code_agrees_in_fresh_R(r_session, tmp_path):
    from tests.test_v160_agree_integration import CF, _close, _fresh

    ds = _load(P110 / "ba_replicates.csv")
    res = _run(r_session, ds, {"seed": 6})
    got = _fresh(res, ds, {"e": "est", "c": "ci"}, tmp_path)
    ag = res.values["agreement"]
    assert _close(got["e"], [ag["bias"], ag["lower"], ag["upper"]], CF)
    assert _close(got["c"], [x for pair in zip(ag["ci"][0], ag["ci"][1]) for x in pair], CF)


# ------------------------------------------------------------------------------------------------ MC-A08-MOVER evidence

MC_CSV = MC / "full_a08_mover.csv"


@pytest.mark.skipif(not MC_CSV.exists(), reason="MC-A08-MOVER raw output not committed yet")
def test_A08_MC_mover_calibration_rescored_from_raw_output():
    """Re-scores the committed raw replicates against the predeclared criterion (PROTOCOL.md amendment 2) and checks
    the shipped default follows the verdict."""
    with open(MC_CSV, newline="") as f:
        rows = list(csv.DictReader(f))
    assert sorted(int(r["rep"]) for r in rows) == list(range(2000))
    tu, tl = 1 + Z * math.sqrt(1.62), 1 - Z * math.sqrt(1.62)
    ok = []
    for q, truth in (("upper", tu), ("lower", tl)):
        rep = [r for r in rows if r[q + "_lo"] not in ("", "None")]
        cov = [float(r[q + "_lo"]) <= truth <= float(r[q + "_hi"]) for r in rep]
        assert [int(r[q + "_cov"]) for r in rep] == [int(c) for c in cov]
        c = sum(cov) / len(cov)
        ok.append(abs(c - 0.95) <= 3 * math.sqrt(0.95 * 0.05 / len(cov)) and 2000 - len(rep) <= 100)
    assert all(r["interval_method"] == "mover" for r in rows)
    passed = all(ok)
    default = {o.key: o.default for o in AG.BY_KEY["agree_ba_repeated"].options}["interval"]
    assert passed == (default == "mover")
