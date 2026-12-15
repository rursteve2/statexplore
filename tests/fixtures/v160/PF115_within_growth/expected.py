"""PF115 expected values from the independent numpy oracle (tests/v160_long_oracle.py; no statexplore import).
Writes expected_oracle.json. Each case: analysed n, subjects, fixed effects / SE / Satterthwaite df (by semantic name),
logLik, variance parameters, and the declared contrasts (within / between / contextual, growth slopes, derivatives,
curve values, profile differences) keyed by the application's documented contrast ids."""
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


def wb_data(elig_max=None, between="mean", weight="person"):
    d = pd.read_csv(HERE / "wb.csv", dtype={"pid": str})
    elig = d.x.notna() & (d.visit <= elig_max if elig_max else True)
    mean = d[elig].groupby("pid").x.mean()
    d["xb"] = d.pid.map(mean).where(elig)
    d["xw"] = (d.x - d.xb).where(elig)
    if between == "grand":
        g = mean.mean() if weight == "person" else d.x[elig].mean()
        d["xb"] = d.xb - g
    a = d[d.y.notna() & d.xw.notna()].reset_index(drop=True)
    return a


def wb_case(name, *, reml=True, param="wb", elig_max=None, between="mean", rs=False):
    a = wb_data(elig_max, between)
    cols = ["(Intercept)", "xw", "xb", "z"] if param == "wb" else ["(Intercept)", "x", "xb", "z"]
    X = np.column_stack([np.ones(len(a)), a.xw if param == "wb" else a.x, a.xb, a.z])
    Z = np.column_stack([np.ones(len(a)), a.xw]) if rs else np.ones((len(a), 1))
    m = O.Gauss(a.y, X, a.pid, Z=Z, re="rs" if rs else "ri", resid="ind", reml=reml)
    th = m.fit([[0.0, 0.0, 0.0, 0.0] if rs else [0.0, 0.0], [-0.5, 0.1, -1.0, 0.2] if rs else [-1.0, 0.3]])
    e = _common(m, th, cols)
    c = {}
    w, b = np.zeros(4), np.zeros(4)
    w[1], b[2] = 1, 1
    defs = {"within": w, "between": b, "contextual": b - w} if param == "wb" else \
        {"within": w, "between": w + b, "contextual": b}
    for k, L in defs.items():
        c[f"wb1.{k}"] = _con(m, th, L)
    e["contrasts"] = c
    e["n_subjects"] = int(a.pid.nunique())
    return e


def _common(m, th, cols):
    beta, Phi, ll = m.gls(th)
    out = {"n": int(m.n), "logLik": float(ll), "beta": dict(zip(cols, map(float, beta))),
           "se": dict(zip(cols, map(float, np.sqrt(np.diag(Phi))))),
           "df": {c: float(m.satterthwaite(th, np.eye(len(cols))[i])) for i, c in enumerate(cols)},
           "theta": [float(v) for v in th]}
    G = m.G(th)
    out["G"] = G.tolist() if G is not None else None
    out["sigma2"] = float(math.exp(2 * th[m.n_re()]))
    return out


def _con(m, th, L):
    beta, Phi, _ = m.gls(th)
    L = np.asarray(L, float)
    return {"estimate": float(L @ beta), "se": float(math.sqrt(L @ Phi @ L)), "df": float(m.satterthwaite(th, L))}


# ---------------------------------------------------------------------------------------------- growth

def growth_data():
    return pd.read_csv(HERE / "growth.csv", dtype={"sid": str})


def signif6(x):
    return float(f"{x:.6g}")


def growth_case(name, form, *, knots=(), by=False, rand="ri", reml=True, times=(), deriv=None, degree=3):
    g = growth_data()
    t = g.week.to_numpy(float)
    B = (g.arm == "B").to_numpy(float)
    lo, hi = float(t.min()), float(t.max())
    origin = signif6(t.mean()) if form == "quadratic" else 0.0

    def basis(tt, d=0):
        tt = np.atleast_1d(np.asarray(tt, float))
        if form == "linear":
            return np.column_stack([tt - origin]) if d == 0 else np.ones((len(tt), 1))
        if form == "quadratic":
            return (np.column_stack([tt - origin, (tt - origin) ** 2]) if d == 0 else
                    np.column_stack([np.ones_like(tt), 2 * (tt - origin)]))
        if form == "piecewise":
            if d == 0:
                return np.column_stack([tt - origin] + [np.maximum(tt - k, 0) for k in knots])
            side = d                     # "left" / "right"
            return np.column_stack([np.ones_like(tt)] + [((tt >= k) if side == "right" else (tt > k)).astype(float)
                                                         for k in knots])
        if form == "ns":
            ka = [lo] + list(knots) + [hi]
            return O.natural_spline_tp(tt, ka) if d == 0 else O.natural_spline_tp_deriv(tt, ka)
        if form == "bs":
            if d == 0:
                return O.bspline_cdb(tt, list(knots), [lo, hi], degree)
            h = 1e-6
            return (O.bspline_cdb(np.clip(tt + h, lo, hi), list(knots), [lo, hi], degree)
                    - O.bspline_cdb(np.clip(tt - h, lo, hi), list(knots), [lo, hi], degree)) / \
                (np.clip(tt + h, lo, hi) - np.clip(tt - h, lo, hi))
        raise ValueError(form)

    def xrow(tt, arm, d=0):
        Bt = basis(tt, d)
        one = np.zeros((Bt.shape[0], 1)) if d else np.ones((Bt.shape[0], 1))
        if not by:
            return np.column_stack([one, Bt])
        b = np.full((Bt.shape[0], 1), 0.0 if d else float(arm == "B"))
        return np.column_stack([one, Bt, b, float(arm == "B") * Bt])

    X = np.vstack([xrow(tt, a)[0] for tt, a in zip(t, g.arm)])
    if rand == "rs":
        Z = np.column_stack([np.ones(len(t)), t - origin])
    else:
        Z = np.ones((len(t), 1))
    m = O.Gauss(g.score, X, g.sid, Z=Z, re=rand, resid="ind", reml=reml)
    st = [[0.0, 0.0, 0.0, 0.0], [0.4, -0.05, -1.5, 0.0]] if rand == "rs" else [[0.0, 0.0], [0.5, 0.2]]
    th = m.fit(st)
    nb = X.shape[1]
    e = _common(m, th, [f"c{j}" for j in range(nb)])
    e["origin"] = origin
    e["range"] = [lo, hi]
    # REML log-likelihoods depend on the basis of the fixed design through log|X'V^-1 X|; logLik + 0.5 log|X'X| does
    # not (spline cases are compared on this basis-invariant value; ML values are basis invariant already)
    e["logLik_basis_invariant"] = float(e["logLik"] + (0.5 * np.linalg.slogdet(X.T @ X)[1] if reml else 0.0))
    profiles = ["A", "B"] if by else [None]
    c = {}
    for pi, arm in enumerate(profiles, 1):
        if form in ("linear", "piecewise"):
            cuts = [lo] + list(knots) + [hi]
            for s in range(len(cuts) - 1):
                mid = (cuts[s] + cuts[s + 1]) / 2
                L = xrow(mid, arm, "right" if form == "piecewise" else 1)[0]
                c[f"slope.p{pi}.s{s + 1}"] = _con(m, th, L)
            for ki, k in enumerate(knots, 1):
                L = xrow(k, arm, "right")[0] - xrow(k, arm, "left")[0]
                c[f"knot.p{pi}.k{ki}"] = _con(m, th, L)
        dts = list(deriv) if deriv is not None else (
            ([origin] if form not in ("linear", "piecewise") and lo <= origin <= hi else [])
            + [float(x) for x in times if form not in ("linear", "piecewise")])
        dts = list(dict.fromkeys(float(x) for x in dts))
        for x in dts:
            at_knot = form == "piecewise" and x in [float(k) for k in knots]
            for side in (("left", "right") if at_knot else ("right",)):
                d = side if form == "piecewise" else 1
                L = xrow(x, arm, d)[0]
                c[f"deriv.p{pi}.t{x!r}{'.' + side if at_knot else ''}"] = _con(m, th, L)
        for x in [float(v) for v in dict.fromkeys(float(v) for v in times)]:
            L = xrow(x, arm)[0]
            c[f"curve.p{pi}.t{x!r}"] = _con(m, th, L)
            if pi > 1:
                c[f"diff.p{pi}.t{x!r}"] = _con(m, th, L - xrow(x, profiles[0])[0])
    e["contrasts"] = c
    e["n_subjects"] = int(g.sid.nunique())
    return e


CASES = {
    "W1_wb_reml": lambda: wb_case("W1", reml=True),
    "W2_wb_ml": lambda: wb_case("W2", reml=False),
    "W3_mundlak_reml": lambda: wb_case("W3", param="mundlak"),
    "W4_wb_elig_reml": lambda: wb_case("W4", elig_max=6),
    "W5_wb_grand_person_reml": lambda: wb_case("W5", between="grand"),
    "W6_wb_rs_reml": lambda: wb_case("W6", rs=True),
    "G1_linear_rs_reml": lambda: growth_case("G1", "linear", by=True, rand="rs", times=(0, 2, 5, 10)),
    "G2_quadratic_ri_ml": lambda: growth_case("G2", "quadratic", reml=False, times=(1, 5, 9)),
    "G3_piecewise1_rs_reml": lambda: growth_case("G3", "piecewise", knots=(4.0,), rand="rs", times=(0, 4, 8),
                                                 deriv=(4.0, 6.0)),
    "G4_piecewise2_by_ri_reml": lambda: growth_case("G4", "piecewise", knots=(3.0, 6.5), by=True, times=(2, 8)),
    "G5_ns_ri_reml": lambda: growth_case("G5", "ns", knots=(3.0, 6.5), times=(1, 5, 9)),
    "G6_bs_ri_ml": lambda: growth_case("G6", "bs", knots=(5.0,), reml=False, times=(2, 7)),
    "G7_linear_by_ri_reml": lambda: growth_case("G7", "linear", by=True, times=(0, 10)),
}


def main(only=None):
    out = {"generator": "expected.py + tests/v160_long_oracle.py", "seed_data": 115001, "cases": {}}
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
