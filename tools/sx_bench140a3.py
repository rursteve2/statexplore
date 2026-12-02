"""v1.4.0-alpha.3 benchmark (W1.10 A4 performance qualification). Developer-only.

Synthetic data (numpy seed 20261202) at a representative size (500 rows) and a large size (100,000 rows): continuous y,
x1..x3, a positive outcome pos, a count, a binary b, two groups g2 (A / B) and four groups g4 (G1..G4).

  INH   inherited analyses, run on BOTH versions (alpha.2 baseline and alpha.3): Welch t (y by g2), one-way ANOVA with Tukey
        (y by g4), Pearson correlation (x1, y), linear regression (y ~ x1 + x2 + x3); each in one R worker after the data
        load (timed separately); every result's status recorded
  NEW   Alpha.3 analyses (no baseline): Welch ANOVA, Poisson and Gamma GLM, HC3 robust regression, Mann-Whitney,
        Kruskal-Wallis, TOST (Welch), exact binomial, bootstrap mean (B = 2000)
  DES   Research Design engine: minimal n for each design (pure Python, no R)
  PRJ   project with the INH results: save + reopen (alpha.3: validated atomic save with 3 rolling backups)

    python tools/sx_bench140a3.py --out <dir> [--repeats 3] [--only INH,NEW,DES,PRJ] [--sizes 500,100000]
A baseline checkout is benchmarked with PYTHONPATH=<its src>; workloads its version lacks are recorded as skipped.
Peak memory: working sets of this python + every Rscript (tools/sx_bench.Sampler, 0.25 s tasklist sampling).
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if not os.environ.get("PYTHONPATH"):
    sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from sx_bench import Sampler  # noqa: E402

INH = [("t_welch", {"dependent": ["y"], "group": ["g2"]}, {}),
       ("anova_oneway", {"dependent": ["y"], "factors": ["g4"]}, {"adjust": "tukey"}),
       ("cor_pair", {"x": ["x1"], "y": ["y"]}, {"method": "pearson"}),
       ("lm", {"dependent": ["y"], "predictors": ["x1", "x2", "x3"]}, {})]
NEW = [("anova_welch", {"dependent": ["y"], "factor": ["g4"]}, {}),
       ("glm_poisson", {"dependent": ["count"], "predictors": ["x1", "x2"]}, {}),
       ("glm_gamma", {"dependent": ["pos"], "predictors": ["x1", "x2"]}, {}),
       ("lm_robust", {"dependent": ["y"], "predictors": ["x1", "x2", "x3"]}, {"hc_type": "HC3"}),
       ("mann_whitney", {"dependent": ["y"], "group": ["g2"]}, {}),
       ("kruskal_wallis", {"dependent": ["y"], "group": ["g4"]}, {}),
       ("equivalence_tost", {"dependent": ["y"], "group": ["g2"]},
        {"design": "welch", "first_group": "A", "second_group": "B", "lower": -0.5, "upper": 0.5,
         "rationale": "benchmark margins"}),
       ("binom_exact", {"outcome": ["b"]}, {"event": 1.0, "p0": 0.5}),
       ("boot_mean", {"dependent": ["y"]}, {"boot_draws": 2000, "seed": 1})]
MEASURES = {"y": "continuous", "x1": "continuous", "x2": "continuous", "x3": "continuous", "pos": "continuous",
            "count": "continuous", "b": "binary", "g2": "nominal", "g4": "nominal"}


def make_data(folder: Path, n: int) -> Path:
    import numpy as np

    rng = np.random.default_rng(20261202)
    x1, x2, x3 = rng.normal(size=n), rng.uniform(-1, 1, n), rng.normal(size=n)
    g4 = rng.integers(0, 4, n)
    g2 = g4 % 2
    y = 1 + 0.5 * x1 - 0.3 * x2 + 0.2 * g4 + rng.normal(size=n) * (0.7 + 0.3 * np.abs(x1))
    pos = np.exp(0.2 + 0.3 * x1 - 0.1 * x2) * rng.gamma(4.0, 0.25, n)
    count = rng.poisson(np.exp(0.3 + 0.4 * x1 - 0.2 * x2))
    b = (rng.uniform(size=n) < 1 / (1 + np.exp(-0.4 * x1))).astype(int)
    f = folder / f"bench_{n}.csv"
    lines = ["y,x1,x2,x3,pos,count,b,g2,g4"] + [
        f"{float(y[i])!r},{float(x1[i])!r},{float(x2[i])!r},{float(x3[i])!r},{float(pos[i])!r},{int(count[i])},{int(b[i])},"
        f"{'AB'[g2[i]]},G{g4[i] + 1}" for i in range(n)]
    f.write_bytes(("\n".join(lines) + "\n").encode("ascii"))
    return f


def dataset(f: Path):
    from statexplore.core.importers import import_file

    d = import_file(f)
    for v, m in MEASURES.items():
        d.set_variable_field(v, "measure", m)
    return d


def analyses(f: Path, todo, repeats: int) -> dict:
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.analysis.session import RSession
    from statexplore.rbridge.worker import RWorker

    out = []
    for _ in range(repeats):
        d = dataset(f)
        rec = {"analyses": {}}
        with RWorker() as w, Sampler() as smp:
            s = RSession(w, Path(tempfile.mkdtemp()))
            t0 = time.perf_counter()
            s.ensure_data(d)
            rec["data_load_s"] = round(time.perf_counter() - t0, 3)
            for key, roles, opts in todo:
                if key not in BY_KEY:
                    rec["analyses"][key] = {"skipped": "not in this version"}
                    continue
                t1 = time.perf_counter()
                try:
                    res, _ = run_analysis(s, d, BY_KEY[key], roles, opts)
                    st = res.status
                except Exception as e:  # noqa: BLE001 - recorded, never a timing
                    rec["analyses"][key] = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
                    continue
                rec["analyses"][key] = {"s": round(time.perf_counter() - t1, 3), "status": st}
        rec["peak_mb"] = round(smp.peak / 1024)
        out.append(rec)
    keys = [k for k, _, _ in todo]
    med = {k: statistics.median(r["analyses"][k]["s"] for r in out) for k in keys
           if all("s" in r["analyses"][k] for r in out)}
    return {"runs": out, "median_s": med, "median_data_load_s": statistics.median(r["data_load_s"] for r in out)}


def design(repeats: int) -> dict:
    try:
        from statexplore.design import power
    except ImportError:
        return {"skipped": "not in this version"}
    specs = [dict(design="one_t", effect=0.3), dict(design="paired_t", effect=0.3), dict(design="two_t", effect=0.3),
             dict(design="one_prop", effect=0.6, p0=0.5), dict(design="two_prop", effect=0.6, p0=0.5),
             dict(design="correlation", effect=0.2), dict(design="anova", effect=0.15, k=4),
             dict(design="regression_overall", effect=0.05, k=5),
             dict(design="regression_incremental", effect=0.03, k=6, u=2),
             dict(design="chi_square", effect=0.2, u=3)]
    out = {}
    for sp in specs:
        try:
            spec = power.DesignSpec(**sp).validate()
        except Exception as e:  # noqa: BLE001 - an unknown design name is recorded
            out[sp["design"]] = {"error": f"{type(e).__name__}: {e}"}
            continue
        ts, n = [], None
        for _ in range(repeats):
            t0 = time.perf_counter()
            n = power.solve_n(spec).min_n
            ts.append(time.perf_counter() - t0)
        out[sp["design"]] = {"min_n": n, "median_s": round(statistics.median(ts), 4)}
    return out


def project(f: Path, repeats: int) -> dict:
    import inspect

    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.analysis.session import RSession
    from statexplore.core.project import Project
    from statexplore.rbridge.worker import RWorker

    d = dataset(f)
    p = Project(d)
    with RWorker() as w:
        s = RSession(w, Path(tempfile.mkdtemp()))
        for key, roles, opts in INH:
            res, art = run_analysis(s, d, BY_KEY[key], roles, opts)
            p.add_result(res, art)
    backups = "backups" in inspect.signature(Project.save).parameters
    out = []
    for _ in range(repeats):
        tmp = Path(tempfile.mkdtemp())
        t0 = time.perf_counter()
        p.save(tmp / "p.sxp")
        if backups:
            for _ in range(3):
                p.save(tmp / "p.sxp", backups=3)
        else:
            for _ in range(3):
                p.save(tmp / "p.sxp")
        sv = (time.perf_counter() - t0) / 4
        t1 = time.perf_counter()
        q = Project.open(tmp / "p.sxp")
        op = time.perf_counter() - t1
        out.append({"save_s": round(sv, 3), "open_s": round(op, 3), "results": len(q.results),
                    "rows": len(q.dataset.raw), "file_mb": round((tmp / "p.sxp").stat().st_size / 2**20, 2)})
    return {"runs": out, "median_save_s": statistics.median(r["save_s"] for r in out),
            "median_open_s": statistics.median(r["open_s"] for r in out), "validated_backups": backups}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--only", default="")
    ap.add_argument("--sizes", default="500,100000")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    only = set(filter(None, a.only.replace("+", ",").split(",")))   # "+" too: .bat splits arguments at commas
    import statexplore
    from statexplore import __version__

    res = {"version": __version__, "module": statexplore.__file__, "repeats": a.repeats, "python": sys.version,
           "platform": platform.platform(), "workloads": {}}
    data = Path(tempfile.mkdtemp())
    for n in [int(x) for x in a.sizes.replace("+", ",").split(",")]:
        f = make_data(data, n)
        w = res["workloads"].setdefault(str(n), {})
        if not only or "INH" in only:
            w["INH"] = analyses(f, INH, a.repeats)
        if not only or "NEW" in only:
            w["NEW"] = analyses(f, NEW, a.repeats)
        if not only or "PRJ" in only:
            w["PRJ"] = project(f, a.repeats)
    if not only or "DES" in only:
        res["workloads"]["DES"] = design(a.repeats)
    (a.out / f"bench140a3_{__version__}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
