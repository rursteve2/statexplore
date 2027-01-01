"""Development timing of the v1.9.0 analyses against the agreed limits (docs/v1.9.0/PLAN_v1.9.0.md, section 5).
python tools/planning190/scale.py <rows> [repeats]: time per run and the memory of the R process after it. Synthetic data."""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from statexplore.analysis.builders import BY_KEY  # noqa: E402
from statexplore.analysis.framework import run_analysis  # noqa: E402
from statexplore.analysis.session import RSession  # noqa: E402
from statexplore.core.importers import import_file  # noqa: E402
from statexplore.core.variables import Measure  # noqa: E402
from statexplore.rbridge.worker import RWorker  # noqa: E402


def frame(n: int) -> pd.DataFrame:
    g = np.random.default_rng(1)
    d = pd.DataFrame({"g": g.integers(0, 2, n), **{f"x{i}": g.normal(size=n).round(3) for i in range(1, 5)}, "u": g.integers(0, 3, n)})
    lp = 0.5 * d.g + 0.2 * d.x1
    a, b, c = g.exponential(20 / np.exp(lp)), g.exponential(40, n), g.exponential(60, n)
    t = np.minimum(np.minimum(a, b), c)
    d["day"], d["status"] = np.ceil(t).clip(1, 90).astype(int), np.where(t == a, 1, np.where(t == b, 2, 0))
    d["start"] = (d.day * g.random(n) * 0.5).astype(int)
    d["hours"] = g.integers(40, 180, n)
    d["y"] = np.where(g.random(n) < 0.3, 0, g.poisson(g.gamma(2, d.hours / 100 * np.exp(0.5 - 0.3 * d.g) / 2)))
    d["case"] = (g.random(n) < 0.3).astype(int)
    d["s1"], d["s2"], d["id"] = (d.case + g.normal(size=n)).round(2), (0.8 * d.case + g.normal(size=n)).round(2), range(1, n + 1)
    return d


SURV = {"event": 1, "censored": 0, "competing": 2}
FIVE = ["g", "x1", "x2", "x3", "x4"]
JOBS = [("surv_km", {"time": ["day"], "status": ["status"], "group": ["g"]}, {**SURV, "net_confirmed": True}), ("surv_cif", {"time": ["day"], "status": ["status"], "group": ["g"]}, SURV),
        ("surv_cox", {"time": ["day"], "status": ["status"], "predictors": FIVE}, SURV), ("surv_cox_ss", {"entry": ["start"], "time": ["day"], "status": ["status"], "id": ["id"], "predictors": FIVE}, SURV),
        ("surv_fg", {"time": ["day"], "status": ["status"], "predictors": FIVE}, SURV), ("surv_aft", {"time": ["day"], "status": ["status"], "predictors": FIVE}, {**SURV, "net_confirmed": True}),
        ("cnt_zi", {"dependent": ["y"], "predictors": ["g", "x1", "x2"], "zero_predictors": ["x1"], "exposure": ["hours"]}, {"unit": 100.0}),
        ("cnt_hurdle", {"dependent": ["y"], "predictors": ["g", "x1", "x2"], "zero_predictors": ["x1"], "exposure": ["hours"]}, {"unit": 100.0}),
        ("dx_roc", {"reference": ["case"], "score": ["s1"], "score2": ["s2"]}, {"case": 1, "noncase": 0}),
        ("dx_roc", {"reference": ["case"], "score": ["s1"], "score2": ["s2"]}, {"case": 1, "noncase": 0, "boot": 2000})]


def main() -> None:
    n, rep = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1
    only = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
    tmp = Path(tempfile.mkdtemp())
    frame(n).to_csv(tmp / "d.csv", index=False)
    ds = import_file(tmp / "d.csv")
    for v in ds.names():
        ds.var(v).measure = Measure.NOMINAL if v in ("g", "u", "status", "case") else Measure.CONTINUOUS
    with RWorker() as w:
        s = RSession(w, tmp / "r")
        for key, v, o in JOBS:
            if only and key + ("+boot" if o.get("boot") else "") not in only:
                continue
            ts = []
            for _ in range(rep):
                t = time.perf_counter()
                r, _ = run_analysis(s, ds, BY_KEY[key], v, dict(o))
                ts.append(time.perf_counter() - t)
            mem = w.run("sx_result <- list(mb = sum(gc()[, 6]))", packages=["stats"], isolate=True).result["mb"]
            print(f"{n:>7} {key + ('+boot' if o.get('boot') else ''):<14} {r.status.value:<8} {sorted(ts)[len(ts) // 2]:7.2f} s   R peak {mem:6.0f} MB  {'' if r.status.value != 'failed' else r.messages[0][:140]}",
                  flush=True)


if __name__ == "__main__":
    main()
