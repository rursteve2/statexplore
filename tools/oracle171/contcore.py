"""Multigroup normal-theory ML / FIML references: invariance steps, scaled (Yuan-Bentler) test with missing data, robust
CFI / TLI / RMSEA (protocol C1-C4). One code path: complete data are the special case of one missing pattern."""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

from base import FAC, GROUPS, OV  # noqa: E402  (sets the oracle170 path)
import semcore as sc  # noqa: E402

STEPS = {"configural": (), "metric": ("l_",), "scalar": ("l_", "nu_"), "strict": ("l_", "nu_", "th_")}


# ---- models ---------------------------------------------------------------------------------------------------------
def step_model(Xs, step):
    """Marker scaling; the parameter classes in STEPS[step] are equal across groups; latent means free in B once the
    intercepts are equal."""
    G = len(Xs)
    names = [f"l_{f}_{i}" for f, its in FAC.items() for i in its] + [f"{k}_{i}" for k in ("nu", "th") for i in OV]
    shared = {n: n for n in names if n.startswith(STEPS[step])} if STEPS[step] else {}
    groups = [sc.cfa_group(OV, FAC, marker=True, gtag=f".g{g + 1}", shared=shared,
                           fix_mean=not ("nu_" in STEPS[step] and g > 0)) for g in range(G)]
    m = sc.Model(groups)
    allx = np.vstack(Xs)
    for k, lab in enumerate(m.labels):
        if lab.startswith("nu_"):
            X = Xs[int(lab[-1]) - 1] if ".g" in lab else allx
            m.start[k] = np.nanmean(X[:, OV.index(lab[3:5])])
    return m


def saturated(p=len(OV)):
    ov = OV[:p]
    g = sc.GroupSpec(ov, ov, path_model=True)
    for i, a in enumerate(ov):
        g.free("AL", a, None, f"m{i}", 0.0)
        for j in range(i + 1):
            g.free("PS", a, ov[j], f"s{i}_{j}", 1.0 if i == j else 0.0)
    m = sc.Model([g])
    order = [m.labels.index(f"m{i}") for i in range(p)] + [m.labels.index(f"s{i}_{j}") for i, j in sc._vech_idx(p)]
    return m, np.array(order)


# ---- unrestricted (h1) model per group ------------------------------------------------------------------------------
def h1_group(X):
    """Unrestricted FIML moments of one group and, per observation in (mu, vech Sigma) order: the observed information
    (A), the first-order information (J) over the missing patterns, and the complete-data normal weight (Wc)."""
    m, order = saturated(X.shape[1])
    bl = sc.blocks_fiml([X])
    for k, lab in enumerate(m.labels):
        if lab[0] == "m":
            m.start[k] = np.nanmean(X[:, int(lab[1:])])
        elif lab[1:].split("_")[0] == lab[1:].split("_")[1]:
            m.start[k] = np.nanvar(X[:, int(lab[1:].split("_")[0])])
    r = sc.fit(m, bl)
    n = sum(b.n for b in bl)
    S, mu = m.implied(r["theta"], 0)
    ix = np.ix_(order, order)
    s = sc.casewise_scores(m, r["theta"], bl)
    p = X.shape[1]
    Si = np.linalg.inv(S)
    vi = sc._vech_idx(p)
    dS = np.zeros((len(vi), p, p))
    for k, (i, j) in enumerate(vi):
        dS[k, i, j] = dS[k, j, i] = 1
    P = np.einsum("ab,kbc->kac", Si, dS)
    Wc = np.zeros((p + len(vi),) * 2)
    Wc[:p, :p] = Si
    Wc[p:, p:] = 0.5 * np.einsum("kab,lba->kl", P, P)
    return {"n": n, "mu": mu, "S": S, "loglik": r["loglik"], "A": (-r["H"] / n)[ix], "J": (s.T @ s / n)[ix], "Wc": Wc,
            "grad": r["grad_max_abs_per_N"], "model": m, "blocks": bl}


def h1_all(Xs):
    return [h1_group(X) for X in Xs]


# ---- one fitted model -----------------------------------------------------------------------------------------------
def solve(model, blocks):
    r = sc.fit(model, blocks)
    s = sc.casewise_scores(model, r["theta"], blocks)
    r["B"] = s.T @ s
    return r


def yb_scaling(model, r, h1, df, *, info="observed", at="unstructured", blocks=None):
    """C2. `info` / `at` other than the defaults exist only for the negative controls."""
    tr1 = 0.0
    for g, h in enumerate(h1):
        A, J = h["A"], h["J"]
        if at == "structured" or info == "expected":
            m, order = saturated()
            S, mu = model.implied(r["theta"], g) if at == "structured" else (h["S"], h["mu"])
            th = np.zeros(m.K)
            for k, lab in enumerate(m.labels):
                th[k] = mu[int(lab[1:])] if lab[0] == "m" else S[tuple(int(x) for x in lab[1:].split("_"))]
            ix = np.ix_(order, order)
            A = (sc.expected_info(m, th, h["blocks"]) if info == "expected" else
                 -sc.hessian(m, th, h["blocks"]))[ix] / h["n"]
            s = sc.casewise_scores(m, th, h["blocks"])
            J = (s.T @ s)[ix] / h["n"]
        tr1 += float(np.trace(np.linalg.solve(A, J)))
    tr0 = float(np.trace(np.linalg.solve(-r["H"], r["B"])))
    return (tr1 - tr0) / df


def fiml_c(model, r, h1, df):
    """C4: complete-data discrepancy at the FIML estimates and its two correction factors (V3 robust, V6 normal)."""
    N = sum(h["n"] for h in h1)
    T, D, Wc, Wm, J = 0.0, [], [], [], []
    for g, h in enumerate(h1):
        S, mu = model.implied(r["theta"], g)
        Si = np.linalg.inv(S)
        d = h["mu"] - mu
        T += h["n"] * float(np.linalg.slogdet(S)[1] - np.linalg.slogdet(h["S"])[1] + np.trace(h["S"] @ Si) - len(mu)
                            + d @ Si @ d)
        D.append(sc.delta_matrix(model, r["theta"], g, True))
        f = h["n"] / N
        Wc.append(f * h["Wc"])
        Wm.append(f * h["A"])
        J.append(f * h["J"])
    from scipy.linalg import block_diag

    D, Wc, Wm, J = np.vstack(D), block_diag(*Wc), block_diag(*Wm), block_diag(*J)
    Q = np.eye(len(D)) - D @ np.linalg.solve(D.T @ Wm @ D, D.T @ Wm)
    Wi = np.linalg.inv(Wm)
    return {"T": T, "c_v3": float(np.trace(Wc @ Q @ Wi @ J @ Wi @ Q.T)) / df,
            "c_v6": float(np.trace(Wc @ Q @ Wi @ Q.T)) / df}


# ---- indices --------------------------------------------------------------------------------------------------------
def cfi_tli(T, df, Tb, dfb, c=1.0, cb=1.0):
    a, b = T - c * df, Tb - cb * dfb
    den = max(a, b, 0.0)
    return (1 - max(a, 0.0) / den if den > 0 else 1.0), 1 - a * dfb / (b * df)


def rmsea_set(T, df, N, G, sfx="", c=1.0, T_ci=None):
    """Point estimate from (T, c); interval and close-fit p from the statistic T_ci on df, bounds times sqrt(c)."""
    t = T if T_ci is None else T_ci
    ci = sc.rmsea_ci(t, df, N, G)
    k = math.sqrt(c)
    return {f"rmsea{sfx}": math.sqrt(G * max(T / (N * df) - c / N, 0.0)), f"rmsea.ci.lower{sfx}": k * ci["lower"],
            f"rmsea.ci.upper{sfx}": k * ci["upper"],
            f"rmsea.pvalue{sfx}": float(stats.ncx2.sf(t, df, N * df * 0.05 ** 2 / (c * G)))}


def sf(T, df):
    return float(stats.chi2.sf(T, df))


def null_model(Xs):
    m = sc.independence_model(OV, len(Xs))
    for k, lab in enumerate(m.labels):
        x = Xs[int(lab[-1]) - 1][:, OV.index(lab.split("_")[1][:2])]
        m.start[k] = np.nanmean(x) if lab.startswith("mean") else np.nanvar(x)
    return m


def params(model, r):
    """Every free cell with its estimate, observed-information SE and Huber-White SE."""
    V = np.linalg.inv(-r["H"])
    se, rob = np.sqrt(np.diag(V)), np.sqrt(np.diag(V @ r["B"] @ V))
    desc = sc.describe_params(model, GROUPS if len(model.groups) > 1 else None)
    out = []
    for k, lab in enumerate(model.labels):
        for c in desc[lab]:
            t = c["lavaan"].split(" ")
            out.append({"lhs": t[0], "op": t[1], "rhs": t[2] if len(t) > 2 else "", "group": c["group"],
                        "est": r["theta"][k], "se_ml": se[k], "se_mlr": rob[k]})
    return out


def report(Xs, step, h1, null):
    """All predeclared quantities of one model; keys are the usual index names. ML and MLR share the estimates."""
    G = len(Xs)
    model = step_model(Xs, step)
    bl = sc.blocks_fiml(Xs)
    r = solve(model, bl)
    N, p = sum(b.n for b in bl), len(OV)
    missing = any(np.isnan(X).any() for X in Xs)
    df, dfb = G * (p * (p + 3) // 2) - model.K, G * p * (p - 1) // 2
    l1 = sum(h["loglik"] for h in h1)
    T, Tb = 2 * (l1 - r["loglik"]), 2 * (l1 - null["r"]["loglik"])
    c, cb = yb_scaling(model, r, h1, df), yb_scaling(null["model"], null["r"], h1, dfb)
    ll, K = r["loglik"], model.K
    sr = []
    for g, h in enumerate(h1):
        S, mu = model.implied(r["theta"], g)
        sd = np.sqrt(np.diag(h["S"]))
        R = ((h["S"] - S) / np.outer(sd, sd))[np.tril_indices(p)]
        sr.append(math.sqrt((np.sum(R ** 2) + np.sum(((h["mu"] - mu) / sd) ** 2)) / (p * (p + 3) / 2)))
    std = {"npar": K, "df": df, "chisq": T, "pvalue": sf(T, df), "baseline.chisq": Tb, "baseline.df": dfb,
           "logl": ll, "unrestricted.logl": l1, "aic": 2 * K - 2 * ll, "bic": K * math.log(N) - 2 * ll,
           "bic2": K * math.log((N + 2) / 24) - 2 * ll, "srmr": sum(h["n"] / N * s for h, s in zip(h1, sr)),
           **dict(zip(("cfi", "tli"), cfi_tli(T, df, Tb, dfb))), **rmsea_set(T, df, N, G)}
    ci = sc.rmsea_ci(T, c * df, N, G)
    scaled = {"chisq.scaling.factor": c, "chisq.scaled": T / c, "df.scaled": df, "pvalue.scaled": sf(T / c, df),
              "baseline.chisq.scaling.factor": cb, "baseline.chisq.scaled": Tb / cb,
              **dict(zip(("cfi.scaled", "tli.scaled"), cfi_tli(T / c, df, Tb / cb, dfb))),
              "rmsea.scaled": math.sqrt(G * max(T / (N * c * df) - 1 / N, 0.0)),
              "rmsea.ci.lower.scaled": ci["lower"], "rmsea.ci.upper.scaled": ci["upper"],
              "rmsea.pvalue.scaled": float(stats.ncx2.sf(T, c * df, N * c * df * 0.05 ** 2 / G))}
    fc, fb = fiml_c(model, r, h1, df), fiml_c(null["model"], null["r"], h1, dfb)

    def rob(t, k, tb, kb):
        return {**dict(zip(("cfi.robust", "tli.robust"), cfi_tli(t, df, tb, dfb, k, kb))),
                **rmsea_set(t, df, N, G, ".robust", k, t / k)}

    out = {"N": N, "n_per_group": [h["n"] for h in h1], "standard": std, "scaled": scaled, "params": params(model, r),
           "convergence": {"grad_max_abs_per_N": r["grad_max_abs_per_N"], "neg_hessian_min_eig":
                           r["neg_hessian_min_eig"]},
           "parts": {"T_C": fc["T"], "c_v3": fc["c_v3"], "c_v6": fc["c_v6"], "T_Cb": fb["T"], "cb_v3": fb["c_v3"],
                     "cb_v6": fb["c_v6"]}}
    if missing:
        out["robust_mlr"] = rob(fc["T"], fc["c_v3"], fb["T"], fb["c_v3"])
        out["robust_ml"] = rob(fc["T"], fc["c_v6"], fb["T"], fb["c_v6"])
    else:
        out["robust_mlr"] = rob(T, c, Tb, cb)
    return out, model, r


def difference(m0, m1):
    """LR and Satorra-Bentler (2001) difference: m0 restricted, m1 less restricted (reports)."""
    d = m0["standard"]["df"] - m1["standard"]["df"]
    lr = m0["standard"]["chisq"] - m1["standard"]["chisq"]
    cd = (m0["standard"]["df"] * m0["scaled"]["chisq.scaling.factor"]
          - m1["standard"]["df"] * m1["scaled"]["chisq.scaling.factor"]) / d
    return {"df": d, "lr": lr, "lr_p": sf(lr, d), "cd": cd, "sb2001": lr / cd, "sb2001_p": sf(lr / cd, d),
            "control_naive_scaled_difference": m0["scaled"]["chisq.scaled"] - m1["scaled"]["chisq.scaled"]}


def controls(Xs, step, h1, null, rep, model, r):
    """Wrong conventions (protocol section 5): each must miss the reference."""
    df, N, G = rep["standard"]["df"], rep["N"], len(Xs)
    T, Tb = rep["standard"]["chisq"], rep["standard"]["baseline.chisq"]
    dfb = rep["standard"]["baseline.df"]
    p = rep["parts"]
    out = {"c_A1_expected": yb_scaling(model, r, h1, df, info="expected"),
           "c_h1_structured": yb_scaling(model, r, h1, df, at="structured"),
           "cfi_naive_V6_for_V3": cfi_tli(p["T_C"], df, p["T_Cb"], dfb, p["c_v6"], p["cb_v6"])[0],
           "cfi_T_instead_of_T_C": cfi_tli(T, df, Tb, dfb, p["c_v3"], p["cb_v3"])[0]}
    A = sum(h["n"] * sc.delta_matrix(model, r["theta"], g, True).T @ h["A"] @ sc.delta_matrix(model, r["theta"], g, True)
            for g, h in enumerate(h1))
    out["se_h1_information_first"] = float(np.sqrt(np.linalg.inv(A)[0, 0]))
    if G > 1:
        tr1 = sum(float(np.trace(np.linalg.solve(h["A"], h["J"]))) * h["n"] / N for h in h1)
        out["c_h1_trace_group_weighted"] = (tr1 - float(np.trace(np.linalg.solve(-r["H"], r["B"])))) / df
        ll = [sc.loglik(model, r["theta"], [b for b in sc.blocks_fiml(Xs) if b.g == g]) for g in range(G)]
        t = [2 * (h["loglik"] - x) for h, x in zip(h1, ll)]
        out["chisq_equal_group_weights"] = N / G * sum(x / h["n"] for x, h in zip(t, h1))
    lw = [X[~np.isnan(X).any(1)] for X in Xs]
    if sum(len(x) for x in lw) < N:
        rl = sc.fit(step_model(lw, step), sc.blocks_fiml(lw))
        out["listwise_first_estimate"] = float(rl["theta"][0])
    return out
