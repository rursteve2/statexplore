"""Builds tests/fixtures/b3_d03/beta2_multinomial_ill_scaled.sxp with the UNMODIFIED v1.4.0-beta.2 code (build commit
8f8621a; run with PYTHONPATH pointing at that tree): a single-level multinomial search (3 unordered classes, reference =
the LAST category) on synthetic ill-scaled predictors - cost (mean 5000, SD 100), rate (SD 0.01) and a noise predictor
z (SD 1) - fitted under fit rules 4 (multinomial rule 1: nnet's own stop), and one AMD validation record of it (fixed
candidate 'cost + rate', holdout 25 % + bootstrap B = 3, seed 3). Synthetic data only (seed 3103).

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


def data(n=300, seed=3103):
    rng = np.random.default_rng(seed)
    za, zb, z = rng.normal(size=n), rng.normal(size=n), rng.normal(size=n)
    P = np.column_stack([np.ones(n), np.exp(0.2 + 0.8 * za - 0.5 * zb), np.exp(-0.3 - 0.6 * za + 0.9 * zb)])
    P /= P.sum(1, keepdims=True)
    y = np.array([rng.choice(3, p=row) for row in P]) + 1
    return pd.DataFrame({"y": y.astype(float), "cost": 5000 + 100 * za, "rate": 0.01 * zb, "z": z})


if __name__ == "__main__":
    scratch, out = Path(sys.argv[1]), Path(sys.argv[2])
    scratch.mkdir(parents=True, exist_ok=True)
    src = scratch / "mn_ill_scaled.csv"
    src.write_bytes(data().to_csv(index=False, lineterminator="\n").encode())
    ds = import_file(src)
    ds.set_variable_field("y", "measure", "nominal")
    run = engine.create_run(ds, SearchSettings(outcome="y", family="multinomial", candidates=["cost", "rate", "z"],
                                               reference=3.0, workers=1, max_models=None, max_minutes=None,
                                               strategy="main"))
    engine.execute(run, ds, workdir=scratch / "w")
    print("version", statexplore.__version__, "fit rules", run.engine.get("fit_rules"),
          [(r.get("idx"), r.get("status"), r.get("formula"), r.get("loglik")) for r in run.rows])
    cand = next(int(r["idx"]) for r in run.rows if r.get("formula", "").replace(" ", "").endswith("~cost+rate"))
    w = RWorker()
    w.start()
    try:
        s = RSession(w, scratch / "rs")
        cfg = V.ValidationConfig(target="rows", modes=["holdout", "bootstrap"], pipeline="fixed", candidate=cand,
                                 rule="p", B=3, seed=3, holdout_fraction=0.25)
        assert not V.refusals(run, cfg), V.refusals(run, cfg)
        v = V.ValidationRunner(s, ds, run, cfg).execute()
        print(v["status"], v["problems"])
        run.validation_runs.append(v)
    finally:
        w.stop()
    p = Project(ds)
    p.searches.append(run)
    p.save(out)
    print(out, out.stat().st_size, hashlib.sha256(out.read_bytes()).hexdigest())
