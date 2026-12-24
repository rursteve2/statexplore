"""B02 (continuous.csv) and B07 (nested tests) references.

Models (indicator sets fixed by the fixture README; id and group are never indicators):
  A =~ a1 + a2 + a3 ; B =~ b1 + b2 + b3 ; A ~~ B
Single group (N = 1200): marker scaling (first loading = 1) and std.lv (latent variances = 1).
Two groups A/B (600 each), meanstructure, marker scaling (lavaan default), sequence configural / metric /
scalar (latent means free in group 2) / strict.
ML = normal-theory ML with likelihood "normal" (sample covariance divisor N).  MLR = same estimates, Huber-White
sandwich SEs and Yuan-Bentler (Mplus variant) scaled chi-square, several documented information variants.
"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import semcore as sc  # noqa: E402
from common import fixture_dir, numeric_matrix, provenance, read_csv, write_json  # noqa: E402

OV = ["a1", "a2", "a3", "b1", "b2", "b3"]
FAC = {"A": ["a1", "a2", "a3"], "B": ["b1", "b2", "b3"]}


def load():
    path = fixture_dir() / "continuous.csv"
    hdr, rows = read_csv(path)
    X = numeric_matrix(rows, [hdr.index(v) for v in OV])
    grp = np.array([r[hdr.index("group")] for r in rows])
    return path, X, grp


def starts(model, blocks):
    for gi, b in enumerate(blocks):
        for j, v in enumerate(OV):
            for lab in (f"nu_{v}", f"nu_{v}.g{gi + 1}"):
                if lab in model.labels:
                    model.start[model.labels.index(lab)] = b.ybar[j]


def single(marker, blocks):
    g = sc.cfa_group(OV, FAC, marker=marker)
    m = sc.Model([g])
    starts(m, blocks)
    return m


def multigroup(level, blocks):
    """level in configural, metric, scalar, strict."""
    groups = []
    for gi in range(2):
        tag = f".g{gi + 1}"
        shared = {}
        for f, items in FAC.items():
            for it in items[1:]:
                if level in ("metric", "scalar", "strict"):
                    shared[f"l_{f}_{it}"] = f"l_{f}_{it}"
        for it in OV:
            if level in ("scalar", "strict"):
                shared[f"nu_{it}"] = f"nu_{it}"
            if level == "strict":
                shared[f"th_{it}"] = f"th_{it}"
        fix_mean = not (level in ("scalar", "strict") and gi == 1)
        groups.append(sc.cfa_group(OV, FAC, marker=True, gtag=tag, shared=shared, fix_mean=fix_mean))
    m = sc.Model(groups)
    starts(m, blocks)
    for k, lab in enumerate(m.labels):
        if lab.startswith("nu_") and "." not in lab:
            m.start[k] = blocks[0].ybar[OV.index(lab[3:])]
    return m


def strip(rep):
    rep = dict(rep)
    th, V = rep.pop("_theta"), rep.pop("_V_exp")
    return rep, th, V


def main():
    path, X, grp = load()
    one = sc.blocks_complete([X])
    two = sc.blocks_complete([X[grp == "A"], X[grp == "B"]])
    out = {"case": "B02", "provenance": provenance(__file__, {"continuous": path}),
           "conventions": {
               "likelihood": "normal (lavaan default for ML): sample covariance with divisor N; chisq = 2*(l_sat - l) "
                             "= N * F_ML; N-1 variants are NOT used except rmsea_Nminus1 shown for comparison",
               "se_expected": "inverse expected (Fisher) information at theta_hat, structured (model-implied) -- "
                              "lavaan ML complete-data default",
               "se_observed": "inverse of minus the Hessian of the loglik (observed information)",
               "robust_se": "Huber-White sandwich A^-1 B A^-1, B = sum of outer products of casewise score vectors "
                            "of the model loglik at theta_hat, A = expected or observed information (both given)",
               "yb_scaled": "Yuan-Bentler (Mplus variant): c = [sum_g tr(A1_g^-1 B1_g) - tr((D'A1D)^-1 D'B1D)]/df,"
                            " A1/B1 = saturated-model (mu, vech Sigma) information / first-order information per "
                            "unit; variants by h1 evaluation point and A1 type; chisq_scaled = chisq / c",
               "ci": "Wald 95%: est +/- qnorm(.975) * se",
               "cfi": "1 - max(T-df,0)/max(T-df, Tb-dfb, 0); TLI = (Tb/dfb - T/df)/(Tb/dfb - 1)",
               "rmsea": "sqrt(max(T-df,0)/(df*N)) * sqrt(G); 90% CI by noncentral chi-square inversion "
                        "(lambda with P(X<=T)=.95 and .05)",
               "srmr": "Bentler: residuals divided by SAMPLE sd's, lower triangle incl diagonal (+ mean residuals "
                       "when means are modelled); multigroup weighted (n_g/N) and unweighted averages given",
               "baseline": "independence model: free means and variances per group",
               "npar": "npar counts intercepts; single-group *_meanstructure_false values exclude the 6 saturated "
                       "intercepts (lavaan default meanstructure=FALSE for single-group complete-data CFA)",
               "std_all": "Var(y), Var(eta) model-implied; R2 = 1 - theta_ii / sigma_ii"}}
    fits = {}
    for name, mk in (("single_marker", lambda: single(True, one)), ("single_stdlv", lambda: single(False, one))):
        rep, th, V = strip(sc.full_report(mk(), one, ["all"]))
        rep["model"] = ("A =~ a1 + a2 + a3; B =~ b1 + b2 + b3; " +
                        ("marker: first loading fixed 1, factor variances free" if name.endswith("marker")
                         else "std.lv: factor variances fixed 1, all loadings free") + "; A ~~ B free; residual "
                        "variances free; intercepts saturated")
        out[name] = rep
        fits[name] = rep
    for level in ("configural", "metric", "scalar", "strict"):
        rep, th, V = strip(sc.full_report(multigroup(level, two), two, ["A", "B"]))
        rep["model"] = (f"two groups (A first = reference), meanstructure, marker scaling per group; {level}: "
                        + {"configural": "all free per group; latent means 0",
                           "metric": "loadings equal",
                           "scalar": "loadings + intercepts equal; latent means fixed 0 in A, free in B",
                           "strict": "loadings + intercepts + residual variances equal; latent means free in B"}[level])
        out["mg_" + level] = rep
        fits[level] = rep
    # equivalence check std.lv vs marker
    out["check_marker_vs_stdlv_loglik_diff"] = out["single_marker"]["loglik"] - out["single_stdlv"]["loglik"]
    write_json("b02_continuous.json", out)

    # ------------------------------------------------------------------ B07 nested tests
    b07 = {"case": "B07", "provenance": out["provenance"], "comparisons": {},
           "method": "ML: LR difference = chisq0 - chisq1 on df0 - df1. MLR: Satorra-Bentler (2001) scaled "
                     "difference T_d = (T0 - T1)/c_d, c_d = (df0*c0 - df1*c1)/(df0 - df1) with the ML chisq and "
                     "the Yuan-Bentler scaling factors c of each model (each variant)."}
    seq = ["configural", "metric", "scalar", "strict"]
    for a, b in zip(seq[1:], seq[:-1]):
        r0, r1 = fits[a], fits[b]
        T = r0["chisq"] - r1["chisq"]
        d = r0["df"] - r1["df"]
        comp = {"restricted": a, "unrestricted": b, "lr_chisq": T, "df": d,
                "lr_pvalue": float(stats.chi2.sf(T, d)),
                "loglik_restricted": r0["loglik"], "loglik_unrestricted": r1["loglik"],
                "lr_from_loglik": 2 * (r1["loglik"] - r0["loglik"]), "sb2001": {}}
        for vname, v0 in r0["mlr"]["scaling_variants"].items():
            c0, c1 = v0["scaling_factor"], r1["mlr"]["scaling_variants"][vname]["scaling_factor"]
            cd = (r0["df"] * c0 - r1["df"] * c1) / d
            comp["sb2001"][vname] = {"c0": c0, "c1": c1, "cd": cd, "T_scaled_diff": T / cd,
                                     "pvalue": float(stats.chi2.sf(T / cd, d)) if cd > 0 else None,
                                     "naive_scaled_difference_DO_NOT_USE":
                                         v0["chisq_scaled"] - r1["mlr"]["scaling_variants"][vname]["chisq_scaled"]}
        b07["comparisons"][f"{a}_vs_{b}"] = comp
    write_json("b07_nested.json", b07)


if __name__ == "__main__":
    main()
