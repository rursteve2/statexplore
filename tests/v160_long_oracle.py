"""Independent numpy / scipy oracle for workstream F (PF115, PF116): Gaussian marginal likelihood
y_i ~ N(X_i b, Z_i G Z_i' + R_i(theta)) with ML / REML, GLS fixed effects, numerical Satterthwaite df, and the
structured residual covariances (independent, CS, AR(1), CAR(1), heterogeneous, CSH, ARH1, Toeplitz, US). Also the
exact marginal likelihood of nonlinear growth curves with a random asymptote (linear in the random effect) and
independent spline bases (truncated-power natural spline, Cox-de Boor B-spline). No statexplore import: this file is
written independently of the application code and is used only by tests and fixture generators."""
from __future__ import annotations

import math

import numpy as np
from scipy import optimize

LOG2PI = math.log(2 * math.pi)


def _sig(a):
    return 1 / (1 + math.exp(-a))


def pacf_to_acf(pacf):
    """Durbin-Levinson: partial autocorrelations (|p| < 1) -> autocorrelations rho_1..rho_k (always PD Toeplitz)."""
    k = len(pacf)
    rho = np.zeros(k + 1)
    rho[0] = 1.0
    phi = np.zeros((k + 1, k + 1))
    for n in range(1, k + 1):
        p = pacf[n - 1]
        phi[n, n] = p
        for j in range(1, n):
            phi[n, j] = phi[n - 1, j] - p * phi[n - 1, n - j]
        rho[n] = sum(phi[n, j] * rho[n - j] for j in range(1, n + 1))
    return rho


class Gauss:
    """re: None | "ri" | "rs" (2-d correlated, columns of Z) ; resid: ind | cs | ar1 | car1 | hetero | csh | ar1h |
    toep | us. occ: occasion index 0..T-1 per row (discrete structures); times: actual times (car1)."""

    def __init__(self, y, X, subj, *, Z=None, re=None, resid="ind", occ=None, times=None, T=None, reml=True):
        self.y, self.X = np.asarray(y, float), np.asarray(X, float)
        self.n, self.p = self.X.shape
        self.re, self.resid, self.reml = re, resid, reml
        subj = np.asarray(subj)
        order = []
        self.groups = []
        for s in dict.fromkeys(subj.tolist()):
            idx = np.where(subj == s)[0]
            self.groups.append(idx)
            order.append(idx)
        self.Z = None if Z is None else np.asarray(Z, float).reshape(self.n, -1)
        self.occ = None if occ is None else np.asarray(occ, int)
        self.times = None if times is None else np.asarray(times, float)
        self.T = T if T is not None else (int(self.occ.max()) + 1 if self.occ is not None else 1)

    # ---- parameterization ----
    def n_re(self):
        return {None: 0, "ri": 1, "rs": 3}[self.re]

    def n_res(self):
        T = self.T
        return {"ind": 1, "cs": 2, "ar1": 2, "car1": 2, "hetero": T, "csh": T + 1, "ar1h": T + 1, "toep": T,
                "us": T * (T + 1) // 2}[self.resid]

    def k(self):
        return self.n_re() + self.n_res()

    def G(self, th):
        if self.re is None:
            return None
        if self.re == "ri":
            return np.array([[math.exp(2 * th[0])]])
        L = np.array([[math.exp(th[0]), 0.0], [th[1], math.exp(th[2])]])
        return L @ L.T

    def Rfull(self, th):
        """Residual covariance over the T occasions (discrete) or a callable on times (car1)."""
        r = th[self.n_re():]
        T = self.T
        lag = np.abs(np.subtract.outer(np.arange(T), np.arange(T)))
        if self.resid == "ind":
            return math.exp(2 * r[0]) * np.eye(T)
        if self.resid in ("cs", "csh"):
            lo = -1 / (T - 1) if T > 1 else -1.0
            rho = lo + (1 - lo) * _sig(r[-1])
            C = np.full((T, T), rho)
            np.fill_diagonal(C, 1.0)
            sd = np.full(T, math.exp(r[0])) if self.resid == "cs" else np.exp(r[:T])
            return C * np.outer(sd, sd)
        if self.resid in ("ar1", "ar1h"):
            rho = math.tanh(r[-1])
            sd = np.full(T, math.exp(r[0])) if self.resid == "ar1" else np.exp(r[:T])
            return rho ** lag * np.outer(sd, sd)
        if self.resid == "hetero":
            return np.diag(np.exp(2 * np.asarray(r[:T])))
        if self.resid == "toep":
            acf = pacf_to_acf(np.tanh(np.asarray(r[1:T])))
            return math.exp(2 * r[0]) * acf[lag]
        if self.resid == "us":
            L = np.zeros((T, T))
            i = 0
            for a in range(T):
                for b in range(a + 1):
                    L[a, b] = math.exp(r[i]) if a == b else r[i]
                    i += 1
            return L @ L.T
        raise ValueError(self.resid)

    def car1(self, th):
        r = th[self.n_re():]
        return math.exp(2 * r[0]), _sig(r[1])

    def Sigma(self, th, idx):
        if self.resid == "car1":
            s2, phi = self.car1(th)
            t = self.times[idx]
            S = s2 * phi ** np.abs(np.subtract.outer(t, t))
        else:
            R = self.Rfull(th)
            o = self.occ[idx] if self.occ is not None else np.zeros(len(idx), int)
            S = R[np.ix_(o, o)] if self.resid != "ind" else R[0, 0] * np.eye(len(idx))
        if self.re is not None:
            Zi = self.Z[idx]
            S = S + Zi @ self.G(th) @ Zi.T
        return S

    # ---- likelihood ----
    def gls(self, th):
        XtVX = np.zeros((self.p, self.p))
        XtVy = np.zeros(self.p)
        logdet = 0.0
        chol = []
        for idx in self.groups:
            S = self.Sigma(th, idx)
            c = np.linalg.cholesky(S)
            logdet += 2 * np.log(np.diag(c)).sum()
            Xi = np.linalg.solve(c, self.X[idx])
            yi = np.linalg.solve(c, self.y[idx])
            XtVX += Xi.T @ Xi
            XtVy += Xi.T @ yi
            chol.append((Xi, yi))
        Phi = np.linalg.inv(XtVX)
        beta = Phi @ XtVy
        q = sum(float(((yi - Xi @ beta) ** 2).sum()) for Xi, yi in chol)
        ll = -0.5 * (self.n * LOG2PI + logdet + q)
        if self.reml:
            ll += -0.5 * np.linalg.slogdet(XtVX)[1] + 0.5 * self.p * LOG2PI
        return beta, Phi, ll

    def nll(self, th):
        try:
            v = -self.gls(np.asarray(th, float))[2]
            return v if math.isfinite(v) else 1e100
        except (np.linalg.LinAlgError, OverflowError, ValueError, FloatingPointError):
            return 1e100

    def fit(self, starts):
        best = None
        for s in starts:
            r = optimize.minimize(self.nll, np.asarray(s, float), method="BFGS", options={"gtol": 1e-10, "maxiter": 5000})
            x = r.x
            x = newton(self.nll, x)
            f = self.nll(x)
            if best is None or f < best[1]:
                best = (x, f)
        self.th = best[0]
        return best[0]

    def satterthwaite(self, th, c):
        c = np.asarray(c, float)
        key = tuple(np.asarray(th, float).tolist())
        if getattr(self, "_A", (None,))[0] != key:
            self._A = (key, np.linalg.inv(hessian(self.nll, th)))
        A = self._A[1]
        g = grad(lambda t: float(c @ self.gls(t)[1] @ c), th)
        v = float(c @ self.gls(th)[1] @ c)
        return 2 * v * v / float(g @ A @ g)


def grad(f, x, h=1e-5):
    x = np.asarray(x, float)
    g = np.zeros_like(x)
    for i in range(len(x)):
        e = np.zeros_like(x)
        e[i] = h
        g[i] = (f(x + e) - f(x - e)) / (2 * h)
    return g


def hessian(f, x, h=1e-4):
    x = np.asarray(x, float)
    k = len(x)
    H = np.zeros((k, k))
    f0 = f(x)
    for i in range(k):
        ei = np.zeros(k)
        ei[i] = h
        H[i, i] = (f(x + ei) - 2 * f0 + f(x - ei)) / h ** 2
        for j in range(i + 1, k):
            ej = np.zeros(k)
            ej[j] = h
            H[i, j] = H[j, i] = (f(x + ei + ej) - f(x + ei - ej) - f(x - ei + ej) + f(x - ei - ej)) / (4 * h * h)
    return H


def newton(f, x, iters=8):
    """A few damped Newton steps on numerical derivatives to polish an optimum."""
    x = np.asarray(x, float)
    fx = f(x)
    for _ in range(iters):
        g = grad(f, x, 1e-6)
        H = hessian(f, x, 1e-4)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        t = 1.0
        while t > 1e-4:
            xn = x - t * step
            fn = f(xn)
            if fn <= fx:
                break
            t /= 2
        else:
            break
        if fx - fn < 1e-14:
            x, fx = xn, fn
            break
        x, fx = xn, fn
    return x


# ------------------------------------------------------------------------------------------------ bases

def natural_spline_tp(x, knots_all):
    """Truncated-power natural cubic spline basis (ESL 5.2.1) without the constant: x, N_3..N_K for the K knots
    (boundary knots included). Spans the same space (with an intercept) as splines::ns."""
    x = np.asarray(x, float)
    xi = np.asarray(knots_all, float)
    K = len(xi)

    def d(k):
        return (np.maximum(x - xi[k], 0) ** 3 - np.maximum(x - xi[K - 1], 0) ** 3) / (xi[K - 1] - xi[k])
    cols = [x] + [d(k) - d(K - 2) for k in range(K - 2)]
    return np.column_stack(cols)


def natural_spline_tp_deriv(x, knots_all):
    x = np.asarray(x, float)
    xi = np.asarray(knots_all, float)
    K = len(xi)

    def dd(k):
        return (3 * np.maximum(x - xi[k], 0) ** 2 - 3 * np.maximum(x - xi[K - 1], 0) ** 2) / (xi[K - 1] - xi[k])
    cols = [np.ones_like(x)] + [dd(k) - dd(K - 2) for k in range(K - 2)]
    return np.column_stack(cols)


def bspline_cdb(x, interior, boundary, degree):
    """B-spline basis by the Cox-de Boor recursion (no intercept column, as splines::bs); right boundary closed."""
    x = np.asarray(x, float)
    t = np.concatenate([[boundary[0]] * (degree + 1), interior, [boundary[1]] * (degree + 1)])
    nb = len(t) - degree - 1
    B = np.zeros((len(x), len(t) - 1))
    for i in range(len(t) - 1):
        if t[i] < t[i + 1]:
            B[:, i] = (x >= t[i]) & (x < t[i + 1])
    last = max(i for i in range(len(t) - 1) if t[i] < t[i + 1])
    B[x == boundary[1], last] = 1.0
    for k in range(1, degree + 1):
        Bn = np.zeros((len(x), len(t) - 1 - k))
        for i in range(len(t) - 1 - k):
            a = (x - t[i]) / (t[i + k] - t[i]) if t[i + k] > t[i] else 0.0
            b = (t[i + k + 1] - x) / (t[i + k + 1] - t[i + 1]) if t[i + k + 1] > t[i + 1] else 0.0
            Bn[:, i] = a * B[:, i] + b * B[:, i + 1]
        B = Bn
    return B[:, 1:nb]


def num_deriv(fn, x, h=1e-6):
    return (fn(x + h) - fn(x - h)) / (2 * h)


# ------------------------------------------------------------------------------------------ nonlinear

def asymp(t, A, R0, lrc):
    return A + (R0 - A) * np.exp(-np.exp(lrc) * t)


def logis(t, A, xmid, scal):
    return A / (1 + np.exp((xmid - t) / scal))


class NonlinearRA:
    """y_ij = f(t_ij; Asym + b_i, p2, p3) + e_ij, b_i ~ N(0, s_b^2), e ~ N(0, s^2): f is linear in Asym, so the
    marginal likelihood is exactly Gaussian with V_i = s_b^2 z z' + s^2 I, z = df/dAsym."""

    def __init__(self, model, y, t, subj):
        self.model = model
        self.y, self.t = np.asarray(y, float), np.asarray(t, float)
        subj = np.asarray(subj)
        self.groups = [np.where(subj == s)[0] for s in dict.fromkeys(subj.tolist())]

    def f(self, b):
        return (asymp if self.model == "SSasymp" else logis)(self.t, *b)

    def z(self, b):
        if self.model == "SSasymp":
            return 1 - np.exp(-np.exp(b[2]) * self.t)
        return 1 / (1 + np.exp((b[1] - self.t) / b[2]))

    def loglik(self, b, sb2, s2):
        r = self.y - self.f(b)
        z = self.z(b)
        ll = 0.0
        for idx in self.groups:
            V = sb2 * np.outer(z[idx], z[idx]) + s2 * np.eye(len(idx))
            c = np.linalg.cholesky(V)
            w = np.linalg.solve(c, r[idx])
            ll += -0.5 * (len(idx) * LOG2PI + 2 * np.log(np.diag(c)).sum() + w @ w)
        return ll

    def nll(self, th):
        try:
            v = -self.loglik(th[:3], math.exp(2 * th[3]), math.exp(2 * th[4]))
            return v if math.isfinite(v) else 1e100
        except (np.linalg.LinAlgError, OverflowError, ValueError, FloatingPointError):
            return 1e100

    def fit(self, start):
        r = optimize.minimize(self.nll, np.asarray(start, float), method="BFGS", options={"gtol": 1e-10})
        x = newton(self.nll, r.x)
        self.th = x
        return x

    def vcov_beta(self, th):
        """Asymptotic covariance of the fixed parameters: inverse of the GLS information J' V^-1 J at th (nlme's
        approximate fixed-effect covariance, conditional on the variance parameters)."""
        b = th[:3]
        sb2, s2 = math.exp(2 * th[3]), math.exp(2 * th[4])
        J = np.column_stack([num_deriv(lambda a: self._f_at(b, 0, a), b[0]),
                             num_deriv(lambda a: self._f_at(b, 1, a), b[1]),
                             num_deriv(lambda a: self._f_at(b, 2, a), b[2])])
        z = self.z(b)
        M = np.zeros((3, 3))
        for idx in self.groups:
            V = sb2 * np.outer(z[idx], z[idx]) + s2 * np.eye(len(idx))
            M += J[idx].T @ np.linalg.solve(V, J[idx])
        return np.linalg.inv(M)

    def _f_at(self, b, i, v):
        bb = list(b)
        bb[i] = v
        return self.f(bb)


class LindstromBates:
    """Independent implementation of the Lindstrom-Bates (1990) alternating algorithm that nlme::nlme uses for ML:
    (1) PNLS: for fixed variance ratio d = s_b^2 / s^2 minimise sum ||y_i - f(t_i; Asym + b_i, ...)||^2 + b_i^2 / d
    over (beta, b); (2) LME step: linearise at (beta_hat, b_hat): w = y - f + J beta_hat + z b_hat, and maximise the
    Gaussian ML likelihood of w ~ N(J beta, s_b^2 z z' + s^2 I) over (s_b, s). Iterate to the fixed point; the
    reported log-likelihood is the LME-step likelihood (the approximation nlme reports). Random asymptote only."""

    def __init__(self, model, y, t, subj):
        self.nra = NonlinearRA(model, y, t, subj)
        self.subj = np.asarray(subj)

    def pnls(self, beta, b, d):
        nra = self.nra
        G = len(nra.groups)
        gi = np.zeros(len(nra.y), int)
        for j, idx in enumerate(nra.groups):
            gi[idx] = j

        def res(p):
            be, bb = p[:3], p[3:]
            pars = [be[0] + bb[gi], be[1], be[2]]
            f = (asymp if nra.model == "SSasymp" else logis)(nra.t, *pars)
            return np.concatenate([nra.y - f, bb / math.sqrt(d)])
        r = optimize.least_squares(res, np.concatenate([beta, b]), xtol=1e-15, ftol=1e-15, gtol=1e-15,
                                   max_nfev=20000)
        return r.x[:3], r.x[3:], gi

    def fit(self, beta, d=1.0, iters=200):
        nra = self.nra
        b = np.zeros(len(nra.groups))
        th_prev = None
        for _ in range(iters):
            beta, b, gi = self.pnls(np.asarray(beta, float), b, d)
            fb = lambda be: (asymp if nra.model == "SSasymp" else logis)(nra.t, be[0] + b[gi], be[1], be[2])  # noqa
            f0 = fb(beta)
            J = np.column_stack([(fb(beta + h) - fb(beta - h)) / (2 * 1e-6) for h in np.eye(3) * 1e-6])
            z = nra.z([beta[0] + 0.0, beta[1], beta[2]])
            w = nra.y - f0 + J @ beta + z * b[gi]
            g = Gauss(w, J, self.subj, Z=z.reshape(-1, 1), re="ri", resid="ind", reml=False)
            th = g.fit([[math.log(math.sqrt(d)) + 0.0, 0.0] if th_prev is None else th_prev])
            d = math.exp(2 * th[0]) / math.exp(2 * th[1])
            if th_prev is not None and np.max(np.abs(th - th_prev)) < 1e-11:
                break
            th_prev = th
        bh, Phi, ll = g.gls(th)
        self.beta, self.b, self.th, self.Phi, self.ll = beta, b, th, Phi, ll
        return {"beta": beta.tolist(), "beta_lme": bh.tolist(), "sigma2_asym": math.exp(2 * th[0]),
                "sigma2": math.exp(2 * th[1]), "logLik": float(ll), "se": np.sqrt(np.diag(Phi)).tolist()}


def loglik_explicit(model: Gauss, *, R=None, car1=None, G=None):
    """The oracle's (RE)ML log-likelihood (profiled over the fixed effects) at explicit covariance values: R = residual
    covariance over the T occasions, car1 = (sigma2, phi), G = random-effect covariance."""
    def Sigma(th, idx):
        if car1 is not None:
            t = model.times[idx]
            S = car1[0] * car1[1] ** np.abs(np.subtract.outer(t, t))
        else:
            o = model.occ[idx] if model.occ is not None else np.zeros(len(idx), int)
            S = np.asarray(R, float)[np.ix_(o, o)] if np.ndim(R) == 2 else float(R) * np.eye(len(idx))
        if G is not None:
            Zi = model.Z[idx]
            S = S + Zi @ np.asarray(G, float) @ Zi.T
        return S
    orig = model.Sigma
    model.Sigma = Sigma
    try:
        return model.gls(None)
    finally:
        model.Sigma = orig
