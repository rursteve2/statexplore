"""Makes stored_v171_chisq.json with the UNMODIFIED source of v1.7.1 (build ce067660; it refuses any other version):

    python make_cr1.py <output folder>      (PYTHONPATH = src of v1.7.1; one fit takes about three minutes there)

Synthetic data of tests/test_v180_fix_sem.py (two_groups). Contracts as v1.7.1 stored them, without the case rows:
cr1 (chi-square 0.0005 too high, interpretable), right (same model, predictor at zero), withheld (groups of unequal size, FIML,
predictor away from zero: the right solution was called not interpretable), invariance and nested (records without the
log-likelihood of the unrestricted model)."""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statexplore

assert statexplore.__version__ == "1.7.1"
from statexplore.analysis.sem import SemOptions, parse  # noqa: E402
from statexplore.analysis.sem import engine as E  # noqa: E402
from statexplore.analysis.sem import invariance as I  # noqa: E402
from statexplore.analysis.sem import nested as N  # noqa: E402
from statexplore.analysis.session import RSession  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.rbridge.worker import RWorker  # noqa: E402

os.chdir(sys.argv[1])
MODEL = "F =~ y1 + y2 + y3 + y4\nF ~ x\n"
EQUAL = ("loadings", "intercepts", "regressions")


def data(mean_b, rows_b=300):
    r = np.random.default_rng(7105)
    rows = []
    for g, name in enumerate("AB"):
        x = r.normal(size=300)
        f = (0.5 + 0.2 * g) * x + r.normal(size=300) + 0.3 * g
        rows.append(pd.DataFrame({"group": name, "x": x, **{
            f"y{i + 1}": [1.0, 0.8, 1.2, 0.9][i] * f + [0.7, 0.8, 0.6, 0.9][i] * r.normal(size=300) + i for i in range(4)}}))
    d = pd.concat(rows, ignore_index=True)
    d.loc[r.choice(len(d), 70, replace=False), "y4"] = np.nan
    d["x"] += np.where(d["group"] == "B", mean_b, 0.0) * d["x"].std()
    return d.iloc[:300 + rows_b]


def record(res, name="sem"):
    c = json.loads(json.dumps(res.values[name], default=str))
    (c.get("sample") or {}).pop("case_rows", None)
    return {"kind": res.kind, "status": res.status.value, "messages": list(res.messages), name: c}


w = RWorker()
out = {}
try:
    s = RSession(w, "r")

    def fit(d, equal=EQUAL, syntax=MODEL):
        d.to_csv("d.csv", index=False)
        ds = import_file("d.csv")
        return E.fit(s, ds, parse(syntax, SemOptions(missing="fiml", group="group", group_equal=equal)))[0], ds

    out["right"] = record(fit(data(0))[0])
    out["cr1"] = record(fit(data(1900))[0])
    d = data(0, 100)
    d["x"] += 400.0
    out["withheld"] = record(fit(d, ("loadings",))[0])
    loose, ds = fit(data(0), ("loadings",))
    tight, ds = fit(data(0), ("loadings", "intercepts"))
    out["nested"] = record(N.compare(s, ds, tight, loose)[0], "sem_nested")
    cfa = "F =~ y1 + y2 + y3 + y4\n"
    out["invariance"] = record(I.run(s, ds, parse(cfa, SemOptions(missing="fiml", group="group")), I.InvarianceSpec()), "sem_invariance")
finally:
    w.stop()
for k, r in out.items():
    c = next(v for n, v in r.items() if n.startswith("sem"))
    m = ((c.get("blocks") or {}).get("fit_full") or {}).get("measures") or {}
    print(k, r["status"], c["state"], (c.get("admissibility") or {}).get("interpretable"), m.get("chisq"), m and 2 * (m["unrestricted.logl"] - m["logl"]))
Path("stored_v171_chisq.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
