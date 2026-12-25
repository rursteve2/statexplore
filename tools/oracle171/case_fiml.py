"""V171-06 / -07 / -08: ML and MLR references with and without missing data (protocol C1-C4)."""
import sys

import numpy as np

import base
import contcore as cc


def case(name, listwise=False):
    Xs = base.load(name)
    if listwise:
        Xs = [X[~np.isnan(X).any(1)] for X in Xs]
    out = {}
    h1, null = cc.h1_all(Xs), {"model": cc.null_model(Xs)}
    null["r"] = cc.solve(null["model"], cc.sc.blocks_fiml(Xs))
    ctl = {}
    for s in cc.STEPS:
        out[s], model, r = cc.report(Xs, s, h1, null)
        ctl[s] = cc.controls(Xs, s, h1, null, out[s], model, r)
    names = list(cc.STEPS)
    out["differences"] = {f"{b}|{a}": cc.difference(out[b], out[a]) for a, b in zip(names[:-1], names[1:])}
    X1 = [np.vstack(Xs)]
    h, n1 = cc.h1_all(X1), {"model": cc.null_model(X1)}
    n1["r"] = cc.solve(n1["model"], cc.sc.blocks_fiml(X1))
    out["single"], model, r = cc.report(X1, "configural", h, n1)
    ctl["single"] = cc.controls(X1, "configural", h, n1, out["single"], model, r)
    out["controls"] = ctl
    out["h1"] = {"grad_max_abs_per_N": [x["grad"] for x in h1], "mu": [x["mu"] for x in h1], "Sigma": [x["S"] for x in h1],
                 "loglik": [x["loglik"] for x in h1]}
    return out


def main(out_dir=None):
    for name, lw in (("missing", False), ("num_fiml", False), ("continuous", False), ("num_fiml", True), ("num_fiml3", False)):
        tag = name + ("_listwise" if lw else "")
        base.write(f"ml_{tag}.json", {"case": tag, "provenance": base.provenance(__file__, [name]), **case(name, lw)},
                   out_dir)


if __name__ == "__main__":
    main(*sys.argv[1:2])
