"""PF108 addendum 1 (append-only): ord5b, a 5-category ordinal case WITHOUT empty bivariate cells.

Reason: in the committed case ord5 (n = 4000, outer thresholds +-1.5 shifted by up to .3) one bivariate corner cell is
empty, so the binding rule (CONTRACTS R06: empty cells refused, no continuity correction) refuses it; ord5 stays as a
second sparse-cell adversarial. ord5b uses milder thresholds and n = 6000 and asserts that every bivariate cell is
non-empty before writing. Expected values from tests/v160_rel_oracle.py only -> expected_add1.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE))
import generate as G  # noqa: E402


def main() -> None:
    lam = np.array([.7, .6, .65, .7, .55, .6])
    taus = [np.array([-1.2, -.4, .4, 1.2]) + d for d in (0, .1, -.1, .05, -.05, .15)]
    X = G.ordinal_data(lam, taus, 6000, 108106)
    for i in range(6):
        for j in range(i + 1, 6):
            t = np.zeros((5, 5))
            for a, b in zip(X[:, i].astype(int), X[:, j].astype(int)):
                t[a - 1, b - 1] += 1
            assert (t > 0).all(), (i, j)
    X = G.write_csv("ord5b", X, [f"r{j + 1}" for j in range(6)], ints=True)
    c = G.ordinal_case(X, [5] * 6)
    c["population_green_yang"] = G.gy_population(lam, taus)
    out = {"cases": {"ord5b": c}}
    (HERE / "expected_add1.json").write_bytes((json.dumps(out, indent=1, sort_keys=True) + "\n").encode("ascii"))


if __name__ == "__main__":
    main()
