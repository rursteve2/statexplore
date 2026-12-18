"""Assemble StatExplore Permanent Fixtures v0.19.0 (private) and its sanitized public-1 derivative (reproducible).

Append-only over v0.18.0 (OWN-161-01 "practical fill"): the accepted PRIVATE v0.18.0 (pinned SHA-256 606117b2...) is
carried member by member, byte-identical, under the new root `StatExplore_Permanent_Fixtures_v0.19.0/`; nothing of it
is regenerated, renamed or edited. Added (only new member names; a name clash is REFUSED):
- `PF105_130/PF121/PF121_mi_plans/`, `PF105_130/PF128/PF128_r_education/`, `PF105_130/PF130/PF130_candidate/`: the
  campaigns that were ABSENT in v0.18.0, exactly as committed in `tests/fixtures/v161/`;
- `PF105_130/RERUN_v0190/<folder>/`: the per-campaign reference-rerun records of `tools/pf019/verify_campaign.py`
  (native_results/, raw_warnings_failures.txt, comparison_values.csv, acceptance_addendum.md, summary.json) exactly as
  committed in `tests/fixtures/v161/RERUN_v0190/`, plus a generated `SHA256SUMS.txt` per record folder;
- `PF105_130/tools_v0190/`: the shared verifier, its campaign specs and the spec source;
- `PF105_130/CAMPAIGN_INVENTORY_v0190.csv`: the v0.18.0 component columns (re-evaluated over each campaign folder and
  its rerun record), plus the reference-rerun status and comparison counts;
- `README_v0190.md`, `CHANGELOG_v0190.md`, `ACCEPTANCE_v0190.md` (reference-rerun record; NOT an application or
  release acceptance), `verify_manifest_v0190.py`, and the complete cumulative manifest `SHA256SUMS_v0190.txt`.
Deterministic ZIP (tools/pf018 rules): members sorted, fixed timestamp (--epoch), create_system 3, attributes 0100644,
deflate 9. Public-1: `tools/make_public_fixtures.make_public` + `verify`, identifier gate PASS (as v0.18.0).

Usage:
  python -I tools/pf019/build_pf019.py --parent <v0.18.0 private zip> --out <empty dir> [--identity-file <json>]
         [--epoch 2026-12-17] [--repo <checkout>]
Outputs: StatExplore_Permanent_Fixtures_v0.19.0.zip, ...v0.19.0.public-1.zip (with an identity file),
SHA256SUMS_v0190.txt, BUILD_PF019.json, PF_v0.19.0_public-1_LEDGER.csv, IDENTIFIER_GATE_REPORT.json.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import zipfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pf018"))
import build_pf018 as B18  # noqa: E402  (deterministic ZIP, component rule, gate helpers)

TOOL_VERSION = "1.0.0"
REPO = HERE.parents[1]
PARENT_NAME = "StatExplore_Permanent_Fixtures_v0.18.0.zip"
PARENT_SHA256 = "606117b21798343dfcb1500d9f07a2e4c427eae78bebce9495fdf082ad6ba4d2"   # tools/pf018/expected_zip.sha256
PARENT_ROOT = "StatExplore_Permanent_Fixtures_v0.18.0"
PARENT_MANIFEST = "SHA256SUMS_v0180.txt"
ROOT = "StatExplore_Permanent_Fixtures_v0.19.0"
PRIVATE_NAME = f"{ROOT}.zip"
PUBLIC_NAME = f"{ROOT}.public-1.zip"
MANIFEST = "SHA256SUMS_v0190.txt"
DEFAULT_EPOCH = "2026-12-17"
FAMILY = "PF105_130"
V161 = "tests/fixtures/v161"
RERUN = f"{V161}/RERUN_v0190"
NEW_CAMPAIGNS = {"PF121_mi_plans": 121, "PF128_r_education": 128, "PF130_candidate": 130}
TOOLS = ["tools/pf019/verify_campaign.py", "tools/pf019/campaign_specs_v0190.json", "tools/pf019/make_specs.py",
         "tools/pf019/write_sums.py"]
COMPONENTS = B18.COMPONENTS
INV_EXTRA = ["reference_rerun_status", "tolerance", "steps_executed", "steps_failed_or_differing", "deferred",
             "not_reference", "files_compared", "files_byte_identical", "values_compared", "values_exact",
             "values_within_tolerance", "values_diff", "rerun_seconds"]


class Refusal(Exception):
    pass


sha = B18.sha


def read_parent(parent: Path) -> dict[str, bytes]:
    data = parent.read_bytes()
    if sha(data) != PARENT_SHA256:
        raise Refusal(f"parent SHA-256 {sha(data)} is not the accepted private v0.18.0 ({PARENT_SHA256})")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        mem = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
    if {n.split("/", 1)[0] for n in mem} != {PARENT_ROOT}:
        raise Refusal("parent: unexpected root folder")
    rel = {n[len(PARENT_ROOT) + 1:]: b for n, b in mem.items()}
    rows = [ln.split("  ", 1) for ln in rel[PARENT_MANIFEST].decode("utf-8").splitlines() if ln.strip()]
    if {n for _, n in rows} != set(rel) - {PARENT_MANIFEST} or any(sha(rel[n]) != h for h, n in rows):
        raise Refusal(f"parent manifest {PARENT_MANIFEST} does not verify / is not complete")
    return rel


def tree(base: Path) -> dict[str, bytes]:
    return {f.relative_to(base).as_posix(): f.read_bytes() for f in sorted(base.rglob("*"))
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc"}


def pf_of(folder: str) -> int:
    if folder in NEW_CAMPAIGNS:
        return NEW_CAMPAIGNS[folder]
    return B18.pf_of(folder)


# ------------------------------------------------------------------------------------------------- inventory
def inventory(parent_inv: list[dict], new: dict[str, dict[str, bytes]], rerun: dict[str, dict[str, bytes]],
              specs: dict) -> list[dict]:
    """One row per campaign folder (and per absent id): the v0.18.0 component columns re-evaluated over the campaign
    folder + its rerun record, the reference-rerun status and the comparison counts (from the record's summary.json)."""
    folders = [(r["pf"], r["folder"]) for r in parent_inv if r["folder"]] + \
              [(f"PF{pf}", f) for f, pf in sorted(NEW_CAMPAIGNS.items(), key=lambda x: x[1]) if f in new]
    rows = []
    for pf, folder in sorted(folders, key=lambda x: (int(x[0][2:]), x[1])):
        prow = next((r for r in parent_inv if r["folder"] == folder), None)
        files = new.get(folder)
        rr = rerun.get(folder, {})
        summ = json.loads(rr["summary.json"]) if "summary.json" in rr else None
        row = {"pf": pf, "title": B18.CAMPAIGN_TITLES[int(pf[2:])], "folder": folder}
        if prow is not None:
            row["files"], row["bytes"] = prow["files"], prow["bytes"]
            comp = {c: prow[c] for c in COMPONENTS}
        else:
            row["files"], row["bytes"] = len(files), sum(len(b) for b in files.values())
            comp = {}
            for c in COMPONENTS:
                hit = sorted(f for f in files if c in B18.classify(f) or
                             (c == "native_results" and f.startswith("native_results/")))   # PF128's archived runs
                comp[c] = ("present: " + "; ".join(hit if len(hit) <= 4 else hit[:3] + [f"... ({len(hit)} files)"])
                           if hit else "GAP")
        ex = f"RERUN_v0190/{folder}/"
        if folder in specs:
            comp["verifier"] = "present: tools_v0190/verify_campaign.py + campaign_specs_v0190.json"
        if any(k.startswith("native_results/") for k in rr):
            comp["native_results"] = (comp["native_results"] + f"; {ex}native_results/"
                                      if comp["native_results"] != "GAP" else f"present: {ex}native_results/")
        for c, f in (("raw_warnings_failures", "raw_warnings_failures.txt"), ("acceptance_addendum", "acceptance_addendum.md")):
            if f in rr:
                comp[c] = comp[c] + f"; {ex}{f}" if comp[c] != "GAP" else f"present: {ex}{f}"
        row.update(comp)
        gaps = [c for c in COMPONENTS if row[c] == "GAP"]
        if folder == "PF130_candidate":
            row["status"] = "PENDING_CANDIDATE"
        else:
            row["status"] = "PRESENT_COMPLETE" if not gaps else "PRESENT_WITH_GAPS"
        row["note"] = ("gaps: " + ", ".join(gaps)) if gaps else ""
        if summ:
            row.update({"reference_rerun_status": summ["status"], "tolerance": summ["tolerance"],
                        "steps_executed": len(summ["steps"]),
                        "steps_failed_or_differing": sum(v in ("RERUN_FAILED", "DIFFERS") for v in summ["steps"].values()),
                        "deferred": "; ".join(f"{k}: {v}" for k, v in summ["deferred"].items()),
                        "not_reference": "; ".join(f"{k}: {v}" for k, v in summ["not_reference"].items()),
                        "files_compared": summ["files"], "files_byte_identical": summ["files_byte_identical"],
                        "values_compared": summ["values"], "values_exact": summ["exact"],
                        "values_within_tolerance": summ["within_tolerance"], "values_diff": summ["diff"],
                        "rerun_seconds": summ["seconds"]})
        else:
            row.update({k: "" for k in INV_EXTRA})
            row["reference_rerun_status"] = "NOT_VERIFIED (no rerun record)"
        rows.append(row)
    have = {r["pf"] for r in rows}
    for pf in B18.PF_RANGE:
        if f"PF{pf}" not in have:
            rows.append({"pf": f"PF{pf}", "title": B18.CAMPAIGN_TITLES[pf], "folder": "", "status": "ABSENT", "files": 0,
                         "bytes": 0, **{c: "GAP" for c in COMPONENTS}, "note": "no fixture folder (not fabricated)",
                         **{k: "" for k in INV_EXTRA}})
    return sorted(rows, key=lambda r: (int(r["pf"][2:]), r["folder"]))


def inventory_csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, ["pf", "title", "folder", "status", "files", "bytes", *COMPONENTS, "note", *INV_EXTRA],
                       lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


# ------------------------------------------------------------------------------------------------- texts
VERIFY_PY = B18.VERIFY_PY.replace("SHA256SUMS_v0180.txt", MANIFEST)


def texts(rows: list[dict], parent_n: int, added_n: int, epoch: str) -> dict[str, bytes]:
    st: dict[str, int] = {}
    for r in rows:
        if r["folder"]:
            st[r["reference_rerun_status"]] = st.get(r["reference_rerun_status"], 0) + 1
    tot = {k: sum(int(r[k] or 0) for r in rows) for k in ("values_compared", "values_exact", "values_within_tolerance",
                                                           "values_diff", "files_compared", "files_byte_identical")}
    readme = "\n".join([
        "# StatExplore Permanent Fixtures v0.19.0", "",
        f"Assembled {epoch} by `tools/pf019/build_pf019.py` {TOOL_VERSION} of the StatExplore repository (v1.6.1,",
        "owner decision OWN-161-01 \"practical fill\").", "",
        f"- Parent: the accepted PRIVATE v0.18.0 archive ({PARENT_NAME}, SHA-256 {PARENT_SHA256}); all {parent_n}",
        "  parent members are carried byte-identically (every older README, acceptance addendum and manifest included).",
        f"- Added: {added_n} members: the campaigns PF121 / PF128 / PF130 (absent in v0.18.0), the per-campaign",
        f"  reference-rerun records `{FAMILY}/RERUN_v0190/`, the shared verifier `{FAMILY}/tools_v0190/`, the inventory",
        f"  `{FAMILY}/CAMPAIGN_INVENTORY_v0190.csv` and the v0.19.0 root files.",
        "- Verify: `python verify_manifest_v0190.py` (complete cumulative manifest `SHA256SUMS_v0190.txt`). The older",
        "  `verify_manifest_v0180.py` / `_v0170.py` verify their own trees and report the later additions as unlisted.", ""])
    changelog = "\n".join([
        "# Permanent Fixtures changelog (successor file of CHANGELOG_v0180.md, which is kept unchanged)", "",
        f"## v0.19.0 - {epoch}", "",
        f"- Parent: v0.18.0 private (ZIP SHA-256 {PARENT_SHA256}); all {parent_n} parent files byte-identical.",
        "- Added PF121 (questionnaire / multilevel MI plans: native mice replay + numpy oracle), PF128 (R education:",
        "  archived fresh native Rscript runs of the shipped educational code) and PF130 (integrated candidate",
        "  qualification: skeleton + binder, status PENDING_CANDIDATE) under `PF105_130/PF1xx/`.",
        "- Added the reference-rerun record of every campaign folder (`PF105_130/RERUN_v0190/`), the shared verifier",
        "  (`PF105_130/tools_v0190/`), `CAMPAIGN_INVENTORY_v0190.csv`, `ACCEPTANCE_v0190.md`, `README_v0190.md`,",
        "  this file, `verify_manifest_v0190.py` and `SHA256SUMS_v0190.txt`.", ""])
    acc = ["# Acceptance addendum v0.19.0 (reference-rerun record; not an application or release acceptance)", "",
           "Reference PASS, application PASS and release PASS are distinct (handoff 10). This addendum records:", "",
           f"1. Parent identity: SHA-256 {PARENT_SHA256} equals the accepted private v0.18.0; its complete manifest",
           f"   `{PARENT_MANIFEST}` verifies and lists every member; every parent member is byte-identical here.",
           "2. Each campaign folder's manifest (own manifest and / or the pinned v0.18.0 source digests) verified by the",
           "   shared verifier before re-execution.",
           "3. Re-execution of each campaign's reference / oracle (and generator) scripts in a clean native environment",
           "   (Rscript --vanilla with only the pinned libraries; python -I with the application venv), compared value by",
           "   value with the committed files under the campaign's own predeclared tolerance (NO_TOLERANCE_DECLARED:",
           "   exact). Per campaign: `PF105_130/RERUN_v0190/<folder>/acceptance_addendum.md`.", "",
           "Campaign rerun status counts: " + ", ".join(f"{k} {v}" for k, v in sorted(st.items())) + ".",
           f"Totals: {tot['files_compared']} output files compared ({tot['files_byte_identical']} byte-identical); "
           f"{tot['values_compared']} values: EXACT {tot['values_exact']}, WITHIN_TOLERANCE "
           f"{tot['values_within_tolerance']}, DIFF {tot['values_diff']}.", "",
           "## Campaigns", "", "| PF | folder | component status | rerun status | values | exact | within tol | diff | "
           "deferred / not reference |", "|---|---|---|---|---|---|---|---|---|"]
    acc += [f"| {r['pf']} | {r['folder'] or '-'} | {r['status']} | {r['reference_rerun_status'] or '-'} | "
            f"{r['values_compared'] or 0} | {r['values_exact'] or 0} | {r['values_within_tolerance'] or 0} | "
            f"{r['values_diff'] or 0} | {'; '.join(x for x in (r['deferred'], r['not_reference']) if x) or '-'} |"
            for r in rows]
    acc += ["", "Open items (gaps that cannot be filled honestly, deferred reruns, application calibrations): see the",
            "inventory `note` column and docs/v1.6.1/PF019_ALTERNATIVE_EVIDENCE_REQUEST.md of the StatExplore repository.",
            ""]
    return {"README_v0190.md": readme.encode(), "CHANGELOG_v0190.md": changelog.encode(),
            "ACCEPTANCE_v0190.md": ("\n".join(acc) + "\n").encode(), "verify_manifest_v0190.py": VERIFY_PY.encode()}


# ------------------------------------------------------------------------------------------------- build
def sources(repo: Path) -> tuple[dict, dict, dict, dict]:
    new = {f: tree(repo / V161 / f) for f in NEW_CAMPAIGNS if (repo / V161 / f).is_dir()}
    if set(new) != set(NEW_CAMPAIGNS):
        raise Refusal(f"missing new campaign folder(s): {sorted(set(NEW_CAMPAIGNS) - set(new))}")
    rerun = {d.name: tree(d) for d in sorted((repo / RERUN).iterdir()) if d.is_dir()} if (repo / RERUN).is_dir() else {}
    tools = {Path(t).name: (repo / t).read_bytes() for t in TOOLS}
    specs = json.loads(tools["campaign_specs_v0190.json"])["campaigns"]
    return new, rerun, tools, specs


def build_private(parent: Path, repo: Path, epoch: str) -> tuple[bytes, list[dict], dict]:
    prel = read_parent(parent)
    new, rerun, tools, specs = sources(repo)
    missing = sorted(set(specs) - set(rerun))
    if missing:
        raise Refusal(f"no rerun record for: {missing}")
    parent_inv = list(csv.DictReader(io.StringIO(prel[f"{FAMILY}/CAMPAIGN_INVENTORY_v0180.csv"].decode("utf-8"))))
    rows = inventory(parent_inv, new, rerun, specs)
    add: dict[str, bytes] = {}
    for folder, files in new.items():
        for f, b in files.items():
            add[f"{FAMILY}/PF{NEW_CAMPAIGNS[folder]}/{folder}/{f}"] = b
    for folder, files in rerun.items():
        base = f"{FAMILY}/RERUN_v0190/{folder}"
        for f, b in files.items():
            add[f"{base}/{f}"] = b
        add[f"{base}/SHA256SUMS.txt"] = "".join(f"{sha(b)}  {f}\n" for f, b in sorted(files.items())).encode()
    for n, b in tools.items():
        add[f"{FAMILY}/tools_v0190/{n}"] = b
    add[f"{FAMILY}/CAMPAIGN_INVENTORY_v0190.csv"] = inventory_csv(rows)
    add.update(texts(rows, len(prel), len(add) + 5, epoch))
    clash = sorted(set(add) & set(prel))
    if clash or MANIFEST in prel:
        raise Refusal(f"append-only: new member name(s) exist in the parent: {clash[:5]}")
    rel = {**prel, **add}
    rel[MANIFEST] = "".join(f"{sha(b)}  {n}\n" for n, b in sorted(rel.items())).encode()
    data = B18.det_zip([(f"{ROOT}/{n}", b) for n, b in rel.items()], B18.epoch_tuple(epoch))
    meta = {"parent_members": len(prel), "members": len(rel), "added_members": len(add) + 1,
            "new_campaign_folders": sorted(new), "rerun_records": len(rerun),
            "source_inputs_sha256": sha("".join(f"{sha(b)}  {n}\n" for n, b in sorted(add.items())
                                                if not n.endswith(("CAMPAIGN_INVENTORY_v0190.csv",))).encode())}
    return data, rows, meta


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
        rec = {"tool": f"build_pf019 {TOOL_VERSION}", "epoch": a.epoch, "python": sys.version.split()[0],
               "zlib": zlib.ZLIB_RUNTIME_VERSION, "parent": {"name": PARENT_NAME, "sha256": PARENT_SHA256},
               "private": {"name": PRIVATE_NAME, "sha256": sums[PRIVATE_NAME], **meta},
               "campaigns": {r["pf"] + ("/" + r["folder"] if r["folder"] else ""):
                             f"{r['status']} / {r['reference_rerun_status'] or '-'}" for r in rows}}
        if a.identity_file is not None:
            B18.PUBLIC_NAME, B18.MANIFEST = PUBLIC_NAME, MANIFEST          # reuse the v0.18.0 derivative + gate code
            pub, info = B18.build_public(priv, a.identity_file, a.out)
            (a.out / "PF_v0.18.0_public-1_LEDGER.csv").rename(a.out / "PF_v0.19.0_public-1_LEDGER.csv")
            (a.out / PUBLIC_NAME).write_bytes(pub)
            sums[PUBLIC_NAME] = sha(pub)
            rec["public"] = {"name": PUBLIC_NAME, "sha256": sums[PUBLIC_NAME], **info,
                             "identifier_gate": B18.run_gate(a.identity_file, a.out / PUBLIC_NAME, a.out)}
        else:
            rec["public"] = "not built: no --identity-file"
        (a.out / MANIFEST).write_text("".join(f"{h}  {n}\n" for n, h in sorted(sums.items())), encoding="utf-8",
                                      newline="\n")
        (a.out / "BUILD_PF019.json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"PASS private {sums[PRIVATE_NAME]}" + (f"; public-1 {sums[PUBLIC_NAME]}" if PUBLIC_NAME in sums else ""))
        return 0
    except (Refusal, B18.Refusal) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
