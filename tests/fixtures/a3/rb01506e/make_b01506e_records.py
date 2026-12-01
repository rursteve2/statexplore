"""Generate GENUINE schema-0.7 typed records made at fit time by b01506e (ALPHA3-AUD16): McNemar with b = 0 (the matched
OR stored by that build as 0 with status 'ok') and a 3 x 3 repeated-measures ANOVA (Mauchly p from car). Run with
PYTHONPATH pointing at a `git archive b01506e` export of the source (its own r\\library junction). Writes
b01506e_records.json next to this file."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from statexplore.analysis.builders import BY_KEY
from statexplore.analysis.framework import run_analysis
from statexplore.analysis.session import RSession
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.core.typed_result import TYPED_SCHEMA
from statexplore.rbridge.worker import RWorker

assert TYPED_SCHEMA == "sx-typed-result/0.7-provisional", TYPED_SCHEMA
tmp = Path(tempfile.mkdtemp(dir=sys.argv[1] if len(sys.argv) > 1 else None))
w = RWorker()
w.start()
s = RSession(w, tmp / "rs")


def load(df, measures, name):
    p = tmp / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v, m in measures.items():
        if ds.var(v).measure.value != m:
            ds.set_variable_field(v, "measure", m)
    return ds


def mc(b, c, same=10):
    first = ["no"] * c + ["yes"] * b + ["yes"] * same + ["no"] * same
    second = ["yes"] * c + ["no"] * b + ["yes"] * same + ["no"] * same
    return pd.DataFrame({"a": first, "b": second})


rng = np.random.default_rng(1601)
n = 20
cells = [(i, j) for i in range(3) for j in range(3)]
Y = rng.normal(0, 2, (n, 1)) + rng.normal(0, 1, (n, 9)) * np.array([0.5, 1, 1.5, 1, 2, 0.7, 1.2, 0.4, 2.5])
rm = pd.DataFrame({"id": np.repeat(np.arange(n), 9), "A": np.tile([f"a{i}" for i, _ in cells], n),
                   "B": np.tile([f"b{j}" for _, j in cells], n), "y": Y.ravel()})
jobs = {
    "mcnemar_b0_c5": (load(mc(0, 5), {}, "m1.csv"), "mcnemar", {"first": ["a"], "second": ["b"]}, {"event": "yes"}),
    "mcnemar_b0_c1": (load(mc(0, 1), {}, "m2.csv"), "mcnemar", {"first": ["a"], "second": ["b"]}, {"event": "yes"}),
    "rm_3x3": (load(rm, {"y": "continuous"}, "rm.csv"), "anova_rm", {"dependent": ["y"], "id": ["id"], "within": ["A", "B"]}, {}),
}
out = {}
for name, (ds, key, v, o) in jobs.items():
    proj = Project(ds)
    r, _ = run_analysis(s, ds, BY_KEY[key], v, o)
    proj.add_result(r)
    print(name, r.status, r.id in proj.typed)
    out[name] = {"result": r.to_dict(), "typed": proj.typed.get(r.id)}
w.stop()
Path(__file__).with_name("b01506e_records.json").write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
