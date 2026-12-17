"""Shared reference-rerun verifier for the PF105-PF130 campaigns (Permanent Fixtures v0.19.0, OWN-161-01).

Per campaign folder (spec in `campaign_specs_v0190.json`, one entry per folder):
1. Manifest: every file of the folder against the folder's own manifest (MANIFEST.sha256 / SHA256SUMS.txt, when it
   has one) and against the pinned digests of the assembled library (tools/pf018/source_inputs.sha256 for the v1.6.0
   folders); a mismatch, a missing or an unlisted file is MANIFEST_FAIL.
2. Re-execution of the campaign's reference / oracle scripts, each step in its own fresh sandbox (a copy of the
   fixture tree, so a script that writes next to itself never touches the repository): R steps with
   `Rscript --vanilla` and ONLY the pinned libraries on .libPaths() (oracle library first for reference / oracle
   steps, then the application's pinned libraries; R_* variables stripped). A script's own hard-coded `.libPaths(...)`
   call is neutralised (logged on stderr: the pinned path is kept) and declared literal substitutions (old absolute
   development paths -> the sandbox) are applied to the as-run copy only; both are listed in the addendum. Python
   oracles run with the application's venv interpreter in isolated mode (`python -I`). The declared outputs are
   DELETED from the sandbox before the run, so a stale copy can never compare equal.
3. Comparison of every regenerated output with the committed file: JSON leaf by leaf, CSV cell by cell (numeric
   cells as numbers), other files byte by byte. A value is EXACT when identical; otherwise, only when the campaign
   PREDECLARED a tolerance (spec `tolerance`, cited from the campaign's own README / contract), WITHIN_TOLERANCE if
   |rerun - committed| <= abs + rel*|committed| + rel_max1*max(1, |committed|); else DIFF. Without a declared
   tolerance the campaign is reported NO_TOLERANCE_DECLARED and compared exactly. No tolerance is ever invented.
4. Evidence per campaign (out dir): `native_results/<step>/` (rerun outputs, stdout.txt, stderr.txt, session.json with
   R version / package versions / library paths, run.json with command, timing, digests), `raw_warnings_failures.txt`,
   `comparison_values.csv` (every value of every output that is not byte-identical), `acceptance_addendum.md`, and
   `summary.json`. A failing or differing rerun is recorded as such (never hidden); deferred steps are listed with the
   declared cost estimate and the existing evidence. REFERENCE PASS only: not an application or release acceptance.

Usage (application venv; never imports statexplore):
  python -I tools/pf019/verify_campaign.py --campaign PF105_scale_scoring [--campaign ...|--all]
         --out-root <dir> --sandbox <dir> [--specs <json>] [--repo <checkout>] [--rscript <Rscript.exe>]
         [--oracle-lib <dir>] [--app-lib <dir> ...] [--only-step <id>] [--keep-sandbox]
Exit 0 when every verified campaign is REFERENCE_PASS / REFERENCE_PASS_WITH_DEFERRALS / NO_REFERENCE_SCRIPT, else 1.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

TOOL_VERSION = "1.0.0"
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SPECS = HERE / "campaign_specs_v0190.json"
DEFAULT_RSCRIPT = r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe"
DEFAULT_ORACLE_LIB = "E:/sx_v160_work/rlib_oracle"
PASS_STATES = ("REFERENCE_PASS", "REFERENCE_PASS_WITH_DEFERRALS", "NO_REFERENCE_SCRIPT")
SEED_RX = re.compile(r"set\.seed\(([^)]*)\)|default_rng\(([^)]*)\)|\bSEED\w*\s*=\s*(\d+)")
USER_RX = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", re.I)


class SpecError(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------------------------------------ manifest
def read_manifest(text: str) -> dict[str, str]:
    out = {}
    for ln in text.splitlines():
        if ln.strip():
            h, n = ln.split(None, 1)
            n = n.strip().lstrip("*")
            out[n[2:] if n.startswith("./") else n] = h.lower()
    return out


def folder_files(d: Path) -> dict[str, bytes]:
    return {f.relative_to(d).as_posix(): f.read_bytes() for f in sorted(d.rglob("*"))
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc"}


def check_manifest(folder: Path, spec: dict, repo: Path) -> dict:
    files = folder_files(folder)
    res = {"files": len(files), "checks": [], "ok": True}
    own = [n for n in ("MANIFEST.sha256", "SHA256SUMS.txt") if n in files]
    for m in own:
        rows = read_manifest(files[m].decode("utf-8"))
        bad = sorted(n for n, h in rows.items() if n not in files or sha(files[n]) != h)
        unl = sorted(set(files) - set(rows) - {m})
        res["checks"].append({"manifest": m, "listed": len(rows), "mismatch_or_missing": bad, "unlisted": unl})
        # an own manifest may cover only part of the folder (its own scope); unlisted files then need the pinned list
        res["ok"] &= not bad and (not unl or bool(spec.get("pinned_digests")))
    pin = spec.get("pinned_digests")
    if pin:
        pfile, prefix = repo / pin["file"], pin.get("prefix", "")
        rows = {n[len(prefix):]: h for n, h in read_manifest(pfile.read_text(encoding="utf-8")).items()
                if n.startswith(prefix)}
        bad = sorted(n for n, h in rows.items() if n not in files or sha(files[n]) != h)
        unl = sorted(set(files) - set(rows))
        res["checks"].append({"manifest": f"{pin['file']} ({prefix}*)", "listed": len(rows),
                              "mismatch_or_missing": bad, "unlisted": unl})
        res["ok"] &= bool(rows) and not bad and not unl
    if not res["checks"]:
        res["checks"].append({"manifest": "none", "listed": 0, "mismatch_or_missing": [], "unlisted": sorted(files)})
        res["ok"] = False
    return res


# ------------------------------------------------------------------------------------------------ comparison
def _num(s):
    if isinstance(s, bool) or s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip()
    if t in ("NA", "NaN", "nan"):
        return math.nan
    if t in ("Inf", "inf", "Infinity"):
        return math.inf
    if t in ("-Inf", "-inf", "-Infinity"):
        return -math.inf
    try:
        return float(t)
    except ValueError:
        return None


def rule_tol(r: dict, o: float) -> float:
    return r.get("abs", 0.0) + r.get("rel", 0.0) * abs(o) + r.get("rel_max1", 0.0) * max(1.0, abs(o))


def tol_of(tol: dict | None, o: float) -> float | None:
    """The campaign's predeclared numeric criteria; the TIGHTEST one at this value (never a looser one)."""
    if not tol or not tol.get("declared") or not tol.get("rules"):
        return None
    return min(rule_tol(r, o) for r in tol["rules"])


def compare_value(committed, rerun, tol: dict | None) -> tuple[str, float | None, float | None]:
    if committed == rerun and type(committed) is type(rerun):
        return "EXACT", 0.0, None
    a, b = _num(committed), _num(rerun)
    if a is None or b is None:
        return "DIFF", None, None
    if (math.isnan(a) and math.isnan(b)) or a == b:
        return "EXACT", 0.0, None
    d = abs(a - b) if math.isfinite(a) and math.isfinite(b) else math.inf
    t = tol_of(tol, a) if math.isfinite(a) else None
    if t is not None and d <= t:
        return "WITHIN_TOLERANCE", d, t
    return "DIFF", d, t


def flatten_json(x, p="$") -> dict:
    if isinstance(x, dict):
        out = {}
        if not x:
            out[p] = {}
        for k, v in x.items():
            out.update(flatten_json(v, f"{p}.{k}"))
        return out
    if isinstance(x, list):
        out = {}
        if not x:
            out[p] = []
        for i, v in enumerate(x):
            out.update(flatten_json(v, f"{p}[{i}]"))
        return out
    return {p: x}


def flatten_csv(b: bytes, key: list[str] | None = None, ignore: tuple[str, ...] = ()) -> dict:
    """Cells keyed by row number and column (or by the declared key columns: order-free, e.g. replicate files written
    in a different chunk order); ignored columns (declared non-reference metadata such as wall-clock seconds) are
    dropped and listed in the addendum."""
    rows = list(csv.reader(io.StringIO(b.decode("utf-8-sig"))))
    if not rows:
        return {}
    head = rows[0]
    out = {f"header[{j}]": h for j, h in enumerate(head)}
    seen: set[str] = set()
    for i, r in enumerate(rows[1:], 1):
        rid = f"row{i}"
        if key:
            if len(r) != len(head):
                rid = f"row{i}(bad width)"
            else:
                rid = "[" + ",".join(f"{k}={r[head.index(k)]}" for k in key) + "]"
                if rid in seen:                      # duplicate key: first occurrence kept (the summariser's rule)
                    continue
                seen.add(rid)
        if len(r) != len(head):
            out[f"{rid}.__width__"] = len(r)
        for j, v in enumerate(r):
            col = head[j] if j < len(head) else str(j)
            if col in ignore:
                continue
            out[f"{rid}.{col}"] = v
    return out


def compare_file(name: str, committed: bytes, rerun: bytes, tol: dict | None, opts: dict | None = None) -> dict:
    opts = opts or {}
    info = (tol or {}).get("info_tier")
    res = {"file": name, "byte_identical": committed == rerun, "values": 0, "exact": 0, "within_tolerance": 0,
           "diff": 0, "diff_within_info_tier": 0, "rows": [], "max_abs_diff": 0.0}
    low = (opts.get("produced") or name).lower()      # the format follows the produced file (labels may differ)
    try:
        if low.endswith(".json"):
            a, b = flatten_json(json.loads(committed)), flatten_json(json.loads(rerun))
        elif low.endswith(".csv"):
            key, ign = opts.get("csv_key"), tuple(opts.get("ignore_columns", ()))
            a, b = flatten_csv(committed, key, ign), flatten_csv(rerun, key, ign)
            if ign:
                res["ignored_columns"] = list(ign)
        else:
            a = b = None
    except (ValueError, UnicodeDecodeError) as e:
        a = b = None
        res["parse_note"] = f"not parsed ({type(e).__name__}); compared byte by byte"
    if a is None:
        res["values"] = 1
        if res["byte_identical"]:
            res["exact"] = 1
        else:
            res["diff"] = 1
            res["rows"].append((name, "<bytes>", "DIFF", sha(committed), sha(rerun), "", ""))
        return res
    for k in sorted(set(a) | set(b), key=str):
        res["values"] += 1
        if k not in a or k not in b:
            res["diff"] += 1
            res["rows"].append((name, k, "DIFF", repr(a.get(k, "<absent>")), repr(b.get(k, "<absent>")), "", ""))
            continue
        v, d, t = compare_value(a[k], b[k], tol)
        res[{"EXACT": "exact", "WITHIN_TOLERANCE": "within_tolerance", "DIFF": "diff"}[v]] += 1
        if v == "DIFF" and info and d is not None and math.isfinite(d):
            o = _num(a[k])
            if d <= info.get("abs", 0.0) + info.get("rel", 0.0) * abs(o) + info.get("rel_max1", 0.0) * max(1.0, abs(o)):
                res["diff_within_info_tier"] += 1
                v = "DIFF(within info tier)"
        if d is not None and math.isfinite(d):
            res["max_abs_diff"] = max(res["max_abs_diff"], d)
        if not res["byte_identical"]:
            res["rows"].append((name, k, v, json.dumps(a[k]), json.dumps(b[k]),
                                "" if d is None else repr(d), "" if t is None else repr(t)))
    return res


# ------------------------------------------------------------------------------------------------ execution
class Env:
    def __init__(self, a, repo: Path):
        self.repo = repo
        self.rscript = a.rscript
        self.oracle_lib = a.oracle_lib.replace("\\", "/")
        self.app_libs = [x.replace("\\", "/") for x in (a.app_lib or [str(repo / "r" / "library"),
                                                                   str(repo / "r" / "library_v160")])]
        self.python = sys.executable
        self.sandbox = Path(a.sandbox)
        self.keep = a.keep_sandbox
        venv = Path(sys.executable).resolve().parents[1]
        self.priv: list[tuple[str, str]] = [(str(venv), "<APP_VENV>"), (venv.as_posix(), "<APP_VENV>")]
        for lib, label in zip(self.app_libs, ("<APP_LIB>", "<APP_LIB_V160>")):   # junction targets as R reports them
            real = Path(os.path.realpath(lib))
            if real != Path(lib):
                self.priv += [(str(real), label), (real.as_posix(), label)]

    def sanitize(self, text: str, sb: Path | None = None) -> str:
        pairs = list(self.priv)
        if sb is not None:
            for form in (str(sb), sb.as_posix(), str(sb).replace("\\", "\\\\")):
                pairs.append((form, "<SANDBOX>"))
        for old, new in sorted(pairs, key=lambda p: -len(p[0])):
            text = text.replace(old, new)
            if re.match(r"^[A-Za-z]:", old):
                text = text.replace(old[0].swapcase() + old[1:], new)
        return USER_RX.sub("<USERPROFILE>", text)


def prelude(libs: list[str], session_out: str) -> str:
    return "\n".join([
        "## ---- pf019 verifier prelude (as-run copy only; the committed script is unchanged) ----",
        "local(base::.libPaths(c(" + ", ".join(json.dumps(x) for x in libs) + ")))",
        ".pf019_e <- new.env()",
        "invisible(reg.finalizer(.pf019_e, function(e) {",
        "  ns <- sort(loadedNamespaces())",
        "  pk <- lapply(ns, function(n) list(package = n, version = as.character(utils::packageVersion(n)),",
        "    lib = tryCatch(dirname(getNamespaceInfo(n, 'path')), error = function(err) NA_character_)))",
        "  x <- list(r_version = R.version.string, platform = R.version$platform, lib_paths = base::.libPaths(),",
        "    rng_kind = RNGkind(), loaded_namespaces = pk)",
        f"  con <- file({json.dumps(session_out)}, 'w', encoding = 'UTF-8'); on.exit(close(con))",
        "  if (requireNamespace('jsonlite', quietly = TRUE)) writeLines(jsonlite::toJSON(x, auto_unbox = TRUE,",
        "    pretty = TRUE), con) else dput(x, con)",
        "}, onexit = TRUE))",
        ".libPaths <- function(new, include.site = TRUE) {",
        "  if (missing(new)) return(base::.libPaths())",
        "  message('[pf019] script call .libPaths(', paste(deparse(new), collapse = ' '),",
        "    ') neutralised: the pinned library path is kept')",
        "  invisible(base::.libPaths())",
        "}",
        "## ---- end of prelude; the campaign script follows verbatim (declared substitutions listed in run.json) ----",
        ""])


def subst(v: str, m: dict) -> str:
    for k, x in m.items():
        v = v.replace("{" + k + "}", x)
    return v


def expand_outputs(step: dict, folder: Path) -> list[dict]:
    """Declared outputs, or a glob over the COMMITTED folder (include / exclude) -> one output per committed file."""
    outs = list(step.get("outputs", []))
    g = step.get("outputs_glob")
    if g:
        names = sorted({f.relative_to(folder).as_posix() for pat in g["include"] for f in folder.glob(pat) if f.is_file()}
                       - set(g.get("exclude", [])))
        if not names:
            raise SpecError(f"{folder}: outputs_glob matches no committed file")
        outs += [{"produced": "{dir}/" + n, "committed": n} for n in names]
    if not outs:
        raise SpecError(f"{folder}: step {step['id']} declares no output")
    return outs


def external_committed(paths: list[str]) -> tuple[bytes, list[dict]]:
    """Committed values kept OUTSIDE the campaign folder (e.g. the archived raw replicate CSVs of an MC calibration):
    the files are concatenated (CSV: header kept once); their SHA-256 are recorded in the addendum."""
    rec, parts = [], []
    for i, p in enumerate(paths):
        b = Path(p).read_bytes()
        rec.append({"path": p, "sha256": sha(b), "bytes": len(b)})
        if i and p.lower().endswith(".csv"):
            b = b.split(b"\n", 1)[1] if b"\n" in b else b""
        parts.append(b if b.endswith(b"\n") or not b else b + b"\n")
    return b"".join(parts), rec


def run_step(env: Env, folder_rel: str, step: dict, tol: dict | None, out_dir: Path, fixtures_root: Path) -> dict:
    sid = step["id"]
    sb = env.sandbox / folder_rel.replace("/", "__") / sid
    if sb.exists():
        shutil.rmtree(sb)
    tree = sb / "tests"
    for src_rel in step.get("tree", ["tests/fixtures/v160"]):
        s = fixtures_root / src_rel
        if s.is_dir():
            shutil.copytree(s, sb / src_rel, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for f in sorted((fixtures_root / "tests").glob("v1*_*oracle*.py")):
        tree.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, tree / f.name)
    cdir = sb / folder_rel
    nat = out_dir / "native_results" / sid
    if nat.exists():
        shutil.rmtree(nat)
    nat.mkdir(parents=True)
    work = sb / "_out"
    work.mkdir()
    m = {"dir": cdir.as_posix(), "fixtures": (sb / "tests" / "fixtures").as_posix(), "out": work.as_posix(),
         "oracle_lib": env.oracle_lib, "app_lib": env.app_libs[0], "app_lib2": env.app_libs[-1],
         "repo_tests": tree.as_posix()}
    outputs = expand_outputs(step, fixtures_root / folder_rel)
    for o in outputs:
        p = Path(subst(o["produced"], m))
        if p.exists():
            p.unlink()                           # a stale copy must never compare equal
    in_tree = step.get("script_base") == "repo"             # e.g. tests/v160_amd_oracle.py (writes into the tree)
    script = (sb if in_tree else cdir) / step["script"]
    original = ((fixtures_root if in_tree else fixtures_root / folder_rel) / step["script"]).read_bytes()
    for aux, pairs in step.get("aux_substitute", {}).items():   # files the script sources (as-run copies only)
        ap_ = cdir / aux
        t = ap_.read_text(encoding="utf-8")
        for old, new in pairs:
            if old not in t:
                raise SpecError(f"{folder_rel}/{sid}: declared substitution not found in {aux}: {old!r}")
            t = t.replace(old, subst(new, m))
        ap_.write_bytes(t.encode("utf-8"))
    as_run = original.decode("utf-8")
    applied = []
    for old, new in step.get("substitute", []):
        new_v = subst(new, m)
        if old not in as_run:
            raise SpecError(f"{folder_rel}/{sid}: declared substitution not found: {old!r}")
        applied.append({"file": step["script"], "old": old, "new": env.sanitize(new_v, sb), "count": as_run.count(old)})
        as_run = as_run.replace(old, new_v)
    for aux, pairs in step.get("aux_substitute", {}).items():
        applied += [{"file": aux, "old": o_, "new": env.sanitize(subst(n_, m), sb), "count": 1} for o_, n_ in pairs]
    session = sb / "_session.json"
    lang = step["lang"]
    if lang == "R":
        libs = ([env.oracle_lib] if step.get("oracle_first", True) else []) + env.app_libs
        as_run = prelude(libs, session.as_posix()) + as_run
        script.write_bytes(as_run.encode("utf-8"))
        cmd = [env.rscript, "--vanilla", str(script)] + [subst(x, m) for x in step.get("args", [])]
        renv = {k: v for k, v in os.environ.items() if not k.upper().startswith("R_")}
        renv["R_LIBS_USER"] = "NULL_NOT_USED"
        renv["R_LIBS_SITE"] = "NULL_NOT_USED"
    else:
        script.write_bytes(as_run.encode("utf-8"))
        cmd = [env.python, "-I", str(script)] + [subst(x, m) for x in step.get("args", [])]
        renv = dict(os.environ)
        renv.pop("PYTHONPATH", None)
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(cdir if step.get("cwd", "dir") == "dir" else sb), capture_output=True,
                           env=renv, timeout=float(step.get("timeout_min", 120)) * 60)
        rc, so, se, timeout = p.returncode, p.stdout, p.stderr, False
    except subprocess.TimeoutExpired as e:
        rc, so, se, timeout = None, e.stdout or b"", e.stderr or b"", True
    secs = time.time() - t0
    if step.get("stdout_to"):
        Path(subst(step["stdout_to"], m)).write_bytes(so)
    (nat / "stdout.txt").write_text(env.sanitize(so.decode("utf-8", "replace"), sb), encoding="utf-8", newline="\n")
    (nat / "stderr.txt").write_text(env.sanitize(se.decode("utf-8", "replace"), sb), encoding="utf-8", newline="\n")
    sess = None
    if lang == "R" and session.is_file():
        (nat / "session.json").write_text(env.sanitize(session.read_text(encoding="utf-8"), sb), encoding="utf-8",
                                          newline="\n")
        try:
            sess = json.loads(session.read_text(encoding="utf-8"))
        except ValueError:
            sess = None
    files, missing = [], []
    for o in outputs:
        p = Path(subst(o["produced"], m))
        if o.get("committed_external"):
            committed_b, ext = external_committed(o["committed_external"])
        else:
            committed_b, ext = (fixtures_root / folder_rel / o["committed"]).read_bytes(), None
        if not p.is_file():
            missing.append(o["committed"])
            continue
        raw = p.read_bytes()
        store = nat / "outputs" / o["committed"]
        store.parent.mkdir(parents=True, exist_ok=True)
        try:
            txt = raw.decode("utf-8")
            clean = env.sanitize(txt, sb).encode("utf-8")
        except UnicodeDecodeError:
            clean = raw
        store.write_bytes(clean)
        c = compare_file(o["committed"], committed_b, raw, tol, o)
        c.update({"rerun_sha256": sha(raw), "committed_sha256": sha(committed_b), "stored_sanitized": clean != raw})
        if ext:
            c["committed_external"] = ext
        files.append(c)
    if rc != 0 or timeout:
        verdict = "RERUN_FAILED"
    elif missing:
        verdict = "RERUN_FAILED"
    elif any(f["diff"] for f in files):
        verdict = "DIFFERS"
    elif any(f["within_tolerance"] for f in files):
        verdict = "PASS_WITHIN_TOLERANCE"
    else:
        verdict = "PASS_EXACT"
    run = {"verifier": TOOL_VERSION, "step": sid, "kind": step["kind"], "lang": lang, "script": step["script"],
           "script_sha256": sha(original), "as_run_sha256": sha(as_run.encode("utf-8")),
           "command": [env.sanitize(x, sb) for x in cmd], "substitutions": applied,
           "libs": (([env.oracle_lib] if step.get("oracle_first", True) else []) + env.app_libs) if lang == "R" else [],
           "returncode": rc, "timeout": timeout, "seconds": round(secs, 1), "missing_outputs": missing,
           "verdict": verdict, "seeds": sorted({x or y or z for x, y, z in SEED_RX.findall(original.decode("utf-8", "replace"))})}
    run["libs"] = [env.sanitize(x) for x in run["libs"]]
    (nat / "run.json").write_text(json.dumps(run, indent=1) + "\n", encoding="utf-8", newline="\n")
    if not env.keep:
        shutil.rmtree(sb, ignore_errors=True)
    return {"run": run, "files": files, "session": sess,
            "stderr": env.sanitize(se.decode("utf-8", "replace"), sb), "stdout_tail":
                env.sanitize(so.decode("utf-8", "replace")[-2000:], sb)}


# ------------------------------------------------------------------------------------------------ reporting
def python_env(env: Env) -> dict:
    code = ("import json,sys,platform\nv={'python':sys.version.split()[0],'implementation':platform.python_implementation()}\n"
            "for m in ('numpy','scipy','mpmath','pandas'):\n"
            "    try:\n        v[m]=__import__(m).__version__\n    except Exception as e:\n        v[m]='absent'\n"
            "print(json.dumps(v))")
    p = subprocess.run([env.python, "-I", "-c", code], capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"error": p.stderr[-500:]}


def campaign_status(manifest_ok: bool, results: list[dict], deferred: list[dict], has_ref: bool) -> str:
    if not manifest_ok:
        return "MANIFEST_FAIL"
    if not has_ref:
        return "NO_REFERENCE_SCRIPT"
    v = [r["run"]["verdict"] for r in results]
    if any(x in ("RERUN_FAILED", "DIFFERS") for x in v):
        return "REFERENCE_FAIL"
    if not v:
        return "RERUN_DEFERRED_COST"
    return "REFERENCE_PASS_WITH_DEFERRALS" if deferred else "REFERENCE_PASS"


def write_reports(env: Env, folder_rel: str, spec: dict, man: dict, results: list[dict], pyenv: dict,
                  out_dir: Path, started: str) -> dict:
    tol = spec.get("tolerance") or {"declared": False}
    deferred = spec.get("deferred", [])
    not_ref = spec.get("not_reference", [])
    status = campaign_status(man["ok"], results, deferred, bool(spec.get("steps")) or bool(deferred))
    counts = {"values": 0, "exact": 0, "within_tolerance": 0, "diff": 0, "files": 0, "files_byte_identical": 0}
    for r in results:
        for f in r["files"]:
            counts["files"] += 1
            counts["files_byte_identical"] += f["byte_identical"]
            for k in ("values", "exact", "within_tolerance", "diff"):
                counts[k] += f[k]
    # comparison_values.csv: every value of every output that is not byte-identical
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["step", "file", "key", "verdict", "committed", "rerun", "abs_diff", "tolerance"])
    for r in results:
        for f in r["files"]:
            for row in f["rows"]:
                w.writerow([r["run"]["step"], *row])
    (out_dir / "comparison_values.csv").write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    # raw warnings / failures
    raw = [f"# Raw warnings and failures - {folder_rel} (pf019 verifier {TOOL_VERSION}; verbatim stderr, sanitized paths)",
           ""]
    for r in results:
        run = r["run"]
        raw += [f"## step {run['step']} ({run['script']}): returncode {run['returncode']}, verdict {run['verdict']}"
                + (", TIMEOUT" if run["timeout"] else "")]
        if run["missing_outputs"]:
            raw.append(f"missing outputs: {', '.join(run['missing_outputs'])}")
        raw += ["--- stderr ---", r["stderr"].rstrip() or "(empty)", ""]
    for d in deferred:
        raw += [f"## {d['script']}: {d['status']} (not executed in this rerun; see acceptance_addendum.md)", ""]
    for d in not_ref:
        raw += [f"## {d['script']}: {d['status']} (not executed in this rerun; see acceptance_addendum.md)", ""]
    if not results and not deferred and not not_ref:
        raw.append("(no step executed)")
    (out_dir / "raw_warnings_failures.txt").write_text("\n".join(raw) + "\n", encoding="utf-8", newline="\n")
    # addendum
    sess = next((r["session"] for r in results if r.get("session")), None)
    L = [f"# Acceptance addendum - {folder_rel} (Permanent Fixtures v0.19.0)", "",
         "**REFERENCE rerun record only.** It states whether the campaign's own reference / oracle scripts, re-executed",
         "in a clean native environment, reproduce the committed expected values. It is NOT an application acceptance",
         "and NOT a release acceptance (reference PASS, application PASS and release PASS are distinct).", "",
         f"- Campaign: {spec['pf']} - {spec.get('title', '')}; folder `{folder_rel}`",
         f"- Verifier: `tools/pf019/verify_campaign.py` {TOOL_VERSION}; run started {started} (UTC)",
         f"- **Campaign rerun status: {status}**",
         f"- Manifest: {'PASS' if man['ok'] else 'FAIL'} ({man['files']} files; " +
         "; ".join(f"{c['manifest']}: {c['listed']} listed, {len(c['mismatch_or_missing'])} mismatched/missing, "
                   f"{len(c['unlisted'])} unlisted" for c in man["checks"]) + ")"]
    if tol.get("declared"):
        L.append(f"- Tolerance (predeclared by the campaign, applied only to values not reproduced exactly): "
                 f"{tol.get('text')} - source: {tol.get('source')}")
    else:
        L.append("- Tolerance: **NO_TOLERANCE_DECLARED** for re-execution of the campaign's own scripts; compared "
                 "exactly (value by value). " + (tol.get("note") or ""))
    L += ["", "## Comparison counts", "",
          f"Output files compared: {counts['files']} ({counts['files_byte_identical']} byte-identical). Values: "
          f"{counts['values']}; EXACT {counts['exact']}; WITHIN_TOLERANCE {counts['within_tolerance']}; "
          f"DIFF {counts['diff']}.", "",
          "| step | script | kind | verdict | rc | time (s) | file | byte-identical | values | exact | within tol | diff "
          "| max abs diff |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        run = r["run"]
        fl = r["files"] or [None]
        for f in fl:
            if f is None:
                L.append(f"| {run['step']} | `{run['script']}` | {run['kind']} | **{run['verdict']}** | "
                         f"{run['returncode']} | {run['seconds']} | (no output) | - | 0 | 0 | 0 | 0 | - |")
            else:
                L.append(f"| {run['step']} | `{run['script']}` | {run['kind']} | **{run['verdict']}** | "
                         f"{run['returncode']} | {run['seconds']} | `{f['file']}` | {'yes' if f['byte_identical'] else 'no'} "
                         f"| {f['values']} | {f['exact']} | {f['within_tolerance']} | {f['diff']} | "
                         f"{f['max_abs_diff']:.3g} |")
    L += ["", "Per value: a byte-identical output file means every value in it is EXACT; every value of a file that is "
          "not byte-identical is listed with its verdict in `comparison_values.csv` (committed value, rerun value, "
          "absolute difference, tolerance).", ""]
    ext = [(r["run"]["step"], f) for r in results for f in r["files"] if f.get("committed_external") or
           f.get("ignored_columns")]
    if ext:
        L += ["## Committed values kept outside the campaign folder / excluded columns", ""]
        for st, f in ext:
            if f.get("committed_external"):
                L.append(f"- {st}: `{f['file']}` = " + " + ".join(f"`{env.sanitize(e['path'])}` (SHA-256 {e['sha256']})"
                                                               for e in f["committed_external"]))
            if f.get("ignored_columns"):
                L.append(f"- {st}: `{f['file']}`: column(s) {', '.join(f['ignored_columns'])} excluded (declared "
                         "non-reference metadata, e.g. wall-clock seconds)")
        L.append("")
    if deferred or not_ref:
        L += ["## Not re-executed in this rerun", "", "| script | status | estimate | existing evidence |", "|---|---|---|---|"]
        for d in deferred + not_ref:
            L.append(f"| `{d['script']}` | {d['status']} | {d.get('estimate', '-')} | {d.get('evidence', '-')} |")
        L.append("")
    if spec.get("notes"):
        L += ["## Notes", ""] + [f"- {n}" for n in spec["notes"]] + [""]
    L += ["## Environment", ""]
    L.append(f"- Host: {platform.system()} {platform.release()}; verifier Python {sys.version.split()[0]}")
    L.append(f"- Python oracle interpreter (`python -I`, application venv): " +
             ", ".join(f"{k} {v}" for k, v in pyenv.items()))
    if sess:
        L.append(f"- R: {sess.get('r_version')} ({sess.get('platform')}); RNG kind at exit: "
                 f"{', '.join(sess.get('rng_kind') or [])}")
        L.append("- R library paths (in order): " + "; ".join(f"`{env.sanitize(p)}`" for p in sess.get("lib_paths", [])))
        pk = {}
        for r in results:
            for n in ((r.get("session") or {}).get("loaded_namespaces") or []):
                pk[n["package"]] = n["version"]
        L.append("- R packages loaded by the reference steps: " + ", ".join(f"{k} {v}" for k, v in sorted(pk.items())))
    L.append("- Seeds (as written in the scripts): " + "; ".join(
        f"{r['run']['step']}: {', '.join(r['run']['seeds']) or 'none set in the script'}" for r in results))
    subs = [(r["run"]["step"], s) for r in results for s in r["run"]["substitutions"]]
    if subs:
        L += ["", "## Declared substitutions in the as-run copies (committed scripts unchanged)", ""]
        L += [f"- {st}: `{s['old']}` -> `{s['new']}` ({s['count']}x)" for st, s in subs]
    if any(r["run"]["lang"] == "R" for r in results):
        L += ["", "Every R script's own `.libPaths(...)` call (if any) was neutralised by the verifier prelude and logged "
              "on stderr: only the pinned libraries listed above were on the path (R_* environment variables removed).",
              ""]
    (out_dir / "acceptance_addendum.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    summary = {"verifier": TOOL_VERSION, "folder": folder_rel, "pf": spec["pf"], "status": status, "manifest_ok": man["ok"],
               "tolerance": "DECLARED" if tol.get("declared") else "NO_TOLERANCE_DECLARED", **counts,
               "steps": {r["run"]["step"]: r["run"]["verdict"] for r in results},
               "deferred": {d["script"]: d["status"] for d in deferred},
               "not_reference": {d["script"]: d["status"] for d in not_ref},
               "seconds": round(sum(r["run"]["seconds"] for r in results), 1)}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8",
                                          newline="\n")
    return summary


def verify_folder(env: Env, folder_rel: str, spec: dict, out_dir: Path, fixtures_root: Path, pyenv: dict,
                  only_step: str | None = None) -> dict:
    started = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
    out_dir.mkdir(parents=True, exist_ok=True)
    man = check_manifest(fixtures_root / folder_rel, spec, fixtures_root)
    tol = spec.get("tolerance")
    results = []
    for step in spec.get("steps", []):
        if only_step and step["id"] != only_step:
            continue
        print(f"[pf019] {folder_rel} :: {step['id']} ...", flush=True)
        r = run_step(env, folder_rel, step, tol, out_dir, fixtures_root)
        print(f"[pf019] {folder_rel} :: {step['id']} -> {r['run']['verdict']} ({r['run']['seconds']} s)", flush=True)
        results.append(r)
    return write_reports(env, folder_rel, spec, man, results, pyenv, out_dir, started)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--campaign", action="append", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--specs", type=Path, default=SPECS)
    ap.add_argument("--repo", type=Path, default=REPO)
    ap.add_argument("--out-root", type=Path, required=True)
    ap.add_argument("--sandbox", required=True)
    ap.add_argument("--rscript", default=DEFAULT_RSCRIPT)
    ap.add_argument("--oracle-lib", default=DEFAULT_ORACLE_LIB)
    ap.add_argument("--app-lib", action="append")
    ap.add_argument("--only-step")
    ap.add_argument("--keep-sandbox", action="store_true")
    a = ap.parse_args(argv)
    specs = json.loads(a.specs.read_text(encoding="utf-8"))
    camp = specs["campaigns"]
    names = list(camp) if a.all else a.campaign
    if not names:
        ap.error("give --campaign or --all")
    env = Env(a, a.repo)
    pyenv = python_env(env)
    bad = 0
    for n in names:
        if n not in camp:
            print(f"[pf019] unknown campaign {n}", file=sys.stderr)
            return 2
        spec = camp[n]
        s = verify_folder(env, spec["path"], spec, a.out_root / n, a.repo, pyenv, a.only_step)
        print(f"[pf019] {n}: {s['status']} (values {s['values']}, exact {s['exact']}, within tol "
              f"{s['within_tolerance']}, diff {s['diff']})", flush=True)
        bad += s["status"] not in PASS_STATES
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
