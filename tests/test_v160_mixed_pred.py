"""v1.6.0 workstream E - L09 contrasts, L10 predictions / VPC, L12 cluster influence against independent oracles
(PF118 pred_oracle.py closed forms + scipy QUADPACK; PF113 lmm_oracle.py; PF114 glmm_oracle.py). Never the app's own
numbers as truth; app estimates are inputs to closed-form recomputation (CF / QUAD tiers, predeclared in PF118)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from statexplore.analysis import mixed as MX
from statexplore.analysis import mixed_struct as MS
from statexplore.analysis import model_builder as MB
from statexplore.core.refusals import Refused

from tests.test_v160_mixed_builder import load as _load

pytestmark = pytest.mark.r
V = Path(__file__).parent / "fixtures" / "v160"


def _mod(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    import sys
    sys.modules[name] = m          # dataclasses in the oracle resolve their module
    s.loader.exec_module(m)
    return m


PO = _mod("pf118_oracle", V / "PF118_pred_vpc" / "pred_oracle.py")
LO = _mod("pf113_lmm_oracle", V / "PF113_struct_lmm" / "lmm_oracle.py")
GO = _mod("pf114_glmm_oracle", V / "PF114_glmm" / "glmm_oracle.py")
G = dict(method="REML", inference="satterthwaite")
GL = dict(method="ML", inference="z")


def load(tmp_path, pf, csv, **kw):
    return _load(tmp_path, pd.read_csv(V / pf / f"{csv}.csv"), f"{csv}.csv", **kw), pd.read_csv(V / pf / f"{csv}.csv")


def fit(r_session, ds, f, opts, **kw):
    m = MB.parse_formula(f, set(ds.variables), **kw)
    res, _ = MS.run(r_session, ds, MX.MixedSpec.from_model(m), opts)
    assert res.status.value in ("ok", "warning"), res.messages
    return m, res


def table(res, name):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)


def test_L10_gaussian_predictions_vpc_at_x_and_blups(r_session, tmp_path):
    ds, d = load(tmp_path, "PF113_struct_lmm", "slopes")
    rows = [{"x1": 0.5, "x2": 0.0, "group": 3}, {"x1": -1.0, "x2": 1.0, "group": None}]
    m, res = fit(r_session, ds, "y ~ x1 + x2 + (1 + x1 | group)",
                 MS.StructOptions(predict=rows, vpc=True, vpc_at=[{"x1": 0.0}, {"x1": 1.5}]), **G)
    fv = res.values["fit"]
    b = np.array([fv["beta"][k] for k in fv["beta_names"]])
    Vb = np.array(fv["V"], float)
    Gm, s2 = np.array(fv["G"][0]["matrix"], float), fv["sigma2"]
    # oracle BLUPs at the app's variance parameters (closed form)
    lmm = LO.LMM(d.y, np.column_stack([np.ones(len(d)), d.x1, d.x2]),
                 [LO.Block(d.group.astype(str).to_numpy(), np.column_stack([np.ones(len(d)), d.x1]))])
    u = lmm.blups([Gm], s2, b)[0]
    lev = list(lmm.blocks[0].levels)
    pr = table(res, "Predictions")
    X = np.array([[1, 0.5, 0.0], [1, -1.0, 1.0]])
    eta = X @ b
    se = np.sqrt(np.einsum("ij,jk,ik->i", X, Vb, X))
    assert np.allclose(pr.eta_fixed, eta, rtol=1e-10) and np.allclose(pr.se_eta_fixed, se, rtol=1e-10)
    cond = eta[0] + u[lev.index("3")] @ np.array([1, 0.5])
    assert abs(pr.conditional[0] - cond) <= 1e-6 * max(1, abs(cond))        # BLUP at PAR-derived precision
    assert pr.conditional[1] == pytest.approx(eta[1], rel=1e-12)              # new group: u = 0
    assert pr.marginal[1] == pytest.approx(eta[1], rel=1e-12)                 # identity link: marginal = fixed
    z = stats.norm.ppf(0.975)
    assert np.allclose(pr.fixed_ci_low, eta - z * se, rtol=1e-10)
    assert "fixed-effect uncertainty only" in next(t for t in res.tables if t.name == "Predictions").notes
    vp = table(res, "Variance partition (VPC)")
    for i, x1 in enumerate((0.0, 1.5), 1):
        blocks, tot = PO.vpc_gaussian([np.array([1, x1])], [Gm], s2)
        r = vp[(vp.row == i) & (vp.block_id == "re:group:1+x1")]
        assert r.vpc.iloc[0] == pytest.approx(blocks[0], rel=1e-10)


def test_L10_vpc_crossed_components(r_session, tmp_path):
    ds, d = load(tmp_path, "PF113_struct_lmm", "crossed")
    m, res = fit(r_session, ds, "y ~ x + (1 | rater) + (1 | item)", MS.StructOptions(vpc=True),
                 crossed=[("rater", "item")], **G)
    fv = res.values["fit"]
    Gs = [np.array(g["matrix"], float) for g in fv["G"]]
    blocks, tot = PO.vpc_gaussian([np.array([1.0])] * 2, Gs, fv["sigma2"])
    vp = table(res, "Variance partition (VPC)")
    assert vp.vpc.tolist()[:2] == pytest.approx(blocks, rel=1e-10)
    assert vp.vpc.iloc[2] == pytest.approx(tot, rel=1e-10)


def test_L10_poisson_offset_marginal_and_observation_vpc(r_session, tmp_path):
    ds, d = load(tmp_path, "PF114_glmm", "pois_ri")
    rows = [{"x": 0.3, "e": 2.0, "g": 5}, {"x": 0.3, "e": 2.0, "g": None}]
    m, res = fit(r_session, ds, "y ~ x + (1 | g) + offset(log(e))",
                 MS.StructOptions(predict=rows, vpc=True, vpc_at=[{"x": 0.3, "e": 2.0}]),
                 family="poisson", approximation="aghq", **GL)
    fv = res.values["fit"]
    b = np.array([fv["beta"][k] for k in fv["beta_names"]])
    s2u = np.array(fv["G"][0]["matrix"], float)[0, 0]
    eta = b[0] + 0.3 * b[1] + np.log(2.0)                    # offset once
    pr = table(res, "Predictions")
    assert pr.eta_fixed[0] == pytest.approx(eta, rel=1e-12)
    assert pr.fixed_only[0] == pytest.approx(2.0 * np.exp(b[0] + 0.3 * b[1]), rel=1e-12)
    closed = np.exp(eta + s2u / 2)                                       # lognormal mean, exact
    assert abs(pr.marginal[1] - closed) <= 1e-6 and abs(pr.marginal[1] - PO.marginal(eta, [1.0], [[s2u]], "log")) <= 1e-6
    assert pr.marginal_node_check[1] < 1e-8
    # conditional mode of group 5 at the app's estimates (oracle Newton mode of the same integrand)
    om = GO.GLMM(d.y, np.column_stack([np.ones(len(d)), d.x]), np.ones((len(d), 1)), d.g, GO.Family("poisson"),
                 np.log(d.e))
    r = om.rows[list(om.levels).index("5")]
    uhat, _ = om._mode(r, (om.X @ b + om.off)[r], np.array([[1 / s2u]]))
    assert abs(pr.conditional[0] - np.exp(eta + uhat[0])) <= 1e-6 * np.exp(eta + uhat[0])
    vp = table(res, "Variance partition (VPC)")
    assert vp.vpc.iloc[0] == pytest.approx(PO.vpc_poisson_obs(s2u, eta), rel=1e-10)


def test_L10_probit_marginal_closed_form_and_latent_vpc(r_session, tmp_path):
    ds, d = load(tmp_path, "PF114_glmm", "bin_probit")
    m, res = fit(r_session, ds, "y ~ x + (1 | g)",
                 MS.StructOptions(predict=[{"x": 0.5, "g": None}], vpc=True),
                 family="binomial", link="probit", approximation="laplace", **GL)
    fv = res.values["fit"]
    b = np.array([fv["beta"][k] for k in fv["beta_names"]])
    s2u = np.array(fv["G"][0]["matrix"], float)[0, 0]
    eta = b[0] + 0.5 * b[1]
    pr = table(res, "Predictions")
    assert abs(pr.marginal[0] - stats.norm.cdf(eta / np.sqrt(1 + s2u))) <= 1e-6      # exact probit identity
    assert pr.marginal[0] != pytest.approx(stats.norm.cdf(eta), abs=1e-3)            # != inverse link of x'b
    vp = table(res, "Variance partition (VPC)")
    assert vp.vpc.iloc[0] == pytest.approx(PO.vpc_latent(s2u, "probit"), rel=1e-10)


def test_L10_refusals(tmp_path):
    ds, d = load(tmp_path, "PF113_struct_lmm", "slopes")
    names = set(ds.variables)
    m = MB.parse_formula("y ~ x1 + x2 + (1 + x1 | group)", names, **G)
    s = MX.MixedSpec.from_model(m)
    for opts, rid in ((MS.StructOptions(vpc=True), "l10.vpc.universal_scalar"),
                      (MS.StructOptions(predict=[{"x1": 99.0, "x2": 0.0, "group": None}]), "l10.pred.extrapolation"),
                      (MS.StructOptions(predict=[{"x1": 0.0, "group": None}]), "l10.pred.extrapolation"),
                      (MS.StructOptions(interval_label="full"), "l10.pred.unsupported_pi"),
                      (MS.StructOptions(contrasts=[{"label": "bad", "weights": {"col:x9": 1.0}}]), "l09.alias")):
        with pytest.raises(Refused) as e:
            MS.validate(ds, s, opts)
        assert e.value.rid == rid
    ds2, _ = load(tmp_path, "PF114_glmm", "nb2_ri")
    m2 = MB.parse_formula("y ~ x + (1 | g)", set(ds2.variables), family="nb2", approximation="laplace", **GL)
    with pytest.raises(Refused) as e:
        MS.validate(ds2, MX.MixedSpec.from_model(m2), MS.StructOptions(vpc=True, vpc_at=[{"x": 0.0}]))
    assert e.value.rid == "l10.icc.obs_scale_unverified"


def test_L09_simple_slope_contrast_with_satterthwaite_df(r_session, tmp_path):
    ds, d = load(tmp_path, "PF113_struct_lmm", "slopes")
    w = {"col:x1": 1.0, "col:x1*x2": 1.0}                      # slope of x1 at x2 = 1
    m, res = fit(r_session, ds, "y ~ x1 * x2 + (1 + x1 | group)",
                 MS.StructOptions(contrasts=[{"label": "x1 at x2 = 1", "weights": w}]), **G)
    fv = res.values["fit"]
    names = fv["beta_names"]
    b = np.array([fv["beta"][k] for k in names])
    Vb = np.array(fv["V"], float)
    c = np.zeros(len(names))
    des = res.values["design"]
    for col, wt in w.items():
        c[des["columns"].index(col)] = wt
    ct = table(res, "Contrasts").iloc[0]
    assert ct.estimate == pytest.approx(c @ b, rel=1e-12)
    assert ct.se == pytest.approx(np.sqrt(c @ Vb @ c), rel=1e-10)
    X = np.column_stack([np.ones(len(d)), d.x1, d.x2, d.x1 * d.x2])
    lmm = LO.LMM(d.y, X, [LO.Block(d.group.astype(str).to_numpy(), np.column_stack([np.ones(len(d)), d.x1]))])
    df_o = lmm.satterthwaite(lmm.phi_of([np.array(fv["G"][0]["matrix"], float)], fv["sigma2"]), c, True)
    assert abs(ct.df / df_o - 1) <= 1e-3                                     # PAR df tier


def test_L12_cluster_deletion_influence_vs_independent_refits(r_session, tmp_path):
    ds, d = load(tmp_path, "PF113_struct_lmm", "crossed")
    m, res = fit(r_session, ds, "y ~ x + (1 | rater) + (1 | item)", MS.StructOptions(influence=True, diagnostics=False),
                 crossed=[("rater", "item")], **G)
    inf = table(res, "Cluster-deletion influence")
    assert len(inf) == 30 and set(inf.status) <= {"ok", "warning", "failed"}
    fv = res.values["fit"]
    b = np.array([fv["beta"][k] for k in fv["beta_names"]])
    Vi = np.linalg.inv(np.array(fv["V"], float))
    for lev in ("1", "17", "30"):
        sub = d[d.rater.astype(str) != lev]
        lmm = LO.LMM(sub.y, np.column_stack([np.ones(len(sub)), sub.x]),
                     [LO.Block(sub.rater.astype(str).to_numpy(), np.ones((len(sub), 1))),
                      LO.Block(sub.item.astype(str).to_numpy(), np.ones((len(sub), 1)))])
        bo = lmm.fit(True)["beta"]
        cd = (b - bo) @ Vi @ (b - bo) / 2
        r = inf[inf.cluster == lev].iloc[0]
        assert r.status in ("ok", "warning") and abs(r.cooks_distance - cd) <= 1e-3 * max(1, cd)
    assert "never dropped" in next(t for t in res.tables if t.name == "Cluster-deletion influence").notes


def test_L12_plot_data_trajectory_and_caterpillar(r_session, tmp_path):
    """Figures are verified through their underlying data: trajectory curves (fixed-only exp(x'b + log e), marginal =
    lognormal mean exp(x'b + log e + s2/2), closed form) and caterpillar intervals (mode +/- 1.96 conditional SD)."""
    ds, d = load(tmp_path, "PF114_glmm", "pois_ri")
    m, res = fit(r_session, ds, "y ~ x + (1 | g) + offset(log(e))", MS.StructOptions(trajectory_x="x"),
                 family="poisson", approximation="laplace", **GL)
    assert len(res.plots) == 3, res.messages
    fv = res.values["fit"]
    b = np.array([fv["beta"][k] for k in fv["beta_names"]])
    s2u = np.array(fv["G"][0]["matrix"], float)[0, 0]
    tr = fv["plot_data"]["trajectory"]
    x = np.array(tr["x"])
    assert x[0] == pytest.approx(d.x.min()) and x[-1] == pytest.approx(d.x.max()) and len(x) == 41
    assert np.allclose(tr["fixed_only"], np.exp(b[0] + b[1] * x), rtol=1e-12)           # exposure 1: log(1) = 0
    assert np.allclose(tr["marginal"], np.exp(b[0] + b[1] * x + s2u / 2), rtol=1e-9)
    cp = pd.DataFrame(fv["plot_data"]["caterpillar"])
    re = pd.DataFrame(fv["ranef"])
    assert set(cp.block_id) == {"re:g:1"} and len(cp) == len(re) == 40
    assert np.allclose(np.sort(cp.hi - cp.lo), np.sort(2 * 1.96 * re.cond_sd), rtol=1e-12)
