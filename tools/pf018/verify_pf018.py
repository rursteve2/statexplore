"""Verify a PF v0.18.0 build (tools/pf018/build_pf018.py): private archive, public-1 derivative, outer SHA256SUMS.

Checks (fail closed, exit 1 with the reason):
- the outer `SHA256SUMS_v0180.txt` matches the archive bytes, and the archives match the pins in tools/pf018/;
- private: one root `StatExplore_Permanent_Fixtures_v0.18.0/`; the complete manifest `SHA256SUMS_v0180.txt` lists every
  other member with its digest; every member of the pinned v0.17.0 parent (--parent) is byte-identical under the new
  root; every campaign file of tests/fixtures/v160 (--repo) is byte-identical under PF105_130/PF1xx/<folder>/; the
  campaign inventory has one row per PF105-PF130 id (ABSENT rows included);
- public-1 (with --identity-file also the identifier spans): `make_public_fixtures.verify` (member-preserving
  derivative, manifests consistent, note hashes, no e-mail-shaped string).
Usage: python -I tools/pf018/verify_pf018.py --dir <build dir> [--parent <v0.17.0 zip>] [--repo <checkout>]
       [--identity-file <private json>]
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_pf018 as B  # noqa: E402


class Fail(Exception):
    pass


def need(c: bool, msg: str) -> None:
    if not c:
        raise Fail(msg)


def members(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}


def pin(name: str) -> str:
    return (HERE / name).read_text(encoding="utf-8").split()[0]


def verify(d: Path, parent: Path | None, repo: Path | None, identity: Path | None) -> dict:
    sums = dict(ln.split("  ", 1)[::-1] for ln in (d / B.OUTER_SUMS).read_text(encoding="utf-8").splitlines() if ln)
    need(B.PRIVATE_NAME in sums, "outer SHA256SUMS lists no private archive")
    priv = (d / B.PRIVATE_NAME).read_bytes()
    need(B.sha(priv) == sums[B.PRIVATE_NAME] == pin("expected_zip.sha256"), "private archive hash differs from its pin")
    m = members(priv)
    need({n.split("/", 1)[0] for n in m} == {B.ROOT}, "private archive: not exactly one root folder")
    rel = {n[len(B.ROOT) + 1:]: b for n, b in m.items()}
    rows = [ln.split("  ", 1) for ln in rel[B.MANIFEST].decode("utf-8").splitlines() if ln.strip()]
    need({n for _, n in rows} == set(rel) - {B.MANIFEST}, "complete manifest does not list exactly the other members")
    need(all(B.sha(rel[n]) == h for h, n in rows), "complete manifest digest mismatch")
    out = {"private_members": len(rel)}
    if parent is not None:
        prel = B.read_parent(parent)
        need(all(rel.get(n) == b for n, b in prel.items()), "a parent member is missing or changed (append-only)")
        out["parent_members_identical"] = len(prel)
    if repo is not None:
        src = B.source_files(repo)
        for folder, files in src.items():
            base = f"{B.FAMILY}/PF{B.pf_of(folder)}/{folder}"
            need(all(rel.get(f"{base}/{f}") == b for f, b in files.items()), f"campaign {folder} differs from the tree")
        out["campaign_folders_identical"] = len(src)
    inv = list(csv.DictReader(io.StringIO(rel[f"{B.FAMILY}/CAMPAIGN_INVENTORY_v0180.csv"].decode("utf-8"))))
    need({r["pf"] for r in inv} == {f"PF{i}" for i in B.PF_RANGE}, "inventory does not cover PF105-PF130")
    out["absent_campaigns"] = sorted(r["pf"] for r in inv if r["status"] == "ABSENT")
    if B.PUBLIC_NAME in sums:
        pub = (d / B.PUBLIC_NAME).read_bytes()
        need(B.sha(pub) == sums[B.PUBLIC_NAME] == pin("expected_public_zip.sha256"), "public-1 hash differs from its pin")
        spec = importlib.util.spec_from_file_location("make_public_fixtures", B.REPO / "tools" / "make_public_fixtures.py")
        pf = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pf)
        ids = None
        if identity is not None:
            ids = {str(x).encode() for x in json.loads(identity.read_text(encoding="utf-8")).get("emails") or []}
        try:
            pf.verify(priv, pub, ids, B.MANIFEST)
        except pf.VerifyError as e:
            raise Fail(f"public-1 is not the declared derivative: {e}")
        out["public_verified"] = True
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--parent", type=Path)
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--identity-file", type=Path)
    a = ap.parse_args(argv)
    try:
        r = verify(a.dir, a.parent, a.repo, a.identity_file)
    except (Fail, B.Refusal, KeyError, OSError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS " + json.dumps(r, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
