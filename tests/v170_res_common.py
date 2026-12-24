"""Shared helpers of the v1.7.0 workstream res (E) tests (tests/test_v170_res_*.py): R availability, a worker
session, fresh-R replay with the pinned libraries, Windows process-tree inspection and synthetic data writers."""
from __future__ import annotations

import csv
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "tests" / "fixtures" / "v170" / "inputs"
RES_FIX = ROOT / "tests" / "fixtures" / "v170" / "res"
CFA = "A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n"
PATHS = "m ~ a*x\ny ~ b*m + cp*x\nind := a*b\ntot := cp + a*b\n"


def have_r() -> bool:
    from tests.v170_rlib import have_sem_r                # freeze fix: the app's own R libraries

    return have_sem_r()


def need_r() -> None:
    if not have_r():
        pytest.skip("R or the v1.7.0 SEM packages (lavaan, semTools) not found in the application's R libraries")


def ds(name: str = "continuous.csv"):
    from statexplore.core.importers import import_file

    return import_file(INPUTS / name)


def paths_model(d):
    from statexplore.analysis.sem import SemOptions, parse

    tc = tuple(n for n in ("x", "m", "y") if d.var(n).is_categorical)
    return parse(PATHS, SemOptions(treat_continuous=tc))


class Worker:
    """An RWorker + RSession pair (started lazily; stopped by close())."""

    def __init__(self, folder: Path):
        from statexplore.analysis.session import RSession
        from statexplore.rbridge.worker import RWorker

        self.worker = RWorker()
        self.worker.start()
        self.session = RSession(self.worker, folder)

    def close(self) -> None:
        self.worker.stop()


def fresh_env() -> dict[str, str]:
    from statexplore.rbridge.locate import r_library, r_libs_env

    env = dict(os.environ, R_LIBS=r_libs_env(str(r_library())))
    env.pop("STATEXPLORE_R_LIB_EXTRA", None)
    return env


def run_fresh(script_text: str, folder: Path, *, timeout: int = 900, env: dict[str, str] | None = None,
              name: str = "replay.R") -> subprocess.CompletedProcess:
    """Run `script_text` in a fresh `Rscript --vanilla` (working directory `folder`) with the pinned libraries."""
    from statexplore.rbridge.locate import find_rscript

    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(script_text, encoding="utf-8")
    return subprocess.run([str(find_rscript()), "--vanilla", name], cwd=folder, env=env or fresh_env(),
                          capture_output=True, text=True, timeout=timeout)


def dump_json(expr: str, out: Path) -> str:
    return (f"\nwriteLines(jsonlite::toJSON({expr}, digits = I(17), na = 'null', auto_unbox = TRUE), "
            f"{json.dumps(out.as_posix())})\n")


def processes() -> list[tuple[int, int, str]]:
    """(pid, parent pid, image name) of every process (Windows: CIM via PowerShell)."""
    if os.name != "nt":
        pytest.skip("process-tree checks are Windows-specific")
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId),$($_.ParentProcessId),"
                          "$($_.Name)\" }"], capture_output=True, text=True, timeout=120).stdout
    rows = []
    for line in out.splitlines():
        parts = line.strip().split(",", 2)
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            rows.append((int(parts[0]), int(parts[1]), parts[2]))
    return rows


def descendants(pid: int | None = None) -> list[tuple[int, str]]:
    pid = os.getpid() if pid is None else pid
    rows = processes()
    kids: dict[int, list[tuple[int, str]]] = {}
    for p, pp, n in rows:
        kids.setdefault(pp, []).append((p, n))
    out, todo = [], [pid]
    while todo:
        for p, n in kids.get(todo.pop(), []):
            if p != pid:
                out.append((p, n))
                todo.append(p)
    return out


def r_descendants() -> list[tuple[int, str]]:
    return [(p, n) for p, n in descendants() if n.lower() in ("rscript.exe", "rterm.exe", "r.exe")]


def working_set_mb(pid: int) -> float:
    out = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {pid}).WorkingSet64"],
                         capture_output=True, text=True, timeout=60).stdout.strip()
    return int(out) / 2 ** 20 if out.isdigit() else float("nan")


def write_large_cfa(path: Path, n: int, seed: int = 170777) -> None:
    """n rows x 6 continuous indicators of two correlated factors (phi 0.3, loadings 0.8 / 0.7 / 0.6), written in
    chunks of 100,000 rows (synthetic; no file is kept beyond the test's temporary folder)."""
    import numpy as np

    g = np.random.Generator(np.random.PCG64(seed))
    lam = np.array([0.8, 0.7, 0.6])
    L = np.linalg.cholesky(np.array([[1.0, 0.3], [0.3, 1.0]]))
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["a1", "a2", "a3", "b1", "b2", "b3"])
        done = 0
        while done < n:
            k = min(100_000, n - done)
            F = g.normal(0, 1, (k, 2)) @ L.T
            E = g.normal(0, 1, (k, 6))
            X = np.empty((k, 6))
            for j in range(3):
                X[:, j] = lam[j] * F[:, 0] + np.sqrt(1 - lam[j] ** 2) * E[:, j]
                X[:, 3 + j] = lam[j] * F[:, 1] + np.sqrt(1 - lam[j] ** 2) * E[:, 3 + j]
            w.writerows(np.round(X, 4).tolist())
            done += k
