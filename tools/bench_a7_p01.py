"""A7-P01 matched benchmark: direct `Rscript validation_reproduce.R` vs `Rscript -e "source(...)"` on ONE bundle.

  gen OUT                      generate the 100,000-row bootstrap validation bundle exactly as
                               tests/test_v140a1.py::test_review_bootstrap_on_100k_rows_keeps_row_100000 does (timing
                               data / search fit / validation fit / export); prints the bundle folder
  run BUNDLE WORK LABEL MODE   copy BUNDLE to WORK/LABEL and replay it (MODE: direct | source | source_print); appends a
                               JSON record (wall, CPU, peak working set, exit, check roster) to WORK/results.jsonl
  parse SCRIPT                 R parse cost (keep.source FALSE/TRUE) and the longest top-level expression in lines

Runs the same R as the app (find_rscript; R_LIBS = the repository's r/library). Windows: CPU time and peak working
set come from the Rscript.exe process itself (Rscript.exe (x64) hosts R; no child process). Run it alone: the R process
count at start/end is recorded so concurrent load is visible.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "r" / "library"


def _env() -> dict[str, str]:
    return dict(os.environ, R_LIBS=str(LIB), R_LIBS_USER=str(LIB), OPENBLAS_NUM_THREADS="1")


def _r_procs() -> int:
    if os.name != "nt":
        return -1
    out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout.lower()
    return sum(out.count(f'"{x}"') for x in ("rscript.exe", "rterm.exe"))


def _win_usage(handle: int) -> tuple[float, float]:
    """(CPU seconds user+kernel, peak working set MB) of a finished process from its handle."""
    class FT(ctypes.Structure):
        _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]

    class PMC(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("PageFaultCount", ctypes.c_uint32)] + [
            (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                           "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                           "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
    c, e, k, u = FT(), FT(), FT(), FT()
    ctypes.windll.kernel32.GetProcessTimes(ctypes.c_void_p(handle), ctypes.byref(c), ctypes.byref(e),
                                           ctypes.byref(k), ctypes.byref(u))
    cpu = ((k.hi << 32 | k.lo) + (u.hi << 32 | u.lo)) / 1e7
    m = PMC()
    m.cb = ctypes.sizeof(PMC)
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(handle), ctypes.byref(m), m.cb)
    return cpu, m.PeakWorkingSetSize / 2**20


def gen(out: Path) -> None:
    import numpy as np
    import pandas as pd

    from statexplore.analysis.session import RSession
    from statexplore.core.importers import import_file
    from statexplore.discovery import engine
    from statexplore.discovery import validate as V
    from statexplore.discovery.space import SearchSettings
    from statexplore.rbridge.worker import RWorker

    out.mkdir(parents=True, exist_ok=True)
    T: dict = {}
    t0 = time.perf_counter()
    rng = np.random.default_rng(11)
    n = 100_000
    x1, x2, x3 = rng.normal(size=(3, n))
    f = out / "big.csv"
    pd.DataFrame({"y": 1 + x1 + 0.5 * x1 * x2 + rng.normal(size=n), "x1": x1, "x2": x2, "x3": x3}).to_csv(f, index=False)
    d = import_file(f)
    T["data_s"] = time.perf_counter() - t0
    w = RWorker()
    w.start()
    try:
        t = time.perf_counter()
        run = engine.create_run(d, SearchSettings(outcome="y", candidates=["x1", "x2"], family="gaussian",
                                                  strategy="focal", covariate_mode="focal", max_predictors=2,
                                                  workers=1, max_models=None, max_minutes=None))
        engine.execute(run, d)
        T["search_fit_s"] = time.perf_counter() - t
        t = time.perf_counter()
        seed = next(s for s in range(1, 50) if 100_000 in [r[0] for r in V.make_draws(
            V.unit_frame(d, run), V.ValidationConfig(target="rows", modes=["bootstrap"], B=1, seed=s))[0]["rows"]])
        v = V.ValidationRunner(RSession(w, out / "rs"), d, run, V.ValidationConfig(
            target="rows", modes=["bootstrap"], B=1, seed=seed, max_fits=1000)).execute()
        T["validation_fit_s"] = time.perf_counter() - t
        assert v["status"] == "complete" and int(v["bootstrap"][0]["n"]) == n
        t = time.perf_counter()
        files = V.export(v, str(out / "e"), ds=d, include_data=True, run=run)
        T["export_s"] = time.perf_counter() - t
    finally:
        w.stop()
    T["seed"] = seed
    T["bundle"] = str(Path(next(p for p in files if Path(p).name == "bundle_inventory.json")).parent)
    print(json.dumps(T, indent=1))


def run(bundle: Path, work: Path, label: str, mode: str, timeout: int = 3600) -> dict:
    from statexplore.rbridge.locate import find_rscript

    dst = work / label
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(bundle, dst)
    (dst / "validation_check_results.csv").unlink(missing_ok=True)
    args = {"direct": ["validation_reproduce.R"],
            "source": ["-e", "source('validation_reproduce.R')"],
            "source_print": ["-e", "source('validation_reproduce.R', print.eval = TRUE)"]}[mode]
    start_procs = _r_procs()
    t = time.perf_counter()
    with open(work / f"{label}.out.txt", "wb") as fo, open(work / f"{label}.err.txt", "wb") as fe:
        p = subprocess.Popen([str(find_rscript()), "--vanilla", *args], cwd=dst, stdout=fo, stderr=fe, env=_env())
        timed_out = False
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
            p.wait()
        wall = time.perf_counter() - t
        cpu, peak = _win_usage(int(p._handle)) if os.name == "nt" else (float("nan"), float("nan"))
    chk = dst / "validation_check_results.csv"
    roster = chk.read_bytes() if chk.is_file() else b""
    lines = roster.decode("utf-8").splitlines()[1:] if roster else []
    rec = {"label": label, "mode": mode, "bundle": str(bundle), "wall_s": round(wall, 2), "cpu_s": round(cpu, 2),
           "peak_ws_mb": round(peak, 1), "exit": p.returncode, "timed_out": timed_out,
           "checks": len(lines), "fail": sum(1 for x in lines if ',"FAIL",' in x),
           "roster_sha256": hashlib.sha256(roster).hexdigest()[:16] if roster else "",
           "reproduced": {f.name: hashlib.sha256(f.read_bytes()).hexdigest()[:16]
                          for f in sorted(dst.glob("reproduced_*.csv"))},
           "r_procs_start": start_procs, "r_procs_end": _r_procs(),
           "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - wall))}
    with open(work / "results.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    print(json.dumps(rec))
    return rec


PARSE_R = r"""
f <- commandArgs(TRUE)[1]
for (ks in c(FALSE, TRUE)) {
  t <- system.time(e <- parse(file = f, keep.source = ks))
  cat(sprintf("parse(keep.source = %s): elapsed %.2f s, user %.2f s, %d top-level expressions\n", ks, t[3], t[1],
              length(e)))
}
sr <- attr(e, "srcref")
span <- vapply(sr, function(s) s[3] - s[1] + 1L, numeric(1))
cat(sprintf("lines %d; longest top-level expression %d lines (starts at line %d); expressions > 500 lines: %d\n",
            length(readLines(f, warn = FALSE)), max(span), sr[[which.max(span)]][1], sum(span > 500)))
"""


def parse(script: Path) -> None:
    from statexplore.rbridge.locate import find_rscript

    tmp = Path(os.environ.get("TEMP", ".")) / "sx_a7_p01_parse.R"
    tmp.write_text(PARSE_R, encoding="utf-8")
    r = subprocess.run([str(find_rscript()), "--vanilla", str(tmp), str(script)], capture_output=True, text=True,
                       env=_env())
    print(r.stdout + r.stderr)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "gen":
        gen(Path(sys.argv[2]))
    elif cmd == "run":
        run(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5],
            int(sys.argv[6]) if len(sys.argv) > 6 else 3600)
    elif cmd == "parse":
        parse(Path(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
