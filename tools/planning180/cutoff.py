"""AUD171-001 on Windows: predictor mean at exactly +/-1999, 2000, 2001 sample SDs (SD exactly 1). Preflight only."""
import sys, json, itertools, tempfile, platform
from pathlib import Path
import numpy as np, pandas as pd
import statexplore
from statexplore.core.importers import import_file
from statexplore.analysis.sem import parse
from statexplore.analysis.sem.engine import prepare
print("python", platform.python_version(), platform.system(), "numpy", np.__version__, "pandas", pd.__version__, "frozen", getattr(sys, "frozen", False), statexplore.__version__)
base = parse("m ~ x\ny ~ x + m")
rows = []
with tempfile.TemporaryDirectory() as td:
    for k in range(5, 12):
        n = 1 + sum(j*j for j in range(-k, k+1))
        d = np.zeros(n, dtype=int); d[:2*k+1] = np.arange(-k, k+1)
        assert d.sum() == 0 and d @ d == n - 1
        r = np.random.default_rng(n); m, y = r.normal(size=(2, n))
        for c, design in itertools.product((-2001, -2000, -1999, 1999, 2000, 2001), ("one", "fiml", "group")):
            df = pd.DataFrame(dict(x=d + c, m=m, y=y)); model = base
            if design == "fiml":
                df.loc[df.index % 7 == 3, "y"] = np.nan; model = base.with_options(missing="fiml")
            if design == "group":
                df = pd.concat([df.assign(g="A"), df.assign(g="B")], ignore_index=True); model = base.with_options(group="g")
            p = Path(td) / "d.csv"; df.to_csv(p, index=False)
            pre = prepare(import_file(p), model)[2]
            s = [t for t in pre.scales if t["variable"] == "x"]
            ids = sorted({i.rid for i in pre.issues if i.severity == "block"}) if pre.issues and hasattr(pre.issues[0], "severity") else []
            rows.append(dict(n=n, mean=c, design=design, computed=[repr(t["mean_in_sd"]) for t in s], blocked=bool(pre.blocked), expected=abs(c) >= 2000, ids=ids))
bad = [r for r in rows if r["blocked"] != r["expected"]]
print(len(rows), "cases;", len(bad), "differ from the published rule")
for c in (-2001, -2000, -1999, 1999, 2000, 2001):
    print(c, {d: sorted(r["n"] for r in rows if r["mean"] == c and r["design"] == d and not r["blocked"]) for d in ("one", "fiml", "group")}, "<- n that proceed")
json.dump(rows, open(sys.argv[1], "w"), indent=0)
