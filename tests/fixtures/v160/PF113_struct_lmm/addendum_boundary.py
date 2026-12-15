"""PF113 addendum (append-only): an exact boundary dataset. Within every group the residual noise and x are centred,
so the between-group mean structure is fully explained by the intercept: the (RE)ML group variance is exactly 0.
Writes boundary.csv and expected_boundary.json (lmm_oracle.py; no statexplore import)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from lmm_oracle import LMM, Block  # noqa: E402

rng = np.random.default_rng(113002)
rows = []
for g in range(8):
    x = rng.normal(size=10); x -= x.mean()
    e = rng.normal(size=10); e -= e.mean()
    for xi, ei in zip(x, e):
        rows.append(dict(g=g + 1, x=round(float(xi), 10), y=round(0.2 + 0.4 * float(xi) + float(ei), 10)))
d = pd.DataFrame(rows)
(HERE / "boundary.csv").write_bytes(d.to_csv(index=False, lineterminator="\n").encode())
X = np.column_stack([np.ones(len(d)), d.x])
m = LMM(d.y.to_numpy(), X, [Block(d.g.astype(str).to_numpy(), np.ones((len(d), 1)))])
f = m.fit(True)
out = {"boundary_reml": {"beta": f["beta"].tolist(), "theta": f["theta"].tolist(), "G": [g.tolist() for g in f["G"]],
                         "sigma2": f["sigma2"], "logLik": f["logLik"], "n": m.n}}
(HERE / "expected_boundary.json").write_bytes((json.dumps(out, indent=1) + "\n").encode())
