"""Constrained ML / MLR, listwise and FIML, one and two groups (NUMERICAL_PROTOCOL_CONSTRAINTS.md, addition 3). l2 is eliminated:
theta = T(q), gradient T' g, Hessian by complex step of that gradient."""
import sys

import numpy as np
from scipy import optimize

import base
import contcore as cc

sc = cc.sc
# l2 as a function of (l3, m2) and its derivatives; None = l2 stays free (the inequality is inactive)
SUBST = {"nonlinear_equality": (lambda a, b: a * b, lambda a, b: (b, a)),
         "linear_equality": (lambda a, b: a + b - 1, lambda a, b: (1.0, 1.0)),
         "active_bound": (lambda a, b: 1.2 + 0 * a, lambda a, b: (0.0, 0.0)),
         "active_inequality": (lambda a, b: a + 0.3, lambda a, b: (1.0, 0.0)), "inactive_inequality": None}
NAMES = {"l_A_a2": "l2", "l_A_a3": "l3", "l_B_b2": "m2"}


def model(Xs):
    m = cc.step_model(Xs, "configural")
    if len(Xs) == 1:
        for g in m.groups:
            for k in sc.MATS:
                for ij, lab in np.ndenumerate(g.lab[k]):
                    if lab is not None:
                        g.lab[k][ij] = NAMES.get(lab.split(".")[0], lab)
    else:
        for g in m.groups:
            for ij, lab in np.ndenumerate(g.lab["LY"]):
                if lab is not None:
                    g.lab["LY"][ij] = NAMES.get(lab.split(".")[0], lab)
    start = dict(zip(m.labels, m.start))
    out = sc.Model(m.groups)
    old = {}
    for lab, v in start.items():
        old[NAMES.get(lab.split(".")[0], lab)] = v
    out.start = np.array([old[x] for x in out.labels])
    return out


def solve(m, bl, sub):
    i2, i3, im = (m.labels.index(x) for x in ("l2", "l3", "m2"))
    keep = np.array([k for k in range(m.K) if k != i2 or sub is None])
    N = sum(b.n for b in bl)

    def theta(q):
        t = np.zeros(m.K, dtype=q.dtype)
        t[keep] = q
        if sub is not None:
            t[i2] = sub[0](t[i3], t[im])
        return t

    def T(q):
        J = np.zeros((m.K, len(keep)), dtype=q.dtype)
        J[keep, np.arange(len(keep))] = 1
        if sub is not None:
            t = theta(q)
            J[i2, list(keep).index(i3)], J[i2, list(keep).index(im)] = sub[1](t[i3], t[im])
        return J

    grad = lambda q: T(q).T @ sc.gradient(m, theta(q), bl)  # noqa: E731
    r = optimize.minimize(lambda q: -sc.loglik(m, theta(q), bl) / N, m.start[keep], jac=lambda q: -np.real(grad(q)) / N,
                          method="BFGS", options={"gtol": 1e-8, "maxiter": 5000})
    q = r.x
    for _ in range(50):
        g = np.real(grad(q))
        if np.max(np.abs(g)) / N < 1e-13:
            break
        H = np.array([np.imag(grad(q + 1e-30j * e)) / 1e-30 for e in np.eye(len(q))])
        q = q - np.linalg.solve((H + H.T) / 2, g)
    return theta(q), T(q), float(np.max(np.abs(np.real(grad(q))))) / N


def case(name, two, listwise):
    Xs = base.load(name)
    if listwise:
        Xs = [X[~np.isnan(X).any(1)] for X in Xs]
    Xs = Xs if two else [np.vstack(Xs)]
    m, bl, h1 = model(Xs), sc.blocks_fiml(Xs), cc.h1_all(Xs)
    G, l1, out = len(Xs), sum(h["loglik"] for h in h1), {}
    tr1 = sum(float(np.trace(np.linalg.solve(h["A"], h["J"]))) for h in h1)
    for k, sub in SUBST.items():
        t, Z, g = solve(m, bl, sub)
        H, s = -sc.hessian(m, t, bl), sc.casewise_scores(m, t, bl)
        B = s.T @ s
        M = Z @ np.linalg.solve(Z.T @ H @ Z, Z.T)
        se, rob = np.sqrt(np.clip(np.diag(M), 0, None)), np.sqrt(np.clip(np.diag(M @ B @ M), 0, None))
        df = G * 27 - m.K + (1 if k.endswith("_equality") else 0)
        T = 2 * (l1 - sc.loglik(m, t, bl))
        c = (tr1 - float(np.trace(M @ B))) / df
        rows = []
        for i, lab in enumerate(m.labels):
            for cell in sc.describe_params(m, base.GROUPS if two else None)[lab]:
                w = cell["lavaan"].split(" ")
                rows.append({"lhs": w[0], "op": w[1], "rhs": w[2] if len(w) > 2 else "", "group": cell["group"], "est": t[i],
                             "se_ml": se[i], "se_mlr": rob[i]})
        out[k] = {"grad_max_abs_per_N": g, "loglik": sc.loglik(m, t, bl), "df": df, "chisq": T, "pvalue": cc.sf(T, df),
                  "chisq.scaling.factor": c, "chisq.scaled": T / c, "pvalue.scaled": cc.sf(T / c, df), "params": rows}
    free = {p["lhs"] + p["rhs"] + str(p["group"]): p["est"] for p in out["inactive_inequality"]["params"] if p["op"] == "=~"}
    a2, a3 = (next(v for k, v in free.items() if x in k) for x in ("a2", "a3"))
    out["constraints_bind"] = {"active_bound": a2 < 1.2, "active_inequality": a2 < a3 + 0.3, "inactive_inequality": a3 > a2 - 5}
    return out


def main(out_dir=None):
    base.write("ml_constraints_fiml.json", {
        "provenance": {**base.provenance(__file__, ["continuous", "num_fiml"])},
        "listwise_1": case("continuous", False, True), "fiml_1": case("num_fiml", False, False),
        "fiml_2": case("num_fiml", True, False)}, out_dir)


if __name__ == "__main__":
    main(*sys.argv[1:2])
