"""Build StatExplore Permanent Fixtures v0.17.0 (append-only successor of v0.16.0). Standard library only.

    python tools/make_permanent_fixtures.py <v0.16.0 folder or zip> <tests/fixtures/v150> <output folder>

Writes <out>/StatExplore_Permanent_Fixtures_v0.17.0/ (tree), <out>/StatExplore_Permanent_Fixtures_v0.17.0.zip and
<out>/StatExplore_Permanent_Fixtures_v0.17.0.zip.sha256. Every v0.16.0 file is carried byte-identically (verified
against SHA256SUMS_v0160.txt, and the parent ZIP against its accepted SHA-256). The new family PF086_104 holds byte
copies of the pinned provisional v1.5.0 cases (tests/fixtures/v150, pinned in tools/pf017/source_inputs.sha256)
plus generated READMEs, id map, route / oracle mapping, runner and the runner evidence under tools/pf017/evidence.
Deterministic: sorted ZIP entries, fixed timestamps and attributes, no clock or host data in any file.

Maintenance modes (rewrite data under tools/pf017, then rebuild):
    --pin-sources      re-pin the source inputs (only when a new library version is intended)
    --scan-tests DIR   regenerate tools/pf017/test_nodes.json from DIR/test_v150_*.py (consuming app test nodes)
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath

VERSION = "0.17.0"
TAG = "v0170"
ROOT_NAME = f"StatExplore_Permanent_Fixtures_v{VERSION}"
PARENT_MANIFEST = "SHA256SUMS_v0160.txt"
MANIFEST = f"SHA256SUMS_{TAG}.txt"
VERIFY = f"verify_manifest_{TAG}.py"
ZIP_TIME = (2026, 12, 12, 0, 0, 0)
DATA_DIR = Path(__file__).resolve().parent / "pf017"
SKIP_PARTS = {"__pycache__", ".pytest_cache"}
APP_STATUS = "PROPOSED / NOT_RUN (candidate-bound application comparison pending)"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def manifest_text(files: dict[str, bytes]) -> bytes:
    return "".join(f"{sha(files[k])}  {k}\n" for k in sorted(files)).encode("utf-8")


def csv_bytes(rows: list[list]) -> bytes:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue().encode("utf-8")


# ------------------------------------------------------------------------------------------------------ inputs
def load_parent(src: Path, expected_zip_sha: str | None) -> dict[str, bytes]:
    """v0.16.0 files (relative path -> bytes), verified complete against SHA256SUMS_v0160.txt."""
    files: dict[str, bytes] = {}
    if src.is_file():
        raw = src.read_bytes()
        if expected_zip_sha and sha(raw) != expected_zip_sha:
            raise SystemExit(f"parent ZIP SHA-256 {sha(raw)} != accepted {expected_zip_sha}")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            roots = {n.split("/")[0] for n in names}
            if len(roots) != 1:
                raise SystemExit("parent ZIP must have one root folder")
            pre = next(iter(roots)) + "/"
            for n in names:
                files[n[len(pre):]] = z.read(n)
    else:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                files[p.relative_to(src).as_posix()] = p.read_bytes()
    if PARENT_MANIFEST not in files:
        raise SystemExit("parent manifest missing: " + PARENT_MANIFEST)
    rows = [ln.split("  ", 1) for ln in files[PARENT_MANIFEST].decode("utf-8").splitlines() if ln.strip()]
    listed = {n for _, n in rows}
    if listed != set(files) - {PARENT_MANIFEST}:
        raise SystemExit("parent tree does not match its manifest (extra / missing files)")
    for digest, n in rows:
        if sha(files[n]) != digest:
            raise SystemExit("parent checksum mismatch: " + n)
    return files


def iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_file() and not (SKIP_PARTS & set(p.relative_to(root).parts)) and p.suffix != ".pyc":
            yield p


def load_sources(fixtures: Path, repo: Path, spec: dict) -> dict[str, bytes]:
    """Source key -> bytes. Keys: 'fixtures/<path under tests/fixtures/v150>' and 'repo/<supplement path>'. Top-level
    folders listed in cases.json `excluded_sources` (with the reason) are not library inputs."""
    excluded = spec.get("excluded_sources", {})
    src = {"fixtures/" + p.relative_to(fixtures).as_posix(): p.read_bytes() for p in iter_files(fixtures)
           if p.relative_to(fixtures).parts[0] not in excluded}
    for rel, _ in spec["supplements"]:
        p = repo / rel
        if not p.is_file():
            raise SystemExit("supplement missing: " + str(rel))
        src["repo/" + rel] = p.read_bytes()
    return src


def check_pins(src: dict[str, bytes], pin_file: Path) -> None:
    if not pin_file.is_file():
        raise SystemExit(f"{pin_file.name} missing: run --pin-sources once for a new library version")
    pins = dict(reversed(ln.split("  ", 1)) for ln in pin_file.read_text(encoding="utf-8").splitlines() if ln.strip())
    if set(pins) != set(src):
        miss, extra = sorted(set(pins) - set(src)), sorted(set(src) - set(pins))
        raise SystemExit(f"source inputs differ from the v{VERSION} pin: missing {miss[:5]} unpinned {extra[:5]}")
    bad = sorted(k for k in src if sha(src[k]) != pins[k])
    if bad:
        raise SystemExit(f"source inputs changed since the v{VERSION} pin (a new library version is needed): {bad[:5]}")


def place_sources(src: dict[str, bytes], spec: dict) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    layout = spec["layout"]
    for key, data in src.items():
        if key.startswith("repo/"):
            target = dict(spec["supplements"])[key[5:]]
        else:
            rel = key[len("fixtures/"):]
            target = None
            for prov, apath in layout:
                if rel == prov:
                    target = apath
                elif rel.startswith(prov + "/"):
                    target = apath + rel[len(prov):]
                if target:
                    break
            if target is None:
                raise SystemExit("source file not mapped by cases.json layout: " + rel)
        out[target] = data
    return out


# ------------------------------------------------------------------------------------------------- test scan
def scan_tests(tests_dir: Path, spec: dict) -> dict[str, list[str]]:
    """Per case: test node ids (file::[Class::]function, parametrization not expanded) that reference the case,
    directly or through module-level names / fixtures whose source mentions one of the case's tokens."""
    result: dict[str, set[str]] = {c["pf"]: set() for c in spec["cases"]}
    pats = {}
    for c in spec["cases"]:
        alts = [re.escape(t) + (r"(?![0-9a-z])" if re.fullmatch(r"V15[-_]PF\d+", t) else "") for t in c["test_tokens"]]
        pats[c["pf"]] = re.compile("|".join(alts))
    for path in sorted(tests_dir.glob("test_v150_*.py")):
        if path.name == "test_v150_kit_pf017.py":       # the builder's own tests (synthetic ids) consume no case
            continue
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        defs: dict[str, ast.AST] = {}
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defs[node.name] = node
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                for t in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                    for n in ast.walk(t):
                        if isinstance(n, ast.Name):
                            defs[n.id] = node

        def names_in(node):
            return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | \
                   {a.arg for n in ast.walk(node) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                    for a in n.args.args}

        tests = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                tests.append((node.name, node))
            elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and sub.name.startswith("test"):
                        tests.append((f"{node.name}::{sub.name}", sub))
        for pf, pat in pats.items():
            marked = {n for n, d in defs.items() if pat.search(ast.get_source_segment(text, d) or "")}
            changed = True
            while changed:
                changed = False
                for n, d in defs.items():
                    if n not in marked and names_in(d) & marked:
                        marked.add(n)
                        changed = True
            for name, node in tests:
                seg = ast.get_source_segment(text, node) or ""
                if pat.search(seg) or names_in(node) & marked:
                    result[pf].add(f"tests/{path.name}::{name}")
    for c in spec["cases"]:                             # explicit links (module docstring-only references)
        for node in c.get("extra_tests", []):
            fname, func = node.split("::", 1)
            if f"def {func.split('::')[-1]}(" not in (tests_dir.parent / fname).read_text(encoding="utf-8"):
                raise SystemExit("extra test node not found: " + node)
            result[c["pf"]].add(node)
    return {k: sorted(v) for k, v in result.items()}


# ---------------------------------------------------------------------------------------------- texts
def load_evidence(data: Path) -> tuple[dict[str, bytes], dict[str, dict], dict[str, dict]]:
    ev_root = data / "evidence"
    files = {p.relative_to(ev_root).as_posix(): p.read_bytes() for p in iter_files(ev_root)} if ev_root.is_dir() else {}
    cases, steps = {}, {}
    if "runner_execution/summary_cases.csv" in files:
        for r in csv.DictReader(io.StringIO(files["runner_execution/summary_cases.csv"].decode("utf-8"))):
            cases[r["case"]] = r
    if "runner_execution/summary_steps.csv" in files:
        for r in csv.DictReader(io.StringIO(files["runner_execution/summary_steps.csv"].decode("utf-8"))):
            steps[r["step"]] = r
    return files, cases, steps


def reference_status(case: dict, ev_cases: dict, ev_steps: dict) -> str:
    if not case["steps"]:
        return "NOT_RERUN: " + case.get("not_run_reason", "no oracle step")
    r = ev_cases.get(case["pf"])
    if r is None:
        return "NOT_RERUN: no runner evidence recorded"
    st = [ev_steps[s] for s in case["steps"] if s in ev_steps]
    comp = sum(int(s["compared"]) for s in st)
    ok = sum(int(s["passed"]) for s in st)
    byt = sum(int(s["byte_identical"]) for s in st)
    review = "REPRODUCED_WITH_WARNINGS (dispositioned)" if case.get("warning_disposition") else \
        "REPRODUCED_WITH_WARNINGS (review logs)"
    label = {"PASS": "REPRODUCED", "REVIEW": review,
             "FAIL": "REPRODUCTION_FAILED", "BLOCKED": "BLOCKED"}.get(r["status"], r["status"])
    return f"{label}: {ok}/{comp} compared outputs reproduced ({byt} byte-identical)"


def bullet(items) -> str:
    return "\n".join(f"- {x}" for x in items) if items else "- (none)"


def case_readme(c: dict, ref: str, nodes: list[str]) -> bytes:
    sub = f" (sub-case a of {c['subcase_of']})" if c.get("subcase_of") else ""
    rows = [("Permanent id", c["pf"] + sub), ("Provisional id (v1.5.0 development)", c["provisional"]),
            ("Requirements (handoff 07)", ", ".join(c["requirements"]) or "-"),
            ("Methods (handoff 06)", ", ".join(c["methods_06"]) or "-"),
            ("MI routes (handoff 08)", ", ".join(c["routes_08"]) or "-"),
            ("Inputs", c["inputs"]), ("Generator", c["generator"]), ("Expected", "; ".join(c["expected"])),
            ("Tolerance (as declared by the case)", c["tolerance"]), ("Adverse controls", c["adverse"] or "-"),
            ("Runner steps", ", ".join(c["steps"]) or "none (" + c.get("not_run_reason", "") + ")"),
            ("Reference status (v0.17.0)", ref), ("Application status", APP_STATUS),
            ("Consuming application tests", f"{len(nodes)} test node(s); listed in ../ROUTE_ORACLE_MAPPING_{TAG}.csv")]
    lines = [f"# {c['pf']} - {c['title']}", "",
             f"Added in Permanent Fixtures v{VERSION}. Every other file in this folder is a byte copy of the provisional "
             f"case `{c['provisional']}` at its pinned state (hashes in ../SHA256SUMS.txt); this README is the only "
             "file added. Original READMEs inside the folder keep the provisional id and their own wording.", "",
             "| Field | Value |", "|---|---|"]
    lines += [f"| {k} | {v.replace('|', '/')} |" for k, v in rows]
    lines += ["", "## Oracles", bullet(c["oracles"])]
    if c.get("warning_disposition"):
        lines += ["", "## Captured warnings (re-execution)", c["warning_disposition"] + "."]
    if c["notes"]:
        lines += ["", "## Notes", c["notes"]]
    lines += ["", "A reproduced reference means its own archived oracle scripts regenerated the archived expected files; "
              "it is not an application acceptance."]
    return ("\n".join(lines) + "\n").encode("utf-8")


def family_readme(spec: dict, refs: dict[str, str]) -> bytes:
    lines = [f"# PF086-104 - StatExplore v1.5.0 reference cases (Permanent Fixtures v{VERSION})", "",
             "Missing data / multiple imputation (PF086-098, PF101-102), Teaching Studio references (PF099), educational "
             "R routes (PF100) and two v1.4.0 regression goldens (PF103-104). Synthetic data only. All cases start "
             "PROPOSED / NOT_RUN for the application; acceptance of a reference does not mean the application passes.", "",
             "| PF | Provisional | Case | Reference status |", "|---|---|---|---|"]
    for c in spec["cases"]:
        lines.append(f"| {c['pf']} | {c['provisional']} | {c['title'].replace('|', '/')} | {refs[c['pf']]} |")
    lines += ["", "## Layout",
              "- `PFxxx_<provisional>/`: byte copies of the provisional case folder + `README_PFxxx.md`.",
              "- `PF095-a_V15-PF10a/`: sub-case a of PF095 (lower-case sub-case letter; never a correction suffix).",
              "- `PF101_V15-PF16/`: README only; the storage adverse list is `shared/mi_pf16_storage_cases.json`.",
              "- `shared/`: files used by several cases (MI generator and R reference scripts, shared expected JSON).",
              "- `supplement/`: repository helper needed to regenerate PF100 data (`tests/v150_rcode_data.py`).",
              f"- `ID_MAP_{TAG}.csv`, `ROUTE_ORACLE_MAPPING_{TAG}.csv`: id map and case -> requirement / route -> oracle -> "
              "expected file -> tolerance -> application test nodes.",
              "- `runner/`: `run_fixtures_v0170.py` (successor of the unchanged PF055_085 prototype; JOBS = prototype JOBS + "
              "this family), its tests and `cases_v0170.json` (oracle steps and comparison rules).",
              "- `evidence/runner_execution/`: the recorded re-execution of every oracle step (logs, comparisons, environment).",
              "", "## Provisional-path layout",
              "The archived scripts address each other by their provisional folder names (`V15-PF07`, `mi_tools`, ...). "
              "The runner reconstructs that layout in a separate work folder before running anything; the archive is "
              "never written to.", "", "## Re-run",
              "```", "python runner/run_fixtures_v0170.py <library zip> --family                      # inspect only",
              "python runner/run_fixtures_v0170.py <library zip> --family --execute --rscript <Rscript.exe> \\",
              "    --applib <R library with mice 3.20.0> --reflib-r <norm, naniar, mitml> --reflib-py <mpmath> --out <new folder>",
              "```", "Python oracles need numpy, pandas, scipy (and mpmath for PF091). No installation is performed.", "",
              "## Origin",
              "Built by `tools/make_permanent_fixtures.py` of the StatExplore repository from the v0.16.0 library and the "
              "pinned `tests/fixtures/v150` inputs; the build is deterministic (same inputs -> same ZIP SHA-256)."]
    return ("\n".join(lines) + "\n").encode("utf-8")


SHARED_README = """# Shared material of PF086-104

- `mi_tools/`: generator `generate_mi_fixtures.py` (PF086, PF087, PF089, PF090, PF098 inputs) and the native R reference
  scripts `ref_pf01.R` (PF086), `ref_pf02.R` (PF087), `ref_mice_cases.R` (PF088, PF089, PF090, PF098), `ref_mnar.R`
  (PF095-a); `pf17_run.py` (PF102 experiment driver, needs the application engine); `ref_run.log` (original run log).
- `mi_mice_reference.json`: native mice 3.20.0 replay reference for PF088 (pf03), PF089 (pf04, pf04_reversed), PF090
  (pf05) and PF098 (pf13).
- `mi_pf16_storage_cases.json`: PF101 storage adverse controls (case -> capability id).
- `mi_predeclared_defaults.json`: technical defaults predeclared before implementation (cell-state codes, adaptive m
  rule, MCAR refusal ids) used by PF086, PF087 and PF098 consuming tests.

Byte copies of the provisional files; provisional ids inside them are kept unchanged.
"""

SUPPLEMENT_README = """# Supplement

`tests/v150_rcode_data.py`: byte copy of the repository helper that generates the PF100 synthetic datasets (seeds 1501,
1502, 1503; numpy + pandas). `tests/v150_migui_data.py`: byte copy of the helper that generates the data of the PF100
MI cases (`mi_cases.json`, `mi_frame`, seed 1555). PF100 has no archived numeric expected values: its comparisons pair
the application result with the exported educational R script in a fresh R process at test time.
"""


def verify_script() -> bytes:
    return f'''from pathlib import Path
import hashlib
root=Path(__file__).resolve().parent
name='{MANIFEST}'
rows=[s.split('  ',1) for s in (root/name).read_text(encoding='utf-8').splitlines() if s.strip()]
for digest,n in rows:
    if hashlib.sha256((root/n).read_bytes()).hexdigest()!=digest: raise SystemExit('FAIL '+n)
present={{p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}}
extra=sorted(present-{{n for _,n in rows}}-{{name}})
if extra: raise SystemExit('FAIL unlisted file(s): '+', '.join(extra[:10]))
print(f'PASS {{len(rows)}}/{{len(rows)}} (complete)')
'''.encode("utf-8")


def changelog(spec: dict, n_parent: int, n_new: int) -> bytes:
    ids = "; ".join(f"{c['provisional']} -> {c['pf']}" for c in spec["cases"])
    text = f"""# Permanent Fixtures changelog

Append-only. Releases up to v0.16.0 are described by their unchanged README_v0xx / ACCEPTANCE_v0xx files and
manifests; later releases add a section below (or a successor file) and never edit an earlier entry.

## v{VERSION} - {spec['release_date']}

- Parent: v0.16.0 (ZIP SHA-256 {spec['parent_zip_sha256']}). All {n_parent} parent files carried byte-identically,
  including every older manifest, README, acceptance addendum and the PF055_085 runner prototype.
- Added family `PF086_104/` ({n_new} files): the StatExplore v1.5.0 reference cases, pinned by the development
  workstreams before their implementations. Id assignment: {ids}. Sub-case V15-PF10a is PF095-a (sub-case letter,
  not a correction suffix). V15-PF16 had no folder; PF101 points to the shared storage adverse list.
- Collision check: no PF086-PF104 id occurs in any v0.16.0 file (including nested ZIPs); highest previous id PF085.
  No new dataset id (SX023 and higher remain unused; SX018-SX020 are reserved in planning documents).
- Added `ACCEPTANCE_{TAG}.md`, `{MANIFEST}` (complete cumulative manifest) and `{VERIFY}` (also rejects unlisted files).
- Added runner successor `PF086_104/runner/run_fixtures_v0170.py`; the prototype `PF055_085/runner/run_fixtures.py`
  is unchanged and is loaded from the verified archive for the historical groups.
- Recorded the re-execution of every archived oracle step of the family (`PF086_104/evidence/runner_execution/`).
- Unchanged: every accepted v0.16.0 value, tolerance, case id and acceptance status.
"""
    return text.encode("utf-8")


def acceptance(spec: dict, refs: dict[str, str], n_parent: int, ev_cases: dict, ev_files: dict) -> bytes:
    n_steps = sum(1 for c in spec["cases"] if c["steps"])
    counts = {}
    for c in spec["cases"]:
        if c["steps"]:
            s = ev_cases.get(c["pf"], {}).get("status", "NOT_RERUN")
            counts[s] = counts.get(s, 0) + 1
    count_txt = ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "none"
    run_info = ev_files.get("runner_execution/RUN_INFO.txt", b"").decode("utf-8").strip()
    lines = [f"# Permanent Fixtures v{VERSION} -- acceptance addendum", "",
             f"Cumulative successor to v0.16.0. All {n_parent} parent files are preserved unchanged and verified against "
             "SHA256SUMS_v0160.txt and the accepted parent ZIP SHA-256. Every accepted v0.16.0 status, expected value and "
             "tolerance is unchanged; older addenda remain authoritative for their cases.", "",
             f"New family PF086_104 ({len(spec['cases'])} entries: PF086-PF104 plus sub-case PF095-a). Reference status "
             "records what was independently verified for v0.17.0: each case's archived oracle scripts (native R and "
             "independent Python formulas where present) were re-executed in separate work folders by "
             "runner/run_fixtures_v0170.py and every regenerated file compared with the archived expected file "
             f"(byte-identical, or at the tolerance declared by the case). Cases with oracle steps: {n_steps}; "
             f"results: {count_txt}. Cases without an oracle to re-execute (refusal / storage contracts, the paired-route "
             "PF100 contract, the PF102 design and the v1.4.0 goldens) are NOT_RERUN with their reason.", "",
             "Application status of every new case: PROPOSED / NOT_RUN until the comparison is bound to an exact "
             "candidate. Reproducing a reference does not mean the application passes, and the provisional "
             "workstream statements inside the case folders are not acceptance.", "",
             "| Case | Provisional | Reference status | Application status |", "|---|---|---|---|"]
    for c in spec["cases"]:
        lines.append(f"| {c['pf']} | {c['provisional']} | {refs[c['pf']]} | PROPOSED / NOT_RUN |")
    disp = [f"{c['pf']}: {c['warning_disposition']}." for c in spec["cases"] if c.get("warning_disposition")]
    if disp:
        lines += ["", "Warning dispositions (outputs byte-identical; warnings reviewed, not suppressed):", ""] + \
                 [f"- {d}" for d in disp]
    lines += ["", f"Route / oracle mapping: PF086_104/ROUTE_ORACLE_MAPPING_{TAG}.csv. Runner evidence: "
              "PF086_104/evidence/runner_execution/ (summary_cases.csv, summary_steps.csv, comparisons.csv, per-step logs).",
              "", "Open items: PF102 is a design (design.json authoritative: R = 500, m = 10, 3 DGPs; README reconciled to "
              "it) whose long run is pending; PF099 datasets are produced by application code (not "
              "regenerated here); PF103 / PF104 regenerate only with the v1.4.0 tree.", ""]
    if run_info:
        lines += ["Runner execution record:", "", "```", run_info, "```", ""]
    lines += [f"Verify the extracted cumulative library with `python {VERIFY}`. Older manifests, reports and scripts "
              "are retained unchanged."]
    return ("\n".join(lines) + "\n").encode("utf-8")


# ---------------------------------------------------------------------------------------------- build
def build_files(parent: dict[str, bytes], src: dict[str, bytes], spec: dict, data: Path) -> dict[str, bytes]:
    fam = spec["family"]
    new = place_sources(src, spec)
    for apath, ppath in spec["parent_reuse"]:
        if new.get(apath) != parent.get(ppath):
            raise SystemExit(f"declared reuse {apath} is not a byte copy of v0.16.0 {ppath}")
    nodes_file = data / "test_nodes.json"
    nodes = json.loads(nodes_file.read_text(encoding="utf-8")) if nodes_file.is_file() else {}
    ev_files, ev_cases, ev_steps = load_evidence(data)
    refs = {c["pf"]: reference_status(c, ev_cases, ev_steps) for c in spec["cases"]}
    for c in spec["cases"]:
        new[f"{c['folder']}/README_{c['pf']}.md"] = case_readme(c, refs[c["pf"]], nodes.get(c["pf"], []))
    new[f"{fam}/README.md"] = family_readme(spec, refs)
    new[f"{fam}/shared/README.md"] = SHARED_README.encode("utf-8")
    new[f"{fam}/supplement/README.md"] = SUPPLEMENT_README.encode("utf-8")
    new[f"{fam}/ID_MAP_{TAG}.csv"] = csv_bytes(
        [["permanent_id", "subcase_of", "provisional_id", "archive_folder", "title"]] +
        [[c["pf"], c.get("subcase_of", ""), c["provisional"], c["folder"], c["title"]] for c in spec["cases"]])
    rows = [["case", "provisional_id", "requirement_ids_07", "method_ids_06", "route_ids_08", "oracles", "expected_files",
             "tolerance_class", "runner_steps", "reference_status_v0170", "application_status", "app_test_node_ids"]]
    for c in spec["cases"]:
        rows.append([c["pf"], c["provisional"], ";".join(c["requirements"]), ";".join(c["methods_06"]),
                     ";".join(c["routes_08"]), " | ".join(c["oracles"]), " | ".join(c["expected"]), c["tolerance"],
                     ";".join(c["steps"]), refs[c["pf"]], "PROPOSED / NOT_RUN", ";".join(nodes.get(c["pf"], []))])
    new[f"{fam}/ROUTE_ORACLE_MAPPING_{TAG}.csv"] = csv_bytes(rows)
    runner_dir = data / "runner"
    for name in ("run_fixtures_v0170.py", "test_runner_v0170.py", "README.md"):
        new[f"{fam}/runner/{name}"] = (runner_dir / name).read_bytes()
    new[f"{fam}/runner/cases_v0170.json"] = (data / "cases.json").read_bytes()
    for rel, b in ev_files.items():
        new[f"{fam}/evidence/{rel}"] = b
    fam_files = {k[len(fam) + 1:]: v for k, v in new.items() if k.startswith(fam + "/")}
    new[f"{fam}/SHA256SUMS.txt"] = manifest_text(fam_files)
    new[f"CHANGELOG_{TAG}.md"] = changelog(spec, len(parent), len(fam_files) + 1)
    new[f"ACCEPTANCE_{TAG}.md"] = acceptance(spec, refs, len(parent), ev_cases, ev_files)
    new[VERIFY] = verify_script()
    clash = sorted(set(new) & set(parent))
    if clash:
        raise SystemExit("new files would overwrite parent files: " + ", ".join(clash[:5]))
    for k in new:
        pp = PurePosixPath(k)
        if pp.is_absolute() or ".." in pp.parts or "\\" in k or ":" in k:
            raise SystemExit("unsafe archive path: " + k)
    files = dict(parent)
    files.update(new)
    files[MANIFEST] = manifest_text(files)
    return files


def write_zip(files: dict[str, bytes], path: Path) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for rel in sorted(files):
            zi = zipfile.ZipInfo(f"{ROOT_NAME}/{rel}", date_time=ZIP_TIME)
            zi.create_system = 3
            zi.external_attr = 0o100644 << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, files[rel], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    raw = buf.getvalue()
    path.write_bytes(raw)
    return sha(raw)


def build(parent_src: Path, fixtures: Path, out: Path, data: Path = DATA_DIR, repo: Path | None = None,
          force: bool = False, check_pin: bool = True) -> dict:
    spec = json.loads((data / "cases.json").read_text(encoding="utf-8"))
    repo = repo or fixtures.resolve().parents[2]
    parent = load_parent(parent_src, spec.get("parent_zip_sha256"))
    src = load_sources(fixtures, repo, spec)
    if check_pin:
        check_pins(src, data / "source_inputs.sha256")
    files = build_files(parent, src, spec, data)
    out.mkdir(parents=True, exist_ok=True)
    tree = out / ROOT_NAME
    if tree.exists():
        if not force:
            raise SystemExit(f"{tree} exists (use --force to replace it)")
        shutil.rmtree(tree)
    for rel, b in files.items():
        p = tree / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    zpath = out / f"{ROOT_NAME}.zip"
    digest = write_zip(files, zpath)
    (out / f"{ROOT_NAME}.zip.sha256").write_bytes(f"{digest}  {zpath.name}\n".encode("utf-8"))
    with zipfile.ZipFile(zpath) as z:                       # self-check: the ZIP holds exactly the tree
        got = {n[len(ROOT_NAME) + 1:]: z.read(n) for n in z.namelist()}
    if got != files:
        raise SystemExit("ZIP content does not match the built tree")
    n_parent = len(parent)
    return dict(zip=str(zpath), sha256=digest, files=len(files), parent=n_parent, new=len(files) - n_parent)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("parent", type=Path, nargs="?", help="v0.16.0 library folder or ZIP")
    ap.add_argument("fixtures", type=Path, nargs="?", help="tests/fixtures/v150")
    ap.add_argument("out", type=Path, nargs="?", help="output folder")
    ap.add_argument("--data", type=Path, default=DATA_DIR)
    ap.add_argument("--repo", type=Path, default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--pin-sources", action="store_true")
    ap.add_argument("--scan-tests", type=Path)
    a = ap.parse_args(argv)
    spec = json.loads((a.data / "cases.json").read_text(encoding="utf-8"))
    if a.scan_tests:
        nodes = scan_tests(a.scan_tests, spec)
        (a.data / "test_nodes.json").write_bytes((json.dumps(nodes, indent=1) + "\n").encode("utf-8"))
        print({k: len(v) for k, v in nodes.items()})
        return 0
    if not (a.parent and a.fixtures):
        ap.error("parent and fixtures are required")
    if a.pin_sources:
        src = load_sources(a.fixtures, a.repo or a.fixtures.resolve().parents[2], spec)
        (a.data / "source_inputs.sha256").write_bytes("".join(f"{sha(src[k])}  {k}\n" for k in sorted(src)).encode())
        print(f"pinned {len(src)} source inputs")
        return 0
    if not a.out:
        ap.error("out is required")
    r = build(a.parent, a.fixtures, a.out, a.data, a.repo, a.force)
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
