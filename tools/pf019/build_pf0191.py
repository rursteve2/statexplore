"""Assemble StatExplore Permanent Fixtures v0.19.1 (private) and its sanitized public-1 derivative (reproducible).

Append-only over v0.19.0 (OWN-161-01; docs/v1.6.1/WS_PF_NOTES.md section 5 "PF130 at freeze"): the accepted PRIVATE
v0.19.0 (pinned SHA-256 269f2d37...; the re-cut after the withdrawn first cut) is carried member by member, byte-identical, under the new root
`StatExplore_Permanent_Fixtures_v0.19.1/` (its complete manifest SHA256SUMS_v0190.txt included unchanged); nothing of it is
regenerated, renamed or edited. Added (only new member names; a name clash is REFUSED):
- `PF105_130/PF130/PF130_candidate/bound_<label>/`: every PF130 binding folder committed in
  `tests/fixtures/v161/PF130_candidate/` (written by its `bind_pf130.py` from the frozen candidate's gate evidence), with
  its own SHA256SUMS.txt verified before it is carried;
- `PF105_130/CAMPAIGN_INVENTORY_v0191.csv`: the v0.19.0 inventory with the PF130 row's status set to BOUND (label and
  per-gate EVIDENCE_PRESENT / ABSENT taken from BINDING.json; the gate verdicts are those inside the bound files);
- `README_v0191.md`, `CHANGELOG_v0191.md` and the complete cumulative manifest `SHA256SUMS_v0191.txt`.
Deterministic ZIP (tools/pf018 rules). Public-1: tools/make_public_fixtures + identifier gate, as v0.19.0.

Usage:
  python -I tools/pf019/build_pf0191.py --parent <v0.19.0 private zip> --out <empty dir> [--identity-file <json>]
         [--epoch 2026-12-17] [--repo <checkout>]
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
import build_pf018 as B18  # noqa: E402

TOOL_VERSION = "1.0.0"
REPO = HERE.parents[1]
PARENT_NAME = "StatExplore_Permanent_Fixtures_v0.19.0.zip"
PARENT_SHA256 = "269f2d378453a22df3feb30a43788de757cc57bc2b1f35ea55ad436e30569128"   # tools/pf019/expected_zip.sha256
PARENT_ROOT = "StatExplore_Permanent_Fixtures_v0.19.0"
PARENT_MANIFEST = "SHA256SUMS_v0190.txt"
PARENT_INV = "PF105_130/CAMPAIGN_INVENTORY_v0190.csv"
ROOT = "StatExplore_Permanent_Fixtures_v0.19.1"
PRIVATE_NAME = f"{ROOT}.zip"
PUBLIC_NAME = f"{ROOT}.public-1.zip"
MANIFEST = "SHA256SUMS_v0191.txt"
INV = "PF105_130/CAMPAIGN_INVENTORY_v0191.csv"
DEFAULT_EPOCH = "2026-12-17"
PF130_SRC = "tests/fixtures/v161/PF130_candidate"
PF130_DST = "PF105_130/PF130/PF130_candidate"


class Refusal(Exception):
    pass


sha = B18.sha


def read_parent(parent: Path) -> dict[str, bytes]:
    data = parent.read_bytes()
    if sha(data) != PARENT_SHA256:
        raise Refusal(f"parent SHA-256 {sha(data)} is not the accepted private v0.19.0 ({PARENT_SHA256})")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        mem = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
    if {n.split("/", 1)[0] for n in mem} != {PARENT_ROOT}:
        raise Refusal("parent: unexpected root folder")
    rel = {n[len(PARENT_ROOT) + 1:]: b for n, b in mem.items()}
    rows = [ln.split("  ", 1) for ln in rel[PARENT_MANIFEST].decode("utf-8").splitlines() if ln.strip()]
    if {n for _, n in rows} != set(rel) - {PARENT_MANIFEST} or any(sha(rel[n]) != h for h, n in rows):
        raise Refusal(f"parent manifest {PARENT_MANIFEST} does not verify / is not complete")
    return rel


def bound_folders(repo: Path) -> dict[str, dict[str, bytes]]:
    base = repo / PF130_SRC
    out = {}
    for d in sorted(p for p in base.glob("bound_*") if p.is_dir()):
        files = {f.relative_to(d).as_posix(): f.read_bytes() for f in sorted(d.rglob("*"))
                 if f.is_file() and "__pycache__" not in f.parts}
        sums = [ln.split("  ", 1) for ln in files["SHA256SUMS.txt"].decode("utf-8").splitlines() if ln.strip()]
        if {n for _, n in sums} != set(files) - {"SHA256SUMS.txt"} or any(sha(files[n]) != h for h, n in sums):
            raise Refusal(f"{d.name}: SHA256SUMS.txt does not verify / is not complete")
        json.loads(files["BINDING.json"])
        out[d.name] = files
    if not out:
        raise Refusal(f"no bound_<label> folder in {PF130_SRC} (run bind_pf130.py first)")
    return out


def inventory(parent_csv: bytes, bound: dict[str, dict[str, bytes]]) -> bytes:
    rows = list(csv.DictReader(io.StringIO(parent_csv.decode("utf-8"))))
    fields = list(rows[0])
    hit = [r for r in rows if r["pf"] == "PF130"]
    if len(hit) != 1 or hit[0]["status"] != "PENDING_CANDIDATE":
        raise Refusal("parent inventory: PF130 is not the single PENDING_CANDIDATE row")
    notes = []
    for name, files in bound.items():
        b = json.loads(files["BINDING.json"])
        notes.append(f"{name}: portable {b['portable']['sha256'][:12]}..., "
                     + ", ".join(f"{g} {v['status']}" for g, v in sorted(b["gates"].items())))
    hit[0]["status"] = "BOUND"
    hit[0]["note"] = ("bound in v0.19.1 (bind_pf130.py; gate verdicts are those in the bound files): " + "; ".join(notes))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def texts(bound: dict, parent_n: int, epoch: str) -> dict[str, bytes]:
    names = ", ".join(sorted(bound))
    readme = (f"# StatExplore Permanent Fixtures v0.19.1\n\nAppend-only over v0.19.0 ({PARENT_SHA256}): every v0.19.0 "
              f"member ({parent_n}, incl. {PARENT_MANIFEST}) carried byte-identical. Added: the PF130 binding folder(s) "
              f"{names} under `{PF130_DST}/` (gate evidence of the frozen v1.6.1 candidate copied byte for byte by "
              f"bind_pf130.py; per gate EVIDENCE_PRESENT or ABSENT; the verdicts are those inside the bound files, a "
              f"gate recorded ABSENT is not passed) and `{INV}` (PF130 BOUND). Manifest: `{MANIFEST}` (every member but "
              f"itself). Built by tools/pf019/build_pf0191.py, epoch {epoch}.\n")
    log = (f"# CHANGELOG v0.19.1\n\n- PF130: PENDING_CANDIDATE -> BOUND ({names}); v0.19.0 members unchanged.\n")
    return {"README_v0191.md": readme.encode(), "CHANGELOG_v0191.md": log.encode()}


def build_private(parent: Path, repo: Path, epoch: str) -> tuple[bytes, dict]:
    prel = read_parent(parent)
    bound = bound_folders(repo)
    add: dict[str, bytes] = {}
    for name, files in bound.items():
        for f, b in files.items():
            add[f"{PF130_DST}/{name}/{f}"] = b
    add[INV] = inventory(prel[PARENT_INV], bound)
    add.update(texts(bound, len(prel), epoch))
    clash = sorted(set(add) & set(prel))
    if clash or MANIFEST in prel:
        raise Refusal(f"append-only: new member name(s) exist in the parent: {clash[:5]}")
    rel = {**prel, **add}
    rel[MANIFEST] = "".join(f"{sha(b)}  {n}\n" for n, b in sorted(rel.items())).encode()
    data = B18.det_zip([(f"{ROOT}/{n}", b) for n, b in rel.items()], B18.epoch_tuple(epoch))
    return data, {"parent_members": len(prel), "members": len(rel), "added_members": len(add) + 1,
                  "bound_folders": sorted(bound)}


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
        priv, meta = build_private(a.parent, a.repo, a.epoch)
        (a.out / PRIVATE_NAME).write_bytes(priv)
        sums = {PRIVATE_NAME: sha(priv)}
        rec = {"tool": f"build_pf0191 {TOOL_VERSION}", "epoch": a.epoch, "python": sys.version.split()[0],
               "zlib": zlib.ZLIB_RUNTIME_VERSION, "parent": {"name": PARENT_NAME, "sha256": PARENT_SHA256},
               "private": {"name": PRIVATE_NAME, "sha256": sums[PRIVATE_NAME], **meta}}
        if a.identity_file is not None:
            B18.PUBLIC_NAME, B18.MANIFEST = PUBLIC_NAME, MANIFEST
            pub, info = B18.build_public(priv, a.identity_file, a.out)
            (a.out / "PF_v0.18.0_public-1_LEDGER.csv").rename(a.out / "PF_v0.19.1_public-1_LEDGER.csv")
            (a.out / PUBLIC_NAME).write_bytes(pub)
            sums[PUBLIC_NAME] = sha(pub)
            rec["public"] = {"name": PUBLIC_NAME, "sha256": sums[PUBLIC_NAME], **info,
                             "identifier_gate": B18.run_gate(a.identity_file, a.out / PUBLIC_NAME, a.out)}
        else:
            rec["public"] = "not built: no --identity-file"
        (a.out / MANIFEST).write_text("".join(f"{h}  {n}\n" for n, h in sorted(sums.items())), encoding="utf-8",
                                      newline="\n")
        (a.out / "BUILD_PF0191.json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"PASS private {sums[PRIVATE_NAME]}" + (f"; public-1 {sums[PUBLIC_NAME]}" if PUBLIC_NAME in sums else ""))
        return 0
    except (Refusal, B18.Refusal) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
