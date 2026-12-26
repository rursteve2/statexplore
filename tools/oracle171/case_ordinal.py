"""V171-07 / -09 / -10: multigroup ordinal references (protocol C5-C8)."""
import sys

import numpy as np

import base
import ordinal as od

NCAT = {"ordinal": 5, "ordinal_shift": 5, "num_ordinal": 4, "num_ordinal3": 4}


def case(name):
    Xs, nc = base.load(name, int), NCAT[name]
    smp = [od.sample(X, nc) for X in Xs]
    out = {"n_categories": nc}
    for par in ("delta", "theta"):
        steps = [s for s in od.STEPS if s != "residuals" or par == "theta"]
        rep, parts = {}, {}
        for s in steps:
            rep[s], parts[s] = od.report(s, par, smp)
        out[par] = {"steps": rep, "differences": {f"{b}|{a}": od.difference(parts[a], parts[b])
                                                  for a, b in zip(steps[:-1], steps[1:])}}
        if par == "delta":
            out["robust_configural"] = od.robust(smp, parts["configural"])
            wrong, wp = od.report("residuals", "delta", smp)      # control: equal total response variances
            out["control_unit_scales_residual_step"] = {"fit": wrong["fit"], "difference":
                                                        od.difference(parts["intercepts"], wp)}
    rl, pl = od.report("equal_loadings", "delta", smp)
    out["equal_loadings"] = {**rl, "robust": od.robust(smp, pl)}
    hs = [od.sample(X, nc, "hessian") for X in Xs]
    out["control_hessian_nacov_configural"] = {k: v for k, v in od.report("configural", "delta", hs)[0]["fit"].items()
                                               if k in ("chisq", "chisq.scaled", "chisq.scaling.factor")}
    one = [od.sample(np.vstack(Xs), nc)]
    r, p = od.report("configural", "delta", one)
    out["single"] = {**r, "robust": od.robust(one, p)}
    out["sample"] = [{"moments": x["s"], "nacov_diag": np.diag(x["Gamma"]), "score_sums_max_abs": x["score"]} for x in smp]
    return out


def main(out_dir=None):
    for name in NCAT:
        base.write(f"wls_{name}.json", {"case": name, "provenance": base.provenance(__file__, [name]), **case(name)}, out_dir)


if __name__ == "__main__":
    main(*sys.argv[1:2])
