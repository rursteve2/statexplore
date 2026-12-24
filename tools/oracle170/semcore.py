"""Independent multigroup SEM engine (normal-theory ML / FIML), NumPy + SciPy only.

Parameterization (LISREL "all-y", one set per group):
    A     = (I - BE)^-1
    Sigma = LY A PS A' LY' + TE
    mu    = NU + LY A AL
Observed-variable path models use LY = I, TE = 0 (each observed variable is its own "latent").

Free parameters are identified by labels; the same label in several cells / groups is an equality constraint.
Derivatives of Sigma and mu are analytic in theta (so they accept complex theta), the loglik gradient is analytic,
and the Hessian is obtained by complex-step differentiation of that analytic gradient (exact to rounding).

Loglik of a data block (group g, observed index set o, n rows, block mean ybar, block covariance S with divisor n):
    l = -n/2 [ p_o log(2 pi) + log|Sigma_oo| + tr(Sigma_oo^-1 S) + (ybar - mu_o)' Sigma_oo^-1 (ybar - mu_o) ]
Complete data -> one block per group (lavaan likelihood = "normal": divisor N, not N - 1).
FIML -> one block per (group, missing pattern), exactly the casewise likelihood over observed variables.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import optimize, stats

MATS = ("LY", "BE", "PS", "TE", "NU", "AL")
SYM = ("PS", "TE")
LOG2PI = math.log(2 * math.pi)


class GroupSpec:
    """Model matrices for one group.  fixed values + optional labels per cell."""

    def __init__(self, ov, lv, path_model=False):
        self.ov, self.lv = list(ov), list(lv)
        p, m = len(ov), len(lv)
        self.shape = {"LY": (p, m), "BE": (m, m), "PS": (m, m), "TE": (p, p), "NU": (p,), "AL": (m,)}
        self.val = {k: np.zeros(s) for k, s in self.shape.items()}
        self.lab = {k: np.full(s, None, dtype=object) for k, s in self.shape.items()}
        self.path_model = path_model
        if path_model:
            assert ov == lv
            self.val["LY"] = np.eye(p)

    def _idx(self, mat, a, b=None):
        names_r = self.ov if mat in ("LY", "TE", "NU") else self.lv
        names_c = self.lv if mat in ("LY", "BE", "PS", "AL") else self.ov
        i = names_r.index(a) if isinstance(a, str) else a
        if b is None:
            return (i,)
        j = names_c.index(b) if isinstance(b, str) else b
        return (i, j)

    def free(self, mat, a, b=None, label=None, start=0.0):
        ij = self._idx(mat, a, b)
        self.lab[mat][ij] = label
        self.val[mat][ij] = start
        if mat in SYM and b is not None:
            ji = ij[::-1]
            self.lab[mat][ji] = label
            self.val[mat][ji] = start

    def fix(self, mat, a, b=None, value=0.0):
        ij = self._idx(mat, a, b)
        self.lab[mat][ij] = None
        self.val[mat][ij] = value
        if mat in SYM and b is not None:
            ji = ij[::-1]
            self.lab[mat][ji] = None
            self.val[mat][ji] = value


class Model:
    def __init__(self, groups, defined=None):
        self.groups = groups
        labels = []
        starts = {}
        for g in groups:
            for k in MATS:
                for ij, lab in np.ndenumerate(g.lab[k]):
                    if lab is not None and lab not in starts:
                        labels.append(lab)
                        starts[lab] = g.val[k][ij]
        self.labels = labels
        self.start = np.array([starts[l] for l in labels], dtype=float)
        self.K = len(labels)
        # dM[g][mat] : K x shape  (0/1 incidence)
        self.dM = []
        for g in groups:
            d = {}
            for k in MATS:
                arr = np.zeros((self.K,) + g.shape[k])
                for ij, lab in np.ndenumerate(g.lab[k]):
                    if lab is not None:
                        arr[(labels.index(lab),) + ij] = 1.0
                d[k] = arr
            self.dM.append(d)
        self.defined = defined or {}

    # ----------------------------------------------------------------------------------------------- matrices
    def mats(self, theta, gi):
        g = self.groups[gi]
        dt = np.result_type(theta, float)
        out = {}
        for k in MATS:
            M = g.val[k].astype(dt)
            mask = self.dM[gi][k].sum(0) > 0
            M = np.where(mask, np.tensordot(theta, self.dM[gi][k], axes=(0, 0)), M)
            out[k] = M
        return out

    def implied(self, theta, gi):
        M = self.mats(theta, gi)
        m = M["BE"].shape[0]
        A = np.linalg.inv(np.eye(m) - M["BE"])
        G = A @ M["PS"] @ A.T
        Sig = M["LY"] @ G @ M["LY"].T + M["TE"]
        mu = M["NU"] + M["LY"] @ (A @ M["AL"])
        return Sig, mu

    def latent_cov_mean(self, theta, gi):
        M = self.mats(theta, gi)
        m = M["BE"].shape[0]
        A = np.linalg.inv(np.eye(m) - M["BE"])
        return A @ M["PS"] @ A.T, A @ M["AL"]

    def dimplied(self, theta, gi):
        """Analytic dSigma (K,p,p) and dmu (K,p)."""
        M = self.mats(theta, gi)
        d = self.dM[gi]
        m = M["BE"].shape[0]
        A = np.linalg.inv(np.eye(m) - M["BE"])
        G = A @ M["PS"] @ A.T
        LY = M["LY"]
        dA = np.einsum("ab,kbc,cd->kad", A, d["BE"], A)
        T1 = np.einsum("kab,bc,dc->kad", dA, M["PS"], A)        # dA PS A'
        dG = T1 + T1.transpose(0, 2, 1) + np.einsum("ab,kbc,dc->kad", A, d["PS"], A)
        T2 = np.einsum("kab,bc,dc->kad", d["LY"], G, LY)        # dLY G LY'
        dS = T2 + T2.transpose(0, 2, 1) + np.einsum("ab,kbc,dc->kad", LY, dG, LY) + d["TE"]
        Aal = A @ M["AL"]
        dmu = d["NU"] + np.einsum("kab,b->ka", d["LY"], Aal) + np.einsum("ab,kbc,c->ka", LY, dA, M["AL"]) \
            + np.einsum("ab,bc,kc->ka", LY, A, d["AL"])
        return dS, dmu


@dataclass
class Block:
    g: int
    idx: np.ndarray
    n: int
    ybar: np.ndarray
    S: np.ndarray          # divisor n
    rows: np.ndarray = field(default=None, repr=False)   # raw rows (observed columns only) for casewise scores


def blocks_complete(datasets):
    """datasets: list per group of (n x p) arrays without missing values."""
    out = []
    for gi, X in enumerate(datasets):
        n = X.shape[0]
        yb = X.mean(0)
        D = X - yb
        out.append(Block(gi, np.arange(X.shape[1]), n, yb, D.T @ D / n, X))
    return out


def blocks_fiml(datasets):
    """One block per (group, missing pattern); rows with no observed value are dropped (not usable)."""
    out = []
    for gi, X in enumerate(datasets):
        obs = ~np.isnan(X)
        pats = {}
        for r in range(X.shape[0]):
            key = tuple(obs[r])
            if any(key):
                pats.setdefault(key, []).append(r)
        for key in sorted(pats, reverse=True):
            idx = np.flatnonzero(key)
            Xr = X[np.ix_(pats[key], idx)]
            n = Xr.shape[0]
            yb = Xr.mean(0)
            D = Xr - yb
            out.append(Block(gi, idx, n, yb, D.T @ D / n, Xr))
    return out


# --------------------------------------------------------------------------------------------- likelihood
def loglik(model, theta, blocks):
    tot = 0.0
    cache = {}
    for b in blocks:
        if b.g not in cache:
            cache[b.g] = model.implied(theta, b.g)
        Sig, mu = cache[b.g]
        So = Sig[np.ix_(b.idx, b.idx)]
        d = b.ybar - mu[b.idx]
        sign, ld = np.linalg.slogdet(So)
        if sign <= 0:
            return -np.inf
        Si = np.linalg.inv(So)
        tot += -0.5 * b.n * (len(b.idx) * LOG2PI + ld + np.trace(Si @ b.S) + d @ Si @ d)
    return float(np.real(tot))


def gradient(model, theta, blocks):
    """Analytic gradient of the loglik (complex-analytic in theta)."""
    dt = np.result_type(theta, float)
    gr = np.zeros(model.K, dtype=dt)
    cache = {}
    for b in blocks:
        if b.g not in cache:
            cache[b.g] = (model.implied(theta, b.g), model.dimplied(theta, b.g))
        (Sig, mu), (dS, dmu) = cache[b.g]
        ix = np.ix_(b.idx, b.idx)
        Si = np.linalg.inv(Sig[ix])
        d = b.ybar - mu[b.idx]
        W = Si - Si @ (b.S + np.outer(d, d)) @ Si
        dSo = dS[:, b.idx][:, :, b.idx]
        gr += -0.5 * b.n * np.einsum("ab,kba->k", W, dSo) + b.n * np.einsum("a,ab,kb->k", d, Si, dmu[:, b.idx])
    return gr


def hessian(model, theta, blocks, h=1e-30):
    """Complex-step Jacobian of the analytic gradient (symmetrised)."""
    K = model.K
    H = np.zeros((K, K))
    for k in range(K):
        t = theta.astype(complex)
        t[k] += 1j * h
        H[:, k] = np.imag(gradient(model, t, blocks)) / h
    return 0.5 * (H + H.T)


def expected_info(model, theta, blocks):
    """Fisher information (complete-data blocks): n[ 1/2 tr(Si dSk Si dSl) + dmuk' Si dmul ]."""
    K = model.K
    I = np.zeros((K, K))
    for b in blocks:
        Sig, mu = model.implied(theta, b.g)
        dS, dmu = model.dimplied(theta, b.g)
        ix = np.ix_(b.idx, b.idx)
        Si = np.linalg.inv(Sig[ix])
        dSo = dS[:, b.idx][:, :, b.idx]
        dmo = dmu[:, b.idx]
        P = np.einsum("ab,kbc->kac", Si, dSo)
        I += b.n * (0.5 * np.einsum("kab,lba->kl", P, P) + dmo @ Si @ dmo.T)
    return I


def casewise_scores(model, theta, blocks):
    """Per-row score vectors (rows stacked over blocks)."""
    out = []
    for b in blocks:
        Sig, mu = model.implied(theta, b.g)
        dS, dmu = model.dimplied(theta, b.g)
        ix = np.ix_(b.idx, b.idx)
        Si = np.linalg.inv(Sig[ix])
        dSo = dS[:, b.idx][:, :, b.idx]
        dmo = dmu[:, b.idx]
        E = b.rows - mu[b.idx]                            # n x p
        SdS = np.einsum("ab,kbc,cd->kad", Si, dSo, Si)    # Si dS Si
        t1 = -0.5 * np.einsum("ab,kba->k", Si, dSo)
        t2 = 0.5 * np.einsum("ia,kab,ib->ik", E, SdS, E)
        t3 = E @ Si @ dmo.T
        out.append(t1[None, :] + t2 + t3)
    return np.vstack(out)


# --------------------------------------------------------------------------------------------- fitting
def fit(model, blocks, start=None, tol=1e-11, maxit=200):
    th = model.start.copy() if start is None else np.asarray(start, float).copy()
    N = sum(b.n for b in blocks)
    f = lambda t: -loglik(model, t, blocks) / N
    g = lambda t: -np.real(gradient(model, t, blocks)) / N
    r = optimize.minimize(f, th, jac=g, method="BFGS", options={"gtol": 1e-8, "maxiter": 5000})
    th = r.x
    # Newton polish with exact (complex-step) Hessian
    it = 0
    for it in range(maxit):
        gr = np.real(gradient(model, th, blocks))
        if np.max(np.abs(gr)) / N < tol:
            break
        H = hessian(model, th, blocks)
        step = np.linalg.solve(H, gr)
        lam = 1.0
        l0 = loglik(model, th, blocks)
        while lam > 1e-8:
            cand = th - lam * step
            if loglik(model, cand, blocks) >= l0 - 1e-12 * abs(l0):
                break
            lam /= 2
        th = th - lam * step
    gr = np.real(gradient(model, th, blocks))
    H = hessian(model, th, blocks)
    ev = np.linalg.eigvalsh(-H)
    return {"theta": th, "loglik": loglik(model, th, blocks), "grad_max_abs": float(np.max(np.abs(gr))),
            "grad_max_abs_per_N": float(np.max(np.abs(gr)) / N), "bfgs_nit": int(r.nit),
            "bfgs_message": str(r.message), "newton_iter": it,
            "neg_hessian_min_eig": float(ev.min()), "neg_hessian_max_eig": float(ev.max()), "H": H}


# --------------------------------------------------------------------------------------------- fit stats
def saturated_loglik_complete(blocks):
    return float(sum(-0.5 * b.n * (len(b.idx) * LOG2PI + np.linalg.slogdet(b.S)[1] + len(b.idx)) for b in blocks))


def baseline_chisq_complete(blocks):
    """Independence model (free means and variances per group) vs saturated."""
    return float(sum(b.n * (np.sum(np.log(np.diag(b.S))) - np.linalg.slogdet(b.S)[1]) for b in blocks))


def rmsea(chisq, df, N, G=1):
    if df <= 0:
        return None
    return math.sqrt(max(chisq - df, 0.0) / (df * N)) * math.sqrt(G)


def rmsea_ci(chisq, df, N, G=1, level=0.90):
    """Noncentral chi-square inversion: lower solves P(X<=chisq; df, lam)=0.95, upper =0.05."""
    if df <= 0:
        return None
    a = (1 - level) / 2

    def solve(target):
        fun = lambda lam: stats.ncx2.cdf(chisq, df, lam) - target if lam > 0 else stats.chi2.cdf(chisq, df) - target
        if fun(0.0) < 0:      # even lam = 0 gives cdf below target
            return 0.0
        hi = max(chisq, 1.0)
        while fun(hi) > 0:
            hi *= 2
        return optimize.brentq(fun, 0.0, hi, xtol=1e-14, rtol=1e-15, maxiter=500)

    lo = solve(1 - a)
    up = solve(a)
    f = lambda lam: math.sqrt(lam / (df * N)) * math.sqrt(G)
    return {"lower": f(lo), "upper": f(up), "lambda_lower": lo, "lambda_upper": up}


def srmr_bentler(model, theta, blocks, include_means):
    """lavaan 'srmr' (Bentler): residuals standardized by SAMPLE sds, lower triangle incl. diagonal
    (+ mean residuals / sample sd when include_means).  Returns per group values."""
    out = []
    for b in blocks:
        Sig, mu = model.implied(theta, b.g)
        sd = np.sqrt(np.diag(b.S))
        R = (b.S - Sig) / np.outer(sd, sd)
        p = len(sd)
        il = np.tril_indices(p)
        ss = np.sum(R[il] ** 2)
        cnt = p * (p + 1) / 2
        if include_means:
            ss += np.sum(((b.ybar - mu) / sd) ** 2)
            cnt += p
        out.append(math.sqrt(ss / cnt))
    return out


def srmr_correlation(model, theta, blocks):
    """Correlation-residual variant ('crmr'-type incl. diagonal zeros excluded): s_ij/sqrt(s_ii s_jj) -
    sigma_ij/sqrt(sigma_ii sigma_jj), off-diagonal lower triangle."""
    out = []
    for b in blocks:
        Sig, _ = model.implied(theta, b.g)
        sd = np.sqrt(np.diag(b.S))
        sds = np.sqrt(np.diag(Sig))
        R = b.S / np.outer(sd, sd) - Sig / np.outer(sds, sds)
        il = np.tril_indices(len(sd), -1)
        out.append(math.sqrt(np.mean(R[il] ** 2)))
    return out


# --------------------------------------------------------------------------------------------- h1 (saturated) pieces for scaled tests
def _vech_idx(p):
    return [(i, j) for j in range(p) for i in range(j, p)]


def h1_pieces(Sig, mu, X, meanstructure):
    """Saturated-model quantities in the (mu, vech Sigma) parameterization, evaluated at (Sig, mu) with data X.
    Returns A1_expected (unit), A1_observed (unit), B1 (unit first-order), scores."""
    n, p = X.shape
    vi = _vech_idx(p)
    q = len(vi)
    Si = np.linalg.inv(Sig)
    E = X - mu
    # dSigma for each vech element
    dS = np.zeros((q, p, p))
    for k, (i, j) in enumerate(vi):
        dS[k, i, j] = 1
        dS[k, j, i] = 1
    SdS = np.einsum("ab,kbc,cd->kad", Si, dS, Si)
    sc_s = -0.5 * np.einsum("ab,kba->k", Si, dS)[None, :] + 0.5 * np.einsum("ia,kab,ib->ik", E, SdS, E)
    P = np.einsum("ab,kbc->kac", Si, dS)
    Aexp_ss = 0.5 * np.einsum("kab,lba->kl", P, P)
    S = E.T @ E / n            # second moments about mu
    # observed: -1/n d2l ; l_i = -1/2[logdet + e'Si e]
    # d2/dskdsl of mean loglik = 1/2 tr(Si dSk Si dSl) - tr(Si dSk Si dSl Si S)
    Aobs_ss = -0.5 * np.einsum("kab,lba->kl", P, P) + np.einsum("kab,lbc,cd,da->kl", P, P, Si, S)
    if not meanstructure:
        return Aexp_ss, Aobs_ss, sc_s.T @ sc_s / n, sc_s
    sc_m = E @ Si
    ebar = E.mean(0)
    Aobs_ms = np.einsum("kab,b->ka", SdS, ebar).T          # mu x sigma block: d2/dmu dsk = -e' Si dSk Si
    Aexp = np.block([[Si, np.zeros((p, q))], [np.zeros((q, p)), Aexp_ss]])
    Aobs = np.block([[Si, Aobs_ms], [Aobs_ms.T, Aobs_ss]])
    sc = np.hstack([sc_m, sc_s])
    return Aexp, Aobs, sc.T @ sc / n, sc


def delta_matrix(model, theta, gi, meanstructure):
    dS, dmu = model.dimplied(theta, gi)
    p = dS.shape[1]
    vi = _vech_idx(p)
    Ds = np.array([[dS[k, i, j] for (i, j) in vi] for k in range(model.K)]).T
    if not meanstructure:
        return Ds
    return np.vstack([dmu.T, Ds])


def yb_scaling(model, theta, blocks, df, h1="structured", info="expected"):
    """lavaan 'yuan.bentler.mplus' style scaling factor:
       c = [ sum_g tr(A1_g^-1 B1_g) - tr( (sum_g f_g D_g'A1_gD_g)^-1 (sum_g f_g D_g'B1_gD_g) ) ] / df
    A1 = h1 information (expected or observed), B1 = h1 first-order information, both per unit,
    evaluated at the model-implied moments (h1='structured') or the sample moments ('unstructured').
    Always in the (mu, vech Sigma) parameterization; with saturated intercepts this equals the covariance-only
    trace (the mean blocks cancel because A1 is block diagonal there)."""
    meanstructure = True
    N = sum(b.n for b in blocks)
    tr_h1 = 0.0
    A0 = np.zeros((model.K, model.K))
    B0 = np.zeros((model.K, model.K))
    for b in blocks:
        f = b.n / N
        if h1 == "structured":
            Sig, mu = model.implied(theta, b.g)
        else:
            Sig, mu = b.S, b.ybar
        Aexp, Aobs, B1, _ = h1_pieces(Sig, mu, b.rows, meanstructure)
        A1 = Aexp if info == "expected" else Aobs
        D = delta_matrix(model, theta, b.g, meanstructure)
        tr_h1 += np.trace(np.linalg.solve(A1, B1))   # block-diag(f_g A1_g)^-1 block-diag(f_g B1_g): f cancels
        A0 += f * D.T @ A1 @ D
        B0 += f * D.T @ B1 @ D
    tr_h0 = np.trace(np.linalg.solve(A0, B0))
    tr_U = tr_h1 - tr_h0
    return {"trace_h1": tr_h1, "trace_h0": tr_h0, "trace_UGamma": tr_U, "scaling_factor": tr_U / df}


def yb_scaling_lavaan(model, theta, blocks, df):
    """lavaan 0.7-4 test = "yuan.bentler.mplus" scaling factor (v170/cfa DEV-170-03, oracle correction), derived from
    first principles of the YB (2000) / Mplus MLR correction c = tr(U Gamma) / df with the information choices lavaan
    makes (source reading: lav_test_yb, lav_test_yb_mplus_trace, lav_model_info_firstorder, lav_test_change_options):
      tr(U Gamma) = sum_g tr(A1_g^-1 B1_g)  -  sum_g f_g tr(B0_g E^-1)
      * A1_g, B1_g: saturated (mu, vech Sigma) expected and first-order information per unit, evaluated at the
        UNSTRUCTURED (sample) moments -- lav_test_yb forces h1.information = "unstructured" for this test. At the
        saturated MLE expected = observed, so the h1 term is the same for either A1 type.
      * B0_g = Delta_g' B1_g(structured) Delta_g: first-order information of the model at the model-implied moments
        (lav_model_info_firstorder under h1.information = "structured").
      * E = the per-unit observed h0 information -H(theta)/N (information = "observed", observed.information =
        "hessian"); NOT Delta' A1 Delta. f_g = n_g / N.
    The earlier variants (yb_scaling) use one h1 point and (D'A1D)^-1 for the h0 part: they are not lavaan's statistic
    (kept for history)."""
    N = sum(b.n for b in blocks)
    e_inv = np.linalg.inv(-hessian(model, theta, blocks) / N)
    tr_h1 = tr_h0 = 0.0
    for b in blocks:
        a1u, _a1o, b1u, _ = h1_pieces(b.S, b.ybar, b.rows, True)
        tr_h1 += float(np.trace(np.linalg.solve(a1u, b1u)))
        sig, mu = model.implied(theta, b.g)
        _ae, _ao, b1s, _ = h1_pieces(sig, mu, b.rows, True)
        D = delta_matrix(model, theta, b.g, True)
        tr_h0 += b.n / N * float(np.trace(D.T @ b1s @ D @ e_inv))
    tr_U = tr_h1 - tr_h0
    return {"trace_h1": tr_h1, "trace_h0": tr_h0, "trace_UGamma": tr_U, "scaling_factor": tr_U / df}


LAVAAN_YB = "lavaan_yb_mplus"
NOT_LAVAAN_NOTE = ("not lavaan's yuan.bentler.mplus statistic (one h1 point and (D'A1D)^-1 for the h0 part); kept for "
                   "history, see variant lavaan_yb_mplus (DEV-170-03)")


# --------------------------------------------------------------------------------------------- reporting
def describe_params(model, gi_names=None):
    """Human-readable description of every free parameter: list of (label, [cells])."""
    desc = {l: [] for l in model.labels}
    for gi, g in enumerate(model.groups):
        gname = gi_names[gi] if gi_names else gi + 1
        for k in MATS:
            for ij, lab in np.ndenumerate(g.lab[k]):
                if lab is None:
                    continue
                if k in SYM and ij[0] < ij[1]:
                    continue
                rn = g.ov if k in ("LY", "TE", "NU") else g.lv
                cn = g.lv if k in ("LY", "BE", "PS", "AL") else g.ov
                if k == "LY":
                    s = f"{cn[ij[1]]} =~ {rn[ij[0]]}"
                elif k == "BE":
                    s = f"{rn[ij[0]]} ~ {cn[ij[1]]}"
                elif k in SYM:
                    s = f"{rn[ij[0]]} ~~ {cn[ij[1]]}"
                else:
                    s = f"{rn[ij[0]]} ~1"
                desc[lab].append({"group": gname, "matrix": k, "cell": list(ij), "lavaan": s})
    return desc


def se_block(theta, V):
    se = np.sqrt(np.diag(V))
    z = stats.norm.ppf(0.975)
    return {"se": se, "ci_lower": theta - z * se, "ci_upper": theta + z * se, "z_crit": z}


def standardized(model, theta, gi):
    """std.all for every free cell of group gi."""
    g = model.groups[gi]
    M = model.mats(theta, gi)
    Sig, mu = model.implied(theta, gi)
    G, _ = model.latent_cov_mean(theta, gi)
    sdy = np.sqrt(np.diag(Sig))
    sdl = np.sqrt(np.diag(G))
    out = []
    for k in MATS:
        for ij, lab in np.ndenumerate(g.lab[k]):
            if lab is None and not (k in ("LY", "BE", "PS") and M[k][ij] != 0):
                continue
            if k == "LY" and g.path_model:
                continue
            if k in SYM and ij[0] < ij[1]:
                continue
            v = M[k][ij]
            if k == "LY":
                s = v * sdl[ij[1]] / sdy[ij[0]]
            elif k == "BE":
                s = v * sdl[ij[1]] / sdl[ij[0]]
            elif k == "PS":
                s = v / (sdl[ij[0]] * sdl[ij[1]])
            elif k == "TE":
                s = v / (sdy[ij[0]] * sdy[ij[1]])
            elif k == "NU":
                s = v / sdy[ij[0]]
            else:
                s = v / sdl[ij[0]]
            out.append({"matrix": k, "cell": list(ij), "label": lab, "est": float(v), "std_all": float(s)})
    r2_ov = {} if g.path_model else {g.ov[i]: float(1 - M["TE"][i, i] / Sig[i, i]) for i in range(len(g.ov))}
    endo = [j for j in range(len(g.lv)) if np.any(M["BE"][j] != 0)]
    r2_lv = {g.lv[j]: float(1 - M["PS"][j, j] / G[j, j]) for j in endo}
    return out, r2_ov, r2_lv


def defined_delta(fun, theta, V, h=1e-30):
    """Value and delta-method SE of a scalar function of theta (complex-step gradient)."""
    K = len(theta)
    grad = np.zeros(K)
    for k in range(K):
        t = theta.astype(complex)
        t[k] += 1j * h
        grad[k] = np.imag(fun(t)) / h
    val = float(np.real(fun(theta.astype(complex))))
    return val, float(math.sqrt(grad @ V @ grad)), grad


def cfa_group(ov, factors, marker=True, gtag="", shared=None, start_load=0.7,
              start_res=0.5, start_var=0.5, fix_mean=True, lat_var_fixed=None):
    """Build a simple-structure CFA group.
    factors: dict factor -> list of indicators.  marker=True: first loading 1, latent variances free;
    marker=False (std.lv): latent variances 1, all loadings free.
    shared: dict of overrides mapping default label -> label (equality constraints across groups)."""
    lv = list(factors)
    g = GroupSpec(ov, lv)
    sh = shared or {}
    L = lambda s: sh.get(s, s + gtag)
    for f, items in factors.items():
        for k, it in enumerate(items):
            if marker and k == 0:
                g.fix("LY", it, f, 1.0)
            else:
                g.free("LY", it, f, L(f"l_{f}_{it}"), start_load)
    for it in ov:
        g.free("TE", it, it, L(f"th_{it}"), start_res)
    for a in range(len(lv)):
        for b in range(a + 1):
            if a == b:
                if marker or (lat_var_fixed is not None and not lat_var_fixed):
                    g.free("PS", lv[a], lv[a], L(f"psi_{lv[a]}"), start_var)
                else:
                    g.fix("PS", lv[a], lv[a], 1.0)
            else:
                g.free("PS", lv[a], lv[b], L(f"psi_{lv[a]}_{lv[b]}"), 0.2)
    # intercepts are always free (saturated unless constrained by `shared`); covariance-only lavaan models are
    # equivalent because the mean structure is then saturated (nu_hat = ybar, information block diagonal).
    for it in ov:
        g.free("NU", it, None, L(f"nu_{it}"), 0.0)
    if not fix_mean:
        for f in lv:
            g.free("AL", f, None, L(f"al_{f}"), 0.0)
    return g


# --------------------------------------------------------------------------------------------- full report
def independence_model(ov, G):
    """Baseline: per group free means and variances, zero covariances."""
    groups = []
    for gi in range(G):
        g = GroupSpec(ov, ov, path_model=True)
        for v in ov:
            g.free("PS", v, v, f"var_{v}.g{gi + 1}", 1.0)
            g.free("AL", v, None, f"mean_{v}.g{gi + 1}", 0.0)
        groups.append(g)
    return Model(groups)


def set_start(model, prefix_values):
    for k, lab in enumerate(model.labels):
        for pre, v in prefix_values.items():
            if lab.startswith(pre):
                model.start[k] = v


def full_report(model, blocks, group_names=None, mean_params_saturated=True, n_groups=None, robust=True,
                defined=None, fit_kw=None):
    """Fit and compute every reference quantity for complete-data normal ML (and MLR pieces)."""
    G = n_groups or len(model.groups)
    N = sum(b.n for b in blocks)
    res = fit(model, blocks, **(fit_kw or {}))
    th = res["theta"]
    H = res.pop("H")
    I_obs = -H
    I_exp = expected_info(model, th, blocks)
    V_exp = np.linalg.inv(I_exp)
    V_obs = np.linalg.inv(I_obs)
    p = len(blocks[0].idx)
    moments = G * (p * (p + 1) // 2 + p)
    df = moments - model.K
    l_sat = saturated_loglik_complete(blocks)
    chisq = 2 * (l_sat - res["loglik"])
    chisq_b = baseline_chisq_complete(blocks)
    df_b = G * (p * (p + 1) // 2 + p) - G * 2 * p
    cfi = 1 - max(chisq - df, 0) / max(chisq - df, chisq_b - df_b, 0) if max(chisq - df, chisq_b - df_b, 0) > 0 \
        else 1.0
    tli = ((chisq_b / df_b) - (chisq / df)) / ((chisq_b / df_b) - 1) if df > 0 else None
    n_mean = sum(1 for l in model.labels if l.startswith("nu_") or l.startswith("al_"))
    k_total = model.K
    out = {
        "N": N, "n_per_group": [b.n for b in blocks], "groups": group_names,
        "convergence": {k: v for k, v in res.items() if k != "theta"},
        "parameters": [],
        "loglik": res["loglik"], "loglik_saturated": l_sat,
        "npar": k_total,
        "chisq": chisq, "df": df,
        "pvalue": float(stats.chi2.sf(chisq, df)) if df > 0 else None,
        "chisq_per_group": [], "baseline_chisq": chisq_b, "baseline_df": df_b,
        "baseline_pvalue": float(stats.chi2.sf(chisq_b, df_b)),
        "cfi": cfi, "tli": tli,
        "rmsea_N": rmsea(chisq, df, N, G), "rmsea_N_ci90": rmsea_ci(chisq, df, N, G),
        "rmsea_Nminus1": rmsea(chisq, df, N - 1, G) if G == 1 else rmsea(chisq, df, N - G, G),
        "rmsea_pclose_N": (float(stats.ncx2.sf(chisq, df, 0.05 ** 2 * df * N / G)) if df > 0 else None),
        "srmr_bentler_with_means_per_group": srmr_bentler(model, th, blocks, True),
        "srmr_bentler_no_means_per_group": srmr_bentler(model, th, blocks, False),
        "srmr_corr_offdiag_per_group": srmr_correlation(model, th, blocks),
        "aic_all_params": -2 * res["loglik"] + 2 * k_total,
        "bic_all_params": -2 * res["loglik"] + k_total * math.log(N),
        "sabic_all_params": -2 * res["loglik"] + k_total * math.log((N + 2) / 24),
    }
    if mean_params_saturated and G == 1:
        k_cov = k_total - n_mean
        out.update({"npar_meanstructure_false": k_cov,
                    "aic_meanstructure_false": -2 * res["loglik"] + 2 * k_cov,
                    "bic_meanstructure_false": -2 * res["loglik"] + k_cov * math.log(N),
                    "sabic_meanstructure_false": -2 * res["loglik"] + k_cov * math.log((N + 2) / 24)})
    w = np.array([b.n for b in blocks]) / N
    for key in ("srmr_bentler_with_means", "srmr_bentler_no_means"):
        v = np.array(out[key + "_per_group"])
        out[key + "_weighted"] = float(w @ v)
        out[key + "_unweighted"] = float(v.mean())
    for b in blocks:
        Sig, mu = model.implied(th, b.g)
        Si = np.linalg.inv(Sig)
        d = b.ybar - mu
        lg = -0.5 * b.n * (p * LOG2PI + np.linalg.slogdet(Sig)[1] + np.trace(Si @ b.S) + d @ Si @ d)
        ls = -0.5 * b.n * (p * LOG2PI + np.linalg.slogdet(b.S)[1] + p)
        out["chisq_per_group"].append(2 * (ls - lg))
    desc = describe_params(model, group_names)
    seE = se_block(th, V_exp)
    seO = se_block(th, V_obs)
    rob = {}
    if robust:
        sc = casewise_scores(model, th, blocks)
        B = sc.T @ sc
        rob["V_robust_expected_bread"] = V_exp @ B @ V_exp
        rob["V_robust_observed_bread"] = V_obs @ B @ V_obs
        rob["score_sum_max_abs"] = float(np.max(np.abs(sc.sum(0))))
        rE = se_block(th, rob["V_robust_expected_bread"])
        rO = se_block(th, rob["V_robust_observed_bread"])
    for k, lab in enumerate(model.labels):
        row = {"label": lab, "cells": desc[lab], "est": th[k],
               "se_expected": seE["se"][k], "ci95_expected": [seE["ci_lower"][k], seE["ci_upper"][k]],
               "se_observed": seO["se"][k], "ci95_observed": [seO["ci_lower"][k], seO["ci_upper"][k]],
               "z_expected": th[k] / seE["se"][k]}
        if robust:
            row.update({"se_robust_huber_white_expected_bread": rE["se"][k],
                        "se_robust_huber_white_observed_bread": rO["se"][k],
                        "ci95_robust_observed_bread": [rO["ci_lower"][k], rO["ci_upper"][k]],
                        "ci95_robust_expected_bread": [rE["ci_lower"][k], rE["ci_upper"][k]]})
        out["parameters"].append(row)
    out["standardized"] = []
    for gi in range(len(model.groups)):
        st, r2o, r2l = standardized(model, th, gi)
        out["standardized"].append({"group": group_names[gi] if group_names else gi + 1, "std_all": st,
                                    "r2_observed": r2o, "r2_latent": r2l})
    out["implied"] = [{"group": group_names[gi] if group_names else gi + 1,
                       "Sigma": model.implied(th, gi)[0], "mu": model.implied(th, gi)[1]}
                      for gi in range(len(model.groups))]
    out["sample"] = [{"group": group_names[b.g] if group_names else b.g + 1, "S_divisor_n": b.S,
                      "ybar": b.ybar} for b in blocks]
    if robust and df > 0:
        variants = {}
        for h1 in ("structured", "unstructured"):
            for info in ("expected", "observed"):
                if h1 == "unstructured" and info == "observed":
                    continue   # identical to expected at the saturated MLE
                variants[f"h1_{h1}_A1_{info}"] = yb_scaling(model, th, blocks, df, h1=h1, info=info)
        variants[LAVAAN_YB] = yb_scaling_lavaan(model, th, blocks, df)
        out["mlr"] = {"scaling_variants": variants,
                      "variant_notes": {**{k: NOT_LAVAAN_NOTE for k in variants if k != LAVAAN_YB},
                                        LAVAAN_YB: "lavaan 0.7-4 test='yuan.bentler.mplus' (DEV-170-03 derivation in "
                                                   "semcore.yb_scaling_lavaan)"}}
        for name, v in variants.items():
            c = v["scaling_factor"]
            v["chisq_scaled"] = chisq / c
            v["pvalue_scaled"] = float(stats.chi2.sf(chisq / c, df))
        # scaled baseline
        ind = independence_model(model.groups[0].ov, G)
        set_start(ind, {"var_": 1.0})
        for gi in range(G):
            for j, v in enumerate(ind.groups[0].ov):
                ind.start[ind.labels.index(f"mean_{v}.g{gi + 1}")] = blocks[gi].ybar[j]
                ind.start[ind.labels.index(f"var_{v}.g{gi + 1}")] = blocks[gi].S[j, j]
        rb = fit(ind, blocks)
        bvars = {}
        for name in variants:
            if name == LAVAAN_YB:
                bvars[name] = yb_scaling_lavaan(ind, rb["theta"], blocks, df_b)
            else:
                h1, info = name.split("_")[1], name.split("_")[3]
                bvars[name] = yb_scaling(ind, rb["theta"], blocks, df_b, h1=h1, info=info)
            cb = bvars[name]["scaling_factor"]
            c = variants[name]["scaling_factor"]
            Ts, Tbs = chisq / c, chisq_b / cb
            variants[name]["baseline_scaling_factor"] = cb
            variants[name]["baseline_chisq_scaled"] = Tbs
            ok = c > 0 and cb > 0
            den = max(Ts - df, Tbs - df_b, 0)
            variants[name]["cfi_scaled"] = (1 - max(Ts - df, 0) / den) if ok and den > 0 else None
            variants[name]["tli_scaled"] = (((Tbs / df_b) - (Ts / df)) / ((Tbs / df_b) - 1)) if ok else None
            variants[name]["rmsea_scaled_N"] = rmsea(Ts, df, N, G) if ok else None
            if not ok:
                variants[name]["note"] = ("non-positive scaling factor for model or baseline under this variant "
                                          "(observed h1 information indefinite at a badly fitting structured point); "
                                          "variant not usable for scaled baseline indices")
        out["mlr"]["baseline_check_chisq"] = 2 * (l_sat - rb["loglik"])
    if defined:
        out["defined"] = {}
        for name, fun in defined.items():
            ve, se_e, _ = defined_delta(lambda t: fun(t, model), th, V_exp)
            _, se_o, _ = defined_delta(lambda t: fun(t, model), th, V_obs)
            out["defined"][name] = {"est": ve, "se_expected": se_e, "se_observed": se_o}
    out["_theta"] = th
    out["_V_exp"] = V_exp
    return out


def sem_group(ov, factors, regressions, gtag="", shared=None, psi_cov=(), start_beta=0.3):
    """Latent SEM group, marker scaling.  regressions: list of (outcome, predictor).  All latent (residual)
    variances free; covariances only for pairs listed in psi_cov (lavaan default: exogenous latent covariances are
    free - pass them explicitly).  Intercepts free (saturated unless shared), latent means fixed 0."""
    sh = shared or {}
    L = lambda s: sh.get(s, s + gtag)
    g = cfa_group(ov, factors, marker=True, gtag=gtag, shared=shared)
    lv = list(factors)
    for a in range(len(lv)):
        for b in range(a):
            g.fix("PS", lv[a], lv[b], 0.0)
    for a, b in psi_cov:
        g.free("PS", a, b, L(f"psi_{a}_{b}"), 0.1)
    for y, x in regressions:
        g.free("BE", y, x, L(f"b_{y}_{x}"), start_beta)
    return g


def label_value(model, theta, label):
    return theta[model.labels.index(label)]
