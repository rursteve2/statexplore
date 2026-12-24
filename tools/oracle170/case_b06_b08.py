"""B06 designed failures and B08 additional models: oracle-generated synthetic datasets + references.

Generation: Python random.Random(seed).gauss, values rounded to 8 decimals, LF CSV in
tests/fixtures/v170/inputs_oracle/.  'Exact-moment' sets are whitened (centred, sample covariance with divisor n made
the identity by a Cholesky transform) and mapped onto a target matrix, so the sample covariance equals the target up
to the 8-decimal rounding.  References are always computed from the CSV bytes as written.

b06_heywood      (seed 170661, n 300, exact-moment): 3 items, corr r12 = r13 = .8, r23 = .5. One factor, df 0:
                  lambda1^2 = r12 r13 / r23 = 1.28 => residual variance of x1 = 1 - 1.28 = -.28 (Heywood case).
b06_underidentified (seed 170662, n 300): 2 items, one factor, no constraints: 3 moments, 4 parameters, df = -1.
b06_nonpd        (seed 170663, n 300): v4 = v1 + v2 exactly (decimal) => singular sample covariance (rank 3).
b08_second_order (seed 170681, n 500): F1-F3 (3 items each, loadings .8/.7/.6, residual var .5), G -> F1..F3
                  with .7/.6/.5, Var(G) = 1, disturbances 1 - gamma^2.
b08_cross_loading (seed 170682, n 500): A =~ a1-a3, B =~ b1-b3 (.8/.7/.6), corr(A,B) .3, plus a3 on B .3.
b08_residual_cov (seed 170683, n 500): same two factors, residual covariance a2 ~~ b2 = .2 (residual var .5).
"""
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import semcore as sc  # noqa: E402
from common import INPUTS_ORACLE, numeric_matrix, provenance, read_csv, write_csv_bytes, write_json  # noqa: E402


def gauss_matrix(seed, n, p):
    rng = random.Random(seed)
    return np.array([[rng.gauss(0, 1) for _ in range(p)] for _ in range(n)])


def exact_moment(seed, n, target):
    Z = gauss_matrix(seed, n, target.shape[0])
    Z = Z - Z.mean(0)
    C = Z.T @ Z / n
    Z = Z @ np.linalg.inv(np.linalg.cholesky(C)).T
    return Z @ np.linalg.cholesky(target).T


def rows_of(names, X, ids=True):
    rows = [["id"] + names]
    for i, r in enumerate(X):
        rows.append([i + 1] + [round(float(v), 8) for v in r])
    return rows


def gen_model(seed, n, L, Phi, Theta):
    """y = L eta + e with eta ~ N(0, Phi), e ~ N(0, Theta) (full covariance allowed)."""
    rng = random.Random(seed)
    cP, cT = np.linalg.cholesky(Phi), np.linalg.cholesky(Theta)
    out = []
    for _ in range(n):
        eta = cP @ np.array([rng.gauss(0, 1) for _ in range(Phi.shape[0])])
        e = cT @ np.array([rng.gauss(0, 1) for _ in range(Theta.shape[0])])
        out.append(L @ eta + e)
    return np.array(out)


def load(path, names):
    hdr, rows = read_csv(path)
    return numeric_matrix(rows, [hdr.index(v) for v in names])


def set_nu(m, b, ov):
    for j, v in enumerate(ov):
        if f"nu_{v}" in m.labels:
            m.start[m.labels.index(f"nu_{v}")] = b.ybar[j]


def strip(rep):
    rep = dict(rep)
    rep.pop("_theta")
    rep.pop("_V_exp")
    return rep


def main():
    INPUTS_ORACLE.mkdir(parents=True, exist_ok=True)
    P = {}
    # ---------------- generate
    T = np.array([[1, .8, .8], [.8, 1, .5], [.8, .5, 1]])
    P["b06_heywood"] = write_csv_bytes(INPUTS_ORACLE / "b06_heywood.csv",
                                       rows_of(["x1", "x2", "x3"], exact_moment(170661, 300, T)))
    Z = gauss_matrix(170662, 300, 3)
    U = np.column_stack([0.7 * Z[:, 0] + math.sqrt(.51) * Z[:, 1], 0.6 * Z[:, 0] + math.sqrt(.64) * Z[:, 2]])
    P["b06_underidentified"] = write_csv_bytes(INPUTS_ORACLE / "b06_underidentified.csv", rows_of(["u1", "u2"], U))
    Z = gauss_matrix(170663, 300, 3)
    rows = [["id", "v1", "v2", "v3", "v4"]]
    for i, r in enumerate(Z):
        v1, v2, v3 = (round(float(x), 8) for x in r)
        v4 = Fraction(str(v1)) + Fraction(str(v2))
        rows.append([i + 1, v1, v2, v3, f"{float(v4):.8f}".rstrip("0").rstrip(".")])
    P["b06_nonpd"] = write_csv_bytes(INPUTS_ORACLE / "b06_nonpd.csv", rows)
    lam = [.8, .7, .6]
    L = np.zeros((9, 3))
    for f in range(3):
        L[3 * f:3 * f + 3, f] = lam
    gam = np.array([.7, .6, .5])
    PhiF = np.outer(gam, gam) + np.diag(1 - gam ** 2)
    so = ["p1", "p2", "p3", "q1", "q2", "q3", "r1", "r2", "r3"]
    P["b08_second_order"] = write_csv_bytes(INPUTS_ORACLE / "b08_second_order.csv",
                                            rows_of(so, gen_model(170681, 500, L, PhiF, 0.5 * np.eye(9))))
    two = ["a1", "a2", "a3", "b1", "b2", "b3"]
    L2 = np.zeros((6, 2))
    L2[:3, 0] = lam
    L2[3:, 1] = lam
    Phi2 = np.array([[1, .3], [.3, 1]])
    Lc = L2.copy()
    Lc[2, 1] = .3
    P["b08_cross_loading"] = write_csv_bytes(INPUTS_ORACLE / "b08_cross_loading.csv",
                                             rows_of(two, gen_model(170682, 500, Lc, Phi2, 0.5 * np.eye(6))))
    Th = 0.5 * np.eye(6)
    Th[1, 4] = Th[4, 1] = .2
    P["b08_residual_cov"] = write_csv_bytes(INPUTS_ORACLE / "b08_residual_cov.csv",
                                            rows_of(two, gen_model(170683, 500, L2, Phi2, Th)))

    out = {"case": "B06_B08", "provenance": provenance(__file__, P), "generator": __doc__}
    # ---------------- Heywood
    X = load(P["b06_heywood"], ["x1", "x2", "x3"])
    b = sc.blocks_complete([X])
    S = b[0].S
    R = S / np.sqrt(np.outer(np.diag(S), np.diag(S)))
    lam1_sq_std = R[0, 1] * R[0, 2] / R[1, 2]
    m = sc.Model([sc.cfa_group(["x1", "x2", "x3"], {"F": ["x1", "x2", "x3"]}, marker=False)])
    set_nu(m, b[0], ["x1", "x2", "x3"])
    rep = strip(sc.full_report(m, b, ["all"], robust=False))
    th1 = rep["parameters"][m.labels.index("th_x1")]["est"]
    out["b06_heywood"] = {
        "target_hand": {"lambda1_sq_std": "0.8*0.8/0.5 = 1.28", "theta1_std": "1 - 1.28 = -0.28"},
        "sample_closed_form": {"lambda1_sq_std": lam1_sq_std, "theta1_std": 1 - lam1_sq_std,
                               "theta1_raw": S[0, 0] - S[0, 1] * S[0, 2] / S[1, 2],
                               "lambda_raw_stdlv": [math.sqrt(S[0, 1] * S[0, 2] / S[1, 2]),
                                                    S[0, 1] / math.sqrt(S[0, 1] * S[0, 2] / S[1, 2]),
                                                    S[0, 2] / math.sqrt(S[0, 1] * S[0, 2] / S[1, 2])]},
        "ml_fit_stdlv_unbounded": rep, "theta_x1_ml": th1, "df": rep["df"],
        "expected_flag": "negative residual variance (inadmissible solution / Heywood case) must be flagged "
                         "before interpretation; df = 0 so no fit judgement"}
    # ---------------- under-identified
    U = load(P["b06_underidentified"], ["u1", "u2"])
    bu = sc.blocks_complete([U])
    mu = sc.Model([sc.cfa_group(["u1", "u2"], {"F": ["u1", "u2"]}, marker=False)])
    set_nu(mu, bu[0], ["u1", "u2"])
    I = sc.expected_info(mu, mu.start, bu)
    ev = np.linalg.eigvalsh(I)
    out["b06_underidentified"] = {
        "moments_cov": 3, "moments_mean": 2, "free_cov_params_stdlv": 4, "free_cov_params_marker": 4,
        "df": 3 - 4, "expected_information_eigenvalues_at_start": ev,
        "information_rank": int(np.sum(ev > 1e-9 * ev.max())), "n_params_incl_intercepts": mu.K,
        "expected_flag": "df < 0 => not identified; must be refused/flagged before estimation"}
    # ---------------- non-PD
    hdr, rr = read_csv(P["b06_nonpd"])
    dep_exact = all(Fraction(r[4]) == Fraction(r[1]) + Fraction(r[2]) for r in rr)
    V = numeric_matrix(rr, [1, 2, 3, 4])
    Sv = np.cov(V.T, bias=True)
    evv = np.linalg.eigvalsh(Sv)
    out["b06_nonpd"] = {"exact_linear_dependency_v4_eq_v1_plus_v2": dep_exact,
                        "sample_cov_eigenvalues": evv, "min_over_max_eigenvalue": float(evv[0] / evv[-1]),
                        "numerical_rank_1e-10": int(np.sum(evv > 1e-10 * evv[-1])),
                        "expected_flag": "sample covariance singular (not positive definite): ML log|S| undefined; "
                                         "must be flagged, never silently ridged or an item dropped"}
    # ---------------- second order
    Xs = load(P["b08_second_order"], so)
    bs = sc.blocks_complete([Xs])
    fac = {"F1": so[:3], "F2": so[3:6], "F3": so[6:]}
    g = sc.GroupSpec(so, ["F1", "F2", "F3", "G"])
    for f, items in fac.items():
        g.fix("LY", items[0], f, 1.0)
        for it in items[1:]:
            g.free("LY", it, f, f"l_{f}_{it}", 0.8)
        g.free("PS", f, f, f"zeta_{f}", 0.3)
    g.fix("BE", "F1", "G", 1.0)
    g.free("BE", "F2", "G", "g_F2", 0.8)
    g.free("BE", "F3", "G", "g_F3", 0.7)
    g.free("PS", "G", "G", "psi_G", 0.4)
    for v in so:
        g.free("TE", v, v, f"th_{v}", 0.5)
        g.free("NU", v, None, f"nu_{v}", 0.0)
    m2 = sc.Model([g])
    set_nu(m2, bs[0], so)
    rep2 = strip(sc.full_report(m2, bs, ["all"]))
    rep2["model"] = ("F1 =~ p1+p2+p3; F2 =~ q1+q2+q3; F3 =~ r1+r2+r3; G =~ F1+F2+F3; marker scaling at both "
                     "levels; first-order disturbance variances free; no first-order factor covariances")
    m3 = sc.Model([sc.cfa_group(so, fac, marker=True)])
    set_nu(m3, bs[0], so)
    rep3 = strip(sc.full_report(m3, bs, ["all"], robust=False))
    out["b08_second_order"] = {"second_order": rep2, "correlated_first_order_equivalent": {
        "chisq": rep3["chisq"], "df": rep3["df"], "loglik": rep3["loglik"],
        "note": "with three first-order factors the second-order structure is just identified: same fit"}}
    # ---------------- cross-loading
    Xc = load(P["b08_cross_loading"], two)
    bc = sc.blocks_complete([Xc])
    fac2 = {"A": two[:3], "B": two[3:]}
    gc = sc.cfa_group(two, fac2, marker=True)
    gc.free("LY", "a3", "B", "l_B_a3", 0.2)
    mc = sc.Model([gc])
    set_nu(mc, bc[0], two)
    repc = strip(sc.full_report(mc, bc, ["all"]))
    repc["model"] = "A =~ a1+a2+a3; B =~ b1+b2+b3 + a3 (explicit cross-loading); marker scaling"
    mc0 = sc.Model([sc.cfa_group(two, fac2, marker=True)])
    set_nu(mc0, bc[0], two)
    repc0 = strip(sc.full_report(mc0, bc, ["all"], robust=False))
    out["b08_cross_loading"] = {"with_cross_loading": repc,
                                "without_cross_loading": {"chisq": repc0["chisq"], "df": repc0["df"],
                                                          "loglik": repc0["loglik"]},
                                "lr_cross_loading": repc0["chisq"] - repc["chisq"]}
    # ---------------- residual covariance
    Xr = load(P["b08_residual_cov"], two)
    br = sc.blocks_complete([Xr])
    gr = sc.cfa_group(two, fac2, marker=True)
    gr.free("TE", "b2", "a2", "th_a2_b2", 0.1)
    mr = sc.Model([gr])
    set_nu(mr, br[0], two)
    repr_ = strip(sc.full_report(mr, br, ["all"]))
    repr_["model"] = "A =~ a1+a2+a3; B =~ b1+b2+b3; a2 ~~ b2 (explicit residual covariance); marker scaling"
    mr0 = sc.Model([sc.cfa_group(two, fac2, marker=True)])
    set_nu(mr0, br[0], two)
    repr0 = strip(sc.full_report(mr0, br, ["all"], robust=False))
    out["b08_residual_cov"] = {"with_residual_cov": repr_,
                               "without_residual_cov": {"chisq": repr0["chisq"], "df": repr0["df"],
                                                        "loglik": repr0["loglik"]},
                               "lr_residual_cov": repr0["chisq"] - repr_["chisq"]}
    write_json("b06_b08_models.json", out)


if __name__ == "__main__":
    main()
