"""PF116 addendum 2 (append-only, 2026-12-15): as expected_addendum.py, but the curve / derivative gradients use
5-point central stencils (h = 1e-4 for d/dt and d/dbeta): the nested 2-point differences (h = 1e-5 inside h = 1e-6) of
addendum 1 lost ~3 significant digits for the SSlogis derivative at t = 12 (0.2 % SE error, found against the app's
analytic gradient and confirmed by an independent 5-point stencil). Writes expected_oracle_addendum2.json.

Original addendum 1 docstring: PF116 addendum (append-only, 2026-12-15): fixed-curve / derivative SEs of the nonlinear cases with the
Lindstrom-Bates covariance of the fixed parameters (the LME-step (J'V^-1J)^-1 with J evaluated at the random-effect
modes, as nlme reports). expected.py computed these SEs with J at the population curve (random effects 0), which is not
the covariance nlme / the LB oracle report (curve SE 0.12434 vs the R0 SE 0.12392 at t = 0, where f = R0 exactly).
Writes expected_oracle_addendum.json; the original entries stay unchanged and are not used for curve SEs."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import v160_long_oracle as O  # noqa: E402

CASES = {"N1_asymp_ml": ("asymp.csv", "SSasymp", "height", "day", "plant", [20, 5, -0.7, 0.7, -0.2], (0.0, 4.0, 8.0)),
         "N2_logis_ml": ("logis.csv", "SSlogis", "size", "day", "unit", [30, 6, 1.5, 1.1, 0.0], (2.0, 6.0, 12.0))}


def d5(fn, x, h=1e-4):
    return (-fn(x + 2 * h) + 8 * fn(x + h) - 8 * fn(x - h) + fn(x - 2 * h)) / (12 * h)


def main():
    out = {}
    for k, (file, model, y, t, s, start, times) in CASES.items():
        d = pd.read_csv(HERE / file)
        lb = O.LindstromBates(model, d[y], d[t], d[s].astype(str))
        r = lb.fit(start[:3], d=math.exp(2 * (start[3] - start[4])))
        b, V = np.asarray(r["beta"], float), lb.Phi
        f = O.asymp if model == "SSasymp" else O.logis
        e = {"vcov": V.tolist(), "curve": {}, "derivative": {}}
        for x in times:
            fb = lambda bb, x=x: float(f(np.array([x]), *bb)[0])  # noqa: E731
            db = lambda bb, x=x: d5(lambda u: float(f(np.array([u]), *bb)[0]), x)  # noqa: E731
            for key, fn in (("curve", fb), ("derivative", db)):
                g = np.array([d5(lambda v, i=i: fn(np.where(np.arange(3) == i, v, b)), b[i]) for i in range(3)])
                e[key][f"t={float(x)!r}"] = {"estimate": fn(b), "se": float(math.sqrt(g @ V @ g))}
        out[k] = e
    (HERE / "expected_oracle_addendum2.json").write_bytes(json.dumps(out, indent=1, sort_keys=True).encode() + b"\n")


if __name__ == "__main__":
    main()
