"""V15-PF06 third oracle: tail probabilities (p, natural-log p) at 60 significant digits with mpmath 1.4.1, evaluated
at the EXACT pooled statistic and df of oracle_exact.py (so no double rounding of x = df / (df + t^2) enters: R's
pbeta / pt receive x already rounded, which limits them when df is astronomically large, e.g. S08 df ~ 1.8e36).

  two-sided t:   p = I_{df/(df+t^2)}(df/2, 1/2)            one-sided: p/2 or 1 - p/2 by the sign of the statistic
  normal (df infinite): p = erfc(|z| / sqrt 2)
  F(df1, df2):   P(F > f) = I_{df2/(df2+df1 f)}(df2/2, df1/2); df2 infinite: Q(df1/2, df1 f / 2)
For df > 1e7 mpmath's hypergeometric series for I_x(df/2, 1/2) is impractically slow; there the two-sided tail is
2 P(T > |t|) by 60-digit adaptive quadrature of the t density (log density at |t| factored out). The two methods agree
to all 25 digits checked at df = 1e3 and 1e6 (logs/oracle_tail_selfcheck.txt).
Run with a Python that has mpmath (reference-only environment): python oracle_tail_mpmath.py
"""
from __future__ import annotations

import csv
import json
from fractions import Fraction
from pathlib import Path

import mpmath as mp

mp.mp.dps = 60
HERE = Path(__file__).parent
cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
exact: dict[str, dict[str, str]] = {}
for r in csv.DictReader((HERE / "expected_exact.csv").open(encoding="utf-8")):
    exact.setdefault(r["case"], {})[r["key"]] = r["value"]


def mpf(text: str):
    if text == "Inf":
        return mp.inf
    f = Fraction(text)
    return mp.mpf(f.numerator) / f.denominator


def log_sf_quad(t, nu):
    """log P(T_nu > t), t >= 0, by quadrature of the density with its value at t factored out."""
    h = (nu + 1) / 2
    lf = mp.loggamma(h) - mp.loggamma(nu / 2) - mp.log(nu * mp.pi) / 2 - h * mp.log1p(t * t / nu)
    base = mp.log1p(t * t / nu)
    sc = 1 / max(t, mp.mpf(1))
    return lf + mp.log(mp.quad(lambda s: mp.exp(-h * (mp.log1p((t + s) ** 2 / nu) - base)),
                               [0, sc, 10 * sc, 100 * sc, 1000 * sc, mp.inf]))


def two_sided(stat, df):
    if df == mp.inf:
        return mp.erfc(abs(stat) / mp.sqrt(2))
    if df > mp.mpf("1e7"):
        return 2 * mp.exp(log_sf_quad(abs(stat), df))
    t2 = stat * stat
    return mp.betainc(df / 2, mp.mpf(1) / 2, 0, df / (df + t2), regularized=True)


def tail(stat, df, alternative: str):
    p2 = two_sided(stat, df)
    if alternative == "two.sided":
        return p2
    s = stat if alternative == "greater" else -stat
    return p2 / 2 if s >= 0 else 1 - p2 / 2


def f_tail(f, df1, df2):
    if df2 == mp.inf:
        return mp.gammainc(df1 / 2, df1 * f / 2, mp.inf, regularized=True)
    return mp.betainc(df2 / 2, df1 / 2, 0, df2 / (df2 + df1 * f), regularized=True)


rows = []


def put(case, key, v):
    rows.append((case, key, mp.nstr(v, 30) if v != 0 else "0"))


def scalar(case: str, null, alternative: str) -> None:
    e = exact.get(case)
    if not e:
        return
    qbar, t, df = mpf(e["qbar"]), mpf(e["t"]), mpf(e["df"])
    p = tail((qbar - null) / mp.sqrt(t), df, alternative)
    put(case, "p", p)
    put(case, "logp", mp.log(p))


for cs in cases["scalar"]:
    if cs["status"] == "ok":
        null = mp.mpf(Fraction(str(cs.get("null", 0)))) if not isinstance(cs.get("null", 0), str) else None
        scalar(cs["id"], null, cs.get("alternative", "two.sided"))
for cs in cases["vector"]:
    if cs["status"] != "ok":
        continue
    for case in list(exact):
        if case.startswith(cs["id"] + ".") and not case.startswith(cs["id"] + ".D1["):
            scalar(case, mp.mpf(0), "two.sided")
        if case.startswith(cs["id"] + ".D1[") and "F" in exact[case]:
            e = exact[case]
            p = f_tail(mpf(e["F"]), mpf(e["df1"]), mpf(e["df2"]))
            put(case, "p", p)
            put(case, "logp", mp.log(p))
for cs in cases["d2"]:
    e = exact.get(cs["id"])
    if cs["status"] == "ok" and e:
        fv = mp.mpf(e["F"]) if e["F"] != "0" else mp.mpf(0)
        p = mp.mpf(1) if fv == 0 else f_tail(fv, mp.mpf(e["df1"]), mp.inf if e["df2"] == "Inf" else mp.mpf(e["df2"]))
        put(cs["id"], "p", p)
        put(cs["id"], "logp", mp.log(p))

chk = []
for t_, nu_ in ((2, 1000), (5000, 10 ** 6), (1.3, 2.25)):
    a = mp.log(mp.betainc(mp.mpf(nu_) / 2, mp.mpf(1) / 2, 0, mp.mpf(nu_) / (nu_ + mp.mpf(t_) ** 2), regularized=True))
    b = mp.log(2) + log_sf_quad(mp.mpf(t_), mp.mpf(nu_))
    chk.append(f"t={t_} df={nu_}: betainc {mp.nstr(a, 25)} quad {mp.nstr(b, 25)} rel {mp.nstr(abs(a - b) / abs(a), 3)}")
(HERE / "logs" / "oracle_tail_selfcheck.txt").write_bytes(("\n".join(chk) + "\n").encode("utf-8"))
with (HERE / "expected_tail.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["case", "key", "value"])
    w.writerows(rows)
print("rows:", len(rows), "mpmath", mp.__version__)
