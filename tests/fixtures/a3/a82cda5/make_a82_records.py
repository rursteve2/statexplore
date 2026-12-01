"""Generate GENUINE schema-0.5 typed records (ALPHA3-AUD12-02): run with PYTHONPATH pointing at a `git archive a82cda5`
export of the source (its own r\\library junction), never at the current tree. Writes a82_records.json next to this file:
{case: {"result": AnalysisResult.to_dict(), "typed": the record stored at fit time}}."""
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


def load(df, measures, name):
    p = tmp / name
    df.to_csv(p, index=False)
    ds = import_file(p)
    for v, m in measures.items():
        if ds.var(v).measure.value != m:
            ds.set_variable_field(v, "measure", m)
    return ds


rng = np.random.default_rng(1205)
n = 60
d = pd.DataFrame({"x": rng.normal(0, 1, n), "m": rng.choice(["p", "q", "r"], n), "g": rng.choice(["a", "b", "c"], n)})
d["y"] = 1 + 0.5 * d.x + (d.m == "r") * d.x + rng.normal(0, 1, n)
d["perfect"] = 4 - 2 * d.x
ds = load(d, {"x": "continuous", "y": "continuous", "perfect": "continuous"}, "d.csv")
jobs = {
    "lm_two_way": ("lm", {"dependent": ["y"], "predictors": ["x", "m"]}, {"interactions": "two_way"}),
    "lm_predict_at": ("lm", {"dependent": ["y"], "predictors": ["x"]}, {"predict_at": "x = -1, 0, 2"}),
    "cor_perfect": ("cor_pair", {"x": ["x"], "y": ["perfect"]}, {}),
    "cor_plain": ("cor_pair", {"x": ["x"], "y": ["y"]}, {}),
    "anova_oneway": ("anova_oneway", {"dependent": ["y"], "factors": ["g"]}, {}),
    "lm_plain": ("lm", {"dependent": ["y"], "predictors": ["x", "m"]}, {}),
}
proj = Project(ds)
out = {}
for name, (key, v, o) in jobs.items():
    r, _ = run_analysis(s, ds, BY_KEY[key], v, o)
    proj.add_result(r)
    print(name, r.status, r.id in proj.typed)
    out[name] = {"result": r.to_dict(), "typed": proj.typed.get(r.id)}
w.stop()
Path(__file__).with_name("a82_records.json").write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
