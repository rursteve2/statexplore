"""Integrity of a v1.8.0 build: the ten rows of MA-043 (tests/fixtures/v180/rules/MA-043_MA-044_build.md), read from the built files.

    python build_integrity.py --commit <40 hex> --app <extracted StatExplore folder> --portable <zip> --source <source zip>
                              --setup <Setup.exe> --archive <folder with the archived R package zips and source packages>
                              --inventory-171 <Candidate_Runtime_Inventory_1.7.1.json> --build-log <build.txt>
                              [--sums <SHA256SUMS file>] [--kit-results <acceptance results zip>] [--rebuild <second StatExplore folder>] [--out <json>]

Standard library only; reads, never changes. A row without its input is NOT RUN, never a pass. Exit 0 = all ten rows PASS, 1 = a row
failed, 3 = no row failed but at least one is NOT RUN.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import f180_rules as R  # noqa: E402
from sx_provenance import tree_digest  # noqa: E402

LOCKS = ("r/packages.lock.json", "r/packages_v160_additions.lock.json", "r/packages_v170_additions.lock.json", "r/packages_v180_additions.lock.json")
WORKER = "src/statexplore/r/worker.R"
LEFT_OUT = ("doc", "tests", "help", "html")                     # packaging/build.py leaves these folders of a package out
UNWANTED = re.compile(r"(^|/)(tests/fixtures|pytest|_pytest|\.git|platform180|fq1\d\d)(/|$)|\.sxp$|(^|/)test_[^/]*\.py$", re.I)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def file_sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def tree(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): file_sha(p) for p in sorted(folder.rglob("*")) if p.is_file()}


class Report:
    def __init__(self):
        self.rows: list[dict] = []

    def add(self, n: int, what: str, problems: list | None, detail="") -> None:
        """problems None = the input is missing (NOT RUN)."""
        s = "NOT RUN" if problems is None else "FAIL" if problems else "PASS"
        self.rows.append({"row": n, "check": what, "status": s, "problems": list(problems or [])[:20], "detail": detail})
        print(f"{s:8} {n:2} {what}" + (f": {problems[:4]}" if problems else f" ({detail})" if detail else ""))


def commit_rows(a, app_files: dict) -> list:
    bad = []
    b = json.loads((a.app / "_internal/statexplore/_build.json").read_text(encoding="utf-8"))
    if b["commit"] != a.commit or b["clean"] is not True or b["version"] != R.CANDIDATE_VERSION:
        bad.append(f"build record: {b['version']} {b['commit']} clean={b['clean']}")
    with zipfile.ZipFile(a.source) as z:
        if z.comment.decode("ascii", "replace") != a.commit:
            bad.append("the source archive names another commit")
        src = {n.split("/", 1)[1]: z.read(n) for n in z.namelist() if "/" in n and not n.endswith("/")}
    if tree_digest(src.items())[0] != b["src_digest"]:
        bad.append("the compiled source is not the source archive")
    with zipfile.ZipFile(a.portable) as z:
        inside = {i.filename.split("/", 1)[1]: i for i in z.infolist() if not i.is_dir()}
        if set(inside) != set(app_files):
            bad.append(f"portable ZIP and folder differ: {sorted(set(inside) ^ set(app_files))[:5]}")
        bad += [f"portable ZIP: {n} differs" for n in inside if n in app_files and sha(z.read(inside[n])) != app_files[n]][:5]
    return bad, src


def r_package_rows(a, app_files: dict) -> list:
    lock, bad = json.loads((ROOT / LOCKS[-1]).read_text(encoding="utf-8")), []
    for p, v in lock["packages"].items():
        z = a.archive / f"{p}_{v}.zip"
        if not z.is_file() or file_sha(z) != lock["sha256"][p]:
            bad.append(f"{z.name}: not the archived file of the lock")
            continue
        with zipfile.ZipFile(z) as f:
            want = {f"rlib/{n}": sha(f.read(n)) for n in f.namelist() if not n.endswith("/") and not set(n.split("/")[1:-1]) & set(LEFT_OUT)}
        have = {k: h for k, h in app_files.items() if k.startswith(f"rlib/{p}/")}
        if want != have:
            bad.append(f"{p}: {len(set(want.items()) ^ set(have.items()))} file entries differ from the archived package")
    return bad


def runtime_rows(a, app_files: dict) -> list:
    old = json.loads(a.inventory_171.read_text(encoding="utf-8"))["files"]
    new = {k: v for k, v in app_files.items() if k.startswith(("R/", "rlib/"))}
    added = {k.split("/")[1] for k in set(new) - set(old)}
    bad = [f"missing: {k}" for k in sorted(set(old) - set(new))] + \
          [f"changed: {k}" for k in sorted(old) if k in new and new[k] != old[k] and k != "rlib/packages.lock.json"]
    if added != set(R.RUNTIME_ADDITION_V180):
        bad.append(f"added folders {sorted(added)}")
    lock = json.loads((a.app / "rlib/packages.lock.json").read_text(encoding="utf-8"))
    if "4.6.2" not in lock["R"]:
        bad.append(f"R is {lock['R']}")
    return bad


def notice_rows(a) -> list:
    text, bad = (a.app / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8"), []
    bad += [f"not named: {p} {v}" for p, v in R.RUNTIME_ADDITION_V180.items() if f"{p} {v}" not in text]
    bad += [f"not named: {t}" for t in ("MathJax 4.0.0", "Apache-2.0", "GPL-3") if t not in text]
    bad += [f"license text missing: {n}" for n in ("GPL-2", "GPL-3", "Apache-2.0") if not (a.app / "R/share/licenses" / n).is_file()]
    bad += [f"source package not archived: {p}" for p, v in R.RUNTIME_ADDITION_V180.items() if not (a.archive / f"{p}_{v}.tar.gz").is_file()]
    return bad


def loaded_rows(results: Path) -> list:
    with zipfile.ZipFile(results) as z:
        env = json.loads(z.read("environment.json"))
        rows = {r["check_id"]: r for r in csv.DictReader(io.StringIO(z.read("results.csv").decode("utf-8-sig")))}
    r = rows.get("X180.packages.bundled")
    bad = [] if r and r["status"] == "PASS" else [f"X180.packages.bundled: {r['status'] if r else 'not in these results'}"]
    return bad if env.get("frozen") is True else bad + ["the results are not from the built program"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--commit", required=True)
    for n in ("app", "portable", "source"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    for n in ("setup", "archive", "inventory-171", "build-log", "sums", "kit-results", "rebuild", "out"):
        ap.add_argument(f"--{n}", type=Path)
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.commit):
        print("REFUSED: --commit needs 40 hexadecimal digits")
        return 2
    T, files = Report(), tree(a.app)
    bad, src = commit_rows(a, files)
    T.add(1, "commit: program, build record, portable and source archive are the same", bad, "the installer is built from the same folder; its content is compared in the attended installation")
    listing = {p.name: file_sha(p) for p in (a.portable, a.source, a.setup, a.app / "StatExplore.exe") if p}
    if a.sums:
        want = {ln.split("  ", 1)[1].strip().rsplit("/", 1)[-1]: ln.split("  ", 1)[0] for ln in a.sums.read_text(encoding="utf-8").splitlines() if "  " in ln}
        T.add(2, "hashes: listed values equal the files", [f"{n}: {'not listed' if n not in want else 'differs'}" for n, h in listing.items() if want.get(n) != h] + ([] if a.setup else ["installer not given"]))
    else:
        T.add(2, "hashes: listed values equal the files", None)
    T.add(3, "the five R packages are the archived files of the lock", r_package_rows(a, files) if a.archive else None)
    pins = {**R.SOURCE_PINS, **R.SOURCE_PINS_NEW}
    T.add(4, "lock files: the earlier ones unchanged, the new one present", [k for k in LOCKS if k not in src or not sha(src[k]).startswith(pins[k])])
    T.add(5, "R 4.6.2 and the existing libraries equal the 1.7.1 inventory", runtime_rows(a, files) if a.inventory_171 else None)
    w = files.get("_internal/statexplore/r/worker.R", "")
    T.add(6, "worker script unchanged against 1.7.1", [] if w.startswith(pins[WORKER]) and sha(src.get(WORKER, b"")) == w else ["worker.R differs"])
    T.add(7, "packages loaded by a meta-analysis come from the program only (kit check X180.packages.bundled)", loaded_rows(a.kit_results) if a.kit_results else None)
    T.add(8, "notices, license texts and archived source packages", notice_rows(a) if a.archive else None)
    scan = [k for k in files if UNWANTED.search(k)]
    if a.build_log:
        log = a.build_log.read_text(encoding="utf-8", errors="replace")
        n = len(re.findall(r"^privacy check: \d+ files .*no builder identity", log, re.M))
        T.add(9, "content: no development files; the build's privacy check is clean for folder and ZIP", scan + ([] if n >= 3 else [f"{n} clean privacy checks in the build log, 3 expected"]))
    else:
        T.add(9, "content: no development files; the build's privacy check is clean for folder and ZIP", scan or None)
    if a.rebuild:
        other = tree(a.rebuild)
        T.add(10, "rebuild from the same commit: same file list", sorted(set(files) ^ set(other)), "files with other bytes, to be explained: " + ", ".join(k for k in files if other.get(k, files[k]) != files[k]))
    else:
        T.add(10, "rebuild from the same commit: same file list", None)
    states = [r["status"] for r in T.rows]
    verdict = "FAIL" if "FAIL" in states else "INCOMPLETE" if "NOT RUN" in states else "PASS"
    if a.out:
        a.out.write_text(json.dumps({"schema": "sx-build-integrity/1", "verdict": verdict, "commit": a.commit, "sha256": listing, "files": len(files), "rows": T.rows}, indent=1) + "\n", encoding="utf-8")
    print(f"{verdict}: {states.count('PASS')} of 10 rows pass, {states.count('NOT RUN')} not run")
    return {"PASS": 0, "FAIL": 1, "INCOMPLETE": 3}[verdict]


if __name__ == "__main__":
    sys.exit(main())
