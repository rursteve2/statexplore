"""SX-BENCH-FROZEN 1.0.0 - matched A4 performance harness for FROZEN StatExplore portables (directive 45C.2 section 8).

The A4 analysis-level benchmark identified in the Beta.1 reconciliation is `tools/sx_bench140a3.py`. It is SOURCE-ONLY:
it imports `statexplore` from a source tree. A frozen Beta.1 portable cannot be changed, so this harness measures the
equivalent application operations of a frozen portable through three tiers, each labelled in every record:

  E  frozen-exe        the UNMODIFIED StatExplore.exe of the portable, driven only through entry points it already has:
                       `--selftest` (headless startup: bootloader, imports, R worker, one analysis), plain GUI launch
                       (time to the first visible main window, then WM_CLOSE) and `--ata-pilot --case ...` (one analysis
                       per process on the pinned 40-row SX001 fixture: Welch t ATA-001, one-way ANOVA ATA-003 / ATA-113,
                       Pearson ATA-004, Welch ANOVA ATA-101). The exe refuses any other dataset (fixture hash check), so
                       100,000-row analyses cannot be run through these entry points.
  K  frozen-exe kit    the unmodified exe's `--acceptance --only <cases>` (default 60,61,A3,B1): 54B 100k-row import,
                       100k-row lmer search (C-09), large project save/open, R / discovery cancellation latency. Each
                       artifact uses the fixtures of ITS OWN acceptance kit (pinned by its contract).
  B  frozen-bytecode   the sx_bench140a3 workloads at the historical 100,000-row fixture (same generator and seed, byte-
                       identical CSV), executed by the portable's OWN compiled bytecode (extracted unchanged from the
                       exe's PYZ archive), its own python311.dll, native extensions, data files and packaged R runtime and
                       library, hosted by a stock python.exe of the same CPython version instead of the PyInstaller
                       bootloader. Not the exe itself: see DIFFERENCES below. Phases: interpreter start, module import,
                       data import, R worker start, data load, fit (per analysis), report, export, packaged-Rscript replay
                       (direct and source()), project save / open, Research Design engine.

Measurement (Windows, no psutil): every measured process tree runs in its own Job Object (started suspended, assigned,
resumed, kill-on-close). Per process (exact, from the process handle after exit): wall (creation->exit), CPU
(user+kernel), peak working set, peak commit; scopes: `app` = StatExplore.exe / host python.exe, `r` = Rscript.exe /
Rterm.exe (R workers and replays), `other`. Job totals (CPU of every process ever in the job, process count, peak job
commit) too. Tier B additionally records per-phase app CPU (process_time) and R-worker CPU / running peak working set.
Load at the start and end of every run: system CPU busy % (GetSystemTimes over 1 s) and other Rscript/python/StatExplore
processes on the machine. A run is marked LOADED when another R / Python / StatExplore process is running or CPU busy
exceeds 25 %; LOADED runs are not acceptance evidence.

Commands (run with the project's Windows venv python, which has numpy and PyInstaller):
  prepare  --portable DIR --label L --work W       verify the artifact, build the bytecode host W/host_L
  fixture  --work W --size N                        write bench_N.csv (sx_bench140a3 generator, seed 20261202)
  selfcheck --size N                                 (source tree) prove workload lists and fixture bytes equal sx_bench140a3
  run      --label L --portable DIR --work W --size N --rep I [--tiers E,B,K] [--kit DIR] [--kit-cases 61,A3,60]
  matched  --a-label beta1 --a-portable DIR --b-label beta2 --b-portable DIR [--a-kit DIR --b-kit DIR] --work-root R
           [--reps 3] [--size 100000] [--tiers E,B,K] [--warmup 1] [--order ab|abba]   (interleaved A,B,A,B...)
  compare  --work W [--a beta1 --b beta2]           matched report: median/range, abs/rel deltas, flags, identity
  inner    (internal: executed by the host interpreter for tier B)

DIFFERENCES between this harness and tools/sx_bench140a3.py (recorded in every report):
  * sx_bench140a3 imports the SOURCE tree in the venv interpreter; tier B executes the artifact's frozen bytecode and
    libraries; tier E/K execute the artifact itself. Source timings are never relabelled as frozen.
  * sx_bench140a3 times all repeats inside one python process (one R worker per repeat); here every repeat is a fresh
    process (A and B interleaved), so every repeat includes cold module import and R worker start, reported separately.
  * Tier B host: stock python.exe (same CPython version, verified) loading the bundled python311.dll; no PyInstaller
    bootloader, FrozenImporter or runtime hooks (pyi_rth_*); `sys.frozen` is not set, so the R runtime and library are
    passed explicitly (STATEXPLORE_RSCRIPT / STATEXPLORE_R_LIB = <portable>\\R\\bin\\x64\\Rscript.exe and <portable>\\rlib,
    the same paths the frozen exe resolves); modules load from extracted .pyc files instead of the in-exe archive.
  * Peak memory: sx_bench140a3 samples tasklist every 0.25 s and sums python + every Rscript on the machine; here peaks are
    exact per process (process handle) and app / R scopes are reported separately (not comparable with the old sums).
  * Additional phases (report, export, replay, interpreter start) and frozen-exe tiers E / K have no source counterpart.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HARNESS_ID = "SX-BENCH-FROZEN"
HARNESS_VERSION = "1.0.0"
LABEL = f"{HARNESS_ID} {HARNESS_VERSION}"

# ---- workloads: copied verbatim from tools/sx_bench140a3.py (`selfcheck` proves equality) ----------------------------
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
DESIGN_SPECS = [dict(design="one_t", effect=0.3), dict(design="paired_t", effect=0.3), dict(design="two_t", effect=0.3),
                dict(design="one_prop", effect=0.6, p0=0.5), dict(design="two_prop", effect=0.6, p0=0.5),
                dict(design="correlation", effect=0.2), dict(design="anova", effect=0.15, k=4),
                dict(design="regression_overall", effect=0.05, k=5),
                dict(design="regression_incremental", effect=0.03, k=6, u=2),
                dict(design="chi_square", effect=0.2, u=3)]
A4_CORE = ("cor_pair", "anova_oneway", "anova_welch", "t_welch")     # directive section 8: Pearson, one-way, Welch ANOVA, Welch t
SEED = 20261202

# ---- tier E: pinned ATA pilot cases (fixed requests inside the exe; fixture SX001, Permanent Fixtures v0.16.0) -------
ATA_CASES = {"ATA-001": "Welch t (t_welch, Control vs Simulation)", "ATA-003": "one-way ANOVA (anova_oneway, Tukey)",
             "ATA-004": "Pearson correlation (cor_pair)", "ATA-101": "Welch ANOVA (anova_welch, Holm)",
             "ATA-113": "one-way ANOVA (anova_oneway, Holm; typed record + report key facts)"}
SX001_SHA256 = "d3ea4406a9e23b6c2296cd87b28287b652ec89f0457337ec8157eca579123f0f"
DEFAULT_SX001 = r"E:\sx_a3_work\pf\StatExplore_Permanent_Fixtures_v0.16.0\datasets\SX001_Independent_Groups.csv"
KIT_CASES_DEFAULT = "60,61,A3,B1"

REGRESSION_REL = 0.20        # directive: investigate > 20 % matched regressions
ABS_DELAY_S = 1.0            # "substantial absolute delay": median increase of at least 1 s (any percentage)
NOISE_FLOOR_S = 0.05         # relative flags need at least this absolute time increase
NOISE_FLOOR_MB = 10.0        # ... or this memory increase
LOAD_CPU_BUSY = 25.0


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def dump(p: Path, x) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, indent=1, default=str, allow_nan=True), encoding="utf-8")


# ======================================================================================================================
# Windows process measurement (ctypes only: usable from the venv and from the bytecode host)
# ======================================================================================================================
if os.name == "nt":
    import ctypes
    from ctypes import wintypes as W

    K32 = ctypes.WinDLL("kernel32", use_last_error=True)
    PSAPI = ctypes.WinDLL("psapi", use_last_error=True)
    NTDLL = ctypes.WinDLL("ntdll")
    U32 = ctypes.WinDLL("user32", use_last_error=True)

    class FILETIME(ctypes.Structure):
        _fields_ = [("lo", W.DWORD), ("hi", W.DWORD)]

        def v(self) -> int:
            return (self.hi << 32) | self.lo

    class PMC(ctypes.Structure):
        _fields_ = [("cb", W.DWORD), ("PageFaultCount", W.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                           "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                           "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

    class BASIC_LIMIT(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", W.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", W.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", W.DWORD), ("SchedulingClass", W.DWORD)]

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOps", "WriteOps", "OtherOps", "ReadBytes", "WriteBytes",
                                                   "OtherBytes")]

    class EXT_LIMIT(ctypes.Structure):
        _fields_ = [("Basic", BASIC_LIMIT), ("Io", IO_COUNTERS), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    class ACCOUNTING(ctypes.Structure):
        _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                    ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                    ("TotalPageFaultCount", W.DWORD), ("TotalProcesses", W.DWORD), ("ActiveProcesses", W.DWORD),
                    ("TotalTerminatedProcesses", W.DWORD)]

    class PIDLIST(ctypes.Structure):
        _fields_ = [("Assigned", W.DWORD), ("InList", W.DWORD), ("Ids", ctypes.c_size_t * 512)]

    K32.CreateJobObjectW.restype = W.HANDLE
    K32.CreateJobObjectW.argtypes = [ctypes.c_void_p, W.LPCWSTR]
    K32.SetInformationJobObject.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]
    K32.QueryInformationJobObject.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD, ctypes.c_void_p]
    K32.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
    K32.TerminateJobObject.argtypes = [W.HANDLE, W.UINT]
    K32.OpenProcess.restype = W.HANDLE
    K32.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
    K32.CloseHandle.argtypes = [W.HANDLE]
    K32.GetProcessTimes.argtypes = [W.HANDLE] + [ctypes.POINTER(FILETIME)] * 4
    K32.GetExitCodeProcess.argtypes = [W.HANDLE, ctypes.POINTER(W.DWORD)]
    K32.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD)]
    K32.GetSystemTimes.argtypes = [ctypes.POINTER(FILETIME)] * 3
    K32.GetSystemTimeAsFileTime.argtypes = [ctypes.POINTER(FILETIME)]
    K32.GetCurrentProcess.restype = W.HANDLE
    PSAPI.GetProcessMemoryInfo.argtypes = [W.HANDLE, ctypes.POINTER(PMC), W.DWORD]
    NTDLL.NtResumeProcess.argtypes = [W.HANDLE]
    WNDENUMPROC = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    U32.EnumWindows.argtypes = [WNDENUMPROC, W.LPARAM]
    U32.GetWindowThreadProcessId.argtypes = [W.HWND, ctypes.POINTER(W.DWORD)]
    U32.IsWindowVisible.argtypes = [W.HWND]
    U32.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, ctypes.c_int]
    U32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]

    QUERY_LIMITED, SYNCHRONIZE = 0x1000, 0x00100000

    def proc_usage(h) -> dict:
        """Exact usage of a process from its handle (valid after exit while the handle is open)."""
        c, e, k, u = FILETIME(), FILETIME(), FILETIME(), FILETIME()
        K32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u))
        m = PMC()
        m.cb = ctypes.sizeof(PMC)
        PSAPI.GetProcessMemoryInfo(h, ctypes.byref(m), m.cb)
        code = W.DWORD()
        K32.GetExitCodeProcess(h, ctypes.byref(code))
        buf, n = ctypes.create_unicode_buffer(1024), W.DWORD(1024)
        name = buf.value if K32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
        return {"image": name, "created_ft": c.v(), "exited_ft": e.v(),
                "wall_s": round((e.v() - c.v()) / 1e7, 3) if e.v() else None,
                "cpu_s": round((k.v() + u.v()) / 1e7, 3), "user_s": round(u.v() / 1e7, 3),
                "kernel_s": round(k.v() / 1e7, 3), "peak_ws_mb": round(m.PeakWorkingSetSize / 2**20, 1),
                "ws_mb": round(m.WorkingSetSize / 2**20, 1), "peak_commit_mb": round(m.PeakPagefileUsage / 2**20, 1),
                "exit": None if code.value == 259 else code.value}

    def image_name(h) -> str:
        buf, n = ctypes.create_unicode_buffer(1024), W.DWORD(1024)
        return buf.value if K32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""

    def self_usage() -> dict:
        return proc_usage(K32.GetCurrentProcess())

    def filetime_now() -> int:
        f = FILETIME()
        K32.GetSystemTimeAsFileTime(ctypes.byref(f))
        return f.v()

    def cpu_busy(seconds: float = 1.0) -> float:
        def snap():
            i, k, u = FILETIME(), FILETIME(), FILETIME()
            K32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
            return i.v(), k.v() + u.v()
        i0, t0 = snap()
        time.sleep(seconds)
        i1, t1 = snap()
        return round(100.0 * (1 - (i1 - i0) / max(1, t1 - t0)), 1)

    def windows_of(pid: int) -> list[tuple[int, str]]:
        found: list[tuple[int, str]] = []

        def cb(hwnd, _):
            p = W.DWORD()
            U32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
            if p.value == pid and U32.IsWindowVisible(hwnd):
                b = ctypes.create_unicode_buffer(512)
                U32.GetWindowTextW(hwnd, b, 512)
                found.append((hwnd, b.value))
            return True
        U32.EnumWindows(WNDENUMPROC(cb), 0)
        return found


def scope_of(image: str) -> str:
    n = Path(image).name.lower()
    if n in ("rscript.exe", "rterm.exe", "r.exe"):
        return "r"
    if n in ("statexplore.exe", "python.exe", "pythonw.exe"):
        return "app"
    return "other"


class Tree:
    """One measured process tree in a kill-on-close Job Object; exact per-process accounting."""

    def __init__(self, cmd: list[str], cwd: Path, env: dict[str, str], stdout: Path | None = None,
                 timeout: float = 3600.0, console: bool = True):
        self.cmd, self.cwd, self.env, self.stdout, self.timeout, self.console = cmd, cwd, env, stdout, timeout, console
        self.handles: dict[int, int] = {}
        self.order: list[int] = []
        self.timed_out = False
        self.orphans_killed = False
        self.stalled: set[int] = set()
        self.names: dict[int, str] = {}

    def _poll(self) -> None:
        lst = PIDLIST()
        if K32.QueryInformationJobObject(self.job, 3, ctypes.byref(lst), ctypes.sizeof(lst), None):
            for i in range(lst.InList):
                pid = int(lst.Ids[i])
                if pid not in self.handles:
                    h = K32.OpenProcess(QUERY_LIMITED | SYNCHRONIZE, False, pid)
                    if h:
                        self.handles[pid] = h
                        self.order.append(pid)
                        self.names[pid] = image_name(h)      # while alive: the name is not readable after exit

    def run(self, on_start=None) -> dict:
        self.job = K32.CreateJobObjectW(None, None)
        lim = EXT_LIMIT()
        lim.Basic.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE: nothing outlives the measurement
        K32.SetInformationJobObject(self.job, 9, ctypes.byref(lim), ctypes.sizeof(lim))
        flags = 0x4 | (0x08000000 if self.console else 0)      # CREATE_SUSPENDED | CREATE_NO_WINDOW
        out = open(self.stdout, "wb") if self.stdout else subprocess.DEVNULL
        t0 = time.perf_counter()
        try:
            p = subprocess.Popen(self.cmd, cwd=str(self.cwd), env=self.env, stdout=out, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, creationflags=flags)
            K32.AssignProcessToJobObject(self.job, int(p._handle))
            NTDLL.NtResumeProcess(int(p._handle))
            self.root = p.pid
            self._poll()
            extra = on_start(self, p, t0) if on_start else None
            last_check = t0
            while p.poll() is None:
                self._poll()
                if time.perf_counter() - last_check > 5:      # stall diagnosis: a process alive > 120 s with 0 CPU
                    last_check = time.perf_counter()
                    for pid in self.order:
                        u = proc_usage(self.handles[pid])
                        if u["exit"] is None and u["cpu_s"] == 0 and (filetime_now() - u["created_ft"]) > 120e7:
                            self.stalled.add(pid)
                if time.perf_counter() - t0 > self.timeout:
                    self.timed_out = True
                    K32.TerminateJobObject(self.job, 1)
                    break
                time.sleep(0.05)
            p.wait()
            wall = time.perf_counter() - t0
            acc = ACCOUNTING()
            for _ in range(600):            # children (R worker) finish their shutdown; up to 30 s
                self._poll()
                K32.QueryInformationJobObject(self.job, 1, ctypes.byref(acc), ctypes.sizeof(acc), None)
                if acc.ActiveProcesses == 0:
                    break
                time.sleep(0.05)
            if acc.ActiveProcesses:
                self.orphans_killed = True
                K32.TerminateJobObject(self.job, 1)
                time.sleep(0.5)
            tree_wall = time.perf_counter() - t0
            K32.QueryInformationJobObject(self.job, 1, ctypes.byref(acc), ctypes.sizeof(acc), None)
            K32.QueryInformationJobObject(self.job, 9, ctypes.byref(lim), ctypes.sizeof(lim), None)
            procs = []
            for pid in self.order:
                u = proc_usage(self.handles[pid])
                u["image"] = u["image"] or self.names.get(pid, "")
                sc = scope_of(u["image"])                   # a root Rscript (replay) is R scope, not app
                u["pid"], u["scope"] = pid, ("app" if pid == self.root and sc != "r" else sc)
                procs.append(u)
                K32.CloseHandle(self.handles[pid])
        finally:
            if self.stdout:
                out.close()
            K32.CloseHandle(self.job)
        rec = {"cmd": self.cmd, "exit": p.returncode, "wall_s": round(wall, 3), "tree_wall_s": round(tree_wall, 3),
               "timed_out": self.timed_out, "orphans_killed": self.orphans_killed,
               "stalled_zero_cpu_pids": sorted(self.stalled),
               "job": {"cpu_s": round((acc.TotalUserTime + acc.TotalKernelTime) / 1e7, 3),
                       "processes": acc.TotalProcesses, "peak_job_commit_mb": round(lim.PeakJobMemoryUsed / 2**20, 1),
                       "peak_process_commit_mb": round(lim.PeakProcessMemoryUsed / 2**20, 1),
                       "untracked_processes": acc.TotalProcesses - len(procs)},
               "processes": procs, "extra": extra}
        for sc in ("app", "r", "other"):
            ps = [x for x in procs if x["scope"] == sc]
            rec[sc] = {"n": len(ps), "cpu_s": round(sum(x["cpu_s"] for x in ps), 3),
                       "peak_ws_mb_max": max((x["peak_ws_mb"] for x in ps), default=0.0),
                       "peak_commit_mb_max": max((x["peak_commit_mb"] for x in ps), default=0.0)}
        return rec


def machine_load() -> dict:
    """Other R / Python / StatExplore processes on the machine and system CPU busy % over 1 s."""
    names = {"rscript.exe": 0, "rterm.exe": 0, "python.exe": 0, "statexplore.exe": 0}
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=30).stdout
        for line in out.splitlines():
            n = line.split('","')[0].strip('"').lower()
            if n in names:
                names[n] += 1
    except Exception as e:  # noqa: BLE001
        names["error"] = str(e)
    names["python.exe"] = max(0, names.get("python.exe", 0) - 1)      # this harness itself
    return {"cpu_busy_pct": cpu_busy(1.0) if os.name == "nt" else None, "processes": names}


def is_loaded(ld: dict) -> bool:
    p = ld.get("processes", {})
    return bool(p.get("rscript.exe") or p.get("rterm.exe") or p.get("python.exe") or p.get("statexplore.exe")
                or (ld.get("cpu_busy_pct") or 0) > LOAD_CPU_BUSY)


# ======================================================================================================================
# fixture (identical to tools/sx_bench140a3.make_data)
# ======================================================================================================================
def make_fixture(folder: Path, n: int) -> Path:
    import numpy as np

    rng = np.random.default_rng(SEED)
    x1, x2, x3 = rng.normal(size=n), rng.uniform(-1, 1, n), rng.normal(size=n)
    g4 = rng.integers(0, 4, n)
    g2 = g4 % 2
    y = 1 + 0.5 * x1 - 0.3 * x2 + 0.2 * g4 + rng.normal(size=n) * (0.7 + 0.3 * np.abs(x1))
    pos = np.exp(0.2 + 0.3 * x1 - 0.1 * x2) * rng.gamma(4.0, 0.25, n)
    count = rng.poisson(np.exp(0.3 + 0.4 * x1 - 0.2 * x2))
    b = (rng.uniform(size=n) < 1 / (1 + np.exp(-0.4 * x1))).astype(int)
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"bench_{n}.csv"
    lines = ["y,x1,x2,x3,pos,count,b,g2,g4"] + [
        f"{float(y[i])!r},{float(x1[i])!r},{float(x2[i])!r},{float(x3[i])!r},{float(pos[i])!r},{int(count[i])},{int(b[i])},"
        f"{'AB'[g2[i]]},G{g4[i] + 1}" for i in range(n)]
    f.write_bytes(("\n".join(lines) + "\n").encode("ascii"))
    return f


def cmd_selfcheck(a) -> int:
    """Source-side proof that this harness's workloads and fixture are those of sx_bench140a3."""
    import tempfile

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sx_bench140a3 as ref

    ok = True
    for name in ("INH", "NEW", "MEASURES"):
        same = getattr(ref, name) == globals()[name]
        print(f"{name}: {'identical' if same else 'DIFFERENT'}")
        ok &= same
    import ast
    import inspect

    src = inspect.getsource(ref.design)
    node = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Assign) and n.targets[0].id == "specs")
    same = eval(ast.get_source_segment(src, node.value), {"dict": dict}) == DESIGN_SPECS   # noqa: S307 - own repo
    print(f"DESIGN specs: {'identical' if same else 'DIFFERENT'}")
    ok &= same
    d1, d2 = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
    for n in [int(x) for x in a.size.split(",")]:
        h1, h2 = sha256(ref.make_data(d1, n)), sha256(make_fixture(d2, n))
        print(f"fixture n={n}: sx_bench140a3 {h1}  harness {h2}  {'identical' if h1 == h2 else 'DIFFERENT'}")
        ok &= h1 == h2
    print("SELFCHECK", "PASS" if ok else "FAIL")
    return 0 if ok else 1


# ======================================================================================================================
# prepare: verify the artifact and build the bytecode host (tier B)
# ======================================================================================================================
def artifact_identity(portable: Path) -> dict:
    exe = portable / "StatExplore.exe"
    b = portable / "_internal" / "statexplore" / "_build.json"
    return {"portable": str(portable), "exe_sha256": sha256(exe), "exe_bytes": exe.stat().st_size,
            "build": json.loads(b.read_text(encoding="utf-8")) if b.is_file() else None,
            "rscript": str(portable / "R" / "bin" / "x64" / "Rscript.exe"),
            "rscript_sha256": sha256(portable / "R" / "bin" / "x64" / "Rscript.exe"),
            "rlib": str(portable / "rlib"),
            "worker_r_sha256": sha256(portable / "_internal" / "statexplore" / "r" / "worker.R")}


def cmd_prepare(a) -> int:
    portable, work = Path(a.portable).resolve(), Path(a.work).resolve()
    host = work / f"host_{a.label}"
    ident = artifact_identity(portable)
    man = host / "HOST_MANIFEST.json"
    if man.is_file() and not a.force:
        old = json.loads(man.read_text(encoding="utf-8"))
        if old.get("artifact", {}).get("exe_sha256") == ident["exe_sha256"] and old.get("complete"):
            print(f"host {host} already built for exe {ident['exe_sha256'][:16]}")
            return 0
        raise SystemExit(f"{host} exists for another artifact or is incomplete; use --force to rebuild")
    if a.zip:
        z = sha256(Path(a.zip))
        ident["zip"], ident["zip_sha256"] = a.zip, z
        if a.zip_sha256 and z != a.zip_sha256.lower():
            raise SystemExit(f"archive hash mismatch: {z} != {a.zip_sha256}")
    pyver = (ident["build"] or {}).get("python")
    if pyver != platform.python_version():
        raise SystemExit(f"refused: the frozen build used Python {pyver}; this interpreter is {platform.python_version()}"
                         " (the host must be the same CPython version)")
    base_exe = Path(getattr(sys, "_base_executable", sys.executable))
    if host.exists():
        shutil.rmtree(host)
    t0 = time.perf_counter()
    shutil.copytree(portable / "_internal", host)          # native extensions, python311.dll, data files (unchanged)
    from PyInstaller.archive.readers import CArchiveReader
    import importlib._bootstrap_external as be

    car = CArchiveReader(str(portable / "StatExplore.exe"))
    pyz = car.open_embedded_archive("PYZ.pyz")
    counts = {"module": 0, "package": 0, "namespace": 0, "other": 0}
    digest = hashlib.sha256()
    for name in sorted(pyz.toc):
        typ = pyz.toc[name][0]
        parts = name.split(".")
        if typ == 3:                                       # namespace package: a directory
            (host.joinpath(*parts)).mkdir(parents=True, exist_ok=True)
            counts["namespace"] += 1
            continue
        if typ not in (0, 1):
            counts["other"] += 1
            continue
        code = pyz.extract(name)
        dest = host.joinpath(*parts, "__init__.pyc") if typ == 1 else host.joinpath(*parts[:-1], parts[-1] + ".pyc")
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = bytes(be._code_to_timestamp_pyc(code, 0, 0))
        dest.write_bytes(data)
        digest.update(name.encode() + b"\0" + data)
        counts["package" if typ == 1 else "module"] += 1
    import marshal

    for name, entry in car.toc.items():         # bootstrap modules kept outside the PYZ (e.g. `struct`)
        if entry[-1] == "m" and not name.startswith("pyimod"):
            data = car.extract(name)
            code = marshal.loads(data) if isinstance(data, (bytes, bytearray)) else data
            pyc = bytes(be._code_to_timestamp_pyc(code, 0, 0))
            (host / f"{name}.pyc").write_bytes(pyc)
            digest.update(name.encode() + b"\0" + pyc)
            counts.setdefault("carchive_module", 0)
            counts["carchive_module"] += 1
    shutil.copy2(base_exe, host / "python.exe")
    (host / "python311._pth").write_text("base_library.zip\n.\n", encoding="ascii")
    probe = subprocess.run([str(host / "python.exe"), "-B", "-c",
                            "import sys,statexplore,numpy,pandas;print(statexplore.__version__,"
                            "getattr(statexplore,'__candidate__',''),statexplore.__file__,sys.version.split()[0],"
                            "numpy.__version__,pandas.__version__,sys.flags.isolated,sys.path)"],
                           capture_output=True, text=True, cwd=str(host), timeout=300)
    rec = {"harness": LABEL, "created": now(), "artifact": ident, "host": str(host),
           "host_python": {"source": str(base_exe), "sha256": sha256(host / "python.exe"),
                           "version": platform.python_version()},
           "pyz_entries": len(pyz.toc), "extracted": counts, "pyc_tree_sha256": digest.hexdigest(),
           "probe_exit": probe.returncode, "probe": (probe.stdout + probe.stderr).strip()[-2000:],
           "seconds": round(time.perf_counter() - t0, 1), "complete": probe.returncode == 0}
    dump(man, rec)
    print(json.dumps({k: rec[k] for k in ("host", "pyz_entries", "extracted", "probe_exit", "probe", "seconds")},
                     indent=1))
    return 0 if rec["complete"] else 1


def cmd_fixture(a) -> int:
    f = make_fixture(Path(a.work) / "fixtures", a.size)
    print(f, sha256(f))
    return 0


# ======================================================================================================================
# tier B inner: runs INSIDE the bytecode host (artifact's own statexplore). stdlib + statexplore only.
# ======================================================================================================================
def _tables(res) -> list:
    out = []
    for t in getattr(res, "tables", []) or []:
        rows = [[(c if isinstance(c, (int, float, str, bool)) or c is None else str(c)) for c in r] for r in t.rows]
        out.append({"name": t.name, "columns": list(t.columns), "rows": rows})
    return out


def _digest(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str, allow_nan=True).encode()).hexdigest()


class Phase:
    """Per-phase wall, app CPU and the R worker's CPU / running peak (from its process handle)."""

    def __init__(self, rec: dict):
        self.rec, self.wpid, self.wh = rec, None, None

    def bind_worker(self, w) -> None:
        p = getattr(w, "_proc", None)
        if p is not None and os.name == "nt":
            self.wpid = p.pid
            self.wh = K32.OpenProcess(QUERY_LIMITED | SYNCHRONIZE, False, p.pid)
            self.rec.setdefault("r_worker_pids", []).append(p.pid)

    def r(self) -> dict | None:
        return proc_usage(self.wh) if self.wh else None

    def __call__(self, name: str, fn):
        r0, c0 = self.r(), time.process_time()
        t0 = time.perf_counter()
        err = None
        try:
            val = fn()
        except Exception as e:  # noqa: BLE001 - recorded; never a timing
            val, err = None, f"{type(e).__name__}: {str(e)[:300]}"
        ph = {"wall_s": round(time.perf_counter() - t0, 4), "app_cpu_s": round(time.process_time() - c0, 4)}
        if os.name == "nt":
            me = self_usage()
            ph["app_peak_ws_mb_running"], ph["app_ws_mb"] = me["peak_ws_mb"], me["ws_mb"]
        r1 = self.r()
        if r0 and r1:
            ph["r_cpu_s"] = round(r1["cpu_s"] - r0["cpu_s"], 4)
            ph["r_peak_ws_mb_running"], ph["r_ws_mb"] = r1["peak_ws_mb"], r1["ws_mb"]
        if err:
            ph = {"error": err}
        self.rec["phases"][name] = ph
        return val


def cmd_inner(a) -> int:
    t_main = time.perf_counter()
    rec: dict = {"harness": LABEL, "tier": "B frozen-bytecode", "started": now(), "phases": {}, "results": {},
                 "python": sys.version, "executable": sys.executable, "isolated": sys.flags.isolated,
                 "frozen_attr": bool(getattr(sys, "frozen", False))}
    if os.name == "nt":                      # interpreter start -> harness main (process creation time)
        rec["interpreter_start_s"] = round((filetime_now() - self_usage()["created_ft"]) / 1e7, 3)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        return _inner_body(a, rec, out, t_main)
    except BaseException as e:  # noqa: BLE001 - recorded in inner.json; never a timing
        import traceback

        rec["fatal"] = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-3000:]}"
        dump(out / "inner.json", rec)
        return 1


def _inner_body(a, rec: dict, out: Path, t_main: float) -> int:
    ph = Phase(rec)

    def imports():
        import statexplore
        from statexplore.analysis.builders import BY_KEY  # noqa: F401
        from statexplore.analysis.framework import run_analysis  # noqa: F401
        from statexplore.analysis.session import RSession  # noqa: F401
        from statexplore.core.importers import import_file  # noqa: F401
        from statexplore.rbridge.worker import RWorker  # noqa: F401
        return statexplore
    sx = ph("import_modules", imports)
    if sx is None:
        dump(out / "inner.json", rec)
        return 1
    rec["app_version"] = sx.__version__
    rec["app_candidate"] = getattr(sx, "__candidate__", None)
    rec["module_file"] = sx.__file__
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.framework import run_analysis
    from statexplore.analysis.session import RSession
    from statexplore.core.importers import import_file
    from statexplore.rbridge.worker import RWorker

    fixture = Path(a.fixture)
    rec["fixture"] = {"path": str(fixture), "sha256": sha256(fixture), "rows": a.size}

    def load_dataset():
        d = import_file(fixture)
        for v, m in MEASURES.items():
            d.set_variable_field(v, "measure", m)
        return d
    d = ph("data_import", load_dataset)
    rec["dataset_rows"] = None if d is None else int(len(d.raw))
    w = RWorker(Path(a.rscript))
    ph("r_worker_start", w.start)
    ph.bind_worker(w)
    results = {}
    try:
        s = RSession(w, out / "session")
        ph("data_load", lambda: s.ensure_data(d))
        for key, roles, opts in INH + NEW:
            if key not in BY_KEY:
                rec["results"][key] = {"skipped": "not in this version"}
                continue
            got = ph(f"fit.{key}", lambda: run_analysis(s, d, BY_KEY[key], roles, opts))
            if got is None:
                continue
            res, art = got
            results[key] = (res, art)
            tabs = _tables(res)
            rec["results"][key] = {"status": res.status.value, "id": res.id, "tables_sha256": _digest(tabs),
                                   "identity_sha256": _digest(res.values.get("identity")),
                                   "tables": tabs if key in A4_CORE else None,
                                   "n_tables": len(tabs)}
        rr = ph.r()
        rec["r_worker_final"] = rr
    finally:
        ph("r_worker_stop", w.stop)
    from statexplore.analysis import reporting

    for key in A4_CORE:
        if key in results:
            rep = ph(f"report.{key}", lambda: reporting.render(results[key][0]))
            if rep is not None:
                rec["results"][key]["report_sha256"] = _digest(getattr(rep, "sections", str(rep)))
    from statexplore.core.project import Project

    proj = Project(d)
    for key, (res, art) in results.items():
        proj.add_result(res, art)
    core_ids = {results[k][0].id: k for k in A4_CORE if k in results}
    exp_dir = out / "export"
    exp_dir.mkdir(exist_ok=True)
    formats = {"xlsx", "docx", "R"}
    rec["export_formats"] = sorted(formats)

    def do_export():
        from statexplore.export.exporters import export
        return export(proj, list(core_ids), exp_dir, formats, include_data=True)
    files = ph("export", do_export) or []
    rec["export_files"] = len(files)
    renv = dict(os.environ, R_LIBS=a.rlib, R_LIBS_USER=a.rlib, LANGUAGE="en")
    for rid, key in core_ids.items():
        scripts = [Path(p) for p in files if Path(p).suffix == ".R" and rid in Path(p).name]
        if not scripts:
            rec["phases"][f"replay.{key}"] = {"error": "no exported R script for this result"}
            continue
        sc = scripts[0]
        for mode, args in (("direct", [sc.name]), ("source", ["-e", f"source('{sc.name}')"])):
            tr = Tree([a.rscript, "--vanilla", *args], sc.parent, renv, stdout=out / f"replay_{key}_{mode}.txt",
                      timeout=1800).run()
            outs = sorted(sc.parent.glob(f"result_{rid}.json"))
            rec["phases"][f"replay_{mode}.{key}"] = {
                "wall_s": tr["wall_s"], "r_cpu_s": tr["r"]["cpu_s"], "r_peak_ws_mb": tr["r"]["peak_ws_mb_max"],
                "exit": tr["exit"], "timed_out": tr["timed_out"], "result_json": bool(outs)}
            for o in outs:
                o.unlink()
    from statexplore.core.project import Project as P2
    import inspect
    import tempfile

    backups = "backups" in inspect.signature(P2.save).parameters
    pdir = Path(tempfile.mkdtemp(dir=str(out)))

    def save():
        proj.save(pdir / "p.sxp")
        for _ in range(3):
            proj.save(pdir / "p.sxp", backups=3) if backups else proj.save(pdir / "p.sxp")
    ph("project_save_x4", save)
    rec["project_file_mb"] = round((pdir / "p.sxp").stat().st_size / 2**20, 2) if (pdir / "p.sxp").exists() else None
    q = ph("project_open", lambda: P2.open(pdir / "p.sxp"))
    rec["project_reopened"] = None if q is None else {"results": len(q.results), "rows": int(len(q.dataset.raw))}

    def design():
        from statexplore.design import power
        mins = {}
        for sp in DESIGN_SPECS:
            mins[sp["design"]] = power.solve_n(power.DesignSpec(**sp).validate()).min_n
        return mins
    rec["design_min_n"] = ph("design_engine_10", design)
    rec["main_s"] = round(time.perf_counter() - t_main, 3)
    rec["app_final"] = self_usage() if os.name == "nt" else None
    dump(out / "inner.json", rec)
    return 0


# ======================================================================================================================
# one repetition of one artifact
# ======================================================================================================================
def child_env(tmp: Path, extra: dict | None = None) -> dict:
    """The environment of every measured process: the launching environment minus developer variables that change
    behaviour, TEMP / TMP inside the run folder. The same for both artifacts."""
    env = {k: v for k, v in os.environ.items()
           if k.upper() not in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONIOENCODING", "OPENBLAS_NUM_THREADS",
                                "QT_QPA_PLATFORM", "R_LIBS", "R_LIBS_USER", "R_LIBS_SITE", "STATEXPLORE_RSCRIPT",
                                "STATEXPLORE_R_LIB", "VIRTUAL_ENV")}
    tmp.mkdir(parents=True, exist_ok=True)
    env["TEMP"] = env["TMP"] = str(tmp)
    env.update(extra or {})
    return env


def _gui_watch(tree: Tree, p, t0: float) -> dict:
    """Wait for the first visible main window ("StatExplore <version>") of the app process, then close it (WM_CLOSE)."""
    res = {"window_s": None, "title": None, "closed_by": None}
    deadline = t0 + 180
    while time.perf_counter() < deadline and p.poll() is None:
        # the main window title is "StatExplore <version>"; earlier helper windows titled just "StatExplore" do not
        # accept WM_CLOSE (observed in the dry run), so they are not the main window
        wins = [x for x in windows_of(p.pid) if re.match(r"StatExplore \d", x[1])]
        if wins:
            res["window_s"] = round(time.perf_counter() - t0, 3)
            res["title"] = wins[0][1]
            time.sleep(1.0)                              # let the event loop settle (no measurement)
            U32.PostMessageW(wins[0][0], 0x0010, 0, 0)   # WM_CLOSE
            res["closed_by"] = "WM_CLOSE"
            break
        time.sleep(0.05)
    if res["window_s"] is None:
        res["closed_by"] = "no window observed"
    return res


def ata_digest(folder: Path) -> dict:
    out: dict = {}
    try:
        st = json.loads((folder / "worker_status.json").read_text(encoding="utf-8"))
        out["worker_status"] = st.get("status")
    except Exception as e:  # noqa: BLE001
        out["worker_status"] = f"missing ({type(e).__name__})"
    try:
        r = json.loads((folder / "result.json").read_text(encoding="utf-8"))
        tabs = [{"name": t.get("name"), "columns": t.get("columns"), "rows": t.get("rows")} for t in r.get("tables", [])]
        out["tables_sha256"], out["tables"], out["status"] = _digest(tabs), tabs, r.get("status")
    except Exception as e:  # noqa: BLE001
        out["tables_sha256"] = f"missing ({type(e).__name__})"
    try:
        env = json.loads((folder / "environment.json").read_text(encoding="utf-8"))
        out["app_version"], out["frozen"] = env.get("app_version"), env.get("frozen")
        out["executable_sha256"] = env.get("executable_sha256")
    except Exception:  # noqa: BLE001
        pass
    return out


def kit_measurements(outdir: Path) -> dict:
    import csv
    import io
    import zipfile

    zips = sorted(outdir.glob("*.zip"))
    if not zips:
        return {"error": "no evidence ZIP"}
    with zipfile.ZipFile(zips[-1]) as z:
        names = z.namelist()

        def read(suffix):
            n = next((x for x in names if x == suffix), None) or \
                next((x for x in names if x.endswith("/" + suffix) and x.count("/") == 1), None)
            return z.read(n).decode("utf-8") if n else None
        meas = read("measurements.csv")
        res = read("results.json")
    m = {}
    if meas:
        for row in csv.DictReader(io.StringIO(meas)):
            mid = row.get("id") or row.get("measure_id") or row.get("mid") or next(iter(row.values()))
            m[mid] = {"value": row.get("value"), "unit": row.get("unit"), "name": row.get("name")}
    verdict, timings = None, {}
    if res:
        try:
            j = json.loads(res)
            verdict = {k: (j.get("verdict") or {}).get(k) for k in ("overall", "contract", "mode", "checks", "pass",
                                                                   "fail", "blocked", "completed")}
            timings = j.get("timings_s") or {}
        except Exception:  # noqa: BLE001
            verdict = None
    return {"zip": str(zips[-1]), "measurements": m, "verdict": verdict, "case_seconds": timings}


def run_one(label: str, portable: Path, work: Path, size: int, rep: str, tiers: set[str], kit: Path | None,
            kit_cases: str, sx001: Path) -> dict:
    portable = portable.resolve()
    exe = portable / "StatExplore.exe"
    rscript = portable / "R" / "bin" / "x64" / "Rscript.exe"
    rlib = portable / "rlib"
    rd = work / "runs" / f"{label}_rep{rep}"
    if rd.exists():
        shutil.rmtree(rd)
    rd.mkdir(parents=True)
    rec: dict = {"harness": LABEL, "label": label, "rep": rep, "size": size, "started": now(),
                 "artifact": {"portable": str(portable), "exe_sha256": sha256(exe)}, "load_start": machine_load(),
                 "tiers": {}, "metrics": {}, "identity": {}}
    M, I = rec["metrics"], rec["identity"]

    def tree_metrics(prefix: str, tr: dict) -> None:
        bad = [k for k in ("timed_out", "orphans_killed") if tr.get(k)]
        if tr.get("stalled_zero_cpu_pids"):
            bad.append(f"stalled zero-CPU processes {tr['stalled_zero_cpu_pids']}")
        if tr.get("exit") not in (0, None):
            bad.append(f"exit {tr['exit']}")
        if bad:
            rec.setdefault("anomalies", []).append(f"{prefix}: {', '.join(bad)}")
        M[f"{prefix}.wall_s"] = tr["wall_s"]
        M[f"{prefix}.app_cpu_s"] = tr["app"]["cpu_s"]
        M[f"{prefix}.app_peak_ws_mb"] = tr["app"]["peak_ws_mb_max"]
        if tr["r"]["n"]:
            M[f"{prefix}.r_cpu_s"] = tr["r"]["cpu_s"]
            M[f"{prefix}.r_peak_ws_mb"] = tr["r"]["peak_ws_mb_max"]
        M[f"{prefix}.job_cpu_s"] = tr["job"]["cpu_s"]

    if "E" in tiers:
        E = rec["tiers"]["E"] = {"label": "frozen-exe (unmodified StatExplore.exe)"}
        prof = rd / "E_profile_selftest"
        tr = Tree([str(exe), "--profile", str(prof), "--selftest"], rd, child_env(rd / "E_tmp_selftest"),
                  timeout=600, console=False).run()
        rep_txt = rd / "E_tmp_selftest" / "statexplore_selftest.txt"
        txt = rep_txt.read_text(encoding="utf-8") if rep_txt.is_file() else ""
        tr["selftest_ok"] = txt.strip().endswith("OK")
        tr["selftest_report"] = txt[-1500:]
        E["selftest"] = tr
        tree_metrics("E.selftest", tr)
        I["E.selftest.ok"] = tr["selftest_ok"] and tr["exit"] == 0
        prof = rd / "E_profile_gui"
        tr = Tree([str(exe), "--profile", str(prof)], rd, child_env(rd / "E_tmp_gui"), timeout=240,
                  console=False).run(on_start=_gui_watch)
        E["gui_launch"] = tr
        if tr["extra"] and tr["extra"]["window_s"] is not None:
            M["E.gui.first_window_s"] = tr["extra"]["window_s"]
            M["E.gui.app_peak_ws_mb"] = tr["app"]["peak_ws_mb_max"]
        I["E.gui.window_title"] = (tr["extra"] or {}).get("title")
        I["E.gui.clean_exit"] = tr["exit"] == 0 and not tr["timed_out"]
        for case in ATA_CASES:
            o = rd / f"E_ata_{case}"
            tr = Tree([str(exe), "--profile", str(rd / "E_profile_ata"), "--ata-pilot", "--case", case, "--dataset",
                       str(sx001), "--out", str(o), "--rscript", str(rscript), "--rlib", str(rlib)], rd,
                      child_env(rd / "E_tmp_ata"), timeout=900, console=False).run()
            tr["ata"] = ata_digest(o)
            E[f"ata.{case}"] = tr
            tree_metrics(f"E.ata.{case}", tr)
            I[f"E.ata.{case}.status"] = f"exit {tr['exit']} / {tr['ata'].get('worker_status')} / {tr['ata'].get('status')}"
            I[f"E.ata.{case}.tables_sha256"] = tr["ata"].get("tables_sha256")
            I[f"E.ata.{case}.tables"] = tr["ata"].get("tables")
    if "K" in tiers:
        Kr = rec["tiers"]["K"] = {"label": "frozen-exe acceptance kit (unmodified StatExplore.exe --acceptance)",
                                  "cases": kit_cases, "fixtures": str(kit) if kit else None}
        if not kit:
            Kr["error"] = "no --kit fixtures folder for this artifact"
        else:
            o = rd / "K_out"
            tr = Tree([str(exe), "--profile", str(rd / "K_profile"), "--acceptance", "--fixtures", str(kit), "--out",
                       str(o), "--only", kit_cases], rd, child_env(rd / "K_tmp"), timeout=3600, console=False).run()
            tr["kit"] = kit_measurements(o)
            Kr["run"] = tr
            tree_metrics("K.kit", tr)
            for mid, v in (tr["kit"].get("measurements") or {}).items():
                try:
                    M[f"K.{mid}"] = float(v["value"])
                except (TypeError, ValueError):
                    I[f"K.{mid}"] = v["value"]
            for cid, sec in (tr["kit"].get("case_seconds") or {}).items():
                M[f"K.case_s.{cid}"] = sec
            I["K.verdict"] = tr["kit"].get("verdict")
    if "B" in tiers:
        Bt = rec["tiers"]["B"] = {"label": "frozen-bytecode (artifact bytecode/libraries/R hosted by python.exe "
                                           "of the same CPython version)"}
        host = work / f"host_{label}"
        man = json.loads((host / "HOST_MANIFEST.json").read_text(encoding="utf-8"))
        if man["artifact"]["exe_sha256"] != rec["artifact"]["exe_sha256"]:
            raise SystemExit(f"host {host} was built for another exe")
        fixture = work / "fixtures" / f"bench_{size}.csv"
        o = rd / "B_inner"
        env = child_env(rd / "B_tmp", {"STATEXPLORE_RSCRIPT": str(rscript), "STATEXPLORE_R_LIB": str(rlib),
                                       "PYTHONIOENCODING": "utf-8"})
        tr = Tree([str(host / "python.exe"), "-B", "-X", "utf8", str(Path(__file__).resolve()), "inner", "--fixture",
                   str(fixture), "--size", str(size), "--out", str(o), "--rscript", str(rscript), "--rlib", str(rlib)],
                  host, env, stdout=rd / "B_inner_stdout.txt", timeout=7200).run()
        inner = json.loads((o / "inner.json").read_text(encoding="utf-8")) if (o / "inner.json").is_file() else {}
        Bt["process"] = tr
        Bt["inner"] = inner
        tree_metrics("B.process", tr)
        if "interpreter_start_s" in inner:
            M["B.interpreter_start_s"] = inner["interpreter_start_s"]
        for name, ph in (inner.get("phases") or {}).items():
            if "error" in ph:
                I[f"B.{name}.error"] = ph["error"]
                continue
            for k, v in ph.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in ("exit",):
                    M[f"B.{name}.{k}"] = v
            if "exit" in ph:
                I[f"B.{name}.ok"] = ph["exit"] == 0 and ph.get("result_json") and not ph.get("timed_out")
        for key, r in (inner.get("results") or {}).items():
            I[f"B.result.{key}.status"] = r.get("status", r.get("skipped"))
            I[f"B.result.{key}.tables_sha256"] = r.get("tables_sha256")
            if r.get("tables") is not None:
                I[f"B.result.{key}.tables"] = r["tables"]
        if inner.get("fatal") or not inner:
            I["B.fatal"] = inner.get("fatal") or "no inner.json written"
        I["B.app_version"] = f"{inner.get('app_version')} {inner.get('app_candidate') or ''}".strip()
        I["B.fixture_sha256"] = (inner.get("fixture") or {}).get("sha256")
        I["B.design_min_n"] = inner.get("design_min_n")
        I["B.project_reopened"] = inner.get("project_reopened")
    rec["load_end"] = machine_load()
    rec["loaded"] = is_loaded(rec["load_start"]) or is_loaded(rec["load_end"])
    rec["finished"] = now()
    dump(rd / "run.json", rec)
    return rec


def cmd_run(a) -> int:
    rec = run_one(a.label, Path(a.portable), Path(a.work), a.size, a.rep, set(a.tiers.replace("+", ",").split(",")),
                  Path(a.kit) if a.kit else None, a.kit_cases.replace("+", ","), Path(a.sx001))
    print(json.dumps({k: rec[k] for k in ("label", "rep", "loaded", "metrics")}, indent=1))
    return 0


# ======================================================================================================================
# R oracle (base R, independent of the app's code) for the four A4 analyses on the fixture
# ======================================================================================================================
ORACLE_R = r"""
a <- commandArgs(TRUE); d <- read.csv(a[1]); d$g2 <- factor(d$g2); d$g4 <- factor(d$g4)
ct <- cor.test(d$x1, d$y, method = "pearson")
wt <- t.test(y ~ g2, data = d, var.equal = FALSE)
av <- anova(lm(y ~ g4, data = d))
wa <- oneway.test(y ~ g4, data = d, var.equal = FALSE)
o <- list(cor_pair = c(r = unname(ct$estimate), t = unname(ct$statistic), lo = ct$conf.int[1], hi = ct$conf.int[2]),
          t_welch = c(t = unname(wt$statistic), df = unname(wt$parameter), lo = wt$conf.int[1], hi = wt$conf.int[2]),
          anova_oneway = c(F = av[["F value"]][1], df1 = av$Df[1], df2 = av$Df[2]),
          anova_welch = c(F = unname(wa$statistic), df1 = unname(wa$parameter[1]), df2 = unname(wa$parameter[2])))
writeLines(jsonlite::toJSON(lapply(o, as.list), digits = I(17), auto_unbox = TRUE), a[2])
"""


def run_oracle(portable: Path, fixture: Path, work: Path) -> dict:
    rs = portable / "R" / "bin" / "x64" / "Rscript.exe"
    f = work / "oracle.R"
    f.write_text(ORACLE_R, encoding="utf-8")
    out = work / f"oracle_{fixture.stem}.json"
    env = child_env(work / "oracle_tmp", {"R_LIBS": str(portable / "rlib")})
    r = subprocess.run([str(rs), "--vanilla", str(f), str(fixture), str(out)], capture_output=True, text=True, env=env,
                       timeout=600)
    if r.returncode or not out.is_file():
        return {"error": (r.stdout + r.stderr)[-1000:]}
    return {"values": json.loads(out.read_text(encoding="utf-8")), "rscript": str(rs),
            "kind": "oracle-R (base R stats::cor.test / t.test / anova(lm) / oneway.test; not the app's code)"}


def oracle_match(tables: list | None, values: dict, rel: float = 1e-9) -> dict:
    """Each oracle value must appear among the numeric cells of the app's result tables (relative 1e-9)."""
    cells = []
    for t in tables or []:
        for row in t.get("rows") or []:
            for c in row:
                if isinstance(c, (int, float)) and not isinstance(c, bool):
                    cells.append(float(c))
    out = {}
    for k, v in values.items():
        v = float(v)
        out[k] = any(abs(c - v) <= rel * max(1.0, abs(v)) for c in cells)
    return out


# ======================================================================================================================
# matched session and comparison report
# ======================================================================================================================
def cmd_matched(a) -> int:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    work = Path(a.work) if a.work else Path(a.work_root) / f"matched_{stamp}"
    work.mkdir(parents=True, exist_ok=True)
    tiers = set(a.tiers.replace("+", ",").split(","))
    arts = {a.a_label: (Path(a.a_portable), Path(a.a_kit) if a.a_kit else None),
            a.b_label: (Path(a.b_portable), Path(a.b_kit) if a.b_kit else None)} if a.b_portable else \
        {a.a_label: (Path(a.a_portable), Path(a.a_kit) if a.a_kit else None)}
    session = {"harness": LABEL, "harness_sha256": sha256(Path(__file__)), "started": now(), "work": str(work),
               "argv": sys.argv, "size": a.size, "reps": a.reps, "tiers": sorted(tiers), "warmup": a.warmup,
               "order": a.order, "kit_cases": a.kit_cases, "dry_run": a.dry_run,
               "machine": {"platform": platform.platform(), "processor": platform.processor(),
                           "cpus": os.cpu_count(), "python_outer": sys.version},
               "artifacts": {}, "load_at_start": machine_load()}
    for lab, (port, _) in arts.items():
        session["artifacts"][lab] = artifact_identity(port.resolve())
        if "B" in tiers:
            ns = argparse.Namespace(portable=str(port), label=lab, work=str(work), zip=None, zip_sha256=None,
                                    force=False)
            if cmd_prepare(ns):
                raise SystemExit(f"host build failed for {lab}")
            session["artifacts"][lab]["host"] = json.loads((work / f"host_{lab}" / "HOST_MANIFEST.json").read_text(
                encoding="utf-8"))
    fx = make_fixture(work / "fixtures", a.size)
    session["fixture"] = {"path": str(fx), "sha256": sha256(fx), "rows": a.size, "seed": SEED,
                          "generator": "tools/sx_bench140a3.make_data (verbatim copy; `selfcheck` proves bytes)"}
    first = next(iter(arts))
    session["oracle"] = run_oracle(arts[first][0].resolve(), fx, work)
    dump(work / "session.json", session)
    labs = list(arts)
    sched: list[tuple[str, str]] = []
    for i in range(a.warmup):
        sched += [(lab, f"w{i + 1}") for lab in labs]
    for i in range(a.reps):
        order = labs if (a.order == "ab" or i % 2 == 0) else list(reversed(labs))
        sched += [(lab, str(i + 1)) for lab in order]
    session["schedule"] = [f"{x}:{r}" for x, r in sched]
    dump(work / "session.json", session)
    for lab, rep in sched:
        print(f"[{now()}] {lab} rep {rep} ...", flush=True)
        r = run_one(lab, arts[lab][0], work, a.size, rep, tiers, arts[lab][1], a.kit_cases.replace("+", ","),
                    Path(a.sx001))
        print(f"[{now()}] {lab} rep {rep} done; loaded={r['loaded']}", flush=True)
    session["finished"] = now()
    dump(work / "session.json", session)
    ns = argparse.Namespace(work=str(work), a=labs[0], b=labs[1] if len(labs) > 1 else None)
    return cmd_compare(ns)


def _stats(xs: list[float]) -> dict:
    xs = sorted(xs)
    n = len(xs)
    med = xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2
    return {"n": n, "median": med, "min": xs[0], "max": xs[-1]}


def _same_values(ta: list | None, tb: list | None) -> tuple[str, int]:
    """IDENTICAL tables, or same numeric values on all common (table, column, row) cells, or MISMATCH."""
    if ta is None or tb is None:
        return "not recorded", 0
    if _digest(ta) == _digest(tb):
        return "IDENTICAL", sum(len(r) for t in ta for r in t["rows"])
    n = 0
    bmap = {t["name"]: t for t in tb}
    for t in ta:
        u = bmap.get(t["name"])
        if not u:
            continue
        for ci, col in enumerate(t["columns"]):
            if col not in u["columns"]:
                continue
            cj = u["columns"].index(col)
            for ra, rb in zip(t["rows"], u["rows"]):
                if ra[ci] != rb[cj]:
                    return f"MISMATCH ({t['name']} / {col}: {ra[ci]!r} vs {rb[cj]!r})", n
                n += 1
    return ("SAME VALUES ON COMMON CELLS (layout differs)" if n else "NO COMMON CELLS"), n


def cmd_compare(a) -> int:
    work = Path(a.work)
    session = json.loads((work / "session.json").read_text(encoding="utf-8"))
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((work / "runs").glob("*/run.json"))]
    runs = [r for r in runs if not str(r["rep"]).startswith("w")]           # warm-ups are never evidence
    labs = [a.a] + ([a.b] if a.b else [])
    by = {lab: [r for r in runs if r["label"] == lab] for lab in labs}
    keys = sorted({k for r in runs for k in r["metrics"]})
    rows, flags = [], []
    for k in keys:
        row = {"metric": k}
        for lab in labs:
            xs = [r["metrics"][k] for r in by[lab] if k in r["metrics"]]
            row[lab] = _stats(xs) if xs else None
        if len(labs) == 2 and row[labs[0]] and row[labs[1]]:
            ma, mb = row[labs[0]]["median"], row[labs[1]]["median"]
            row["abs_delta"] = mb - ma
            row["rel_delta"] = (mb - ma) / ma if ma else None
            is_mem = k.endswith("_mb") or "_mb_" in k
            floor = NOISE_FLOOR_MB if is_mem else NOISE_FLOOR_S
            f = []
            if row["rel_delta"] is not None and row["rel_delta"] > REGRESSION_REL and row["abs_delta"] >= floor:
                f.append(">20% REGRESSION")
            if not is_mem and k.endswith("_s") and row["abs_delta"] >= ABS_DELAY_S:
                f.append(f"ABSOLUTE DELAY >= {ABS_DELAY_S:g} s")
            row["flags"] = f
            if f:
                flags.append((k, f, row))
        rows.append(row)
    # identity / numerical results
    ident = []
    ikeys = sorted({k for r in runs for k in r["identity"]})
    oracle = (session.get("oracle") or {}).get("values") or {}
    for k in ikeys:
        vals = {lab: [r["identity"].get(k) for r in by[lab]] for lab in labs}
        stable = {lab: len({json.dumps(v, sort_keys=True, default=str) for v in vs}) <= 1 for lab, vs in vals.items()}
        ent = {"key": k, "stable_across_reps": stable}
        if k.endswith(".tables"):
            if len(labs) == 2:
                ent["between_artifacts"], ent["cells"] = _same_values(vals[labs[0]][0] if vals[labs[0]] else None,
                                                                      vals[labs[1]][0] if vals[labs[1]] else None)
            if k.startswith("B.result."):
                an = k.split(".")[2]
                if an in oracle:
                    ent["oracle"] = {lab: oracle_match(vs[0] if vs else None, oracle[an]) for lab, vs in vals.items()}
        else:
            ent["values"] = {lab: (vs[0] if vs else None) for lab, vs in vals.items()}
            if len(labs) == 2:
                ent["equal_between_artifacts"] = json.dumps(ent["values"][labs[0]], sort_keys=True, default=str) == \
                    json.dumps(ent["values"][labs[1]], sort_keys=True, default=str)
        ident.append(ent)
    loaded = [f"{r['label']} rep {r['rep']}" for r in runs if r.get("loaded")]
    anomalies = [f"{r['label']} rep {r['rep']}: {a}" for r in runs for a in r.get("anomalies", [])]
    rep = {"harness": LABEL, "generated": now(), "session": {k: session.get(k) for k in
                                                              ("started", "finished", "size", "reps", "tiers", "order",
                                                               "warmup", "fixture", "machine", "dry_run", "kit_cases")},
           "artifacts": session.get("artifacts"), "loaded_runs": loaded, "anomalies": anomalies, "metrics": rows, "flags": [
               {"metric": k, "flags": f} for k, f, _ in flags], "identity": ident, "oracle": session.get("oracle")}
    dump(work / "comparison.json", rep)
    md = _markdown(rep, labs, session)
    (work / "comparison.md").write_text(md, encoding="utf-8")
    import csv

    with open(work / "comparison.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["metric"] + [f"{lab}_{s}" for lab in labs for s in ("n", "median", "min", "max")]
                    + ["abs_delta", "rel_delta", "flags"])
        for r in rows:
            wr.writerow([r["metric"]] + [(r[lab] or {}).get(s) for lab in labs for s in ("n", "median", "min", "max")]
                        + [r.get("abs_delta"), r.get("rel_delta"), "; ".join(r.get("flags", []))])
    print(md)
    return 0


def _fmt(x) -> str:
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.4g}" if abs(x) < 1e4 else f"{x:.0f}"
    return str(x)


def _markdown(rep: dict, labs: list[str], session: dict) -> str:
    s = rep["session"]
    L = [f"# Matched performance comparison - {LABEL}", "",
         f"Generated {rep['generated']}; session {s.get('started')} .. {s.get('finished')}; rows {s.get('size')}; "
         f"repeats {s.get('reps')} (+{s.get('warmup')} warm-up per artifact, excluded); order {s.get('order')}; "
         f"tiers {', '.join(s.get('tiers') or [])}.", ""]
    if s.get("dry_run"):
        L += ["**DRY RUN - NOT EVIDENCE.** Harness plumbing check only (small size / single repetition and/or a loaded "
              "machine).", ""]
    if rep["loaded_runs"]:
        L += [f"**LOADED runs (not acceptance evidence): {', '.join(rep['loaded_runs'])}.** Another R / Python / "
              "StatExplore process was running or system CPU was > 25 % busy at the start or end of these runs.", ""]
    if rep.get("anomalies"):
        L += ["**Anomalies (the affected metrics are not evidence; investigate / re-run):**", "",
              *[f"- {x}" for x in rep["anomalies"]], ""]
    L += ["## Artifacts", "", "| Label | exe SHA-256 | version / commit | portable |", "|---|---|---|---|"]
    for lab, art in (rep.get("artifacts") or {}).items():
        b = art.get("build") or {}
        L.append(f"| {lab} | `{art['exe_sha256']}` | {b.get('version')} {b.get('candidate', '')} / "
                 f"{(b.get('commit') or '')[:12]} | `{art['portable']}` |")
    L += ["", "Tiers: **E** = unmodified StatExplore.exe entry points (selftest, GUI launch, `--ata-pilot` on the pinned "
          "40-row SX001 fixture); **K** = unmodified exe `--acceptance` kit cases (own kit fixtures); **B** = the "
          "artifact's own frozen bytecode, libraries and packaged R hosted by python.exe of the same CPython version "
          "(not the exe; the sx_bench140a3 workloads at the stated row count).", "",
          f"Flags: `>20% REGRESSION` = median of {labs[-1]} more than 20 % above {labs[0]} AND at least "
          f"{NOISE_FLOOR_S} s / {NOISE_FLOOR_MB} MB more; `ABSOLUTE DELAY` = median time at least {ABS_DELAY_S} s more. "
          "Flags require investigation; there is no automatic exception (42A-05).", ""]
    L += ["## Flags", ""]
    L += [f"- `{f['metric']}`: {', '.join(f['flags'])}" for f in rep["flags"]] or ["- none"]
    L += ["", "## Metrics (median [min - max] over repeats)", ""]
    hdr = "| metric | " + " | ".join(labs) + (" | abs delta | rel delta | flags |" if len(labs) == 2 else " |")
    L += [hdr, "|" + "---|" * (hdr.count("|") - 1)]
    for r in rep["metrics"]:
        cells = []
        for lab in labs:
            st = r.get(lab)
            cells.append("-" if not st else f"{_fmt(st['median'])} [{_fmt(st['min'])} - {_fmt(st['max'])}] n={st['n']}")
        extra = ""
        if len(labs) == 2:
            rd = r.get("rel_delta")
            extra = f" | {_fmt(r.get('abs_delta'))} | {'-' if rd is None else f'{100 * rd:+.1f} %'} | " \
                    f"{', '.join(r.get('flags', []))}"
        L.append(f"| `{r['metric']}` | " + " | ".join(cells) + extra + " |")
    L += ["", "## Numerical and identity results", "",
          "Tables: compared between artifacts (IDENTICAL, or same values on every common table/column cell when a "
          "corrected candidate added columns/notes, or MISMATCH). Oracle: each base-R oracle value (session.json) must "
          "appear among the app's result cells (relative 1e-9). Stable = the same value in every repeat.", ""]
    for e in rep["identity"]:
        bits = [f"stable {e['stable_across_reps']}"]
        if "between_artifacts" in e:
            bits.append(f"between artifacts: {e['between_artifacts']} ({e['cells']} cells)")
        if "oracle" in e:
            bits.append(f"oracle: {e['oracle']}")
        if "values" in e:
            v = json.dumps(e["values"], default=str)
            bits.append(f"values {v[:300]}")
            if "equal_between_artifacts" in e:
                bits.append(f"equal {e['equal_between_artifacts']}")
        L.append(f"- `{e['key']}`: " + "; ".join(bits))
    L += ["", "## Differences from the source harness tools/sx_bench140a3.py", "",
          *[ln.strip() for ln in __doc__.split("DIFFERENCES between this harness and tools/sx_bench140a3.py "
                                               "(recorded in every report):")[1].strip().splitlines()], ""]
    return "\n".join(L)


# ======================================================================================================================
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="sx_bench_frozen", description=LABEL)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--portable", required=True)
    p.add_argument("--label", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--zip")
    p.add_argument("--zip-sha256")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("fixture")
    p.add_argument("--work", required=True)
    p.add_argument("--size", type=int, default=100_000)
    p = sub.add_parser("selfcheck")
    p.add_argument("--size", default="500,100000")
    p = sub.add_parser("inner")
    p.add_argument("--fixture", required=True)
    p.add_argument("--size", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--rscript", required=True)
    p.add_argument("--rlib", required=True)
    for name in ("run", "matched"):
        p = sub.add_parser(name)
        p.add_argument("--size", type=int, default=100_000)
        p.add_argument("--tiers", default="E,B,K")
        p.add_argument("--kit-cases", default=KIT_CASES_DEFAULT)
        p.add_argument("--sx001", default=DEFAULT_SX001)
        if name == "run":
            p.add_argument("--label", required=True)
            p.add_argument("--portable", required=True)
            p.add_argument("--work", required=True)
            p.add_argument("--rep", default="1")
            p.add_argument("--kit")
        else:
            p.add_argument("--a-label", default="beta1")
            p.add_argument("--a-portable", required=True)
            p.add_argument("--a-kit")
            p.add_argument("--b-label", default="beta2")
            p.add_argument("--b-portable")
            p.add_argument("--b-kit")
            p.add_argument("--work-root", default=r"E:\sx_b2_work\perf\runs")
            p.add_argument("--work")
            p.add_argument("--reps", type=int, default=3)
            p.add_argument("--warmup", type=int, default=1)
            p.add_argument("--order", choices=("ab", "abba"), default="ab")
            p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("compare")
    p.add_argument("--work", required=True)
    p.add_argument("--a", default="beta1")
    p.add_argument("--b", default="beta2")
    a = ap.parse_args(argv)
    if a.cmd == "compare" and a.b and not any((Path(a.work) / "runs").glob(f"{a.b}_rep*")):
        a.b = None
    return {"prepare": cmd_prepare, "fixture": cmd_fixture, "selfcheck": cmd_selfcheck, "inner": cmd_inner,
            "run": cmd_run, "matched": cmd_matched, "compare": cmd_compare}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
