"""B04 (ordinal.csv) and D03 (ordinal.csv vs ordinal_shift.csv) references.

B04 (single group, N = 1200, complete data): marginal probit thresholds; two-step ML polychoric correlations
(thresholds fixed at their univariate estimates); NACOV of (thresholds, polychorics) from casewise estimating-
equation scores (two A-matrix variants); DWLS CFA A =~ a1-a3, B =~ b1-b3 in the delta parameterization
(std.lv: factor variances 1, residual variances 1 - lambda^2 implied, thresholds free => equal to the sample
thresholds); robust sandwich SEs; chi-square T = N * sum w (r - rho)^2 with mean-adjusted and scaled-shifted
(Asparouhov & Muthen 2010) corrections; independence baseline.
D03: per-group thresholds (and polychorics) for both files, field-by-field file comparison.
"""
import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ordcore as oc  # noqa: E402
from common import fixture_dir, provenance, read_csv, write_json  # noqa: E402

OV = ["a1", "a2", "a3", "b1", "b2", "b3"]
FAC = [0, 0, 0, 1, 1, 1]
NCAT = 5


def load(name):
    path = fixture_dir() / name
    hdr, rows = read_csv(path)
    X = np.array([[int(r[hdr.index(v)]) for v in OV] for r in rows])
    grp = np.array([r[hdr.index("group")] for r in rows])
    return path, hdr, rows, X, grp


def phi2_selfcheck():
    """Compare the Gauss-Legendre Phi2 with scipy's multivariate normal CDF (Genz) at tight tolerance."""
    from scipy.stats import multivariate_normal
    worst = 0.0
    pts = []
    for h in (-1.0, -0.3, 0.3, 1.0, 1.8):
        for k in (-1.2, 0.0, 0.7):
            for r in (-0.6, 0.15, 0.45, 0.8):
                a = float(oc.Phi2(h, k, r))
                b = float(multivariate_normal(mean=[0, 0], cov=[[1, r], [r, 1]]).cdf([h, k]))
                worst = max(worst, abs(a - b))
    # exact special case: Phi2(0,0,r) = 1/4 + asin(r)/(2 pi)
    exact = max(abs(float(oc.Phi2(0.0, 0.0, r)) - (0.25 + math.asin(r) / (2 * math.pi)))
                for r in (-0.9, -0.5, 0.1, 0.5, 0.9))
    return {"max_abs_vs_scipy_mvn": worst, "max_abs_vs_exact_origin_formula": exact,
            "note": "scipy mvn (Genz QMC) default abseps 1e-5; the origin formula is exact"}


def wlsmv(X, a_type):
    n = X.shape[0]
    nc = oc.nacov(X, NCAT, a_type)
    G = nc["NACOV"]
    nth = nc["nth"]
    pairs = nc["pairs"]
    r = nc["rhos"]
    wfull = 1 / np.diag(G)
    w = wfull[nth:]
    t, D, e, gmax = oc.dwls_fit(r, w, pairs, FAC, 2)
    K = len(t)
    # full Delta (thresholds identity, then structural)
    q = nth + len(pairs)
    Df = np.zeros((q, nth + K))
    Df[:nth, :nth] = np.eye(nth)
    Df[nth:, nth:] = D
    W = np.diag(wfull)
    bread = np.linalg.inv(Df.T @ W @ Df)
    V = bread @ Df.T @ W @ G @ W @ Df @ bread / n
    se = np.sqrt(np.diag(V))
    T = n * float(np.sum(w * e ** 2))
    df = len(pairs) - K
    U = W - W @ Df @ bread @ Df.T @ W
    UG = U @ G
    tr1, tr2 = float(np.trace(UG)), float(np.trace(UG @ UG))
    a = math.sqrt(df / tr2)
    b = df - a * tr1
    # baseline: all polychorics 0, thresholds free
    Tb = n * float(np.sum(w * r ** 2))
    dfb = len(pairs)
    Db = np.zeros((q, nth))
    Db[:nth, :nth] = np.eye(nth)
    Ub = W - W @ Db @ np.linalg.inv(Db.T @ W @ Db) @ Db.T @ W
    UGb = Ub @ G
    tb1, tb2 = float(np.trace(UGb)), float(np.trace(UGb @ UGb))
    ab = math.sqrt(dfb / tb2)
    bb = dfb - ab * tb1
    Tss, Tbss = a * T + b, ab * Tb + bb
    labels = [f"lambda_{v}" for v in OV] + ["phi_A_B"]
    z = stats.norm.ppf(0.975)
    params = [{"label": l, "est": t[k], "se_robust": se[nth + k],
               "ci95": [t[k] - z * se[nth + k], t[k] + z * se[nth + k]],
               "residual_variance_implied": (1 - t[k] ** 2) if k < 6 else None} for k, l in enumerate(labels)]
    lam = t[:6]
    marker = {"A": {"psi_A": lam[0] ** 2, "lambda": list(lam[:3] / lam[0])},
              "B": {"psi_B": lam[3] ** 2, "lambda": list(lam[3:6] / lam[3])},
              "psi_A_B": t[6] * lam[0] * lam[3],
              "note": "marker (first loading 1) delta parameterization: exact reparameterization of std.lv; "
                      "fit statistics identical"}
    th_se = [{"variable": OV[j], "thresholds": nc["taus"][j], "se_robust": list(np.sqrt(np.diag(G)[4 * j:4 * j + 4] / n))}
             for j in range(6)]
    return {
        "A_matrix_variant": a_type,
        "nacov_score_sums_max_abs": nc["score_sums_max_abs"],
        "polychoric_se": list(np.sqrt(np.diag(G)[nth:] / n)),
        "dwls_weights_rho": w,
        "dwls_grad_max_abs": gmax,
        "parameters_stdlv": params, "marker_equivalent": marker, "thresholds": th_se,
        "chisq_standard_N": T, "df": df, "pvalue_standard": float(stats.chi2.sf(T, df)),
        "trace_UGamma": tr1, "trace_UGamma2": tr2,
        "mean_adjusted": {"scaling_factor": tr1 / df, "chisq": T / (tr1 / df),
                          "pvalue": float(stats.chi2.sf(T / (tr1 / df), df))},
        "scaled_shifted": {"a": a, "scaling_factor_1_over_a": 1 / a, "shift": b, "chisq": Tss,
                           "pvalue": float(stats.chi2.sf(Tss, df))},
        "baseline": {"chisq_standard": Tb, "df": dfb, "scaled_shifted_chisq": Tbss, "a": ab, "shift": bb},
        "cfi_standard": 1 - max(T - df, 0) / max(T - df, Tb - dfb, 0),
        "tli_standard": (Tb / dfb - T / df) / (Tb / dfb - 1),
        "rmsea_standard_N": math.sqrt(max(T - df, 0) / (df * n)),
        "cfi_scaled_shifted": 1 - max(Tss - df, 0) / max(Tss - df, Tbss - dfb, 0),
        "tli_scaled_shifted": (Tbss / dfb - Tss / df) / (Tbss / dfb - 1),
        "rmsea_scaled_shifted_N": math.sqrt(max(Tss - df, 0) / (df * n)),
    }


def main():
    p1, hdr, rows1, X1, g1 = load("ordinal.csv")
    p2, _, rows2, X2, g2 = load("ordinal_shift.csv")
    out = {"case": "B04", "provenance": provenance(__file__, {"ordinal": p1, "ordinal_shift": p2}),
           "model": __doc__, "phi2_selfcheck": phi2_selfcheck()}
    out["levels_present"] = {v: sorted(set(X1[:, j].tolist())) for j, v in enumerate(OV)}
    out["levels_present_by_group"] = {g: {v: sorted(set(X1[g1 == g, j].tolist())) for j, v in enumerate(OV)}
                                      for g in ("A", "B")}
    taus = [oc.thresholds(X1[:, j], NCAT) for j in range(6)]
    out["thresholds_pooled"] = {v: {"tau": taus[j][0], "counts": taus[j][1],
                                    "ordered": bool(np.all(np.diff(taus[j][0]) > 0))} for j, v in enumerate(OV)}
    pol = {}
    for j in range(6):
        for i in range(j + 1, 6):
            r, ll, sc, T = oc.polychoric(X1[:, i], X1[:, j], taus[i][0], taus[j][0])
            pol[f"{OV[i]}~~{OV[j]}"] = {"rho": r, "loglik": ll, "score_at_rho": sc}
    out["polychoric_pooled"] = pol
    out["wlsmv_variants"] = {a: wlsmv(X1, a) for a in ("outer", "hessian")}
    out["conventions"] = {
        "thresholds": "tau_c = qnorm(cumulative proportion), per variable (marginal probit)",
        "polychoric": "two-step: maximise sum n_ab log P_ab(rho) with thresholds fixed; brentq on the analytic score",
        "nacov": "n * A^-1 B A^-T with B = sum psi_i psi_i' (casewise threshold and rho scores); A variants: "
                 "'outer' = information-identity outer products (believed to match lavaan's muthen1984 route), "
                 "'hessian' = minus the numerical Jacobian of the summed estimating equations",
        "dwls": "W = diag(NACOV)^-1 (thresholds + polychorics); thresholds saturated so the structural part is "
                "fitted to the polychorics alone",
        "se": "robust sandwich (D'WD)^-1 D'W Gamma W D (D'WD)^-1 / N",
        "chisq": "T = N * sum w (r - rho_hat)^2 (N, not N-1); scaled-shifted: a = sqrt(df/tr((U Gamma)^2)), "
                 "shift = df - a tr(U Gamma), T_ss = a T + shift; mean adjusted T / (tr(U Gamma)/df)",
        "not_reproduced": "lavaan's exact NACOV variant is not verifiable without lavaan: both A variants given; "
                          "multigroup ordinal invariance (threshold-aware sequence, theta parameterization) and "
                          "robust (Savalei) fit indices are NOT reproduced"}
    write_json("b04_ordinal.json", out)

    # ------------------------------------------------------------------ D03
    d03 = {"case": "D03", "provenance": out["provenance"]}
    same_ids = [r[0] for r in rows1] == [r[0] for r in rows2]
    diff_cells = []
    for r1, r2 in zip(rows1, rows2):
        for c in range(len(hdr)):
            if r1[c] != r2[c]:
                diff_cells.append((hdr[c], r1[1]))
    from collections import Counter
    cnt = Counter(diff_cells)
    d03["file_comparison"] = {
        "same_header": True, "same_ids_and_order": same_ids,
        "all_unmodified_fields_identical": all(r1[:3] + r1[4:] == r2[:3] + r2[4:] for r1, r2 in zip(rows1, rows2)),
        "changed_cells_by_column_group": {f"{k[0]}|{k[1]}": v for k, v in cnt.items()},
        "changed_cells_total": len(diff_cells),
        "a2_group_A_identical": bool(np.all(X1[g1 == "A", 1] == X2[g2 == "A", 1])),
        "a2_group_B_never_lower": bool(np.all(X2[g2 == "B", 1] >= X1[g1 == "B", 1]))}
    per = {}
    for fname, X, g in (("ordinal", X1, g1), ("ordinal_shift", X2, g2)):
        per[fname] = {}
        for grp in ("A", "B"):
            Xg = X[g == grp]
            per[fname][grp] = {v: {"tau": oc.thresholds(Xg[:, j], NCAT)[0],
                                   "counts": oc.thresholds(Xg[:, j], NCAT)[1]} for j, v in enumerate(OV)}
            t = [oc.thresholds(Xg[:, j], NCAT)[0] for j in range(6)]
            per[fname][grp]["polychoric_a2_with_others"] = {
                OV[k]: oc.polychoric(Xg[:, 1], Xg[:, k], t[1], t[k])[0] for k in range(6) if k != 1}
    d03["per_group"] = per
    d03["a2_group_B_threshold_shift"] = list(np.array(per["ordinal_shift"]["B"]["a2"]["tau"]) -
                                             np.array(per["ordinal"]["B"]["a2"]["tau"]))
    d03["expected_shift_population"] = -0.8
    d03["a2_group_B_polychoric_unchanged_max_abs_diff"] = max(
        abs(per["ordinal_shift"]["B"]["polychoric_a2_with_others"][k] - per["ordinal"]["B"]["polychoric_a2_with_others"][k])
        for k in per["ordinal"]["B"]["polychoric_a2_with_others"])
    d03["note"] = ("Underlying a2 in group B shifted by +.8 before categorisation => sample thresholds of a2 in B move "
                   "by about -.8 (finite-sample, not exact); all other (item, group) thresholds identical across the "
                   "two files; polychorics of a2 in B change only through the different category cut points. "
                   "A threshold-invariance test (thresholds of a2 equal across groups) should reject for "
                   "ordinal_shift; its WLSMV test statistic is NOT reproduced here.")
    write_json("d03_ordinal_shift.json", d03)


if __name__ == "__main__":
    main()
