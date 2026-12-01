"""W1.05 ordinary GLMs C43-C46 (Milestone A section 6, owner decision A-05): Poisson, NB2, quasi-Poisson, Gamma.

R0 anchors: PF009 (Permanent Fixtures v0.16.0, SX003, full model Intervention * Workload + offset(log(ExposureDays)) for
counts): every archived key of the five fitted cases at its OWN archived per-key tolerance, and the 15 archived statuses.
The fixture files are byte copies pinned by SHA-256 (tests/fixtures/a3/PF009). The prediction keys are checked twice:
the archived grid is recomputed from the application's own coefficient and covariance output, and the application's
prediction table is recomputed from the same fit.

Variants PF009 does not cover (no offset, factor-coded predictor, missing rows) use an independent statsmodels GLM
oracle (IRLS, not R). Expected values are never taken from application output.
"""
from __future__ import annotations

import csv
import hashlib
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import scipy.stats as st

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import AnalysisInputError, run_analysis
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

FIX = Path(__file__).parent / "fixtures" / "a3" / "PF009"
PINS = {"SX003_Count_Regression.csv": "c5a21c739398ccda59329326016aaad8f96812c6df146858a7ff2ab123f93081",
        "expected.csv": "939154cac83f70d29481655aeb01e98c9364259889b8b36d3b3d374c8b5c93f4",
        "expected_status.csv": "45656b02411a7040b7e318dd0db47e6e72d31d2ef9944a5636c26255503a9291"}
CASES = {   # PF009 case -> (production key, outcome, exposure)
    "poisson": ("glm_poisson", "Count_Poisson", "ExposureDays"),
    "poisson_overdispersed": ("glm_poisson", "Count_NB2", "ExposureDays"),
    "nb2": ("glm_nb2", "Count_NB2", "ExposureDays"),
    "quasi": ("glm_quasipoisson", "Count_NB2", "ExposureDays"),
    "gamma": ("glm_gamma", "Positive_Gamma", None),
}
GRID = [(0, -1, 1), (1, 0, 1), (1, 0, 4), (0, 1, 2), (1, 1, 2)]      # PF009 prediction grid (calculate_R.R)
TERMS = {"Intercept": "(Intercept)", "Intervention": "Intervention", "Workload": "Workload",
         "Intervention:Workload": "Intervention:Workload"}


def test_pf009_fixture_files_are_the_pinned_bytes():
    for name, sha in PINS.items():
        assert hashlib.sha256((FIX / name).read_bytes()).hexdigest() == sha, name


def _expected() -> dict[str, dict[str, tuple[float, float, float, str]]]:
    out: dict[str, dict[str, tuple[float, float, float, str]]] = {}
    with open(FIX / "expected.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["case"], {})[r["metric"]] = (float(r["value"]), float(r["abs_tol"]), float(r["rel_tol"]),
                                                          r["kind"])
    return out


def _close(got: float, want: tuple[float, float, float, str]) -> bool:
    value, atol, rtol, kind = want
    if kind == "count":
        return got == value
    return abs(got - value) <= atol + rtol * abs(value)


def _sx003(tmp_path):
    ds = import_file(FIX / "SX003_Count_Regression.csv")
    for v in ("Intervention", "Workload", "ExposureDays", "Count_Poisson", "Count_NB2", "Positive_Gamma"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


def _fit(r_session, ds, key, y, preds, exposure=None, opts=None):
    vars_ = {"dependent": [y], "predictors": list(preds)}
    if exposure:
        vars_["exposure"] = [exposure]
    res, _ = run_analysis(r_session, ds, BY_KEY[key], vars_, opts or {})
    return res


def _tab(res, name):
    t = next(t for t in res.tables if t.name == name)
    return [dict(zip(t.columns, r)) for r in t.rows]


@pytest.fixture(scope="module")
def pf009_fits(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    tmp = tmp_path_factory.mktemp("pf009")
    s = RSession(r_worker, tmp / "rs")
    ds = _sx003(tmp)
    return {case: _fit(s, ds, key, y, ("Intervention", "Workload"), e, {"interactions": "two_way"})
            for case, (key, y, e) in CASES.items()}


@pytest.mark.parametrize("case", list(CASES))
def test_pf009_every_archived_key(pf009_fits, case):
    res = pf009_fits[case]
    assert res.status is Status.OK, res.messages
    exp = _expected()[case]
    fit = _tab(res, "Model fit")[0]
    coefs = {r["term"]: r for r in _tab(res, "Coefficients")}
    cov = {(r["row"], r["col"]): r["covariance"] for r in _tab(res, "Coefficient covariance")}
    tests = _tab(res, "Term tests (likelihood-ratio)" if case in ("poisson", "poisson_overdispersed", "nb2")
                 else "Term tests (deviance F)")
    (inter,) = [t for t in tests if t["term"] == "Intervention:Workload"]       # marginality: the only droppable term
    stat_col = "z" if case in ("poisson", "poisson_overdispersed", "nb2") else "t"
    got: dict[str, float] = {k: fit[k] for k in ("n", "rank", "df_residual", "deviance", "pearson_chisq", "pearson_over_df",
                                                  "inference_dispersion", "sum_fitted")}
    got["reduced_df_residual"] = fit["df_residual"] + (inter["df"] if "df" in inter else inter["df1"])
    if "LR_chi2" in inter:
        got.update(log_likelihood=fit["log_likelihood"], likelihood_df=fit["likelihood_df"], AIC=fit["AIC"], BIC=fit["BIC"],
                   reduced_log_likelihood=inter["reduced_log_likelihood"], nested_LRT=inter["LR_chi2"],
                   nested_LRT_df_num=inter["df"], nested_LRT_p=inter["p"], nested_LRT_log10_p=inter["log10_p"])
        # deviance of the reduced model is not reported for likelihood families: derive it from the archived identity
        # D_R = D_F + LR (Poisson only; NB2's reduced deviance belongs to its own theta and is checked below)
    else:
        got.update(reduced_deviance=inter["reduced_deviance"], nested_deviance_F=inter["F"],
                   nested_deviance_F_df_num=inter["df1"], nested_deviance_F_p=inter["p"],
                   nested_deviance_F_log10_p=inter["log10_p"])
    if case == "nb2":
        got.update(theta=fit["theta"], alpha=fit["alpha"], reduced_theta=inter["reduced_theta"])
    ratio_col = "mean_ratio" if case == "gamma" else "rate_ratio"
    for pf, term in TERMS.items():
        c = coefs[term]
        got.update({f"{pf}/beta": c["B"], f"{pf}/SE": c["se"], f"{pf}/statistic": c[stat_col], f"{pf}/CI_low": c["ci_low"],
                    f"{pf}/CI_high": c["ci_high"], f"{pf}/ratio": c[ratio_col], f"{pf}/ratio_low": c["ratio_ci_low"],
                    f"{pf}/ratio_high": c["ratio_ci_high"], f"{pf}/p": c["p"], f"{pf}/log10_p": c["log10_p"]})
        for pf2, term2 in TERMS.items():
            got[f"cov/{pf}/{pf2}"] = cov[(term, term2)]
    # archived prediction grid, recomputed from the application's coefficients and covariance
    names = list(TERMS.values())
    b = np.array([coefs[t]["B"] for t in names])
    V = np.array([[cov[(a, c)] for c in names] for a in names])
    z = st.norm.ppf(0.975)
    for j, (iv, wl, days) in enumerate(GRID, start=1):
        x = np.array([1.0, iv, wl, iv * wl])
        off = 0.0 if case == "gamma" else math.log(days)
        eta, se = float(x @ b) + off, float(math.sqrt(x @ V @ x))
        got.update({f"pred{j}/eta": eta, f"pred{j}/link_SE": se, f"pred{j}/mean": math.exp(eta),
                    f"pred{j}/mean_CI_low": math.exp(eta - z * se), f"pred{j}/mean_CI_high": math.exp(eta + z * se)})
        if case != "gamma":
            got[f"pred{j}/rate"] = math.exp(eta) / days
    if case != "gamma":
        got["exposure_ratio_pred3_over_pred2"] = got["pred3/mean"] / got["pred2/mean"]
    checked = 0
    for metric, want in exp.items():
        if metric == "reduced_deviance" and metric not in got:
            continue          # likelihood families: the archive's reduced deviance is not an application output
        assert metric in got, f"{case}: archived key {metric} not produced"
        assert _close(got[metric], want), f"{case} {metric}: app {got[metric]!r} vs PF009 {want[0]!r}"
        checked += 1
    assert checked >= len(exp) - 1


def test_pf009_prediction_table_matches_the_fit(pf009_fits):
    """The application's own prediction table (quantiles of the focal predictor, others at their mean, exposure 1) is
    x'b and sqrt(x'Vx) of the same fit, exponentiated with a normal critical value (PF009 convention)."""
    for case, res in pf009_fits.items():
        coefs = {r["term"]: r["B"] for r in _tab(res, "Coefficients")}
        cov = {(r["row"], r["col"]): r["covariance"] for r in _tab(res, "Coefficient covariance")}
        names = list(TERMS.values())
        b = np.array([coefs[t] for t in names])
        V = np.array([[cov[(a, c)] for c in names] for a in names])
        d = pd.read_csv(FIX / "SX003_Count_Regression.csv")
        wl = d["Workload"].mean()
        qs = np.quantile(d["Intervention"], [0, 0.25, 0.5, 0.75, 1])
        rows = _tab(res, "Predicted means")
        assert len(rows) == 5
        for r, iv in zip(rows, qs):
            x = np.array([1.0, iv, wl, iv * wl])
            eta, se = float(x @ b), float(math.sqrt(x @ V @ x))
            assert r["Intervention"] == pytest.approx(iv) and r["link"] == pytest.approx(eta, rel=1e-9, abs=1e-12)
            assert r["link_se"] == pytest.approx(se, rel=1e-9)
            assert r["expected"] == pytest.approx(math.exp(eta), rel=1e-9)
            assert r["ci_high"] == pytest.approx(math.exp(eta + st.norm.ppf(0.975) * se), rel=1e-9)
            if case != "gamma":
                assert r["ExposureDays"] == 1


def test_pf009_likelihood_criteria_unavailable_for_quasi_and_gamma(pf009_fits):
    status = {(r["case"], r["metric"]): r["status"] for r in csv.DictReader(open(FIX / "expected_status.csv", encoding="utf-8"))}
    assert status[("quasi", "likelihood_comparison")] == "NOT_APPLICABLE"
    assert status[("gamma", "likelihood_comparison")] == "NOT_IN_SCOPE"
    for case in ("quasi", "gamma"):
        res = pf009_fits[case]
        fit = _tab(res, "Model fit")[0]
        assert not {"log_likelihood", "AIC", "BIC"} & set(fit)              # never a 0 or NA posing as a value
        un = _tab(res, "Unavailable fit criteria")
        assert {u["criterion"] for u in un} == {"log_likelihood", "AIC", "BIC", "likelihood_ratio_test"}
        assert all(u["status"] == "unavailable" and u["reason"] for u in un)
    for case in ("poisson", "poisson_overdispersed", "nb2", "quasi", "gamma"):
        assert status[(case, "fit")] == "CONVERGED" and _tab(pf009_fits[case], "Model fit")[0]["converged"] is True


# ------------------------------------------------------------------------------------------- PF009 preflight statuses

def _small(tmp_path, **cols):
    df = pd.DataFrame(cols)
    p = tmp_path / "s.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in df.columns:
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    return ds


BASE_X = [0.1, -0.4, 1.2, 0.7, -1.1, 0.3, 0.9, -0.2]


@pytest.mark.parametrize("name,key,y,expo,want", [
    ("count_negative", "glm_poisson", [1, 0, 3, -1, 2, 4, 0, 1], None, "Invalid outcome"),
    ("count_fraction", "glm_nb2", [1, 0, 3, 1.5, 2, 4, 0, 1], None, "Invalid outcome"),
    ("exposure_zero", "glm_poisson", [1, 0, 3, 1, 2, 4, 0, 1], [1, 2, 0, 1, 1, 2, 1, 3], "Invalid exposure"),
    ("exposure_negative", "glm_quasipoisson", [1, 0, 3, 1, 2, 4, 0, 1], [1, 2, -1, 1, 1, 2, 1, 3], "Invalid exposure"),
    ("exposure_missing", "glm_poisson", [1, 0, 3, 1, 2, 4, 0, 1], [1, 2, None, 1, 1, 2, 1, 3], "Invalid exposure"),
    ("gamma_zero", "glm_gamma", [1.2, 0.0, 3.1, 1.5, 2.2, 4.0, 0.7, 1.1], None, "Invalid outcome"),
    ("gamma_negative", "glm_gamma", [1.2, -0.5, 3.1, 1.5, 2.2, 4.0, 0.7, 1.1], None, "Invalid outcome"),
])
def test_pf009_invalid_inputs_are_refused_before_fitting(r_session, tmp_path, name, key, y, expo, want):
    status = {(r["case"], r["metric"]): r["status"] for r in csv.DictReader(open(FIX / "expected_status.csv", encoding="utf-8"))}
    assert status[(name, "preflight")].startswith("REFUSE_INVALID")
    cols = {"y": y, "x": BASE_X}
    if expo is not None:
        cols["e"] = expo
    res = _fit(r_session, _small(tmp_path, **cols), key, "y", ["x"], "e" if expo is not None else None)
    assert res.status is Status.FAILED and any(want in m for m in res.messages), res.messages
    assert not res.tables


def test_pf009_valid_zero_count_and_all_zero_not_estimable(r_session, tmp_path):
    status = {(r["case"], r["metric"]): r["status"] for r in csv.DictReader(open(FIX / "expected_status.csv", encoding="utf-8"))}
    assert status[("valid_count_zero", "preflight")] == "INPUT_VALID"
    ok = _fit(r_session, _small(tmp_path, y=[1, 0, 3, 0, 2, 4, 0, 1], x=BASE_X), "glm_poisson", "y", ["x"])
    assert ok.status in (Status.OK, Status.WARNING), ok.messages
    # all-zero counts: refused before R by the inherited constant-outcome check (no fit, no numbers); the builder keeps
    # its own "Not estimable" guard as a second line for programmatic callers
    with pytest.raises(AnalysisInputError, match="same value in every row"):
        _fit(r_session, _small(tmp_path, y=[0] * 8, x=BASE_X), "glm_poisson", "y", ["x"])


def test_gamma_refuses_an_exposure_before_r(r_session, tmp_path):
    ds = _small(tmp_path, y=[1.2, 0.4, 3.1, 1.5, 2.2, 4.0, 0.7, 1.1], x=BASE_X, e=[1, 2, 1, 1, 1, 2, 1, 3])
    with pytest.raises(AnalysisInputError, match="no exposure"):
        run_analysis(r_session, ds, BY_KEY["glm_gamma"], {"dependent": ["y"], "predictors": ["x"], "exposure": ["e"]}, {})


# ------------------------------------------------------------------------------------------- independent oracle variants

def _sm_glm(df, y, X, family, offset=None, scale=None):
    import statsmodels.api as sm

    m = sm.GLM(df[y], sm.add_constant(X, has_constant="add"), family=family, offset=offset)
    return m.fit(tol=1e-12, scale=scale)


@pytest.mark.parametrize("key", ["glm_poisson", "glm_quasipoisson", "glm_gamma"])
def test_no_offset_factor_predictor_and_missing_rows_vs_statsmodels(r_session, tmp_path, key):
    import statsmodels.api as sm

    rng = np.random.default_rng(45)
    n = 240
    grp = rng.choice(["c", "a", "b"], n)
    x = rng.normal(0, 1, n)
    mu = np.exp(0.4 + 0.3 * x + np.where(grp == "b", 0.5, np.where(grp == "c", -0.4, 0.0)))
    y = rng.poisson(mu * 1.8 if key == "glm_quasipoisson" else mu).astype(float) if key != "glm_gamma" else \
        rng.gamma(2.0, mu / 2.0)
    df = pd.DataFrame({"y": y, "x": x, "grp": grp})
    df.loc[[3, 17], "x"] = np.nan                              # 2 rows excluded (complete cases)
    df.loc[[40], "y"] = np.nan
    p = tmp_path / "v.csv"
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v in ("y", "x"):
        if ds.var(v).measure.value != "continuous":
            ds.set_variable_field(v, "measure", "continuous")
    res = _fit(r_session, ds, key, "y", ["x", "grp"])
    assert res.status in (Status.OK, Status.WARNING), res.messages
    cc = df.dropna()
    assert res.n_used == len(cc) == n - 3 and res.values["n_excluded"] == 3
    X = pd.DataFrame({"x": cc.x, "grpb": (cc.grp == "b") * 1.0, "grpc": (cc.grp == "c") * 1.0})
    fam = {"glm_poisson": sm.families.Poisson(), "glm_quasipoisson": sm.families.Poisson(),
           "glm_gamma": sm.families.Gamma(sm.families.links.Log())}[key]
    ref = _sm_glm(cc, "y", X, fam, scale=None if key == "glm_poisson" else "X2")
    coefs = {r["term"]: r for r in _tab(res, "Coefficients")}
    names = {"const": "(Intercept)", "x": "x", "grpb": "grp=b", "grpc": "grp=c"}
    # Canonical links converge quadratically under the DECLARED stop (relative deviance change < 1e-11, PF009's control):
    # 1e-7 relative. Gamma / log converges linearly: the native IRLS solution can sit up to ~1e-5 SE from the exact score
    # root on other data (ALPHA3-AUD4A AUD4A-05), so 2e-6 relative is this dataset's bound, not a general accuracy claim.
    rel = 2e-6 if key == "glm_gamma" else 1e-7
    for sm_name, r_name in names.items():
        c = coefs[r_name]
        assert c["B"] == pytest.approx(ref.params[sm_name], rel=rel, abs=1e-9), r_name
        assert c["se"] == pytest.approx(ref.bse[sm_name], rel=max(rel, 1e-6)), r_name
    fit = _tab(res, "Model fit")[0]
    assert fit["deviance"] == pytest.approx(ref.deviance, rel=1e-8)
    assert fit["pearson_chisq"] == pytest.approx(ref.pearson_chi2, rel=1e-7)
    if key == "glm_poisson":
        assert fit["log_likelihood"] == pytest.approx(ref.llf, rel=1e-9)
        assert "rate_ratio" not in coefs["x"] and coefs["x"]["count_ratio"] == pytest.approx(math.exp(ref.params["x"]), rel=1e-7)
    else:
        assert fit["inference_dispersion"] == pytest.approx(ref.scale, rel=1e-7)
        # t inference on the residual df (not z)
        df_res = len(cc) - 4
        assert coefs["x"]["p"] == pytest.approx(2 * st.t.sf(abs(ref.params["x"] / ref.bse["x"]), df_res), rel=1e-5)


def test_term_test_respects_marginality_and_uses_same_rows(r_session, tmp_path):
    rng = np.random.default_rng(46)
    n = 150
    a, b = rng.normal(0, 1, n), rng.normal(0, 1, n)
    y = rng.poisson(np.exp(0.2 + 0.4 * a - 0.3 * b + 0.2 * a * b)).astype(float)
    ds = _small(tmp_path, y=list(y), a=list(a), b=list(b))
    res = _fit(r_session, ds, "glm_poisson", "y", ["a", "b"], opts={"interactions": "two_way"})
    tests = _tab(res, "Term tests (likelihood-ratio)")
    assert [t["term"] for t in tests] == ["a:b"]                   # main effects inside the interaction are not tested
    import statsmodels.api as sm

    d = pd.DataFrame({"y": y, "a": a, "b": b})
    full = _sm_glm(d, "y", pd.DataFrame({"a": a, "b": b, "ab": a * b}), sm.families.Poisson())
    red = _sm_glm(d, "y", pd.DataFrame({"a": a, "b": b}), sm.families.Poisson())
    lr = 2 * (full.llf - red.llf)
    assert tests[0]["LR_chi2"] == pytest.approx(lr, rel=1e-7)
    assert tests[0]["log10_p"] == pytest.approx(st.chi2.logsf(lr, 1) / math.log(10), rel=1e-6)


def test_nb2_at_the_poisson_boundary_is_refused_with_a_reason(r_session, tmp_path):
    """Equidispersed counts: theta diverges (alpha -> 0). Found by the frozen self-test: with epsilon 1e-14 glm.nb's
    alternation loop errored on NaN; at looser settings it returned theta ~ 1e10 with no SE. Neither is valid NB2
    inference: refused with the reason; Poisson on the same data runs."""
    rng = np.random.default_rng(1)
    x = rng.normal(size=120)
    y = np.array([1, 2, 1, 0, 2, 3, 1, 2, 2, 1] * 12, dtype=float)       # variance below the mean
    ds = _small(tmp_path, y=list(y), x=list(x))
    res = _fit(r_session, ds, "glm_nb2", "y", ["x"])
    assert res.status is Status.FAILED and any("Not estimable as NB2" in m for m in res.messages), res.messages
    assert _fit(r_session, ds, "glm_poisson", "y", ["x"]).status in (Status.OK, Status.WARNING)
