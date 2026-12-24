"""C05 (paths.csv): exact algebra, OLS and ML path-model references.

m ~ x ; y ~ x + m (intercepts).  x, u, v are orthogonal centred +/-1 contrasts, so the sample slopes are exactly
a = .5, b = .4, direct = .1; indirect a*b = .2, total = .3 (verified in exact rational arithmetic).
ML path model (observed variables, normal likelihood, divisor N): saturated (df = 0) -- fit cannot demonstrate
theoretical validity.  Sobel SE = sqrt(b^2 se_a^2 + a^2 se_b^2); delta-method SE with the full covariance.
"""
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import semcore as sc  # noqa: E402
from common import fixture_dir, provenance, read_csv, write_json  # noqa: E402


def frac_ols(y, X):
    """Exact OLS with intercept via normal equations in Fractions."""
    n = len(y)
    Z = [[Fraction(1)] + list(r) for r in X]
    k = len(Z[0])
    A = [[sum(Z[i][a] * Z[i][b] for i in range(n)) for b in range(k)] for a in range(k)]
    c = [sum(Z[i][a] * y[i] for i in range(n)) for a in range(k)]
    # Gauss-Jordan
    M = [A[i] + [c[i]] for i in range(k)]
    for i in range(k):
        piv = M[i][i]
        M[i] = [v / piv for v in M[i]]
        for j in range(k):
            if j != i:
                f = M[j][i]
                M[j] = [vj - f * vi for vj, vi in zip(M[j], M[i])]
    return [M[i][k] for i in range(k)]


def main():
    path = fixture_dir() / "paths.csv"
    hdr, rows = read_csv(path)
    xs = [Fraction(r[hdr.index("x")]) for r in rows]
    ms = [Fraction(r[hdr.index("m")]) for r in rows]
    ys = [Fraction(r[hdr.index("y")]) for r in rows]
    n = len(rows)
    i_m, a = frac_ols(ms, [[x] for x in xs])
    i_y, c, b = frac_ols(ys, [[x, m] for x, m in zip(xs, ms)])
    _, tot = frac_ols(ys, [[x] for x in xs])
    exact = {"a": a, "b": b, "direct": c, "indirect": a * b, "total_regression_y_on_x": tot,
             "total_c_plus_ab": c + a * b, "intercept_m": i_m, "intercept_y": i_y}
    exact_str = {k: str(v) for k, v in exact.items()}
    assert exact["a"] == Fraction(1, 2) and exact["b"] == Fraction(2, 5) and exact["direct"] == Fraction(1, 10)
    assert exact["indirect"] == Fraction(1, 5) and exact["total_regression_y_on_x"] == Fraction(3, 10)
    # residual variances (exact, divisor n and n-k)
    rm = [mm - i_m - a * x for x, mm in zip(xs, ms)]
    ry = [y - i_y - c * x - b * mm for x, mm, y in zip(xs, ms, ys)]
    ss_m, ss_y = sum(v * v for v in rm), sum(v * v for v in ry)
    sxx = sum((x - sum(xs) / n) ** 2 for x in xs)
    exact_more = {"n": n, "sum_x": str(sum(xs)), "Sxx": str(sxx), "SSres_m": str(ss_m), "SSres_y": str(ss_y),
                  "resvar_m_ML": str(ss_m / n), "resvar_y_ML": str(ss_y / n),
                  "resvar_m_OLS": str(ss_m / (n - 2)), "resvar_y_OLS": str(ss_y / (n - 3))}

    # exact ML (divisor n) squared SEs: se^2(beta_j) = s2_ML / (n * partial variance of predictor j)
    vx = sxx / n
    mb = sum(ms) / n
    vm = sum((mm - mb) ** 2 for mm in ms) / n
    cxm = sum((x - sum(xs) / n) * (mm - mb) for x, mm in zip(xs, ms)) / n
    s2m_ml, s2y_ml = ss_m / n, ss_y / n
    se2 = {"a": s2m_ml / (n * vx), "b": s2y_ml / (n * (vm - cxm * cxm / vx)),
           "c": s2y_ml / (n * (vx - cxm * cxm / vm))}
    se2["sobel_indirect"] = b * b * se2["a"] + a * a * se2["b"]
    exact_more["ml_se_squared_exact"] = {k: str(v) for k, v in se2.items()}

    # ML path model with the generic engine
    D = np.array([[float(r[hdr.index(v)]) for v in ("x", "m", "y")] for r in rows])
    blocks = sc.blocks_complete([D])
    ov = ["x", "m", "y"]
    g = sc.GroupSpec(ov, ov, path_model=True)
    g.free("BE", "m", "x", "a", 0.0)
    g.free("BE", "y", "x", "c", 0.0)
    g.free("BE", "y", "m", "b", 0.0)
    for v in ov:
        g.free("PS", v, v, f"var_{v}", 1.0)
        g.free("AL", v, None, f"int_{v}", 0.0)
    model = sc.Model([g])
    ab = lambda t, m: t[m.labels.index("a")] * t[m.labels.index("b")]
    tot_f = lambda t, m: t[m.labels.index("c")] + t[m.labels.index("a")] * t[m.labels.index("b")]
    rep = sc.full_report(model, blocks, ["all"], mean_params_saturated=False, robust=False,
                         defined={"indirect": ab, "total": tot_f})
    th, V = rep.pop("_theta"), rep.pop("_V_exp")
    ia, ib = model.labels.index("a"), model.labels.index("b")
    sobel = math.sqrt(th[ib] ** 2 * V[ia, ia] + th[ia] ** 2 * V[ib, ib])
    # OLS (n - k) standard errors for comparison (not lavaan's)
    Z1 = np.column_stack([np.ones(n), D[:, 0]])
    Z2 = np.column_stack([np.ones(n), D[:, 0], D[:, 1]])
    s2m = float(ss_m) / (n - 2)
    s2y = float(ss_y) / (n - 3)
    ols_se = {"a": math.sqrt(s2m * np.linalg.inv(Z1.T @ Z1)[1, 1]),
              "c": math.sqrt(s2y * np.linalg.inv(Z2.T @ Z2)[1, 1]),
              "b": math.sqrt(s2y * np.linalg.inv(Z2.T @ Z2)[2, 2])}
    # ML SEs by hand: se(beta) = sqrt(sigma2_ML * [(Z'Z)^-1])
    ml_hand = {"a": math.sqrt(float(ss_m) / n * np.linalg.inv(Z1.T @ Z1)[1, 1]),
               "c": math.sqrt(float(ss_y) / n * np.linalg.inv(Z2.T @ Z2)[1, 1]),
               "b": math.sqrt(float(ss_y) / n * np.linalg.inv(Z2.T @ Z2)[2, 2])}
    out = {"case": "C05", "provenance": provenance(__file__, {"paths": path}),
           "model": "m ~ a*x ; y ~ c*x + b*m ; indirect := a*b ; total := c + a*b (intercepts free; x variance "
                    "free in the oracle -- with lavaan fixed.x=TRUE the x variance/mean are not counted as free "
                    "parameters but the regression estimates and their ML SEs are identical, because the joint "
                    "likelihood factorises into p(m,y|x) p(x) with variation-independent parameters)",
           "exact_rational": exact_str, "exact_float": {k: float(v) for k, v in exact.items()},
           "exact_more": exact_more,
           "algebra_tolerance": 1e-10,
           "ml": rep,
           "ml_npar_lavaan_fixed_x": 3 + 2 + 2,
           "ml_df": rep["df"],
           "sobel_se_indirect_expected": sobel,
           "delta_se_indirect_expected": rep["defined"]["indirect"]["se_expected"],
           "cov_a_b_expected": float(V[ia, ib]),
           "ols_se_n_minus_k": ols_se, "ml_se_by_hand_n_divisor": ml_hand,
           "saturated_caveat": "df = 0: chi-square 0 and perfect fit indices are a consequence of saturation and "
                               "cannot demonstrate theoretical validity"}
    write_json("c05_paths.json", out)


if __name__ == "__main__":
    main()
