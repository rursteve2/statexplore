"""B03 (missing.csv): listwise vs FIML references.

a1 is missing on every tenth row (120 rows).  Listwise six-item N = 1080 (540 per group).  FIML: casewise normal
likelihood over each row's observed variables; every row has at least five observed values, so 1200 rows are usable.
Model: A =~ a1 + a2 + a3 ; B =~ b1 + b2 + b3 (marker scaling), intercepts free (FIML always has a mean structure).
Saturated FIML model (unrestricted mu, Sigma) fitted twice: EM algorithm and direct Newton maximisation.
"""
import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import semcore as sc  # noqa: E402
from common import fixture_dir, numeric_matrix, provenance, read_csv, write_json  # noqa: E402

OV = ["a1", "a2", "a3", "b1", "b2", "b3"]
FAC = {"A": ["a1", "a2", "a3"], "B": ["b1", "b2", "b3"]}


def em_saturated(X, tol=1e-14, maxit=100000):
    n, p = X.shape
    obs = ~np.isnan(X)
    mu = np.nanmean(X, 0)
    S = np.diag(np.nanvar(X, 0))
    for it in range(maxit):
        T1 = np.zeros(p)
        T2 = np.zeros((p, p))
        for r in range(n):
            o, mm = obs[r], ~obs[r]
            x = X[r].copy()
            C = np.zeros((p, p))
            if mm.any():
                B = S[np.ix_(mm, o)] @ np.linalg.inv(S[np.ix_(o, o)])
                x[mm] = mu[mm] + B @ (X[r, o] - mu[o])
                C[np.ix_(mm, mm)] = S[np.ix_(mm, mm)] - B @ S[np.ix_(o, mm)]
            T1 += x
            T2 += np.outer(x, x) + C
        mu_new = T1 / n
        S_new = T2 / n - np.outer(mu_new, mu_new)
        delta = max(np.max(np.abs(mu_new - mu)), np.max(np.abs(S_new - S)))
        mu, S = mu_new, S_new
        if delta < tol:
            break
    return mu, S, it + 1, delta


def saturated_model(ov, G=1):
    groups = []
    for gi in range(G):
        g = sc.GroupSpec(ov, ov, path_model=True)
        for i, a in enumerate(ov):
            g.free("AL", a, None, f"m_{a}.g{gi + 1}", 0.0)
            for b in ov[: i + 1]:
                g.free("PS", a, b, f"s_{a}_{b}.g{gi + 1}", 1.0 if a == b else 0.0)
        groups.append(g)
    return sc.Model(groups)


def cfa(G, blocks_for_start):
    groups = [sc.cfa_group(OV, FAC, marker=True, gtag=f".g{gi + 1}" if G > 1 else "") for gi in range(G)]
    m = sc.Model(groups)
    for gi in range(G):
        tag = f".g{gi + 1}" if G > 1 else ""
        X = blocks_for_start[gi]
        for j, v in enumerate(OV):
            m.start[m.labels.index(f"nu_{v}{tag}")] = np.nanmean(X[:, j])
    return m


def report(model, blocks, V_kind, sat_ll, base_ll, N, G, p):
    res = sc.fit(model, blocks)
    th = res["theta"]
    H = res.pop("H")
    Vobs = np.linalg.inv(-H)
    out = {"convergence": {k: v for k, v in res.items() if k != "theta"}, "loglik": res["loglik"],
           "npar": model.K}
    df = G * (p * (p + 1) // 2 + p) - model.K
    chisq = 2 * (sat_ll - res["loglik"])
    chisq_b = 2 * (sat_ll - base_ll)
    df_b = G * p * (p - 1) // 2
    out.update({"loglik_saturated": sat_ll, "loglik_baseline": base_ll, "chisq": chisq, "df": df,
                "pvalue": float(stats.chi2.sf(chisq, df)), "baseline_chisq": chisq_b, "baseline_df": df_b,
                "cfi": 1 - max(chisq - df, 0) / max(chisq - df, chisq_b - df_b, 0),
                "tli": ((chisq_b / df_b) - (chisq / df)) / ((chisq_b / df_b) - 1),
                "rmsea_N": sc.rmsea(chisq, df, N, G), "rmsea_N_ci90": sc.rmsea_ci(chisq, df, N, G),
                "aic": -2 * res["loglik"] + 2 * model.K, "bic": -2 * res["loglik"] + model.K * math.log(N),
                "sabic": -2 * res["loglik"] + model.K * math.log((N + 2) / 24)})
    seO = sc.se_block(th, Vobs)
    scs = sc.casewise_scores(model, th, blocks)
    Vr = Vobs @ (scs.T @ scs) @ Vobs
    seR = sc.se_block(th, Vr)
    desc = sc.describe_params(model)
    rows = []
    for k, lab in enumerate(model.labels):
        row = {"label": lab, "cells": desc[lab], "est": th[k], "se_observed": seO["se"][k],
               "ci95_observed": [seO["ci_lower"][k], seO["ci_upper"][k]],
               "se_robust_huber_white_observed_bread": seR["se"][k]}
        if V_kind == "complete":
            Vexp = np.linalg.inv(sc.expected_info(model, th, blocks))
            row["se_expected"] = math.sqrt(Vexp[k, k])
        rows.append(row)
    out["parameters"] = rows
    out["standardized"] = [{"std_all": sc.standardized(model, th, gi)[0], "r2_observed":
                            sc.standardized(model, th, gi)[1]} for gi in range(G)]
    return out


def independence_ll_fiml(Xs):
    """Independence model under FIML factorises over variables: each variable's ML mean/variance over its
    observed cases."""
    tot = 0.0
    for X in Xs:
        for j in range(X.shape[1]):
            x = X[~np.isnan(X[:, j]), j]
            n = len(x)
            v = np.mean((x - x.mean()) ** 2)
            tot += -0.5 * n * (math.log(2 * math.pi) + math.log(v) + 1)
    return tot


def main():
    path = fixture_dir() / "missing.csv"
    hdr, rows = read_csv(path)
    X = numeric_matrix(rows, [hdr.index(v) for v in OV])
    grp = np.array([r[hdr.index("group")] for r in rows])
    complete = ~np.isnan(X).any(1)
    usable = ~np.isnan(X).all(1)
    p = len(OV)
    out = {"case": "B03", "provenance": provenance(__file__, {"missing": path}),
           "counts": {"imported_rows": int(len(X)), "missing_cells": int(np.isnan(X).sum()),
                      "missing_by_variable": {v: int(np.isnan(X[:, j]).sum()) for j, v in enumerate(OV)},
                      "listwise_N": int(complete.sum()),
                      "listwise_per_group": {g: int((complete & (grp == g)).sum()) for g in ("A", "B")},
                      "fiml_usable_N": int(usable.sum()),
                      "fiml_usable_per_group": {g: int((usable & (grp == g)).sum()) for g in ("A", "B")},
                      "missing_patterns": int(len({tuple(r) for r in np.isnan(X)}))},
           "conventions": {"likelihood": "normal, divisor N",
                           "fiml": "sum over rows of the normal loglik of observed variables (grouped by pattern, "
                                   "identical to casewise); chisq = 2*(l_sat_FIML - l_model)",
                           "se_observed": "inverse of minus the Hessian of the FIML loglik (lavaan missing='ml' "
                                          "default information = observed, hessian)",
                           "se_robust": "Huber-White with casewise FIML scores, observed bread (MLR-type SE only; "
                                        "scaled FIML test statistic not reproduced)",
                           "baseline": "independence FIML model: per-variable ML mean/variance over observed cases"}}
    for G, label in ((1, "single"), (2, "two_group")):
        Xs = [X] if G == 1 else [X[grp == "A"], X[grp == "B"]]
        # listwise
        Xc = [x[~np.isnan(x).any(1)] for x in Xs]
        bl = sc.blocks_complete(Xc)
        Nl = sum(b.n for b in bl)
        lw = report(cfa(G, Xc), bl, "complete", sc.saturated_loglik_complete(bl),
                    sc.saturated_loglik_complete(bl) - 0.5 * sc.baseline_chisq_complete(bl), Nl, G, p)
        lw["N"] = Nl
        out[f"{label}_listwise_ML"] = lw
        # FIML
        bf = sc.blocks_fiml(Xs)
        Nf = sum(b.n for b in bf)
        sat = saturated_model(OV, G)
        for gi in range(G):
            for j, v in enumerate(OV):
                sat.start[sat.labels.index(f"m_{v}.g{gi + 1}")] = np.nanmean(Xs[gi][:, j])
                sat.start[sat.labels.index(f"s_{v}_{v}.g{gi + 1}")] = np.nanvar(Xs[gi][:, j])
        rs = sc.fit(sat, bf)
        rs.pop("H")
        em = [em_saturated(x) for x in Xs]
        em_ll = 0.0
        diffs = []
        for gi in range(G):
            mu, S, it, delta = em[gi]
            Sig, m = sat.implied(rs["theta"], gi)
            diffs.append(max(np.max(np.abs(Sig - S)), np.max(np.abs(m - mu))))
        # EM loglik under the same FIML function
        theta_em = rs["theta"].copy()
        for gi in range(G):
            mu, S, _, _ = em[gi]
            for i, a in enumerate(OV):
                theta_em[sat.labels.index(f"m_{a}.g{gi + 1}")] = mu[i]
                for j, b in enumerate(OV[: i + 1]):
                    theta_em[sat.labels.index(f"s_{a}_{b}.g{gi + 1}")] = S[i, j]
        em_ll = sc.loglik(sat, theta_em, bf)
        fi = report(cfa(G, Xs), bf, "fiml", rs["loglik"], independence_ll_fiml(Xs), Nf, G, p)
        fi["N"] = Nf
        fi["n_patterns_blocks"] = [{"group": b.g + 1, "observed": [OV[i] for i in b.idx], "n": b.n} for b in bf]
        fi["saturated_fiml"] = {"loglik_newton": rs["loglik"], "loglik_em": em_ll,
                                "em_iterations": [e[2] for e in em], "max_abs_diff_em_vs_newton": max(diffs),
                                "grad_max_abs": rs["grad_max_abs"],
                                "mu": [e[0] for e in em], "Sigma": [e[1] for e in em]}
        out[f"{label}_fiml_ML"] = fi
    write_json("b03_missing.json", out)


if __name__ == "__main__":
    main()
