"""Public derivatives of the two historical fixtures that embed a user-profile path (AUD23-04, owner decision 2 of the
alpha.5 correction directive rev 1).

    python tools/sanitize_public_fixtures.py ORIGINALS_DIR

ORIGINALS_DIR holds the ORIGINAL bytes (kept privately, never committed again): `v1_0_project.sxp` and
`StatExplore_v1.3.6_Acceptance_Results_20261128_033106.zip`. Every user-folder name found in a `Users<sep><name>` path
(any separator / escape the build privacy check knows; `Public` / `Default` excepted) is replaced by an EQUAL-LENGTH
neutral placeholder (`user000...`), so binary layouts (SQLite pages, offsets) and every other byte stay identical. The
names are never written to a file or printed by this tool:

- tests/fixtures/v1_0_project.sxp           derivative written in place of the fixture (SQLite file; same size);
- docs/v1.3.6/acceptance/<zip>.public-1.zip  a NEW file: every member copied with its name, order, timestamp and
  compression; the affected members sanitized; the archive's own SHA256SUMS.txt lines of those members updated; a
  `PUBLIC_DERIVATIVE_NOTE.md` member added that lists each changed member's original and derivative SHA-256.

It prints the original / derivative SHA-256 of both files and writes MAPPING.txt into ORIGINALS_DIR (hashes only).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import os
import re
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "v1_0_project.sxp"
ZIP_NAME = "StatExplore_v1.3.6_Acceptance_Results_20261128_033106.zip"
ZIP_DIR = ROOT / "docs" / "v1.3.6" / "acceptance"
VERSION = "public-1"
_SEPS = (rb"\\\\\\\\", rb"\\\\", rb"\\", rb"/", rb"%5[Cc]", rb"%2[Ff]", rb"\\/")
_FIND = re.compile(rb"(?i)Users(?:\\+|/|%5C|%2F)([A-Za-z0-9._ -]{1,40}?)(?=[\\/%])")
_SYSTEM = {b"public", b"default", b"all users", b"default user"}


def user_names(*blobs: bytes) -> list[str]:
    """Every user-folder name in `Users<sep><name>` paths of the blobs (system folders excepted)."""
    found = {m.group(1).decode("utf-8") for b in blobs for m in _FIND.finditer(b) if m.group(1).lower() not in _SYSTEM}
    return sorted(found, key=lambda x: (-len(x), x))


def placeholder(name: str) -> bytes:
    return ("user" + "0" * len(name))[:len(name)].encode("ascii")


def sanitize(data: bytes, names: str | list[str]) -> tuple[bytes, int]:
    """(data with every Users<sep><name> replaced by the equal-length placeholder, replacements). Raises if a name
    still occurs anywhere after the user-folder contexts were replaced (it must not be left in another form)."""
    out, total = data, 0
    for name in [names] if isinstance(names, str) else names:
        rep = placeholder(name)
        pat = re.compile(rb"(?i)(Users(?:" + b"|".join(_SEPS) + rb"))" + re.escape(name.encode("utf-8"))
                         + rb"(?=[\\/%\"'\s]|$)")
        out, n = pat.subn(lambda m: m.group(1) + rep, out)
        total += n
        for form in (name.encode("utf-8"), name.encode("utf-16-le"), name.encode("utf-16-be")):
            if re.search(re.escape(form), out, re.I):
                raise SystemExit("a user-folder name occurs outside a user-folder path: inspect the file by hand")
    assert len(out) == len(data)
    return out, total


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fixture(orig: Path, name: list[str]) -> tuple[str, str, int]:
    data = orig.read_bytes()
    out, n = sanitize(data, name)
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "check.sxp"
        p.write_bytes(out)
        con = sqlite3.connect(p)
        ok = con.execute("PRAGMA integrity_check").fetchone()[0]
        con.close()
    if ok != "ok":
        raise SystemExit(f"SQLite integrity_check of the derivative: {ok}")
    FIXTURE.write_bytes(out)
    return sha(data), sha(out), n


def archive(orig: Path, name: list[str]) -> tuple[str, str, int, Path]:
    data = orig.read_bytes()
    zin = zipfile.ZipFile(orig)
    members = {i.filename: zin.read(i) for i in zin.infolist()}
    changed: dict[str, tuple[str, str]] = {}
    new: dict[str, bytes] = {}
    total = 0
    for fn, b in members.items():
        if fn == "SHA256SUMS.txt":
            continue
        out, n = sanitize(b, name)
        new[fn] = out
        if n:
            changed[fn] = (sha(b), sha(out))
            total += n
    sums = members.get("SHA256SUMS.txt", b"")
    for fn, (a, b2) in changed.items():
        if a.encode() in sums:
            sums = sums.replace(a.encode(), b2.encode())
    new["SHA256SUMS.txt"], _ = sanitize(sums, name)
    note = ["# Public derivative of the historical v1.3.6 acceptance results (AUD23-04, " + VERSION + ")", "",
            "The original archive is kept privately (owner decision 2, alpha.5 correction directive rev 1). In the "
            "members below each user-folder name inside paths (`Users/<name>/...`) was replaced by an equal-length "
            "placeholder (`user000`...); nothing else changed. SHA256SUMS.txt "
            "lists the derivative hashes of these members. Original archive SHA-256: " + sha(data) + ".", "",
            "| member | original SHA-256 | derivative SHA-256 |", "|---|---|---|"]
    note += [f"| {fn} | {a} | {b2} |" for fn, (a, b2) in sorted(changed.items())]
    dst = ZIP_DIR / ZIP_NAME.replace(".zip", f".{VERSION}.zip")
    with zipfile.ZipFile(dst, "w") as zout:
        for i in zin.infolist():
            zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)
            zi.compress_type, zi.external_attr, zi.create_system = i.compress_type, i.external_attr, i.create_system
            zout.writestr(zi, new[i.filename])
        zi = zipfile.ZipInfo("PUBLIC_DERIVATIVE_NOTE.md", date_time=zin.infolist()[0].date_time)
        zi.compress_type = zipfile.ZIP_DEFLATED
        zout.writestr(zi, ("\n".join(note) + "\n").encode("utf-8"))
        zout.comment = zin.comment
    zin.close()
    return sha(data), sha(dst.read_bytes()), total, dst


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("originals", type=Path)
    a = ap.parse_args(argv)
    zin = zipfile.ZipFile(a.originals / ZIP_NAME)
    names = user_names((a.originals / "v1_0_project.sxp").read_bytes(), *(zin.read(i) for i in zin.infolist()))
    zin.close()
    if os.environ.get("USERNAME") and os.environ["USERNAME"].lower() not in {n.lower() for n in names}:
        print("note: this account's user folder does not occur in the originals")
    print(f"{len(names)} user-folder name(s) found (not shown)")
    f = fixture(a.originals / "v1_0_project.sxp", names)
    z = archive(a.originals / ZIP_NAME, names)
    lines = [f"AUD23-04 public derivatives, {VERSION}, made {dt.date.today().isoformat()} by tools/sanitize_public_fixtures.py",
             f"tests/fixtures/v1_0_project.sxp: original {f[0]} -> derivative {f[1]} ({f[2]} replacements)",
             f"docs/v1.3.6/acceptance/{ZIP_NAME}: original {z[0]} -> derivative {z[3].name} {z[1]} "
             f"({z[2]} replacements)"]
    (a.originals / "MAPPING.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
