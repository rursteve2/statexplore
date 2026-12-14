"""SX150-AUD-003 / -006 / -010 exact oracle (v1.5.1, mcar workstream). Standard library only (never the app).

Every rational quantity is evaluated in exact rational arithmetic (fractions.Fraction; inputs converted from the
binary64 values in cases.json exactly), square roots (SE, D2) with 60-digit decimals:
  scalar: qbar, ubar, b, t, lambda, riv, Barnard-Rubin df (finite dfcom: (m - 1) tmp / ((dfcom + 3)(m - 1) +
    lambda^2 tmp), tmp = (1 - lambda)(1 + dfcom) dfcom; infinite dfcom: (m - 1) / lambda^2, infinite at b = 0),
    FMI = (riv + 2 / (df + 3)) / (riv + 1) (= lambda when df is infinite).
  D1: riv = (1 + 1/m) tr(B ubar^-1) / k (ubar = identity here), F = qbar' qbar / (k (1 + riv)), Reiter (2007) df in the
    mitml 0.4-5 expression; at a = 0 the expression is 1/c2 + 0 (every other term carries a^2): v = v*; at an exact
    pole (c1 = 0 or c2 = 0 with a > 0) the limit v = 4 is recorded and marked; infinite dfcom: Li et al. (1991).
  D2: mice 3.20.0 D2.chisq expression (60-digit decimals).
A value outside the binary64 range is written as "Inf" together with its base-10 exponent ("log10").
Run: python oracle_exact.py   (writes expected_exact.json next to this file)
"""
from __future__ import annotations

import json
from decimal import Decimal, getcontext
from fractions import Fraction as F
from pathlib import Path

getcontext().prec = 60
HERE = Path(__file__).parent
cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
MAXD = F(2) ** 1024 - F(2) ** 971            # largest finite double (exclusive bound for "Inf")


def dbl(x: F | None):
    if x is None:
        return None
    if abs(x) >= MAXD:
        d = Decimal(abs(x).numerator) / Decimal(abs(x).denominator)
        return {"value": "Inf" if x > 0 else "-Inf", "log10": float(d.log10())}
    return float(x)


def scalar(c):
    Q = [F(x) for x in c["Q"]]
    U = [F(x) for x in c["U"]]
    m = len(Q)
    qbar = sum(Q) / m
    ubar = sum(U) / m
    b = sum((x - qbar) ** 2 for x in Q) / (m - 1)
    t = ubar + (1 + F(1, m)) * b
    lam = (1 + F(1, m)) * b / t
    riv = (1 + F(1, m)) * b / ubar
    if c["dfcom"] is None:
        df = None if b == 0 else (m - 1) / lam ** 2          # None = infinite
    else:
        dfc = F(c["dfcom"])
        tmp = (1 - lam) * (1 + dfc) * dfc
        df = (m - 1) * tmp / ((dfc + 3) * (m - 1) + lam ** 2 * tmp)
    fmi = lam if df is None else (riv + 2 / (df + 3)) / (riv + 1)
    return {"qbar": dbl(qbar), "ubar": dbl(ubar), "b": dbl(b), "t": dbl(t), "lambda": dbl(lam), "riv": dbl(riv),
            "df": "Inf" if df is None else dbl(df), "fmi": dbl(fmi), "estimates_identical": len(set(Q)) == 1}


def reiter(r: F, t: int, dfc: F):
    a = r * t / (t - 2)
    vstar = (dfc + 1) / (dfc + 3) * dfc
    c0 = F(1, t - 4)
    c1 = vstar - 2 * (1 + a)
    c2 = vstar - 4 * (1 + a)
    if a == 0:
        return vstar, "a = 0: v = v*"
    if c1 == 0 or c2 == 0:
        return F(4), "exact pole of z: limit v = 4"
    z = (1 / c2 + c0 * (a ** 2 * c1 / ((1 + a) ** 2 * c2)) + c0 * (8 * a ** 2 * c1 / ((1 + a) * c2 ** 2)
         + 4 * a ** 2 / ((1 + a) * c2)) + c0 * (4 * a ** 2 / (c2 * c1) + 16 * a ** 2 * c1 / c2 ** 3)
         + c0 * (8 * a ** 2 / c2 ** 2))
    return 4 + 1 / z, "expression"


def d1_case(k, m, Q, dfc):
    qbar = [sum(Q[i][j] for i in range(m)) / m for j in range(k)]
    B = [[sum((Q[i][a] - qbar[a]) * (Q[i][b] - qbar[b]) for i in range(m)) / (m - 1) for b in range(k)]
         for a in range(k)]
    r = (1 + F(1, m)) * sum(B[j][j] for j in range(k)) / k             # ubar = identity
    Fv = sum(x * x for x in qbar) / (k * (1 + r))
    t = k * (m - 1)
    if dfc is not None:
        if t == 4:
            v, how = F(4), "t = 4 limit"
        else:
            v, how = reiter(r, t, F(dfc))
    elif r == 0:
        v, how = None, "r = 0: infinite"
    elif t > 4:
        v, how = 4 + (t - 4) * (1 + (1 - F(2, t)) / r) ** 2, "Li et al. (1991)"
    else:
        v, how = F(t) * (1 + F(1, k)) * (1 + 1 / r) ** 2 / 2, "Li et al. (1991), t <= 4"
    return {"F": dbl(Fv), "riv": dbl(r), "df2": "Inf" if v is None else dbl(v), "df2_rule": how,
            "df2_positive": v is None or v > 0}


def build_q(k, m, spread, center, tiny=None):
    Q = []
    for i in range(m):
        row = []
        for j in range(k):
            e = (1 if i % 2 == 0 else -1) * (j + 1)
            row.append(F(center[j] + spread * e) if tiny is None else F(tiny * (center[j] + e)))
        Q.append(row)
    return Q


def d2_case(d, k):
    m = len(d)
    dd = [Decimal(F(x).numerator) / Decimal(F(x).denominator) for x in d]
    s = [x.sqrt() for x in dd]
    sb = sum(s) / m
    r = (1 + Decimal(1) / m) * sum((x - sb) ** 2 for x in s) / (m - 1)
    raw = (sum(dd) / m / k - Decimal(m + 1) / (m - 1) * r) / (1 + r)
    df2 = None if r == 0 else Decimal(k) ** (Decimal(-3) / m) * (m - 1) * (1 + 1 / r) ** 2
    big = df2 is not None and df2 >= Decimal(1.7976931348623157e308)
    return {"F_untruncated": float(raw), "F": float(max(raw, Decimal(0))), "riv": float(r),
            "df2": "Inf" if df2 is None or big else float(df2),
            "df2_log10": None if df2 is None else float(df2.log10())}


out = {"scalar": {c["id"]: scalar(c) for c in cases["scalar"]}, "d1": {}, "d2": {}}
center = cases["d1"]["center"]
for des in cases["d1"]["designs"]:
    k, m = des["k"], des["m"]
    for dfc in cases["d1"]["dfcom"]:
        for s in cases["d1"]["spread"]:
            out["d1"][f"{des['id']}|dfcom={dfc:g}|spread={s:g}"] = d1_case(k, m, build_q(k, m, s, center), dfc)
        for s in cases["d1"]["tiny_scale"]:
            out["d1"][f"{des['id']}|dfcom={dfc:g}|tiny={s:g}"] = d1_case(k, m, build_q(k, m, 0.0, center, s), dfc)
for c in cases["d1_inf"]:
    des = next(d for d in cases["d1"]["designs"] if d["id"] == c["design"])
    out["d1"][c["id"]] = d1_case(des["k"], des["m"], build_q(des["k"], des["m"], 0.0, center, c["tiny_scale"]), None)
for c in cases["d2"]:
    out["d2"][c["id"]] = d2_case(c["d"], c["k"])
(HERE / "expected_exact.json").write_bytes((json.dumps(out, indent=1, sort_keys=True) + "\n").encode("utf-8"))
print("ok", len(out["scalar"]), len(out["d1"]), len(out["d2"]))
