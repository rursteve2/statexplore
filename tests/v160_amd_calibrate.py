"""PF125 calibration harness of the V02 conditional routes (GLMM / CLMM / MMRM validation), as predeclared in
tests/fixtures/v160/PF125_amd_group_time/CALIBRATION.md (committed before any run). Not a pytest module.

Usage: python tests/v160_amd_calibrate.py <glmm|clmm|mmrm> <out folder> [R]
Resumable: one JSON per replicate (r###.json); existing replicates are skipped. One R worker (<= 1 R process).
The route gate (amd16_cv.CALIBRATION) is opened in this process only, to run the route being calibrated.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SEED0 = {"glmm": 125900, "clmm": 125901, "mmrm": 125902}
R_DEFAULT = 200
DELTA = {"glmm": 0.01, "clmm": 0.01, "mmrm": 0.05}


def simulate(route: str, r: int) -> pd.DataFrame:
    rng = np.random.Generator(np.random.PCG64([SEED0[route], r]))
    rows = []
    if route == "glmm":
        u = rng.normal(0, 1.5, 30)
        for j in range(30):
            for _ in range(8):
                x = rng.normal(0, 1)
                p = 1 / (1 + math.exp(-(-1 + 0.5 * x + u[j])))
                rows.append((j + 1, x, int(rng.random() < p)))
        return pd.DataFrame(rows, columns=["g", "x", "y"])
    if route == "clmm":
        th = np.array([-1.0, 0.3, 1.5])
        u = rng.normal(0, 1.5, 30)
        for j in range(30):
            for _ in range(8):
                x = rng.normal(0, 1)
                cum = 1 / (1 + np.exp(-(th - (0.7 * x + u[j]))))
                rows.append((j + 1, x, int(np.sum(rng.random() > cum)) + 1))
        return pd.DataFrame(rows, columns=["g", "x", "y"])
    xs = rng.normal(0, 1, 30)
    for i in range(30):
        e = rng.normal(0, 1)
        for t in range(5):
            if t:
                e = 0.6 * e + math.sqrt(1 - 0.36) * rng.normal(0, 1)
            rows.append((i + 1, t, xs[i], 1 + 0.3 * t + 0.5 * xs[i] + e))
    return pd.DataFrame(rows, columns=["subj", "time", "x", "y"])


def model(route: str, ds):
    from statexplore.analysis import long_struct as LS
    from statexplore.analysis import model_builder as MB

    if route == "glmm":
        return MB.guided("y", predictors=["x"], groups=[{"group": ["g"]}], family="binomial", link="logit",
                         method="ML", inference="z", approximation="laplace")
    if route == "clmm":
        return MB.guided("y", predictors=["x"], groups=[{"group": ["g"]}], family="ordinal", link="logit",
                         method="ML", inference="z", approximation="laplace")
    return LS.build(ds, "y", time="time", units="occasions", subject="subj", form="linear", covariates=["x"],
                    random="none", residual="ar1", method="REML", inference="satterthwaite")


def one(session, route: str, r: int, work: Path) -> dict:
    from statexplore.core.importers import import_file
    from statexplore.discovery import amd16_cv as CV

    d = simulate(route, r)
    p = work / f"{route}_{r}.csv"
    p.write_bytes(d.to_csv(index=False, lineterminator="\n", float_format="%.17g").encode())
    ds = import_file(p)
    ids = {"g", "subj"} | ({"y"} if route in ("glmm", "clmm") else set())
    for c in ds.variables:
        ds.set_variable_field(c, "measure", ("ordinal" if (route == "clmm" and c == "y") else "nominal")
                              if c in ids else "continuous")
    m = model(route, ds)
    v = CV.ValidationSpec(target="cluster", k=5, seed=125, pipeline="fixed")
    res, _ = CV.run_validation(session, ds, m, v)
    rec = res.values["validation"]
    P = pd.DataFrame(rec["predictions"])
    out = {"r": r, "failed_parts": rec["counts"]["failed"], "n_test": len(P)}
    if route == "clmm":
        alpha = {(pp["split"], pp["part"]): [float.fromhex(a) for a in pp["imputations"][0]["fits"][1]["alpha"]]
                 for pp in rec["parts"] if pp["status"] == "scored"}
        Pm = np.array(P["probabilities"].tolist())
        y = P["observed"].to_numpy(int)
        out["d"] = [float(np.mean((y <= k).astype(float) - np.cumsum(Pm, axis=1)[:, k - 1])) for k in (1, 2, 3)]
        plug = []
        for k in (1, 2, 3):
            pk = [1 / (1 + math.exp(-(alpha[(s, q)][k - 1] - e))) for s, q, e in zip(P["split"], P["part"],
                                                                                    P["eta_fixed"])]
            plug.append(float(np.mean((y <= k).astype(float) - np.array(pk))))
        out["d_plugin"] = plug
    else:
        y, ph = P["observed"].to_numpy(float), P["predicted"].to_numpy(float)
        out["d"] = [float(np.mean(y - ph))]
        if route == "glmm":
            out["d_plugin"] = [float(np.mean(y - 1 / (1 + np.exp(-P["eta_fixed"].to_numpy(float)))))]
    p.unlink()
    return out


def summarize(route: str, folder: Path, R: int) -> dict:
    recs = [json.loads((folder / f"r{r:03d}.json").read_text()) for r in range(1, R + 1)
            if (folder / f"r{r:03d}.json").exists()]
    bad = [x for x in recs if x["failed_parts"] or "error" in x]
    out = {"route": route, "R": len(recs), "delta": DELTA[route], "replicates_with_failed_parts": len(bad),
           "failed_share": len(bad) / max(len(recs), 1), "invalid_rule_fail": len(bad) > 0.05 * len(recs)}
    recs = [x for x in recs if "error" not in x and not x["failed_parts"]]
    D = np.array([x["d"] for x in recs], float)
    checks = []
    for k in range(D.shape[1]):
        mean, mcse = float(D[:, k].mean()), float(D[:, k].std(ddof=1) / math.sqrt(len(D)))
        z = abs(mean) / mcse
        checks.append({"check": k + 1, "mean": mean, "mcse": mcse, "z": z,
                       "in_band": abs(mean) <= 3 * mcse and abs(mean) <= DELTA[route]})
    out["checks"] = checks
    if "d_plugin" in recs[0]:
        Dp = np.array([x["d_plugin"] for x in recs], float)
        out["power_control"] = [{"check": k + 1, "mean": float(Dp[:, k].mean()),
                                 "z": float(abs(Dp[:, k].mean()) / (Dp[:, k].std(ddof=1) / math.sqrt(len(Dp))))}
                                for k in range(Dp.shape[1])]
    return out


def main() -> None:
    route, folder = sys.argv[1], Path(sys.argv[2])
    R = int(sys.argv[3]) if len(sys.argv) > 3 else R_DEFAULT
    folder.mkdir(parents=True, exist_ok=True)
    from statexplore.analysis.session import RSession
    from statexplore.discovery import amd16_cv as CV
    from statexplore.rbridge.worker import RWorker

    CV.CALIBRATION[route] = dict(CV.CALIBRATION[route], status="passed")   # this process only (harness)
    w = RWorker()
    w.start()
    try:
        s = RSession(w, folder / "rsession")
        for r in range(1, R + 1):
            f = folder / f"r{r:03d}.json"
            if f.exists():
                continue
            try:
                rec = one(s, route, r, folder)
            except Exception as e:  # noqa: BLE001 - an erroring replicate is recorded as failed, never redrawn
                rec = {"r": r, "failed_parts": -1, "error": str(e)[:500], "d": [float("nan")]}
            f.write_text(json.dumps(rec))
    finally:
        w.stop()
    (folder / "summary.json").write_text(json.dumps(summarize(route, folder, R), indent=1))


if __name__ == "__main__":
    main()
