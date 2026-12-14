"""PF110 PILOT campaigns MC-A06-PILOT / MC-A08-PILOT (PROTOCOL.md): the application routes through the R worker.
Usage: python mc_pilot.py <output dir> <a06|a08> [R] [full]  (full: seeds 1606001 / 1608001 + replicate)"""
import csv, math, sys, tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from statexplore.analysis import agreement as AG
from statexplore.analysis.session import RSession
from statexplore.core.importers import import_file
from statexplore.rbridge.worker import RWorker

out = Path(sys.argv[1]); which = sys.argv[2]; R = int(sys.argv[3]) if len(sys.argv) > 3 else 200
full = len(sys.argv) > 4 and sys.argv[4] == "full"
out.mkdir(parents=True, exist_ok=True)
w = RWorker(); w.start(); sess = RSession(w, Path(tempfile.mkdtemp(dir=str(out))))
rows = []
z = 1.959963984540054
for r in range(R):
    rng = np.random.default_rng(((1606001 if full else 160601) if which == "a06" else (1608001 if full else 160801)) + r)
    if which == "a06":
        s = rng.normal(0, 1.5, 40); ro = rng.normal(0, .7, 5); recs = []
        for i in range(40):
            for j in sorted(rng.choice(5, rng.integers(2, 6), replace=False)):
                recs.append({"subject": i + 1, "rater": j + 1, "score": 50 + s[i] + ro[j] + rng.normal(0, 1)})
        truth = 2.25 / 3.74
        key, vars_, opts = "agree_icc_vc", {"score": ["score"], "id": ["subject"], "rater": ["rater"]}, {"boot_b": 200, "seed": 1 + r}
    else:
        recs = []
        for i in range(24):
            b = rng.normal(0, .8)
            for j in range(rng.integers(1, 5)):
                a = rng.normal(50, 5); recs.append({"subject": i + 1, "A": a, "B": a + 1 + b + rng.normal(0, math.sqrt(.98))})
        truth = 1 + z * math.sqrt(1.62)
        key, vars_, opts = "agree_ba_repeated", {"id": ["subject"], "method_a": ["A"], "method_b": ["B"]}, {"future_target": "single", "boot_b": 300, "seed": 1 + r}
    p = out / "d.csv"; pd.DataFrame(recs).to_csv(p, index=False)
    ds = import_file(p)
    for c in ("score", "A", "B"):
        if c in ds.variables:
            ds.set_variable_field(c, "measure", "continuous")
    res, _ = AG.run(sess, ds, key, vars_, opts)
    ag = res.values.get("agreement", {})
    if which == "a06":
        lo, hi = (ag.get("ci") or [None, None])[:2]
    else:
        ci = ag.get("ci") or [[None] * 3, [None] * 3]
        lo, hi = ci[0][2], ci[1][2]
    cov = None if lo is None or hi is None else int(lo <= truth <= hi)
    rows.append([r, res.status.value, ag.get("estimate", ag.get("upper")), lo, hi, cov, ag.get("invalid"), ag.get("singular")])
    if r % 20 == 0:
        print(r, rows[-1], flush=True)
w.stop()
with open(out / f"{'full' if full else 'pilot'}_{which}.csv", "w", newline="") as f:
    cw = csv.writer(f, lineterminator="\n"); cw.writerow(["rep", "status", "estimate", "lo", "hi", "covered", "invalid_boot", "singular"]); cw.writerows(rows)
cv = [x[5] for x in rows if x[5] is not None]
c = sum(cv) / len(cv); se = math.sqrt(.95 * .05 / len(cv))
print(f"{which}: coverage {c:.4f} over {len(cv)} (withheld {R - len(cv)}), MCSE {se:.4f}, z {(c - .95) / se:.2f}")
