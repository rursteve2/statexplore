"""v1.6.0 workstream F - L06 within-between, L07 growth, L08 residual covariance / spline / nonlinear growth fitted by
the app against PF115 / PF116 (committed before these runs, c330fe3): independent numpy oracle (expected_oracle.json,
tests/v160_long_oracle.py) and native R (reference_r.json). Tiers predeclared (CONTRACTS.md 0.1; fixture READMEs):
OBJ, PAR, EXACT; nonlinear: PAR vs the independent Lindstrom-Bates implementation + logLik abs 1e-5."""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis import long_struct as LS
from statexplore.analysis import mixed_struct as MS
from statexplore.core.importers import import_file

sys.path.insert(0, str(Path(__file__).parent))
import v160_long_oracle as O  # noqa: E402

pytestmark = pytest.mark.r
F115 = Path(__file__).parent / "fixtures" / "v160" / "PF115_within_growth"
F116 = Path(__file__).parent / "fixtures" / "v160" / "PF116_covariance"
E115 = json.loads((F115 / "expected_oracle.json").read_text())["cases"]
R115 = json.loads((F115 / "reference_r.json").read_text())
E116 = json.loads((F116 / "expected_oracle.json").read_text())["cases"]
R116 = json.loads((F116 / "reference_r.json").read_text())
IDS = {"pid", "sid", "subj", "arm", "plant", "unit"}


def load(tmp_path, folder, name):
    p = tmp_path / name
    shutil.copyfile(folder / name, p)
    ds = import_file(p)
    for c in ds.variables:
        ds.set_variable_field(c, "measure", "nominal" if c in IDS else "continuous")
    return ds


def par(a, o, what):
    assert abs(a - o) <= 1e-4 * max(1, abs(o)), (what, a, o)


def rel(a, o, tol, what):
    assert abs(a / o - 1) <= tol, (what, a, o)


def table(res, name):
    t = next(t for t in res.tables if t.name == name)
    return pd.DataFrame(t.rows, columns=t.columns)


def fixed(res):
    return table(res, "Fixed effects").set_index("column_id")


def contrasts(res):
    out = {}
    for name in LS.CONTRAST_TABLES.values():
        if any(t.name == name for t in res.tables):
            for _, r in table(res, name).iterrows():
                out[r.contrast_id] = r
    return out


def check_contrasts(res, exp, *, df=True, ref=None):
    got = contrasts(res)
    assert set(exp) <= set(got), sorted(set(exp) - set(got))
    for k, o in exp.items():
        a = got[k]
        par(a.estimate, o["estimate"], k)
        rel(a.se, o["se"], 1e-3, k)
        if df and "df" in o:
            rel(a.df, o["df"], 1e-3, k)
        if ref is not None and k in ref:
            par(a.estimate, ref[k]["estimate"], k)
            rel(a.se, ref[k]["se"], 1e-3, k)
    return got


def ok(res):
    assert res.status.value in ("ok", "warning"), res.messages
    return res


# --------------------------------------------------------------------------------------------- L06 within-between

WB = {"W1_wb_reml": dict(), "W2_wb_ml": dict(method="ML"), "W3_mundlak_reml": dict(param="mundlak"),
      "W4_wb_elig_reml": dict(elig=[{"variable": "visit", "op": "<=", "value": 6}]),
      "W5_wb_grand_person_reml": dict(grand=True), "W6_wb_rs_reml": dict(rs=True)}


def wb_fit(r_session, tmp_path, case, **kw):
    o = WB[case]
    ds = load(tmp_path, F115, "wb.csv")
    if o.get("elig"):        # D04: the analysed rows are the declared eligible rows (the window is also the view filter)
        from statexplore.core.derive import FilterSpec

        ds.add_filter(FilterSpec.from_dict(o["elig"][0]))
    d = LS.make_wb_variables(ds, "x", "pid", eligible=o.get("elig", ()), weight="person",
                             centred_between=o.get("grand", False), confirmed=True)
    if o.get("param") == "mundlak":
        d = dict(d, param="mundlak")
    m = LS.wb_model("y", [d], covariates=["z"], subject="pid", method=o.get("method", "REML"),
                    random_slopes=[d["within"]] if o.get("rs") else (), level2=[("z", "pid")], **kw)
    res, _ = MS.run(r_session, ds, m, MS.StructOptions(plots=False))
    return ds, m, d, ok(res)


@pytest.mark.parametrize("case", list(WB))
def test_L06_within_between_vs_oracle_and_native(r_session, tmp_path, case):
    ds, m, d, res = wb_fit(r_session, tmp_path, case)
    e, r = E115[case], R115[case]
    assert res.kind == LS.KIND and res.n_used == e["n"]                     # EXACT
    a = d["within"] if WB[case].get("param") != "mundlak" else "x"
    names = {"(Intercept)": "col:(Intercept)", "xw": f"col:{a}", "x": f"col:{a}", "xb": f"col:{d['between']}",
             "z": "col:z"}
    fx = fixed(res)
    for k, o in e["beta"].items():
        par(fx.loc[names[k], "estimate"], o, k)
        rel(fx.loc[names[k], "se"], e["se"][k], 1e-3, k)
        if case != "W6_wb_rs_reml":                                          # near-boundary: df not compared
            rel(fx.loc[names[k], "df"], e["df"][k], 1e-3, k)
            rel(fx.loc[names[k], "df"], r["df"][k], 1e-3, k)
    fv = res.values["fit"]
    assert abs(math.sqrt(fv["sigma2"]) - math.sqrt(e["sigma2"])) <= 1e-3 * max(1, math.sqrt(e["sigma2"]))
    # OBJ: the oracle's objective at the app's covariance reproduces the app's logLik; the app is at the optimum
    a_ = O.Gauss  # rebuild the oracle model on the same rows
    exp_mod = _wb_oracle_model(case)
    G = np.array(fv["G"][0]["matrix"], float)
    ll = O.loglik_explicit(exp_mod, R=fv["sigma2"], G=G)[2]
    assert abs(ll - fv["logLik"]) <= 1e-9 * abs(fv["logLik"]), (ll, fv["logLik"])
    assert fv["logLik"] >= e["logLik"] - 1e-6
    del a_
    # contrasts: within / between / contextual (PAR vs oracle and native)
    got = check_contrasts(res, e["contrasts"], df=case != "W6_wb_rs_reml", ref=r["contrasts"])
    # CF: the contextual contrast equals between - within from the app's own beta and full V
    if WB[case].get("param") != "mundlak":
        V = np.array(fv["V"], float)
        nm = list(fv["V_names"])
        L = np.zeros(len(nm))
        L[nm.index(next(rn for c, rn in zip(res.values["design"]["columns"], nm) if c == f"col:{d['between']}"))] = 1
        L[nm.index(next(rn for c, rn in zip(res.values["design"]["columns"], nm) if c == f"col:{d['within']}"))] = -1
        b = np.array([fv["beta"][n] for n in nm])
        c = got["wb1.contextual"]
        assert abs(c.estimate - L @ b) <= 1e-10 * max(1, abs(L @ b))
        assert abs(c.se - math.sqrt(L @ V @ L)) <= 1e-10 * max(1, c.se)
    rec = res.values["long"]["wb_record"][0]
    assert rec["n_analysed"] == e["n"] and rec["n_eligible_observations"] >= e["n"]
    assert rec["weight"] == ("person" if WB[case].get("grand") else None)


def _wb_oracle_model(case):
    import importlib.util

    spec = importlib.util.spec_from_file_location("pf115_exp", F115 / "expected.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    o = WB[case]
    a = mod.wb_data(6 if o.get("elig") else None, "grand" if o.get("grand") else "mean")
    X = np.column_stack([np.ones(len(a)), a.x if o.get("param") == "mundlak" else a.xw, a.xb, a.z])
    Z = np.column_stack([np.ones(len(a)), a.xw]) if o.get("rs") else np.ones((len(a), 1))
    return O.Gauss(a.y, X, a.pid, Z=Z, re="rs" if o.get("rs") else "ri", reml=o.get("method", "REML") == "REML")


def test_L06_wb_glmm_link_scale_vs_native(r_session, tmp_path):
    ds = load(tmp_path, F115, "wb.csv")
    ds.set_variable_field("ybin", "measure", "nominal")
    d = LS.make_wb_variables(ds, "x", "pid", confirmed=True)
    m = LS.wb_model("ybin", [d], covariates=["z"], subject="pid", method="ML", inference="z", family="binomial",
                    approximation="laplace")
    res, _ = MS.run(r_session, ds, m, MS.StructOptions(plots=False))
    ok(res)
    r = json.loads((F115 / "reference_r_addendum.json").read_text())["W7_wb_glmm_all_rows"]
    fx = fixed(res)
    assert res.n_used == r["n"]
    for nm, o in zip(["col:(Intercept)", f"col:{d['within']}", f"col:{d['between']}", "col:z"], r["beta"].values()):
        par(fx.loc[nm, "estimate"], o, nm)
    assert abs(res.values["fit"]["logLik"] - r["logLik"]) <= 1e-5
    c = contrasts(res)["wb1.contextual"]
    par(c.estimate, r["contextual"]["estimate"], "contextual")
    rel(c.se, r["contextual"]["se"], 1e-3, "contextual se")
    assert pd.isna(c.df)                                       # z inference for GLMMs (no invented df)


# --------------------------------------------------------------------------------------------- L07 growth

GROWTH = {
    "G1_linear_rs_reml": dict(form="linear", by=["arm"], random="linear", times=[0, 2, 5, 10], prof=True),
    "G2_quadratic_ri_ml": dict(form="quadratic", method="ML", times=[1, 5, 9]),
    "G3_piecewise1_rs_reml": dict(form="piecewise", knots=[4.0], random="linear", times=[0, 4, 8],
                                  derivative_at=[4.0, 6.0]),
    "G4_piecewise2_by_ri_reml": dict(form="piecewise", knots=[3.0, 6.5], by=["arm"], times=[2, 8], prof=True),
    "G5_ns_ri_reml": dict(form="ns", knots=[3.0, 6.5], times=[1, 5, 9]),
    "G6_bs_ri_ml": dict(form="bs", knots=[5.0], method="ML", times=[2, 7]),
    "G7_linear_by_ri_reml": dict(form="linear", by=["arm"], times=[0, 10], prof=True),
}


def growth_fit(r_session, tmp_path, case, file="growth.csv", **over):
    o = {**GROWTH[case], **over}
    ds = load(tmp_path, F115, file)
    m = LS.build(ds, "score", time="week", units="weeks", subject="sid", form=o["form"], knots=o.get("knots", ()),
                 by=o.get("by", ()), random=o.get("random", "intercept"), method=o.get("method", "REML"))
    lo = {"times": o["times"]}
    if o.get("prof"):
        lo["profiles"] = [{"arm": "A"}, {"arm": "B"}]
    if "derivative_at" in o:
        lo["derivative_at"] = o["derivative_at"]
    opts = MS.StructOptions(plots=False, long=lo)
    res, _ = MS.run(r_session, ds, m, opts)
    return ds, m, res, opts


@pytest.mark.parametrize("case", list(GROWTH))
def test_L07_L08_growth_vs_oracle_and_native(r_session, tmp_path, case):
    ds, m, res, opts = growth_fit(r_session, tmp_path, case)
    ok(res)
    e, r = E115[case], R115[case]
    assert res.n_used == e["n"]
    assert m.growth["origin"] == e["origin"]                     # EXACT: AUD19-04 default origin (6 digits)
    fx = table(res, "Fixed effects")
    if GROWTH[case]["form"] != "ns":                             # ns: basis differs from the oracle's (not compared)
        for i, (k, o) in enumerate(sorted(e["beta"].items(), key=lambda kv: int(kv[0][1:]))):
            par(fx.estimate.iloc[i], o, k)
            rel(fx.se.iloc[i], e["se"][k], 1e-3, k)
            rel(fx.df.iloc[i], e["df"][k], 1e-3, k)
    fv = res.values["fit"]
    assert abs(math.sqrt(fv["sigma2"]) - math.sqrt(e["sigma2"])) <= 1e-3 * max(1, math.sqrt(e["sigma2"]))
    for ga, go in zip(np.sqrt(np.diag(np.array(fv["G"][0]["matrix"], float))), np.sqrt(np.diag(np.array(e["G"])))):
        assert abs(ga - go) <= 1e-3 * max(1, go)
    # logLik: basis-invariant value (REML) vs the oracle's optimum; native lme4 equality
    _, des, _ = MS.validate(ds, m, opts)
    inv = fv["logLik"] + (0.5 * np.linalg.slogdet(des.X.T @ des.X)[1] if m.method == "REML" else 0.0)
    assert inv >= e["logLik_basis_invariant"] - 1e-6 and abs(inv - e["logLik_basis_invariant"]) <= 1e-5, \
        (inv, e["logLik_basis_invariant"])
    assert abs(fv["logLik"] - r["logLik"]) <= 1e-6 + 1e-9 * abs(r["logLik"])
    check_contrasts(res, e["contrasts"], ref=r["contrasts"])
    cg = res.values["long"]["curve_grid"]
    assert cg["units"] == "weeks" and len(cg["curves"]) == (2 if GROWTH[case].get("prof") else 1)


def test_L07_piecewise_continuity_and_slopes_identity(r_session, tmp_path):
    """Continuity at the knot (the basis is continuous by construction: curve from the left = curve from the right)
    and slope after = slope before + change at knot, from the app's tables (CF)."""
    ds, m, res, _ = growth_fit(r_session, tmp_path, "G3_piecewise1_rs_reml")
    c = contrasts(ok(res))
    assert abs(c["slope.p1.s2"].estimate - (c["slope.p1.s1"].estimate + c["knot.p1.k1"].estimate)) <= 1e-12
    assert abs(c["deriv.p1.t4.0.left"].estimate - c["slope.p1.s1"].estimate) <= 1e-12
    assert abs(c["deriv.p1.t4.0.right"].estimate - c["slope.p1.s2"].estimate) <= 1e-12
    from statexplore.analysis import long_basis as LB

    k = m.growth["tokens"][1]
    assert LB.values(k, [4.0 - 1e-12])[0] <= 1e-11 and LB.values(k, [4.0])[0] == 0.0


# ------------------------------------------------------------------------------------- L08 residual covariance

RESID = {
    "C1_cs_reml": ("balanced.csv", "cs", "none", "REML", "satterthwaite"),
    "C2_cs_ml": ("balanced.csv", "cs", "none", "ML", "satterthwaite"),
    "C3_ar1_reml": ("balanced.csv", "ar1", "none", "REML", "satterthwaite"),
    "C4_ar1h_reml": ("balanced.csv", "ar1h", "none", "REML", "satterthwaite"),
    "C5_csh_reml": ("balanced.csv", "csh", "none", "REML", "satterthwaite"),
    "C6_toep_reml": ("balanced.csv", "toep", "none", "REML", "satterthwaite"),
    "C7_us_reml": ("balanced.csv", "us", "none", "REML", "satterthwaite"),
    "C8_us_ml": ("balanced.csv", "us", "none", "ML", "satterthwaite"),
    "C9_hetero_reml": ("balanced.csv", "hetero", "none", "REML", "z"),
    "C10_ri_ar1_reml": ("balanced.csv", "ar1", "intercept", "REML", "z"),
    "C11_ri_ar1_ml": ("balanced.csv", "ar1", "intercept", "ML", "z"),
    "C13_car1_reml": ("irregular.csv", "car1", "none", "REML", "satterthwaite"),
    "C14_ri_car1_reml": ("irregular.csv", "car1", "intercept", "REML", "z"),
    "C15_car1_ml": ("irregular.csv", "car1", "none", "ML", "satterthwaite"),
}


def resid_fit(r_session, tmp_path, case, inference=None):
    file, st, rnd, meth, inf = RESID[case]
    ds = load(tmp_path, F116, file)
    tcol = "week" if file == "balanced.csv" else "time"
    m = LS.build(ds, "y", time=tcol, units="weeks", subject="subj", form="linear", by=["arm"], random=rnd,
                 residual=st, method=meth, inference=inference or inf)
    times = [0.0, 8.0] if file == "balanced.csv" else [0.0]       # 12.0 lies outside the analysed range (11.82)
    opts = MS.StructOptions(plots=False, long={"times": times, "profiles": [{"arm": "A"}, {"arm": "B"}]})
    res, _ = MS.run(r_session, ds, m, opts)
    return ds, m, ok(res)


def _resid_oracle_model(case):
    file, st, rnd, meth, _ = RESID[case]
    d = pd.read_csv(F116 / file, dtype={"subj": str})
    t = d["week" if "week" in d else "time"].to_numpy(float)
    B = (d.arm == "B").to_numpy(float)
    X = np.column_stack([np.ones_like(t), t, B, B * t])
    lev = np.sort(np.unique(t))
    occ = np.searchsorted(lev, t)
    re = "ri" if rnd == "intercept" else None
    return O.Gauss(d.y, X, d.subj, Z=np.ones((len(t), 1)) if re else None, re=re, resid=st, occ=occ, times=t,
                   T=len(lev), reml=meth == "REML")


@pytest.mark.parametrize("case", list(RESID))
def test_L08_residual_covariance_vs_oracle_and_native(r_session, tmp_path, case):
    ds, m, res = resid_fit(r_session, tmp_path, case)
    e = E116[case]
    eng = {"none": "mmrm", "intercept": "lme"}[RESID[case][2]] if RESID[case][1] != "hetero" else "gls"
    assert res.values["engine_choice"] == eng and res.n_used == e["n"]
    fx = fixed(res)
    cols = ["col:(Intercept)", "col:gl@0.0(" + m.growth["time"] + ")", "col:arm[B]",
            "col:arm[B]*gl@0.0(" + m.growth["time"] + ")"]
    for c, k in zip(cols, ["(Intercept)", "t", "armB", "armB:t"]):
        par(fx.loc[c, "estimate"], e["beta"][k], k)
        rel(fx.loc[c, "se"], e["se"][k], 1e-3, k)
        if "df" in e:
            rel(fx.loc[c, "df"], e["df"][k], 1e-3, k)
        else:
            assert pd.isna(fx.loc[c, "df"])                     # z inference: no invented df
    fv = res.values["fit"]
    S = np.array(fv["resid"]["matrix"], float)
    So = np.array(e["S"], float)
    assert fv["resid"]["times"] == e["times"]                    # EXACT: occasions in time order
    sd_a, sd_o = np.sqrt(np.diag(S)), np.sqrt(np.diag(So))
    assert np.all(np.abs(sd_a - sd_o) <= 1e-3 * np.maximum(1, sd_o)), (sd_a, sd_o)
    corr_a, corr_o = S / np.outer(sd_a, sd_a), So / np.outer(sd_o, sd_o)
    assert np.max(np.abs(corr_a - corr_o)) <= 1e-3, np.max(np.abs(corr_a - corr_o))
    assert fv["resid"]["min_eig"] > 0
    G = None
    if "G" in e:
        G = np.array(fv["G"][0]["matrix"], float)
        assert abs(math.sqrt(G[0, 0]) - math.sqrt(e["G"][0][0])) <= 1e-3 * max(1, math.sqrt(e["G"][0][0]))
    # OBJ at the app's covariance values
    om = _resid_oracle_model(case)
    if RESID[case][1] == "car1":
        p = fv["resid"]["parameters"]
        ll = O.loglik_explicit(om, car1=(p["sigma2"], p["phi (correlation at 1 time unit)"]), G=G)[2]
    else:
        ll = O.loglik_explicit(om, R=S, G=G)[2]
    assert abs(ll - fv["logLik"]) <= 1e-9 * abs(fv["logLik"]), (ll, fv["logLik"])
    assert fv["logLik"] >= e["logLik"] - 1e-6, (fv["logLik"], e["logLik"])
    for eng_ref in R116[case].values():
        assert abs(fv["logLik"] - eng_ref["logLik"]) <= 1e-5, (eng_ref["engine"], fv["logLik"], eng_ref["logLik"])
    exp_c = {k: v for k, v in e["contrasts"].items() if "t12.0" not in k}
    check_contrasts(res, exp_c, df="df" in e, ref=R116[case].get("mmrm", {}).get("contrasts"))
    # residual covariance reported separately from the random-effect covariance
    names = [t.name for t in res.tables]
    assert "Residual covariance structure" in names and "Residual covariance matrix (by occasion)" in names
    assert ("Random effects (variance components)" in names) == (G is not None)


def test_L08_us_kenward_roger_vs_native(r_session, tmp_path):
    ds, m, res = resid_fit(r_session, tmp_path, "C7_us_reml", inference="kenward_roger")
    r = R116["C12_us_reml_kr"]["mmrm"]
    fx = table(res, "Fixed effects")
    for i, k in enumerate(["(Intercept)", "t", "armB", "armB:t"]):
        par(fx.estimate.iloc[i], r["beta"][k], k)
        rel(fx.se.iloc[i], r["se_adj"][k], 1e-3, k)
        rel(fx.df.iloc[i], r["df"][k], 1e-3, k)


# -------------------------------------------------------------------------------------------- L08 nonlinear

NL = {"N1_asymp_ml": ("asymp.csv", "SSasymp", "height", "day", "plant", [0.0, 4.0, 8.0]),
      "N2_logis_ml": ("logis.csv", "SSlogis", "size", "day", "unit", [2.0, 6.0, 12.0])}


@pytest.mark.parametrize("case", list(NL))
def test_L08_nonlinear_vs_independent_lindstrom_bates(r_session, tmp_path, case):
    file, model, y, t, s, times = NL[case]
    ds = load(tmp_path, F116, file)
    m = LS.nonlinear_model(y, time=t, units="days", subject=s, model=model)
    res, _ = MS.run(r_session, ds, m, MS.StructOptions(plots=False, long={"times": times}))
    ok(res)
    e = E116[case]
    lb = e["lindstrom_bates"]
    fx = fixed(res)
    for i, k in enumerate(LS.NONLINEAR[model]):
        par(fx.loc[f"nl:{k}", "estimate"], lb["beta"][i], k)
        rel(fx.loc[f"nl:{k}", "se"], lb["se"][i], 1e-3, k)
        assert pd.isna(fx.loc[f"nl:{k}", "df"])
    fv = res.values["fit"]
    assert abs(math.sqrt(fv["sigma2"]) - math.sqrt(lb["sigma2"])) <= 1e-3
    assert abs(math.sqrt(fv["G"][0]["matrix"][0][0]) - math.sqrt(lb["sigma2_asym"])) <= 1e-3 * max(1, math.sqrt(lb["sigma2_asym"]))
    assert abs(fv["logLik"] - lb["logLik"]) <= 1e-5
    assert abs(fv["logLik"] - R116[case]["nlme_tight"]["logLik"]) <= 1e-6       # native nlme, same control
    cur = table(res, "Growth: fixed curve at declared times").set_index("contrast_id")
    der = table(res, "Growth: slopes and derivatives").set_index("contrast_id")
    ea = json.loads((F116 / "expected_oracle_addendum2.json").read_text())[case]
    for k, o in ea["curve"].items():
        par(cur.loc[k, "estimate"], o["estimate"], k)
        rel(cur.loc[k, "se"], o["se"], 1e-3, k)
    for k, o in ea["derivative"].items():
        par(der.loc[k, "estimate"], o["estimate"], k)
        rel(der.loc[k, "se"], o["se"], 1e-3, k)
    assert "Asym + u[" in res.values["equation"]
