"""Public derivative of a Permanent Fixtures library ZIP (owner decision 2026-12-12; same method as v1.4's
tools/sanitize_public_fixtures.py). Standard library only.

    python tools/make_public_fixtures.py <private library zip> <out folder> [--private-ids <file>]
    python tools/make_public_fixtures.py --verify <private zip> <public zip> [--private-ids <file>]
    (private addresses: the ids file and / or the SX_PRIVATE_IDS environment variable, comma-separated)

The private (original) archive is kept unchanged. The public archive is a member-preserving copy in which every
owner identifier is replaced by an EQUAL-LENGTH neutral placeholder, so every other byte, offset and size stays the same:

- identifiers: every e-mail address found by a generic e-mail pattern (in code files only inside `#` comments; the same
  shape is a matrix product / slot access in code), every address listed in the private ids file (kept outside the
  repository; one per line), and the local part of each address where it occurs as an account name (for example in a
  repository URL). Identifier values are never printed or written: output names members, counts and hashes only;
- a nested ZIP is rebuilt member-preserving (names, order, timestamps, attributes, compression method) when one of its
  members changed;
- every `SHA256SUMS*.txt` manifest (also inside nested ZIPs) gets the derivative digest on the lines of changed members,
  repeated until stable (manifests that list manifests);
- a member `PUBLIC_DERIVATIVE_NOTE.md` is added at the library root and listed in the complete top-level manifest; it
  lists each changed member with its original and derivative SHA-256 (the complete manifest itself lists the note and
  is therefore described, not hashed, in the note).

`--verify` checks a public archive against the private original: same members in the same order with the same entry
attributes (plus the note), every member not declared in the note byte-identical, declared content members of equal
length and different only inside identifier spans, changed manifests different only in the digests of changed members,
every manifest of the public archive consistent, the note's hashes correct, and no e-mail-shaped string or listed
identifier left anywhere (nested ZIPs included).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import posixpath
import re
import sys
import zipfile
from pathlib import Path

EMAIL = re.compile(rb"(?<![A-Za-z0-9._%+-])[A-Za-z0-9][A-Za-z0-9._%+-]{0,63}@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,24}"
                   rb"(?![A-Za-z0-9_(\[])")
CODE_SUFFIXES = (".py", ".r", ".R")
NOTE = "PUBLIC_DERIVATIVE_NOTE.md"
VERSION = "public-1"
DEFAULT_COMPLETE_MANIFEST = "SHA256SUMS_v0170.txt"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _is_manifest(name: str) -> bool:
    base = posixpath.basename(name)
    return base.startswith("SHA256SUMS") and base.endswith(".txt")


def _is_zip(data: bytes) -> bool:
    return data[:4] == b"PK\x03\x04"


# ------------------------------------------------------------------------------------------------- identifiers
def emails_in(name: str, data: bytes) -> set[bytes]:
    """E-mail addresses in one text member (binary members are not text: no shape match there is an address); in code
    members only inside `#` comments."""
    found = set()
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return found
    for m in EMAIL.finditer(data):
        if name.endswith(CODE_SUFFIXES):
            line_start = data.rfind(b"\n", 0, m.start()) + 1
            if b"#" not in data[line_start:m.start()]:
                continue
        if not m.group().lower().endswith(b".invalid"):     # reserved TLD (RFC 2606): a placeholder, not an address
            found.add(m.group())
    return found


def identifiers(addresses: set[bytes]) -> list[tuple[re.Pattern, bytes]]:
    """(pattern, placeholder) for each address and its local part; longest first so an address is replaced whole."""
    out: dict[bytes, re.Pattern] = {}
    for a in addresses:
        local = a.split(b"@", 1)[0]
        out[a] = re.compile(re.escape(a), re.I)
        if len(local) >= 4:              # a short local part is too unspecific to be an account name
            out[local] = re.compile(rb"(?<![A-Za-z0-9._%+-])" + re.escape(local) + rb"(?![A-Za-z0-9_-])", re.I)
    return [(out[k], placeholder(k)) for k in sorted(out, key=lambda x: (-len(x), x))]


def placeholder(ident: bytes) -> bytes:
    """Neutral equal-length text: an address becomes `user000...@example.invalid` (`@x.invalid` when shorter; the
    reserved TLD makes it no address), an account name or a very short address `user000...`."""
    n = len(ident)
    if b"@" in ident:
        for dom in (b"@example.invalid", b"@x.invalid"):
            if n - len(dom) >= 4:
                return (b"user" + b"0" * n)[:n - len(dom)] + dom
    return (b"user" + b"0" * n)[:n]


def sanitize(data: bytes, ids: list[tuple[re.Pattern, bytes]]) -> tuple[bytes, int, list[tuple[int, int]]]:
    """(data with every identifier replaced, replacements, replaced spans). Always the same length."""
    out, total, spans = bytearray(data), 0, []
    for pat, rep in ids:
        for m in pat.finditer(bytes(out)):
            if len(rep) != m.end() - m.start():
                raise ValueError("placeholder length differs")
            out[m.start():m.end()] = rep
            spans.append((m.start(), m.end()))
            total += 1
    assert len(out) == len(data)
    return bytes(out), total, spans


# ------------------------------------------------------------------------------------------------- archives
def read_zip(data: bytes) -> tuple[list[zipfile.ZipInfo], dict[str, bytes], bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = z.infolist()
        return infos, {i.filename: z.read(i) for i in infos}, z.comment


def write_zip(infos: list[zipfile.ZipInfo], members: dict[str, bytes], comment: bytes = b"",
              extra: list[tuple[zipfile.ZipInfo, bytes]] = ()) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for i in infos:
            zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)
            zi.compress_type, zi.external_attr, zi.create_system = i.compress_type, i.external_attr, i.create_system
            zi.comment = i.comment
            level = 9 if i.compress_type == zipfile.ZIP_DEFLATED else None
            z.writestr(zi, members[i.filename], compress_type=i.compress_type, compresslevel=level)
        for zi, b in extra:
            z.writestr(zi, b, compress_type=zi.compress_type, compresslevel=9)
        z.comment = comment
    return buf.getvalue()


def collect_ids(members: dict[str, bytes], listed: set[bytes]) -> set[bytes]:
    found = set(listed)
    for name, data in members.items():
        found |= emails_in(name, data)
        if _is_zip(data):
            found |= collect_ids(read_zip(data)[1], set())
    return found


def fix_manifests(members: dict[str, bytes], orig: dict[str, bytes]) -> None:
    """Rewrite the digests of changed members in every manifest, until stable (manifests list manifests)."""
    for _ in range(10):
        changed_any = False
        for mname in [n for n in members if _is_manifest(n)]:
            lines = members[mname].split(b"\n")
            base = posixpath.dirname(mname)
            new = []
            for ln in lines:
                parts = ln.split(b"  ", 1)
                if len(parts) == 2 and re.fullmatch(rb"[0-9a-f]{64}", parts[0]):
                    target = posixpath.normpath(posixpath.join(base, parts[1].decode("utf-8")))
                    if target in members and members[target] != orig.get(target) and \
                            parts[0].decode() == sha(orig[target]):
                        ln = sha(members[target]).encode() + b"  " + parts[1]
                new.append(ln)
            data = b"\n".join(new)
            if data != members[mname]:
                members[mname] = data
                changed_any = True
        if not changed_any:
            return
    raise SystemExit("manifest digests did not converge")


def sanitize_members(members: dict[str, bytes], ids, report: list, prefix: str = "") -> dict[str, bytes]:
    """Sanitized copy of a member map (recursing into nested ZIPs); appends (path, original sha, derivative sha,
    replacements, kind) for each changed non-manifest member to `report`."""
    out = {}
    for name, data in members.items():
        if _is_zip(data):
            infos, inner, comment = read_zip(data)
            new_inner = sanitize_members(inner, ids, report, prefix + name + "!")
            fix_manifests(new_inner, inner)
            for n in new_inner:
                if _is_manifest(n) and new_inner[n] != inner[n]:
                    report.append((prefix + name + "!" + n, sha(inner[n]), sha(new_inner[n]), 0,
                                   "manifest: digests of changed members"))
            out[name] = data if new_inner == inner else write_zip(infos, new_inner, comment)
            if out[name] != data:
                report.append((prefix + name, sha(data), sha(out[name]), 0, "nested ZIP rebuilt member-preserving"))
            continue
        new, n, _spans = sanitize(data, ids)
        out[name] = new
        if n:
            report.append((prefix + name, sha(data), sha(new), n, "identifier replaced"))
    return out


def make_public(private: bytes, ids_listed: set[bytes], complete_manifest: str = DEFAULT_COMPLETE_MANIFEST
                ) -> tuple[bytes, list, int]:
    infos, members, comment = read_zip(private)
    roots = {n.split("/", 1)[0] for n in members}
    if len(roots) != 1:
        raise SystemExit("the library ZIP must have one root folder")
    root = next(iter(roots))
    addresses = collect_ids(members, ids_listed)
    ids = identifiers(addresses)
    report: list = []
    new = sanitize_members(members, ids, report)
    fix_manifests(new, members)
    for n in new:
        if _is_manifest(n) and new[n] != members[n] and n != f"{root}/{complete_manifest}":
            report.append((n, sha(members[n]), sha(new[n]), 0, "manifest: digests of changed members"))
    if not report:
        return private, [], len(addresses)
    note = note_text(sha(private), report, root, complete_manifest)
    note_name = f"{root}/{NOTE}"
    cm = f"{root}/{complete_manifest}"
    rows = [ln for ln in new[cm].decode("utf-8").splitlines() if ln.strip()]
    rows.append(f"{sha(note)}  {NOTE}")
    new[cm] = ("\n".join(sorted(rows, key=lambda r: r.split("  ", 1)[1])) + "\n").encode("utf-8")
    zi = zipfile.ZipInfo(note_name, date_time=infos[0].date_time)
    zi.compress_type, zi.external_attr, zi.create_system = zipfile.ZIP_DEFLATED, infos[0].external_attr, \
        infos[0].create_system
    return write_zip(infos, new, comment, [(zi, note)]), report, len(addresses)


def note_text(private_sha: str, report: list, root: str, complete_manifest: str) -> bytes:
    lines = [f"# Public derivative of {root} ({VERSION})", "",
             "Owner decision 2026-12-12: the published library is a sanitized public derivative; the original "
             f"(private) archive is kept unchanged (SHA-256 {private_sha}). In the content members below every owner "
             "identifier (an e-mail address, or its local part used as an account name) was replaced by an "
             "equal-length neutral placeholder (`user000...`); nothing else changed. Nested ZIPs were rebuilt "
             "member-preserving (names, order, timestamps, attributes, compression method). Manifests list the "
             f"derivative digests of changed members; `{complete_manifest}` also lists this note. Every member not "
             "listed here is byte-identical to the original. Made and verified by `tools/make_public_fixtures.py` of "
             "the StatExplore repository.", "",
             "| member | change | original SHA-256 | derivative SHA-256 |", "|---|---|---|---|"]
    for path, a, b, n, kind in sorted(report):
        rel = path[len(root) + 1:] if path.startswith(root + "/") else path
        what = f"{kind} ({n})" if n else kind
        lines.append(f"| `{rel}` | {what} | {a} | {b} |")
    lines += ["", f"`{complete_manifest}`: regenerated (lists the derivative digests and this note)."]
    return ("\n".join(lines) + "\n").encode("utf-8")


# ------------------------------------------------------------------------------------------------- verification
class VerifyError(AssertionError):
    pass


def _check(cond: bool, msg: str) -> None:
    if not cond:
        raise VerifyError(msg)


def _same_infos(a: list[zipfile.ZipInfo], b: list[zipfile.ZipInfo], where: str) -> None:
    _check([i.filename for i in a] == [i.filename for i in b], f"{where}: member names / order differ")
    for x, y in zip(a, b):
        _check((x.date_time, x.compress_type, x.external_attr, x.create_system) ==
               (y.date_time, y.compress_type, y.external_attr, y.create_system), f"{where}: entry attributes of "
               f"{x.filename} differ")


def _manifest_diff_ok(orig: bytes, new: bytes, changed: set[str], base: str, where: str) -> None:
    a, b = orig.split(b"\n"), new.split(b"\n")
    _check(len(a) == len(b), f"{where}: line count changed")
    for la, lb in zip(a, b):
        if la == lb:
            continue
        pa, pb = la.split(b"  ", 1), lb.split(b"  ", 1)
        _check(len(pa) == len(pb) == 2 and pa[1] == pb[1], f"{where}: a line other than a digest changed")
        target = posixpath.normpath(posixpath.join(base, pa[1].decode("utf-8")))
        _check(target in changed, f"{where}: digest of an unchanged member {target} changed")


def _verify_members(orig: dict[str, bytes], new: dict[str, bytes], ids, where: str) -> set[str]:
    """Changed member names (recursively verified)."""
    _check(set(orig) == set(new), f"{where}: member set differs")
    changed = {n for n in orig if orig[n] != new[n]}
    for n in sorted(changed - {m for m in changed if _is_manifest(m)}):
        o, d = orig[n], new[n]
        if _is_zip(o):
            oi, om, oc = read_zip(o)
            ni, nm, nc = read_zip(d)
            _same_infos(oi, ni, where + n + "!")
            _check(oc == nc, f"{where}{n}: comment changed")
            _verify_members(om, nm, ids, where + n + "!")
            continue
        _check(len(o) == len(d), f"{where}{n}: length changed")
        if ids is not None:
            _s, _n, spans = sanitize(o, ids)
            _check(_s == d, f"{where}{n}: differs from the identifier-only replacement")
            diff = [i for i in range(len(o)) if o[i] != d[i]]
            _check(all(any(s <= i < e for s, e in spans) for i in diff), f"{where}{n}: change outside identifier")
    for n in sorted(m for m in changed if _is_manifest(m)):
        _manifest_diff_ok(orig[n], new[n], changed, posixpath.dirname(n), where + n)
    return changed


def _manifests_consistent(members: dict[str, bytes], where: str) -> None:
    for mname, data in members.items():
        if _is_zip(data):
            _manifests_consistent(read_zip(data)[1], where + mname + "!")
        if not _is_manifest(mname):
            continue
        base = posixpath.dirname(mname)
        for ln in data.decode("utf-8").splitlines():
            parts = ln.split("  ", 1)
            if len(parts) == 2 and re.fullmatch(r"[0-9a-f]{64}", parts[0]):
                target = posixpath.normpath(posixpath.join(base, parts[1]))
                if target in members:
                    _check(sha(members[target]) == parts[0], f"{where}{mname}: stale digest for {target}")


def _no_identifiers(members: dict[str, bytes], ids, where: str) -> None:
    for name, data in members.items():
        _check(not emails_in(name, data), f"{where}{name}: an e-mail address remains")
        for pat, _rep in ids or []:
            _check(not pat.search(data), f"{where}{name}: an identifier remains")
        if _is_zip(data):
            _no_identifiers(read_zip(data)[1], ids, where + name + "!")


def verify(private: bytes, public: bytes, ids_listed: set[bytes] | None,
           complete_manifest: str = DEFAULT_COMPLETE_MANIFEST) -> dict:
    """Raise VerifyError unless `public` is the declared derivative of `private`. With `ids_listed` None the identifier
    spans are not re-derived (structure, byte identity, manifests, note hashes and the e-mail pattern still are)."""
    pi, pm, pc = read_zip(private)
    qi, qm, qc = read_zip(public)
    root = pi[0].filename.split("/", 1)[0]
    note_name, cm = f"{root}/{NOTE}", f"{root}/{complete_manifest}"
    _check(note_name in qm and note_name not in pm, "the note member is missing")
    _same_infos(pi, [i for i in qi if i.filename != note_name], "archive")
    _check(pc == qc, "archive comment changed")
    ids = identifiers(collect_ids(pm, ids_listed)) if ids_listed is not None else None
    rest = {n: b for n, b in qm.items() if n != note_name}
    orig_cm, new_cm = pm[cm], rest[cm]
    note_line = f"{sha(qm[note_name])}  {NOTE}".encode()
    lines = new_cm.split(b"\n")
    _check(note_line in lines, "the complete manifest does not list the note")
    rest[cm] = b"\n".join(ln for ln in lines if ln != note_line)
    _no_identifiers(qm, ids, "")
    changed = _verify_members(pm, rest, ids, "")
    _manifests_consistent(qm, "")
    note = qm[note_name].decode("utf-8")
    for n in changed - {cm}:
        rel = n[len(root) + 1:]
        row = next((ln for ln in note.splitlines() if ln.startswith(f"| `{rel}` |")), None)
        _check(row is not None, f"the note does not list the changed member {rel}")
        _check(f"| {sha(pm[n])} | {sha(qm[n])} |" in row, f"the note's hashes of {rel} are wrong")
    listed = {ln.split("`")[1] for ln in note.splitlines() if ln.startswith("| `")}
    top_listed = {x for x in listed if "!" not in x}
    _check(top_listed == {n[len(root) + 1:] for n in changed - {cm}}, "the note lists members that did not change")
    _check(sha(private) in note, "the note does not name the private archive SHA-256")
    unchanged = len(pm) - len(changed)
    return {"members": len(pm), "changed": sorted(n[len(root) + 1:] for n in changed), "identical": unchanged}


# ------------------------------------------------------------------------------------------------- cli
IDS_ENV = "SX_PRIVATE_IDS"


def read_ids(path: Path | None) -> set[bytes]:
    """Private addresses: from the ids file (outside the repository) and / or the SX_PRIVATE_IDS environment variable
    (comma-separated), so the values need not be stored anywhere."""
    import os

    raw = (path.read_bytes().splitlines() if path is not None else []) + \
        [x.encode("utf-8") for x in os.environ.get(IDS_ENV, "").split(",")]
    out = set()
    for ln in raw:
        ln = ln.strip()
        if ln and not ln.startswith(b"#"):
            if not EMAIL.fullmatch(ln):
                raise SystemExit("the private ids file must hold e-mail addresses, one per line")
            out.add(ln)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("private", type=Path)
    ap.add_argument("target", type=Path, help="output folder (build) or public ZIP (--verify)")
    ap.add_argument("--private-ids", type=Path)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--complete-manifest", default=DEFAULT_COMPLETE_MANIFEST)
    a = ap.parse_args(argv)
    priv = a.private.read_bytes()
    ids = read_ids(a.private_ids)
    if a.verify:
        r = verify(priv, a.target.read_bytes(), ids or None, a.complete_manifest)
        print(f"VERIFY PASS: {r['identical']} of {r['members']} members byte-identical; changed: {r['changed']}")
        return 0
    pub, report, n_ids = make_public(priv, ids, a.complete_manifest)
    if not report:
        print(f"no identifier found ({n_ids} address(es) considered): the public archive equals the private one")
        return 0
    a.target.mkdir(parents=True, exist_ok=True)
    out = a.target / (a.private.stem + f".{VERSION}.zip")
    out.write_bytes(pub)
    out.with_name(out.name + ".sha256").write_bytes(f"{sha(pub)}  {out.name}\n".encode("utf-8"))
    r = verify(priv, pub, ids, a.complete_manifest)
    print(f"identifier forms considered: {len(identifiers(collect_ids(read_zip(priv)[1], ids)))} (not shown)")
    for path, o, d, n, kind in sorted(report):
        print(f"  {path}: {kind}{f' ({n})' if n else ''}  {o} -> {d}")
    print(f"private {a.private.name} {sha(priv)}")
    print(f"public  {out.name} {sha(pub)}")
    print(f"VERIFY PASS: {r['identical']} of {r['members']} members byte-identical")
    return 0


if __name__ == "__main__":
    sys.exit(main())
