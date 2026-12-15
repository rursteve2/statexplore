"""PF116 expected values from the independent numpy oracle (tests/v160_long_oracle.py; no statexplore import).
Writes expected_oracle.json: per case analysed n, fixed effects / SE / Satterthwaite df (mmrm cases), logLik, the residual
covariance over the occasions (or sigma2 / phi for continuous-time AR(1)), random-effect variance, the growth
contrasts (slope per profile, curve values, profile differences) keyed by the application's contrast ids; nonlinear
cases: exact marginal Gaussian ML estimates (random asymptote), fixed-curve values / derivatives with delta-method SE."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import v160_long_oracle as O  # noqa: E402


def design(t, arm):
    B = (np.asarray(arm) == "B").astype(float)
    t = np.asarray(t, float)
    return np.column_stack([np.ones_like(t), t, B, B * t])


def starts(resid, re, T):
    base = {"ind": [0.0], "cs": [0.0, 0.0], "ar1": [0.0, 0.3], "car1": [0.0, 0.5], "hetero": [0.0] * T,
            "csh": [0.0] * T + [0.0], "ar1h": [0.0] * T + [0.3], "toep": [0.0] + [0.2] * (T - 1)}
    if resid == "us":
        r = []
        for a in range(T):
            for b in range(a + 1):
                r.append(0.0 if a == b else 0.3)
        base["us"] = r
    pre = {None: [], "ri": [-0.5]}[re]
    s1 = pre + base[resid]
    s2 = [v + 0.25 for v in s1]
    return [s1, s2]


def case(file, resid, *, re=None, reml=True, satt=True, times=(0.0, 8.0)):
    d = pd.read_csv(HERE / file, dtype={"subj": str})
    tcol = "week" if "week" in d else "time"
    t = d[tcol].to_numpy(float)
    X = design(t, d.arm)
    levels = np.sort(np.unique(t))
    occ = np.searchsorted(levels, t)
    if resid in ("ar1", "ar1h", "toep") or (re and resid == "ar1"):
        step = levels[1] - levels[0]
        occ = np.rint((t - levels[0]) / step).astype(int)
    T = len(levels)
    m = O.Gauss(d.y, X, d.subj, Z=np.ones((len(t), 1)) if re else None, re=re, resid=resid, occ=occ,
                times=t, T=T, reml=reml)
    th = m.fit(starts(resid, re, T))
    beta, Phi, ll = m.gls(th)
    names = ["(Intercept)", "t", "armB", "armB:t"]
    out = {"n": int(m.n), "n_subjects": int(d.subj.nunique()), "logLik": float(ll),
           "beta": dict(zip(names, map(float, beta))), "se": dict(zip(names, map(float, np.sqrt(np.diag(Phi))))),
           "theta": [float(v) for v in th], "times": levels.tolist()}
    if satt:
        out["df"] = {n: float(m.satterthwaite(th, np.eye(4)[i])) for i, n in enumerate(names)}
    if resid == "car1":
        s2, phi = m.car1(th)
        out["resid"] = {"sigma2": s2, "phi": phi}
        out["S"] = (s2 * phi ** np.abs(np.subtract.outer(levels, levels))).tolist()
    else:
        out["S"] = m.Rfull(th).tolist()
    if re:
        out["G"] = m.G(th).tolist()
    c = {}
    for pi, arm in enumerate(("A", "B"), 1):
        L = np.array([0, 1, 0, float(arm == "B")])
        c[f"slope.p{pi}.s1"] = con(m, th, L, satt)
        for x in times:
            Lc = design([x], [arm])[0]
            c[f"curve.p{pi}.t{float(x)!r}"] = con(m, th, Lc, satt)
            if pi == 2:
                c[f"diff.p2.t{float(x)!r}"] = con(m, th, Lc - design([x], ["A"])[0], satt)
    out["contrasts"] = c
    return out


def con(m, th, L, satt):
    beta, Phi, _ = m.gls(th)
    r = {"estimate": float(L @ beta), "se": float(math.sqrt(L @ Phi @ L))}
    if satt:
        r["df"] = float(m.satterthwaite(th, L))
    return r


def nonlinear(file, model, y, t, s, start, times):
    d = pd.read_csv(HERE / file)
    m = O.NonlinearRA(model, d[y], d[t], d[s].astype(str))
    th = m.fit(start)
    V = m.vcov_beta(th)
    b = th[:3]
    names = ["Asym", "R0", "lrc"] if model == "SSasymp" else ["Asym", "xmid", "scal"]
    f = O.asymp if model == "SSasymp" else O.logis
    # exact marginal ML (the model is linear in the random asymptote) - recorded for the limitation note only;
    # nlme reports the Lindstrom-Bates approximation, compared with the independent LB implementation below
    out = {"n": int(len(d)), "exact_ml": {"logLik": float(-m.nll(th)), "beta": dict(zip(names, map(float, b))),
                                          "se": dict(zip(names, map(float, np.sqrt(np.diag(V))))),
                                          "sigma2_asym": math.exp(2 * th[3]), "sigma2": math.exp(2 * th[4])},
           "curve": {}, "derivative": {}}
    lb = O.LindstromBates(model, d[y], d[t], d[s].astype(str)).fit(start[:3], d=math.exp(2 * (start[3] - start[4])))
    out["lindstrom_bates"] = lb
    out["logLik"] = lb["logLik"]
    out["beta"] = dict(zip(names, lb["beta"]))
    b = np.asarray(lb["beta"], float)                 # curve / derivative at the LB estimates (nlme's estimator)
    V = _lb_vcov(model, d[y], d[t], d[s].astype(str), lb)
    for x in times:
        def fb(bb, x=x):
            return float(f(np.array([x]), *bb)[0])

        def db(bb, x=x):
            return float(O.num_deriv(lambda u: f(np.array([u]), *bb)[0], x, 1e-5))
        for key, fn in (("curve", fb), ("derivative", db)):
            g = O.grad(fn, b, 1e-6)
            out[key][f"t={float(x)!r}"] = {"estimate": fn(b), "se": float(math.sqrt(g @ V @ g))}
    return out


def _lb_vcov(model, y, t, subj, lb):
    m = O.NonlinearRA(model, y, t, subj)
    th = np.concatenate([lb["beta"], [0.5 * math.log(lb["sigma2_asym"]), 0.5 * math.log(lb["sigma2"])]])
    return m.vcov_beta(th)


CASES = {
    "C1_cs_reml": lambda: case("balanced.csv", "cs"),
    "C2_cs_ml": lambda: case("balanced.csv", "cs", reml=False),
    "C3_ar1_reml": lambda: case("balanced.csv", "ar1"),
    "C4_ar1h_reml": lambda: case("balanced.csv", "ar1h"),
    "C5_csh_reml": lambda: case("balanced.csv", "csh"),
    "C6_toep_reml": lambda: case("balanced.csv", "toep"),
    "C7_us_reml": lambda: case("balanced.csv", "us"),
    "C8_us_ml": lambda: case("balanced.csv", "us", reml=False),
    "C9_hetero_reml": lambda: case("balanced.csv", "hetero", satt=False),
    "C10_ri_ar1_reml": lambda: case("balanced.csv", "ar1", re="ri", satt=False),
    "C11_ri_ar1_ml": lambda: case("balanced.csv", "ar1", re="ri", reml=False, satt=False),
    "C13_car1_reml": lambda: case("irregular.csv", "car1", times=(0.0, 12.0)),
    "C14_ri_car1_reml": lambda: case("irregular.csv", "car1", re="ri", satt=False, times=(0.0, 12.0)),
    "C15_car1_ml": lambda: case("irregular.csv", "car1", reml=False, times=(0.0, 12.0)),
    "N1_asymp_ml": lambda: nonlinear("asymp.csv", "SSasymp", "height", "day", "plant", [20, 5, -0.7, 0.7, -0.2],
                                     (0.0, 4.0, 8.0)),
    "N2_logis_ml": lambda: nonlinear("logis.csv", "SSlogis", "size", "day", "unit", [30, 6, 1.5, 1.1, 0.0],
                                     (2.0, 6.0, 12.0)),
}


def main(only=None):
    out = {"generator": "expected.py + tests/v160_long_oracle.py", "seed_data": 116001, "cases": {}}
    p = HERE / "expected_oracle.json"
    if only and p.exists():
        out = json.loads(p.read_text())
    for k, fn in CASES.items():
        if only and k not in only:
            continue
        out["cases"][k] = fn()
        print(k, out["cases"][k]["logLik"], flush=True)
    p.write_bytes(json.dumps(out, indent=1, sort_keys=True).encode() + b"\n")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
