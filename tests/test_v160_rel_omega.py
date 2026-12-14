"""v1.6.0 workstream B: R02 omega total, R03 omega hierarchical (OWN-160-07), R06 ordinal / latent reliability, R08
omega intervals. Fixture PF108 (generator + expected.json from numpy/scipy + reference_r.json from a native R script
with the oracle library: polycor, psych replay, lavaan) committed before the application was run against it.

Tiers (binding CONTRACTS 0.1 / section 2): OBJ for the factanal objective (oracle evaluates the objective at the app's
estimates: rel 1e-9; app objective within 1e-6 of the oracle's independent optimum); PAR abs 1e-4 for loadings and
omega; ROT for SL / bifactor loadings (abs 1e-4) and the rotation criterion (rel 1e-6); R06 thresholds CF, polychoric r
PAR vs an independent pairwise bivariate-normal ML and vs polycor; Green-Yang SF (rel 1e-7) at identical inputs.

Predeclared R03 calibration (OWN-160-09, written before the first app run): on matrices whose sample correlation is
EXACTLY the population matrix, omega_h recovers the population value within abs 2e-3 for Schmid-Leiman on the
higher-order matrices hier3 / hier4 and for the exploratory bifactor rotation on bif3. A failure ships R03 as a typed
refusal with the evidence attached (never a widened tolerance).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import v160_rel_oracle as O
from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.analysis.route_refusals import RouteRefusal
from statexplore.core.importers import import_file
from statexplore.core.schema import Status

FIX = Path(__file__).parent / "fixtures" / "v160" / "PF108_omega_ordinal"
EXP = json.loads((FIX / "expected.json").read_text())["cases"]
REF = json.loads((FIX / "reference_r.json").read_text())
EXP.update(json.loads((FIX / "expected_add1.json").read_text())["cases"])            # append-only addendum (ord5b)
REF.update({k: v for k, v in json.loads((FIX / "reference_add1_r.json").read_text()).items() if k == "ord5b"})
CAL_TOL = 2e-3


def cf(a, o, tol=1e-10):
    a, o = np.asarray(a, float), np.asarray(o, float)
    assert np.all(np.abs(a - o) <= tol * np.maximum(1, np.abs(o))), (a, o, np.max(np.abs(a - o)))


def tab(res, name):
    t = [t for t in res.tables if t.name == name]
    assert len(t) == 1, [x.name for x in res.tables]
    return pd.DataFrame(t[0].rows, columns=t[0].columns)


def ordinal_ds(name):
    d = import_file(FIX / f"{name}.csv")
    for v in list(d.variables):
        d.set_variable_field(v, "measure", "ordinal")
    return d


def run(session, d, key, opts=None, internal=None, **vars_):
    return run_analysis(session, d, BY_KEY[key], {k: list(v) for k, v in vars_.items()}, opts or {},
                        internal=internal)[0]


class NoR:
    def new_plot_path(self):
        raise AssertionError

    def run(self, *a, **k):
        raise AssertionError("a refused configuration reached the R session")


@pytest.fixture(scope="module")
def sess(r_worker, tmp_path_factory):
    from statexplore.analysis.session import RSession

    return RSession(r_worker, tmp_path_factory.mktemp("relo") / "rs")


def sup(res):
    return res.values["supplement"]["reliability"]


# --------------------------------------------------------------------------------------------------------- R02

def test_R02_omega_one500_obj_par_and_variants(sess):
    d = import_file(FIX / "one500.csv")
    e = EXP["one500"]
    res = run(sess, d, "rel_omega", {"ci": "none", "weights": "1, 1, 1, 2, 2, 2"}, items=list(d.variables))
    assert res.status is Status.OK
    v = sup(res)
    X = pd.read_csv(FIX / "one500.csv").to_numpy(float)
    R = np.corrcoef(X, rowvar=False)
    lam, psi = np.array(v["lambda_std"]), np.array(v["psi_std"])
    cf(O.ml_objective(R, lam, psi), v["objective"], 1e-9)              # OBJ: objective at the app's estimates
    assert abs(v["objective"] - e["objective"]) <= 1e-6                 # OBJ: vs the oracle's independent optimum
    cf(lam, e["lambda_std"], 1e-4); cf(psi, e["psi_std"], 1e-4)        # PAR
    c = tab(res, "Omega coefficients")
    cf(c.estimate, [e["omega_obs"], e["omega_model"], e["omega_std_obs"], e["omega_std_model"], e["omega_w_obs"],
                    e["omega_w_model"]], 1e-4)
    # direct formula at the app's own loadings (CF): the coefficient is exactly the declared function of the fit
    S = np.cov(X, rowvar=False)
    s = np.sqrt(np.diag(S))
    cf(c.estimate[:2], O.omega_from(lam * s, psi * s ** 2, S))
    cf(tab(res, "Factor loadings").omega_if_deleted, e["omega_if_deleted"], 1e-4)
    st = tab(res, "Optimizer starts")
    assert len(st) == 10 and st.selected.sum() == 1
    assert st.objective[st.selected].iloc[0] == min(st.objective[st.converged])


def test_R02_heywood_refused_not_clipped(sess):
    d = import_file(FIX / "heywood.csv")
    assert EXP["heywood"]["at_bound"] is True                           # oracle: the ML optimum is at the bound
    res = run(sess, d, "rel_omega", {"ci": "none"}, items=list(d.variables))
    assert res.status is Status.INVALID and res.values["refusal"]["id"] == "r02.omega.heywood"
    assert "h1" in res.values["refusal"]["detail"]


def test_R02_nonconvergence_refused(sess):
    d = import_file(FIX / "one500.csv")
    res = run(sess, d, "rel_omega", {"ci": "none"}, internal={"fa_opt_maxit": 1}, items=list(d.variables))
    assert res.status is Status.INVALID and res.values["refusal"]["id"] == "r02.omega.nonconvergence"


@pytest.mark.parametrize("opts,n,rid", [
    ({}, 2, "r02.omega.underidentified"),
    ({"correlated_errors": "y1 ~~ y2"}, 6, "r02.omega.correlated_errors"),
    ({"ci": "wald"}, 6, "r08.ci.unverified_method"),
    ({"sample_rule": "pairwise"}, 6, "r01.alpha.pairwise"),
])
def test_R02_refusals_before_r(opts, n, rid):
    d = import_file(FIX / "one500.csv")
    with pytest.raises(RouteRefusal) as ei:
        run(NoR(), d, "rel_omega", opts, items=list(d.variables)[:n])
    assert ei.value.refusal_id == rid


def test_R02_ordinal_items_need_explicit_interval_treatment(sess):
    d = ordinal_ds("ord4")
    with pytest.raises(RouteRefusal) as ei:
        run(NoR(), d, "rel_omega", {"ci": "none"}, items=list(d.variables))
    assert ei.value.refusal_id == "r02.omega.ordinal_unconfirmed"
    res = run(sess, d, "rel_omega", {"ci": "none", "ordinal_as_interval": True}, items=list(d.variables))
    assert res.status in (Status.OK, Status.WARNING)


def test_R08_omega_bca_bootfix(sess):
    d = import_file(FIX / "one500.csv")
    res = run(sess, d, "rel_omega", {"ci": "bca", "boot": 200, "seed": 13, "if_deleted": False},
              internal={"keep_index": True}, items=list(d.variables))
    bt = sup(res)["bootstrap"]
    X = pd.read_csv(FIX / "one500.csv").to_numpy(float)

    def omega(Xb):
        S = np.cov(Xb, rowvar=False)
        s = np.sqrt(np.diag(S))
        f = O.ml_fit(np.corrcoef(Xb, rowvar=False), starts=3)
        return np.nan if f["at_bound"] else O.omega_from(f["lambda"] * s, f["psi"] * s ** 2, S)[0]
    idx = np.array(bt["index"])
    reps = np.array([omega(X[i - 1]) for i in idx])
    app = np.array(bt["replicates"][0], float)
    assert np.isnan(reps).sum() == np.isnan(app).sum() == 0
    cf(app, reps, 1e-4)                                                  # PAR per replicate (refits)
    c = tab(res, "Omega coefficients")
    assert c.replicates_invalid[0] == 0 and c.replicates_valid[0] == 200 and c.ci_status[0] == "ok"
    # the interval is the BCa formula applied to the app's replicate and jackknife values (CF): jackknife recomputed
    jack = np.array([omega(np.delete(X, i, 0)) for i in range(len(X))])
    lo, hi = O.bca(c.estimate[0], app, jack, 0.95)
    assert abs(c.ci_low[0] - lo) <= 1e-4 and abs(c.ci_high[0] - hi) <= 1e-4


def test_R08_unstable_bootstrap_withholds_interval(sess, tmp_path):
    # near-Heywood: one item almost a copy of the factor, n = 40 -> many replicates at the bound
    rng = np.random.default_rng(2)          # seed chosen so that the FULL-sample oracle fit is admissible
    f = rng.normal(size=40)
    X = np.column_stack([f + rng.normal(0, .15, 40), f + rng.normal(0, 1.2, 40), f + rng.normal(0, 1.2, 40),
                         f + rng.normal(0, 1.5, 40)])
    assert not O.ml_fit(np.corrcoef(X, rowvar=False))["at_bound"]
    p = tmp_path / "nh.csv"
    pd.DataFrame(X, columns=list("abcd")).to_csv(p, index=False)
    d = import_file(p)
    res = run(sess, d, "rel_omega", {"ci": "percentile", "boot": 200, "seed": 2, "if_deleted": False},
              items=list("abcd"))
    assert res.status is not Status.INVALID, res.messages
    c = tab(res, "Omega coefficients")
    assert c.replicates_invalid[0] > 0.05 * 200
    assert pd.isna(c.ci_low[0]) and c.ci_refusal_id[0] == "r08.ci.unstable_bootstrap"
    assert "withheld" in c.ci_status[0] and not pd.isna(c.estimate[0])


# --------------------------------------------------------------------------------------------------------- R03

@pytest.mark.parametrize("case,g", [("hier3", 3), ("hier4", 4)])
def test_R03_schmid_leiman_calibration_and_independent_sl(sess, case, g):
    d = import_file(FIX / f"{case}.csv")
    res = run(sess, d, "rel_omega_h", {"groups": g}, items=list(d.variables))
    assert res.status is Status.OK, res.messages
    v = sup(res)
    pop = EXP[case]["population"]
    assert abs(v["omega_h"] - pop["omega_h"]) <= CAL_TOL                      # predeclared calibration
    # psych::omega replay in a separate native R process (same options)
    cf(v["omega_h"], REF[case]["psych_omega_h"], 1e-9)
    cf(v["detail"]["psych_omega_h"], REF[case]["psych_omega_h"], 1e-9)
    # independent Schmid-Leiman from the app's own first-order oblique solution
    P = np.column_stack(v["detail"]["oblique"])
    Phi = np.column_stack(v["detail"]["phi"])
    gl, grp, gam = O.schmid_leiman(P, Phi)
    cf(np.abs(gam), np.abs(v["detail"]["second_order"]), 1e-4)
    cf(np.abs(gl), np.abs(v["general"]), 1e-4)
    R = np.corrcoef(pd.read_csv(FIX / f"{case}.csv").to_numpy(float), rowvar=False)
    hs = O.hier_stats(np.array(v["general"]), np.column_stack(v["group"]), R, np.array(v["u2"]))
    cf([v["omega_h"], v["omega_t"], v["ecv"]], [hs["omega_h"], hs["omega_t"], hs["ecv"]])
    cf(v["omega_hs"], hs["omega_hs"])
    assert "exploratory" in tab(res, "Omega hierarchical").solution[0].lower()


def test_R03_bifactor_calibration_and_rotation_criterion(sess):
    d = import_file(FIX / "bif3.csv")
    res = run(sess, d, "rel_omega_h", {"groups": 3, "method": "bifactor"}, items=list(d.variables))
    assert res.status is Status.OK, res.messages
    v = sup(res)
    assert abs(v["omega_h"] - EXP["bif3"]["population"]["omega_h"]) <= CAL_TOL   # predeclared calibration
    L = np.column_stack([v["general"]] + v["group"])
    L0 = np.column_stack(v["detail"]["unrotated"])
    Th = np.column_stack(v["detail"]["Th"])
    cf(L0 @ Th, L, 1e-8)                                                       # rotated = unrotated x Th
    cf(O.bifactor_criterion(L), v["detail"]["criterion"], 1e-6)               # ROT: criterion recomputed
    # oracle-only: lavaan confirmatory bifactor on the same data (OWN-160-07: informational, not an app route)
    assert abs(REF["bif3"]["lavaan_cfa_omega_h"] - EXP["bif3"]["population"]["omega_h"]) < 1e-6
    st = tab(res, "Rotation starts")
    assert len(st) == 10 and st.criterion[st.selected].iloc[0] == min(st.criterion[st.converged])


@pytest.mark.parametrize("opts,rid", [
    ({"groups": 2}, "r03.omega_h.two_group_factors"),
    ({"method": "cfa_bifactor"}, "r03.omega_h.cfa_bifactor"),
    ({"method": "unrotated"}, "r03.omega_h.unidentified"),
])
def test_R03_refusals_before_r(opts, rid):
    d = import_file(FIX / "hier3.csv")
    with pytest.raises(RouteRefusal) as ei:
        run(NoR(), d, "rel_omega_h", opts, items=list(d.variables))
    assert ei.value.refusal_id == rid


def test_R03_inadmissible_refused(sess, tmp_path):
    df = pd.read_csv(FIX / "hier3.csv")
    df["h2"] = df["h1"] + np.random.default_rng(3).normal(0, 0.01, len(df))     # near-duplicate item -> Heywood
    p = tmp_path / "bad.csv"
    df.to_csv(p, index=False)
    d = import_file(p)
    res = run(sess, d, "rel_omega_h", {"groups": 3}, items=list(d.variables))
    assert res.status is Status.INVALID and res.values["refusal"]["id"] == "r03.omega_h.inadmissible"


# --------------------------------------------------------------------------------------------------------- R06

@pytest.mark.parametrize("case", ["ord5b", "ord4", "bin5"])
def test_R06_ordinal_latent_and_green_yang(sess, case):
    d = ordinal_ds(case)
    e = EXP[case]
    res = run(sess, d, "rel_ordinal", {}, items=list(d.variables))
    assert res.status is Status.OK, res.messages
    v = sup(res)
    k = e["k"]
    for j in range(k):
        cf(v["tau"][j], e["tau"][j])                                         # thresholds CF
    rho = np.column_stack(v["rho"])
    cf(rho, e["rho"], 1e-4)                                                  # PAR vs independent pairwise ML
    cf(rho, np.column_stack(REF[case]["polychor"]), 1e-4)                    # PAR vs polycor (native, oracle lib)
    cf(v["ordinal_alpha"], k / (k - 1) * (1 - k / rho.sum()))                # CF on the app's matrix
    lam = O.uls_one_factor(rho)
    cf(v["lambda"], lam, 1e-4)                                               # PAR: ULS of the same matrix
    cf(v["omega_latent"], lam.sum() ** 2 / (lam.sum() ** 2 + (1 - lam ** 2).sum()), 1e-4)
    gy = O.green_yang([np.array(t) for t in v["tau"]], [np.diff(s) for s in v["scores"]], np.array(v["lambda"]), rho)
    cf(v["green_yang"], gy[0], 1e-7)                                         # SF at identical inputs
    cf([v["gy_true_var"], v["gy_total_var"]], gy[1:], 1e-7)
    c = tab(res, "Ordinal reliability")
    assert list(c.scale) == ["latent response", "latent response", "observed sum score"]
    assert v["tetrachoric"] is (case == "bin5")


def test_R06_green_yang_formula_matches_known_dgp():
    """The latent-to-observed mapping: the oracle's population Green-Yang value equals a large-n simulation of the
    observed-score reliability var(E[X|f]) / var(X) (MC tier: within 3 MCSE; generator recorded both)."""
    e = EXP["ord5"]
    assert abs(e["population_green_yang"] - e["simulated_green_yang"]) <= 3 * e["simulated_green_yang_mcse"]


@pytest.mark.parametrize("case", ["sparse", "ord5"])
def test_R06_sparse_cells_refused(sess, case):
    d = ordinal_ds(case)
    res = run(sess, d, "rel_ordinal", {}, items=list(d.variables))
    assert res.status is Status.INVALID and res.values["refusal"]["id"] == "r06.polychoric.sparse_cell"


def test_R06_non_pd_refused(sess, tmp_path):
    # three binary items: x2 and x3 nested in x1 and nearly exclusive -> pairwise tetrachorics not jointly PD
    rows = ([(1, 1, 0)] * 60 + [(1, 0, 1)] * 60 + [(1, 0, 0)] * 170 + [(0, 0, 0)] * 300 + [(0, 1, 0)] * 2 +
            [(0, 0, 1)] * 2 + [(1, 1, 1)] * 2 + [(0, 1, 1)] * 1)
    X = np.array(rows, float)
    rho = np.eye(3)
    for i in range(3):
        for j in range(i + 1, 3):
            rho[i, j] = rho[j, i] = O.polychoric_pair(X[:, i] + 1, X[:, j] + 1, 2, 2)
    assert np.linalg.eigvalsh(rho).min() < 0                                 # the adversarial is non-PD (oracle)
    p = tmp_path / "npd.csv"
    pd.DataFrame(X, columns=["x1", "x2", "x3"]).astype(int).to_csv(p, index=False)
    d = ordinal_ds_path(p)
    res = run(sess, d, "rel_ordinal", {}, items=["x1", "x2", "x3"])
    assert res.status is Status.INVALID and res.values["refusal"]["id"] == "r06.polychoric.non_pd"


def ordinal_ds_path(p):
    d = import_file(p)
    for v in list(d.variables):
        d.set_variable_field(v, "measure", "ordinal")
    return d


def test_R06_latent_as_observed_refused():
    d = ordinal_ds("ord4")
    with pytest.raises(RouteRefusal) as ei:
        run(NoR(), d, "rel_ordinal", {"estimand": "observed_from_latent"}, items=list(d.variables))
    assert ei.value.refusal_id == "r06.latent_as_observed"


def test_R08_ordinal_percentile_bootfix(sess):
    d = ordinal_ds("bin5")
    res = run(sess, d, "rel_ordinal", {"ci": "percentile", "boot": 200, "seed": 21}, internal={"keep_index": True},
              items=list(d.variables))
    v = sup(res)
    X = pd.read_csv(FIX / "bin5.csv").to_numpy(float) + 1
    idx = np.array(v["bootstrap"]["index"])
    app = np.array(v["bootstrap"]["replicates"][0], float)                   # ordinal alpha per replicate
    for b in range(0, 200, 20):                                              # every 20th replicate recomputed
        Xb = X[idx[b] - 1]
        rho = np.eye(5)
        for i in range(5):
            for j in range(i + 1, 5):
                rho[i, j] = rho[j, i] = O.polychoric_pair(Xb[:, i], Xb[:, j], 2, 2)
        cf(app[b], 5 / 4 * (1 - 5 / rho.sum()), 1e-4)
    c = tab(res, "Ordinal reliability")
    lo, hi = O.percentile(app, 0.95)
    cf([c.ci_low[0], c.ci_high[0]], [lo, hi])
