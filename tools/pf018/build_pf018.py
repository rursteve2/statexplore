"""Assemble StatExplore Permanent Fixtures v0.18.0 (private) and its sanitized public-1 derivative (reproducible).

Append-only (handoff 10, PF_ALLOCATION.md): the accepted PRIVATE v0.17.0 parent (pinned SHA-256 6ab3de15...) is carried
member by member, byte-identical, under the new root `StatExplore_Permanent_Fixtures_v0.18.0/`; the v1.6.0 campaigns
PF105-PF130 are appended under `PF105_130/PF1xx/<source folder>/` exactly as committed in `tests/fixtures/v160/`
(nothing regenerated, nothing renamed inside a campaign). Added at assembly, and only these:
- `PF105_130/CAMPAIGN_INVENTORY_v0180.csv`: per campaign, which of the components handoff 10 asks for are present
  (README, contract, generator, data, expected, reference scripts, verifier, native results, raw warnings / failures,
  acceptance addendum, manifest) - gaps are listed as GAP, absent campaigns as ABSENT; nothing is fabricated;
- `SHA256SUMS.txt` inside a campaign folder that has no manifest of its own (file digests only, labelled generated);
- `PF105_130/README.md`, `README_v0180.md`, `CHANGELOG_v0180.md`, `ACCEPTANCE_v0180.md` (status statements derived from
  the inventory; reference re-execution and application / release PASS are NOT claimed here);
- `verify_manifest_v0180.py` and the complete cumulative manifest `SHA256SUMS_v0180.txt`.
Deterministic ZIP: members sorted by name, fixed timestamp (--epoch), create_system 3, attributes 0100644, deflate
level 9, no comments / extra fields. The public-1 derivative is made by `tools/make_public_fixtures.make_public`
(e-mail identifiers -> equal-length placeholders, member-preserving) and verified by `make_public_fixtures.verify`;
the identifier gate (`tools/v160_closeout/identifier_gate.py`) must PASS on it. The identity file is read only; its
content and path are never written.

Usage:
  python -I tools/pf018/build_pf018.py --parent <v0.17.0 private zip> --out <empty dir> [--identity-file <private json>]
         [--epoch 2026-12-15] [--repo <checkout>]
Outputs: StatExplore_Permanent_Fixtures_v0.18.0.zip, StatExplore_Permanent_Fixtures_v0.18.0.public-1.zip (with an
identity file), SHA256SUMS_v0180.txt, BUILD_PF018.json, PF_v0.18.0_public-1_LEDGER.csv, IDENTIFIER_GATE_REPORT.json.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

TOOL_VERSION = "1.0.0"
REPO = Path(__file__).resolve().parents[2]
PARENT_NAME = "StatExplore_Permanent_Fixtures_v0.17.0.zip"
PARENT_SHA256 = "6ab3de15ab1f1b08c9006e417d935937520074a0a7ac69efac8a622ba0fdc23a"     # tools/pf017/expected_zip.sha256
PARENT_ROOT = "StatExplore_Permanent_Fixtures_v0.17.0"
ROOT = "StatExplore_Permanent_Fixtures_v0.18.0"
PRIVATE_NAME = f"{ROOT}.zip"
PUBLIC_NAME = f"{ROOT}.public-1.zip"
MANIFEST = "SHA256SUMS_v0180.txt"
OUTER_SUMS = "SHA256SUMS_v0180.txt"
DEFAULT_EPOCH = "2026-12-15"
SOURCE = "tests/fixtures/v160"
FAMILY = "PF105_130"
PF_RANGE = range(105, 131)
EXTRA_PF = {"X01_EXPORT": 129, "OWN160_14_sanitized": 129}        # report golden + OWN-160-14 sanitized replacements
CAMPAIGN_TITLES = {   # handoff 10 table
    105: "Scale scoring and lineage", 106: "Longitudinal reshape", 107: "Alpha, KR, split/item, intervals",
    108: "Omega and ordinal reliability", 109: "Rater agreement", 110: "ICC, BA, CCC, SEM/MDC",
    111: "Matrices, PCA, extraction/KMO", 112: "Rotation, retention, scores/stability",
    113: "Crossed and multi-slope LMM", 114: "GLMM expansion and diagnostics", 115: "Within-between and growth",
    116: "Covariance and comparisons", 117: "Mediation/moderation", 118: "Prediction, VPC and influence",
    119: "Model-refit power", 120: "Reliability/EFA/GLMM planning", 121: "Questionnaire/multilevel MI plans",
    122: "Design-aware MI calibration", 123: "Psychometric/advanced pooling", 124: "Custom MI contrasts and sensitivity",
    125: "Group/time AMD", 126: "MI/AMD leakage adverse", 127: "Teaching", 128: "R education",
    129: "Inherited correction/report/privacy/storage", 130: "Integrated candidate qualification"}
COMPONENTS = ("readme", "contract", "generator", "data", "expected", "reference_scripts", "verifier", "native_results",
              "raw_warnings_failures", "acceptance_addendum", "manifest")


class Refusal(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def epoch_tuple(s: str) -> tuple:
    d = dt.datetime.fromisoformat(s)
    if d.year < 1980:
        raise Refusal("--epoch: ZIP timestamps start in 1980")
    return (d.year, d.month, d.day, d.hour, d.minute, d.second - d.second % 2)


def det_zip(members: list[tuple[str, bytes]], epoch: tuple) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in sorted(members):
            zi = zipfile.ZipInfo(name, date_time=epoch)
            zi.create_system, zi.external_attr, zi.compress_type = 3, 0o100644 << 16, zipfile.ZIP_DEFLATED
            z.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buf.getvalue()


# ------------------------------------------------------------------------------------------------- parent
def read_parent(parent: Path) -> dict[str, bytes]:
    data = parent.read_bytes()
    if sha(data) != PARENT_SHA256:
        raise Refusal(f"parent SHA-256 {sha(data)} is not the accepted private v0.17.0 ({PARENT_SHA256})")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        mem = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
    if {n.split("/", 1)[0] for n in mem} != {PARENT_ROOT}:
        raise Refusal("parent: unexpected root folder")
    rel = {n[len(PARENT_ROOT) + 1:]: b for n, b in mem.items()}
    rows = [ln.split("  ", 1) for ln in rel["SHA256SUMS_v0170.txt"].decode("utf-8").splitlines() if ln.strip()]
    for digest, n in rows:                      # the parent's own complete manifest (verify_manifest_v0170 rule)
        if n not in rel or sha(rel[n]) != digest:
            raise Refusal(f"parent manifest SHA256SUMS_v0170.txt does not verify ({n})")
    extra = set(rel) - {n for _, n in rows} - {"SHA256SUMS_v0170.txt"}
    if extra:
        raise Refusal(f"parent has unlisted members: {sorted(extra)[:5]}")
    used = sorted({m for b in rel.values() for m in _pf_ids(b)} | {m for n in rel for m in _pf_ids(n.encode())})
    clash = [i for i in used if int(i[2:5]) in PF_RANGE]
    if clash:
        raise Refusal(f"parent already uses PF105-PF130 ids: {clash}")
    return rel


def _pf_ids(b: bytes) -> set[str]:
    import re

    return {m.decode() for m in re.findall(rb"(?<![A-Za-z0-9])PF1(?:0[5-9]|[12][0-9]|30)(?![0-9])", b)}


# ------------------------------------------------------------------------------------------------- campaigns
def source_files(repo: Path) -> dict[str, dict[str, bytes]]:
    base = repo / SOURCE
    out: dict[str, dict[str, bytes]] = {}
    for d in sorted(p for p in base.iterdir() if p.is_dir()):
        files = {}
        for f in sorted(d.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                files[f.relative_to(d).as_posix()] = f.read_bytes()
        out[d.name] = files
    return out


def pf_of(folder: str) -> int:
    if folder in EXTRA_PF:
        return EXTRA_PF[folder]
    if folder.startswith("PF") and folder[2:5].isdigit():
        n = int(folder[2:5])
        if n in PF_RANGE:
            return n
    raise Refusal(f"{SOURCE}/{folder}: not a PF105-PF130 campaign folder")


def classify(rel: str) -> set[str]:
    n = rel.rsplit("/", 1)[-1].lower()
    top = rel.split("/", 1)[0].lower() if "/" in rel else ""
    c: set[str] = set()
    if n.startswith("readme"):
        c.add("readme")
    if n in ("contract.json", "predeclared.md", "designs.json", "calibration_plan.json", "calibration.md"):
        c.add("contract")
    if n.startswith(("generate", "gen_", "make_")):
        c.add("generator")
    if n.startswith(("expected", "generating_truth", "examples_expected", "report_profile_golden")) and \
            not n.endswith((".py", ".r")) or n == "registry.json":
        c.add("expected")
    if n.endswith((".r", ".py")) and ("reference" in n or "oracle" in n or n.startswith(("expected", "calibrat",
                                                                                       "mc_calibration")) or
                                      top == "scripts"):
        c.add("reference_scripts")
    if n.startswith("verify"):
        c.add("verifier")
    if ("native" in n or n.startswith("reference_r") or n.endswith("_reference.json") or
            n.startswith(("calibration_results", "calibration_chibar.json", "summary.json", "results"))):
        c.add("native_results")
    if any(k in n for k in ("warning", "failure", "diagnostics")):
        c.add("raw_warnings_failures")
    if n.startswith(("acceptance", "results.md")) or (n.endswith(".md") and "addendum" in n):
        c.add("acceptance_addendum")
    if n in ("manifest.sha256", "sha256sums.txt") or n.endswith(".sha256"):
        c.add("manifest")
    if (n.endswith((".csv", ".sxp", ".txt")) and not c) or top == "data" or top == "mc":
        c.add("data")
    return c


def inventory(src: dict[str, dict[str, bytes]]) -> list[dict]:
    rows = []
    by_pf: dict[int, list[str]] = {}
    for folder in src:
        by_pf.setdefault(pf_of(folder), []).append(folder)
    for pf in PF_RANGE:
        folders = by_pf.get(pf, [])
        if not folders:
            rows.append({"pf": f"PF{pf}", "title": CAMPAIGN_TITLES[pf], "folder": "", "status": "ABSENT",
                         "files": 0, "bytes": 0, **{c: "GAP" for c in COMPONENTS},
                         "note": "no fixture folder for this campaign exists in the tree (not fabricated)"})
            continue
        for folder in folders:
            files = src[folder]
            comp = {c: sorted(f for f in files if c in classify(f)) for c in COMPONENTS}
            gen_manifest = not comp["manifest"]
            row = {"pf": f"PF{pf}", "title": CAMPAIGN_TITLES[pf], "folder": folder,
                   "files": len(files), "bytes": sum(len(b) for b in files.values())}
            for c in COMPONENTS:
                if comp[c]:
                    shown = comp[c] if len(comp[c]) <= 4 else comp[c][:3] + [f"... ({len(comp[c])} files)"]
                    row[c] = "present: " + "; ".join(shown)
                elif c == "manifest" and gen_manifest:
                    row[c] = "generated at assembly: SHA256SUMS.txt (file digests only)"
                else:
                    row[c] = "GAP"
            gaps = [c for c in COMPONENTS if row[c] == "GAP"]
            row["status"] = "PRESENT_COMPLETE" if not gaps else "PRESENT_WITH_GAPS"
            row["note"] = ("gaps: " + ", ".join(gaps)) if gaps else ""
            rows.append(row)
    return rows


def inventory_csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    cols = ["pf", "title", "folder", "status", "files", "bytes", *COMPONENTS, "note"]
    w = csv.DictWriter(buf, cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


# ------------------------------------------------------------------------------------------------- texts
VERIFY_PY = """from pathlib import Path
import hashlib
root=Path(__file__).resolve().parent
name='SHA256SUMS_v0180.txt'
rows=[s.split('  ',1) for s in (root/name).read_text(encoding='utf-8').splitlines() if s.strip()]
for digest,n in rows:
    if hashlib.sha256((root/n).read_bytes()).hexdigest()!=digest: raise SystemExit('FAIL '+n)
present={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
extra=sorted(present-{n for _,n in rows}-{name})
if extra: raise SystemExit('FAIL unlisted file(s): '+', '.join(extra[:10]))
print(f'PASS {len(rows)}/{len(rows)} (complete)')
"""


def texts(rows: list[dict], parent_n: int, added_n: int, epoch: str) -> dict[str, bytes]:
    present = [r for r in rows if r["status"] != "ABSENT"]
    absent = [r["pf"] for r in rows if r["status"] == "ABSENT"]
    gaps: dict[str, int] = {}
    for r in present:
        for c in COMPONENTS:
            if r[c] == "GAP":
                gaps[c] = gaps.get(c, 0) + 1
    fam_readme = "\n".join([
        "# PF105-PF130: StatExplore v1.6.0 reference campaigns", "",
        "Appended in Permanent Fixtures v0.18.0. Each campaign folder `PF1xx/<folder>/` is byte-identical to the folder",
        f"`{SOURCE}/<folder>` of the StatExplore v1.6.0 development tree (synthetic data, seeded generators, independent",
        "oracles / reference scripts and expected values pinned by the development workstreams before their",
        "implementations). Campaign ids follow docs/v1.6.0/binding/PF_ALLOCATION.md; X01_EXPORT (report-profile golden)",
        "and OWN160_14_sanitized (sanitized replacement fixtures, OWN-160-14) belong to PF129.", "",
        "`CAMPAIGN_INVENTORY_v0180.csv` lists, per campaign, the components handoff 10 asks for. A component that is not",
        "in the tree is a GAP and a campaign without a folder is ABSENT; neither is filled in here. Components are",
        "recognised by the file-name rule of `build_pf018.classify()`; a component kept under another name is listed as",
        "a GAP (conservative). The inherited `verify_manifest_v0170.py` reports the v0.18.0 additions as unlisted (it",
        "verifies the v0.17.0 tree); use `verify_manifest_v0180.py`. Application comparison evidence is kept outside",
        "this library.", ""])
    readme = "\n".join([
        "# StatExplore Permanent Fixtures v0.18.0", "",
        f"Assembled {epoch} by `tools/pf018/build_pf018.py` {TOOL_VERSION} of the StatExplore repository.", "",
        f"- Parent: the accepted PRIVATE v0.17.0 archive ({PARENT_NAME}, SHA-256 {PARENT_SHA256}); all {parent_n}",
        "  parent members are carried byte-identically (every older README, acceptance addendum and manifest included).",
        f"- Added: {FAMILY}/ ({added_n} members incl. generated inventory / manifests) and the v0.18.0 root files.",
        "- Verify: `python verify_manifest_v0180.py` (complete cumulative manifest `SHA256SUMS_v0180.txt`).", ""])
    changelog = "\n".join([
        "# Permanent Fixtures changelog (successor file of CHANGELOG_v0170.md, which is kept unchanged)", "",
        f"## v0.18.0 - {epoch}", "",
        f"- Parent: v0.17.0 private (ZIP SHA-256 {PARENT_SHA256}). All {parent_n} parent files carried",
        "  byte-identically under the new root.",
        f"- Collision check: no PF105-PF130 id occurs in any v0.17.0 member name or content (checked at assembly).",
        f"- Added family `{FAMILY}/`: {len(present)} campaign folders for {len({r['pf'] for r in present})} campaign ids;",
        f"  absent campaigns (no folder in the tree, not fabricated): {', '.join(absent) or 'none'}.",
        "- Added `CAMPAIGN_INVENTORY_v0180.csv`, `ACCEPTANCE_v0180.md`, `README_v0180.md`, this file,",
        "  `verify_manifest_v0180.py` and `SHA256SUMS_v0180.txt` (complete cumulative manifest).", ""])
    acc = ["# Acceptance addendum v0.18.0 (assembly record, not an application or release acceptance)", "",
           "Reference PASS, application PASS and release PASS are distinct (handoff 10). This addendum records only what",
           "the assembly checked:", "",
           f"1. Parent identity: SHA-256 {PARENT_SHA256} equals the accepted private v0.17.0; its complete manifest",
           "   `SHA256SUMS_v0170.txt` verifies and lists every member.",
           "2. Append-only: every parent member is byte-identical in v0.18.0; no PF105-PF130 id occurs in the parent.",
           f"3. Campaign folders: byte-identical copies of `{SOURCE}` (digests in `SHA256SUMS_v0180.txt`).",
           "4. Component inventory: `PF105_130/CAMPAIGN_INVENTORY_v0180.csv`.", "",
           "Not done at assembly (open, owned by the qualification runner stage `pf018` and the owner):",
           "- re-execution of the reference / oracle scripts of each campaign in a clean environment (reference rerun",
           "  status per campaign is therefore NOT RE-EXECUTED here);",
           "- per-campaign acceptance addenda with comparison counts (none exist yet: GAP in the inventory).", "",
           "## Campaign status", "", "| PF | folder | status | gaps |", "|---|---|---|---|"]
    acc += [f"| {r['pf']} | {r['folder'] or '-'} | {r['status']} | {r['note'] or '-'} |" for r in rows]
    acc += ["", "## Gap counts over present campaign folders", "", "| component | folders without it |", "|---|---|"]
    acc += [f"| {c} | {gaps.get(c, 0)} |" for c in COMPONENTS]
    return {f"{FAMILY}/README.md": (fam_readme + "\n").encode(), "README_v0180.md": readme.encode(),
            "CHANGELOG_v0180.md": changelog.encode(), "ACCEPTANCE_v0180.md": ("\n".join(acc) + "\n").encode(),
            "verify_manifest_v0180.py": VERIFY_PY.encode()}


# ------------------------------------------------------------------------------------------------- build
def build_private(parent: Path, repo: Path, epoch: str) -> tuple[bytes, list[dict], dict]:
    prel = read_parent(parent)
    src = source_files(repo)
    rows = inventory(src)
    rel: dict[str, bytes] = dict(prel)
    added = 0
    for folder, files in src.items():
        base = f"{FAMILY}/PF{pf_of(folder)}/{folder}"
        for f, b in files.items():
            rel[f"{base}/{f}"] = b
            added += 1
        if not any("manifest" in classify(f) for f in files):
            rel[f"{base}/SHA256SUMS.txt"] = "".join(f"{sha(b)}  {f}\n" for f, b in sorted(files.items())).encode()
            added += 1
    rel[f"{FAMILY}/CAMPAIGN_INVENTORY_v0180.csv"] = inventory_csv(rows)
    added += 1
    for k, v in texts(rows, len(prel), added + 1, epoch).items():
        if k in rel:
            raise Refusal(f"{k} already exists (append-only)")
        rel[k] = v
    if MANIFEST in rel:
        raise Refusal(f"{MANIFEST} already exists")
    rel[MANIFEST] = "".join(f"{sha(b)}  {n}\n" for n, b in sorted(rel.items())).encode()
    data = det_zip([(f"{ROOT}/{n}", b) for n, b in rel.items()], epoch_tuple(epoch))
    meta = {"parent_members": len(prel), "members": len(rel), "campaign_folders": len(src),
            "source_inputs_sha256": sha("".join(f"{sha(b)}  {d}/{f}\n" for d, fs in sorted(src.items())
                                                for f, b in sorted(fs.items())).encode())}
    return data, rows, meta


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def build_public(private: bytes, identity: Path, out: Path) -> tuple[bytes, dict]:
    pf = _load(REPO / "tools" / "make_public_fixtures.py", "make_public_fixtures")
    ids = {str(x).encode("utf-8") for x in json.loads(identity.read_text(encoding="utf-8")).get("emails") or []}
    pub, report, n_addr = pf.make_public(private, ids, MANIFEST)
    if report:
        check = pf.verify(private, pub, ids, MANIFEST)
    else:
        if pub != private:
            raise Refusal("no change declared but the bytes differ")
        check = {"note": "no identifier found: public == private"}
    with open(out / "PF_v0.18.0_public-1_LEDGER.csv", "w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["member", "change", "replacements", "private_sha256", "public_sha256"])
        w.writerows(sorted((p, kind, n, o, d) for p, o, d, n, kind in report))
    return pub, {"changed_members": len(report), "identifiers_found": n_addr,
                 "verify": {k: v for k, v in check.items() if isinstance(v, (int, str, bool))}}


def run_gate(identity: Path, asset: Path, out: Path) -> dict:
    gate = REPO / "tools" / "v160_closeout" / "identifier_gate.py"
    st = subprocess.run([sys.executable, "-I", str(gate), "--self-test"], capture_output=True, text=True)
    if st.returncode != 0 or "self-test passed" not in st.stdout:
        raise Refusal("identifier gate self-test failed")
    rep = out / "IDENTIFIER_GATE_REPORT.json"
    g = subprocess.run([sys.executable, "-I", str(gate), "--identity-file", str(identity), "--report", str(rep),
                        str(asset)], capture_output=True, text=True)
    report = json.loads(rep.read_text(encoding="utf-8")) if rep.is_file() else {}
    if g.returncode != 0 or report.get("verdict") != "PASS":
        raise Refusal(f"identifier gate on the public derivative: exit {g.returncode}, verdict {report.get('verdict')}")
    # v1.6.1 (FREEZE161-02): the extended gate - host name / user path / hostname attribute / identity e-mails, taken
    # from the runtime environment and the identity file (tools/v161_privacy/host_gate.py); any hit refuses the build
    hg = REPO / "tools" / "v161_privacy" / "host_gate.py"
    if hg.is_file():
        hrep = out / "HOST_GATE_REPORT.json"
        h = subprocess.run([sys.executable, "-I", str(hg), "--identity-file", str(identity), "--report", str(hrep),
                            str(asset)], capture_output=True, text=True)
        hr = json.loads(hrep.read_text(encoding="utf-8")) if hrep.is_file() else {}
        if h.returncode != 0 or hr.get("verdict") != "PASS":
            raise Refusal(f"extended host gate on the public derivative: exit {h.returncode}, verdict {hr.get('verdict')}")
    return {"verdict": report["verdict"], "assets": [a.get("asset") for a in report.get("per_asset", [])],
            "host_gate": "PASS" if hg.is_file() else "not available"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--parent", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--identity-file", type=Path)
    ap.add_argument("--epoch", default=DEFAULT_EPOCH)
    ap.add_argument("--repo", type=Path, default=REPO)
    a = ap.parse_args(argv)
    try:
        a.out.mkdir(parents=True, exist_ok=True)
        if any(a.out.iterdir()):
            raise Refusal(f"--out {a.out} is not empty")
        priv, rows, meta = build_private(a.parent, a.repo, a.epoch)
        (a.out / PRIVATE_NAME).write_bytes(priv)
        sums = {PRIVATE_NAME: sha(priv)}
        rec = {"tool": f"build_pf018 {TOOL_VERSION}", "epoch": a.epoch, "python": sys.version.split()[0],
               "zlib": zlib.ZLIB_RUNTIME_VERSION, "parent": {"name": PARENT_NAME, "sha256": PARENT_SHA256},
               "private": {"name": PRIVATE_NAME, "sha256": sums[PRIVATE_NAME], **meta},
               "campaigns": {r["pf"] + ("/" + r["folder"] if r["folder"] else ""): r["status"] for r in rows}}
        if a.identity_file is not None:
            pub, info = build_public(priv, a.identity_file, a.out)
            (a.out / PUBLIC_NAME).write_bytes(pub)
            sums[PUBLIC_NAME] = sha(pub)
            rec["public"] = {"name": PUBLIC_NAME, "sha256": sums[PUBLIC_NAME], **info,
                             "identifier_gate": run_gate(a.identity_file, a.out / PUBLIC_NAME, a.out)}
        else:
            rec["public"] = "not built: no --identity-file"
        (a.out / OUTER_SUMS).write_text("".join(f"{h}  {n}\n" for n, h in sorted(sums.items())), encoding="utf-8",
                                        newline="\n")
        (a.out / "BUILD_PF018.json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"PASS private {sums[PRIVATE_NAME]}" + (f"; public-1 {sums[PUBLIC_NAME]}" if PUBLIC_NAME in sums else ""))
        return 0
    except Refusal as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
