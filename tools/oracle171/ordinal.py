"""Multigroup ordinal (probit) CFA references: DWLS estimates, WLSMV standard errors, scaled-shifted tests, difference
tests and catML-DWLS robust indices under Wu & Estabrook (2016) identification (protocol C5-C8). Thresholds, polychorics
and NACOV come from the v1.7.0 module tools/oracle170/ordcore.py."""
from __future__ import annotations

import math

import numpy as np
from scipy import optimize, stats
from scipy.linalg import block_diag, null_space

from base import FAC, GROUPS, OV
from contcore import cfi_tli, rmsea_set
import ordcore as oc
import semcore as sc

STEPS = {"configural": (), "thresholds": ("tau",), "loadings": ("tau", "l"), "intercepts": ("tau", "l", "nu"),
         "residuals": ("tau", "l", "nu", "th")}
EXTRA = {"equal_loadings": ("l",)}          # protocol extension 1: thresholds free, response scales 1
P = len(OV)


# ---- sample part ----------------------------------------------------------------------------------------------------
def sample(X, ncat, a_type="outer"):
    """Moments s = (thresholds item by item, correlations (2,1), (3,1), ...) and their NACOV for one group."""
    nc = oc.nacov(X, ncat, a_type)
    R = np.eye(P)
    for (i, j), r in zip(nc["pairs"], nc["rhos"]):
        R[i, j] = R[j, i] = r
    return {"n": len(X), "s": np.concatenate([*nc["taus"], nc["rhos"]]), "Gamma": nc["NACOV"], "nth": nc["nth"], "R": R,
            "pairs": np.array(nc["pairs"]), "ncat": ncat, "score": nc["score_sums_max_abs"]}


# ---- model ----------------------------------------------------------------------------------------------------------
class Ordinal:
    """The linear latent-response model is a semcore.Model (loadings, factor moments, intercepts, theta residuals); this
    class adds the thresholds and, under delta, the free response scales, and maps to thresholds and correlations of the
    standardized responses."""

    def __init__(self, step, par, ncat, G=2):
        eq, self.par, self.G, self.nt = {**STEPS, **EXTRA}[step], par, G, ncat - 1
        specs, self.tau_lab, self.scale_lab = [], [], []
        for g in range(G):
            tag = lambda k, name: name if k in eq else f"{name}.g{g + 1}"  # noqa: E731
            s = sc.GroupSpec(OV, list(FAC))
            for f, its in FAC.items():
                for i in its:
                    s.free("LY", i, f, tag("l", f"l_{f}_{i}"), 0.7)
                if g and "l" in eq:
                    s.free("PS", f, f, f"psi_{f}.g{g + 1}", 1.0)
                else:
                    s.fix("PS", f, f, 1.0)
                if g and "nu" in eq:
                    s.free("AL", f, None, f"al_{f}.g{g + 1}", 0.0)
            s.free("PS", "B", "A", f"phi.g{g + 1}", 0.3)
            free_scale = bool(g) and "tau" in eq and "th" not in eq
            for i in OV:
                if g and "tau" in eq and "nu" not in eq:
                    s.free("NU", i, None, f"nu_{i}.g{g + 1}", 0.0)
                if par == "theta":
                    s.free("TE", i, i, f"th_{i}.g{g + 1}", 1.0) if free_scale else s.fix("TE", i, i, 1.0)
            specs.append(s)
            self.tau_lab.append([[tag("tau", f"tau_{i}_{c}") for c in range(self.nt)] for i in OV])
            self.scale_lab.append([f"d_{i}.g{g + 1}" if par == "delta" and free_scale else None for i in OV])
        self.sem = sc.Model(specs)
        self.labels = list(self.sem.labels)
        for lab in [x for g in range(G) for it in self.tau_lab[g] for x in it] + [x for g in self.scale_lab for x in g if x]:
            if lab not in self.labels:
                self.labels.append(lab)
        self.K, self.Ks = len(self.labels), len(self.sem.labels)
        ix = {l: k for k, l in enumerate(self.labels)}
        self.tau_ix = [np.array([[ix[x] for x in it] for it in g]) for g in self.tau_lab]
        self.scale_ix = [[ix[x] if x else None for x in g] for g in self.scale_lab]

    def start(self, smp):
        th = np.ones(self.K)
        th[:self.Ks] = self.sem.start
        for g in reversed(range(self.G)):
            th[self.tau_ix[g]] = smp[g]["s"][:smp[g]["nth"]].reshape(P, self.nt)
        return th

    def moments(self, th, g):
        """Standardized-response thresholds and correlations with their analytic Jacobian (complex-safe)."""
        S, mu = self.sem.implied(th[:self.Ks], g)
        dSs, dms = self.sem.dimplied(th[:self.Ks], g)
        K = self.K
        dS, dm = np.zeros((K, P, P), S.dtype), np.zeros((K, P), S.dtype)
        dS[:self.Ks], dm[:self.Ks] = dSs, dms
        tau, dtau = th[self.tau_ix[g]], np.zeros((K, P, self.nt))
        i, c = np.indices(self.tau_ix[g].shape)
        dtau[self.tau_ix[g], i, c] = 1
        v, dv = np.diag(S), np.einsum("kii->ki", dS)
        if self.par == "theta":
            d = v ** -0.5
            dd = -0.5 * v ** -1.5 * dv
        else:
            d, dd = np.ones(P, S.dtype), np.zeros((K, P), S.dtype)
            for q, k in enumerate(self.scale_ix[g]):
                if k is not None:
                    d[q], dd[k, q] = th[k], 1.0
        t = d[:, None] * (tau - mu[:, None])
        dt = dd[:, :, None] * (tau - mu[:, None]) + d[:, None] * (dtau - dm[:, :, None])
        C = np.outer(d, d) * S
        dC = np.einsum("ki,j,ij->kij", dd, d, S) + np.einsum("i,kj,ij->kij", d, dd, S) + np.outer(d, d) * dS
        a, b = np.array([(x, y) for y in range(P) for x in range(y + 1, P)]).T
        return np.concatenate([t.ravel(), C[a, b]]), np.concatenate([dt.reshape(K, -1), dC[:, a, b]], axis=1).T, C


# ---- estimation -----------------------------------------------------------------------------------------------------
def fit(model, smp):
    """Minimizes F = sum_g (n_g - 1) / (2 N) e' W e; gradient analytic, Hessian by complex step of the gradient."""
    N = sum(x["n"] for x in smp)
    W = [1 / np.diag(x["Gamma"]) for x in smp]
    sq = [np.sqrt((x["n"] - 1) / N * w) for x, w in zip(smp, W)]

    def res(t):
        return np.concatenate([q * (model.moments(t, g)[0] - smp[g]["s"]) for g, q in enumerate(sq)])

    def jac(t):
        return np.vstack([q[:, None] * model.moments(t, g)[1] for g, q in enumerate(sq)])

    def grad(t):
        out = 0
        for g, q in enumerate(sq):
            m, D, _ = model.moments(t, g)
            out = out + D.T @ (q ** 2 * (m - smp[g]["s"]))
        return out

    def hess(t):
        H = np.zeros((model.K, model.K))
        for k in range(model.K):
            z = t.astype(complex)
            z[k] += 1e-30j
            H[:, k] = np.imag(grad(z)) / 1e-30
        return (H + H.T) / 2

    t = optimize.least_squares(res, model.start(smp), jac=jac, method="lm", xtol=1e-14, ftol=1e-14, gtol=1e-14).x
    for _ in range(20):
        g = grad(t)
        if np.max(np.abs(g)) < 1e-14:
            break
        t = t - np.linalg.solve(hess(t), g)
    return {"theta": t, "grad": float(np.max(np.abs(grad(t)))), "H": hess(t), "W": W, "N": N,
            "gradient": grad, "objective": lambda x: 0.5 * float(np.sum(res(x) ** 2))}


def report(step, par, smp):
    """Predeclared quantities of one step (C5)."""
    G = len(smp)
    m = Ordinal(step, par, smp[0]["ncat"], G)
    r = fit(m, smp)
    N, W = r["N"], r["W"]
    f = [x["n"] / N for x in smp]
    mom = [m.moments(r["theta"], g) for g in range(G)]
    D = [x[1] for x in mom]
    e = [x["s"] - y[0] for x, y in zip(smp, mom)]
    q = len(smp[0]["s"])
    df, dfb = G * q - m.K, G * P * (P - 1) // 2
    T = sum((x["n"] - 1) * float(np.sum(w * z ** 2)) for x, w, z in zip(smp, W, e))
    info = sum(fg * d.T @ (w[:, None] * d) for fg, d, w in zip(f, D, W))
    meat = sum(fg * d.T @ ((w[:, None] * x["Gamma"] * w) @ d) for fg, d, w, x in zip(f, D, W, smp))
    Hi = np.linalg.inv(r["H"])
    V = Hi @ meat @ Hi / (N - G)
    Ve = np.linalg.inv(info) @ meat @ np.linalg.inv(info) / (N - G)
    VA, GA, DA = (block_diag(*[fg * np.diag(w) for fg, w in zip(f, W)]),
                  block_diag(*[x["Gamma"] / fg for x, fg in zip(smp, f)]), np.vstack(D))
    UG = (VA - VA @ DA @ np.linalg.solve(info, DA.T @ VA)) @ GA
    a, b = shifted(np.trace(UG), np.trace(UG @ UG), df)
    # baseline: thresholds free, correlations 0
    nt = smp[0]["nth"]
    Tb = sum((x["n"] - 1) * float(np.sum(w[nt:] * x["s"][nt:] ** 2)) for x, w in zip(smp, W))
    B = [w[nt:, None] * x["Gamma"][nt:, nt:] for x, w in zip(smp, W)]
    ab, bb = shifted(sum(np.trace(x) for x in B), sum(np.trace(x @ x) for x in B), dfb)
    Ts, Tbs = a * T + b, ab * Tb + bb
    srmr = sum(fg * math.sqrt(np.sum(z[nt:] ** 2) / (P * (P + 1) / 2)) for fg, z in zip(f, e))
    fitm = {"npar": m.K, "df": df, "chisq": T, "chisq.scaled": Ts, "pvalue.scaled": float(stats.chi2.sf(Ts, df)),
            "chisq.scaling.factor": 1 / a, "chisq.shift.parameters": b, "baseline.chisq": Tb, "baseline.df": dfb,
            "baseline.chisq.scaled": Tbs, "srmr": srmr, **dict(zip(("cfi", "tli"), cfi_tli(T, df, Tb, dfb))),
            **rmsea_set(T, df, N - G, G), **dict(zip(("cfi.scaled", "tli.scaled"), cfi_tli(Ts, df, Tbs, dfb))),
            **rmsea_set(Ts, df, N - G, G, ".scaled")}                    # N - G: protocol deviation DEV-171-N2
    out = {"N": N, "n_per_group": [x["n"] for x in smp], "fit": fitm,
           "rmsea_as_predeclared_with_N": {**rmsea_set(T, df, N, G), **rmsea_set(Ts, df, N, G, ".scaled")},
           "params": params(m, r["theta"], np.sqrt(np.diag(V)), np.sqrt(np.diag(Ve))),
           "convergence": {"grad_max_abs": r["grad"], "hessian_min_eig": float(np.linalg.eigvalsh(r["H"]).min())},
           "controls": {"chisq_N_instead_of_N_minus_1": T + sum(float(np.sum(w * z ** 2)) for w, z in zip(W, e))}}
    return out, {"D": DA, "f": f, "VA": VA, "GA": GA, "info": info, "T": T, "df": df, "K": m.K, "model": m, "fit": r,
                 "e": e, "mom": mom}


def shifted(tr1, tr2, df):
    a = math.sqrt(df / tr2)
    return a, df - a * tr1


def params(m, th, se, se_exp):
    rows = []

    def add(lhs, op, rhs, g, lab):
        k = m.labels.index(lab)
        rows.append({"lhs": lhs, "op": op, "rhs": rhs, "group": GROUPS[g], "est": th[k], "se": se[k],
                     "control_se_expected_bread": se_exp[k]})
    for lab, cells in sc.describe_params(m.sem, GROUPS).items():
        for c in cells:
            t = c["lavaan"].split(" ")
            add(t[0], t[1], t[2] if len(t) > 2 else "", GROUPS.index(c["group"]) if m.G > 1 else 0, lab)
    for g in range(m.G):
        for i, it in enumerate(OV):
            for c in range(m.nt):
                add(it, "|", f"t{c + 1}", g, m.tau_lab[g][i][c])
            if m.scale_lab[g][i]:
                add(it, "~*~", it, g, m.scale_lab[g][i])
    return rows


def difference(less, more):
    """C7: `less` / `more` = internal parts of the less / more restricted model."""
    A = null_space((np.linalg.pinv(less["D"]) @ more["D"]).T).T
    m = more["df"] - less["df"]
    assert A.shape[0] == m
    Pi = np.linalg.inv(less["info"])
    M = Pi @ A.T @ np.linalg.solve(A @ Pi @ A.T, A @ Pi)
    VD = less["VA"] @ less["D"]
    MK = M @ (VD.T @ less["GA"] @ VD)
    a, b = shifted(np.trace(MK), np.trace(MK @ MK), m)
    T = a * (more["T"] - less["T"]) + b
    return {"df": m, "statistic": T, "p": float(stats.chi2.sf(T, m)), "a": a, "shift": b,
            "unscaled_difference": more["T"] - less["T"]}


def robust(smp, parts):
    """C8, for unrestricted thresholds and unit scales."""
    N, G, nt = sum(x["n"] for x in smp), len(smp), smp[0]["nth"]
    T = Tb = 0.0
    V, vi = [], smp[0]["pairs"]
    for x, mo, f in zip(smp, parts["mom"], parts["f"]):
        C = mo[2].copy()
        np.fill_diagonal(C, 1.0)
        Ci, ld = np.linalg.inv(C), np.linalg.slogdet(x["R"])[1]
        T += x["n"] * float(np.linalg.slogdet(C)[1] + np.trace(x["R"] @ Ci) - ld - P)
        Tb += -x["n"] * float(ld)
        dR = np.zeros((len(vi), P, P))
        for k, (i, j) in enumerate(vi):
            dR[k, i, j] = dR[k, j, i] = 1
        A = np.einsum("ab,kbc->kac", Ci, dR)
        V.append(f * 0.5 * np.einsum("kab,lba->kl", A, A))
    keep = np.concatenate([g * len(smp[0]["s"]) + np.arange(nt, len(smp[0]["s"])) for g in range(G)])
    ix = np.ix_(keep, keep)
    D, W, Gam = parts["D"][keep], parts["VA"][ix], parts["GA"][ix]
    Q = np.eye(len(keep)) - D @ np.linalg.solve(parts["info"], D.T @ W)
    df, dfb = parts["df"], G * P * (P - 1) // 2
    c = float(np.trace(block_diag(*V) @ Q @ Gam @ Q.T)) / df
    tr = [float(np.trace(x["Gamma"][nt:, nt:])) for x in smp]
    cb, cb_ctl = sum(tr) / dfb, sum(t / f for t, f in zip(tr, parts["f"])) / dfb
    out = {"T": T, "c": c, "Tb": Tb, "cb": cb, "cb_control_unweighted_null_trace": cb_ctl,
           "measures": {**dict(zip(("cfi.robust", "tli.robust"), cfi_tli(T, df, Tb, dfb, c, cb))),
                        **rmsea_set(T, df, N, G, ".robust", c, T / c)}}
    out["control_unweighted_null_trace"] = dict(zip(("cfi.robust", "tli.robust"), cfi_tli(T, df, Tb, dfb, c, cb_ctl)))
    return out
