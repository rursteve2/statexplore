"""WLSMV models with explicit constraints (docs/v1.7.1/NUMERICAL_PROTOCOL_CONSTRAINTS.md): marker scaling, one group."""
import sys

import numpy as np
from scipy import optimize

import base
import ordinal as od

# free loadings (l2, l3, m2, m3) from the remaining parameters after substitution of the equality / active constraint
MODELS = {"nonlinear_equality": ("l2 == l3*m2", lambda q: (q[0] * q[1], q[0], q[1], q[2])),
          "linear_equality": ("l2 == l3 + m2 - 1", lambda q: (q[0] + q[1] - 1, q[0], q[1], q[2])),
          "active_bound": ("l2 > 1.2", lambda q: (1.2, q[0], q[1], q[2])),
          "active_inequality": ("l2 > l3 + 0.3", lambda q: (q[0] + 0.3, q[0], q[1], q[2])),
          "inactive_inequality": ("l3 > l2 - 5", lambda q: (q[3], q[0], q[1], q[2]))}
HOLDS = {"active_bound": lambda l: l[0] > 1.2, "active_inequality": lambda l: l[0] > l[1] + 0.3,
         "inactive_inequality": lambda l: l[1] > l[0] - 5}


def solve(s, sub, k):
    nt = s["nth"]
    r, w = s["s"][nt:], 1 / np.diag(s["Gamma"])[nt:]
    i, j = s["pairs"].T

    def parts(x):
        l2, l3, m2, m3 = sub(x[3:])
        L = np.zeros((6, 2), dtype=np.asarray(x).dtype)
        L[:3, 0], L[3:, 1] = (1, l2, l3), (1, m2, m3)
        return (L @ np.array([[x[0], x[2]], [x[2], x[1]]]) @ L.T)[i, j], (l2, l3, m2, m3)

    def jac(x):
        return np.array([np.imag(parts(x + 1e-30j * e)[0]) / 1e-30 for e in np.eye(len(x))]).T

    x = optimize.least_squares(lambda x: np.sqrt(w) * (parts(x)[0] - r), np.r_[0.6, 0.6, 0.3, np.full(k, 0.8)],
                               jac=lambda x: np.sqrt(w)[:, None] * jac(x), method="lm", xtol=1e-15, ftol=1e-15, gtol=1e-15).x
    e = r - parts(x)[0]
    return x, parts(x)[1], float(np.sum(w * e * e)), float(np.max(np.abs(jac(x).T @ (w * e)))) / s["n"]


def solve_ml(S, n, sub, k):
    """ML of the same models: x = (psi_A, psi_B, psi_AB, loadings after substitution, six residual variances)."""
    ld = np.linalg.slogdet(S)[1]

    def sigma(x):
        l2, l3, m2, m3 = sub(x[3:3 + k])
        L = np.zeros((6, 2), dtype=x.dtype)
        L[:3, 0], L[3:, 1] = (1, l2, l3), (1, m2, m3)
        return L @ np.array([[x[0], x[2]], [x[2], x[1]]]) @ L.T + np.diag(x[3 + k:]), (l2, l3, m2, m3)

    def grad(x):                                 # dF = tr((Si - Si S Si) dSigma), dSigma by complex step
        Si = np.linalg.inv(sigma(x)[0])
        W = Si - Si @ S @ Si
        return np.array([np.sum(W * np.imag(sigma(x + 1e-30j * e)[0]) / 1e-30) for e in np.eye(len(x))])

    def F(x):
        A = sigma(x)[0]
        sg, d = np.linalg.slogdet(A)
        return d + np.trace(np.linalg.solve(A, S)) - ld - 6 if sg > 0 else np.inf

    x = optimize.minimize(F, np.r_[0.6, 0.6, 0.3, np.full(k, 0.8), np.full(6, 0.5)], jac=grad, method="BFGS",
                          options={"gtol": 1e-9}).x
    for _ in range(20):                          # Newton with central differences of the analytic gradient
        H = np.array([(grad(x + 1e-5 * e) - grad(x - 1e-5 * e)) / 2e-5 for e in np.eye(len(x))])
        x = x - np.linalg.solve((H + H.T) / 2, grad(x))
        if np.max(np.abs(grad(x))) < 1e-14:
            break
    return x, sigma(x)[1], float(F(x)), float(np.max(np.abs(grad(x))))


def main(out_dir=None):
    s = od.sample(np.vstack(base.load("num_ordinal", int)), 4)
    free = solve(s, MODELS["inactive_inequality"][1], 4)
    out = {"case": "constraints", "provenance": base.provenance(__file__, ["num_ordinal"]), "N": s["n"], "models": {}}
    for name, (text, sub) in MODELS.items():
        x, load, F, g = solve(s, sub, 4 if name == "inactive_inequality" else 3)
        out["models"][name] = {
            "constraint": text, "holds_at_the_unconstrained_solution": bool(HOLDS[name](free[1])) if name in HOLDS else None,
            "loadings": dict(zip(("a2", "a3", "b2", "b3"), load)), "psi": {"A~~A": x[0], "B~~B": x[1], "A~~B": x[2]},
            "chisq": (s["n"] - 1) * F, "grad_max_abs_per_N": g}
    base.write("wls_constraints.json", out, out_dir)
    X = np.vstack(base.load("continuous"))
    S, n = np.cov(X.T, bias=True), len(X)
    ml = {"case": "constraints_ml", "provenance": base.provenance(__file__, ["continuous"]), "N": n, "models": {}}
    free = solve_ml(S, n, MODELS["inactive_inequality"][1], 4)
    for name, (text, sub) in MODELS.items():
        x, load, F, g = solve_ml(S, n, sub, 4 if name == "inactive_inequality" else 3)
        ml["models"][name] = {
            "constraint": text, "holds_at_the_unconstrained_solution": bool(HOLDS[name](free[1])) if name in HOLDS else None,
            "loadings": dict(zip(("a2", "a3", "b2", "b3"), load)), "psi": {"A~~A": x[0], "B~~B": x[1], "A~~B": x[2]},
            "chisq": n * F, "grad_max_abs_per_N": g}
    base.write("ml_constraints.json", ml, out_dir)


if __name__ == "__main__":
    main(*sys.argv[1:2])
