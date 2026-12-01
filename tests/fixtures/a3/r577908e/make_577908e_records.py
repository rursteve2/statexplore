"""Generate GENUINE schema-0.6 typed records (ALPHA3-AUD15-03): run with PYTHONPATH pointing at a `git archive 577908e`
export of the source (its own r\\library junction), never at the current tree. Writes r577908e_records.json next to this file:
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

assert TYPED_SCHEMA == "sx-typed-result/0.6-provisional", TYPED_SCHEMA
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
d["cnt"] = rng.poisson(np.exp(0.3 + 0.4 * d.x))
d["ev"] = (rng.random(n) < 1 / (1 + np.exp(-d.x))).astype(int)
d["a"] = rng.choice(["a1", "a2"], n)
for e in ("e1", "e2", "e3"):
    d[e] = rng.choice(["yes", "no"], n)
ds = load(d, {"x": "continuous", "y": "continuous", "perfect": "continuous", "cnt": "continuous"}, "d.csv")
long = pd.DataFrame({"id": np.repeat(np.arange(15), 3), "t": np.tile(["c1", "c2", "c3"], 15),
                     "grp": np.repeat(np.where(np.arange(15) < 7, "p", "q"), 3)})
long["y"] = np.repeat(rng.normal(0, 2, 15), 3) + np.tile([0.0, 0.5, 1.2], 15) + rng.normal(0, 1, 45)
dl = load(long, {"y": "continuous"}, "long.csv")
jobs = {
    "lm_two_way": ("lm", {"dependent": ["y"], "predictors": ["x", "m"]}, {"interactions": "two_way"}),
    "lm_predict_at": ("lm", {"dependent": ["y"], "predictors": ["x"]}, {"predict_at": "x = -1, 0, 2"}),
    "cor_perfect": ("cor_pair", {"x": ["x"], "y": ["perfect"]}, {}),
    "cor_plain": ("cor_pair", {"x": ["x"], "y": ["y"]}, {}),
    "anova_oneway": ("anova_oneway", {"dependent": ["y"], "factors": ["g"]}, {}),
    "lm_plain": ("lm", {"dependent": ["y"], "predictors": ["x", "m"]}, {}),
    "ancova": ("ancova", {"dependent": ["y"], "factors": ["g"], "covariates": ["x"]}, {}),
    "factorial": ("anova_factorial", {"dependent": ["y"], "factors": ["g", "a"]}, {}),
    "logistic": ("logistic", {"dependent": ["ev"], "predictors": ["x"]}, {"event": 1.0}),
    "glm_poisson": ("glm_poisson", {"dependent": ["cnt"], "predictors": ["x"]}, {}),
    "glm_nb2": ("glm_nb2", {"dependent": ["cnt"], "predictors": ["x", "a"]}, {}),
    "t_independent": ("t_independent", {"dependent": ["y"], "group": ["a"]}, {}),
    "anova_welch": ("anova_welch", {"dependent": ["y"], "factor": ["g"]}, {}),
    "anova_rm": ("anova_rm", {"dependent": ["y"], "id": ["id"], "within": ["t"]}, {}),
    "anova_mixed": ("anova_mixed", {"dependent": ["y"], "id": ["id"], "within": ["t"], "between": ["grp"]}, {}),
    "mcnemar": ("mcnemar", {"first": ["e1"], "second": ["e2"]}, {"event": "yes"}),
    "sign": ("sign_one_sample", {"dependent": ["y"]}, {}),
    "tost": ("equivalence_tost", {"dependent": ["y"]}, {"design": "one_sample", "lower": -0.5, "upper": 0.8}),
    "cochran": ("cochran_q", {"conditions": ["e1", "e2", "e3"]}, {"event": "yes", "pairwise": "mcnemar_exact"}),
    "mann_whitney": ("mann_whitney", {"dependent": ["y"], "group": ["a"]}, {"group1": "a1", "group2": "a2"}),
}
proj = Project(ds)   # the RM results are stored with it too (typed records only need the result)
out = {}
for name, (key, v, o) in jobs.items():
    r, _ = run_analysis(s, dl if key in ("anova_rm", "anova_mixed") else ds, BY_KEY[key], v, o)
    proj.add_result(r)
    print(name, r.status, r.id in proj.typed)
    out[name] = {"result": r.to_dict(), "typed": proj.typed.get(r.id)}
w.stop()
Path(__file__).with_name("r577908e_records.json").write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
