"""Identifier-scan gate for public assets (v1.6.0 OWN-160-14 / X03; PF129 privacy part).

    python3 -I tools/v160_closeout/identifier_gate.py --identity-file <private.json> [--key allowed_folders]
                                                     [--list <assets.txt>] [--tracked <repo>] [--report <out.json>]
                                                     [--expect-residual <relpath> ...] [asset ...]
    python3 -I tools/v160_closeout/identifier_gate.py --self-test

FAILS (exit 1) on any occurrence of the withheld identifier in any listed public asset: ZIP archives at any nesting
depth (member names, comments, bodies), text files, SQLite projects (.sxp; raw pages, so free pages and old rows are
covered), UTF-8 / Latin-1 / UTF-16 forms and zlib / gzip / bz2 / xz streams inside members (scan_identifier.Scanner, one
authority). Exit 0 only when every asset was read and nothing was found; exit 2 on a usage error, an unreadable or
missing asset or an empty asset list (fail closed: no assets is not a pass).

The identifier is read from a private JSON file outside the repository (never from this repository, never printed):
the report names the asset / member, its SHA-256, encoding and count only (scan_identifier masks member paths).
`--tracked <repo>` adds every file tracked by git in that work tree (the public source / source ZIP content).
`--expect-residual` declares a tracked path known to still carry the identifier (the v1.3.4 kit fixtures until the
acceptance-kit switch); a declared residual that is clean, or any hit outside the declared list, fails the gate.
Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import scan_identifier as S  # noqa: E402

GATE_VERSION = "1.0.0"


def tracked_files(repo: pathlib.Path) -> list[pathlib.Path]:
    out = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True, check=True).stdout
    return [repo / f.decode("utf-8") for f in out.split(b"\0") if f]


def run_gate(token: str, assets: list[tuple[pathlib.Path, str]], expect_residual: set[str] = frozenset()) -> dict:
    """Scan every (path, label); returns the report dict with `verdict` PASS / FAIL / ERROR."""
    if not assets:
        return {"gate": GATE_VERSION, "verdict": "ERROR", "errors": ["no assets to scan (fail closed)"], "hits": []}
    errors, per_asset = [], []
    hits = []
    for path, label in assets:
        sc = S.Scanner(token)
        try:
            data = path.read_bytes()
        except OSError as e:
            errors.append(f"{label}: unreadable ({type(e).__name__})")
            continue
        sc.dispatch(data, label)
        per_asset.append({"asset": label, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                          "leaf_members": sc.counts["leaf_members"], "hits": len(sc.hits),
                          "opaque_compressed_candidates": sc.counts["opaque_compressed_candidates"]})
        hits += [dict(h, asset=label) for h in sc.hits]
    hit_assets = {h["asset"] for h in hits}
    unexpected = sorted(hit_assets - set(expect_residual))
    clean_residual = sorted(set(expect_residual) - hit_assets)
    if errors:
        verdict = "ERROR"
    elif unexpected or clean_residual:
        verdict = "FAIL"
    else:
        verdict = "PASS"
    return {"gate": GATE_VERSION, "scanner": S.SCANNER_VERSION, "verdict": verdict, "assets": len(per_asset),
            "per_asset": per_asset, "hits": hits, "unexpected_hit_assets": unexpected,
            "declared_residual": sorted(expect_residual), "declared_residual_without_hit": clean_residual,
            "errors": errors}


def _sxp(rows: list[tuple[str, str]], drop_after: bool = False) -> bytes:
    """A small SQLite project (meta table) for the controls; `drop_after`: the token row is deleted again WITHOUT
    VACUUM, so it survives only in a free page (must still be found)."""
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "x.sxp"
        con = sqlite3.connect(p)
        con.execute("PRAGMA secure_delete = OFF")
        con.execute("create table meta (key text primary key, value text not null)")
        con.executemany("insert into meta values (?, ?)", rows)
        con.commit()
        if drop_after:
            con.execute("delete from meta where key = 'source'")
            con.commit()
        con.close()
        return p.read_bytes()


def self_test() -> int:
    """Positive and negative controls with a SYNTHETIC identifier (no private data involved)."""
    tok = "Qwzxv7"
    src = json.dumps({"path": "C:\\Users\\" + tok + "\\Documents\\d.csv"})
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("p.sxp", _sxp([("format", "2"), ("source", src)]))
        z.writestr("ok.txt", "clean")
    outer = io.BytesIO()
    with zipfile.ZipFile(outer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("deep/inner.zip", inner.getvalue())
    cases = {
        "nested_zip_sxp": (outer.getvalue(), "FAIL"),
        "text_utf16": (("x " + tok.upper() + " y").encode("utf-16-le"), "FAIL"),
        "text_plain": (("see /home/" + tok.lower() + "/x").encode(), "FAIL"),
        "sxp_free_page": (_sxp([("format", "2"), ("source", src)], drop_after=True), "FAIL"),
        "member_name": (None, "FAIL"),
        "clean_zip": (None, "PASS"),
        "clean_sxp": (_sxp([("format", "2"), ("source", json.dumps({"path": "C:\\data\\d.csv"}))]), "PASS"),
    }
    nm = io.BytesIO()
    with zipfile.ZipFile(nm, "w") as z:
        z.writestr(f"runs/{tok}/a.txt", "x")
    cases["member_name"] = (nm.getvalue(), "FAIL")
    cz = io.BytesIO()
    with zipfile.ZipFile(cz, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("a.txt", "Qwzx v7 nothing")
        z.writestr("b.sxp", _sxp([("format", "2")]))
    cases["clean_zip"] = (cz.getvalue(), "PASS")
    bad = []
    with tempfile.TemporaryDirectory() as d:
        for name, (data, want) in cases.items():
            p = pathlib.Path(d) / name
            p.write_bytes(data)
            got = run_gate(tok, [(p, name)])["verdict"]
            if got != want:
                bad.append(f"{name}: {got} != {want}")
        p = pathlib.Path(d) / "clean_sxp"
        if run_gate(tok, [])["verdict"] != "ERROR":
            bad.append("empty asset list must be ERROR")
        if run_gate(tok, [(pathlib.Path(d) / "missing.zip", "missing.zip")])["verdict"] != "ERROR":
            bad.append("missing asset must be ERROR")
        if run_gate(tok, [(p, "clean_sxp")], {"clean_sxp"})["verdict"] != "FAIL":
            bad.append("a declared residual without a hit must FAIL")
        q = pathlib.Path(d) / "text_plain"
        if run_gate(tok, [(q, "text_plain")], {"text_plain"})["verdict"] != "PASS":
            bad.append("a declared residual with its hit must PASS")
    print("self-test", "FAILED: " + "; ".join(bad) if bad else "passed", f"({len(cases)} cases + 4 gate rules)")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--identity-file")
    ap.add_argument("--key", default="allowed_folders")
    ap.add_argument("--list", help="text file: one asset path per line (# comments)")
    ap.add_argument("--tracked", help="git work tree: add every tracked file")
    ap.add_argument("--expect-residual", nargs="*", default=[])
    ap.add_argument("--report")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("assets", nargs="*")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.identity_file:
        ap.error("--identity-file is required")
    token = S.load_token(a.identity_file, a.key)
    assets: list[tuple[pathlib.Path, str]] = [(pathlib.Path(x), pathlib.Path(x).name) for x in a.assets]
    if a.list:
        for line in pathlib.Path(a.list).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                assets.append((pathlib.Path(line), pathlib.Path(line).name))
    if a.tracked:
        repo = pathlib.Path(a.tracked)
        assets += [(p, p.relative_to(repo).as_posix()) for p in tracked_files(repo)]
    rep = run_gate(token, assets, set(a.expect_residual))
    if a.report:
        pathlib.Path(a.report).write_bytes((json.dumps(rep, indent=1) + "\n").encode("utf-8"))
    print(f"identifier gate {GATE_VERSION}: {rep['verdict']} - {rep.get('assets', 0)} assets, {len(rep['hits'])} hit "
          f"rows, unexpected: {rep.get('unexpected_hit_assets', [])}, declared residual without hit: "
          f"{rep.get('declared_residual_without_hit', [])}, errors: {rep['errors']}")
    return {"PASS": 0, "FAIL": 1}.get(rep["verdict"], 2)


if __name__ == "__main__":
    sys.exit(main())
