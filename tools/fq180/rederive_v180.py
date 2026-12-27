"""Derives every pin and register of v1.8.0 again after a merge, in one go and in the documented order (docs/v1.8.0/WS_KIT_NOTES.md, section 6).

    python tools/fq180/rederive_v180.py            dry run: does everything, lists what would change, puts every file back
    python tools/fq180/rederive_v180.py --write    the same, and keeps the changes (review the git diff, then commit)

Run it with the application's Python from the repository root. Nothing is judged here: a listed change is reviewed by a person. Steps:
  1. acceptance contract: TEACHING_LIBRARY_MANIFEST = digest of the shipped manifest.json (the earlier value stays named beside it)
  2. outcomes_v180.json: SEM refusal ids of the live code that v1.7.1 does not have (`new_sem_refusal_ids`)
  3. f180_rules.py: groups whose tests are in the tree leave PENDING_WS180; the digest of the ATA controller
  4. generators: kit data, runner port, offline contract, timing protocol, registers, code registers, Excel checklist
Problems are listed and give exit code 1: a manifest that does not fit its content files, a test file without a stage, a failed or
unstable generator. Not done here: version step, inventory binding, README, release notes, outcomes of defects and checks.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools" / "fq180")]
sys.dont_write_bytecode = True
CONTRACT, RULES, OUTCOMES = "src/statexplore/acceptance/contract.py", "tools/fq180/f180_rules.py", "docs/v1.8.0/outcomes_v180.json"
GENERATORS = [     # script, how it is told to write, files it writes (folders: every file in them)
    ("tools/make_v180_kit_data.py", [], ["src/statexplore/acceptance/x180_data.py"]),
    ("tools/fq180/port_f180.py", ["--write"], ["tools/fq180"]),
    ("tools/fq180/mk_offline_f180.py", [], ["tools/fq180/contracts/offline_f180.json"]),
    ("tools/fq180/mk_perf_protocol_f180.py", [], ["tools/perf_protocol_v180_rev1.json", "tools/perf_protocol_v180_rev1_opt_v163.json"]),
    ("docs/v1.8.0/make_registers.py", [], ["docs/v1.8.0"]),
    ("docs/v1.8.0/make_code_registers.py", [], ["docs/v1.8.0"]),
    ("docs/v1.8.0/make_excel_checklist_v180.py", [], ["docs/v1.8.0"]),
]


def _files() -> list[Path]:
    out = {ROOT / CONTRACT, ROOT / RULES}
    for _s, _a, targets in GENERATORS:
        for t in targets:
            p = ROOT / t
            out |= {q for q in p.rglob("*") if q.is_file() and "__pycache__" not in q.parts} if p.is_dir() else {p}
    return sorted(out)


def _edit(rel: str, pattern: str, new) -> None:
    """Replace the one match of `pattern`; anything else than one match stops the script."""
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    text, n = re.subn(pattern, new, raw, flags=re.M)
    if n != 1:
        raise SystemExit(f"{rel}: {pattern!r} matches {n} times, expected once")
    p.write_bytes(text.encode("utf-8"))


def teaching_pin(problems: list[str]) -> None:
    from statexplore import teaching_library as TL

    data = Path(TL.__file__).parent / "data"
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))["files"]
    live = {rel: TL.file_digest(data.joinpath(*rel.split("/"))) for rel in TL.content_files()}
    if live != manifest:
        problems.append(f"teaching library: manifest.json does not fit {sorted(k for k in set(live) | set(manifest) if live.get(k) != manifest.get(k))[:5]}; "
                        "after a reviewed content change run tools/teach_library_manifest.py first")
    digest = TL.file_digest(data / "manifest.json")

    def line(m):
        if m.group(1) == digest:
            return m.group(0)
        seen = [m.group(1), *re.findall(r"[0-9a-f]{64}", m.group(2))]
        return f'TEACHING_LIBRARY_MANIFEST = "{digest}"   # file_digest(manifest.json); earlier: ' + ", ".join(dict.fromkeys(seen))
    _edit(CONTRACT, r'^TEACHING_LIBRARY_MANIFEST = "([0-9a-f]{64})"(.*)$', line)


def refusal_ids() -> None:
    import csv

    from statexplore.analysis.sem.refusals import definitions

    with (ROOT / "docs/v1.7.1/capability_register_v1.7.1.csv").open(encoding="utf-8", newline="") as f:
        old = {r["id"] for r in csv.DictReader(f)}
    p = ROOT / OUTCOMES
    o = json.loads(p.read_text(encoding="utf-8"))
    o["new_sem_refusal_ids"] = sorted(set(definitions()) - old)
    p.write_bytes((json.dumps(o, indent=1) + "\n").encode("utf-8"))


def runner_rules(problems: list[str]) -> None:
    import f180_rules as R

    tests = [f"tests/{p.name}" for p in (ROOT / "tests").glob("test_v180_*.py")]
    stages = {t: R.suite_stage(t) for t in tests}
    problems += [f"{t}: no stage for this file name (f180_rules.WS180)" for t, s in stages.items() if s == "v180_other"]
    left = tuple(w for w in R.PENDING_WS180 if f"v180_{w}" not in stages.values())
    _edit(RULES, r"^PENDING_WS180 = \(.*?\)", lambda _m: f"PENDING_WS180 = {left!r}")
    r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); from controller import adapter as A; print(A.controller_digest())",
                        str(ROOT / "qa/ata_adapter")], capture_output=True, text=True, timeout=120)
    if r.returncode or not re.fullmatch(r"[0-9a-f]{64}", r.stdout.strip()):
        problems.append("ATA controller digest: " + r.stderr[-300:])
    else:
        _edit(RULES, r"'controller_source_digest': '[0-9a-f]{64}'", lambda _m: f"'controller_source_digest': '{r.stdout.strip()}'")


def generate(problems: list[str]) -> None:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "QT_QPA_PLATFORM": "offscreen"}
    for check in (False, True):                          # written once, then every --check must agree
        for script, args, _t in GENERATORS:
            r = subprocess.run([sys.executable, "-B", str(ROOT / script), *(["--check"] if check else args)], cwd=ROOT, env=env, capture_output=True, text=True, errors="replace", timeout=600)
            if r.returncode:
                problems.append(f"{script}{' --check' if check else ''}: exit {r.returncode}: {(r.stdout + r.stderr).strip()[-300:]}")
            elif not check and "without a test: [" in r.stdout and "without a test: []" not in r.stdout:
                print("note:", r.stdout.strip().splitlines()[-1])


def show(before: dict[Path, bytes]) -> int:
    changed = 0
    for p in sorted(set(before) | set(_files())):
        a, b = before.get(p, b""), p.read_bytes() if p.is_file() else b""
        if a == b:
            continue
        changed += 1
        lines = [x for x in difflib.unified_diff(a.decode("utf-8", "replace").splitlines(), b.decode("utf-8", "replace").splitlines(), lineterm="", n=0) if x[:3] not in ("---", "+++") and x[:2] != "@@"]
        print(f"{p.relative_to(ROOT).as_posix()}: {sum(x[0] == '+' for x in lines)} lines added, {sum(x[0] == '-' for x in lines)} removed")
        print(*("    " + x[:200] for x in lines[:6]), sep="\n")
    return changed


def main(argv: list[str]) -> int:
    if set(argv) - {"--write"}:
        print(__doc__)
        return 2
    before, problems, keep = {p: p.read_bytes() for p in _files() if p.is_file()}, [], False
    try:
        teaching_pin(problems)
        refusal_ids()
        runner_rules(problems)
        generate(problems)
        n = show(before)
        keep = "--write" in argv and not problems
    finally:
        if not keep:                                     # also after an error or Ctrl+C: the tree is as it was
            for p in _files():
                if p not in before:
                    p.unlink()
            for p, b in before.items():
                if not p.is_file() or p.read_bytes() != b:
                    p.write_bytes(b)
    print(*(f"PROBLEM: {x}" for x in problems), sep="\n")
    print(f"{n} file(s) {'changed' if keep else 'would change; everything was put back'}" + (f"; {len(problems)} problem(s), nothing kept" if problems else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
