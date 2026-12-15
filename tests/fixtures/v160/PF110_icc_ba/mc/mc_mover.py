"""PF110 MC-A08-MOVER (PROTOCOL.md amendment 2): the application route agree_ba_repeated (true_varies, interval mover)
through the R worker on the MC-A08-FULL design (data generation copied verbatim from mc_pilot.py, seeds 1608001 + r).
Usage: python mc_mover.py <output dir> [R]   (resumable: replicates already in <output dir>/full_a08_mover.csv are
skipped; one row is appended and flushed per replicate; one R worker)."""
import csv, math, sys, tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from statexplore.analysis import agreement as AG
from statexplore.analysis.session import RSession
from statexplore.core.importers import import_file
from statexplore.rbridge.worker import RWorker

out = Path(sys.argv[1]); R = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
out.mkdir(parents=True, exist_ok=True)
csvp = out / "full_a08_mover.csv"
HEAD = ["rep", "status", "upper", "upper_lo", "upper_hi", "upper_cov", "lower", "lower_lo", "lower_hi", "lower_cov",
        "bias", "bias_lo", "bias_hi", "bias_cov", "interval_method", "flags"]
done = set()
if csvp.exists():
    with open(csvp, newline="") as f:
        done = {int(r["rep"]) for r in csv.DictReader(f)}
else:
    with open(csvp, "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerow(HEAD)
z = 1.959963984540054
tu, tl = 1 + z * math.sqrt(1.62), 1 - z * math.sqrt(1.62)
w = RWorker(); w.start(); sess = RSession(w, Path(tempfile.mkdtemp(dir=str(out))))
for r in range(R):
    if r in done:
        continue
    rng = np.random.default_rng(1608001 + r)
    recs = []
    for i in range(24):
        b = rng.normal(0, .8)
        for j in range(rng.integers(1, 5)):
            a = rng.normal(50, 5); recs.append({"subject": i + 1, "A": a, "B": a + 1 + b + rng.normal(0, math.sqrt(.98))})
    p = out / "d.csv"; pd.DataFrame(recs).to_csv(p, index=False)
    ds = import_file(p)
    for c in ("A", "B"):
        ds.set_variable_field(c, "measure", "continuous")
    res, _ = AG.run(sess, ds, "agree_ba_repeated", {"id": ["subject"], "method_a": ["A"], "method_b": ["B"]},
                    {"method": "true_varies", "paired": True, "future_target": "single", "interval": "mover",
                     "loa_level": 0.95, "conf": 0.95})
    ag = res.values.get("agreement", {})
    ci = ag.get("ci") or [[None] * 3, [None] * 3]

    def cov(j, truth):
        lo, hi = ci[0][j], ci[1][j]
        return (lo, hi, None if lo is None or hi is None else int(lo <= truth <= hi))
    row = [r, res.status.value, ag.get("upper"), *cov(2, tu), ag.get("lower"), *cov(1, tl), ag.get("bias"), *cov(0, 1.0),
           ag.get("interval_method"), ";".join(res.values.get("agreement_flags") or [])]
    with open(csvp, "a", newline="") as f:
        csv.writer(f, lineterminator="\n").writerow(row)
    if r % 50 == 0:
        print(r, row, flush=True)
w.stop()
with open(csvp, newline="") as f:
    rows = list(csv.DictReader(f))
assert sorted(int(x["rep"]) for x in rows) == list(range(R)), "incomplete or duplicated replicates"
se = lambda k: math.sqrt(.95 * .05 / k)
verdict = []
for q in ("upper", "lower", "bias"):
    cv = [int(x[q + "_cov"]) for x in rows if x[q + "_cov"] not in ("", "None")]
    c = sum(cv) / len(cv); zc = (c - .95) / se(len(cv))
    below = sum(1 for x in rows if x[q + "_cov"] == "0" and float(x[q + "_hi"]) < {"upper": tu, "lower": tl, "bias": 1.0}[q])
    print(f"{q}: coverage {c:.4f} over {len(cv)} (withheld {R - len(cv)}), MCSE {se(len(cv)):.4f}, z {zc:.2f}, "
          f"misses with interval below truth {below}, above {len(cv) - sum(cv) - below}")
    if q != "bias":
        verdict.append(abs(zc) <= 3 and (R - len(cv)) <= 0.05 * R)
print("MC-A08-MOVER:", "PASS" if all(verdict) else "FAIL")
