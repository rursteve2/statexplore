"""Genuine schema-0.5 repeated-measures / mixed typed records made at fit time by a82cda5 (ALPHA3-AUD18-02). Run with
PYTHONPATH pointing at a `git archive a82cda5` export (its own r\\library junction). Writes a82_rm_records.json."""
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

assert TYPED_SCHEMA == "sx-typed-result/0.5-provisional", TYPED_SCHEMA
tmp = Path(tempfile.mkdtemp(dir=sys.argv[1] if len(sys.argv) > 1 else None))
w = RWorker()
w.start()
s = RSession(w, tmp / "rs")
rng = np.random.default_rng(1802)
long = pd.DataFrame({"id": np.repeat(np.arange(16), 3), "t": np.tile(["c1", "c2", "c3"], 16),
                     "grp": np.repeat(np.where(np.arange(16) < 8, "p", "q"), 3)})
long["y"] = np.repeat(rng.normal(0, 2, 16), 3) + np.tile([0.0, 0.6, 1.1], 16) + rng.normal(0, 1, 48)
p = tmp / "long.csv"
long.to_csv(p, index=False)
ds = import_file(p)
if ds.var("y").measure.value != "continuous":
    ds.set_variable_field("y", "measure", "continuous")
jobs = {"anova_rm": ("anova_rm", {"dependent": ["y"], "id": ["id"], "within": ["t"]}),
        "anova_mixed": ("anova_mixed", {"dependent": ["y"], "id": ["id"], "within": ["t"], "between": ["grp"]})}
out = {}
for name, (key, v) in jobs.items():
    proj = Project(ds)
    r, _ = run_analysis(s, ds, BY_KEY[key], v, {})
    proj.add_result(r)
    print(name, r.status, r.id in proj.typed)
    out[name] = {"result": r.to_dict(), "typed": proj.typed.get(r.id)}
w.stop()
Path(__file__).with_name("a82_rm_records.json").write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
