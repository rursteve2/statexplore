"""C06 latent mediation (parallel + serial) and D04 two-group structural model: oracle-generated datasets + ML refs.

Data are generated here with Python's `random.Random(seed).gauss` (stable across Python versions), values rounded
to 8 decimals, written with LF line endings to tests/fixtures/v170/inputs_oracle/.  The CSV bytes are the reference
input (SHA-256 recorded); the generating values are population values, not finite-sample targets.

Measurement model for every latent variable: three indicators, loadings .8/.7/.6, residual variance .5, marker
scaling (first loading = 1) in the fitted models; intercepts free, latent means 0.
C06 parallel (seed 170601, n = 500): M1 = .5 X + d1, M2 = .4 X + d2, Y = .4 M1 + .3 M2 + .1 X + d3.
C06 serial   (seed 170602, n = 500): M1 = .5 X + d1, M2 = .4 M1 + .2 X + d2, Y = .3 M1 + .4 M2 + .1 X + d3.
  X ~ N(0,1); disturbances d ~ N(0, .6).
D04 (seed 170604, n = 400 per group): Y = beta_g X + d, beta_A = .5, beta_B = .2; X ~ N(0,1), d ~ N(0,.6);
  identical measurement model in both groups.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import semcore as sc  # noqa: E402
from common import INPUTS_ORACLE, provenance, read_csv, numeric_matrix, write_csv_bytes, write_json  # noqa: E402

LOAD = (0.8, 0.7, 0.6)


def indicators(rng, eta):
    return [round(l * eta + math.sqrt(0.5) * rng.gauss(0, 1), 8) for l in LOAD]


def gen_mediation(seed, serial, n=500):
    rng = random.Random(seed)
    rows = [["id", "x1", "x2", "x3", "m1", "m2", "m3", "w1", "w2", "w3", "y1", "y2", "y3"]]
    sd = math.sqrt(0.6)
    for i in range(n):
        X = rng.gauss(0, 1)
        M1 = 0.5 * X + sd * rng.gauss(0, 1)
        if serial:
            M2 = 0.4 * M1 + 0.2 * X + sd * rng.gauss(0, 1)
            Y = 0.3 * M1 + 0.4 * M2 + 0.1 * X + sd * rng.gauss(0, 1)
        else:
            M2 = 0.4 * X + sd * rng.gauss(0, 1)
            Y = 0.4 * M1 + 0.3 * M2 + 0.1 * X + sd * rng.gauss(0, 1)
        rows.append([i + 1] + indicators(rng, X) + indicators(rng, M1) + indicators(rng, M2) + indicators(rng, Y))
    return rows


def gen_groups(seed, n=400):
    rng = random.Random(seed)
    rows = [["id", "group", "x1", "x2", "x3", "y1", "y2", "y3"]]
    sd = math.sqrt(0.6)
    k = 0
    for g, beta in (("A", 0.5), ("B", 0.2)):
        for i in range(n):
            X = rng.gauss(0, 1)
            Y = beta * X + sd * rng.gauss(0, 1)
            k += 1
            rows.append([k, g] + indicators(rng, X) + indicators(rng, Y))
    return rows


def strip(rep):
    rep = dict(rep)
    th, V = rep.pop("_theta"), rep.pop("_V_exp")
    return rep, th, V


def set_nu(model, blocks, ov):
    for gi, b in enumerate(blocks):
        for j, v in enumerate(ov):
            for lab in (f"nu_{v}", f"nu_{v}.g{gi + 1}"):
                if lab in model.labels:
                    model.start[model.labels.index(lab)] = b.ybar[j]


def prod(*labels):
    def f(t, m):
        r = 1.0
        for l in labels:
            r = r * t[m.labels.index(l)]
        return r
    return f


def summ(*funs):
    return lambda t, m: sum(fn(t, m) for fn in funs)


def main():
    INPUTS_ORACLE.mkdir(parents=True, exist_ok=True)
    files = {"c06_parallel": gen_mediation(170601, False), "c06_serial": gen_mediation(170602, True),
             "d04_groups": gen_groups(170604)}
    paths = {}
    for k, rows in files.items():
        paths[k] = write_csv_bytes(INPUTS_ORACLE / f"{k}.csv", rows)
    fac = {"X": ["x1", "x2", "x3"], "M1": ["m1", "m2", "m3"], "M2": ["w1", "w2", "w3"], "Y": ["y1", "y2", "y3"]}
    ov = sum(fac.values(), [])
    out = {"case": "C06", "provenance": provenance(__file__, paths),
           "generator": __doc__,
           "conventions": "ML, likelihood normal (divisor N), marker scaling, intercepts free; delta-method SEs of "
                          "defined effects from the expected-information covariance (lavaan ML default) and from "
                          "the observed information; products of path coefficients on the latent (marker) scale"}
    specs = {
        "parallel": ("c06_parallel", [("M1", "X"), ("M2", "X"), ("Y", "M1"), ("Y", "M2"), ("Y", "X")],
                     {"ind_M1": prod("b_M1_X", "b_Y_M1"), "ind_M2": prod("b_M2_X", "b_Y_M2")}),
        "serial": ("c06_serial", [("M1", "X"), ("M2", "M1"), ("M2", "X"), ("Y", "M1"), ("Y", "M2"), ("Y", "X")],
                   {"ind_M1": prod("b_M1_X", "b_Y_M1"), "ind_M2": prod("b_M2_X", "b_Y_M2"),
                    "ind_serial": prod("b_M1_X", "b_M2_M1", "b_Y_M2")}),
    }
    for name, (fk, regs, defs) in specs.items():
        hdr, rows = read_csv(paths[fk])
        X = numeric_matrix(rows, [hdr.index(v) for v in ov])
        bl = sc.blocks_complete([X])
        for variant, psi_cov in (("lavaan_default", ()), ("with_M1_M2_residual_cov", (("M2", "M1"),))):
            if name == "serial" and psi_cov:
                continue
            m = sc.Model([sc.sem_group(ov, fac, regs, psi_cov=psi_cov)])
            set_nu(m, bl, ov)
            d = dict(defs)
            d["indirect_total"] = summ(*defs.values())
            d["total"] = summ(d["indirect_total"], prod("b_Y_X"))
            rep, th, V = strip(sc.full_report(m, bl, ["all"], robust=False, defined=d))
            rep["model"] = ("; ".join(f"{f} =~ " + " + ".join(i) for f, i in fac.items()) + "; " +
                            "; ".join(f"{y} ~ {x}" for y, x in regs) +
                            ("; M1 ~~ M2 (residual covariance)" if psi_cov else
                             "; endogenous latent residual covariances fixed 0 (lavaan sem() default)"))
            out[f"{name}_{variant}"] = rep
    write_json("c06_latent_mediation.json", out)

    # ---------------------------------------------------------------- D04
    hdr, rows = read_csv(paths["d04_groups"])
    ov2 = ["x1", "x2", "x3", "y1", "y2", "y3"]
    X = numeric_matrix(rows, [hdr.index(v) for v in ov2])
    grp = np.array([r[hdr.index("group")] for r in rows])
    bl = sc.blocks_complete([X[grp == "A"], X[grp == "B"]])
    fac2 = {"X": ["x1", "x2", "x3"], "Y": ["y1", "y2", "y3"]}
    d04 = {"case": "D04", "provenance": provenance(__file__, {"d04_groups": paths["d04_groups"]}),
           "model": "two groups A (reference) / B; X =~ x1+x2+x3; Y =~ y1+y2+y3; Y ~ X; marker scaling; "
                    "loadings equal across groups (metric invariance) so the structural slope is comparable; "
                    "intercepts free per group; latent means fixed 0 (latent means are NOT compared: intercepts "
                    "are not constrained, so latent means are not identified as group differences)"}
    fits = {}
    for variant in ("beta_free", "beta_equal"):
        shared = {f"l_{f}_{it}": f"l_{f}_{it}" for f, items in fac2.items() for it in items[1:]}
        if variant == "beta_equal":
            shared["b_Y_X"] = "b_Y_X"
        m = sc.Model([sc.sem_group(ov2, fac2, [("Y", "X")], gtag=f".g{gi + 1}", shared=shared)
                      for gi in range(2)])
        set_nu(m, bl, ov2)
        rep, th, V = strip(sc.full_report(m, bl, ["A", "B"], robust=False))
        fits[variant] = (rep, th, V, m)
        d04[variant] = rep
    rep, th, V, m = fits["beta_free"]
    i1, i2 = m.labels.index("b_Y_X.g1"), m.labels.index("b_Y_X.g2")
    diff = th[i1] - th[i2]
    for kind, VV in (("expected", V), ("observed", np.linalg.inv(-sc.hessian(m, th, bl)))):
        var = VV[i1, i1] + VV[i2, i2] - 2 * VV[i1, i2]
        w = diff ** 2 / var
        d04[f"wald_beta_equal_{kind}"] = {"beta_A": th[i1], "beta_B": th[i2], "diff": diff, "var_diff": var,
                                          "wald_chisq": w, "df": 1, "pvalue": float(stats.chi2.sf(w, 1))}
    lr = fits["beta_equal"][0]["chisq"] - fits["beta_free"][0]["chisq"]
    d04["lr_beta_equal"] = {"chisq_diff": lr, "df": 1, "pvalue": float(stats.chi2.sf(lr, 1)),
                            "loglik_free": fits["beta_free"][0]["loglik"],
                            "loglik_equal": fits["beta_equal"][0]["loglik"]}
    write_json("d04_group_structural.json", d04)


if __name__ == "__main__":
    main()
