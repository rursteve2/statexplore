"""V15-PF06 independent oracle: exact rational arithmetic (fractions.Fraction) for every rational pooling quantity,
60-digit decimal arithmetic where a square root or a fractional power is unavoidable (SE, D2). Standard library only;
it shares no code with StatExplore or with R. Doubles in the inputs are converted to Fractions EXACTLY.

Formulas (contract 03 section 3; Barnard & Rubin 1999 in mice 3.20.0's algebraic form; Li, Raghunathan & Rubin 1991
for D1 with Reiter 2007 small-sample df as in mitml 0.4-5; Li, Meng, Raghunathan & Rubin 1991 for D2 as in mice
3.20.0 D2.chisq, truncated at 0):
  qbar = mean Q, ubar = mean U, b = var(Q) (m - 1 denominator), t = ubar + (1 + 1/m) b, riv = (1 + 1/m) b / ubar,
  lambda = (1 + 1/m) b / t, nu_old = (m - 1) / lambda^2,
  finite nu_com: df = (m - 1) tmp / ((nu_com + 3)(m - 1) + lambda^2 tmp), tmp = (1 - lambda)(1 + nu_com) nu_com
    (= 1 / (1/nu_old + 1/nu_obs) for lambda > 0, nu_obs = (nu_com + 1)/(nu_com + 3) nu_com (1 - lambda); = nu_obs at b = 0)
  infinite nu_com: df = nu_old (infinite at b = 0); fmi = (riv + 2/(df + 3)) / (riv + 1) (= lambda when df infinite).
Run: python oracle_exact.py  (writes expected_exact.csv; needs pf043_fits.json written by oracle_mice.R)
"""
from __future__ import annotations

import csv
import json
from decimal import Decimal, getcontext
from fractions import Fraction as F
from pathlib import Path

getcontext().prec = 60
HERE = Path(__file__).parent
cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
INF = "Inf"


def fr(x) -> F | str:
    if isinstance(x, str):
        return x
    return F(x)  # int or float -> exact


def rubin(Q: list[F], U: list[F], dfcom) -> dict[str, object]:
    m = len(Q)
    qbar = sum(Q, F(0)) / m
    ubar = sum(U, F(0)) / m
    b = sum(((q - qbar) ** 2 for q in Q), F(0)) / (m - 1)
    t = ubar + (1 + F(1, m)) * b
    riv = (1 + F(1, m)) * b / ubar
    lam = (1 + F(1, m)) * b / t
    if dfcom == INF:
        df = INF if lam == 0 else F(m - 1) / lam ** 2
    else:
        tmp = (1 - lam) * (1 + dfcom) * dfcom
        df = (m - 1) * tmp / ((dfcom + 3) * (m - 1) + lam ** 2 * tmp)
    fmi = lam if df == INF else (riv + F(2) / (df + 3)) / (riv + 1)
    return dict(m=m, qbar=qbar, ubar=ubar, b=b, t=t, riv=riv, **{"lambda": lam}, df=df, fmi=fmi,
                se=Decimal(t.numerator) / Decimal(t.denominator))


def inv(A: list[list[F]]) -> list[list[F]] | None:
    n = len(A)
    M = [row[:] + [F(int(i == j)) for j in range(n)] for i, row in enumerate(A)]
    for c in range(n):
        piv = next((r for r in range(c, n) if M[r][c] != 0), None)
        if piv is None:
            return None
        M[c], M[piv] = M[piv], M[c]
        p = M[c][c]
        M[c] = [x / p for x in M[c]]
        for r in range(n):
            if r != c and M[r][c] != 0:
                f = M[r][c]
                M[r] = [a - f * bb for a, bb in zip(M[r], M[c])]
    return [row[n:] for row in M]


def matmul(A, B):
    return [[sum((A[i][k] * B[k][j] for k in range(len(B))), F(0)) for j in range(len(B[0]))] for i in range(len(A))]


def d1(Qm: list[list[F]], Um: list[list[list[F]]], dfcom):
    m, k = len(Qm), len(Qm[0])
    qbar = [sum((Qm[i][a] for i in range(m)), F(0)) / m for a in range(k)]
    ubar = [[sum((Um[i][a][c] for i in range(m)), F(0)) / m for c in range(k)] for a in range(k)]
    B = [[sum(((Qm[i][a] - qbar[a]) * (Qm[i][c] - qbar[c]) for i in range(m)), F(0)) / (m - 1) for c in range(k)]
         for a in range(k)]
    Ui = inv(ubar)
    if Ui is None:
        return dict(status="nonestimable", reason="singular_ubar")
    BU = matmul(B, Ui)
    r = (1 + F(1, m)) * sum((BU[i][i] for i in range(k)), F(0)) / k
    Tt = [[(1 + r) * x for x in row] for row in ubar]
    Ti = inv(Tt)
    Fv = sum((qbar[a] * Ti[a][c] * qbar[c] for a in range(k) for c in range(k)), F(0)) / k
    t = k * (m - 1)
    if dfcom != INF:
        if t < 4:
            return dict(status="nonestimable", reason="reiter_t_lt_4")
        a = r * t / (t - 2)
        vstar = (F(dfcom) + 1) / (F(dfcom) + 3) * dfcom
        if t == 4:   # limit of Reiter's df as k(m - 1) -> 4 from above (z -> infinity)
            return dict(status="ok", F=Fv, df1=F(k), df2=F(4), riv=r, qbar=qbar, ubar=ubar, B=B,
                        T=[[ubar[a_][c] + (1 + F(1, m)) * B[a_][c] for c in range(k)] for a_ in range(k)])
        c0 = F(1, t - 4)
        c1 = vstar - 2 * (1 + a)
        c2 = vstar - 4 * (1 + a)
        z = (1 / c2 + c0 * (a ** 2 * c1 / ((1 + a) ** 2 * c2)) + c0 * (8 * a ** 2 * c1 / ((1 + a) * c2 ** 2)
             + 4 * a ** 2 / ((1 + a) * c2)) + c0 * (4 * a ** 2 / (c2 * c1) + 16 * a ** 2 * c1 / c2 ** 3)
             + c0 * (8 * a ** 2 / c2 ** 2))
        v = 4 + 1 / z
    elif r == 0:
        v = INF
    elif t > 4:
        v = 4 + (t - 4) * (1 + (1 - F(2, t)) / r) ** 2
    else:
        v = F(t) * (1 + F(1, k)) * (1 + 1 / r) ** 2 / 2
    return dict(status="ok", F=Fv, df1=F(k), df2=v, riv=r, qbar=qbar, ubar=ubar, B=B,
                T=[[ubar[a][c] + (1 + F(1, m)) * B[a][c] for c in range(k)] for a in range(k)])


def d2(d: list[F], k: int):
    m = len(d)
    s = [Decimal(x.numerator) / Decimal(x.denominator) for x in d]
    s = [x.sqrt() for x in s]
    mean_s = sum(s) / m
    r = (1 + Decimal(1) / m) * sum((x - mean_s) ** 2 for x in s) / (m - 1)
    dbar = sum((Decimal(x.numerator) / Decimal(x.denominator) for x in d)) / m
    raw = (dbar / k - Decimal(m + 1) / (m - 1) * r) / (1 + r)
    df2 = INF if r == 0 else Decimal(k) ** (Decimal(-3) / m) * (m - 1) * (1 + 1 / r) ** 2
    return dict(F=max(raw, Decimal(0)), F_untruncated=raw, df1=Decimal(k), df2=df2, riv=r)


rows: list[tuple[str, str, str]] = []


def put(case: str, key: str, v) -> None:
    if v == INF:
        rows.append((case, key, "Inf"))
    elif isinstance(v, F):
        rows.append((case, key, f"{v.numerator}/{v.denominator}"))
    else:
        rows.append((case, key, str(v)))


def put_scalar(case: str, res: dict) -> None:
    for kk in ("m", "qbar", "ubar", "b", "t", "riv", "lambda", "df", "fmi"):
        put(case, kk, F(res[kk]) if isinstance(res[kk], int) else res[kk])
    put(case, "se", res["se"].sqrt())


for cs in cases["scalar"]:
    if cs["status"] != "ok":
        continue
    put_scalar(cs["id"], rubin([fr(x) for x in cs["Q"]], [fr(x) for x in cs["U"]], fr(cs["dfcom"])))

pf043 = json.loads((HERE / "pf043_fits.json").read_text(encoding="utf-8"))
for cs in cases["vector"]:
    if cs["status"] != "ok":
        continue
    if cs.get("source") == "PF043":
        terms = pf043["terms"]
        Qm = [[fr(x) for x in q] for q in pf043["Q"]]
        Um = [[[fr(x) for x in row] for row in u] for u in pf043["U"]]
    else:
        terms = cs["terms"]
        Qm = [[fr(x) for x in q] for q in cs["Q"]]
        Um = [[[fr(x) for x in row] for row in u] for u in cs["U"]]
    dfcom = fr(cs["dfcom"])
    if not cs.get("d1_only"):
        for a, name in enumerate(terms):
            put_scalar(f"{cs['id']}.{name}", rubin([q[a] for q in Qm], [u[a][a] for u in Um], dfcom))
        for ct in cs.get("contrasts", []):
            L = [fr(x) for x in ct["L"]]
            qc = [sum((l * x for l, x in zip(L, q)), F(0)) for q in Qm]
            uc = [sum((L[a] * u[a][c] * L[c] for a in range(len(L)) for c in range(len(L))), F(0)) for u in Um]
            put_scalar(f"{cs['id']}.{ct['id']}", rubin(qc, uc, dfcom))
    for sub in [terms] + cs.get("d1_subsets", []):
        idx = [terms.index(s) for s in sub]
        res = d1([[q[i] for i in idx] for q in Qm], [[[u[i][j] for j in idx] for i in idx] for u in Um], dfcom)
        lab = f"{cs['id']}.D1[{','.join(sub)}]"
        if res["status"] != "ok":
            put(lab, "status", res["status"])
            put(lab, "reason", res["reason"])
            continue
        for kk in ("F", "df1", "df2", "riv"):
            put(lab, kk, res[kk])
        if sub == terms:
            for a, na in enumerate(terms):
                for c, nc in enumerate(terms):
                    put(cs["id"], f"T[{na},{nc}]", res["T"][a][c])

for cs in cases["d2"]:
    if cs["status"] != "ok":
        continue
    res = d2([fr(x) for x in cs["d"]], cs["k"])
    for kk in ("F", "F_untruncated", "df1", "df2", "riv"):
        put(cs["id"], kk, res[kk])

with (HERE / "expected_exact.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["case", "key", "value"])
    w.writerows(rows)
print("rows:", len(rows))
