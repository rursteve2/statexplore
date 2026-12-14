"""PF109 (rater agreement, A01-A04) fixture generator and independent numpy oracle.

Run:  python generate.py   (numpy + scipy; writes the case CSVs and expected_numpy.csv next to this file)
Seed: 20261214 (numpy default_rng), one child stream per case in the order below.

The oracle is written from the published definitions with explicit loops; it never imports StatExplore code.
  Cohen (1960) / weighted kappa with agreement weights; non-null variance Fleiss, Cohen & Everitt (1969); null variance
  idem; Fleiss (1971) kappa with Fleiss, Nee & Landis (1979) null SE and category kappas; Light (1971) mean pairwise
  Cohen kappa; Krippendorff (2011) coincidence-matrix alpha (nominal / ordinal / interval / ratio); Gwet (2014) AC1/AC2
  with the Gwet (2008) variance conditional on raters (t(n-1) CI, upper capped at 1, two-sided p); Kendall (1948) W
  with tie correction. Native R references (irr, irrCAC, psych) are produced separately by native_reference.R.
"""
from __future__ import annotations

import csv
import itertools
import math
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).parent
SEED = 20261214
CUSTOM_W = [[1, .5, 0, 0, 0], [.5, 1, .5, 0, 0], [0, .5, 1, .5, 0], [0, 0, .5, 1, .5], [0, 0, 0, .5, 1]]
CUSTOM_TEXT = "1,.5,0,0,0;.5,1,.5,0,0;0,.5,1,.5,0;0,0,.5,1,.5;0,0,0,.5,1"


def write_csv(name, header, rows):
    lines = [",".join(header)] + [",".join("" if v is None else (str(int(v)) if isinstance(v, (int, np.integer)) or
                                                                  (isinstance(v, float) and v.is_integer() and abs(v) < 1e15) else repr(float(v)))
                                           for v in r) for r in rows]
    (HERE / name).write_bytes(("\n".join(lines) + "\n").encode())


# ------------------------------------------------------------------------------------------- data

def gen():
    root = np.random.default_rng(SEED)
    ss = root.bit_generator._seed_seq.spawn(12)
    rngs = [np.random.default_rng(s) for s in ss]
    cases = {}
    # 1 two raters, nominal 4 categories, 80 subjects, ~10 % of subjects miss one rating
    r = rngs[0]; n = 80
    truth = r.choice(4, n, p=[.4, .3, .2, .1]) + 1
    a = np.where(r.random(n) < .8, truth, r.integers(1, 5, n))
    b = np.where(r.random(n) < .7, truth, r.integers(1, 5, n))
    a = a.astype(object); b = b.astype(object)
    for i in r.choice(n, 5, replace=False): a[i] = None
    for i in r.choice(n, 4, replace=False): b[i] = None
    cases["k2_nominal"] = (["id", "r1", "r2"], [[i + 1, a[i], b[i]] for i in range(n)])
    # 2 two raters, ordinal 5 categories (rater 2 never uses category 5), 70 subjects
    r = rngs[1]; n = 70
    t = r.integers(1, 6, n)
    a = np.clip(t + r.choice([-1, 0, 0, 0, 1], n), 1, 5)
    b = np.clip(t + r.choice([-1, 0, 0, 1], n), 1, 4)
    cases["k2_ordinal"] = (["id", "r1", "r2"], [[i + 1, int(a[i]), int(b[i])] for i in range(n)])
    # 3 prevalence skew: 92 % category 1
    r = rngs[2]; n = 100
    a = np.where(r.random(n) < .92, 1, 2); b = np.where(r.random(n) < .9, a, 3 - a)
    cases["k2_skew"] = (["id", "r1", "r2"], [[i + 1, int(a[i]), int(b[i])] for i in range(n)])
    # 4 degenerate: both raters constant (p_e = 1)
    cases["k2_degenerate"] = (["id", "r1", "r2"], [[i + 1, 1, 1] for i in range(20)])
    # 5 one rater constant (p_e < 1, kappa = 0)
    r = rngs[3]; n = 25
    b = r.integers(1, 3, n)
    cases["k2_one_constant"] = (["id", "r1", "r2"], [[i + 1, 1, int(b[i])] for i in range(n)])
    # 6 five raters, 3 nominal categories, complete, 50 subjects
    r = rngs[4]; n = 50
    t = r.choice(3, n, p=[.5, .3, .2]) + 1
    M = np.where(r.random((n, 5)) < .65, t[:, None], r.integers(1, 4, (n, 5)))
    cases["m_nominal"] = (["id"] + [f"r{j + 1}" for j in range(5)], [[i + 1, *map(int, M[i])] for i in range(n)])
    # 7 four raters with missing ratings (varying count; one unit with 1 rating, one with none), ordinal 4 categories
    r = rngs[5]; n = 45
    t = r.integers(1, 5, n)
    M = np.clip(t[:, None] + r.choice([-1, 0, 0, 0, 1], (n, 4)), 1, 4).astype(object)
    miss = r.random((n, 4)) < .2
    M[miss] = None
    M[0, :] = None; M[1, 1:] = None
    M[2, :] = [1, 1, 1, 1]
    cases["m_missing"] = (["id"] + [f"r{j + 1}" for j in range(4)], [[i + 1, *M[i]] for i in range(n)])
    # 8 Krippendorff (2011) worked example: 4 coders x 12 units, values 1..5, missing
    K11 = [[1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None],
           [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, None, 3],
           [None, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, None],
           [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, None]]
    cases["kripp2011"] = (["unit", "A", "B", "C", "D"], [[u + 1] + [K11[c][u] for c in range(4)] for u in range(12)])
    # 9 all pairable values identical (D_e = 0)
    cases["kripp_single"] = (["unit", "A", "B", "C"], [[u + 1, 2, 2 if u % 3 else None, 2] for u in range(8)])
    # 10 Kendall: 8 subjects ranked by 4 raters, no ties; with ties; all tied; incomplete
    r = rngs[6]; n = 8
    base = r.permutation(n) + 1
    R = np.column_stack([np.argsort(np.argsort(base + r.normal(0, 2, n))) + 1 for _ in range(4)])
    cases["kendall_noties"] = (["id", "j1", "j2", "j3", "j4"], [[i + 1, *map(int, R[i])] for i in range(n)])
    S = np.column_stack([np.round(base / 2 + r.normal(0, 1, n)) for _ in range(4)])
    cases["kendall_ties"] = (["id", "j1", "j2", "j3", "j4"], [[i + 1, *map(float, S[i])] for i in range(n)])
    cases["kendall_alltied"] = (["id", "j1", "j2", "j3"], [[i + 1, 3, 3, 3] for i in range(6)])
    Ri = R.astype(object); Ri[3, 2] = None
    cases["kendall_incomplete"] = (["id", "j1", "j2", "j3", "j4"], [[i + 1, *Ri[i]] for i in range(n)])
    return cases


# ------------------------------------------------------------------------------------------- oracle

def weights(K, kind):
    W = np.zeros((K, K))
    for i in range(K):
        for j in range(K):
            if kind == "none":
                W[i, j] = 1.0 if i == j else 0.0
            elif kind == "linear":
                W[i, j] = 1 - abs(i - j) / (K - 1)
            elif kind == "quadratic":
                W[i, j] = 1 - (i - j) ** 2 / (K - 1) ** 2
            elif kind == "ordinal":
                m = lambda d: (d + 1) * d / 2
                W[i, j] = 1 - m(abs(i - j)) / m(K - 1)
    return W


def kappa(a, b, cats, W):
    K = len(cats); n = 0
    T = np.zeros((K, K))
    for x, y in zip(a, b):
        if x is None or y is None:
            continue
        T[cats.index(x), cats.index(y)] += 1; n += 1
    P = T / n; r = P.sum(1); c = P.sum(0)
    po = sum(W[i, j] * P[i, j] for i in range(K) for j in range(K))
    pe = sum(W[i, j] * r[i] * c[j] for i in range(K) for j in range(K))
    if abs(1 - pe) < 1e-12:
        return dict(n=n, po=po, pe=pe, kappa=float("nan"))
    k = (po - pe) / (1 - pe)
    wi = [sum(c[j] * W[i, j] for j in range(K)) for i in range(K)]
    wj = [sum(r[i] * W[i, j] for i in range(K)) for j in range(K)]
    A = sum(P[i, j] * (W[i, j] - (wi[i] + wj[j]) * (1 - k)) ** 2 for i in range(K) for j in range(K))
    v1 = (A - (k - pe * (1 - k)) ** 2) / (n * (1 - pe) ** 2)
    A0 = sum(r[i] * c[j] * (W[i, j] - (wi[i] + wj[j])) ** 2 for i in range(K) for j in range(K))
    v0 = (A0 - pe ** 2) / (n * (1 - pe) ** 2)
    se, se0 = math.sqrt(max(v1, 0)), math.sqrt(max(v0, 0))
    z = k / se0 if se0 > 0 else float("nan")
    return dict(n=n, po=po, pe=pe, kappa=k, se=se, se0=se0, z=z, p=2 * stats.norm.sf(abs(z)) if se0 > 0 else float("nan"),
                ci_low=k - stats.norm.ppf(.975) * se, ci_high=k + stats.norm.ppf(.975) * se,
                po_raw=sum(T[i, i] for i in range(K)) / n)


def fleiss(M, cats):
    n = len(M); K = len(cats)
    cnt = np.array([[sum(1 for v in row if v == c) for c in cats] for row in M], float)
    m = cnt[0].sum()
    pj = cnt.sum(0) / (n * m); qj = 1 - pj
    Pi = [(sum(x * x for x in cnt[i]) - m) / (m * (m - 1)) for i in range(n)]
    Pb = sum(Pi) / n; Pe = sum(p * p for p in pj)
    k = (Pb - Pe) / (1 - Pe)
    spq = sum(pj * qj)
    se0 = math.sqrt(2) / (spq * math.sqrt(n * m * (m - 1))) * math.sqrt(spq ** 2 - sum(pj * qj * (qj - pj)))
    kj = [1 - sum(cnt[i, j] * (m - cnt[i, j]) for i in range(n)) / (n * m * (m - 1) * pj[j] * qj[j]) for j in range(K)]
    return dict(kappa=k, se0=se0, z=k / se0, p=2 * stats.norm.sf(abs(k / se0)), P_bar=Pb, P_e=Pe, kj=kj, n=n, m=m)


def light(M, cats):
    m = len(M[0])
    ks = [kappa([r[i] for r in M], [r[j] for r in M], cats, weights(len(cats), "none"))["kappa"]
          for i, j in itertools.combinations(range(m), 2)]
    return sum(ks) / len(ks), ks


def kripp(M, metric, vals):
    """M: units x coders with None; vals: sorted distinct values (categories)."""
    K = len(vals)
    o = np.zeros((K, K))
    for row in M:
        v = [x for x in row if x is not None]
        mu = len(v)
        if mu < 2:
            continue
        for i in range(mu):
            for j in range(mu):
                if i != j:
                    o[vals.index(v[i]), vals.index(v[j])] += 1 / (mu - 1)
    nc = o.sum(1); N = nc.sum()

    def d2(c, k):
        if metric == "nominal":
            return 0.0 if c == k else 1.0
        if metric == "ordinal":
            lo, hi = min(c, k), max(c, k)
            return (sum(nc[lo:hi + 1]) - (nc[c] + nc[k]) / 2) ** 2
        if metric == "interval":
            return (vals[c] - vals[k]) ** 2
        if metric == "ratio":
            s = vals[c] + vals[k]
            return 0.0 if s == 0 else ((vals[c] - vals[k]) / s) ** 2
    Do = sum(o[c, k] * d2(c, k) for c in range(K) for k in range(K)) / N
    De = sum(nc[c] * nc[k] * d2(c, k) for c in range(K) for k in range(K)) / (N * (N - 1))
    return dict(alpha=1 - Do / De if De > 0 else float("nan"), Do=Do, De=De, N=N)


def gwet(M, cats, W, conf=.95):
    rows = [r for r in M if any(v is not None for v in r)]
    n = len(rows); q = len(cats)
    A = np.array([[sum(1 for v in r if v == c) for c in cats] for r in rows], float)
    ri = A.sum(1)
    Aw = np.array([[sum(W[k, l] * A[i, l] for l in range(q)) for k in range(q)] for i in range(n)])
    sq = np.array([sum(A[i, k] * (Aw[i, k] - 1) for k in range(q)) for i in range(n)])
    two = ri >= 2; n2 = two.sum()
    pa = sum(sq[i] / (ri[i] * (ri[i] - 1)) for i in range(n) if two[i]) / n2
    pi = np.array([sum(A[i, k] / ri[i] for i in range(n)) / n for k in range(q)])
    Tw = W.sum()
    pe = Tw * sum(pi * (1 - pi)) / (q * (q - 1))
    ac = (pa - pe) / (1 - pe)
    pai = np.array([sq[i] / (ri[i] * (ri[i] - 1)) if two[i] else 0.0 for i in range(n)])
    aci = (n / n2) * (pai - pe * two) / (1 - pe)
    pei = np.array([(Tw / (q * (q - 1))) * sum(A[i, k] * (1 - pi[k]) for k in range(q)) / ri[i] for i in range(n)])
    acx = aci - 2 * (1 - ac) * (pei - pe) / (1 - pe)
    se = math.sqrt(sum((acx - ac) ** 2) / (n * (n - 1)))
    tq = stats.t.ppf(1 - (1 - conf) / 2, n - 1)
    return dict(ac=ac, pa=pa, pe=pe, se=se, lo=ac - tq * se, hi=min(1.0, ac + tq * se),
                p=2 * stats.t.sf(abs(ac / se), n - 1), n=n)


def kendall(R):
    R = np.asarray(R, float); n, m = R.shape
    ranks = np.column_stack([stats.rankdata(R[:, j]) for j in range(m)])
    Ri = ranks.sum(1); S = ((Ri - Ri.mean()) ** 2).sum()
    T = 0.0
    for j in range(m):
        _, cnt = np.unique(ranks[:, j], return_counts=True)
        T += float(((cnt ** 3) - cnt).sum())
    den = m * m * (n ** 3 - n) - m * T
    W = 12 * S / den
    chi = m * (n - 1) * W
    return dict(W=W, W_uncorrected=12 * S / (m * m * (n ** 3 - n)), T=T, chi_square=chi, p=stats.chi2.sf(chi, n - 1))


def main():
    cases = gen()
    for name, (hdr, rows) in cases.items():
        write_csv(f"{name}.csv", hdr, rows)
    out = []

    def add(case, metric, value, tier="CF"):
        out.append([case, metric, repr(float(value)), tier])
    # A01
    for case, cats, kinds in [("k2_nominal", [1, 2, 3, 4], ["none"]),
                              ("k2_ordinal", [1, 2, 3, 4, 5], ["none", "linear", "quadratic", "custom"]),
                              ("k2_skew", [1, 2], ["none"]), ("k2_one_constant", [1, 2], ["none"])]:
        hdr, rows = cases[case]
        a = [r[1] for r in rows]; b = [r[2] for r in rows]
        for kind in kinds:
            W = np.array(CUSTOM_W, float) if kind == "custom" else weights(len(cats), kind)
            k = kappa(a, b, cats, W)
            for key in ("n", "po", "pe", "kappa", "se", "se0", "z", "p", "ci_low", "ci_high", "po_raw"):
                add(case, f"kappa.{kind}.{key}", k[key], "EXACT" if key == "n" else "CF")
    k = kappa([r[1] for r in cases["k2_degenerate"][1]], [r[2] for r in cases["k2_degenerate"][1]], [1], weights(1, "none"))
    add("k2_degenerate", "kappa.none.pe", k["pe"])
    # A02
    M = [r[1:] for r in cases["m_nominal"][1]]
    f = fleiss(M, [1, 2, 3])
    for key in ("kappa", "se0", "z", "p", "P_bar", "P_e"):
        add("m_nominal", f"fleiss.{key}", f[key])
    for j, v in enumerate(f["kj"]):
        add("m_nominal", f"fleiss.category{j + 1}", v)
    L, ks = light(M, [1, 2, 3])
    add("m_nominal", "light.kappa", L)
    for idx, (i, j) in enumerate(itertools.combinations(range(5), 2)):
        add("m_nominal", f"pair.r{i + 1}_r{j + 1}.kappa", ks[idx])
    # A03
    Mm = [r[1:] for r in cases["m_missing"][1]]
    for metric in ("nominal", "ordinal", "interval"):
        add("m_missing", f"kripp.{metric}.alpha", kripp(Mm, metric, [1, 2, 3, 4])["alpha"])
    for kind in ("none", "linear", "quadratic", "ordinal"):
        g = gwet(Mm, [1, 2, 3, 4], weights(4, kind))
        for key in ("ac", "pa", "pe", "se", "lo", "hi", "p", "n"):
            add("m_missing", f"gwet.{kind}.{key}", g[key], "EXACT" if key == "n" else "CF")
    Mk = [r[1:] for r in cases["kripp2011"][1]]
    for metric in ("nominal", "ordinal", "interval", "ratio"):
        kk = kripp(Mk, metric, [1, 2, 3, 4, 5])
        add("kripp2011", f"kripp.{metric}.alpha", kk["alpha"])
        add("kripp2011", f"kripp.{metric}.D_o", kk["Do"]); add("kripp2011", f"kripp.{metric}.D_e", kk["De"])
    # published values, Krippendorff (2011) "Computing Krippendorff's alpha-reliability", 3 decimals
    for metric, v in (("nominal", .743), ("ordinal", .815), ("interval", .849), ("ratio", .797)):
        out.append(["kripp2011", f"published.{metric}.alpha", repr(v), "PUBLISHED_3DP"])
    g = gwet([r[1:] for r in cases["m_nominal"][1]], [1, 2, 3], weights(3, "none"))
    for key in ("ac", "se", "lo", "hi"):
        add("m_nominal", f"gwet.none.{key}", g[key])
    g = gwet([r[1:] for r in cases["k2_skew"][1]], [1, 2], weights(2, "none"))
    add("k2_skew", "gwet.none.ac", g["ac"])
    # A04
    for case in ("kendall_noties", "kendall_ties"):
        kw = kendall([r[1:] for r in cases[case][1]])
        for key in ("W", "W_uncorrected", "T", "chi_square", "p"):
            add(case, f"kendall.{key}", kw[key])
    with open(HERE / "expected_numpy.csv", "w", newline="\n", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["case", "metric", "value", "tier"])
        w.writerows(out)
    print(len(out), "expected values")


if __name__ == "__main__":
    main()
