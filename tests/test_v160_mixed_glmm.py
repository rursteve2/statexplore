"""v1.6.0 workstream E - L04 / L05 GLMMs fitted by the app against PF114 (committed before these runs).
Oracle: tests/fixtures/v160/PF114_glmm/glmm_oracle.py (numpy adaptive GH / independent Laplace), never the app.
Tiers (CONTRACTS.md 0.1, predeclared): QUAD (oracle log-lik at the app's estimates: integrated abs 1e-5, Laplace vs
independent Laplace abs 1e-6), PAR (vs the oracle's independent optimum), EXACT for ids / refusals."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis import mixed as MX
from statexplore.analysis import mixed_struct as MS
from statexplore.analysis import model_builder as MB
from statexplore.core.refusals import Refused

from tests.test_v160_mixed_builder import load as _load


def load(tmp_path, csv, name="d.csv", **kw):
    return _load(tmp_path, pd.read_csv(FIX / f"{csv}.csv") if isinstance(csv, str) else csv, name, **kw)

pytestmark = pytest.mark.r
FIX = Path(__file__).parent / "fixtures" / "v160" / "PF114_glmm"
EXP = json.loads((FIX / "expected.json").read_text())["cases"]
REF = json.loads((FIX / "reference_r.json").read_text())
_s = importlib.util.spec_from_file_location("pf114_expected", FIX / "expected.py")
ORC = importlib.util.module_from_spec(_s)
_s.loader.exec_module(ORC)

GL = dict(method="ML", inference="z")
CASES = {
    "pois_ri_laplace": ("pois_ri", "y ~ x + (1 | g) + offset(log(e))", dict(family="poisson", approximation="laplace")),
    "pois_ri_aghq": ("pois_ri", "y ~ x + (1 | g) + offset(log(e))", dict(family="poisson", approximation="aghq")),
    "nb2_ri_laplace": ("nb2_ri", "y ~ x + (1 | g) + offset(log(e))", dict(family="nb2", approximation="laplace")),
    "nb2_ri_aghq": ("nb2_ri", "y ~ x + (1 | g) + offset(log(e))", dict(family="nb2", approximation="aghq")),
    "gamma_ri_aghq": ("gamma_ri", "y ~ x + (1 | g)", dict(family="gamma", approximation="aghq")),
    "pois_rs_laplace": ("pois_rs", "y ~ x + (1 + x | g)", dict(family="poisson", approximation="laplace")),
    "pois_rs_aghq": ("pois_rs", "y ~ x + (1 + x | g)", dict(family="poisson", approximation="aghq")),
    "nb2_rs_aghq": ("nb2_rs", "y ~ x + (1 + x | g)", dict(family="nb2", approximation="aghq")),
    "bin_probit_laplace": ("bin_probit", "y ~ x + (1 | g)", dict(family="binomial", link="probit",
                                                                 approximation="laplace")),
    "bin_cloglog_laplace": ("bin_cloglog", "y ~ x + (1 | g)", dict(family="binomial", link="cloglog",
                                                                   approximation="laplace")),
    "bin_trials_laplace": ("bin_trials", "cbind(k, n - k) ~ x + (1 | g)", dict(family="binomial",
                                                                             approximation="laplace")),
    "bin_trials_aghq": ("bin_trials", "cbind(k, n - k) ~ x + (1 | g)", dict(family="binomial", approximation="aghq")),
    "bin_rs_laplace": ("bin_rs", "y ~ x + (1 + x | g)", dict(family="binomial", approximation="laplace")),
}
ENGINES = {"pois_ri_laplace": "glmer", "pois_ri_aghq": "glmer", "nb2_ri_laplace": "glmer.nb",
           "nb2_ri_aghq": "GLMMadaptive", "gamma_ri_aghq": "GLMMadaptive", "pois_rs_laplace": "glmer",
           "pois_rs_aghq": "GLMMadaptive", "nb2_rs_aghq": "GLMMadaptive", "bin_probit_laplace": "glmer",
           "bin_cloglog_laplace": "glmer", "bin_trials_laplace": "glmer", "bin_trials_aghq": "glmer",
           "bin_rs_laplace": "glmer"}


def run(r_session, tmp_path, case, opts=None, **extra):
    csv, f, kw = CASES[case]
    ds = load(tmp_path, csv, f"{case}.csv")
    m = MB.parse_formula(f, set(ds.variables), **GL, **kw, **extra)
    res, _ = MS.run(r_session, ds, MX.MixedSpec.from_model(m), opts or MS.StructOptions(diagnostics=False))
    return ds, m, res


def table(res, name):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)


def app_params(res):
    fx = table(res, "Fixed effects")
    fv = res.values["fit"]
    beta = fx.estimate.to_numpy(float)
    G = np.array(fv["G"][0]["matrix"], float)
    phi = fv.get("theta") if fv.get("theta") is not None else fv.get("shape")
    return beta, G, phi


@pytest.mark.parametrize("case", list(CASES))
def test_L04_L05_glmm_quad_at_app_estimates(r_session, tmp_path, case):
    ds, m, res = run(r_session, tmp_path, case)
    assert res.status.value in ("ok", "warning"), res.messages
    assert res.values["engine_choice"] == ENGINES[case]
    assert table(res, "Model fit").estimation.iloc[0] == m.approximation_label()
    beta, G, phi = app_params(res)
    om, method = ORC.model(case)
    if phi is not None:
        om.fam.phi = phi
    ll_app = res.values["fit"]["logLik"]
    if method == "aghq":
        ll_o = om.loglik(beta, G, "aghq", 30)
        assert abs(ll_o - om.loglik(beta, G, "aghq", 60)) < 1e-8          # oracle node convergence
        assert abs(ll_app - ll_o) <= 1e-5, (ll_app, ll_o)                   # QUAD
    else:
        ll_o = om.loglik(beta, G, "laplace_pirls")
        assert abs(ll_app - ll_o) <= 1e-6, (ll_app, ll_o)                   # Laplace vs independent Laplace


@pytest.mark.parametrize("case", list(CASES))
def test_L04_L05_glmm_par_vs_independent_optimum(r_session, tmp_path, case):
    """PAR: the app's estimates vs the oracle's independent optimisation of the same objective."""
    ds, m, res = run(r_session, tmp_path, case)
    e = EXP[case]
    beta, G, phi = app_params(res)
    assert res.values["fit"]["logLik"] >= e["logLik"] - 1e-6, (res.values["fit"]["logLik"], e["logLik"])
    for a, o in zip(beta, e["beta"]):
        assert abs(a - o) <= 1e-4 * max(1, abs(o)), (beta, e["beta"])
    sd_a, sd_o = np.sqrt(np.diag(G)), np.sqrt(np.diag(np.array(e["G"])))
    assert np.all(np.abs(sd_a - sd_o) <= 1e-3 * np.maximum(1, sd_o)), (sd_a, sd_o)


def test_L04_offset_applied_exactly_once(r_session, tmp_path):
    """The exposure enters once: the oracle with log(e) once reproduces the app's log-lik; with it twice it does not."""
    ds, m, res = run(r_session, tmp_path, "pois_ri_aghq")
    beta, G, _ = app_params(res)
    om, _ = ORC.model("pois_ri_aghq")
    once = om.loglik(beta, G, "aghq", 30)
    om.off = 2 * om.off
    twice = om.loglik(beta, G, "aghq", 30)
    ll = res.values["fit"]["logLik"]
    assert abs(ll - once) <= 1e-5 and abs(ll - twice) > 1.0
    assert "offset(log(e))" in res.values["formula"]
    assert "sx_fixed <- " in res.script and res.script.split("sx_fixed <- ")[1].split("\n")[0].count("offset(") == 1


def test_L04_laplace_and_aghq_labelled_distinct_estimators(r_session, tmp_path):
    _, _, a = run(r_session, tmp_path, "pois_ri_laplace")
    _, _, b = run(r_session, tmp_path, "pois_ri_aghq")
    la, lb = table(a, "Model fit").estimation.iloc[0], table(b, "Model fit").estimation.iloc[0]
    assert la == "ML, Laplace approximation" and lb.startswith("integrated ML, adaptive Gauss-Hermite")
    assert abs(a.values["fit"]["logLik"] - b.values["fit"]["logLik"]) > 1e-3       # different estimators
    with pytest.raises(Refused) as e:
        MS.compare_check(a, b)
    assert e.value.rid == "l04.compare.unlike_approximation"


def test_L05_refuse_separation(r_session, tmp_path):
    ds = load(tmp_path, "separation")
    m = MB.parse_formula("y ~ x + (1 | g)", set(ds.variables), family="binomial", approximation="laplace", **GL)
    res, _ = MS.run(r_session, ds, MX.MixedSpec.from_model(m), MS.StructOptions(diagnostics=False))
    assert res.status.value == "failed"
    assert res.values["refusal"]["id"] == "l05.binary.separation" and "x" in res.values["refusal"]["detail"]
    assert not res.tables


def test_L04_nb2_poisson_boundary_never_switched(r_session, tmp_path):
    ds = load(tmp_path, "nb2_poisson")
    names = set(ds.variables)
    m = MB.parse_formula("y ~ x + (1 | g)", names, family="nb2", approximation="laplace", **GL)
    res, _ = MS.run(r_session, ds, MX.MixedSpec.from_model(m), MS.StructOptions(diagnostics=False))
    assert res.status.value in ("ok", "warning"), res.messages
    fit = table(res, "Model fit")
    if fit.nb2_theta.iloc[0] > 1e4:                     # at the boundary: flagged, inference withheld, still NB2
        assert "l04.nb2.poisson_boundary" in [f["id"] for f in res.values["flags"]]
        assert table(res, "Fixed effects").se.isna().all()
    assert fit.family.iloc[0] == "nb2" and res.values["engine_choice"] == "glmer.nb"
    m2 = MB.with_options(m, approximation="aghq")
    res2, _ = MS.run(r_session, ds, MX.MixedSpec.from_model(m2), MS.StructOptions(diagnostics=False))
    if res2.status.value == "failed":
        assert res2.values["refusal"]["id"] == "l04.nb2.poisson_boundary"
    else:
        assert table(res2, "Model fit").family.iloc[0] == "nb2"


def test_L05_ordinal_clmm_vs_native(r_session, tmp_path):
    """Ordinal: native ordinal::clmm in a separate R session (no numpy oracle for cumulative links in this release)."""
    d = pd.read_csv(FIX / "ordinal.csv")
    ds = load(tmp_path, d, "ord.csv", ordinal=("y",))
    names = set(ds.variables)
    for f, kw, key in (("y ~ x + (1 + x | g)", dict(link="logit", approximation="laplace"), "ord_logit_rs_laplace"),
                       ("y ~ x + (1 | g)", dict(link="probit", approximation="aghq"), "ord_probit_aghq")):
        m = MB.parse_formula(f, names, family="ordinal", **GL, **kw)
        res, _ = MS.run(r_session, ds, MX.MixedSpec.from_model(m), MS.StructOptions(diagnostics=False))
        assert res.status.value in ("ok", "warning"), res.messages
        assert abs(res.values["fit"]["logLik"] - REF[key]["logLik"]) <= 1e-6
        assert abs(table(res, "Fixed effects").estimate.iloc[0] - REF[key]["beta"]["x"]) <= 1e-4
        assert table(res, "Thresholds").shape[0] == 3


def test_L12_glmm_diagnostics_recomputed(r_session, tmp_path):
    """Pearson residuals, dispersion, zero counts and the simulated randomized-quantile residuals recomputed
    independently from the app's own conditional means / stored counts."""
    ds, m, res = run(r_session, tmp_path, "nb2_ri_laplace", MS.StructOptions(diagnostics=True, nsim=250, seed=7))
    d = pd.read_csv(FIX / "nb2_ri.csv")
    fv = res.values["fit"]
    mu = np.array(fv["diagnostics"]["fitted"], float)
    th = fv["theta"]
    pear = (d.y - mu) / np.sqrt(mu + mu ** 2 / th)
    assert np.allclose(pear, fv["diagnostics"]["pearson"], rtol=1e-10, atol=1e-12)
    dt = table(res, "Residual diagnostics").set_index("quantity")["value"]
    k = fv["k"]
    assert abs(dt["dispersion ratio"] - (pear ** 2).sum() / (len(d) - k)) <= 1e-10
    assert dt["observed zeros"] == (d.y == 0).sum()
    assert abs(dt["expected zeros (conditional)"] - ((th / (th + mu)) ** th).sum()) <= 1e-8
    sim = fv["simulated"]
    rq = (np.array(sim["less"]) + np.array(sim["U"]) * (np.array(sim["equal"]) + 1)) / (sim["nsim"] + 1)
    assert np.allclose(rq, sim["residual"], rtol=0, atol=1e-14)
    assert 0 < min(rq) and max(rq) < 1
    with pytest.raises(Refused) as e:
        MS.recommendation_action("claim_zero_inflation")
    assert e.value.rid == "l12.zero_inflation_claim"
    assert "not evidence of zero inflation" in next(t for t in res.tables if t.name == "Residual diagnostics").notes
