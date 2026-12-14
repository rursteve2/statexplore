"""PF110 (ICC, Bland-Altman, CCC, SEM/MDC: A05-A09) fixture generator and independent numpy / scipy oracle.

Run:  python generate.py   (numpy, scipy). Seed 20261215 (numpy default_rng), one spawned stream per case.

Oracle (never imports StatExplore code):
  ANOVA mean squares by explicit loops; ICC forms and intervals of McGraw & Wong (1996) (exact F; approximate
  Satterthwaite-type for absolute agreement, average-measure by Spearman-Brown of the single-measure bounds);
  REML for (1|subject) [+ (1|rater)] [+ rater fixed] by direct maximisation of the restricted log-likelihood (scipy
  L-BFGS-B on log-SD, dense V); Bland-Altman bias / SD / limits, t interval of the bias, exact limit intervals
  (Carkeet 2015) from the noncentral t quantile computed twice (scipy.stats.nct.ppf / Boost and a scipy.integrate quadrature root),
  approximate Bland & Altman (1999) intervals; OLS diagnostics; Bland & Altman (2007) replicate methods; Lin (1989)
  CCC (exact rational moments) with Fisher-z variance; SEM / MDC.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

from fractions import Fraction

from scipy import integrate
import numpy as np
from scipy import optimize, stats

HERE = Path(__file__).parent
SEED = 20261215
CONF = 0.95


def write_csv(name, header, rows):
    def f(v):
        if v is None:
            return ""
        if isinstance(v, str):
            return v
        if isinstance(v, (int, np.integer)):
            return str(int(v))
        return repr(float(v))
    (HERE / name).write_bytes(("\n".join([",".join(header)] + [",".join(f(v) for v in r) for r in rows]) + "\n").encode())


def gen():
    ss = np.random.default_rng(SEED).bit_generator._seed_seq.spawn(16)
    R = [np.random.default_rng(s) for s in ss]
    C = {}
    # balanced 30 x 4: sigma_s = 2, rater offsets, sigma_e = 1; second matrix adds a scale effect to rater 4
    r = R[0]; n, k = 30, 4
    s = r.normal(0, 2, n); off = np.array([-1.0, 0.0, 0.5, 1.5]); e = r.normal(0, 1, (n, k))
    Y = 20 + s[:, None] + off[None, :] + e
    C["icc_balanced"] = (["id", "r1", "r2", "r3", "r4"], [[i + 1, *np.round(Y[i], 3)] for i in range(n)])
    Y2 = np.round(Y, 3).copy(); Y2[:, 3] = np.round(20 + 1.3 * (Y2[:, 3] - 20), 3)
    C["icc_scale"] = (["id", "r1", "r2", "r3", "r4"], [[i + 1, *Y2[i]] for i in range(n)])
    # negative ICC: within-subject spread larger than between
    r = R[1]; n = 10
    a = r.normal(0, 1, n); Yn = np.column_stack([a, -a + r.normal(0, .3, n), r.normal(0, 1, n)])
    C["icc_negative"] = (["id", "r1", "r2", "r3"], [[i + 1, *np.round(Yn[i], 3)] for i in range(n)])
    C["icc_zero"] = (["id", "r1", "r2", "r3"], [[i + 1, 5.0, 5.0, 5.0] for i in range(8)])
    Yu = np.round(Y, 3).astype(object); Yu[2, 1] = None; Yu[7, 3] = None
    C["icc_unbalanced_wide"] = (["id", "r1", "r2", "r3", "r4"], [[i + 1, *Yu[i]] for i in range(30)])
    # unbalanced long: crossed incomplete (40 subjects, 5 raters, each subject rated by 2-5 raters)
    r = R[2]; n = 40
    s = r.normal(0, 1.5, n); ro = r.normal(0, .7, 5)
    rows = []
    for i in range(n):
        raters = sorted(r.choice(5, r.integers(2, 6), replace=False))
        for j in raters:
            rows.append([i + 1, j + 1, round(float(50 + s[i] + ro[j] + r.normal(0, 1)), 3)])
    C["vc_crossed"] = (["subject", "rater", "score"], rows)
    # one-way unbalanced (different raters per subject): 35 subjects with 1-4 ratings
    r = R[3]; rows = []
    for i in range(35):
        si = r.normal(0, 1)
        for j in range(r.integers(1, 5)):
            rows.append([i + 1, 100 * (i + 1) + j, round(float(10 + si + r.normal(0, .8)), 3)])
    C["vc_oneway"] = (["subject", "rater", "score"], rows)
    # disconnected crossed design: subjects 1-10 rated by raters 1-2, subjects 11-20 by raters 3-4
    r = R[4]; rows = []
    for i in range(20):
        for j in ((1, 2) if i < 10 else (3, 4)):
            rows.append([i + 1, j, round(float(r.normal(5, 1)), 3)])
    C["vc_disconnected"] = (["subject", "rater", "score"], rows)
    # balanced long (equals icc_balanced) for the ANOVA = REML check
    C["vc_balanced"] = (["subject", "rater", "score"], [[i + 1, j + 1, float(np.round(Y, 3)[i, j])] for i in range(30) for j in range(4)])
    # Bland-Altman: 40 pairs, B = A + 0.5 + N(0, 1)
    r = R[5]; n = 40
    A = r.normal(100, 10, n); B = A + 0.5 + r.normal(0, 1, n)
    C["ba_paired"] = (["id", "A", "B"], [[i + 1, round(float(A[i]), 3), round(float(B[i]), 3)] for i in range(n)])
    # proportional bias: B = 1.1 A - 5 + noise
    r = R[6]; A = r.uniform(20, 80, 50); B = 1.1 * A - 5 + r.normal(0, 1.5, 50)
    C["ba_proportional"] = (["id", "A", "B"], [[i + 1, round(float(A[i]), 3), round(float(B[i]), 3)] for i in range(50)])
    # positive only, multiplicative error (log ratio)
    r = R[7]; A = np.exp(r.normal(3, .6, 45)); B = A * np.exp(r.normal(.05, .08, 45))
    C["ba_positive"] = (["id", "A", "B"], [[i + 1, round(float(A[i]), 4), round(float(B[i]), 4)] for i in range(45)])
    C["ba_nonpositive"] = (["id", "A", "B"], [[i + 1, float(i) - 1.0, float(i) + .5] for i in range(12)])
    C["ba_repeated_rows"] = (["id", "A", "B"], [[i // 2 + 1, round(float(10 + i * .3), 3), round(float(10.2 + i * .31), 3)] for i in range(20)])
    # large n (ncp > 37.62 where R's pt(ncp) approximates): 600 pairs
    r = R[8]; A = r.normal(0, 1, 600); B = A + r.normal(.2, .5, 600)
    C["ba_large"] = (["id", "A", "B"], [[i + 1, round(float(A[i]), 4), round(float(B[i]), 4)] for i in range(600)])
    # replicate design: 24 subjects, 1-4 paired replicates (unequal m_i), true value varies within subject
    r = R[9]; rows = []
    for i in range(24):
        mu = r.normal(50, 8); bi = r.normal(0, .8)
        for j in range(r.integers(1, 5)):
            t = mu + r.normal(0, 2)
            rows.append([i + 1, j + 1, round(float(t + r.normal(0, .7)), 3), round(float(t + 1 + bi + r.normal(0, .7)), 3)])
    C["ba_replicates"] = (["subject", "rep", "A", "B"], rows)
    # CCC: 35 pairs with location and scale shift; degenerate (both constant)
    r = R[10]; X = r.normal(10, 2, 35); Yc = 0.5 + 0.9 * X + r.normal(0, 1, 35)
    C["ccc_pairs"] = (["id", "X", "Y"], [[i + 1, round(float(X[i]), 3), round(float(Yc[i]), 3)] for i in range(35)])
    C["ccc_constant"] = (["id", "X", "Y"], [[i + 1, 3.0, 4.0] for i in range(10)])
    return C


# ------------------------------------------------------------------------------------------- oracle

def ms(Y):
    Y = np.asarray(Y, float); n, k = Y.shape
    g = Y.mean(); rm = Y.mean(1); cm = Y.mean(0)
    ssr = sum(k * (rm[i] - g) ** 2 for i in range(n)); ssc = sum(n * (cm[j] - g) ** 2 for j in range(k))
    sse = sum((Y[i, j] - rm[i] - cm[j] + g) ** 2 for i in range(n) for j in range(k))
    ssw = sum((Y[i, j] - rm[i]) ** 2 for i in range(n) for j in range(k))
    return dict(n=n, k=k, MSR=ssr / (n - 1), MSC=ssc / (k - 1), MSE=sse / ((n - 1) * (k - 1)), MSW=ssw / (n * (k - 1)))


def icc(M, model, typ, unit, conf=CONF):
    n, k = M["n"], M["k"]; MSR, MSC, MSE, MSW = M["MSR"], M["MSC"], M["MSE"], M["MSW"]; a = (1 - conf) / 2
    if model == "oneway" or typ == "consistency":
        E = MSW if model == "oneway" else MSE
        df2 = n * (k - 1) if model == "oneway" else (n - 1) * (k - 1)
        F = MSR / E
        est = (MSR - E) / (MSR + (k - 1) * E) if unit == "single" else (MSR - E) / MSR
        FL = F / stats.f.ppf(1 - a, n - 1, df2); FU = F * stats.f.ppf(1 - a, df2, n - 1)
        lo, hi = ((FL - 1) / (FL + k - 1), (FU - 1) / (FU + k - 1)) if unit == "single" else (1 - 1 / FL, 1 - 1 / FU)
    else:
        F = MSR / MSE; df2 = (n - 1) * (k - 1)
        r1 = (MSR - MSE) / (MSR + (k - 1) * MSE + k * (MSC - MSE) / n)
        est = r1 if unit == "single" else (MSR - MSE) / (MSR + (MSC - MSE) / n)
        aa = k * r1 / (n * (1 - r1)); bb = 1 + k * r1 * (n - 1) / (n * (1 - r1))
        v = (aa * MSC + bb * MSE) ** 2 / ((aa * MSC) ** 2 / (k - 1) + (bb * MSE) ** 2 / ((n - 1) * (k - 1)))
        Fs = stats.f.ppf(1 - a, n - 1, v); Fs2 = stats.f.ppf(1 - a, v, n - 1)
        L = n * (MSR - Fs * MSE) / (Fs * (k * MSC + (k * n - k - n) * MSE) + n * MSR)
        U = n * (Fs2 * MSR - MSE) / (k * MSC + (k * n - k - n) * MSE + n * Fs2 * MSR)
        lo, hi = (L, U) if unit == "single" else (k * L / (1 + (k - 1) * L), k * U / (1 + (k - 1) * U))
    return dict(estimate=est, lo=lo, hi=hi, F=F, df2=df2, p=stats.f.sf(F, n - 1, df2))


def reml(y, Zs, X, start):
    """Restricted log-likelihood maximisation; Zs: list of indicator matrices; returns variances and REML criterion
    (-2 * restricted log-likelihood, lme4 REMLcrit convention)."""
    y = np.asarray(y, float); N = len(y); p = X.shape[1]

    def nll(th):
        v = np.exp(2 * th)
        V = v[-1] * np.eye(N)
        for vi, Z in zip(v[:-1], Zs):
            V += vi * Z @ Z.T
        Lc = np.linalg.cholesky(V)
        Vi = np.linalg.inv(V)
        XtVi = X.T @ Vi
        A = XtVi @ X
        b = np.linalg.solve(A, XtVi @ y)
        r = y - X @ b
        return 0.5 * (2 * np.log(np.diag(Lc)).sum() + np.linalg.slogdet(A)[1] + r @ Vi @ r + (N - p) * np.log(2 * np.pi))
    best = None
    for s0 in start:
        res = optimize.minimize(nll, np.log(np.sqrt(np.asarray(s0, float))), method="L-BFGS-B",
                                bounds=[(-12, 6)] * len(s0), options=dict(ftol=1e-15, gtol=1e-10, maxiter=5000))
        if best is None or res.fun < best.fun:
            best = res
    return np.exp(2 * best.x), 2 * best.fun


def indicators(codes):
    lv = sorted(set(codes)); Z = np.zeros((len(codes), len(lv)))
    for i, c in enumerate(codes):
        Z[i, lv.index(c)] = 1
    return Z, lv


def qnct_mp(p, df, ncp):
    """Second, independent noncentral-t quantile: P(T <= t) = int Phi(t sqrt(v/df) - ncp) chi2_df(v) dv by
    scipy.integrate.quad over chi-square quantile pieces, inverted by brentq (cross-checks scipy.stats.nct / Boost)."""
    edges = [0.0] + [stats.chi2.ppf(q, df) for q in (1e-6, .01, .1, .5, .9, .99, 1 - 1e-6)] + [np.inf]
    def cdf(t):
        f = lambda v: stats.norm.cdf(t * math.sqrt(v / df) - ncp) * stats.chi2.pdf(v, df)
        return sum(integrate.quad(f, a, b, epsabs=1e-15, epsrel=1e-13, limit=500)[0] for a, b in zip(edges[:-1], edges[1:]))
    t0 = stats.nct.ppf(p, df, ncp)
    return optimize.brentq(lambda t: cdf(t) - p, t0 - 2, t0 + 2, xtol=1e-14, rtol=1e-14)


def ba(A, B, level=.95, conf=CONF, log=False):
    A = np.asarray(A, float); B = np.asarray(B, float)
    d = (np.log(B) - np.log(A)) if log else (B - A); m = (A + B) / 2; n = len(d)
    bias = d.mean(); sd = d.std(ddof=1); z = stats.norm.ppf(1 - (1 - level) / 2); a = (1 - conf) / 2
    tq = stats.t.ppf(1 - a, n - 1)
    out = dict(n=n, bias=bias, sd=sd, lower=bias - z * sd, upper=bias + z * sd,
               bias_lo=bias - tq * sd / math.sqrt(n), bias_hi=bias + tq * sd / math.sqrt(n))
    ql, qh = stats.nct.ppf(a, n - 1, z * math.sqrt(n)), stats.nct.ppf(1 - a, n - 1, z * math.sqrt(n))
    out.update(up_lo=bias + sd * ql / math.sqrt(n), up_hi=bias + sd * qh / math.sqrt(n),
               lo_lo=bias - sd * qh / math.sqrt(n), lo_hi=bias - sd * ql / math.sqrt(n))
    if n <= 100:
        qlm, qhm = qnct_mp(a, n - 1, z * math.sqrt(n)), qnct_mp(1 - a, n - 1, z * math.sqrt(n))
        out.update(up_lo_mp=bias + sd * qlm / math.sqrt(n), up_hi_mp=bias + sd * qhm / math.sqrt(n))
    se = sd * math.sqrt(1 / n + z * z / (2 * (n - 1)))
    out.update(up_lo_ap=out["upper"] - tq * se, up_hi_ap=out["upper"] + tq * se, lo_lo_ap=out["lower"] - tq * se,
               lo_hi_ap=out["lower"] + tq * se)
    for nm, yv in (("prop", d), ("het", np.abs(d))):
        Xm = np.column_stack([np.ones(n), m]); beta, *_ = np.linalg.lstsq(Xm, yv, rcond=None)
        res = yv - Xm @ beta; s2 = res @ res / (n - 2); cov = s2 * np.linalg.inv(Xm.T @ Xm)
        se_b = math.sqrt(cov[1, 1]); tt = beta[1] / se_b
        out.update({f"{nm}_slope": beta[1], f"{nm}_se": se_b, f"{nm}_lo": beta[1] - stats.t.ppf(1 - a, n - 2) * se_b,
                    f"{nm}_hi": beta[1] + stats.t.ppf(1 - a, n - 2) * se_b, f"{nm}_p": 2 * stats.t.sf(abs(tt), n - 2)})
    return out


def ba_rep(rows, method, level=.95):
    z = stats.norm.ppf(1 - (1 - level) / 2)
    subj = sorted({r[0] for r in rows})
    if method == "true_constant":
        dbar, ha, hb, ssa, ssb, Na, Nb = [], [], [], 0.0, 0.0, 0, 0
        for s_ in subj:
            a = [r[2] for r in rows if r[0] == s_ and r[2] is not None]; b = [r[3] for r in rows if r[0] == s_ and r[3] is not None]
            dbar.append(np.mean(b) - np.mean(a)); ha.append(1 / len(a)); hb.append(1 / len(b))
            ssa += sum((x - np.mean(a)) ** 2 for x in a); ssb += sum((x - np.mean(b)) ** 2 for x in b); Na += len(a); Nb += len(b)
        n = len(subj); swa = ssa / (Na - n); swb = ssb / (Nb - n)
        v = np.var(dbar, ddof=1) + (1 - np.mean(ha)) * swa + (1 - np.mean(hb)) * swb
        bias = float(np.mean(dbar))
    else:
        d = {s_: [r[3] - r[2] for r in rows if r[0] == s_] for s_ in subj}
        n = len(subj); N = sum(len(v_) for v_ in d.values()); allv = [x for v_ in d.values() for x in v_]
        gm = np.mean(allv)
        msb = sum(len(v_) * (np.mean(v_) - gm) ** 2 for v_ in d.values()) / (n - 1)
        msw = sum((x - np.mean(v_)) ** 2 for v_ in d.values() for x in v_) / (N - n)
        lam = (N * N - sum(len(v_) ** 2 for v_ in d.values())) / ((n - 1) * N)
        sb = (msb - msw) / lam
        if method == "true_varies":
            v = max(sb, 0) + msw; bias = float(gm)
        else:   # LMM d ~ 1 + (1|subject) by REML
            codes = [s_ for s_ in subj for _ in d[s_]]
            Z, _ = indicators(codes); X = np.ones((N, 1))
            vv, _ = reml(np.array(allv), [Z], X, [[1, 1], [.1, 1], [1, .1]])
            V = vv[0] * Z @ Z.T + vv[1] * np.eye(N); Vi = np.linalg.inv(V)
            bias = float(((X.T @ Vi @ np.array(allv)) / (X.T @ Vi @ X)).ravel()[0])
            v = vv[0] + vv[1]
            return dict(bias=bias, sd=math.sqrt(v), lower=bias - z * math.sqrt(v), upper=bias + z * math.sqrt(v),
                        s2_subject=vv[0], s2_residual=vv[1])
    return dict(bias=bias, sd=math.sqrt(v), lower=bias - z * math.sqrt(v), upper=bias + z * math.sqrt(v))


def ccc(X, Y, conf=CONF):
    """Moments in exact rational arithmetic (Fraction of the stored doubles), then Lin's formulas."""
    x = [Fraction(float(v)) for v in X]; y = [Fraction(float(v)) for v in Y]; n = len(x)
    mx = sum(x) / n; my = sum(y) / n
    sx2 = sum((v - mx) ** 2 for v in x) / n; sy2 = sum((v - my) ** 2 for v in y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y)) / n
    c = float(2 * sxy / (sx2 + sy2 + (mx - my) ** 2)); r = float(sxy) / math.sqrt(float(sx2 * sy2))
    u = float(mx - my) / float(sx2 * sy2) ** 0.25
    vz = (1 / (n - 2)) * ((1 - r ** 2) * c ** 2 / ((1 - c ** 2) * r ** 2) + 2 * c ** 3 * (1 - c) * u ** 2 / (r * (1 - c ** 2) ** 2)
                          - c ** 4 * u ** 4 / (2 * r ** 2 * (1 - c ** 2) ** 2))
    zq = stats.norm.ppf(1 - (1 - conf) / 2)
    return dict(ccc=c, r=r, u=u, var_z=vz, lo=math.tanh(math.atanh(c) - zq * math.sqrt(vz)),
                hi=math.tanh(math.atanh(c) + zq * math.sqrt(vz)), cb=c / r)


def main():
    C = gen()
    for nm, (h, rows) in C.items():
        write_csv(f"{nm}.csv", h, rows)
    out = []

    def add(case, metric, v, tier="CF"):
        out.append([case, metric, repr(float(v)), tier])
    for case in ("icc_balanced", "icc_scale", "icc_negative"):
        Y = np.array([r[1:] for r in C[case][1]], float); M = ms(Y)
        for key in ("MSR", "MSC", "MSE", "MSW"):
            add(case, f"ms.{key}", M[key])
        for model, typ in (("oneway", "agreement"), ("twoway", "agreement"), ("twoway", "consistency")):
            for unit in ("single", "average"):
                o = icc(M, model, typ, unit)
                for key in ("estimate", "F", "p"):
                    add(case, f"icc.{model}.{typ}.{unit}.{key}", o[key])
                for key in ("lo", "hi"):
                    add(case, f"icc.{model}.{typ}.{unit}.{key}", o[key], "SF")
    # SEM from residual on icc_balanced (sqrt MSE) and MDC95
    M = ms(np.array([r[1:] for r in C["icc_balanced"][1]], float))
    add("icc_balanced", "sem.residual", math.sqrt(M["MSE"])); add("icc_balanced", "mdc95.residual", stats.norm.ppf(.975) * math.sqrt(2) * math.sqrt(M["MSE"]))
    col = np.array([r[1] for r in C["icc_balanced"][1]], float)
    add("icc_balanced", "sem.rel0.8.r1", col.std(ddof=1) * math.sqrt(1 - .8))
    add("icc_balanced", "mdc90.rel0.8.r1", stats.norm.ppf(.95) * math.sqrt(2) * col.std(ddof=1) * math.sqrt(.2))
    # A06 REML
    for case, design in (("vc_crossed", "crossed"), ("vc_oneway", "oneway"), ("vc_balanced", "crossed"), ("vc_crossed", "fixed")):
        rows = C[case][1]; y = [r[2] for r in rows]
        Zs_, _ = indicators([r[0] for r in rows]); Zr, rl = indicators([r[1] for r in rows])
        if design == "crossed":
            v, crit = reml(y, [Zs_, Zr], np.ones((len(y), 1)), [[1, 1, 1], [2, .5, 1], [.5, .1, 1]])
            add(case, "vc.crossed.s2_subject", v[0], "PAR"); add(case, "vc.crossed.s2_rater", v[1], "PAR"); add(case, "vc.crossed.s2_resid", v[2], "PAR")
            add(case, "vc.crossed.icc_A1", v[0] / v.sum(), "PAR"); add(case, "vc.crossed.icc_C1", v[0] / (v[0] + v[2]), "PAR")
            add(case, "vc.crossed.reml", crit, "OBJ")
        elif design == "oneway":
            v, crit = reml(y, [Zs_], np.ones((len(y), 1)), [[1, 1], [.2, 1], [3, .5]])
            add(case, "vc.oneway.s2_subject", v[0], "PAR"); add(case, "vc.oneway.s2_resid", v[1], "PAR")
            add(case, "vc.oneway.icc1", v[0] / v.sum(), "PAR"); add(case, "vc.oneway.reml", crit, "OBJ")
        else:
            X = np.column_stack([np.ones(len(y))] + [Zr[:, j] for j in range(1, Zr.shape[1])])
            v, crit = reml(y, [Zs_], X, [[1, 1], [2, .5]])
            add(case, "vc.fixed.s2_subject", v[0], "PAR"); add(case, "vc.fixed.s2_resid", v[1], "PAR")
            add(case, "vc.fixed.icc_C1", v[0] / v.sum(), "PAR"); add(case, "vc.fixed.reml", crit, "OBJ")
    # A07
    for case, log in (("ba_paired", False), ("ba_proportional", False), ("ba_positive", True), ("ba_large", False)):
        rows = C[case][1]; o = ba([r[1] for r in rows], [r[2] for r in rows], log=log)
        for key, v in o.items():
            add(case, f"ba.{key}", v, "SF" if key.startswith(("up_", "lo_")) and not key.endswith("_ap") else
                "EXACT" if key == "n" else "CF")
    o = ba([r[1] for r in C["ba_paired"][1]], [r[2] for r in C["ba_paired"][1]], level=.9, conf=.9)
    for key in ("lower", "upper", "up_lo", "up_hi", "lo_lo", "lo_hi"):
        add("ba_paired", f"ba90.{key}", o[key], "SF" if key[:3] in ("up_", "lo_") else "CF")
    # regression LoA on ba_proportional
    rows = C["ba_proportional"][1]; A = np.array([r[1] for r in rows]); B = np.array([r[2] for r in rows]); d = B - A; m = (A + B) / 2
    Xm = np.column_stack([np.ones(len(d)), m]); b1, *_ = np.linalg.lstsq(Xm, d, rcond=None); res = np.abs(d - Xm @ b1)
    c1, *_ = np.linalg.lstsq(Xm, res, rcond=None)
    add("ba_proportional", "regloa.b0", b1[0]); add("ba_proportional", "regloa.b1", b1[1]); add("ba_proportional", "regloa.c0", c1[0]); add("ba_proportional", "regloa.c1", c1[1])
    # A08
    rows = C["ba_replicates"][1]
    for method in ("true_constant", "true_varies", "lmm"):
        o = ba_rep(rows, method)
        for key, v in o.items():
            add("ba_replicates", f"barep.{method}.{key}", v, "PAR" if method == "lmm" else "CF")
    # A09
    rows = C["ccc_pairs"][1]; o = ccc([r[1] for r in rows], [r[2] for r in rows])
    for key, v in o.items():
        add("ccc_pairs", f"ccc.{key}", v)
    with open(HERE / "expected_numpy.csv", "w", newline="\n", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["case", "metric", "value", "tier"]); w.writerows(out)
    print(len(out), "expected values")


if __name__ == "__main__":
    main()
