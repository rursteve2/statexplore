"""Unified permanent fixture runner, v0.17.0 successor of the PF055_085 prototype (which stays unchanged).

JOBS = the prototype's JOBS table (read from the verified archive, unchanged) + the PF086-104 family (v1.5.0 cases).
Default mode inspects: archive integrity (complete top-level manifest), planned jobs and, for the new family, the
exact oracle steps. `--execute` re-runs the archived oracle scripts of the new family in a separate work folder per
step and compares every regenerated file with the archived expected file (byte-identical, or at the tolerance
declared for that file). Historical groups (PF001-085) are delegated to the prototype's own `execute` (unchanged
semantics, REVIEW / BLOCKED where the prototype says so). Standard library only; no installation, no network.

A PASS means the archived reference was reproduced by its own oracle scripts in this environment. It is not an
application acceptance: every application comparison of PF086-104 stays PROPOSED / NOT_RUN until candidate-bound.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import types
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

FAMILY = "PF086_104"
CASES_SPEC = FAMILY + "/runner/cases_v0170.json"
PROTOTYPE = "PF055_085/runner/run_fixtures.py"
SX009 = "PF042_048/datasets/SX009_Missingness.csv"
NEW_RELEASE_IDS = set(range(86, 105))          # PF086-104 belong to release 1.5.0 (and later cumulative releases)
RELEASES = ['1.4.0', '1.4.1', '1.5.0', '1.6.0', '1.7.0', '1.8.0', '1.9.0', '1.10.0', '1.11.0', '1.12.0']
LIMITS = {'1.4.0': 41, '1.4.1': 41, '1.5.0': 44, '1.6.0': 48, '1.7.0': 54, '1.8.0': 61, '1.9.0': 67, '1.10.0': 72,
          '1.11.0': 79, '1.12.0': 85}       # prototype's cumulative upper bounds for PF001-085 (unchanged)
STATUS_ORDER = {"PASS": 0, "NOT_RUN": 1, "REVIEW": 2, "FAIL": 3, "BLOCKED": 4}
WARN_RE = re.compile(r"^(Warning message|Warning messages|Warning:|Warning in |In addition: Warning)", re.M)


# ----------------------------------------------------------------------------------------------------- archive
class Archive:
    """Verified view of a library ZIP (single root folder) or an extracted library folder."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.is_zip = self.path.is_file()
        if self.is_zip:
            self._z = zipfile.ZipFile(io.BytesIO(self.path.read_bytes()))   # no open file handle (Windows cleanup)
            if self._z.testzip() is not None:
                raise ValueError("CRC failure")
            names = [n for n in self._z.namelist() if not n.endswith("/")]
            for n in names:
                pp = PurePosixPath(n)
                if pp.is_absolute() or ".." in pp.parts or "\\" in n or ":" in n:
                    raise ValueError("unsafe ZIP path: " + n)
            if len(set(names)) != len(names):
                raise ValueError("duplicate ZIP path")
            roots = {n.split("/")[0] for n in names}
            self.prefix = next(iter(roots)) + "/" if len(roots) == 1 and all("/" in n for n in names) else ""
            self.rel = {n[len(self.prefix):]: n for n in names}
        else:
            self.prefix = ""
            self.rel = {p.relative_to(self.path).as_posix(): p for p in sorted(self.path.rglob("*")) if p.is_file()}

    def read(self, rel: str) -> bytes:
        src = self.rel[rel]
        return self._z.read(src) if self.is_zip else Path(src).read_bytes()

    def verify(self):
        """Unique complete top-level manifest; every digest checked. Returns (manifest name, count)."""
        possible = []
        for m in self.rel:
            if "/" in m or not re.fullmatch(r"SHA256SUMS(?:_v\d+)?\.txt", m):
                continue
            entries = {}
            for line in self.read(m).decode("utf-8-sig").splitlines():
                if not line.strip():
                    continue
                h, p = line.split(maxsplit=1)
                p = p.lstrip("*")
                if p in entries or not re.fullmatch("[0-9a-fA-F]{64}", h):
                    raise ValueError("invalid manifest " + m)
                entries[p] = h.lower()
            if set(entries) == set(self.rel) - {m}:
                possible.append((m, entries))
        if len(possible) != 1:
            raise ValueError("No unique complete top-level manifest")
        m, entries = possible[0]
        for p, h in entries.items():
            if hashlib.sha256(self.read(p)).hexdigest() != h:
                raise ValueError("checksum mismatch: " + p)
        return m, len(entries)


def load_prototype(arc: Archive):
    """The unchanged PF055_085 prototype, loaded from the verified archive bytes (never edited, never copied)."""
    if PROTOTYPE not in arc.rel:
        return None
    mod = types.ModuleType("run_fixtures_prototype_v0160")
    mod.__file__ = "<archive>/" + PROTOTYPE
    exec(compile(arc.read(PROTOTYPE), mod.__file__, "exec"), mod.__dict__)
    return mod


def build_jobs(proto, spec):
    old = list(proto.JOBS) if proto is not None else []
    new = [(c["pf"], [c["num"]], "v0170_oracle") for c in spec["cases"]]
    return old + new


def available(arc: Archive, proto, spec):
    jobs = []
    if proto is not None:
        jobs.extend(dict(j, kind="prototype") for j in proto.available_jobs(arc.rel))
    for c in spec["cases"]:
        jobs.append(dict(name=c["pf"], campaigns=[c["num"]], adapter="v0170_oracle", folder=c["folder"],
                         kind="v0170", steps=list(c["steps"]), reason=c.get("not_run_reason", "")))
    return jobs


def select(jobs, ids):
    return [j for j in jobs if ids is None or set(j["campaigns"]) & set(ids)]


def release_ids(release, ids):
    allowed = set(range(1, LIMITS[release] + 1))
    if RELEASES.index(release) >= RELEASES.index("1.5.0"):
        allowed |= NEW_RELEASE_IDS
    return sorted((set(ids) if ids else allowed) & allowed)


# ---------------------------------------------------------------------------------------------- comparisons
def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


class Cmp:
    def __init__(self, rel: float, abs_: float):
        self.rel, self.abs, self.max_abs, self.max_rel, self.n_num, self.first_bad = rel, abs_, 0.0, 0.0, 0, None

    def num(self, a: float, b: float, where: str) -> bool:
        self.n_num += 1
        if a == b or (math.isnan(a) and math.isnan(b)):
            return True
        if math.isinf(a) or math.isinf(b) or math.isnan(a) or math.isnan(b):
            return self.bad(where, a, b)
        d = abs(a - b)
        r = d / max(abs(a), abs(b))
        self.max_abs, self.max_rel = max(self.max_abs, d), max(self.max_rel, r)
        return True if d <= self.abs + self.rel * max(abs(a), abs(b)) else self.bad(where, a, b)

    def bad(self, where, a, b):
        if self.first_bad is None:
            self.first_bad = f"{where}: archived {a!r} regenerated {b!r}"
        return False

    def tree(self, a, b, where="$") -> bool:
        if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
            return a == b or self.bad(where, a, b)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return self.num(float(a), float(b), where)
        if isinstance(a, str) and isinstance(b, str):
            return a == b or self.bad(where, a, b)
        if isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                return self.bad(where + ".len", len(a), len(b))
            return all([self.tree(x, y, f"{where}[{i}]") for i, (x, y) in enumerate(zip(a, b))])
        if isinstance(a, dict) and isinstance(b, dict):
            if list(a) != list(b):
                return self.bad(where + ".keys", sorted(set(a) ^ set(b)) or "order", "")
            return all([self.tree(a[k], b[k], f"{where}.{k}") for k in a])
        return self.bad(where + ".type", type(a).__name__, type(b).__name__)

    def rows(self, a, b) -> bool:
        if len(a) != len(b):
            return self.bad("rows", len(a), len(b))
        ok = True
        for i, (ra, rb) in enumerate(zip(a, b)):
            if len(ra) != len(rb):
                ok = self.bad(f"row {i + 1} width", len(ra), len(rb)) and ok
                continue
            for j, (x, y) in enumerate(zip(ra, rb)):
                if x == y:
                    continue
                fx, fy = _num(x), _num(y)
                if fx is None or fy is None:
                    ok = self.bad(f"row {i + 1} col {j + 1}", x, y) and ok
                else:
                    ok = self.num(fx, fy, f"row {i + 1} col {j + 1}") and ok
        return ok


def _parse(path: str, data: bytes):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    if path.endswith(".json"):
        return "json", json.loads(text)
    if path.endswith(".csv"):
        return "csv", list(csv.reader(io.StringIO(text)))
    return None, None


def compare_file(path: str, archived: bytes, regenerated, rule):
    """Return dict(status, mode, detail). rule = 'exact' | 'info' | {'rel': r, 'abs': a}."""
    gating = rule != "info"
    if regenerated is None:
        return dict(status="FAIL" if gating else "INFO_MISSING", mode="missing", detail="file was not produced")
    if archived == regenerated:
        return dict(status="PASS", mode="bytes", detail="byte-identical")
    if rule == "info":
        return dict(status="INFO_DIFF", mode="bytes", detail="differs (informational, not gating)")
    rel, abs_ = (0.0, 0.0) if rule == "exact" else (float(rule["rel"]), float(rule["abs"]))
    try:
        kind, a = _parse(path, archived)
        _, b = _parse(path, regenerated)
    except (ValueError, UnicodeDecodeError) as e:
        return dict(status="FAIL", mode="parse", detail=f"bytes differ and parse failed: {e}")
    if kind is None:
        return dict(status="FAIL", mode="bytes", detail="bytes differ (no structured comparison for this file type)")
    c = Cmp(rel, abs_)
    ok = c.tree(a, b) if kind == "json" else c.rows(a, b)
    tol = "parsed-identical" if rule == "exact" else f"rel {rel:g} + abs {abs_:g}"
    detail = f"{kind} {tol}; numbers {c.n_num}; max abs diff {c.max_abs:.3g}; max rel diff {c.max_rel:.3g}"
    if not ok:
        return dict(status="FAIL", mode=kind, detail=detail + "; first mismatch " + str(c.first_bad))
    return dict(status="PASS", mode=kind + "_tolerance", detail=detail)


# ------------------------------------------------------------------------------------------------ execution
class Env:
    def __init__(self, a, out: Path):
        self.rscript, self.python = a.rscript, a.python or sys.executable
        self.applib, self.reflib_r, self.reflib_py = a.applib, a.reflib_r, a.reflib_py
        self.timeout, self.out = a.timeout, out

    def sanitize(self, text: str) -> str:
        pairs = [(self.out, "<OUT>"), (self.applib, "<APPLIB>"), (self.reflib_r, "<REFLIB_R>"),
                 (self.reflib_py, "<REFLIB_PY>"), (self.rscript, "<RSCRIPT>"), (self.python, "<PYTHON>")]
        for value, token in pairs:
            if not value:
                continue
            for v in {str(value), str(value).replace("\\", "/"), str(value).replace("/", "\\")}:
                text = re.sub(re.escape(v), token, text, flags=re.I)
        text = re.sub(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", "<USERPROFILE>", text, flags=re.I)
        return re.sub(r"/(home|Users)/[^/\s\"']+", "<HOME>", text)


def _fwd(p: Path) -> str:
    return str(p).replace("\\", "/")


def stage(arc: Archive, spec, dest: Path):
    """Reconstruct the provisional tests/fixtures/v150 layout from the archive (case READMEs excluded)."""
    v150 = dest / "v150"
    v150.mkdir(parents=True)
    staged = {}
    for prov, apath in spec["layout"]:
        for rel in arc.rel:
            if rel == apath:
                target = prov
            elif rel.startswith(apath + "/"):
                rest = rel[len(apath) + 1:]
                if "/" not in rest and re.fullmatch(r"README_PF\d{3}(-[a-z])?\.md", rest):
                    continue
                target = prov + "/" + rest
            else:
                continue
            p = v150 / target
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(arc.read(rel))
            staged[target] = rel
    parent = dest / "parent"
    parent.mkdir()
    (parent / "SX009_Missingness.csv").write_bytes(arc.read(SX009))
    return v150, staged


def run_step(arc: Archive, spec, name: str, env: Env):
    st = spec["steps"][name]
    dest = env.out / "steps" / name
    work = dest / "work"
    dest.mkdir(parents=True)
    v150, staged = stage(arc, spec, work)
    gen = work / "gen"
    gen.mkdir()
    rev = {v: k for k, v in staged.items()}            # archive path -> provisional path
    tokens = {"{V150}": _fwd(v150), "{GEN}": _fwd(gen), "{SX009}": _fwd(work / "parent" / "SX009_Missingness.csv"),
              "{APPLIB}": _fwd(Path(env.applib)) if env.applib else "", "{REFLIB_R}": _fwd(Path(env.reflib_r)) if env.reflib_r else ""}

    def sub(s: str) -> str:
        for k, v in tokens.items():
            s = s.replace(k, v)
        return s

    compare = [] if st["kind"] == "generator_fresh" else [(p, rule) for p, rule in st["compare"]]
    for p, _ in compare:                                # never let a stale archived copy pass for a regenerated file
        if p not in staged:
            return dict(step=name, status="BLOCKED", detail=f"compared file {p} not in archive layout"), []
        (v150 / p).unlink()
    cwd = Path(sub(st["cwd"])) if st.get("cwd") else v150
    base_env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "R_LIBS", "R_LIBS_USER", "R_LIBS_SITE")}
    libs = [env.applib] if st.get("libs") == "app" else [env.reflib_r, env.applib]
    renv = dict(base_env, R_LIBS=os.pathsep.join(_fwd(Path(x)) for x in libs if x),
                R_LIBS_USER=_fwd(Path(env.applib)) if env.applib else "")
    codes, warnings, logs = [], 0, []
    for i, cmd in enumerate(st["commands"], 1):
        kind, args = cmd[0], [sub(x) for x in cmd[1:]]
        if kind.startswith("rscript"):
            if not env.rscript:
                return dict(step=name, status="BLOCKED", detail="Rscript not supplied (--rscript)"), []
            argv = [env.rscript, "--vanilla"] + (["-e"] if kind == "rscript-e" else []) + args
            penv = renv
        else:
            argv = [env.python, "-s", "-B"] + args
            penv = dict(base_env, PYTHONPATH=env.reflib_py) if kind == "python+ref" and env.reflib_py else base_env
        log = dest / f"log_{i:02d}.txt"
        try:
            res = subprocess.run(argv, cwd=cwd, env=penv, capture_output=True, timeout=env.timeout, check=False)
            out_b, err_b, rc = res.stdout, res.stderr, res.returncode
        except (OSError, subprocess.TimeoutExpired) as e:
            out_b, err_b, rc = b"", str(e).encode(), None
        if st.get("stdout") and rc == 0:
            (v150 / st["stdout"]).write_bytes(out_b)
            shown = b"<stdout captured to " + st["stdout"].encode() + b">\n"
        else:
            shown = out_b
        cmdline = " ".join([Path(argv[0]).name] + argv[1:])
        text = f"$ {cmdline}\nexit: {rc}\n--- stdout\n{shown.decode('utf-8', 'replace')}\n--- stderr\n{err_b.decode('utf-8', 'replace')}"
        text = env.sanitize(text)
        log.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
        logs.append(log)
        warnings += len(WARN_RE.findall(err_b.decode("utf-8", "replace")))
        codes.append(rc)
        if rc != 0:
            break
    rows = []
    if st["kind"] == "generator_fresh":
        for p in sorted(x for x in gen.rglob("*") if x.is_file()):
            prov = p.relative_to(gen).as_posix()
            apath = staged.get(prov)
            r = compare_file(prov, arc.read(apath), p.read_bytes(), "exact") if apath else \
                dict(status="FAIL", mode="unexpected", detail="produced file has no archived counterpart")
            rows.append(dict(step=name, file=apath or prov, rule="exact", **r))
        if not rows:
            rows.append(dict(step=name, file="", rule="exact", status="FAIL", mode="missing", detail="generator produced nothing"))
    else:
        for p, rule in compare:
            q = v150 / p
            r = compare_file(p, arc.read(staged[p]), q.read_bytes() if q.is_file() else None, rule)
            rows.append(dict(step=name, file=staged[p], rule=json.dumps(rule), **r))
    with (dest / "comparison.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["step", "file", "rule", "status", "mode", "detail"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    gating = [r for r in rows if r["rule"] != json.dumps("info")]
    if any(c is None for c in codes):
        status, detail = "BLOCKED", "process unavailable or timed out"
    elif any(c != 0 for c in codes):
        status, detail = "FAIL", f"command exit codes {codes}"
    elif any(r["status"] != "PASS" for r in gating):
        status, detail = "FAIL", "regenerated output differs from the archived expected file"
    elif warnings:
        status, detail = "REVIEW", f"{warnings} R warning block(s) captured; inspect logs"
    else:
        status, detail = "PASS", "all compared outputs reproduced"
    n_bytes = sum(r["mode"] == "bytes" and r["status"] == "PASS" for r in gating)
    return dict(step=name, status=status, detail=detail, exit_codes=" ".join(map(str, codes)), warnings=warnings,
                compared=len(gating), passed=sum(r["status"] == "PASS" for r in gating), byte_identical=n_bytes,
                informational=len(rows) - len(gating)), rows


def plan_text(arc, man, n, jobs, spec, ids):
    lines = [f"Archive integrity PASS {n}/{n}: {man}"]
    for j in jobs:
        if j["kind"] == "prototype":
            lines.append(f"  [prototype] {j['name']}: PF{j['campaigns'][0]:03d}.. adapter {j['adapter']}")
        else:
            lines.append(f"  [v0170] {j['name']} ({j['folder']}): " +
                         (("steps " + ", ".join(j["steps"])) if j["steps"] else "NOT_RUN: " + j["reason"]))
    steps = []
    for j in jobs:
        for s in j.get("steps", []):
            if s not in steps:
                steps.append(s)
    for s in steps:
        st = spec["steps"][s]
        lines.append(f"  step {s} ({st['kind']}):")
        for c in st["commands"]:
            lines.append("    " + " ".join(c))
    missing = sorted(set(ids or []) - {p for j in jobs for p in j["campaigns"]})
    lines.append("Missing IDs: " + str(missing))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("archive", type=Path, help="library ZIP (or extracted library folder)")
    ap.add_argument("--campaigns", nargs="*", type=int)
    ap.add_argument("--family", action="store_true", help="select PF086-104 only")
    ap.add_argument("--release", choices=RELEASES)
    ap.add_argument("--execute", action="store_true", help="run R / Python (default: inspect only)")
    ap.add_argument("--rscript", default=shutil.which("Rscript"))
    ap.add_argument("--python", default=None, help="Python for the archived Python oracles (default: this one)")
    ap.add_argument("--applib", default="", help="R library with the application's pinned packages (mice 3.20.0)")
    ap.add_argument("--reflib-r", default="", help="reference-only R library (norm, naniar, mitml)")
    ap.add_argument("--reflib-py", default="", help="reference-only Python path (mpmath)")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--keep-work", action="store_true")
    a = ap.parse_args(argv)
    arc = Archive(a.archive)
    man, n = arc.verify()
    if CASES_SPEC not in arc.rel:
        raise SystemExit("BLOCKED: " + CASES_SPEC + " missing; not a v0.17.0+ library")
    spec = json.loads(arc.read(CASES_SPEC).decode("utf-8"))
    proto = load_prototype(arc)
    ids = a.campaigns
    if a.family:
        ids = sorted(NEW_RELEASE_IDS)
    if a.release:
        ids = release_ids(a.release, ids)
    if ids is not None and not ids:
        raise SystemExit("No matching campaign requested")
    jobs = select(available(arc, proto, spec), ids)
    print(plan_text(arc, man, n, jobs, spec, ids))
    if not a.execute:
        return 0
    if not a.rscript:
        raise SystemExit("BLOCKED: Rscript not detected. Supply --rscript path.")
    out = (a.out or Path("Fixture_Run_v0170_" + datetime.now().strftime("%Y%m%d_%H%M%S"))).resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = Env(a, out)
    step_res, all_rows, results = {}, [], []
    for j in jobs:
        if j["kind"] == "prototype":
            if not arc.is_zip:
                results.append(dict(case=j["name"], status="BLOCKED", steps="", reason="prototype groups need the ZIP"))
                continue
            status, reason = proto.execute(j, arc.path, arc.prefix, arc.rel, out / j["name"], a.rscript, a.timeout)
            results.append(dict(case=j["name"], status=status, steps="prototype", reason=reason))
            continue
        if not j["steps"]:
            results.append(dict(case=j["name"], status="NOT_RUN", steps="", reason=j["reason"]))
            continue
        for s in j["steps"]:
            if s not in step_res:
                res, rows = run_step(arc, spec, s, env)
                step_res[s] = res
                all_rows.extend(rows)
                print(s, res["status"], res["detail"], flush=True)
                if not a.keep_work:
                    shutil.rmtree(out / "steps" / s / "work", ignore_errors=True)
        worst = max((step_res[s] for s in j["steps"]), key=lambda r: STATUS_ORDER[r["status"]])
        results.append(dict(case=j["name"], status=worst["status"], steps=" ".join(j["steps"]),
                            reason=worst["detail"] if worst["status"] != "PASS" else "archived reference reproduced by its oracle scripts"))
    with (out / "summary_cases.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["case", "status", "steps", "reason"], lineterminator="\n")
        w.writeheader()
        w.writerows(results)
    with (out / "summary_steps.csv").open("w", newline="", encoding="utf-8") as f:
        fields = ["step", "status", "detail", "exit_codes", "warnings", "compared", "passed", "byte_identical", "informational"]
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(step_res[s] for s in step_res)
    with (out / "comparisons.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["step", "file", "rule", "status", "mode", "detail"], lineterminator="\n")
        w.writeheader()
        w.writerows(all_rows)
    info = [f"archive_manifest: {man} ({n} files)", f"python: {sys.version.split()[0]}"]
    if a.rscript:
        try:
            r = subprocess.run([a.rscript, "--vanilla", "-e",
                                'cat(R.version.string, "\\n"); for (p in c("mice","jsonlite","mitml","norm","naniar")) '
                                'cat(p, tryCatch(format(packageVersion(p)), error = function(e) "absent"), "\\n")'],
                               capture_output=True, timeout=120, check=False,
                               env=dict(os.environ, R_LIBS=os.pathsep.join(_fwd(Path(x)) for x in (a.reflib_r, a.applib) if x)))
            info.append(r.stdout.decode("utf-8", "replace").replace("\r\n", "\n").strip())
        except (OSError, subprocess.TimeoutExpired) as e:
            info.append("R version query failed: " + str(e))
    (out / "environment.txt").write_bytes((env.sanitize("\n".join(info)) + "\n").encode("utf-8"))
    for r in results:
        print(r["case"], r["status"], r["reason"])
    bad = [r for r in results if r["status"] not in ("PASS", "NOT_RUN")]
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
