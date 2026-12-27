"""Same defect class at the other published limits: outcome mean 1,000,000 SD (inclusive) and SD 0.0001 / 10,000,000 (inclusive)."""
import sys, json, tempfile
from pathlib import Path
import numpy as np, pandas as pd
from statexplore.core.importers import import_file
from statexplore.analysis.sem import parse
from statexplore.analysis.sem.engine import prepare
model = parse("m ~ x\ny ~ x + m"); out = []
with tempfile.TemporaryDirectory() as td:
    for k in range(5, 12):
        n = 1 + sum(j*j for j in range(-k, k+1)); d = np.zeros(n, dtype=int); d[:2*k+1] = np.arange(-k, k+1)
        r = np.random.default_rng(n); m, x = r.normal(size=(2, n)); d = r.permutation(d)
        for lab, y, inside in (("mean 999,999", d + 999999, True), ("mean 1,000,000", d + 1000000, True), ("mean 1,000,001", d + 1000001, False),
                               ("SD 1e7", d*10**7, True), ("SD 1.0001e7", d*10001000, False), ("SD 1e-4", [f"{v}e-4" for v in d], True), ("SD 0.9999e-4", [f"{v*0.9999:.4f}e-4" for v in d], False)):
            p = Path(td)/"d.csv"; pd.DataFrame(dict(x=x, m=m, y=y)).to_csv(p, index=False)
            pre = prepare(import_file(p), model)[2]; s = next(t for t in pre.scales if t["variable"] == "y")
            out.append((lab, n, s["supported"], inside, repr(s["sd"]), repr(s["mean_in_sd"])))
for lab in dict.fromkeys(o[0] for o in out):
    g = [o for o in out if o[0] == lab]; print(f"{lab:16s} published: {'accepted' if g[0][3] else 'refused '}  accepted n: {[o[1] for o in g if o[2]]}  refused n: {[o[1] for o in g if not o[2]]}")
json.dump(out, open(sys.argv[1], "w"))
