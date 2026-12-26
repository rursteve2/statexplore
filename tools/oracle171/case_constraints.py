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


if __name__ == "__main__":
    main(*sys.argv[1:2])
