"""Generator of a GENUINE v1.5.0 format-3 project with an imputation set (sx-mi-set/1) and a pooled MI result.

Run with the RELEASED v1.5.0 source (commit 241076d) on PYTHONPATH and the pinned R 4.6.2 / mice 3.20.0 library:

    PYTHONPATH=<v1.5.0 checkout>/src python make_fixture.py <output folder>

Data: tests/v151_store_data.frame(seed 15120, n 60, row_id=False) - synthetic, user columns `.imp`, `.id` (text
category), `größe`, `stufe` (numeric category), `y` (the names a v1.5.0 set could store; `row_id` could not be stored by
v1.5.0, SX150-AUD-020). Plan: recommend(targets y, größe, .id, stufe; auxiliary .imp; seed 15121, maxit 3), m = 3.
Pooled analysis: lm y ~ größe + .id (mi.routes).
Writes project.sxp and expected.json (identities read back from the v1.5.0 objects that produced the file).
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2].parent))          # repository root (tests.v151_store_data)


def main(out: Path) -> None:
    import statexplore
    from statexplore.core.project import Project
    from statexplore.mi import edu_binding, engine, missingness, results, routes, store
    from statexplore.mi import plan as PL
    from statexplore.rbridge.worker import RWorker
    from tests.v151_store_data import dataset, frame

    out.mkdir(parents=True, exist_ok=True)
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as td:
        os.chdir(td)                                       # relative source path: no local folder in the project
        try:
            ds = dataset(Path("data.csv"), row_id=False)
            view = missingness.freeze_view(ds, ds.names())
            rec = PL.recommend(view, ["y", "größe", ".id", "stufe"], auxiliaries=[".imp"], seed=15121, maxit=3)
            plan = rec.plan.with_m(3, recommended=rec.plan.m)
            s = engine.run(plan, view, Path(td) / "run", ds=ds)
            assert s.is_complete and s.manifest["schema"] == "sx-mi-set/1", s.status
            proj = Project(ds)
            store.attach(proj, s)
            w = RWorker()
            w.start()
            try:
                spec = routes.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["größe", ".id"]}, {})
                prec = routes.run(w, ds, spec, s.completed_all(), results.set_identity(s), workdir=Path(td) / "pool")
                res = results.pooled_result(prec, s, spec, ds, edu_binding.edu_values(plan, s, spec, ds, prec))
            finally:
                w.stop()
            assert prec["status"] == "ok", prec.get("message")
            proj.results.append(res)
            proj.save(out / "project.sxp")
        finally:
            os.chdir(cwd)
    df = frame(row_id=False)
    exp = {"generator": "make_fixture.py", "statexplore_version": statexplore.__version__, "schema": "sx-mi-set/1",
           "project_format": 3, "set_id": s.set_id, "manifest_sha256": s.manifest_sha256,
           "original_sha256": s.manifest["original_sha256"], "m": s.m, "n_rows": s.manifest["n_rows"],
           "variables": [v["name"] for v in s.variables],
           "completed_sha256": [r["completed_sha256"] for r in s.manifest["imputations"]],
           "imputed_cells": {k: len(v) for k, v in s.where.items()},
           "result_id": res.id, "result_kind": res.kind,
           "pooled": [{"term": t["term"], "qbar": t["qbar"], "se": t["se"], "df": t["df"]} for t in prec["terms"]],
           "project_sha256": hashlib.sha256((out / "project.sxp").read_bytes()).hexdigest(),
           "data_csv_sha256": hashlib.sha256(df.to_csv(index=False, na_rep="", lineterminator="\n")
                                             .encode("utf-8")).hexdigest()}
    (out / "expected.json").write_bytes((json.dumps(exp, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    print(json.dumps(exp, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE)
