"""Builds tests/fixtures/b2_val/beta1_multinomial_bootstrap_validation.sxp with the UNMODIFIED v1.4.0-beta.1 code
(build commit c311f9b; run with PYTHONPATH pointing at that tree): a single-level multinomial search (3 unordered
classes, reference = the first category) on synthetic data, and one AMD validation record the beta.1 code produced for
it - whole pipeline, p rule, rows target, holdout 25 % + bootstrap B = 4, seed 7. Synthetic data only.

Usage: python make_fixture.py <scratch folder> <output .sxp>"""
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import statexplore
from statexplore.analysis.session import RSession
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.discovery import engine
from statexplore.discovery import validate as V
from statexplore.discovery.space import SearchSettings
from statexplore.rbridge.worker import RWorker

scratch, out = Path(sys.argv[1]), Path(sys.argv[2])
scratch.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(5205)
n = 240
x = rng.normal(size=n)
g = rng.integers(0, 2, n)
z = rng.normal(size=n)
P = np.column_stack([np.ones(n), np.exp(0.3 + 0.9 * x), np.exp(-0.2 + 0.8 * g)])
P /= P.sum(1, keepdims=True)
y = np.array([rng.choice(3, p=row) for row in P]) + 1
df = pd.DataFrame({"y": y.astype(float), "x": x, "g": g.astype(float), "z": z})
src = scratch / "mn_hist.csv"
src.write_bytes(df.to_csv(index=False, lineterminator="\n").encode())
ds = import_file(src)
ds.set_variable_field("y", "measure", "nominal")
ds.set_variable_field("g", "measure", "nominal")
run = engine.create_run(ds, SearchSettings(outcome="y", family="multinomial", candidates=["x", "g", "z"], workers=1,
                                           max_models=None, max_minutes=None, strategy="main"))
engine.execute(run, ds, workdir=scratch / "w")
print("version", statexplore.__version__, "family", run.family, [(r.get("idx"), r.get("status")) for r in run.rows])
w = RWorker()
w.start()
try:
    s = RSession(w, scratch / "rs")
    cfg = V.ValidationConfig(target="rows", modes=["holdout", "bootstrap"], pipeline="pipeline", rule="p", B=4,
                             seed=7, holdout_fraction=0.25)
    assert not V.refusals(run, cfg), V.refusals(run, cfg)
    v = V.ValidationRunner(s, ds, run, cfg).execute()
    print(v["status"], v["problems"], [b["n_coef"] for b in v["bootstrap"]], len(v["estimands"]))
    run.validation_runs.append(v)
finally:
    w.stop()
p = Project(ds)
p.searches.append(run)
p.save(out)
print(out, out.stat().st_size, hashlib.sha256(out.read_bytes()).hexdigest())
