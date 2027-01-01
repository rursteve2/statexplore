"""Independent reference values for the count models. numpy/scipy only; see README.md.

python make_reference.py               use the stored CSVs, write expected.json
python make_reference.py --regenerate  also rebuild the synthetic CSVs from the seed
Environment variable RSCRIPT (path of Rscript) switches the pscl comparison on; without it the block
second_opinion_pscl of the existing expected.json is kept.
"""
import csv, json, os, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from scipy import optimize, special, stats

HERE = Path(__file__).resolve().parent
Z = float(stats.norm.ppf(0.975))
SEED = 19102
CHECKS = {}


def check(name, error, tol):
    error = float(error)
    CHECKS[name] = {"error": error, "tolerance": tol, "pass": bool(error <= tol)}


# ---------------------------------------------------------------- data
def write_csv(name, header, rows):
    with open(HERE / name, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def read_csv(name):
    with open(HERE / name, newline="") as fh:
        rows = list(csv.DictReader(fh))
    out = {}
    for k in rows[0]:
        v = [r[k] for r in rows]
        try:
            out[k] = np.array([float(a) for a in v])
        except ValueError:
            out[k] = np.array(v)
    return out


EDGE = {  # list of (group, hours, count)
    "edge_zero_group.csv": [(0, h, c) for h, c in zip(
        [60, 80, 100, 120, 140, 90, 110, 70, 130, 100, 150, 50, 95, 105, 85, 115, 75, 125, 100, 100],
        [0, 3, 0, 5, 9, 0, 4, 0, 6, 14, 5, 0, 3, 0, 0, 8, 2, 7, 0, 4])] + [(1, h, 0) for h in
        [60, 80, 100, 120, 140, 90, 110, 70, 130, 100, 150, 50, 95, 105, 85]],
    "edge_no_zero_group.csv": [(0, h, c) for h, c in zip(
        [60, 80, 100, 120, 140, 90, 110, 70, 130, 100, 150, 50, 95, 105, 85, 115, 75, 125, 100, 100],
        [0, 3, 0, 5, 9, 0, 4, 0, 6, 14, 5, 0, 3, 0, 0, 8, 2, 7, 0, 4])] + [(1, h, c) for h, c in zip(
        [60, 80, 100, 120, 140, 90, 110, 70, 130, 100, 150, 50, 95, 105, 85],
        [1, 2, 1, 3, 9, 2, 1, 1, 4, 5, 6, 1, 3, 2, 1])],
    "edge_all_positive.csv": [(0, h, c) for h, c in zip(
        [60, 80, 100, 120, 140, 90, 110, 70, 130, 100, 150, 50],
        [1, 1, 2, 2, 7, 1, 3, 1, 3, 10, 2, 1])] + [(1, h, c) for h, c in zip(
        [60, 80, 100, 120, 140, 90, 110, 70, 130, 100, 150, 50],
        [1, 2, 1, 3, 9, 2, 1, 1, 4, 2, 6, 1])],
    "edge_all_zero.csv": [(g, h, 0) for g in (0, 1) for h in (60, 80, 100, 120, 140, 90)],
    "edge_p_to_zero.csv": [(0, 100, c) for c, n in
        [(0, 2), (1, 14), (2, 12), (3, 8), (4, 5), (5, 3), (6, 2), (8, 1), (11, 1), (15, 1)] for _ in range(n)],
    "edge_theta_to_infinity.csv": [(0, 100, c) for c, n in
        [(0, 20), (1, 5), (2, 12), (3, 14), (4, 8), (5, 1)] for _ in range(n)],
}


def generate():
    rng = np.random.default_rng(SEED)
    n = 400
    group = rng.integers(0, 2, n)
    x = np.round(rng.normal(0, 1, n), 2)
    unit = np.array(["A", "B", "C"])[rng.integers(0, 3, n)]
    hours = rng.integers(40, 181, n)
    mu = hours / 100 * np.exp(0.8 - 0.45 * group + 0.30 * x)
    p = special.expit(-0.8 + 0.7 * x + 0.9 * (unit == "B") - 0.4 * (unit == "C"))
    y = np.where(rng.random(n) < p, 0, rng.poisson(rng.gamma(2.0, mu / 2.0)))
    rows = [(i + 1, int(y[i]), int(hours[i]), int(group[i]), f"{x[i]:.2f}", unit[i]) for i in range(n)]
    head = ["id", "count", "hours", "group", "x", "unit"]
    write_csv("counts2.csv", head, rows)
    write_csv("truncated.csv", head, [r for r in rows if r[1] > 0])
    for name, lst in EDGE.items():
        write_csv(name, ["id", "group", "hours", "count"], [(i + 1, *r) for i, r in enumerate(lst)])


def design(d, terms):
    n = len(d["count"])
    cols, names = [np.ones(n)], ["(Intercept)"]
    for t in terms:
        if t == "unit":
            for lev in ("B", "C"):
                cols.append((d["unit"] == lev).astype(float)); names.append(f"unit[{lev}]")
        else:
            cols.append(d[t]); names.append(t)
    return np.column_stack(cols), names


# ---------------------------------------------------------------- likelihood, gradient, Hessian
# Per row: eta = log mu (offset included), zeta = logit of the zero part, tau = log theta.
def base(y, eta, tau):
    """log f(y), first and second derivatives in (eta, tau). tau None = Poisson. Product form of the
    gamma ratio, so it stays accurate for very large theta. Accepts complex eta and tau."""
    m = np.exp(eta)
    o = np.zeros_like(m)
    if tau is None:
        return y * eta - m - special.gammaln(y + 1), y - m, o, -m, o, o
    k = np.exp(tau)
    s0, s1, s2 = o.copy(), o.copy(), o.copy()
    for j in range(1, int(y.max()) if len(y) else 0):
        on = y > j
        s0 = s0 + on * np.log1p(j / k)
        s1 = s1 - on * j / (k + j)
        s2 = s2 + on * j * k / (k + j) ** 2
    lg = np.log1p(m / k)
    l = s0 + y * eta - special.gammaln(y + 1) - (y + k) * lg
    le = k * (y - m) / (k + m)
    lt = s1 - k * lg + (y + k) * m / (k + m)
    lee = -(y + k) * k * m / (k + m) ** 2
    let = k * m * (y - m) / (k + m) ** 2
    ltt = s2 - k * lg + 2 * k * m / (k + m) - (y + k) * k * m / (k + m) ** 2
    return l, le, lt, lee, let, ltt


def rows_ll(kind, y, eta, zeta, tau):
    """Row log likelihood, gradient (eta, zeta, tau), Hessian (ee, ez, et, zz, zt, tt)."""
    l, le, lt, lee, let, ltt = base(y, eta, tau)
    o = np.zeros_like(l)
    if kind == "plain":
        return l, (le, o, lt), (lee, o, let, o, o, ltt)
    g, ge, gt, gee, get, gtt = base(np.zeros_like(y), eta, tau)
    if kind in ("hurdle", "trunc"):
        f1 = -np.expm1(g)                       # 1 - f(0)
        r = np.exp(g) / f1
        c = r * (1 + r)
        T = (l - np.log(f1), (le + r * ge, o, lt + r * gt),
             (lee + r * gee + c * ge * ge, o, let + r * get + c * ge * gt, o, o, ltt + r * gtt + c * gt * gt))
        if kind == "trunc":
            return T
        pos = y > 0
        q = 1 / (1 + np.exp(-zeta))
        ll = np.where(pos, np.log(q) + T[0], -np.log1p(np.exp(zeta)))
        G = (np.where(pos, T[1][0], 0), np.where(pos, 1 - q, -q), np.where(pos, T[1][2], 0))
        H = (np.where(pos, T[2][0], 0), o, np.where(pos, T[2][2], 0), -q * (1 - q), o, np.where(pos, T[2][5], 0))
        return ll, G, H
    zero = y == 0                               # kind == "zi"
    p = 1 / (1 + np.exp(-zeta))
    w = 1 / (1 + np.exp(g - zeta))              # P(extra zero | y = 0)
    v = w * (1 - w)
    ll = np.where(zero, np.log(np.exp(zeta) + np.exp(g)), l) - np.log1p(np.exp(zeta))
    G = (np.where(zero, (1 - w) * ge, le), np.where(zero, w, 0) - p, np.where(zero, (1 - w) * gt, lt))
    H = (np.where(zero, (1 - w) * gee + v * ge * ge, lee), np.where(zero, -v * ge, 0),
         np.where(zero, (1 - w) * get + v * ge * gt, let), np.where(zero, v, 0) - p * (1 - p),
         np.where(zero, -v * gt, 0), np.where(zero, (1 - w) * gtt + v * gt * gt, ltt))
    return ll, G, H


class Model:
    def __init__(self, kind, nb, y, off, X, W=None):
        self.kind, self.nb, self.y, self.off, self.X, self.W = kind, nb, y, off, X, W
        self.kx = X.shape[1]
        self.kw = 0 if W is None else W.shape[1]
        self.k = self.kx + self.kw + nb

    def parts(self, b):
        eta = self.X @ b[:self.kx] + self.off
        zeta = self.W @ b[self.kx:self.kx + self.kw] if self.kw else np.zeros_like(eta)
        return eta, zeta, (b[-1] if self.nb else None)

    def ll(self, b):
        return rows_ll(self.kind, self.y, *self.parts(b))[0].sum()

    def J(self):
        n = len(self.y)
        A = np.zeros((3, n, self.k))
        A[0][:, :self.kx] = self.X
        if self.kw: A[1][:, self.kx:self.kx + self.kw] = self.W
        if self.nb: A[2][:, -1] = 1
        return A

    def grad(self, b):
        G = rows_ll(self.kind, self.y, *self.parts(b))[1]
        A = self.J()
        return sum(A[i].T @ G[i] for i in range(3))

    def hess(self, b):
        ee, ez, et, zz, zt, tt = rows_ll(self.kind, self.y, *self.parts(b))[2]
        A = self.J()
        M = [[ee, ez, et], [ez, zz, zt], [et, zt, tt]]
        return sum(A[i].T @ (M[i][j][:, None] * A[j]) for i in range(3) for j in range(3))

    def start(self):
        b = np.zeros(self.k)
        b[0] = np.log(max(self.y.sum(), .5) / np.exp(self.off).sum())
        return b

    def fit(self, b=None, fixed=None):
        """Damped Newton. fixed = {index: value} holds parameters (used for limits only)."""
        b = self.start() if b is None else np.array(b, float)
        fixed = fixed or {}
        for i, v in fixed.items(): b[i] = v
        free = [i for i in range(self.k) if i not in fixed]
        l = self.ll(b)
        for _ in range(300):
            g = self.grad(b)[free]
            H = -self.hess(b)[np.ix_(free, free)]
            e, U = np.linalg.eigh(H)
            step = U @ ((U.T @ g) / np.maximum(np.abs(e), 1e-8))
            step *= min(1, 2 / max(np.abs(step).max(), 1e-300))
            t = 1.0
            while t > 1e-12:
                c = b.copy(); c[free] += t * step
                lc = self.ll(c)
                if np.isfinite(lc) and lc >= l - 1e-12 * abs(l): break
                t /= 2
            else:
                break
            b, l = c, lc
            if np.abs(t * step).max() < 1e-13: break
        return b


@np.errstate(divide="ignore")
def second_ll(m, b):
    """Separately coded log likelihood with scipy.stats probability functions."""
    eta = m.X @ b[:m.kx] + m.off
    mu = np.exp(eta)
    f = stats.nbinom(np.exp(b[-1]), np.exp(b[-1]) / (np.exp(b[-1]) + mu)) if m.nb else stats.poisson(mu)
    lf, f0 = f.logpmf(m.y), f.pmf(0)
    if m.kw: pr = special.expit(m.W @ b[m.kx:m.kx + m.kw])
    if m.kind == "plain": tot = lf.sum()
    elif m.kind == "trunc": tot = (lf - np.log(1 - f0)).sum()
    elif m.kind == "zi":
        tot = np.log(np.where(m.y == 0, pr, 0) + (1 - pr) * np.exp(lf)).sum()
    else:
        tot = np.log(np.where(m.y == 0, 1 - pr, pr * np.exp(lf) / (1 - f0))).sum()
    return float(tot)


def cstep(f, b, h=1e-30):
    return np.array([np.imag(f(b + 1j * h * np.eye(len(b))[i])) / h for i in range(len(b))])


# ---------------------------------------------------------------- derived quantities
def summaries(kind, eta, zeta, tau):
    """P(0), marginal mean, variance, and a function k -> P(Y=k)."""
    mu = np.exp(eta)
    a = 0.0 if tau is None else np.exp(-tau)
    f = stats.poisson(mu) if tau is None else stats.nbinom(1 / a, 1 / (1 + a * mu))
    f0 = np.exp(-mu) if tau is None else np.exp(-np.log1p(a * mu) / a)
    f1 = -np.expm1(-mu) if tau is None else -np.expm1(-np.log1p(a * mu) / a)
    if kind == "zi":
        p = special.expit(zeta); c, p0 = 1 - p, p + (1 - p) * f0
    elif kind == "hurdle":
        q = special.expit(zeta); c, p0 = q / f1, 1 - q
    elif kind == "trunc":
        c, p0 = 1 / f1, np.zeros_like(mu)
    else:
        c, p0 = np.ones_like(mu), f0
    mean = c * mu
    var = c * (mu + mu**2 * (1 + a)) - mean**2
    return p0, mean, var, lambda k: p0 if k == 0 else c * f.pmf(k)


def profile_gradients(m, xr, wr, off, b):
    """Gradient of log marginal mean and of P(0), and the values, for one covariate row."""
    eta = np.array([xr @ b[:m.kx] + off]); tau = b[-1] if m.nb else None
    zeta = np.array([wr @ b[m.kx:m.kx + m.kw]]) if m.kw else np.zeros(1)
    p0, mean, _, _ = summaries(m.kind, eta, zeta, tau)
    g, ge, gt, *_ = base(np.zeros(1), eta, tau)
    f0 = np.exp(g); r = f0 / -np.expm1(g); s = special.expit(zeta)
    if m.kind == "zi":
        de, dz, dt = 1, -s, 0
        pe, pz, pt = (1 - s) * f0 * ge, s * (1 - s) * (1 - f0), (1 - s) * f0 * gt
    elif m.kind == "plain":
        de, dz, dt, pe, pz, pt = 1, 0, 0, f0 * ge, 0, f0 * gt
    else:
        de, dz, dt = 1 + r * ge, (1 - s if m.kind == "hurdle" else 0), r * gt
        pe, pz, pt = 0, (-s * (1 - s) if m.kind == "hurdle" else 0), 0
    def pack(a, z_, t_):
        v = np.zeros(m.k); v[:m.kx] = a * xr
        if m.kw: v[m.kx:m.kx + m.kw] = z_ * wr
        if m.nb: v[-1] = np.ravel(t_)[0]
        return v
    return float(p0[0]), float(mean[0]), pack(de, dz, dt), pack(pe, pz, pt), float(np.exp(eta[0]))


ZERO_NAME = {"zi": "extra_zero", "hurdle": "positive"}


def report(tag, m, xn, wn, profiles, rng):
    b = m.fit()
    g = m.grad(b); I = -m.hess(b); V = np.linalg.inv(I); se = np.sqrt(np.diag(V))
    l = float(m.ll(b))
    check(f"{tag}: gradient at the maximum", np.abs(g).max(), 1e-8)
    check(f"{tag}: information positive definite (-smallest eigenvalue)", -np.linalg.eigvalsh(I).min(), 0)
    pts = [b] + [b + rng.normal(0, .3, m.k) for _ in range(3)]
    check(f"{tag}: log likelihood vs separate scipy.stats code", max(abs(m.ll(p) - second_ll(m, p)) for p in pts), 1e-8)
    check(f"{tag}: gradient vs complex step (relative)",
          max(np.abs(m.grad(p) - cstep(m.ll, p)).max() / (1 + np.abs(m.grad(p)).max()) for p in pts), 1e-11)
    check(f"{tag}: Hessian vs complex step of the gradient (relative)",
          max(np.abs(m.hess(p) - cstep(m.grad, p)).max() / np.abs(m.hess(p)).max() for p in pts), 1e-11)
    h, E, N = 2e-3, np.eye(m.k), np.zeros((m.k, m.k))
    for i in range(m.k):
        for j in range(m.k):
            F = lambda s: (second_ll(m, b + s*h*(E[i]+E[j])) - second_ll(m, b + s*h*(E[i]-E[j]))
                           - second_ll(m, b - s*h*(E[i]-E[j])) + second_ll(m, b - s*h*(E[i]+E[j]))) / (4*(s*h)**2)
            N[i, j] = (4 * F(1) - F(2)) / 3
    check(f"{tag}: information vs differences of the separate likelihood (relative)", np.abs(I + N).max() / np.abs(I).max(), 1e-5)
    # second optimiser (BFGS, separate likelihood value) from other starts
    best, near = -np.inf, None
    for s in range(4):
        st = np.append(rng.normal(0, .6, m.k - m.nb), [1.0 - s * .5] * m.nb)
        r = optimize.minimize(lambda p: -second_ll(m, p), st, jac=lambda p: -m.grad(p), method="BFGS",
                              options={"gtol": 1e-7, "maxiter": 500})
        if -r.fun > best: best, near = -r.fun, r.x
    check(f"{tag}: BFGS from 4 random starts finds nothing higher", best - l, 1e-8)
    check(f"{tag}: BFGS estimates agree", np.abs(near - b).max(), 1e-5)

    eta, zeta, tau = m.parts(b)
    p0, mean, var, pmf = summaries(m.kind, eta, zeta, tau)
    dist = [float(np.mean(pmf(k))) for k in range(11)]
    obs = [float(np.mean(m.y == k)) for k in range(11)]
    big = np.arange(0, 4000)
    i = int(np.argmax(mean))
    P = summaries(m.kind, eta[[i]], zeta[[i]], tau)[3]
    pk = np.array([P(k)[0] for k in big])
    check(f"{tag}: mean, variance, total by summing P(Y=k) (largest row)", max(abs(pk.sum() - 1),
          abs(pk @ big - mean[i]) / mean[i], abs(pk @ big**2 - mean[i]**2 - var[i]) / var[i]), 1e-9)
    comps = ["count"] * m.kx + ([ZERO_NAME[m.kind]] * m.kw if m.kw else []) + ["dispersion"] * m.nb
    names = xn + (wn or []) + ["log(theta)"] * m.nb
    coefs = [dict(component=c, term=t, estimate=float(b[j]), se=float(se[j]), z=float(b[j] / se[j]),
                  p=float(special.erfc(abs(b[j] / se[j]) / np.sqrt(2))),
                  lower=float(b[j] - Z * se[j]), upper=float(b[j] + Z * se[j])) for j, (c, t) in enumerate(zip(comps, names))]
    prof, grads, err = {}, [], 0
    for name, (xr, wr, desc) in profiles.items():
        a = profile_gradients(m, xr, wr, 0.0, b)
        for idx, tr in ((2, lambda q: np.log(q[1])), (3, lambda q: q[0])):
            num = np.array([(tr(profile_gradients(m, xr, wr, 0., b + 1e-5 * e)) - tr(profile_gradients(m, xr, wr, 0., b - 1e-5 * e))) / 2e-5 for e in np.eye(m.k)])
            err = max(err, np.abs(num - a[idx]).max())
        s = float(np.sqrt(a[2] @ V @ a[2])); grads.append(a[2])
        s0 = float(np.sqrt(a[3] @ V @ a[3]))
        prof[name] = dict(profile=desc, hours=100, count_component_mu=a[4], marginal_mean=a[1], log_marginal_mean=float(np.log(a[1])),
                          se_log_marginal_mean=s, mean_lower=float(a[1] * np.exp(-Z * s)), mean_upper=float(a[1] * np.exp(Z * s)),
                          p0=a[0], se_p0=None if m.kind == "trunc" else s0)
    check(f"{tag}: delta-method gradients vs differences", err, 1e-8)
    n1, n2 = list(prof)
    d = grads[1] - grads[0]
    lr = prof[n2]["log_marginal_mean"] - prof[n1]["log_marginal_mean"]
    return b, dict(kind=m.kind, family="nb2" if m.nb else "poisson", n=len(m.y), n_parameters=m.k, loglik=l, aic=2 * m.k - 2 * l,
        coefficients=coefs, theta=float(np.exp(tau)) if m.nb else None,
        theta_lower=float(np.exp(b[-1] - Z * se[-1])) if m.nb else None, theta_upper=float(np.exp(b[-1] + Z * se[-1])) if m.nb else None,
        covariance=V.tolist(), mean_p0=float(p0.mean()), mean_marginal_mean=float(mean.mean()), observed_mean=float(m.y.mean()),
        distribution=dict(k=list(range(11)) + [">10"], fitted=dist + [1 - sum(dist)], observed=obs + [float(np.mean(m.y > 10))]),
        profiles=prof, profile_mean_ratio=dict(numerator=n2, denominator=n1, ratio=float(np.exp(lr)), log_ratio=lr, se_log_ratio=float(np.sqrt(d @ V @ d))),
        pearson_rss=float(((m.y - mean)**2 / var).sum()), residual_df=len(m.y) - m.k,
        per_row=dict(p0=p0.tolist(), marginal_mean=mean.tolist(), pearson_residual=((m.y - mean) / np.sqrt(var)).tolist()))


SPEC = [("poisson", "plain", 0), ("nb2", "plain", 1), ("zip", "zi", 0), ("zinb", "zi", 1), ("hurdle_poisson", "hurdle", 0), ("hurdle_nb2", "hurdle", 1)]
TRUNC = [("zt_poisson", "trunc", 0), ("zt_nb2", "trunc", 1)]


def build(d, kind, nb, tc, tz=None, unit=100.0):
    X, xn = design(d, tc)
    W, wn = design(d, tz) if kind in ("zi", "hurdle") else (None, None)
    return Model(kind, nb, d["count"], np.log(d["hours"] / unit), X, W), xn, wn


def prow(values, terms):
    r = [1.0]
    for t in terms:
        r += [float(values["unit"] == "B"), float(values["unit"] == "C")] if t == "unit" else [float(values[t])]
    return np.array(r)


def fit_all(tag, d, spec, terms, profs, rng, store):
    out = {}
    for name, kind, nb in spec:
        tc, tz = terms[kind]
        m, xn, wn = build(d, kind, nb, tc, tz)
        P = {k: (prow(v, tc), prow(v, tz) if tz is not None else None, v) for k, v in profs.items()}
        b, out[name] = report(f"{tag}.{name}", m, xn, wn, P, rng)
        out[name] = {"count_formula": " + ".join(tc) + " + offset(log(hours/100))", "zero_formula": " + ".join(tz) if tz else None, **out[name]}
        store[tag, name] = (m, b)
    return out


# ---------------------------------------------------------------- edges
def limits(tag, m, fixed, free_names, rng):
    """Supremum of the likelihood with the divergent parameters held far out; checks it is a supremum."""
    b = m.fit(fixed=fixed)
    l = float(m.ll(b))
    best = -np.inf
    for s in range(5):
        st = np.append(rng.normal(0, .7, m.k - m.nb), [1. - .5 * s] * m.nb)
        with np.errstate(all="ignore"):
            r = optimize.minimize(lambda p: -np.nan_to_num(m.ll(p), nan=-1e10, neginf=-1e10), st, method="Nelder-Mead", options={"maxiter": 3000, "maxfev": 3000})
        best = max(best, -r.fun)
    check(f"edge {tag}: unrestricted search stays below the limit", best - l, 1e-8)
    return l, {n: float(b[i]) for i, n in free_names.items()}


def edges(rng):
    E = {}
    def sets(name, terms=("group",)):
        d = read_csv(name); return d, {s[0]: build(d, s[1], s[2], list(terms), list(terms))[0] for s in SPEC}
    INF = 45.0
    # -- group of only zeros
    d, M = sets("edge_zero_group.csv")
    d0 = {k: v[d["group"] == 0] for k, v in d.items()}
    R = {"verdict": "Group 1 has no positive count. No model has a finite group effect; withhold estimate, SE, interval and test.", "models": {}}
    text = {"plain": "group coefficient goes to -infinity; intercept (and theta) are those of group 0 alone",
            "zi": "the data fix only P(0)=1 in group 1; this is reached by extra-zero probability -> 1 OR mu -> 0, so the two group coefficients are not identified separately",
            "hurdle": "logit part separated: group coefficient goes to -infinity. Count part: no positive rows in group 1, its group coefficient is not estimable"}
    for s, kind, nb in SPEC:
        m0 = build(d0, kind, nb, [], [])[0]; b0 = m0.fit()
        m = M[s]
        # params: count int, group, [zero int, group], [tau]
        check(f"edge zero_group.{s}: group 0 estimates interior (largest absolute value)", np.abs(b0).max(), 5)
        full = np.zeros(m.k); full[0] = b0[0]
        if kind == "plain": full[1] = -INF
        else:
            full[2] = b0[1]; full[3] = INF if kind == "zi" else -INF
        if nb: full[-1] = b0[-1]
        check(f"edge zero_group.{s}: limit equals the fit to group 0 alone", abs(m.ll(full) - m0.ll(b0)), 1e-9)
        check(f"edge zero_group.{s}: group 0 information positive definite", -np.linalg.eigvalsh(-m0.hess(b0)).min(), 0)
        if kind == "zi":
            alt = full.copy(); alt[3] = 0; alt[1] = -INF
            check(f"edge zero_group.{s}: mu -> 0 reaches the same limit", abs(m.ll(alt) - m0.ll(b0)), 1e-9)
        R["models"][s] = dict(finite_group_effect=False, limiting_loglik=float(m0.ll(b0)), what=text[kind],
            group0_only={**{"count (Intercept)": float(b0[0])}, **({ZERO_NAME[kind] + " (Intercept)": float(b0[1])} if kind != "plain" else {}), **({"log(theta)": float(b0[-1])} if nb else {})})
    E["edge_zero_group.csv"] = R
    # -- group without zeros
    d, M = sets("edge_no_zero_group.csv")
    R = {"verdict": "Group 1 has no zero. The count part is estimable; the zero part has no finite group effect.", "models": {}}
    for s, kind, nb in SPEC:
        m = M[s]
        if kind == "plain":
            b = m.fit(); V = np.linalg.inv(-m.hess(b))
            R["models"][s] = dict(status="regular", loglik=float(m.ll(b)), estimates=b.tolist(), se=np.sqrt(np.diag(V)).tolist(), names=["(Intercept)", "group"] + ["log(theta)"] * nb)
            continue
        fx = {3: -INF if kind == "zi" else INF}
        nm = {0: "count (Intercept)", 1: "count group", 2: ZERO_NAME[kind] + " (Intercept)"}
        if nb: nm[m.k - 1] = "log(theta)"
        l, est = limits(f"no_zero_group.{s}", m, fx, nm, rng)
        check(f"edge no_zero_group.{s}: remaining estimates interior (largest absolute value)", max(map(abs, est.values())), 5)
        e = dict(limiting_loglik=l, limiting_estimates=est)
        if kind == "zi":
            e.update(status="zero part: group coefficient goes to -infinity (extra-zero probability -> 0 in group 1, boundary); count estimates are limits with that probability at 0; no regular SE for the joint model")
        else:
            pos = {k: v[d["count"] > 0] for k, v in d.items()}
            mt = build(pos, "trunc", nb, ["group"])[0]; bt = mt.fit(); V = np.linalg.inv(-mt.hess(bt))
            check(f"edge no_zero_group.{s}: count part equals the truncated fit", max(abs(bt[0] - est["count (Intercept)"]), abs(bt[1] - est["count group"])), 1e-8)
            e.update(status="logit part: group coefficient goes to +infinity (separation), withhold; count part is regular and may be reported",
                     count_part=dict(names=["(Intercept)", "group"] + ["log(theta)"] * nb, estimates=bt.tolist(), se=np.sqrt(np.diag(V)).tolist()))
        R["models"][s] = e
    E["edge_no_zero_group.csv"] = R
    # -- all positive
    d, M = sets("edge_all_positive.csv")
    R = {"verdict": "No zeros at all. Zero-inflated: extra-zero probability -> 0, likelihood equals the ordinary model. Hurdle: P(positive) -> 1, logit part not estimable. A zero-truncated model is allowed only if the design excludes zeros.", "models": {}}
    for s, kind, nb in SPEC:
        m = M[s]
        if kind == "plain": b = m.fit(); R["models"][s] = dict(status="regular", loglik=float(m.ll(b)), estimates=b.tolist()); continue
        sub = build(d, "plain" if kind == "zi" else "trunc", nb, ["group"])[0]; bs = sub.fit()
        full = np.zeros(m.k); full[:2] = bs[:2]; full[2] = -INF if kind == "zi" else INF
        if nb: full[-1] = bs[-1]
        check(f"edge all_positive.{s}: limit equals the one-part model", abs(m.ll(full) - sub.ll(bs)), 1e-9)
        l, _ = limits(f"all_positive.{s}", m, {2: full[2], 3: 0.0}, {}, rng)
        R["models"][s] = dict(status="zero part not estimable (no zeros)", limiting_loglik=float(sub.ll(bs)),
                              equals="ordinary model" if kind == "zi" else "zero-truncated model on all rows", count_estimates=bs.tolist())
    E["edge_all_positive.csv"] = R
    # -- all zero
    d, M = sets("edge_all_zero.csv")
    sup = {}
    for s, kind, nb in SPEC:
        m = M[s]; b = np.zeros(m.k)
        if kind == "hurdle": b[2] = -INF
        else: b[0] = -INF
        sup[s] = float(m.ll(b))
        check(f"edge all_zero.{s}: limit 0 reached", abs(sup[s]), 1e-12)
    E["edge_all_zero.csv"] = {"verdict": "No positive count. Refuse every model: the likelihood rises to 0 (probability 1) as mu -> 0 or extra-zero probability -> 1; the hurdle count part has no rows; theta does not enter the limit.", "limiting_loglik": 0.0, "observed_rate_per_100_hours": 0.0}
    # -- p -> 0
    d, M = sets("edge_p_to_zero.csv", ())
    y = d["count"]; R = {"verdict": "Fewer zeros than the ordinary model expects: the extra-zero probability has its maximum at the boundary 0. Its logit goes to -infinity; no Wald test or interval. Log likelihood equals the ordinary model.", "n": len(y), "zeros": int((y == 0).sum()), "models": {}}
    for s, plain, nb in (("zip", "poisson", 0), ("zinb", "nb2", 1)):
        bp = M[plain].fit(); mp = M[plain]; lp = float(mp.ll(bp)); eta, zeta, tau = mp.parts(bp)
        f0 = summaries("plain", eta, zeta, tau)[0]
        score = float(((y == 0) / f0 - 1).sum())
        check(f"edge p_to_zero.{s}: score at p = 0 is negative", score, 0)
        grid = [0.0, .001, .01, .05, .1, .2, .4]; prof = [lp]
        for p in grid[1:]:
            fx = {1: float(special.logit(p))}; prof.append(float(M[s].ll(M[s].fit(fixed=fx))))
        check(f"edge p_to_zero.{s}: profile falls as p rises", max(np.diff(prof)), 0)
        nm = {0: "count (Intercept)"}
        if nb: nm[2] = "log(theta)"
        l, est = limits(f"p_to_zero.{s}", M[s], {1: -INF}, nm, rng)
        check(f"edge p_to_zero.{s}: limit equals {plain}", abs(l - lp), 1e-9)
        R["models"][s] = dict(limiting_loglik=lp, limiting_estimates=est, expected_zeros_ordinary=float(f0.sum()), score_dloglik_dp_at_0=score, profile_p=grid, profile_loglik=prof)
    E["edge_p_to_zero.csv"] = R
    # -- theta -> infinity
    d, M = sets("edge_theta_to_infinity.csv", ())
    y = d["count"]; R = {"verdict": "The non-zero counts vary less than a Poisson: in ZINB and the NB2 hurdle theta goes to infinity. Report the Poisson version's likelihood as the limit; theta, its SE and limits are not defined. Here the ordinary NB2 model has a finite theta." , "models": {}}
    for s, lim, kind in (("zinb", "zip", "zi"), ("hurdle_nb2", "hurdle_poisson", "hurdle")):
        m0 = M[lim]; b0 = m0.fit(); l0 = float(m0.ll(b0)); mu = float(np.exp(b0[0]))
        f0 = np.exp(-mu); p = special.expit(b0[1])
        wt = (1 - p) * f0 / (p + (1 - p) * f0) if kind == "zi" else 0.0
        per = ((y - mu)**2 - y) / 2
        if kind == "hurdle": per = per + f0 / (1 - f0) * mu**2 / 2
        score = float(np.where(y == 0, wt * mu**2 / 2, per).sum())
        prof, grid = [], [1., 3., 10., 100., 1e3, 1e4, 1e6]
        for t in grid: prof.append(float(M[s].ll(M[s].fit(fixed={2: float(np.log(t))}))))
        a = 1e-5; bb = np.append(b0, -np.log(a))
        check(f"edge theta_to_infinity.{s}: score in 1/theta at 0 vs difference", abs((M[s].ll(bb) - l0) / a - score), 5e-2)
        check(f"edge theta_to_infinity.{s}: that score is negative", score, 0)
        check(f"edge theta_to_infinity.{s}: profile rises with theta", -min(np.diff(prof + [l0])), 0)
        R["models"][s] = dict(limiting_loglik=l0, equals=lim, limiting_estimates=b0.tolist(), score_dloglik_d_inverse_theta_at_0=score, profile_theta=grid, profile_loglik=prof)
    b = M["nb2"].fit(); R["models"]["nb2"] = dict(loglik=float(M["nb2"].ll(b)), estimates=b.tolist(), poisson_loglik=float(M["poisson"].ll(M["poisson"].fit())))
    E["edge_theta_to_infinity.csv"] = R
    return E


# ---------------------------------------------------------------- pscl
RCODE = r'''
suppressPackageStartupMessages(library(pscl))
a <- commandArgs(TRUE); setwd(a[1]); out <- a[2]
K <- character(); V <- numeric()
put <- function(k, v) { K <<- c(K, k); V <<- c(V, as.numeric(v)) }
one <- function(tag, form, d, nd, trunc = FALSE) for (s in c("zip","zinb","hurdle_poisson","hurdle_nb2")) {
  if (trunc && !startsWith(s, "hurdle")) next
  nb <- s %in% c("zinb","hurdle_nb2"); dist <- if (nb) "negbin" else "poisson"
  f <- if (startsWith(s,"z")) zeroinfl(form, data=d, dist=dist, control=zeroinfl.control(reltol=1e-16, maxit=10000)) else
       hurdle(form, data=d, dist=dist, zero.dist="binomial", control=hurdle.control(reltol=1e-16, maxit=10000))
  nm <- if (trunc) c(hurdle_poisson="zt_poisson", hurdle_nb2="zt_nb2")[[s]] else s
  p <- paste0(tag, "|", nm, "|")
  V0 <- sqrt(diag(vcov(f))); cc <- coef(f, "count")
  sel <- if (trunc) seq_along(cc) else seq_along(V0)
  b <- c(cc, coef(f, "zero"))[sel]
  put(paste0(p, "estimate|", seq_along(b)), b); put(paste0(p, "se|", seq_along(b)), V0[sel])
  if (nb) { put(paste0(p, "estimate|", length(b)+1), log(if (startsWith(s,"z")) f$theta else f$theta[["count"]]))
            put(paste0(p, "se|", length(b)+1), if (startsWith(s,"z")) f$SE.logtheta else f$SE.logtheta[["count"]]) }
  if (trunc) next
  put(paste0(p, "loglik|0"), logLik(f)); put(paste0(p, "aic|0"), AIC(f))
  pr <- predict(f, type="prob", at=0:10)
  put(paste0(p, "distribution|", 0:10), colMeans(pr)[1:11])
  put(paste0(p, "mean_marginal_mean|0"), mean(predict(f, type="response")))
  put(paste0(p, "pearson_rss|0"), sum(residuals(f, "pearson")^2))
  put(paste0(p, "profile_mean|", 1:2), predict(f, newdata=nd, type="response"))
}
d <- read.csv("nurses.csv")
one("nurses", count ~ group + offset(log(hours/100)) | group, d, data.frame(group=0:1, hours=100))
d <- read.csv("counts2.csv"); d$unit <- factor(d$unit)
nd <- data.frame(group=0:1, x=c(0,1), unit=factor(c("A","B"), levels=levels(d$unit)), hours=100)
one("counts2", count ~ group + x + offset(log(hours/100)) | x + unit, d, nd)
one("truncated", count ~ group + x + unit + offset(log(hours/100)) | 1, d, nd, TRUE)
writeLines(c(paste("version", packageVersion("pscl"), sep=","), paste(K, sprintf("%.17g", V), sep=",")), out)
'''


def pscl_block(models, old):
    rs = os.environ.get("RSCRIPT")
    if not rs: return old
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "a.R").write_text(RCODE); o = Path(t) / "o.csv"
        subprocess.run([rs, str(Path(t) / "a.R"), str(HERE), str(o)], check=True)
        lines = o.read_text().splitlines()
    vals, worst = {}, {}
    for ln in lines[1:]:
        k, v = ln.rsplit(",", 1); v = float(v)
        tag, s, what, i = k.split("|"); i = int(i); r = models[tag][s]
        mine = {"estimate": lambda: r["coefficients"][i - 1]["estimate"], "se": lambda: r["coefficients"][i - 1]["se"],
                "loglik": lambda: r["loglik"], "aic": lambda: r["aic"], "distribution": lambda: r["distribution"]["fitted"][i],
                "mean_marginal_mean": lambda: r["mean_marginal_mean"], "pearson_rss": lambda: r["pearson_rss"],
                "profile_mean": lambda: list(r["profiles"].values())[i - 1]["marginal_mean"]}[what]()
        vals[k] = {"pscl": v, "ours_minus_pscl": mine - v}
        kk = f"{tag}.{s}"; worst.setdefault(kk, {}); worst[kk][what] = max(worst[kk].get(what, 0), abs(mine - v))
    return dict(package="pscl", version=lines[0].split(",")[1], control="reltol=1e-16, maxit=10000", largest_absolute_difference=worst, values=vals,
        note="truncated = count part of hurdle(count ~ group + x + unit | 1) on counts2.csv, because pscl has no stand-alone truncated fit. pscl standard errors come from the optimiser's finite-difference Hessian.")


def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        o = float(o)
        return ("inf" if o > 0 else "-inf") if np.isinf(o) else None if np.isnan(o) else o
    if isinstance(o, np.integer): return int(o)
    return o


def main():
    if "--regenerate" in sys.argv: generate()
    old = None
    if (HERE / "expected.json").exists(): old = json.loads((HERE / "expected.json").read_text()).get("second_opinion_pscl")
    rng = np.random.default_rng(7); store = {}
    nurses, c2, tr = read_csv("nurses.csv"), read_csv("counts2.csv"), read_csv("truncated.csv")
    assert np.array_equal(tr["id"], c2["id"][c2["count"] > 0])
    g = {"plain": (["group"], None), "zi": (["group"], ["group"]), "hurdle": (["group"], ["group"])}
    full = ["group", "x", "unit"]
    c = {"plain": (full, None), "zi": (["group", "x"], ["x", "unit"]), "hurdle": (["group", "x"], ["x", "unit"]), "trunc": (full, None)}
    P2 = {"group0_x0_unitA": dict(group=0, x=0, unit="A"), "group1_x1_unitB": dict(group=1, x=1, unit="B")}
    models = {"nurses": fit_all("nurses", nurses, SPEC, g, {"group0": dict(group=0), "group1": dict(group=1)}, rng, store),
              "counts2": fit_all("counts2", c2, SPEC, c, P2, rng, store),
              "truncated": fit_all("truncated", tr, TRUNC, c, P2, rng, store)}
    # crude rates
    crude = {}
    for tag, d in (("nurses", nurses), ("counts2", c2), ("truncated", tr)):
        crude[tag] = {}
        for k in (0, 1):
            on = d["group"] == k; e, h = float(d["count"][on].sum()), float(d["hours"][on].sum())
            crude[tag][f"group{k}"] = dict(n=int(on.sum()), events=e, hours=h, rate_per_100_hours=100 * e / h, zeros=int((d["count"][on] == 0).sum()))
    b = store["nurses", "poisson"][1]
    check("crude rates equal exp(ordinary Poisson) (saturated in group)", max(abs(np.exp(b[0]) * 1 - crude["nurses"]["group0"]["rate_per_100_hours"]), abs(np.exp(b.sum()) - crude["nurses"]["group1"]["rate_per_100_hours"])), 1e-10)
    # hurdle = logistic + truncated fit
    for tag, d, tm in (("nurses", nurses, g), ("counts2", c2, c)):
        pos = {k: v[d["count"] > 0] for k, v in d.items()}
        for s, nb in (("hurdle_poisson", 0), ("hurdle_nb2", 1)):
            mt = build(pos, "trunc", nb, tm["hurdle"][0])[0]; bt = mt.fit(); m, bh = store[tag, s]
            W = m.W; yy = (d["count"] > 0) * 1.; a = np.zeros(W.shape[1])
            for _ in range(50): q = special.expit(W @ a); a = a + np.linalg.solve(W.T @ (W * (q * (1 - q))[:, None]), W.T @ (yy - q))
            lq = special.expit(W @ a)
            check(f"{tag}.{s}: equals logistic regression + truncated fit", max(np.abs(np.r_[bt[:mt.kx], a, bt[mt.kx:]] - bh).max(),
                  abs(mt.ll(bt) + np.log(np.where(yy > 0, lq, 1 - lq)).sum() - m.ll(bh))), 1e-8)
    # hours instead of hours/100
    unit = {}
    for tag, d, tm in (("nurses", nurses, g), ("counts2", c2, c)):
        for s, kind, nb in SPEC:
            m = build(d, kind, nb, *tm[kind], unit=1.0)[0]; bu = m.fit(); m0, b0 = store[tag, s]
            df = bu - b0
            unit[f"{tag}.{s}"] = dict(count_intercept_hours=float(bu[0]), count_intercept_hours_per_100=float(b0[0]), shift=float(df[0]), loglik_difference=float(m.ll(bu) - m0.ll(b0)))
            check(f"{tag}.{s}: offset hours: intercept moves by -log(100), nothing else", max(abs(df[0] + np.log(100)), np.abs(df[1:]).max(), abs(m.ll(bu) - m0.ll(b0)),
                  np.abs(np.diag(np.linalg.inv(-m.hess(bu))) - np.diag(np.linalg.inv(-m0.hess(b0)))).max()), 1e-8)
    # handoff targets
    with open(HERE / "targets.csv", newline="") as fh: T = {r["key"]: (float(r["expected"]), float(r["absolute_tolerance"])) for r in csv.DictReader(fh)}
    for i in (0, 1): check(f"target rate{i}", abs(crude["nurses"][f"group{i}"]["rate_per_100_hours"] - T[f"rate{i}"][0]), T[f"rate{i}"][1])
    for key, s, z in (("zip", "zip", "zero"), ("zinb", "zinb", "zero"), ("hp", "hurdle_poisson", "positive"), ("hnb", "hurdle_nb2", "positive")):
        b, r = store["nurses", s][1], models["nurses"][s]
        for name, v in [("count0", b[0]), ("count1", b[1]), (z + "0", b[2]), (z + "1", b[3]), ("ll", r["loglik"])] + ([("logtheta", b[4])] if r["family"] == "nb2" else []):
            check(f"target {key}_{name}", abs(v - T[f"{key}_{name}"][0]), T[f"{key}_{name}"][1])
    E = edges(rng)
    out = {"_about": dict(seed=SEED, z975=Z, reference_group="0", reference_unit="A", null="undefined", infinite="inf / -inf as strings"),
           "crude_rates": crude, "models": models,
           "hours_unit": dict(shift_of_count_intercept=-float(np.log(100)), refits=unit), "edges": E,
           "second_opinion_pscl": pscl_block(models, old), "_self_checks": dict(all_pass=all(v["pass"] for v in CHECKS.values()), checks=CHECKS)}
    (HERE / "expected.json").write_text(json.dumps(clean(out), indent=1, allow_nan=False) + "\n", newline="\n")
    print("checks", len(CHECKS), "failed", [(k, v) for k, v in CHECKS.items() if not v["pass"]])
    for t, ms in models.items():
        for s, r in ms.items(): print(t, s, round(r["loglik"], 6), round(r["pearson_rss"], 3), [(c["term"], round(c["estimate"], 4), round(c["se"], 4)) for c in r["coefficients"]])
    if out["second_opinion_pscl"]: print(json.dumps(out["second_opinion_pscl"]["largest_absolute_difference"], indent=0))


if __name__ == "__main__":
    main()
