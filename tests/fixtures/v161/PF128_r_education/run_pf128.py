"""PF128 campaign run (R education, T04 / T05): every fresh native Rscript run of the shipped 'Your analysis in R'
(educational) code that the v1.6 source suite performs, archived.

How: the education-code source tests (TEST_FILES below: they generate the code from the PRODUCTION result with
`export.edu_code.for_result` / the route builders, export it with consent via `export.edu_data.export`, the GUI's
function, and run it in a FRESH ordinary `Rscript --vanilla` with only the pinned library, then compare the numbers with
the stored result under their predeclared tolerances) are run by pytest with a small archiving plugin:
- every `subprocess.run` / `Popen` of Rscript is recorded: command, working folder, return code, verbatim stdout /
  stderr, wall time, and a copy of the run folder AFTER the run (generated script, exported data, probe output);
- every EduCode built and every route Script rendered during a test is recorded (route id, status), so each run is
  attributed to the routes of its test;
- pytest's own verdict per test (JUnit XML) is kept: the comparison with the stored result is the test's assertion.
Then: route coverage against `export.edu_code_routes.routes()` (every shipped route whose status is not NOT_AVAILABLE),
R / package versions of the pinned libraries for every package the archived scripts load.

Usage (application venv, repository root, QT offscreen):
  python tests/fixtures/v161/PF128_r_education/run_pf128.py --out <empty dir> [--label <text>]
Outputs in --out: runs/<nnnn>/ (one folder per Rscript run: run.json, stdout.txt, stderr.txt, files/), runs.csv,
tests.csv (nodeid, outcome, routes, R runs), junit.xml, coverage.csv, environment.json, SUMMARY.md. Paths are
sanitized (sandbox / user-profile prefixes replaced). The campaign's committed record is this output.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
TEST_FILES = [
    "tests/test_v150_rcode_routes.py", "tests/test_v150_rcode_adverse.py", "tests/test_v150_rcode_static.py",
    "tests/test_v150_rcode_gui.py", "tests/test_v160_prefreeze_educode.py", "tests/test_v160_efa_educode.py",
    "tests/test_v160_long_educode.py", "tests/test_v160_med_educode.py", "tests/test_v160_mixed_educode.py",
    "tests/test_v160_power_educode.py", "tests/test_v160_rel_educode.py", "tests/test_v160_agree_integration.py",
    "tests/test_v160_mi_gui.py", "tests/test_v160_mi_contrasts_gui.py"]
USER_RX = re.compile(r"([A-Za-z]:[\\/]+Users[\\/]+)[^\\/\s\"']+", re.I)
MAX_COPY = 5_000_000          # bytes per run folder copied (larger files are listed with their SHA-256 only)


class Archive:
    def __init__(self, out: Path):
        self.out, self.n, self.rows, self.tests = out, 0, [], {}
        self.current = "(collection)"
        self.basetemp = ""

    def clean(self, s: str) -> str:
        pairs = []
        if self.basetemp:
            pairs += [(self.basetemp, "<TMP>"), (self.basetemp.replace("\\", "/"), "<TMP>")]
        pairs += [(str(REPO), "<REPO>"), (REPO.as_posix(), "<REPO>")]
        for old, new in sorted(pairs, key=lambda p: -len(p[0])):
            s = s.replace(old, new)
        return USER_RX.sub(r"\1<user>", s)

    def record(self, argv, cwd, rc, so, se, secs):
        self.n += 1
        d = self.out / "runs" / f"{self.n:04d}"
        (d / "files").mkdir(parents=True)
        dec = lambda b: b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or "")
        (d / "stdout.txt").write_text(self.clean(dec(so)), encoding="utf-8", newline="\n")
        (d / "stderr.txt").write_text(self.clean(dec(se)), encoding="utf-8", newline="\n")
        files = []
        folder = Path(cwd) if cwd else None
        script = next((Path(a) for a in argv[1:] if str(a).lower().endswith(".r")), None)
        if script is not None and not script.is_absolute() and folder is not None:
            script = folder / script
        if folder is None and script is not None:
            folder = script.parent
        if folder is not None and folder.is_dir():
            for f in sorted(folder.rglob("*")):
                if not f.is_file():
                    continue
                b = f.read_bytes()
                rel = f.relative_to(folder).as_posix()
                files.append({"file": rel, "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b),
                              "copied": len(b) <= MAX_COPY})
                if len(b) <= MAX_COPY:
                    t = d / "files" / rel
                    t.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        t.write_text(self.clean(b.decode("utf-8")), encoding="utf-8", newline="")
                    except UnicodeDecodeError:
                        t.write_bytes(b)
        warn = len(re.findall(r"^Warning|^In .*:|warning", dec(se), re.M))
        rec = {"run": self.n, "test": self.current, "argv": [self.clean(str(a)) for a in argv], "returncode": rc,
               "seconds": round(secs, 2), "files": files, "stderr_warning_lines": warn,
               "routes_in_test_so_far": sorted(self.tests.get(self.current, {}).get("routes", set()))}
        (d / "run.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
        self.rows.append(rec)
        self.tests.setdefault(self.current, {"routes": set(), "runs": []})["runs"].append(self.n)


def install(arc: Archive):
    import statexplore.export.edu_code as EC

    real_run = subprocess.run
    arc.real_run = real_run                    # the runner's own R calls (version query) are not archived
    is_r = lambda argv: bool(argv) and str(argv[0]).lower().replace("\\", "/").split("/")[-1] in ("rscript.exe", "rscript")

    def run(*a, **kw):
        argv = a[0] if a else kw.get("args")
        if not (isinstance(argv, (list, tuple)) and is_r(argv)):
            return real_run(*a, **kw)
        t0 = time.time()
        p = real_run(*a, **kw)
        arc.record(list(argv), kw.get("cwd"), p.returncode, p.stdout, p.stderr, time.time() - t0)
        return p

    subprocess.run = run
    orig = EC.EduCode.__post_init__

    def post(self):
        orig(self)
        arc.tests.setdefault(arc.current, {"routes": set(), "runs": []})["routes"].add(f"{self.route_id}|{self.status}")

    EC.EduCode.__post_init__ = post
    from statexplore.export.edu_code_routes import writer as W     # route builders that return a Script (power)
    orig_render = W.Script.render

    def render(self):
        rid = getattr(self, "route_id", "")
        if rid:
            arc.tests.setdefault(arc.current, {"routes": set(), "runs": []})["routes"].add(
                f"{rid}|{getattr(self, 'status', '')}")
        return orig_render(self)

    W.Script.render = render


class Plugin:
    def __init__(self, arc: Archive):
        self.arc, self.outcomes = arc, {}

    def pytest_runtest_logstart(self, nodeid, location):
        self.arc.current = nodeid

    def pytest_runtest_logreport(self, report):
        if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
            self.outcomes[report.nodeid] = report.outcome


def r_versions(arc: Archive, rscript: str, libs: list[str]) -> dict:
    pk = set()
    for f in (arc.out / "runs").rglob("*.R"):
        t = f.read_text(encoding="utf-8", errors="replace")
        pk |= set(re.findall(r"\blibrary\(\s*([A-Za-z][A-Za-z0-9.]*)", t)) | set(re.findall(r"\b([A-Za-z][A-Za-z0-9.]*)::", t))
    pk -= {"base", "stats", "utils", "graphics", "grDevices", "methods", "parallel", "tools", "grid", "splines", "datasets"}
    code = (f".libPaths(c({', '.join(json.dumps(x) for x in libs)}))\n"
            f"p <- c({', '.join(json.dumps(x) for x in sorted(pk))})\n"
            "v <- vapply(p, function(x) tryCatch(as.character(packageVersion(x)), error = function(e) 'not installed'), '')\n"
            "cat(jsonlite::toJSON(list(r = R.version.string, packages = as.list(v)), auto_unbox = TRUE))\n")
    f = arc.out / "_versions.R"
    f.write_text(code, encoding="utf-8")
    p = arc.real_run([rscript, "--vanilla", str(f)], capture_output=True, text=True)
    f.unlink()
    return json.loads(p.stdout) if p.returncode == 0 else {"error": p.stderr[-500:]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--basetemp", type=Path, default=Path(os.environ.get("TEMP", ".")) / "pf128_pytest")
    ap.add_argument("--extra", nargs="*", default=[])
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    if any(a.out.iterdir()):
        print("REFUSED: --out is not empty", file=sys.stderr)
        return 2
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, str(REPO))
    os.chdir(REPO)
    arc = Archive(a.out)
    arc.basetemp = str(a.basetemp)
    install(arc)
    import pytest

    plug = Plugin(arc)
    t0 = time.time()
    started = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rc = pytest.main(["-q", "-p", "no:cacheprovider", "-rfEs", f"--basetemp={a.basetemp}",
                      f"--junitxml={a.out / 'junit.xml'}", *TEST_FILES, *a.extra], plugins=[plug])
    secs = time.time() - t0
    jx = a.out / "junit.xml"
    if jx.is_file():
        jx.write_text(arc.clean(jx.read_text(encoding="utf-8")), encoding="utf-8")
    from statexplore.export.edu_code_routes import routes
    from tests import v150_rcode_harness as H

    R = routes()
    seen: dict[str, set] = {}
    for nid, t in arc.tests.items():
        for rs in t["routes"]:
            rid, st = rs.split("|", 1)
            if t["runs"]:
                seen.setdefault(rid, set()).add(nid)
    cov = []
    for key, r in sorted(R.items()):
        cov.append({"route_id": r.route_id, "status": r.status, "method_ids": " ".join(r.method_ids),
                    "fresh_R_runs_in_tests": len(seen.get(r.route_id, ())),
                    "coverage": ("NOT_AVAILABLE (no code shipped)" if r.status == "NOT_AVAILABLE" else
                                 "RUN" if seen.get(r.route_id) else "GAP: no fresh native run in the suite")})
    with open(a.out / "coverage.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(cov[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(cov)
    with open(a.out / "runs.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["run", "test", "returncode", "seconds", "stderr_warning_lines", "files"])
        for r in arc.rows:
            w.writerow([r["run"], r["test"], r["returncode"], r["seconds"], r["stderr_warning_lines"], len(r["files"])])
    with open(a.out / "tests.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["test", "outcome", "fresh_R_runs", "routes (id|status)"])
        for nid in sorted(set(plug.outcomes) | set(arc.tests)):
            t = arc.tests.get(nid, {"routes": set(), "runs": []})
            w.writerow([nid, plug.outcomes.get(nid, "-"), len(t["runs"]), " ".join(sorted(t["routes"]))])
    env = {"started": started, "seconds": round(secs, 1), "pytest_exit": int(rc), "python": sys.version.split()[0],
           "pinned_lib_harness": arc.clean(H.LIB), "r": r_versions(arc, H.rscript(), [H.LIB, (REPO / "r" / "library_v160").as_posix()]),
           "test_files": TEST_FILES}
    (a.out / "environment.json").write_text(json.dumps(env, indent=1) + "\n", encoding="utf-8", newline="\n")
    oc = {}
    for v in plug.outcomes.values():
        oc[v] = oc.get(v, 0) + 1
    shipped = [c for c in cov if not c["coverage"].startswith("NOT_AVAILABLE")]
    L = ["# PF128 run summary (generated by run_pf128.py)", "", f"- Started {started}; {round(secs / 60, 1)} min; pytest exit "
         f"code {int(rc)}", f"- Tests: " + ", ".join(f"{k} {v}" for k, v in sorted(oc.items())),
         f"- Fresh native Rscript runs archived: {len(arc.rows)} (return code 0: "
         f"{sum(1 for r in arc.rows if r['returncode'] == 0)}; non-zero: {sum(1 for r in arc.rows if r['returncode'] != 0)})",
         f"- Shipped routes (status not NOT_AVAILABLE): {len(shipped)}; with at least one fresh native run in the suite: "
         f"{sum(1 for c in shipped if c['coverage'] == 'RUN')}; GAP: {sum(1 for c in shipped if c['coverage'].startswith('GAP'))}",
         f"- NOT_AVAILABLE routes (no code shipped): {len(cov) - len(shipped)}",
         f"- R: {env['r'].get('r', env['r'])}", "", "Package versions (pinned libraries): " +
         ", ".join(f"{k} {v}" for k, v in sorted((env['r'].get('packages') or {}).items())), ""]
    (a.out / "SUMMARY.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(L))
    return int(rc)


if __name__ == "__main__":
    sys.exit(main())
