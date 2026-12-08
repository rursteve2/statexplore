"""Builds tests/fixtures/pb_val/a7_workflow_b_mmrm_validation.sxp with the UNMODIFIED alpha.7 code (base b30350d):
a workflow B Gaussian search comparing ri / mmrm_cs / mmrm_us on synthetic data, and two AMD validation records that the
alpha.7 code accepted (fixed mmrm_us candidate; whole pipeline, AIC rule). Synthetic data only."""
import sys, json, hashlib
from pathlib import Path
import numpy as np, pandas as pd
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from statexplore.discovery import validate as V, engine
from statexplore.discovery.space import SearchSettings
from statexplore.rbridge.worker import RWorker
from statexplore.analysis.session import RSession

rng = np.random.default_rng(4202)
n, T = 60, 4
rows = []
for i in range(n):
    g = i % 2
    e = rng.multivariate_normal(np.zeros(T), 1.0 * np.array([[1, .8, .6, .4], [.8, 1.5, .8, .6], [.6, .8, 2, .8], [.4, .6, .8, 2.5]]))
    for t in range(T):
        rows.append((i + 1, t, g, 10 + 0.5 * t + 1.0 * g + 0.3 * g * t + e[t]))
df = pd.DataFrame(rows, columns=["ID", "TIME", "GROUP", "Y"])
src = Path(r"E:\sx_pb_work\val\fx\wfb_mmrm.csv"); df.to_csv(src, index=False)
ds = import_file(src)
run = engine.create_run(ds, SearchSettings(outcome="Y", family="gaussian", workers=1, max_models=None, max_minutes=None,
    candidates=["GROUP"], required=["TIME"], participant="ID", time="TIME", workflow="structure",
    structures=["ri", "mmrm_cs", "mmrm_us"], strategy="main"))
engine.execute(run, ds)
print([(r.get("structure"), r.get("status"), r.get("aic")) for r in run.rows])
us = next(r["idx"] for r in run.rows if r.get("structure") == "mmrm_us")
w = RWorker(); w.start()
try:
    s = RSession(w, Path(r"E:\sx_pb_work\val\rs"))
    for cfg in (V.ValidationConfig(target="participant", modes=["holdout"], pipeline="fixed", candidate=int(us), rule="aic", seed=5),
                V.ValidationConfig(target="participant", modes=["holdout"], pipeline="pipeline", rule="aic", seed=5)):
        assert not V.refusals(run, cfg), V.refusals(run, cfg)
        v = V.ValidationRunner(s, ds, run, cfg).execute()
        print(cfg.pipeline, v["status"], [(f["status"], f["selected"]) for f in v["folds"]], v["partition_identity"])
        run.validation_runs.append(v)
finally:
    w.stop()
p = Project(ds); p.searches.append(run)
out = Path(r"E:\sx_pb_val\tests\fixtures\pb_val\a7_workflow_b_mmrm_validation.sxp")
p.save(out)
print(out, out.stat().st_size, hashlib.sha256(out.read_bytes()).hexdigest())
