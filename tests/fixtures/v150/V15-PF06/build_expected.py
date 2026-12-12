"""V15-PF06: cross-check the two oracles and write expected.csv (the pinned reference the application is tested
against). Standard library only.

Reference value per key: the EXACT oracle where it defines the key (rational / 60-digit); for p and log p the mpmath
tail oracle (60 digits, evaluated at the exact statistic and df); else the native one (CI bounds). Tolerance classes (predeclared, see README):
  alg   : rel 1e-12, abs 0          pooled algebra of well-conditioned inputs
  cond  : rel 1e-6,  abs 0          b and the quantities derived from it in the cancellation cases (S08 / S09 / S12 /
                                    S13 / V06): b is a variance of doubles that agree to 9-10 digits, so ANY double
                                    evaluation carries relative error ~ eps * (|Q| / sd(Q)) ~ 1e-7 (measured below:
                                    native-vs-exact disagreement 2e-7 at most); the exact value is the reference
  tail  : rel 1e-10, abs 1e-14      log p (natural log): near log p = 0 (p near 1) double precision of p itself limits
                                    log p to ~1e-16 absolute, so a relative rule alone would be unattainable there
  tailp : rel 1e-10, abs 1e-300     p and CI bounds (t / normal quantiles and tails, double)
The script fails (exit 1) when the two oracles disagree beyond the class tolerance on any shared key, so a pinned
expected.csv is always oracle-consistent.
"""
from __future__ import annotations

import csv
import math
import sys
from decimal import Decimal, getcontext
from fractions import Fraction
from pathlib import Path

getcontext().prec = 60
HERE = Path(__file__).parent
COND_CASES = ("S08", "S09", "S12", "S13", "V06")
COND_KEYS = ("b", "riv", "lambda", "df", "fmi", "F", "df2")


def value(text: str) -> float:
    if text in ("Inf", "-Inf", "NaN"):
        return float(text)
    if "/" in text:
        f = Fraction(text)
        return float(Decimal(f.numerator) / Decimal(f.denominator)) if f.denominator.bit_length() > 900 else float(f)
    return float(text)


def tclass(case: str, key: str) -> str:
    if key == "logp" or key.startswith("logp"):
        return "tail"
    if key in ("p", "ci_low", "ci_high"):
        return "tailp"
    if case.split(".")[0] in COND_CASES and key in COND_KEYS:
        return "cond"
    return "alg"


TOL = {"alg": (1e-12, 0.0), "cond": (1e-6, 0.0), "tail": (1e-10, 1e-14), "tailp": (1e-10, 1e-300)}
# Oracle-agreement exceptions (disclosed native numerical limitations; the EXACT value stays the reference and the
# application is held to the class tolerance against it):
#  - S10 df / fmi: lambda = 1 - 7.5e-13. mice 3.20.0 barnard.rubin forms (1 - lambda) by subtraction, so its df carries
#    relative error up to eps / (1 - lambda) = 2.2e-16 / 7.5e-13 = 3e-4 (measured 8.9e-5). An implementation that forms
#    1 - lambda as ubar / t (algebraically identical) has no cancellation.
#  - V05 mice::D1(dfcom = Inf): mice passes df.com = Inf to mitml, whose Reiter (2007) branch then yields NaN df2; the
#    asymptotic D1 df is Li et al. (1991) (mitml df.com = NULL), which is what the oracle records for V05.
AGREEMENT_EXCEPTIONS = {("S10", "df"): 3e-4, ("S10", "fmi"): 3e-4}
CROSS_ROUTE_EXCEPTIONS = {("V05.D1[x,group]", "df2_mice_D1"): "mice::D1(dfcom = Inf) -> NaN df2 (native limitation)"}


def close(a: float, b: float, cls: str) -> bool:
    if math.isinf(a) or math.isinf(b) or math.isnan(a) or math.isnan(b):
        return a == b or (math.isnan(a) and math.isnan(b))
    rel, ab = TOL[cls]
    return abs(a - b) <= max(ab, rel * max(abs(a), abs(b)))


tailref = {(r["case"], r["key"]): r["value"] for r in csv.DictReader((HERE / "expected_tail.csv").open(encoding="utf-8"))}
# disclosed native tail limitations (the mpmath value is the reference):
#  - S08 (df ~ 1.8e36): R receives x = df / (df + t^2) rounded to 1, pbeta(1, ...) = 1, log p = 0 (true -1.1479)
#  - S10: native tails evaluated at the cancellation-affected df (see above)
TAIL_EXCEPTIONS = {("S08", "logp"), ("S08", "p"), ("S10", "logp"), ("S10", "p")}
native = {(r["case"], r["key"]): r for r in csv.DictReader((HERE / "expected_native.csv").open(encoding="utf-8"))}
exact = {(r["case"], r["key"]): r["value"] for r in csv.DictReader((HERE / "expected_exact.csv").open(encoding="utf-8"))}
log = []
bad = 0
worst: dict[str, float] = {}
for k, ex in exact.items():
    if k not in native or k[1] in ("status", "reason"):
        continue
    a, b = value(ex), value(native[k]["value"])
    cls = tclass(*k)
    ok = close(a, b, cls)
    if not ok and k in AGREEMENT_EXCEPTIONS and abs(a - b) <= AGREEMENT_EXCEPTIONS[k] * abs(a):
        log.append(f"EXCEPTION (disclosed native cancellation) {k} exact={a!r} native={b!r} rel={abs(a - b) / abs(a):.3g}")
        continue
    if math.isfinite(a) and a != 0:
        worst[cls] = max(worst.get(cls, 0.0), abs(a - b) / abs(a))
    if not ok:
        bad += 1
        log.append(f"DISAGREE {k} exact={ex} native={native[k]['value']} class={cls}")
for k, tv in tailref.items():
    if k in native:
        a, b = value(tv), value(native[k]["value"])
        if a == 0.0 and b == 0.0:
            continue
        if not close(a, b, tclass(*k)):
            if k in TAIL_EXCEPTIONS:
                log.append(f"EXCEPTION (disclosed native tail limitation) {k} mpmath={tv} native={native[k]['value']}")
                continue
            bad += 1
            log.append(f"TAIL DISAGREE {k} mpmath={tv} native={native[k]['value']}")
        elif a != 0:
            worst["tail(native vs mpmath)"] = max(worst.get("tail(native vs mpmath)", 0.0), abs(a - b) / abs(a))
# cross-route identities recorded by the native oracle: mice::pool == pool.scalar, mice::D1 == mitml .D1, L'TL
pairs = []
for (c, key), r in native.items():
    if key.startswith("mice_pool."):
        base = {"estimate": "qbar", "riv": "riv"}.get(key.split(".", 1)[1], key.split(".", 1)[1])
        if base == "dfcom":
            continue
        pairs.append(((c, key), (c, base)))
    if key == "F_mice_D1":
        pairs.append(((c, key), (c, "F")))
    if key == "df2_mice_D1":
        pairs.append(((c, key), (c, "df2")))
    if key == "t_from_vector":
        pairs.append(((c, key), (c, "t")))
for (k1, k2) in pairs:
    if k1 in CROSS_ROUTE_EXCEPTIONS:
        log.append(f"EXCEPTION (disclosed native limitation) {k1}: native {native[k1]['value']}; {CROSS_ROUTE_EXCEPTIONS[k1]}")
        continue
    ref = exact.get(k2) or native[k2]["value"]
    if not close(value(native[k1]["value"]), value(ref), tclass(*k2)):
        bad += 1
        log.append(f"CROSS-ROUTE DISAGREE {k1} vs {k2}: {native[k1]['value']} vs {ref}")
rows = []
keys = sorted(set(exact) | set(native) | set(tailref), key=lambda k: (k[0], k[1]))
for k in keys:
    if k in native and k not in exact and k not in tailref and native[k]["value"] == "NaN":
        continue   # native NaN of an undefined case (its predeclared status is the expectation)
    if k[1] in ("native_behavior", "native_error") or k[1].startswith("mice_pool.") or k[1] in (
            "F_mice_D1", "df2_mice_D1", "t_from_vector", "logp_r_pt"):
        continue
    if k in tailref:
        src, v = "mpmath", tailref[k]
        if k[1] == "p" and "e-" in v and int(v.split("e-")[1]) > 300:
            v = "0"   # p below the double range: pinned as underflow; the value is carried by logp
    elif k in exact:
        src, v = "exact", exact[k]
    else:
        src, v = "native", native[k]["value"]
    cls = "status" if k[1] in ("status", "reason") else tclass(*k)
    rows.append([k[0], k[1], v, src, cls])
with (HERE / "expected.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["case", "key", "expected", "oracle", "tolerance_class"])
    w.writerows(rows)
log.append(f"shared keys compared: exact vs native; worst relative disagreement per class: {worst}")
log.append(f"cross-route identities checked: {len(pairs)}")
log.append(f"expected.csv rows: {len(rows)}; disagreements: {bad}")
(HERE / "logs" / "oracle_agreement.log").write_bytes(("\n".join(log) + "\n").encode("utf-8"))
print("\n".join(log[-3:]))
sys.exit(1 if bad else 0)
