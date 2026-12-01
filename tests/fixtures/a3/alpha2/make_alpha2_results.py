"""Generate GENUINE v1.4.0-alpha.2 results for the historical typed-record readers (ALPHA3-AUD10-02 / -03).

Run with PYTHONPATH pointing at a `git archive v1.4.0-alpha.2` export of the source (its own r\\library junction),
never at the current tree: the output must be what alpha.2 itself produced. Writes alpha2_results.json next to this
file (AnalysisResult.to_dict() of every result, keyed by a case name)."""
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
from statexplore.rbridge.worker import RWorker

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


rng = np.random.default_rng(2026)
n = 60
d = pd.DataFrame({"g": rng.choice(["g1", "g2", "g3"], n), "a": rng.choice(["a1", "a2"], n), "b": rng.choice(["b1", "b2"], n),
                  "x": rng.normal(0, 1, n)})
d["y"] = 1 + 0.5 * d.x + (d.g == "g2") * 0.7 + (d.a == "a2") * 0.4 + rng.normal(0, 1, n)
ds = load(d, {"y": "continuous", "x": "continuous"}, "main.csv")
subj = rng.normal(0, 1, 20)
long = pd.DataFrame({"id": np.repeat(np.arange(20), 3), "cond": np.tile(["c1", "c2", "c3"], 20),
                     "grp": np.repeat(np.where(np.arange(20) < 10, "p", "q"), 3)})
long["y"] = np.repeat(subj, 3) + np.tile([0.0, 0.4, 0.9], 20) + rng.normal(0, 1, 60)
dl = load(long, {"y": "continuous"}, "long.csv")
small = load(pd.DataFrame({"y": [1.0, 2.5, 3.0], "g": ["u", "u", "v"]}), {"y": "continuous"}, "small.csv")
jobs = {
    "anova_oneway_holm": (ds, "anova_oneway", {"dependent": ["y"], "factors": ["g"]}, {}),
    "anova_oneway_tukey": (ds, "anova_oneway", {"dependent": ["y"], "factors": ["g"]}, {"adjust": "tukey"}),
    "anova_welch": (ds, "anova_welch", {"dependent": ["y"], "factor": ["g"]}, {}),
    "anova_factorial": (ds, "anova_factorial", {"dependent": ["y"], "factors": ["a", "b"]}, {}),
    "ancova": (ds, "ancova", {"dependent": ["y"], "factors": ["g"], "covariates": ["x"]}, {}),
    "anova_rm": (dl, "anova_rm", {"dependent": ["y"], "id": ["id"], "within": ["cond"]}, {}),
    "anova_mixed": (dl, "anova_mixed", {"dependent": ["y"], "id": ["id"], "within": ["cond"], "between": ["grp"]}, {}),
    "t_independent_df1": (small, "t_independent", {"dependent": ["y"], "group": ["g"]}, {}),
}
out = {}
for name, (dsx, key, v, o) in jobs.items():
    r, _ = run_analysis(s, dsx, BY_KEY[key], v, o)
    print(name, r.status, r.messages[:1])
    out[name] = r.to_dict()
w.stop()
Path(__file__).with_name("alpha2_results.json").write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
