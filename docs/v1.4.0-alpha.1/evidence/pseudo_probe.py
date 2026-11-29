"""Numeric, non-consecutive participant ids (101, 108, ...) through a participant-target validation export + replay."""
import os, shutil, subprocess, sys
from pathlib import Path
import numpy as np, pandas as pd
from statexplore.core.importers import import_file
from statexplore.discovery import engine, validate as V
from statexplore.discovery.space import SearchSettings
from statexplore.analysis.session import RSession
from statexplore.rbridge.worker import RWorker
from statexplore.rbridge.locate import find_rscript, r_library
out = Path(sys.argv[1]); shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
rng = np.random.default_rng(5); rows = []
for k in range(30):
    pid = 101 + 7 * k; u = rng.normal()
    for t in range(4):
        x1, x2 = rng.normal(), rng.normal()
        rows.append({"pid": pid, "Time": t, "x1": x1, "x2": x2, "y": 1 + .5 * t + .8 * x1 * x2 + u + rng.normal(scale=.5)})
pd.DataFrame(rows).to_csv(out / "d.csv", index=False)
d = import_file(out / "d.csv")
s = SearchSettings(outcome="y", candidates=["x1", "x2"], required=["Time"], participant="pid", time="Time", structure="ri",
                   strategy="focal", max_predictors=3, family="gaussian", workers=1, max_models=None, max_minutes=None,
                   study="longitudinal")
run = engine.create_run(d, s); engine.execute(run, d); print("search", run.status)
w = RWorker(str(find_rscript())); w.start()
try:
    v = V.ValidationRunner(RSession(w, out / "rs"), d, run, V.ValidationConfig(target="participant", modes=["holdout", "bootstrap"],
                                                                               B=2, seed=3, max_fits=10_000)).execute()
finally:
    w.stop()
print("validation", v["status"])
files = V.export(v, str(out / "e"), ds=d, include_data=True, run=run)
base = Path(next(f for f in files if Path(f).name == "bundle_inventory.json")).parent
print("data head", (base / "validation_reproduce_data.csv").read_text().splitlines()[:3])
print("manifest head", (base / "split_manifest.csv").read_text().splitlines()[:2])
lib = str(r_library()); env = dict(os.environ, R_LIBS=lib, R_LIBS_USER=lib)
r = subprocess.run([str(find_rscript()), "--vanilla", "validation_reproduce.R"], cwd=base, capture_output=True, text=True, env=env)
print("exit", r.returncode)
chk = pd.read_csv(base / "validation_check_results.csv", keep_default_na=False)
print(chk.loc[chk["status"] == "FAIL", "check"].tolist())
