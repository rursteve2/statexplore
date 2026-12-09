"""Beta.2 statistical coverage, directive section 6, C42 multinomial logistic (nnet::multinom through run_analysis):
positive model / category orientation / probabilities / intervals against the archived PF024 reference and a fresh-R
tightly converged MLE; adverse controls for the registry's declared refusals (singular information matrix, fewer than
three categories, unobserved reference) and warnings (sparse category, separation); and the measured finding
B2-STAT-D03 (nnet's relative-tolerance stop reports convergence for an estimate that is not the MLE when predictors
are on very different scales) -- Beta.2: owner decision, strict xfail; Beta.3 (request decision 2): corrected by
multinomial fitting rule 2 (analysis/multinom_rule.py) and the xfail converted into a regression test against an
independent reference (tests/b3_d03_ref.py; more in tests/test_b3_d03.py).

Tolerance: PF024 multinomial keys atol 2e-6 / rtol 2e-4 (Permanent Fixtures v0.16.0, PF019_031/expected.csv; the
same tolerance used by tests/test_w1_02_stats.py::test_c42_multinomial_typed_against_pf024_and_reference_orientation),
probabilities rel 5e-4 (same test).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from b2_stat_util import check, control, fit, load, record, rjson, rpath, runtime, sha256, table
from statexplore.core.typed_result import TypedResultError, typed_record
from w103_util import pf_keys, pinned

pytestmark = pytest.mark.r

PF24_SRC = "PF024 multi.* atol 2e-6 / rtol 2e-4 (PF019_031/expected.csv, PF v0.16.0)"
TIGHT = ("fresh R nnet::multinom(maxit = 5000, reltol = 1e-14, Hess = TRUE): the PF024 reference control tightened "
         "(PF024 used maxit = 2000, reltol = 1e-12)")


def _sx001(tmp_path):
    d = pd.read_csv(pinned("PF019_031/SX001_Independent_Groups.csv"))
    d["age10"] = (d.Age - 50) / 10                      # PF024's own transformation of the archived input
    ds, path = load(tmp_path, d, "sx001.csv", {"Stress": "continuous", "age10": "continuous", "Age": "continuous",
                                                "Score": "continuous", "Group": "nominal"})
    return ds, path, d


def _tight(path, formula: str, ref: str, tmp_path, grid: str = "") -> dict:
    return rjson("library(nnet)\n"
                 f"a <- read.csv('{rpath(path)}'); a$Group <- relevel(factor(a$Group), '{ref}')\n"
                 f"m <- multinom({formula}, a, trace = FALSE, maxit = 5000, reltol = 1e-14, Hess = TRUE)\n"
                 "cf <- coef(m); se <- matrix(sqrt(diag(solve(m$Hessian))), nrow = nrow(cf), byrow = TRUE)\n"
                 "out <- list(cats = rownames(cf), terms = colnames(cf), B = as.vector(t(cf)), se = as.vector(t(se)),\n"
                 "  conv = m$convergence, dev = m$deviance, ver = paste(R.version.string, 'nnet', packageVersion('nnet')))",
                 tmp_path, "mn.R")


def test_c42_positive_pf024_tight_mle_orientation_probabilities(r_session, tmp_path, request):
    keys = pf_keys("PF019_031/expected.csv", "PF024", "multi.")
    ds, path, d = _sx001(tmp_path)
    res = fit(r_session, ds, "multinom_reg", {}, dependent="Group", predictors=["Stress", "age10"])
    rec = typed_record(res)
    common = dict(fixture="PF019_031/SX001_Independent_Groups.csv (+ PF024 age10)", fixture_sha256=sha256(path),
                  options="Group ~ Stress + age10, reference Control (first category)", rt=runtime(res),
                  node=request.node.nodeid)
    co = table(res, "Coefficients (baseline-category logits)")
    tight = _tight(path, "Group ~ Stress + age10", "Control", tmp_path)
    i = 0
    for cat in ("Education", "Simulation"):
        for term in ("(Intercept)", "Stress", "age10"):
            i += 1
            row = co[(co.comparison_category == cat) & (co.term == term)].iloc[0]
            v, atol, rtol = keys[f"multi.coef.{i}"]
            check("C42", f"B {cat}:{term} (PF024)", row["B"], v, atol=atol, rtol=rtol, tol_source=PF24_SRC,
                  oracle="archived PF024 nnet::multinom(maxit 2000, reltol 1e-12)", **common)
            j = tight["cats"].index(cat) * len(tight["terms"]) + tight["terms"].index(term)
            check("C42", f"B {cat}:{term} (tight MLE)", row["B"], tight["B"][j], atol=2e-6, rtol=2e-4,
                  tol_source=PF24_SRC, oracle=f"{TIGHT} [{tight['ver']}]", **common)
            check("C42", f"SE {cat}:{term} (tight MLE)", row["se"], tight["se"][j], atol=2e-6, rtol=2e-4,
                  tol_source=PF24_SRC, oracle=f"{TIGHT} [{tight['ver']}]", **common)
            z = 1.959963984540054
            check("C42", f"RRR CI low {cat}:{term}", row["ci_low"], float(np.exp(row["B"] - z * row["se"])),
                  rtol=1e-12, tol_source="exact definition (Wald on log scale, exponentiated): rel 1e-12 as "
                  "test_w1_02_stats (transformed estimate)", oracle="own exp(B - z SE) of the app's B / SE", **common)
            control("C42", f"reference orientation {cat}:{term}", row["reference_category"] == "Control",
                    expected="Control", observed=row["reference_category"], oracle="explicit reference",
                    kind="positive", **common)
    pr = table(res, "Predicted category probabilities")
    s = pr[[c for c in pr.columns if c.startswith("P_")]].sum(axis=1)
    check("C42", "probabilities sum to 1 (max deviation)", float((s - 1).abs().max()), 0.0, atol=1e-12,
          tol_source="1e-12 absolute (double precision; contract 'probabilities sum to 1')", oracle="definition",
          **common)
    for cat, v, atol, rtol in (("ic.1", *keys["multi.ic.1"]),):
        check("C42", "logLik", rec["fit"]["metrics"]["logLik"], v, atol=atol, rtol=rtol, tol_source=PF24_SRC,
              oracle="archived PF024", **common)
    fit_row = table(res, "Model fit").iloc[0]
    control("C42", "converged flag", bool(fit_row["converged"]), expected="True", observed=str(fit_row["converged"]),
            oracle="nnet convergence code", kind="positive", **common)
    res2 = fit(r_session, ds, "multinom_reg", {"reference": "Education"}, dependent="Group",
               predictors=["Stress", "age10"])
    co2 = table(res2, "Coefficients (baseline-category logits)")
    tight2 = _tight(path, "Group ~ Stress + age10", "Education", tmp_path)
    row = co2[(co2.comparison_category == "Control") & (co2.term == "Stress")].iloc[0]
    j = tight2["cats"].index("Control") * len(tight2["terms"]) + tight2["terms"].index("Stress")
    check("C42", "reference switch: B Control:Stress vs Education", row["B"], tight2["B"][j], atol=2e-6, rtol=2e-4,
          tol_source=PF24_SRC, oracle=f"{TIGHT}, relevel 'Education'",
          **dict(common, options="Group ~ Stress + age10, reference Education", rt=runtime(res2)))


def _syn(n=120, seed=4):
    rng = np.random.default_rng(seed)
    return rng, pd.DataFrame({"x": rng.normal(size=n)})


def test_c42_adverse_singular_sparse_separation_categories(r_session, tmp_path, request):
    rng, d = _syn(40)
    cases = []
    d1 = d.assign(x2=2 * d.x, y=rng.choice(list("abc"), len(d)))
    ds, p = load(tmp_path, d1, "col.csv", {"x": "continuous", "x2": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["x", "x2"])
    rec = typed_record(res)
    control("C42", "singular information matrix refused (collinear predictors)", res.status.value == "failed"
            and "information matrix is singular" in res.messages[0] and rec["status"] == "nonestimable"
            and not rec["effects"], expected="failed; 'information matrix is singular'; typed nonestimable, no effects",
            observed=f"{res.status.value}; {res.messages[0][:80]}; typed {rec['status']}", oracle="CON-C42 limitation",
            fixture="synthetic n=40, x2 = 2x", fixture_sha256=sha256(p), options="y ~ x + x2", rt=runtime(res),
            node=request.node.nodeid)
    y = rng.choice(["a", "b"], len(d)).tolist()
    y[0] = "c"
    ds, p = load(tmp_path, d.assign(y=y), "sparse.csv", {"x": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["x"])
    control("C42", "sparse category (1 row): warned, not silent", res.status.value == "warning"
            and any("smallest outcome category has only 1 rows" in m for m in res.messages),
            expected="warning 'smallest outcome category has only 1 rows'", observed=f"{res.status.value} {res.messages}",
            oracle="builder check", fixture="synthetic n=40, one row in category c", fixture_sha256=sha256(p),
            options="y ~ x", rt=runtime(res), node=request.node.nodeid)
    xs = np.r_[rng.normal(-5, .3, 10), rng.normal(0, .3, 10), rng.normal(5, .3, 10)]
    ds, p = load(tmp_path, pd.DataFrame({"x": xs, "y": ["a"] * 10 + ["b"] * 10 + ["c"] * 10}), "sep.csv",
                 {"x": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["x"])
    try:
        typed = typed_record(res)["status"]
    except TypedResultError as e:
        typed = f"no typed record ({e})"
    control("C42", "complete separation: flagged (very large SE), never presented as an ordinary fit",
            res.status.value == "warning" and any("possible separation" in m for m in res.messages),
            expected="warning 'possible separation'", observed=f"{res.status.value}; {res.messages}; typed: {typed}",
            oracle="builder check (SE > 50)", fixture="synthetic perfectly separated x (3 x 10 rows)",
            fixture_sha256=sha256(p), options="y ~ x", rt=runtime(res), node=request.node.nodeid,
            note="estimates of a separated fit are shown with the warning; the MLE does not exist (see WS_STAT_NOTES)")
    ds, p = load(tmp_path, d.assign(y=rng.choice(["a", "b"], len(d))), "two.csv", {"x": "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=["x"])
    control("C42", "two categories refused (invalid)", res.status.value in ("invalid", "failed")
            and "at least three observed categories" in res.messages[0] and typed_record(res)["status"] == "invalid",
            expected="invalid 'at least three observed categories'", observed=f"{res.status.value} {res.messages}",
            oracle="builder guard", fixture="synthetic binary y", fixture_sha256=sha256(p), options="y ~ x",
            rt=runtime(res), node=request.node.nodeid)


def _scaled_pair(kind: str, n=300, seed=8):
    """Two predictors on different scales. 'age_income': age (years) and income (currency units), ratio ~10^3 --
    measured, negligible effect. 'cost_rate': a cost in currency units (SD 100) and a rate (SD 0.01), ratio 10^4 --
    the configuration where nnet's relative-tolerance stop is far from the MLE."""
    rng = np.random.default_rng(seed)
    if kind == "age_income":
        a, b = rng.normal(45, 12, n), rng.normal(50000, 20000, n)
        za, zb = (a - 45) / 12, (b - 50000) / 20000
        cols = ("age", "income")
    else:
        za, zb = rng.normal(size=n), rng.normal(size=n)
        a, b = 100 * za, 0.01 * zb
        cols = ("cost", "rate")
    e1, e2 = 0.8 * za - 0.5 * zb, -0.6 * za + 0.9 * zb
    P = np.c_[np.ones(n), np.exp(e1), np.exp(e2)]
    P /= P.sum(1, keepdims=True)
    y = [rng.choice(["a", "b", "c"], p=p) for p in P]
    return pd.DataFrame({cols[0]: a, cols[1]: b, "y": y}), cols


def _d03(r_session, tmp_path, request, kind, independent=False):
    d, cols = _scaled_pair(kind)
    ds, path = load(tmp_path, d, f"{kind}.csv", {cols[0]: "continuous", cols[1]: "continuous", "y": "nominal"})
    res = fit(r_session, ds, "multinom_reg", {}, dependent="y", predictors=list(cols))
    co = table(res, "Coefficients (baseline-category logits)")
    o = rjson("library(nnet)\n"
              f"a <- read.csv('{rpath(path)}'); a$y <- relevel(factor(a$y), 'a')\n"
              f"m <- multinom(y ~ {cols[0]} + {cols[1]}, a, trace = FALSE, maxit = 5000, reltol = 1e-14, Hess = TRUE)\n"
              "cf <- coef(m); se <- matrix(sqrt(diag(solve(m$Hessian))), nrow = 2, byrow = TRUE)\n"
              "out <- list(B = as.vector(t(cf)), se = as.vector(t(se)), dev = m$deviance,\n"
              "  ver = paste(R.version.string, 'nnet', packageVersion('nnet')))", tmp_path, f"{kind}.R")
    if independent:          # Beta.3: the independent centred / scaled Newton reference (not nnet, not the app)
        from b3_d03_ref import codes, design, mle

        X, _, _ = design(d, [(cols[0],), (cols[1],)])
        ref = mle(X, codes(d["y"], ["a", "b", "c"]), 3)
        o = {**o, "B": list(ref["B"].ravel()), "se": list(ref["se"].ravel()), "dev": ref["deviance"],
             "ver": "numpy Newton-Raphson on centred / scaled columns, decrement < 1e-12 (tests/b3_d03_ref.py)"}
    fit_row = table(res, "Model fit").iloc[0]
    common = dict(fixture=f"synthetic n=300, {kind} (seed 8)", fixture_sha256=sha256(path),
                  options=f"y ~ {cols[0]} + {cols[1]}, reference a", rt=runtime(res), node=request.node.nodeid)
    control("B2-STAT-D03", f"{kind}: app reports converged", bool(fit_row["converged"]), expected="True (nnet code 0)",
            observed=str(fit_row["converged"]), oracle="nnet convergence code", kind="measurement",
            note=f"deviance app {float(fit_row['deviance'])!r} vs MLE {o['dev']!r}", **common)
    bad = []
    for k, (_, r) in enumerate(co.iterrows()):
        z = abs(r["B"] - o["B"][k]) / o["se"][k]
        ok = abs(r["B"] - o["B"][k]) <= 2e-6 + 2e-4 * abs(o["B"][k])
        bad.append(not ok)
        record(requirement="B2-STAT-D03", quantity=f"{kind}: B {r['comparison_category']}:{r['term']} vs MLE "
               f"(|dB|/SE = {z:.3g}; rel {abs(r['B'] - o['B'][k]) / abs(o['B'][k]):.3g})", kind="measurement",
               fixture=common["fixture"], fixture_sha256=common["fixture_sha256"], options=common["options"],
               oracle=f"{TIGHT} [{o['ver']}]", rtol=2e-4, atol=2e-6, tolerance_source=PF24_SRC, expected=o["B"][k],
               observed=r["B"], runtime=common["rt"], seed="8", node=common["node"],
               outcome="pass" if ok else "FAIL", note="measurement for owner decision B2-STAT-D03")
    return bad


def test_b2_stat_d03_measured_impact_realistic_scales(r_session, tmp_path, request):
    """Measurement only (recorded for the owner decision): age + income, scale ratio ~10^3."""
    _d03(r_session, tmp_path, request, "age_income")


def test_b2_stat_d03_ill_scaled_predictors_estimate_is_not_the_mle(r_session, tmp_path, request):
    """Beta.2: strict xfail (6 of 6 coefficients outside the PF024 tolerance; red output kept, see
    docs/v1.4.0-beta.3/WS_D03_NOTES.md). Beta.3: a genuine regression pass -- every coefficient within the UNCHANGED
    PF024 tolerance of the independent reference MLE, and the fit reported converged. (Node id kept for traceability;
    the name records the defect it guards against.)"""
    bad = _d03(r_session, tmp_path, request, "cost_rate", independent=True)
    assert not any(bad), f"{sum(bad)} of {len(bad)} coefficients outside the PF024 tolerance of the MLE"
    bad = _d03(r_session, tmp_path, request, "cost_rate")          # and the fresh-R nnet reltol 1e-14 oracle
    assert not any(bad), f"{sum(bad)} of {len(bad)} coefficients outside the PF024 tolerance of the tight nnet fit"
