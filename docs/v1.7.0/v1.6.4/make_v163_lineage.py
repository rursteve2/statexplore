"""v1.6.3 evidence lineage: private raw -> public hash ledger for the register references (internal v1.6.4).

For every populated "Evidence path and hash" reference in the v1.6.3 qualification register (history/register.csv)
this records the raw archive (name + SHA-256, as bound in the private raw evidence ZIP), the public archive (name +
SHA-256, as published in StatExplore-1.6.3-Evidence.zip), whether the referenced member exists in each, both member
hashes, and the sanitizer step (from the sanitizer's own member ledger) that explains why the archive hashes differ.

All locations are passed as arguments; nothing private is embedded here. Two outputs:
  --private-out DIR : full ledger (container chains, sanitizer per-member transforms with redaction counts)
  --public-out DIR  : sanitized V163_LINEAGE.csv (archive / member names and hashes only)

Usage (plain stdlib; run with python -I):
  python -I make_v163_lineage.py --register REG.csv --raw evidence_raw.zip --public StatExplore-1.6.3-Evidence.zip
         --ledger evidence_s1.LEDGER.csv --private-out DIR --public-out DIR
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import re
import zipfile
from pathlib import Path

REF = re.compile(r"^(?P<name>\S+\.zip) \((?P<sha>[0-9a-f]{64})\)(?: (?P<member>\S+))?$")
QUAL = "evidence/qualification/"
KIT = "evidence/kit_real_display/"

PUBLIC_COLS = ["Register row", "Prior session", "Archive", "Member",
               "Register SHA-256", "Raw archive SHA-256", "Public archive SHA-256", "Archive hashes equal",
               "Member in raw", "Member in public", "Raw member SHA-256", "Public member SHA-256",
               "Member transform", "Archive sanitization", "Lineage status"]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _archive_path(zf: zipfile.ZipFile, name: str) -> str:
    hits = [n for n in zf.namelist() if n.rsplit("/", 1)[-1] == name and n.startswith((QUAL, KIT))]
    if len(hits) != 1:
        raise SystemExit(f"{name}: expected exactly one member under {QUAL} / {KIT}, found {hits}")
    return hits[0]


def load_ledger(path: Path):
    by_member: dict[tuple[str, str], dict] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            by_member[(r["container"], r["original_member"])] = r
    return by_member


def archive_summary(ledger, container: str) -> str:
    """Transforms inside one archive (direct members only) -> explanation of the archive hash difference."""
    c = collections.Counter(r["transform"] for (k, _), r in ledger.items() if k == container)
    changed = {t: n for t, n in c.items() if t != "identity"}
    if not changed:
        return "none (all members identity)"
    parts = [f"{t}={n}" for t, n in sorted(changed.items())]
    return ("members re-written by sanitize_evidence_v151 (" + ", ".join(parts) + f"; identity={c['identity']}); "
            "archive re-zipped (rebuild:zip), own SHA256SUMS.txt reissued (reissue:manifest)")


def build(a):
    reg = list(csv.DictReader(open(a.register, encoding="utf-8-sig", newline="")))
    raw = zipfile.ZipFile(a.raw)
    pub = zipfile.ZipFile(a.public)
    ledger = load_ledger(Path(a.ledger))
    raw_name, pub_name = Path(a.raw).name, Path(a.public).name
    # ledger containers are rooted at the stage-1 name (published bytes == stage-1 bytes, checked below)
    s1 = {k[0].split("!", 1)[0] for k in ledger}
    if len(s1) != 1:
        raise SystemExit(f"ledger has several roots: {s1}")
    s1 = s1.pop()
    cache: dict[str, tuple] = {}
    priv_rows, pub_rows = [], []
    for r in reg:
        ref = r["Evidence path and hash"].strip()
        if not ref:
            continue
        m = REF.match(ref)
        if not m:
            raise SystemExit(f"{r['Register row']}: unparsed reference {ref!r}")
        name, rsha, member = m["name"], m["sha"], m["member"] or ""
        if name not in cache:
            rp, pp = _archive_path(raw, name), _archive_path(pub, name)
            rb, pb = raw.read(rp), pub.read(pp)
            cache[name] = (rp, pp, rb, pb, zipfile.ZipFile(io.BytesIO(rb)), zipfile.ZipFile(io.BytesIO(pb)))
        rp, pp, rb, pb, rz, pz = cache[name]
        rs, ps = sha(rb), sha(pb)
        rnames, pnames = set(rz.namelist()), set(pz.namelist())
        in_r, in_p = (member in rnames) if member else "", (member in pnames) if member else ""
        rms = sha(rz.read(member)) if member and in_r else ""
        pms = sha(pz.read(member)) if member and in_p else ""
        container = f"{s1}!{pp}"
        lrow = ledger.get((container, member)) if member else None
        transform = lrow["transform"] if lrow else ("" if not member else "NOT_IN_LEDGER")
        arch_row = ledger.get((s1, rp))
        arch_t = arch_row["transform"] if arch_row else "NOT_IN_LEDGER"
        if rs == ps:
            explain = "none (archive identical)"
        else:
            explain = archive_summary(ledger, container)
        member_ok = (not member) or (in_r and in_p and rms == pms and lrow is not None
                                     and lrow["original_sha256"] == rms and lrow["public_sha256"] == pms)
        ok = rs == rsha and member_ok and (rs == ps or arch_t == "rebuild:zip")
        status = ("RAW_MATCHES_REGISTER; " + ("MEMBER_IDENTICAL" if member else "WHOLE_ARCHIVE")) if ok else "CHECK"
        if ok and rs != ps:
            status += "; ARCHIVE_SANITIZED"
        common = {"Register row": r["Register row"], "Prior session": r["Prior session"], "Archive": name,
                  "Member": member, "Register SHA-256": rsha, "Raw archive SHA-256": rs,
                  "Public archive SHA-256": ps, "Archive hashes equal": str(rs == ps),
                  "Member in raw": str(in_r), "Member in public": str(in_p), "Raw member SHA-256": rms,
                  "Public member SHA-256": pms, "Member transform": transform,
                  "Archive sanitization": explain, "Lineage status": status}
        pub_rows.append(common)
        priv = dict(common)
        priv.update({"Raw container": f"{raw_name}!{rp}", "Public container": f"{pub_name}!{pp}",
                     "Ledger container": container, "Archive ledger transform": arch_t,
                     "Archive changed members": ";".join(
                         f"{k[1]}:{v['transform']}:{v['redactions']}" for k, v in ledger.items()
                         if k[0] == container and v["transform"] != "identity")})
        priv_rows.append(priv)
    for out, rows in ((a.private_out, priv_rows), (a.public_out, pub_rows)):
        if not out:
            continue
        Path(out).mkdir(parents=True, exist_ok=True)
        p = Path(out) / ("V163_LINEAGE_PRIVATE.csv" if rows is priv_rows else "V163_LINEAGE.csv")
        with p.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(p, len(rows))
    bad = [r["Register row"] for r in pub_rows if r["Lineage status"] == "CHECK"]
    print("references", len(pub_rows), "archives", len(cache), "CHECK", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("register", "raw", "public", "ledger"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--private-out")
    ap.add_argument("--public-out")
    raise SystemExit(build(ap.parse_args()))
