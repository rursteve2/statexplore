"""V15-PF17 runner: repeated-data MI calibration with known MAR truth vs complete case (design: V15-PF17/design.json,
predeclared before any run). Uses the app's real engine (statexplore.mi, mice 3.20.0); pools with Rubin's rules and
Barnard-Rubin df computed HERE (independent formulas, not the pool workstream's code).

Usage (Windows python with the app on PYTHONPATH, one R job at a time):
    python pf17_run.py run --design <design.json> --out <results.jsonl> [--reps 500] [--dgps 1,2,3] [--work <dir>]
    python pf17_run.py summarize --design <design.json> --results <results.jsonl> [--out summary.json]
`run` appends one JSON line per (dgp, replicate, variant) and skips lines already present (resumable). Failures are
recorded as lines with status "failed" and counted, never dropped.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats


def _ols(X: np.ndarray, y: np.ndarray, j: int) -> tuple[float, float, int]:
    Xd = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(Xd, y, rcond=None)
    resid = y - Xd @ beta
    dfr = len(y) - Xd.shape[1]
    s2 = float(resid @ resid) / dfr
    cov = s2 * np.linalg.inv(Xd.T @ Xd)
    return float(beta[j + 1]), float(cov[j + 1, j + 1]), dfr


def rubin(q: list[float], u: list[float], nu_com: float, level: float = 0.95) -> dict[str, float]:
    m = len(q)
    qbar = float(np.mean(q))
    ubar = float(np.mean(u))
    b = float(np.var(q, ddof=1))
    t = ubar + (1 + 1 / m) * b
    lam = (1 + 1 / m) * b / t
    nu_obs = (nu_com + 1) / (nu_com + 3) * nu_com * (1 - lam)
    nu = nu_obs if lam == 0 else 1 / (1 / ((m - 1) / lam ** 2) + 1 / nu_obs)
    half = stats.t.ppf(0.5 + level / 2, nu) * math.sqrt(t)
    return {"est": qbar, "se": math.sqrt(t), "lo": qbar - half, "hi": qbar + half, "df": nu, "b": b, "ubar": ubar}


def _cc(est: float, var: float, df: int, level: float = 0.95) -> dict[str, float]:
    half = stats.t.ppf(0.5 + level / 2, df) * math.sqrt(var)
    return {"est": est, "se": math.sqrt(var), "lo": est - half, "hi": est + half, "df": df}


def gen(dgp: int, n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    if dgp in (1, 2):
        x = rng.normal(size=n)
        y = 1 + 0.5 * x + rng.normal(size=n)
        if dgp == 1:
            y = np.where(rng.uniform(size=n) < 1 / (1 + np.exp(-(-0.5 + 1.0 * x))), np.nan, y)
        else:
            x = np.where(rng.uniform(size=n) < 1 / (1 + np.exp(-(-1.0 + 1.0 * (y - 1)))), np.nan, x)
        return pd.DataFrame({"x": x, "y": y})
    x, z = rng.normal(size=n), rng.normal(size=n)
    y = 1 + 0.5 * x + 0.5 * z + 0.5 * x * z + rng.normal(size=n)
    y = np.where(rng.uniform(size=n) < 1 / (1 + np.exp(-(-0.5 + 0.8 * x))), np.nan, y)
    return pd.DataFrame({"x": x, "z": z, "xz": x * z, "y": y})


def estimands(dgp: int, df: pd.DataFrame) -> dict[str, tuple[float, float, int]]:
    """estimand -> (estimate, variance, complete-data df) on a complete (or complete-case) frame."""
    n = len(df)
    if dgp == 1:
        return {"mean_y": (float(df["y"].mean()), float(df["y"].var(ddof=1)) / n, n - 1),
                "slope_y_on_x": _ols(df[["x"]].to_numpy(), df["y"].to_numpy(), 0)}
    if dgp == 2:
        return {"mean_x": (float(df["x"].mean()), float(df["x"].var(ddof=1)) / n, n - 1),
                "slope_y_on_x": _ols(df[["x"]].to_numpy(), df["y"].to_numpy(), 0)}
    X = np.column_stack([df["x"].to_numpy(), df["z"].to_numpy(), df["x"].to_numpy() * df["z"].to_numpy()])
    return {"interaction_xz": _ols(X, df["y"].to_numpy(), 2)}          # the analysis model always has x * z


def one(dgp: dict, r: int, variant: str, work: Path, design: dict) -> dict:
    from statexplore.core.dataset import Dataset, SourceInfo
    from statexplore.core.variables import Measure, Storage, VariableMeta, make_alias
    from statexplore.mi import engine
    from statexplore.mi.missingness import freeze_view
    from statexplore.mi.plan import recommend

    d = dgp["id"]
    df = gen(d, dgp["n"], 170000 + 1000 * d + r)
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, Measure.CONTINUOUS) for i, c in enumerate(df.columns)]
    ds = Dataset(df, metas, SourceInfo(path=f"dgp{d}.csv", format="csv"))
    imp = design["imputation"]
    if d == 1:
        targets, aux = ["y"], ["x"]
    elif d == 2:
        targets, aux = ["x"], ["y"]
    else:
        targets, aux = ["y"], (["x", "z"] if variant == "misspecified" else ["x", "z", "xz"])
    view = freeze_view(ds, [c for c in df.columns if c in targets + aux])
    rec = recommend(view, targets, auxiliaries=aux, seed=270000 + 1000 * d + r, maxit=imp["maxit"],
                    donors=imp["donors"])
    plan = rec.plan.with_m(imp["m"], recommended=rec.plan.m)
    t0 = time.monotonic()
    s = engine.run(plan, view, work / f"d{d}_{variant}_{r}")
    out = {"dgp": d, "rep": r, "variant": variant, "status": "ok" if s.eligible_for_pooling else "failed",
           "set_status": s.status, "m": s.m, "seconds": time.monotonic() - t0, "estimands": {}}
    if not s.eligible_for_pooling:
        return out
    comp = [c.reset_index(drop=True) for c in s.completed_all()]
    cc = df.dropna()
    for name in dgp["estimands"]:
        q, u, dfc = [], [], None
        for c in comp:
            e, v, dfc = estimands(d, c)[name]
            q.append(e)
            u.append(v)
        mi = rubin(q, u, dfc)
        ce, cv, cdf = estimands(d, cc)[name]
        out["estimands"][name] = {"truth": dgp["estimands"][name], "mi": mi, "cc": _cc(ce, cv, cdf)}
    return out


def run(args) -> None:
    design = json.loads(Path(args.design).read_text())
    out = Path(args.out)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            rec = json.loads(line)
            done.add((rec["dgp"], rec["rep"], rec["variant"]))
    dgps = {int(x) for x in args.dgps.split(",")}
    work = Path(args.work)
    with out.open("a", encoding="utf-8") as f:
        for dgp in design["dgps"]:
            if dgp["id"] not in dgps:
                continue
            variants = list(dgp.get("imputation_variants", {"default": ""}))
            for r in range(1, args.reps + 1):
                for v in variants:
                    if (dgp["id"], r, v) in done:
                        continue
                    try:
                        rec = one(dgp, r, v, work, design)
                    except Exception as e:  # noqa: BLE001 - counted, never dropped
                        rec = {"dgp": dgp["id"], "rep": r, "variant": v, "status": "failed", "error": repr(e)[:500]}
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    print(dgp["id"], r, v, rec["status"], flush=True)


def summarize(args) -> dict:
    rows = [json.loads(x) for x in Path(args.results).read_text().splitlines() if x.strip()]
    cells: dict = {}
    for r in rows:
        key = (r["dgp"], r["variant"])
        c = cells.setdefault(key, {"replicates": 0, "failed": 0, "est": {}})
        c["replicates"] += 1
        if r["status"] != "ok":
            c["failed"] += 1
            continue
        for name, e in r["estimands"].items():
            for meth in ("mi", "cc"):
                lst = c["est"].setdefault((name, meth), [])
                lst.append((e[meth]["est"], e[meth]["lo"], e[meth]["hi"], e["truth"]))
    out = []
    for (d, v), c in sorted(cells.items()):
        for (name, meth), lst in sorted(c["est"].items()):
            a = np.array(lst)
            k = len(a)
            truth = a[0, 3]
            cover = (a[:, 1] <= truth) & (truth <= a[:, 2])
            cov = float(cover.mean())
            bias = float(a[:, 0].mean() - truth)
            emp_se = float(a[:, 0].std(ddof=1)) if k > 1 else float("nan")
            out.append({"dgp": d, "variant": v, "estimand": name, "method": meth, "replicates_ok": k,
                        "failed": c["failed"], "coverage": cov, "coverage_mcse": math.sqrt(cov * (1 - cov) / k),
                        "coverage_band_3mcse_at_95": 3 * math.sqrt(0.95 * 0.05 / k),
                        "bias": bias, "bias_mcse": emp_se / math.sqrt(k) if k > 1 else float("nan"),
                        "empirical_se": emp_se,
                        "empirical_se_mcse": emp_se / math.sqrt(2 * (k - 1)) if k > 1 else float("nan")})
    res = {"schema": "sx-mi-pf17-summary/1", "cells": out,
           "note": "MC uncertainty reported per cell; the calibration criteria are in design.json"}
    if getattr(args, "out", None):
        Path(args.out).write_text(json.dumps(res, indent=1))
    return res


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("run")
    a.add_argument("--design", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--reps", type=int, default=500)
    a.add_argument("--dgps", default="1,2,3")
    a.add_argument("--work", default="pf17_work")
    s = sub.add_parser("summarize")
    s.add_argument("--design", required=True)
    s.add_argument("--results", required=True)
    s.add_argument("--out")
    args = ap.parse_args(argv)
    if args.cmd == "run":
        run(args)
    else:
        print(json.dumps(summarize(args), indent=1))


if __name__ == "__main__":
    main()
