"""v1.9.0 E01-E04 (Fine-Gray, rows (start, stop], late entry, accelerated failure time) against independent values
(tests/fixtures/v190/extensions: numpy only, written before this code was compared), and the refusals. Tolerances fixed
beforehand: 1e-10 for direct formulas, 1e-6 x max(1, |reference|) for fitted values."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm
from test_v190_survival import SPEC, data, run, table

from statexplore.analysis.framework import AnalysisInputError, run_analysis

FX = Path(__file__).parent / "fixtures" / "v190"
REF = json.loads((FX / "extensions" / "expected.json").read_text(encoding="utf-8"))
ONE = {"event": 1, "censored": 0, "competing": None}


def near(a, b, tol=1e-10):
    a, b = np.array([np.nan if x is None else x for x in np.atleast_1d(a)], float), np.array([np.nan if x is None else x for x in np.atleast_1d(b)], float)
    assert a.shape == b.shape and (np.isnan(a) == np.isnan(b)).all(), (a, b)
    assert np.nanmax(np.abs(a - b) / np.maximum(1, np.abs(b)), initial=0) <= tol, (a, b)


def load(tmp_path, name, cat, folder="extensions", drop=()):
    return data(tmp_path, pd.read_csv(FX / folder / f"{name}.csv").drop(columns=list(drop)), cat)


def coefs(t, ref, cols):
    for col, k in cols.items():
        near(t[col], [c[k] for c in ref["coefficients"].values()], 1e-6)


# ---- Fine-Gray ------------------------------------------------------------------------------------------------------

@pytest.mark.r
@pytest.mark.parametrize("key,preds,extra", [
    ("cohort_group", ["group"], {}), ("cohort_group_age_unit", ["group", "age", "unit"], {}),
    ("cohort_group_age_unit__censoring_by_group", ["group", "age", "unit"], {"censor_group": "group"})])
def test_E01_fine_gray(r_session, tmp_path, key, preds, extra):
    ds = load(tmp_path, "cohort", ("status", "group", "unit"), "survival")
    r, _ = run(r_session, ds, "surv_fg", predictors=preds, id="id", **extra)
    ref = REF["fine_gray"]["models"][f"{key}__breslow"]
    coefs(table(r, "Coefficients"), ref, {"B": "coef", "robust_se": "se", "z": "z", "p": "p", "ci_low": "lower", "ci_high": "upper",
                                          "subdistribution_hr": "subdistribution_hazard_ratio", "shr_ci_low": "shr_lower", "shr_ci_high": "shr_upper"})
    w = table(r, "Overall test").iloc[0]
    near([w.chi2, w.p], [ref["robust_wald"]["chi_square"], ref["robust_wald"]["p"]], 1e-6)
    f = table(r, "Model fit").iloc[0]
    assert (f.n, f.events, f.competing_events, f.censored) == (ref["n"], ref["events"], ref["competing"], ref["censored"])


@pytest.mark.r
def test_E01_rows_have_no_gap_and_equal_the_engine_without_censoring_groups(r_session, tmp_path):
    """survival::finegray 3.8-12 leaves gaps with censoring groups; without them its numbers must equal ours."""
    c = pd.read_csv(FX / "survival" / "cohort.csv")
    c.to_csv(tmp_path / "c.csv", index=False)
    from statexplore.analysis.survival_ext import _WEIGHTS

    out = r_session.worker.run(f"""{_WEIGHTS}
d <- read.csv("{(tmp_path / 'c.csv').as_posix()}"); d$m <- factor(d$status, 0:2, c("c", "e", "k")); d$id <- seq_len(nrow(d))
w <- survival::finegray(survival::Surv(day, m) ~ ., data = d, etype = "e", id = id)
f <- survival::coxph(survival::Surv(fgstart, fgstop, fgstatus) ~ group + age, data = w, weights = fgwt, cluster = id, ties = "breslow")
x <- sx_fg_rows(d$day, d$status, rep("a", nrow(d))); names(x)[4] <- "hit"; z <- cbind(d[x$row, ], x)
g <- survival::coxph(survival::Surv(start, stop, hit) ~ group + age, data = z, weights = weight, cluster = row, ties = "breslow")
y <- sx_fg_rows(d$day, d$status, d$group); y <- y[order(y$row, y$start), ]
gap <- any(y$row[-1] == y$row[-nrow(y)] & y$start[-1] != y$stop[-nrow(y)])
sx_result <- list(a = c(coef(f), sqrt(diag(vcov(f)))), b = c(coef(g), sqrt(diag(vcov(g)))), gap = gap)""", packages=["survival"], isolate=True).result
    near(out["a"], out["b"], 1e-9)
    assert out["gap"] is False


@pytest.mark.r
def test_E01_without_predictor_effect_the_curve_is_the_cumulative_incidence(r_session, tmp_path):
    """The weighted product-limit curve equals 1 - Aalen-Johansen when the coefficient is exactly 0 (balanced predictor)."""
    c = pd.read_csv(FX / "survival" / "cohort.csv")[["day", "status"]]
    both = pd.concat([c.assign(x=0), c.assign(x=1)], ignore_index=True)
    r, _ = run(r_session, data(tmp_path, both, ("status", "x")), "surv_fg", predictors="x")
    near(table(r, "Coefficients").B, [0.0], 1e-9)
    p = table(r, "Predicted cumulative incidence")
    p = p[p.group == "x = 0"]
    aj = {x["time"]: x["cause_1"]["cif"] for x in json.loads((FX / "survival" / "expected.json").read_text())["aalen_johansen"]["cohort"]["overall"]}
    b = np.array([aj[t] for t in p.time])
    assert np.abs(p.estimate - b).max() < 0.01                     # exp(-hazard) against the product: close, not equal


@pytest.mark.r
def test_E01_time_zero_and_size_limit(r_session, tmp_path, monkeypatch):
    from statexplore.analysis import survival_ext as X

    c = pd.read_csv(FX / "survival" / "cohort.csv")
    a, _ = run(r_session, data(tmp_path, c, ("status", "group", "unit")), "surv_fg", predictors="group")
    c["day"] -= 1                                                  # some events now at time 0
    b, _ = run(r_session, data(tmp_path, c, ("status", "group", "unit")), "surv_fg", predictors="group")
    near(table(a, "Coefficients").B, table(b, "Coefficients").B)
    assert list(table(a, "Predicted cumulative incidence").time - 1) == list(table(b, "Predicted cumulative incidence").time)
    monkeypatch.setattr(X, "MAX_FG_ROWS", 300)
    with pytest.raises(AnalysisInputError, match="s04.fg.size"):
        run(r_session, data(tmp_path, c, ("status", "group", "unit")), "surv_fg", predictors="group")


# ---- rows (start, stop] ---------------------------------------------------------------------------------------------

SS = {"entry": "start", "time": "stop", "status": "event", "id": "id"}


@pytest.mark.r
@pytest.mark.parametrize("ties", ["efron", "breslow"])
@pytest.mark.parametrize("strata", [False, True])
def test_E02_start_stop(r_session, tmp_path, ties, strata):
    ds = load(tmp_path, "startstop", ("event", "site", "treated"))
    r, _ = run(r_session, ds, "surv_cox_ss", {**ONE, "ties": ties, "known_confirmed": True}, **SS, predictors=["treated", "age"],
               **({"strata": "site"} if strata else {}))
    key = f"treated_age{'_strata_site' if strata else ''}__{ties}"
    ref, ph = REF["start_stop"]["models"][key], REF["start_stop"]["proportional_hazards"][key]
    coefs(table(r, "Coefficients"), ref, {"B": "coef", "se": "se", "z": "z", "p": "p", "ci_low": "lower", "ci_high": "upper", "hazard_ratio": "hazard_ratio"})
    o = table(r, "Overall tests")
    near(o.chi2, [ref["tests"][k]["chi_square"] for k in ("likelihood_ratio", "wald", "score")], 1e-6)
    f = table(r, "Model fit").iloc[0]
    near([f.log_likelihood_null, f.log_likelihood], [ref["loglik_zero"], ref["loglik_max"]], 1e-6)
    assert (f.persons, f.n, f.events) == (150, 315, 77)
    if not strata:                                                 # the fixture pools the time scale over strata, as the engine does
        near(table(r, "Proportional hazards").chi2, [ph["per_term"]["treated"]["chi_square"], ph["per_term"]["age"]["chi_square"],
                                                     ph["GLOBAL"]["chi_square"]], 1e-6)


@pytest.mark.r
def test_E02_splitting_rows_changes_nothing(r_session, tmp_path):
    c = pd.read_csv(FX / "survival" / "cohort.csv").assign(start=0)
    a, _ = run(r_session, data(tmp_path, c, ("status", "group", "unit")), "surv_cox", predictors=["group", "age"])
    cut = c[c.day > 3]
    s = pd.concat([c[c.day <= 3], cut.assign(day=3, status=0), cut.assign(start=3)], ignore_index=True)
    b, _ = run(r_session, data(tmp_path, s, ("status", "group", "unit")), "surv_cox_ss", entry="start", id="id", predictors=["group", "age"])
    for col in ("B", "se", "p"):
        near(table(a, "Coefficients")[col], table(b, "Coefficients")[col], 1e-8)
    x, y = (sorted(table(r, "Influence").largest_change_in_se) for r in (a, b))
    near(x, y, 1e-8)
    near(table(a, "Adjusted survival curves").ci_low, table(b, "Adjusted survival curves").ci_low, 1e-8)


BASE = pd.DataFrame({"id": [1, 1, 2, 2, 3, 4, 5, 6], "start": [0, 3, 0, 4, 0, 1, 0, 2], "stop": [3, 7, 4, 9, 5, 6, 8, 10],
                     "event": [0, 1, 0, 0, 1, 1, 0, 1], "x": [0, 1, 0, 0, 1, 0, 1, 0]})


@pytest.mark.parametrize("change,rid", [
    (lambda d: d.assign(start=[0, 2, 0, 4, 0, 1, 0, 2]), "s05.ss.overlap"), (lambda d: d.assign(event=[1, 1, 0, 0, 1, 1, 0, 1]), "s05.ss.after_end"),
    (lambda d: d.assign(start=[0, 7, 0, 4, 0, 1, 0, 2]), "s01.entry.invalid"), (lambda d: d.assign(id=[1, 1, None, 2, 3, 4, 5, 6]), "s05.ss.no_id"),
    (lambda d: d, "s05.ss.future")])
def test_E02_refusals_name_the_rows(tmp_path, change, rid):
    from statexplore.analysis.framework import validate

    ds = data(tmp_path, change(BASE), ("event",))
    v = {"entry": ["start"], "time": ["stop"], "status": ["event"], "id": ["id"], "predictors": ["x"]}
    with pytest.raises(AnalysisInputError, match=rid) as e:
        validate(SPEC["surv_cox_ss"], ds, v, dict(ONE))
    assert "row" in str(e.value)


@pytest.mark.r
def test_E02_gap_is_reported_and_an_unused_change_needs_confirmation(r_session, tmp_path):
    d = BASE.assign(start=[0, 4, 0, 4, 0, 1, 0, 2])
    r, _ = run(r_session, data(tmp_path, d, ("event",)), "surv_cox_ss", {**ONE, "known_confirmed": True}, **SS, predictors="x")
    assert any("Gaps between the rows" in m for m in r.messages)


def _brute(X, start, stop, event):
    """Definition of an infinite estimate with every event x row pair written out."""
    from scipy.optimize import linprog

    rows = [X[i] - X[j] for i in np.flatnonzero(event) for j in range(len(X)) if start[j] < stop[i] <= stop[j]]
    A = -np.array(rows, float)
    r = linprog(A.sum(axis=0), A_ub=A, b_ub=np.zeros(len(A)), bounds=[(-1, 1)] * X.shape[1], method="highs")
    return -r.fun > 1e-7


def test_E02_infinite_ratio_check_equals_the_definition(tmp_path):
    from statexplore.analysis.survival import monotone

    rng, seen = np.random.default_rng(7), []
    for k in range(60):
        n = int(rng.integers(5, 14))
        a = rng.integers(0, 6, n)
        d = pd.DataFrame({"id": range(n), "start": a, "stop": a + rng.integers(1, 7, n), "event": rng.integers(0, 2, n),
                          "x": rng.integers(0, 2, n), "z": rng.integers(0, 4, n)})
        if d.event.sum() == 0 or d.x.nunique() < 2 or d.z.nunique() < 2:
            continue
        ds = data(tmp_path, d, ("event",))
        v = {"entry": ["start"], "time": ["stop"], "status": ["event"], "id": ["id"], "predictors": ["x", "z"]}
        got = monotone(ds, v, {"event": 1, "interactions": "none"})
        assert got == _brute(d[["x", "z"]].to_numpy(float), d.start.to_numpy(), d.stop.to_numpy(), d.event.to_numpy() == 1), (k, d)
        seen.append(got)
    assert 5 < sum(seen) < len(seen) - 5


# ---- late entry in curves and log-rank test -------------------------------------------------------------------------

@pytest.mark.r
@pytest.mark.parametrize("by", [False, True])
def test_E03_kaplan_meier_with_late_entry(r_session, tmp_path, by):
    ds = load(tmp_path, "lateentry", ("event", "group"))
    r, _ = run(r_session, ds, "surv_km", ONE, entry="entry", time="exit", status="event", **({"group": "group"} if by else {}))
    cur, s = table(r, "Survival curve"), table(r, "Survival summary")
    for g in s.group:
        ref = REF["late_entry"]["kaplan_meier"][f"group_{g}" if by else "overall"]
        m = s[s.group == g].iloc[0]
        assert (m.n, m.events) == (ref["n"], ref["total_events"])
        near([m["median"], m.median_ci_low, m.median_ci_high], [ref["median"], ref["median_lower"], ref["median_upper"]])
        want = {x["time"]: x for x in ref["table"]}
        got = cur[cur.group == g]
        got = got[(got.events > 0) | (got.censored > 0)]
        assert set(got.time) == set(want)
        for x in got.itertuples():
            y = want[x.time]
            assert (x.at_risk, x.events, x.censored) == (y["n_risk"], y["events"], y["censored"])
            near([x.estimate, x.ci_low, x.ci_high], [y["survival"], y["lower"], y["upper"]])
    if by:
        t, ref = table(r, "Log-rank test").iloc[0], REF["late_entry"]["logrank"]
        near([t.chi2, t.p], [ref["chi_square"], ref["p"]])
        near(table(r, "Log-rank groups").expected, ref["expected"])


@pytest.mark.r
def test_E03_late_entry_in_cox(r_session, tmp_path):
    ds = load(tmp_path, "lateentry", ("event", "group"))
    for ties in ("efron", "breslow"):
        r, _ = run(r_session, ds, "surv_cox_ss", {**ONE, "ties": ties}, entry="entry", time="exit", status="event", id="id", predictors="group")
        coefs(table(r, "Coefficients"), REF["late_entry"]["cox_group"][ties], {"B": "coef", "se": "se", "p": "p"})


@pytest.mark.r
def test_E03_entry_zero_equals_the_ordinary_test_and_an_early_drop_to_zero_is_flagged(r_session, tmp_path):
    c = pd.read_csv(FX / "survival" / "cohort.csv").assign(entry=0)
    ds = data(tmp_path, c, ("status", "group", "unit"))
    for g in ("group", "unit"):
        a, _ = run(r_session, ds, "surv_km", {"net_confirmed": True}, group=g)
        b, _ = run(r_session, ds, "surv_km", {"net_confirmed": True}, group=g, entry="entry")
        near(table(a, "Log-rank test").chi2, table(b, "Log-rank test").chi2)
        near(table(a, "Survival curve").ci_low, table(b, "Survival curve").ci_low)
    t = pd.read_csv(FX / "extensions" / "tiny_lateentry.csv")
    t = t[t.example == "early_zero"].drop(columns="example")
    r, _ = run(r_session, data(tmp_path, t, ("event",)), "surv_km", ONE, entry="entry", time="exit", status="event")
    assert any("falls to 0 and stays there" in m for m in r.messages)


# ---- accelerated failure time ---------------------------------------------------------------------------------------

@pytest.mark.r
@pytest.mark.parametrize("dist", ["exponential", "weibull", "lognormal"])
def test_E04_accelerated_failure_time(r_session, tmp_path, dist):
    ds = load(tmp_path, "aft", ("event", "group"))
    r, _ = run(r_session, ds, "surv_aft", {**ONE, "dist": dist}, time="time", status="event", predictors=["group", "age"])
    ref = REF["aft"]["aft_csv"][dist]
    t = table(r, "Coefficients")
    coefs(t, ref, {"B": "coef", "se": "se", "z": "z", "p": "p", "ci_low": "lower", "ci_high": "upper"})
    near(t.time_ratio[1:], [c["time_ratio"] for c in list(ref["coefficients"].values())[1:]], 1e-6)
    d, f = table(r, "Time distribution").iloc[0], table(r, "Model fit").iloc[0]
    near([d.scale, d.log_scale], [ref["scale"], ref["log_scale"]["value"]], 1e-6)
    near([f.log_likelihood, f.AIC, f.lr_chi2, f.lr_p], [ref["loglik"], ref["aic"], ref["likelihood_ratio_test"]["chi_square"],
                                                        ref["likelihood_ratio_test"]["p"]], 1e-6)
    if dist != "exponential":
        near([d.se_log_scale], [ref["log_scale"]["se"]], 1e-6)
    if dist == "weibull":
        near([d.weibull_shape, 1 / d.scale_ci_high, 1 / d.scale_ci_low], [ref["shape"][k] for k in ("value", "lower", "upper")], 1e-6)
    if dist != "lognormal":
        h = list(ref["proportional_hazards_form"].values())
        t = table(r, "Hazard ratios")
        near(t.log_hazard_ratio, [x["coef"] for x in h], 1e-6)
        near(t.se, [x["se"] for x in h], 1e-6)
        near(t.hr_ci_high, [x["hr_upper"] for x in h], 1e-6)
    c = table(r, "Distributions compared").set_index("distribution")
    near([c.AIC[k] for k in ("weibull", "exponential", "lognormal")], [REF["aft"]["aft_csv"][k]["aic"] for k in ("weibull", "exponential", "lognormal")], 1e-6)
    b, V = np.array([x["coef"] for x in ref["coefficients"].values()]), np.array(ref["covariance"])
    s, age = ref["scale"], pd.read_csv(FX / "extensions" / "aft.csv").age.mean()
    for x in table(r, "Predicted times").itertuples():
        row, q = np.array([1, int(x.group.endswith("1")), age]), x.share_with_event
        w = norm.ppf(q) if dist == "lognormal" else np.log(-np.log1p(-q))
        g = row if dist == "exponential" else np.r_[row, s * w]
        eta, se = row @ b + s * w, np.sqrt(g @ V @ g)
        near([x.time, x.se_log_time, x.ci_low], [np.exp(eta), se, np.exp(eta - norm.ppf(0.975) * se)], 1e-6)


@pytest.mark.r
def test_E04_ties_and_rescaled_time(r_session, tmp_path):
    c = pd.read_csv(FX / "survival" / "cohort.csv")
    o = {"net_confirmed": True}
    a, _ = run(r_session, data(tmp_path, c, ("status", "group", "unit")), "surv_aft", o, predictors=["group", "age", "unit"])
    coefs(table(a, "Coefficients"), REF["aft"]["cohort_csv_event_1"]["weibull"], {"B": "coef", "se": "se"})
    b, _ = run(r_session, data(tmp_path, c.assign(day=c.day * 24), ("status", "group", "unit")), "surv_aft", o, predictors=["group", "age", "unit"])
    near(table(a, "Coefficients").B[1:], table(b, "Coefficients").B[1:], 1e-6)
    near(table(a, "Predicted times").time * 24, table(b, "Predicted times").time, 1e-6)


def test_E04_refusals(r_session, tmp_path):
    from statexplore.analysis.framework import validate
    from statexplore.analysis.survival_ext import aft_infinite

    c = pd.read_csv(FX / "extensions" / "aft.csv")
    v = {"time": ["time"], "status": ["event"], "predictors": ["group"]}
    c.loc[3, "time"] = 0
    with pytest.raises(AnalysisInputError, match=r"row 4.*s06.aft.zero_time"):
        validate(SPEC["surv_aft"], data(tmp_path, c, ("event", "group")), v, dict(ONE))
    c.loc[3, "time"] = 2
    assert not aft_infinite(data(tmp_path, c, ("event", "group")), v, {"event": 1})
    c.loc[c.group == 1, "event"] = 0
    ds = data(tmp_path, c, ("event", "group"))
    assert aft_infinite(ds, v, {"event": 1})
    with pytest.raises(AnalysisInputError, match="s06.aft.infinite"):
        run_analysis(r_session, ds, SPEC["surv_aft"], v, dict(ONE))
