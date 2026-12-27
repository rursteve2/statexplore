"""Effect sizes, pooling, moderators and Egger regression in 60-digit decimal arithmetic, from the textbook formulas."""
import numpy as np
from hp import D, ZERO, ONE, HALF, PI, hedges_j, norm_two_sided, chi2_sf, t_two_sided, f_sf, z_crit, t_crit


# ---- effects ---------------------------------------------------------------------------------------------------
def binary(measure, a, nt, c, nc):
    """(estimate, variance), or (None, reason). a, c events; nt, nc totals."""
    a, nt, c, nc = map(D, (a, nt, c, nc))
    b, d = nt - a, nc - c
    if measure == "RD":
        p, q = a / nt, c / nc
        return p - q, p * (1 - p) / nt + q * (1 - q) / nc
    if a == 0 and c == 0:
        return None, "no events in either arm"
    if b == 0 and d == 0 and measure == "OR":
        return None, "events only in both arms"
    if measure == "RR":
        if a == 0 or c == 0:
            return None, "zero cell"
        return (a * nc / (c * nt)).ln(), 1 / a - 1 / nt + 1 / c - 1 / nc
    if 0 in (a, b, c, d):
        return None, "zero cell"
    return (a * d / (b * c)).ln(), 1 / a + 1 / b + 1 / c + 1 / d


def continuous(measure, mt, st, nt, mc, sc, nc):
    mt, st, mc, sc = map(D, (mt, st, mc, sc))
    nt, nc = int(nt), int(nc)
    if measure == "MD":
        return mt - mc, st * st / nt + sc * sc / nc
    f = nt + nc - 2
    sp = (((nt - 1) * st * st + (nc - 1) * sc * sc) / f).sqrt()
    g = hedges_j(f) * (mt - mc) / sp
    return g, ONE / nt + ONE / nc + g * g / (2 * (nt + nc))


# ---- linear algebra for p <= 3 ---------------------------------------------------------------------------------
def inverse(A):
    p = len(A)
    M = [list(r) + [ONE if i == j else ZERO for j in range(p)] for i, r in enumerate(A)]
    det = ONE
    for i in range(p):
        k = max(range(i, p), key=lambda r: abs(M[r][i]))
        if M[k][i] == 0:
            raise ZeroDivisionError("singular design")
        if k != i:
            M[i], M[k], det = M[k], M[i], -det
        det *= M[i][i]
        M[i] = [x / M[i][i] for x in M[i]]
        for r in range(p):
            if r != i and M[r][i]:
                M[r] = [x - M[r][i] * y for x, y in zip(M[r], M[i])]
    return [r[p:] for r in M], det


def wls(y, v, X, tau2):
    p = len(X[0])
    w = [1 / (vi + tau2) for vi in v]
    A = [[sum(wi * x[i] * x[j] for wi, x in zip(w, X)) for j in range(p)] for i in range(p)]
    V, det = inverse(A)
    u = [sum(wi * x[i] * yi for wi, x, yi in zip(w, X, y)) for i in range(p)]
    b = [sum(V[i][j] * u[j] for j in range(p)) for i in range(p)]
    e = [yi - sum(bi * xi for bi, xi in zip(b, x)) for yi, x in zip(y, X)]
    return w, V, det, b, e


def score(y, v, X, tau2):
    """2 x derivative of the restricted log-likelihood with respect to tau2: y'PPy - tr(P)."""
    w, V, _, _, e = wls(y, v, X, tau2)
    p = range(len(X[0]))
    tr = sum(wi - wi * wi * sum(x[i] * V[i][j] * x[j] for i in p for j in p) for wi, x in zip(w, X))
    return sum((wi * ei) ** 2 for wi, ei in zip(w, e)) - tr


def loglik(y, v, X, tau2):
    """Restricted log-likelihood, full constant: -1/2 [(k-p) ln 2pi - ln|X'X| + sum ln(v+tau2) + ln|X'WX| + RSS]."""
    w, _, det, _, e = wls(y, v, X, tau2)
    k, p = len(y), len(X[0])
    xx = inverse([[sum(x[i] * x[j] for x in X) for j in range(p)] for i in range(p)])[1]
    return -HALF * ((k - p) * (2 * PI).ln() - xx.ln() - sum(wi.ln() for wi in w) + det.ln() + sum(wi * ei * ei for wi, ei in zip(w, e)))


def peaks(y, v, X, grid=4000):
    """All local maxima of the restricted likelihood on tau2 >= 0, as (tau2, log-likelihood), smallest tau2 first."""
    fy, fv, fX = np.array(y, float), np.array(v, float), np.array(X, float)
    top = 100 * max(fv.max(), np.var(fy), 1e-300)
    g = np.r_[0.0, np.geomspace(min(fv.min(), top) * 1e-9, top, grid)]
    if fX.shape[1] == 1:
        w = 1 / (fv + g[:, None])
        W = w.sum(1)
        s = ((w * (fy - (w @ fy / W)[:, None])) ** 2).sum(1) - (W - (w * w).sum(1) / W)
    else:
        s = []
        for t in g:
            w = 1 / (fv + t)
            V = np.linalg.inv(fX.T @ (fX * w[:, None]))
            e = fy - fX @ (V @ (fX.T @ (w * fy)))
            s.append(((w * e) ** 2).sum() - (w - w * w * np.einsum("ij,jk,ik->i", fX, V, fX)).sum())
        s = np.array(s)
    out = []
    s0 = score(y, v, X, ZERO)
    if s0 <= D(10) ** -40 * sum(1 / x for x in v):          # zero, or falling from zero
        out.append(ZERO)
        s[0] = -abs(s[0]) - 1e-300
    else:
        s[0] = abs(s[0]) + 1e-300
    for i in np.nonzero((s[:-1] > 0) & (s[1:] <= 0))[0]:
        lo, hi = D(float(g[i])), D(float(g[i + 1]))
        if not (score(y, v, X, lo) > 0 >= score(y, v, X, hi)):
            continue                                        # a sign change that is only rounding of the float scan
        while hi - lo > D(10) ** -42 * hi:
            m = (lo + hi) / 2
            lo, hi = (m, hi) if score(y, v, X, m) > 0 else (lo, m)
        out.append((lo + hi) / 2)
    return [(t, loglik(y, v, X, t)) for t in out]


# ---- pooling ---------------------------------------------------------------------------------------------------
def tail(stat, df=None):
    p = norm_two_sided(stat) if df is None else t_two_sided(stat, df)
    return {"p": p, "ln_p": p.ln()}


def limits(b, se, df, level, ratio, name="ci"):
    c = z_crit(level) if df is None else t_crit(df, level)
    r = {f"{name}_lower": b - c * se, f"{name}_upper": b + c * se}
    if ratio:
        r.update({f"ratio_{k}": x.exp() for k, x in list(r.items())})
    return r


def pool(y, v, method, level="95", ratio=False):
    k = len(y)
    df = k - 1
    X = [[ONE]] * k
    w, _, _, b, e = wls(y, v, X, ZERO)
    Q = sum(wi * ei * ei for wi, ei in zip(w, e))
    if Q < D(10) ** -50:
        Q = ZERO
    pq = chi2_sf(Q, df)
    out = {"k": k, "method": method, "level": level, "Q": Q, "df": df, "p_Q": pq, "ln_p_Q": pq.ln(),
           "I2_Q": 100 * max(ZERO, 1 - df / Q) if Q > 0 else ZERO, "H": max(ONE, Q / df).sqrt()}
    if method == "CE":
        tau2 = ZERO
    elif method == "DL":
        S = sum(w)
        tau2 = max(ZERO, (Q - df) / (S - sum(x * x for x in w) / S))
    else:
        pk = peaks(y, v, X)
        tau2 = max(pk, key=lambda x: x[1])[0]
        out["likelihood_peaks"] = [{"tau2": t, "restricted_loglik": l} for t, l in pk]
    w, V, _, b, e = wls(y, v, X, tau2)
    m, se = b[0], V[0][0].sqrt()
    q = sum(wi * ei * ei for wi, ei in zip(w, e)) / df
    if q < D(10) ** -50:
        q = ZERO
    out.update({"tau2": tau2, "tau": tau2.sqrt(), "estimate": m, "se_classic": se, "weights": [x / sum(w) for x in w]})
    if ratio:
        out["ratio_estimate"] = m.exp()
    if method != "CE":
        out.update({"kh_factor": q, "kh_floor_applied": q < 1})
    for name, s, d in ([("normal", se, None)] if method == "CE" else [("modified_kh", se * max(ONE, q).sqrt(), df), ("plain_kh", se * q.sqrt(), df), ("normal", se, None)]):
        if s == 0:
            out[name] = {"state": "withheld", "why": "all weighted residuals are zero, interval would have width zero"}
            continue
        r = {"se": s, "df": d, "statistic": m / s, **tail(m / s, d), **limits(m, s, d, level, ratio)}
        if method == "CE":
            r["prediction"] = "none: common effect"
        elif k < 5:
            r["prediction"] = "none: fewer than 5 studies"
        else:
            r.update({"prediction_df": k - 2, **limits(m, (tau2 + s * s).sqrt(), k - 2, level, ratio, "prediction")})
        out[name] = r
    return out


def regression(y, v, X, names, level="95"):
    """REML mixed-effects model, modified Knapp-Hartung, joint F test of all terms after the intercept."""
    k, p = len(y), len(X[0])
    df = k - p
    w0 = wls(y, v, X, ZERO)
    QE = sum(wi * ei * ei for wi, ei in zip(w0[0], w0[4]))
    pk = peaks(y, v, X)
    tau2 = max(pk, key=lambda x: x[1])[0]
    w, V, _, b, e = wls(y, v, X, tau2)
    q = sum(wi * ei * ei for wi, ei in zip(w, e)) / df
    f = max(ONE, q)
    V = [[x * f for x in r] for r in V]
    pe = chi2_sf(QE, df)
    out = {"k": k, "tau2": tau2, "QE": QE, "QE_df": df, "p_QE": pe, "ln_p_QE": pe.ln(), "kh_factor": q, "kh_floor_applied": q < 1, "coefficients": {}}
    for i, n in enumerate(names):
        s = V[i][i].sqrt()
        out["coefficients"][n] = {"estimate": b[i], "se": s, "df": df, "statistic": b[i] / s, **tail(b[i] / s, df), **limits(b[i], s, df, level, False)}
    C = inverse([r[1:] for r in V[1:]])[0]
    u = b[1:]
    F = sum(u[i] * C[i][j] * u[j] for i in range(p - 1) for j in range(p - 1)) / (p - 1)
    pf = f_sf(F, p - 1, df)
    out["omnibus"] = {"F": F, "df1": p - 1, "df2": df, "p": pf, "ln_p": pf.ln()}
    return out


def egger(y, v, level="95"):
    """Ordinary regression of y/se on 1/se; intercept tested with t(k-2)."""
    s = [x.sqrt() for x in v]
    z, X = [a / b for a, b in zip(y, s)], [[ONE, 1 / b] for b in s]
    k = len(y)
    _, V, _, b, e = wls(z, [ONE] * k, X, ZERO)
    r = sum(x * x for x in e) / (k - 2)
    se = [(V[i][i] * r).sqrt() for i in (0, 1)]
    t = b[0] / se[0]
    return {"k": k, "df": k - 2, "intercept": b[0], "slope": b[1], "intercept_se": se[0], "slope_se": se[1], "statistic": t, **tail(t, k - 2), **limits(b[0], se[0], k - 2, level, False)}
