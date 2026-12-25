"""Consolidated acceptance runner: the automatable parts of owner tests 55-61, the owner R diagnostic and the realized
view identity case in one unattended run.

    StatExplore.exe --acceptance [--fixtures DIR] [--out DIR] [--only 55,57] [--quick]
                                 [--expect-build ID] [--expect-sha256 HEX]
    python -m statexplore --acceptance ...          (source checkout)

Every check records the case, a STABLE check id (declared in `contract.INVENTORY`), what was checked, the expected and
actual values, the tolerance, the execution kind, PASS / FAIL / BLOCKED and evidence (dynamic ids, measured values).
Execution kinds are labelled, never mixed up:
  app+R     the application ran real R fits (same code paths as the GUI, no window)
  oracle-R  an independent R calculation written here (base R / geepack / lme4 calls, not the app's code)
  app       application logic without R (identity, grammar, exports, ledgers)
  script-R  a script EXPORTED by the application, run in a fresh Rscript (exit status and its own check report)

Fail-closed (v1.4.0-alpha.1, AUD136-03 / AUD136-04): the run succeeds (exit 0) only when the fixtures match the release
pin (checked BEFORE R starts; otherwise nothing is fitted), the runtime is the expected one (when stated), every
requested case was attempted and completed, every mandatory check id of the versioned contract was recorded exactly
once and PASSED, no unexpected check was recorded, and every mandatory measurement exists. Timings are measurements,
never a PASS. Unknown or no requested cases fail. A quick or targeted run is labelled as NOT a full release acceptance.
The run writes one timestamped evidence ZIP (results.csv / results.json / measurements.csv / coverage.json /
summary.md / environment.json / fixture_preflight.json / logs / artifacts / SHA256SUMS.txt of exactly the files in the
ZIP, and an explicit list of any file omitted); a packaging error keeps the work folder and writes an error log.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path
from typing import Any

from . import contract
from .integrity import FixtureError, preflight, sha256_file

KINDS = ("app+R", "oracle-R", "app", "script-R")
ZIP_FILE_LIMIT = 60_000_000


class Ctx:
    def __init__(self, fixtures: Path, work: Path, quick: bool, staged: dict[str, Path] | None = None,
                 pins: dict[str, str] | None = None):
        self.fixtures, self.work, self.quick = fixtures, work, quick
        self.staged = dict(staged or {})
        self.pins = dict(pins if pins is not None else contract.PINNED_FIXTURES)
        self.rows: list[dict[str, Any]] = []
        self.measures: list[dict[str, Any]] = []
        self.case = ""
        self.log_lines: list[str] = []
        self._rscript: Path | None = None
        self.live: Path | None = None

    # ---- recording ----
    def log(self, text: str) -> None:
        line = f"[{_dt.datetime.now().strftime('%H:%M:%S')}] {self.case}: {text}"
        self.log_lines.append(line)
        print(line, flush=True)
        if self.live is not None:        # progress file (the windowed executable has no console)
            with open(self.live, "a", encoding="utf-8") as f:
                f.write(line + "\n")

    def check(self, check_id: str, name: str, expected: Any, actual: Any, *, ok: bool | None = None,
              tol: str = "exact", kind: str = "app", evidence: str = "") -> bool:
        if ok is None:
            ok = expected == actual
        # only a real boolean True passes: any other value (a string, a list, None) is a FAIL, never truthy-passed
        import numpy as np

        ok = isinstance(ok, (bool, np.bool_)) and bool(ok)
        self.rows.append({"case": self.case, "check_id": check_id, "check": name, "expected": _txt(expected),
                          "actual": _txt(actual), "tolerance": tol, "kind": kind, "status": "PASS" if ok else "FAIL",
                          "evidence": _txt(evidence)})
        self.log(f"{'PASS' if ok else 'FAIL'} [{check_id}] {name}: expected {_txt(expected)}, actual {_txt(actual)}")
        return bool(ok)

    def close(self, check_id: str, name: str, expected: float, actual: Any, abs_tol: float, *,
              kind: str = "app+R") -> bool:
        ok = actual is not None and isinstance(actual, (int, float)) and math.isfinite(actual) and \
            abs(float(actual) - expected) <= abs_tol
        return self.check(check_id, name, expected, actual, ok=ok, tol=f"abs {abs_tol:g}", kind=kind)

    def blocked(self, check_id: str, name: str, why: str) -> None:
        self.rows.append({"case": self.case, "check_id": check_id, "check": name, "expected": "", "actual": why,
                          "tolerance": "", "kind": "", "status": "BLOCKED", "evidence": ""})
        self.log(f"BLOCKED [{check_id}] {name}: {why}")

    def measure(self, mid: str, name: str, value: Any, unit: str) -> None:
        """A measurement (timing, memory): evidence only, never a PASS / FAIL."""
        self.measures.append({"case": self.case, "id": mid, "name": name, "value": value, "unit": unit})
        self.log(f"MEASURED [{mid}] {name}: {value} {unit}")

    # ---- resources ----
    def fx(self, name: str) -> Path:
        """The VERIFIED staged copy of a pinned fixture (re-hashed at every use: a copy changed after the preflight is
        refused). Unpinned names and unstaged fixtures are refused; the original folder is never read here."""
        if name not in self.pins:
            raise FixtureError(f"fixture {name} is not part of the pinned contract")
        p = self.staged.get(name)
        if p is None or not p.is_file():
            raise FixtureError(f"fixture {name} was not verified and staged by the preflight")
        got = sha256_file(p)
        if got != self.pins[name]:
            raise FixtureError(f"staged fixture {name} changed after the preflight (SHA-256 {got})")
        return p

    def dir(self, name: str) -> Path:
        d = self.work / "artifacts" / self.case / name
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def rscript(self) -> Path:
        if self._rscript is None:
            from ..rbridge.locate import find_rscript

            self._rscript = find_rscript()
            if self._rscript is None:
                raise RuntimeError("R not found (bundled R, STATEXPLORE_RSCRIPT, PATH or registry)")
        return self._rscript

    def r_env(self) -> dict[str, str]:
        from ..rbridge.locate import r_library

        lib = str(r_library())
        return dict(os.environ, R_LIBS=lib, R_LIBS_USER=lib, OPENBLAS_NUM_THREADS="1")

    def run_r(self, cwd: Path, script: str, timeout: int = 3600) -> subprocess.CompletedProcess:
        r = subprocess.run([str(self.rscript), "--vanilla", script], cwd=cwd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=self.r_env(),
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        logs = self.work / "logs"
        logs.mkdir(exist_ok=True)
        (logs / f"{self.case}_{Path(script).stem}_{int(time.time() * 1000) % 10**8}.log").write_text(
            f"cwd: {cwd}\nexit: {r.returncode}\n--- stdout ---\n{r.stdout}\n--- stderr ---\n{r.stderr}", encoding="utf-8")
        return r

    def oracle(self, code: str, name: str = "oracle") -> subprocess.CompletedProcess:
        d = self.dir("oracle")
        (d / f"{name}.R").write_text(code, encoding="utf-8")
        return self.run_r(d, f"{name}.R")

    def worker(self):
        from ..rbridge.worker import RWorker

        w = RWorker(str(self.rscript))
        w.start()
        return w


def _app_version() -> str:
    from .. import __version__

    return __version__


def _txt(x: Any) -> str:
    if isinstance(x, float):
        return repr(x)
    if isinstance(x, (dict, list, tuple)):
        try:
            return json.dumps(x, default=str)[:400]
        except Exception:  # noqa: BLE001
            return str(x)[:400]
    return str(x)[:400]


def _sha(p: Path) -> str:
    return sha256_file(p)


# ---- environment and runtime identity ---------------------------------------------------------------------------------

def environment(ctx: Ctx, start_r: bool = True) -> dict[str, Any]:
    from .. import __version__
    from ..export.exporters import build_id

    env: dict[str, Any] = {"statexplore": __version__, "build": build_id(), "frozen": bool(getattr(sys, "frozen", False)),
                           "executable": sys.executable, "python": platform.python_version(),
                           "os": platform.platform(), "machine": platform.machine(), "cpu_count": os.cpu_count(),
                           "started": _dt.datetime.now().isoformat(timespec="seconds"), "quick": ctx.quick,
                           "fixtures": str(ctx.fixtures), "contract": contract.CONTRACT_VERSION,
                           "fixture_set": contract.FIXTURE_SET}
    try:
        env["executable_sha256"] = _sha(Path(sys.executable))
    except OSError:
        pass
    try:
        import numpy as np
        import pandas as pd

        env["numpy"], env["pandas"] = np.__version__, pd.__version__
    except Exception:  # noqa: BLE001
        pass
    try:
        from ..rbridge.locate import r_library

        env["r_library"] = str(r_library())
    except Exception as e:  # noqa: BLE001
        env["r_library"] = f"unavailable: {e}"
    if not start_r:
        env["r"] = "not started (the fixture preflight or runtime identity failed: zero fits)"
        return env
    try:
        from ..discovery.engine import ENGINE_PACKAGES

        env["rscript"] = str(ctx.rscript)
        env["rscript_sha256"] = _sha(Path(ctx.rscript))
        w = ctx.worker()
        try:
            env["r"] = w.request("versions", {"packages": ENGINE_PACKAGES + ["geepack", "lme4"]}).result
        finally:
            w.stop()
    except Exception as e:  # noqa: BLE001
        env["r"] = f"unavailable: {e}"
    return env


def runtime_problems(env: dict[str, Any], expect_build: str | None, expect_sha: str | None) -> list[str]:
    """The runtime must be the one requested: exact build id / executable SHA-256 when stated, and - for the frozen
    application - the R bundled with that executable (never another installation found on the machine)."""
    out = []
    if expect_build:            # exact commit token ("1.4.0-alpha.1 (commit 5f3193c1a2b3)"), never a substring
        import re

        m = re.search(r"commit ([0-9a-f]{7,40})(\s*\+\s*local changes)?", str(env.get("build", "")))
        if not m or m.group(1) != expect_build or m.group(2):
            out.append(f"build {env.get('build')!r} is not exactly the expected commit {expect_build!r}")
    if expect_sha and str(env.get("executable_sha256", "")).lower() != expect_sha.lower():
        out.append(f"executable SHA-256 {env.get('executable_sha256')} is not the expected {expect_sha}")
    if env.get("frozen"):
        home = Path(str(env.get("executable", ""))).resolve().parent
        rs = env.get("rscript")
        if not rs:
            out.append("no R found for the frozen application")
        else:
            try:
                Path(str(rs)).resolve().relative_to(home)
            except ValueError:
                out.append(f"R {rs} is not the R bundled with this executable ({home})")
        try:
            Path(str(env.get("r_library", ""))).resolve().relative_to(home)
        except ValueError:
            out.append(f"R library {env.get('r_library')} is not the library bundled with this executable ({home})")
    return out


# ---- driver -----------------------------------------------------------------------------------------------------------

def r_processes() -> set:
    from .cases_v170 import _r_descendants

    return set(_r_descendants())


def kit_end_orphans(before: set, wait_s: float = 20.0) -> list:
    """(pid, image) of every R process descending from this process, started during the run (not in `before`), that is
    still alive after the cases (waits up to `wait_s` for workers that are shutting down). The run keeps no shared R
    worker: every case and the environment probe stop their own, so the expected answer is []."""
    left, t0 = sorted(r_processes() - before), time.time()
    while left and time.time() - t0 < wait_s:
        time.sleep(0.5)
        left = sorted(r_processes() - before)
    return left


def run(fixtures: Path, out: Path, only: set[str] | None = None, quick: bool = False, *,
        expect_build: str | None = None, expect_sha: str | None = None,
        pins: dict[str, str] | None = None, cases_list: list | None = None) -> tuple[Path, dict[str, Any]]:
    """Run the requested cases; returns (evidence ZIP, verdict). `pins` / `cases_list` exist for the runner's own
    tests (a controlled contract); the application always uses the release pin and the declared cases."""
    from . import cases

    pins = dict(contract.PINNED_FIXTURES if pins is None else pins)
    case_fns = dict(cases.CASES if cases_list is None else cases_list)
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    work = Path(tempfile.mkdtemp(prefix=f"sx_acceptance_{stamp}_"))
    from . import native_dialogs as ND

    ND.ROUTES.clear()                 # v1.5 (A10): the file-dialog route of every scripted dialog step of this run
    ND.set_workdir(work)
    requested, unknown, mode = contract.resolve(only)
    if quick:
        mode = "quick" if mode == "full" else mode + "+quick"
    ctx = Ctx(Path(fixtures), work, quick, pins=pins)
    out.mkdir(parents=True, exist_ok=True)
    ctx.live = out / f"acceptance_live_{stamp}.log"
    r_before = r_processes()                  # R processes that are not this run's (e.g. a test session's workers)
    ctx.case = "env"
    errors: list[str] = []
    if unknown:
        errors.append(f"unknown requested case(s): {unknown}")
    if not requested:
        errors.append("no known case was requested")
    ctx.log(f"contract {contract.CONTRACT_VERSION}; mode {mode}; requested {requested}")
    # AUD136-04: fixture integrity BEFORE R starts or anything is fitted
    pf = preflight(Path(fixtures), pins, work / "inputs", required=contract.required_fixtures(requested, pins),
                   manual=contract.MANUAL_FIXTURES)
    (work / "fixture_preflight.json").write_text(json.dumps(pf, indent=1), encoding="utf-8")
    for r in pf["files"]:
        ctx.log(f"fixture {r['name']}: {r['status']} expected {r['expected']} observed {r['observed']}")
    for r in pf.get("manual", []):
        ctx.log(f"manual-step fixture {r['name']}: {r['status']} expected {r['expected']} observed {r['observed']}")
    if not pf["ok"]:
        errors += [f"fixture preflight: {e}" for e in pf["errors"]]
    else:
        ctx.staged = {r["name"]: Path(r["copy"]) for r in pf["files"] if r["status"] == "PASS"}
    env = environment(ctx, start_r=pf["ok"] and not errors)
    rt = runtime_problems(env, expect_build, expect_sha) if pf["ok"] else []
    errors += [f"runtime identity: {e}" for e in rt]
    (work / "environment.json").write_text(json.dumps(env, indent=1, default=str), encoding="utf-8")
    timings: dict[str, float] = {}
    attempted: list[str] = []
    completed: list[str] = []
    if not errors:
        for cid in requested:
            fn = case_fns.get(cid)
            ctx.case = cid
            attempted.append(cid)
            if fn is None:
                ctx.blocked(f"{cid}.case", "case implementation", "no implementation for a declared case")
                continue
            t0 = time.perf_counter()
            ctx.log(f"start ({fn.__doc__.splitlines()[0] if fn.__doc__ else ''})")
            try:
                fn(ctx)
                completed.append(cid)
            except Exception as e:  # noqa: BLE001 - a crash is a FAIL of that case, the run continues
                ctx.rows.append({"case": cid, "check_id": f"{cid}.crash", "check": "case ran to completion",
                                 "expected": "no error", "actual": f"{type(e).__name__}: {e}", "tolerance": "",
                                 "kind": "", "status": "FAIL", "evidence": ""})
                ctx.log("FAIL (crash)\n" + traceback.format_exc())
            timings[cid] = round(time.perf_counter() - t0, 1)
    else:
        ctx.case = "env"
        for e in errors:
            ctx.log("NOT RUN: " + e)
    (work / "dialog_routes.json").write_text(json.dumps(ND.ROUTES, indent=1, default=str), encoding="utf-8")
    ctx.case = "env"
    orphans = kit_end_orphans(r_before) if attempted else []      # v1.7.0: no case may leave an R process behind
    ctx.log("R processes left at the end of the run: " + (", ".join(f"{p} {n}" for p, n in orphans) or "none"))
    ctx.log(ND.routes_summary())
    coverage = contract.verify(requested, ctx.rows, ctx.measures, attempted, completed) if not errors else \
        ["no case was run: " + "; ".join(errors)]
    if orphans:
        coverage.append(f"{len(orphans)} R process(es) started by the run are still alive after every case finished "
                        f"(a case did not stop its R worker): {orphans}")
    # SX-ACC-1.5.0-1 (F140-QUAL-04): a full release acceptance runs on the real display - no file dialog of any case may
    # have been answered in-process as a Qt widget dialog (that is an offscreen run, never a native-dialog test)
    widget = sum(r.get("route") == ND.ROUTE_WIDGET for r in ND.ROUTES)
    if mode == "full" and not errors and widget:
        coverage.append(f"{widget} file dialog interaction(s) answered in-process as Qt widget dialogs: a full "
                        f"acceptance of {contract.CONTRACT_VERSION} needs the real Windows display (-RealDisplay)")
    verdict = {"contract": contract.CONTRACT_VERSION, "mode": mode, "full_release_acceptance": mode == "full",
               "requested": requested, "unknown_requested": unknown, "attempted": attempted, "completed": completed,
               "preflight_ok": pf["ok"], "runtime_problems": rt, "errors": errors, "coverage_errors": coverage,
               "checks": len(ctx.rows), "pass": sum(r["status"] == "PASS" for r in ctx.rows),
               "fail": sum(r["status"] == "FAIL" for r in ctx.rows),
               "blocked": sum(r["status"] == "BLOCKED" for r in ctx.rows),
               "declared": sum(len(contract.INVENTORY.get(c, [])) for c in requested)}
    verdict["overall"] = "PASS" if not errors and not coverage else "FAIL"
    try:
        z = _package(ctx, out, stamp, env, timings, verdict)
    except Exception:  # noqa: BLE001 - keep every log and the work folder; never report success
        err = out / f"acceptance_packaging_error_{stamp}.txt"
        err.write_text("Packaging the evidence failed; the work folder is kept: " + str(work) + "\n\n"
                       + traceback.format_exc() + "\n\nverdict: " + json.dumps(verdict, default=str) + "\n\n"
                       + "\n".join(ctx.log_lines), encoding="utf-8")
        verdict["overall"] = "FAIL"
        verdict["errors"].append(f"evidence packaging failed (see {err.name})")
        return err, verdict
    return z, verdict


def _dialog_line() -> str:
    from . import native_dialogs as ND

    return ND.routes_summary()


def _package(ctx: Ctx, out: Path, stamp: str, env: dict[str, Any], timings: dict[str, float],
             verdict: dict[str, Any]) -> Path:
    import csv

    work = ctx.work
    cols = ["case", "check_id", "check", "expected", "actual", "tolerance", "kind", "status", "evidence"]
    with open(work / "results.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        wr.writerows(ctx.rows)
    with open(work / "measurements.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=["case", "id", "name", "value", "unit"])
        wr.writeheader()
        wr.writerows(ctx.measures)
    (work / "results.json").write_text(json.dumps({"environment": env, "verdict": verdict, "timings_s": timings,
                                                   "results": ctx.rows, "measurements": ctx.measures},
                                                  indent=1, default=str), encoding="utf-8")
    (work / "coverage.json").write_text(json.dumps({"contract": contract.CONTRACT_VERSION, "verdict": verdict,
                                                    "inventory": {c: contract.INVENTORY[c] for c in verdict["requested"]},
                                                    "measurements": {c: contract.MEASUREMENTS.get(c, [])
                                                                     for c in verdict["requested"]}},
                                                   indent=1), encoding="utf-8")
    (work / "run.log").write_text("\n".join(ctx.log_lines), encoding="utf-8")
    by: dict[str, dict[str, int]] = {}
    for r in ctx.rows:
        by.setdefault(r["case"], {"PASS": 0, "FAIL": 0, "BLOCKED": 0})[r["status"]] += 1
    tot = {k: sum(v[k] for v in by.values()) for k in ("PASS", "FAIL", "BLOCKED")}
    label = ("FULL release acceptance run" if verdict["full_release_acceptance"] else
             f"{verdict['mode'].upper()} run - NOT a full release acceptance")
    lines = [f"# StatExplore {env.get('statexplore')} acceptance run {stamp}", "",
             f"{label}. Contract {contract.CONTRACT_VERSION}.", "",
             f"Build: {env.get('build')} - frozen: {env.get('frozen')} - executable SHA-256: "
             f"{env.get('executable_sha256', '?')} - R: "
             f"{(env.get('r') or {}).get('r_version') if isinstance(env.get('r'), dict) else env.get('r')}", "",
             f"**Overall: {verdict['overall']}** - {tot['PASS']} PASS, {tot['FAIL']} FAIL, {tot['BLOCKED']} BLOCKED of "
             f"{verdict['declared']} declared mandatory checks; cases requested {verdict['requested']}, completed "
             f"{verdict['completed']}", "", _dialog_line(), "",
             "| Case | declared | PASS | FAIL | BLOCKED | seconds |", "|---|---:|---:|---:|---:|---:|"]
    for c in verdict["requested"]:
        v = by.get(c, {"PASS": 0, "FAIL": 0, "BLOCKED": 0})
        lines.append(f"| {c} | {len(contract.INVENTORY.get(c, []))} | {v['PASS']} | {v['FAIL']} | {v['BLOCKED']} | "
                     f"{timings.get(c, 'not run')} |")
    if verdict["errors"] or verdict["coverage_errors"]:
        lines += ["", "## Why the run is not a PASS", ""] + [f"- {e}" for e in verdict["errors"] + verdict["coverage_errors"]]
    bad = [r for r in ctx.rows if r["status"] != "PASS"]
    if bad:
        lines += ["", "## Not passed", ""] + [f"- {r['case']} {r['status']} [{r['check_id']}]: {r['check']} - expected "
                                               f"{r['expected']}, actual {r['actual']}" for r in bad]
    if ctx.measures:
        lines += ["", "## Measurements (evidence, not PASS / FAIL)", ""] + [
            f"- [{m['id']}] {m['name']}: {m['value']} {m['unit']}" for m in ctx.measures]
    lines += ["", "Kinds: app+R = application with real R; oracle-R = independent R calculation; app = application "
              "logic without R; script-R = exported script in a fresh Rscript.", "",
              f"Remaining manual checks: see manual_acceptance_v{_app_version()}.md (GUI display, responsiveness)."]
    (work / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    files = [p for p in sorted(work.rglob("*")) if p.is_file() and "inputs" not in p.relative_to(work).parts]
    keep = [p for p in files if p.stat().st_size < ZIP_FILE_LIMIT]
    omitted = [p for p in files if p not in keep]
    if omitted:
        (work / "OMITTED_FILES.txt").write_text("Files NOT in this ZIP (size limit; kept nowhere else):\n" + "\n".join(
            f"{p.relative_to(work).as_posix()}  {p.stat().st_size} bytes  SHA-256 {_sha(p)}" for p in omitted) + "\n",
            encoding="utf-8")
        keep.append(work / "OMITTED_FILES.txt")
    sums = [f"{_sha(p)}  {p.relative_to(work).as_posix()}" for p in keep]
    (work / "SHA256SUMS.txt").write_bytes(("\n".join(sums) + "\n").encode("utf-8"))   # sha256sum -c format
    out.mkdir(parents=True, exist_ok=True)
    z = out / f"StatExplore_v{env.get('statexplore')}_Acceptance_Results_{stamp}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in keep + [work / "SHA256SUMS.txt"]:
            zf.write(p, p.relative_to(work).as_posix())
    with zipfile.ZipFile(z) as zf:          # what was written is what is listed
        names = set(zf.namelist())
        if names != {p.relative_to(work).as_posix() for p in keep} | {"SHA256SUMS.txt"}:
            raise RuntimeError("evidence ZIP content differs from its manifest")
    shutil.copy(work / "summary.md", out / f"Acceptance_Summary_{stamp}.md")
    shutil.rmtree(work, ignore_errors=True)
    print(f"\nEvidence: {z}\n" + "\n".join(lines[:16]), flush=True)
    return z


def main(argv: list[str]) -> int:
    if "--native-dialogs" in argv:      # v1.5 (A10): the native file-dialog checks on a real display (native_suite)
        from .native_suite import main as native_main

        return native_main(argv)

    def opt(name: str, default: str | None = None) -> str | None:
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default
    here = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path.cwd()
    fx = opt("--fixtures")
    if fx is not None:
        fixtures = Path(fx)                 # an explicit folder is used as given (no fallback)
    else:
        fixtures = next((p for p in (here / "fixtures", Path.cwd() / "fixtures") if p.is_dir()), here / "fixtures")
    out = Path(opt("--out") or (Path.home() / "Documents" / "StatExplore_Acceptance"))
    only = set((opt("--only") or "").split(",")) - {""} if "--only" in argv else None
    if only is not None and not only:
        only = {"<empty>"}                  # `--only ""` is an empty request, never "everything"
    z, verdict = run(fixtures, out, only, quick="--quick" in argv, expect_build=opt("--expect-build"),
                     expect_sha=opt("--expect-sha256"))
    print(f"Overall: {verdict['overall']} ({verdict['mode']})", flush=True)
    return 0 if verdict["overall"] == "PASS" else 1
