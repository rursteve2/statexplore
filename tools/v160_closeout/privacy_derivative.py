"""Separately versioned public derivatives without the third-party user-folder identifier (INT-151-11 closeout).

    python3 -I tools/v160_closeout/privacy_derivative.py derive PARENT.zip OUT.zip --public-root NAME
            --identity-file <private.json> --ledger LEDGER.csv --report REPORT.json
    python3 -I tools/v160_closeout/privacy_derivative.py verify PARENT.zip OUT.zip --identity-file <private.json>
            --ledger LEDGER.csv --report VERIFY.json

Derivative tool version PRIVACY_DERIVATIVE_VERSION (post-build evidence tooling of the v1.6.0 closeout workstream; it is
NOT part of any application build source and never changes a published file). The parent is a PUBLISHED archive (its
bytes are only read; its SHA-256 is recorded), so every line of the ledger can be checked by anyone holding the parent.

The withheld token is read from a private JSON file (key "allowed_folders", exactly one value); it is never written to
the derivative, the ledger or the reports (each output is checked for it before it is written).

derive (recursive over nested ZIPs, any depth):
  * a member without the token is copied byte for byte (a nested ZIP none of whose members changes stays byte-identical);
  * a TEXT member (strict UTF-8, no NUL byte, token only in its raw bytes, every hit a whole token) has each occurrence
    replaced by REDACTED-USER; a JSON member must parse before and after with the same structure (strings redacted);
  * any other member carrying the token (binary, e.g. a SQLite project file; UTF-16; inside a compressed stream) is
    WITHHELD: it is left out of the derivative;
  * every hash manifest (`<sha256>  <path>` lines in a *SHA256* / *SUMS* member) of the same container that lists a
    changed member is re-issued with the new SHA-256; the line of a withheld member is removed; iterated so manifests
    listing manifests follow; a line that did not verify in the parent is kept unchanged and reported;
  * any other text member that still quotes the parent SHA-256 of a changed or withheld member is reported as a
    secondary reference (never silently rewritten);
  * ZIP entry metadata (names, dates, compression, attributes, comments) is kept;
  * the derivative root gets PRIVACY_DERIVATIVE_NOTE.txt and PRIVACY_DERIVATIVE_LEDGER.csv (every changed / withheld /
    re-issued member: container path, parent SHA-256 and size, derivative SHA-256 and size, action, count).
verify (independent re-read of both files; shares only the token scanner with derive):
  * positive control: the scanner must find the token in the parent (else the check is invalid);
  * the derivative must have 0 token hits at any depth and in any encoding / decoded stream;
  * every derivative member is byte-identical to the parent member of the same path, or listed in the ledger with its
    exact parent and derivative SHA-256; every parent member missing from the derivative is a WITHHELD ledger row;
  * every manifest line at every depth verifies, except lines that already failed in the parent (reported);
  * every ZIP member CRC is checked (testzip) at every depth.
Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import pathlib
import re
import sys
import zipfile
from pathlib import PurePosixPath

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scan_identifier import Scanner, load_token  # noqa: E402

PRIVACY_DERIVATIVE_VERSION = "1.0.0"
PLACEHOLDER = b"REDACTED-USER"
MANIFEST_LINE = re.compile(rb"^([0-9a-fA-F]{64})([ \t]+\*?)(.+?)\s*$")
LEDGER_FIELDS = ["container", "member", "action", "parent_sha256", "parent_size", "derivative_sha256",
                 "derivative_size", "occurrences", "detail"]
NOTE_NAME, LEDGER_NAME = "PRIVACY_DERIVATIVE_NOTE.txt", "PRIVACY_DERIVATIVE_LEDGER.csv"


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def is_zip(data: bytes) -> bool:
    if data[:4] != b"PK\x03\x04":
        return False
    try:
        zipfile.ZipFile(io.BytesIO(data)).close()
        return True
    except (zipfile.BadZipFile, ValueError, NotImplementedError, OSError, EOFError):
        return False


def is_manifest(name: str, data: bytes) -> bool:
    if not re.search(r"(?i)sha256|sums", PurePosixPath(name).name):
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return any(MANIFEST_LINE.match(l.lstrip(b"\xef\xbb\xbf")) for l in data.splitlines()[:50])


def manifest_entries(name: str, data: bytes, names: set[str]):
    """(line index, listed hash, listed path, resolved member or None)."""
    folder = PurePosixPath(name).parent
    for i, line in enumerate(data.splitlines(keepends=True)):
        m = MANIFEST_LINE.match(line.lstrip(b"\xef\xbb\xbf"))
        if not m:
            continue
        listed = m.group(3).decode("utf-8", "replace").strip().replace("\\", "/").removeprefix("./")
        cands = [str(folder / listed) if str(folder) != "." else listed, listed]
        member = next((c for c in cands if c in names), None)
        if member is None:   # e.g. <root>/fixtures_SHA256SUMS.txt listing files of <root>/fixtures/ by bare name
            suffix = [x for x in names if x.endswith("/" + listed) and x.startswith(str(folder) + "/")]
            member = suffix[0] if len(suffix) == 1 else None
        yield i, m.group(1).decode().lower(), listed, member


def _json_redacted(obj, pat):
    if isinstance(obj, str):
        return pat.sub(PLACEHOLDER.decode(), obj)
    if isinstance(obj, list):
        return [_json_redacted(x, pat) for x in obj]
    if isinstance(obj, dict):
        return {pat.sub(PLACEHOLDER.decode(), k): _json_redacted(v, pat) for k, v in obj.items()}
    return obj


class Deriver:
    def __init__(self, token: str):
        self.token = token
        self.tok_re = re.compile(re.escape(token.encode()), re.I)
        self.tok_str_re = re.compile(re.escape(token), re.I)
        self.ledger: list[dict] = []
        self.notes: list[str] = []

    def _hits(self, data: bytes, where: str) -> list[dict]:
        s = Scanner(self.token)
        s.leaf(data, where)
        return s.hits

    def _row(self, container, member, action, pdata, ddata, occ=0, detail=""):
        self.ledger.append({"container": container, "member": member, "action": action,
                            "parent_sha256": sha256(pdata) if pdata is not None else "-",
                            "parent_size": len(pdata) if pdata is not None else "-",
                            "derivative_sha256": sha256(ddata) if ddata is not None else "-",
                            "derivative_size": len(ddata) if ddata is not None else "-",
                            "occurrences": occ, "detail": detail})

    def leaf(self, name: str, data: bytes, where: str):
        """-> (new bytes or None when withheld, action, occurrences, detail)"""
        hits = self._hits(data, where)
        if not hits:
            return data, "unchanged", 0, ""
        occ = sum(h["count"] for h in hits)
        text_ok = all(h["layer"] == "raw" and h["encoding"] == "utf8" and h["bounded"] == h["count"] for h in hits)
        if text_ok and b"\x00" not in data:
            try:
                txt = data.decode("utf-8")
            except UnicodeDecodeError:
                txt = None
            if txt is not None:
                new = self.tok_re.sub(PLACEHOLDER, data)
                if name.lower().endswith(".json"):
                    try:
                        if json.loads(new.decode("utf-8")) != _json_redacted(json.loads(txt), self.tok_str_re):
                            raise ValueError("structure differs")
                    except ValueError as e:
                        return None, "WITHHELD", occ, f"JSON redaction not verifiable ({e})"
                if not self._hits(new, where):
                    return new, "REDACTED", occ, "text: token -> REDACTED-USER"
        why = "binary / non-UTF-8" if b"\x00" in data else "hit not a whole raw UTF-8 token"
        if any(h["layer"] != "raw" for h in hits):
            why = "hit inside a compressed stream"
        return None, "WITHHELD", occ, why

    def container(self, data: bytes, cpath: str) -> bytes | None:
        """Returns the derivative bytes of this ZIP (identical object when nothing changed)."""
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            datas = {i.filename: z.read(i) for i in infos if not i.is_dir()}
            comment = z.comment
        for i in infos:
            if self.tok_re.search(i.filename.encode("utf-8")) or self.tok_re.search(i.comment or b""):
                raise SystemExit(f"refused: token in a ZIP entry name / comment of {cpath} (not handled)")
        if self.tok_re.search(comment or b""):
            raise SystemExit(f"refused: token in the ZIP comment of {cpath} (not handled)")
        names = set(datas)
        out: dict[str, bytes | None] = {}
        acts: dict[str, tuple] = {}
        for n, d in datas.items():
            where = f"{cpath}!{n}"
            if is_zip(d):
                new = self.container(d, where)
                out[n] = new
                if new is not d:
                    acts[n] = ("REBUILT_NESTED_ZIP", 0, "nested members changed / withheld")
                continue
            new, action, occ, detail = self.leaf(n, d, where)
            out[n] = new
            if action != "unchanged":
                acts[n] = (action, occ, detail)
        changed = {n for n in datas if out[n] is not datas[n]}
        if not changed:
            return data
        # manifests of this container (line lists kept aligned with the parent's lines across iterations)
        mlines: dict[str, list[bytes]] = {}
        for _ in range(10):
            again = False
            for n in datas:
                cur = out[n]
                if cur is None or not is_manifest(n, datas[n]):
                    continue
                lines = mlines.setdefault(n, cur.splitlines(keepends=True))
                if len(lines) != len(datas[n].splitlines(keepends=True)):
                    raise SystemExit(f"refused: {cpath}!{n}: manifest line count changed by redaction")
                drop, touched = set(), False
                for i, listed_hash, listed, member in manifest_entries(n, datas[n], names):
                    if member is None or member not in changed:
                        continue
                    if sha256(datas[member]) != listed_hash:
                        self.notes.append(f"{cpath}!{n}: line for {listed} did not verify in the parent (kept)")
                        continue
                    if out[member] is None:
                        drop.add(i)
                        continue
                    if not lines[i]:
                        continue
                    now = sha256(out[member]).encode()
                    if now not in lines[i].lower():
                        # v1.6.1 freeze: a line re-issued in an earlier pass already carries an intermediate hash of
                        # the same member (manifest chains such as the F161 runner's RUNNER_SHA256SUMS_F161 -> _F160 ->
                        # SHA256SUMS): replace the line's own hash field, never search for the parent hash only
                        pos = lines[i].lower().find(listed_hash.encode())
                        if pos < 0:
                            m = re.match(rb"\s*([0-9a-fA-F]{64})(?![0-9a-fA-F])", lines[i])
                            if m is None:
                                raise SystemExit(f"refused: {cpath}!{n}: no hash field in the line for {listed}")
                            pos = m.start(1)
                        lines[i] = lines[i][:pos] + now + lines[i][pos + 64:]
                        touched = True
                for k in drop:
                    if lines[k]:
                        lines[k] = b""
                        touched = True
                if touched:
                    new = b"".join(lines)
                    if new != cur:
                        out[n] = new
                        changed.add(n)
                        again = True
            if not again:
                break
        for n in datas:   # ledger rows from the final bytes (a redacted manifest may be re-issued afterwards)
            if n in acts:
                a, occ, det = acts[n]
                if a == "REDACTED" and out[n] is not None and is_manifest(n, datas[n]) and \
                        out[n] != self.tok_re.sub(PLACEHOLDER, datas[n]):
                    det += "; manifest lines re-issued"
                self._row(cpath, n, a, datas[n], out[n], occ, det)
            elif n in changed:
                self._row(cpath, n, "REISSUED_MANIFEST", datas[n], out[n], 0,
                          "lines of changed members re-hashed; lines of withheld members removed")
        # secondary references: parent hashes of changed members still quoted elsewhere in this container
        for n in changed:
            oh = sha256(datas[n]).encode()
            for m, cur in out.items():
                if cur is not None and m != n and not is_zip(cur) and oh in cur.lower():
                    self.notes.append(f"{cpath}!{m}: still quotes the parent SHA-256 of {n} "
                                      f"({'withheld' if out[n] is None else 'changed'}; secondary reference)")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zo:
            for info in infos:
                if not info.is_dir() and out[info.filename] is None:
                    continue
                zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                zi.compress_type = info.compress_type
                zi.external_attr = info.external_attr
                zi.create_system = info.create_system
                zi.comment = info.comment
                zo.writestr(zi, b"" if info.is_dir() else out[info.filename])
            zo.comment = comment
        return buf.getvalue()


def render_ledger(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, LEDGER_FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def derive(parent: pathlib.Path, out: pathlib.Path, root: str, token: str, ledger_p, report_p) -> dict:
    raw = parent.read_bytes()
    psha = sha256(raw)
    d = Deriver(token)
    new = d.container(raw, parent.name)
    if new is raw:
        raise SystemExit(f"{parent.name}: no member carries the token; no derivative needed")
    led = render_ledger(d.ledger)
    note = (f"Privacy derivative of {parent.name} (SHA-256 {psha}).\n"
            f"Tool: tools/v160_closeout/privacy_derivative.py {PRIVACY_DERIVATIVE_VERSION} (post-build evidence tooling, "
            "not application build source).\n"
            "A third-party user-folder identifier was removed: text members redacted to REDACTED-USER, binary members "
            "that carry it withheld; manifests listing them re-issued (withheld lines removed). The parent archive is "
            "unchanged and stays published; its bytes are the authority for every unchanged member.\n"
            f"{LEDGER_NAME} lists every changed, withheld and re-issued member with both SHA-256 values.\n"
            f"Members withheld: {sum(r['action'] == 'WITHHELD' for r in d.ledger)}; redacted: "
            f"{sum(r['action'] == 'REDACTED' for r in d.ledger)}; manifests re-issued: "
            f"{sum(r['action'] == 'REISSUED_MANIFEST' for r in d.ledger)}; nested ZIPs rebuilt: "
            f"{sum(r['action'] == 'REBUILT_NESTED_ZIP' for r in d.ledger)}.\n"
            "These two files are not listed in the parent's SHA256SUMS (added by the derivative).\n"
            f"Secondary references ({len(d.notes)}): text members kept byte-identical (historical ledgers, run logs, "
            "preflight records) that still quote a parent SHA-256 of a changed or withheld member; the ledger maps "
            "each such hash to the derivative member. Notes of this run:\n"
            + "".join(f"  - {n}\n" for n in d.notes))
    buf = io.BytesIO(new)
    with zipfile.ZipFile(buf, "a") as z:
        for nm, body in ((NOTE_NAME, note), (LEDGER_NAME, led)):
            zi = zipfile.ZipInfo(f"{root}/{nm}", date_time=(2026, 12, 14, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, body.encode("utf-8"))
    final = buf.getvalue()
    for text in (led, note, "\n".join(d.notes)):
        if re.search(re.escape(token), text, re.I):
            raise SystemExit("refused: an output would contain the token")
    out.write_bytes(final)
    if sha256(parent.read_bytes()) != psha:
        raise SystemExit("parent changed during the run")
    pathlib.Path(ledger_p).write_text(led, encoding="utf-8", newline="")
    rep = {"tool": "tools/v160_closeout/privacy_derivative.py", "version": PRIVACY_DERIVATIVE_VERSION,
           "parent": parent.name, "parent_sha256": psha, "derivative": out.name, "derivative_sha256": sha256(final),
           "derivative_size": len(final),
           "counts": {a: sum(r["action"] == a for r in d.ledger) for a in
                      ("WITHHELD", "REDACTED", "REISSUED_MANIFEST", "REBUILT_NESTED_ZIP")},
           "notes": d.notes}
    pathlib.Path(report_p).write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


# ---- verify ---------------------------------------------------------------------------------------------------------
def _walk(data: bytes, cpath: str, acc: dict, bad: list):
    """path -> bytes for every leaf and nested container; CRC check at every depth."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        t = z.testzip()
        if t:
            bad.append(f"{cpath}!{t}: CRC error")
        for i in z.infolist():
            if i.is_dir():
                continue
            b = z.read(i)
            p = f"{cpath}!{i.filename}"
            acc[p] = b
            if is_zip(b):
                _walk(b, p, acc, bad)


def _manifest_failures(members: dict) -> set[str]:
    by_container: dict[str, dict] = {}
    for p, b in members.items():
        c, _, n = p.rpartition("!")
        by_container.setdefault(c, {})[n] = b
    fails = set()
    for c, ms in by_container.items():
        names = set(ms)
        for n, b in ms.items():
            if not is_manifest(n, b):
                continue
            for _i, h, listed, member in manifest_entries(n, b, names):
                if member is None:
                    fails.add(f"{c}!{n} -> {listed}: missing")
                elif sha256(ms[member]) != h:
                    fails.add(f"{c}!{n} -> {listed}: hash mismatch")
    return fails


def verify(parent: pathlib.Path, deriv: pathlib.Path, token: str, ledger_p, report_p) -> dict:
    rep: dict = {"tool_version": PRIVACY_DERIVATIVE_VERSION, "parent": parent.name, "derivative": deriv.name,
                 "parent_sha256": sha256(parent.read_bytes()), "derivative_sha256": sha256(deriv.read_bytes()),
                 "problems": []}
    pos = Scanner(token)
    pos.scan_path(parent)
    rep["positive_control_parent_hit_members"] = len({h["member"] for h in pos.hits})
    if not pos.hits:
        rep["problems"].append("positive control failed: no token in the parent (scan invalid)")
    neg = Scanner(token)
    neg.scan_path(deriv)
    rep["derivative_hit_members"] = len({h["member"] for h in neg.hits})
    rep["derivative_counts"] = neg.counts
    if neg.hits:
        rep["problems"].append(f"derivative still carries the token in {rep['derivative_hit_members']} member(s)")
    P, D, bad = {}, {}, []
    pr, dr = parent.read_bytes(), deriv.read_bytes()
    _walk(pr, "", P, bad)
    _walk(dr, "", D, bad)
    rep["problems"] += bad
    with open(ledger_p, encoding="utf-8", newline="") as f:
        led = list(csv.DictReader(f))
    lmap = {}
    for r in led:
        c = r["container"].split("!", 1)[1] if "!" in r["container"] else ""
        lmap[(("!" + c) if c else "") + "!" + r["member"]] = r
    added = {p for p in D if p not in P}
    root_added = {p for p in added if p.count("!") == 1 and p.rsplit("/", 1)[-1] in (NOTE_NAME, LEDGER_NAME)}
    if added - root_added:
        rep["problems"].append(f"members added that are not in the parent: {sorted(added - root_added)[:5]}")
    for p, b in P.items():
        if p in D:
            if D[p] == b:
                continue
            r = lmap.get(p)
            if not r or r["parent_sha256"] != sha256(b) or r["derivative_sha256"] != sha256(D[p]):
                rep["problems"].append(f"{p}: changed without an exact ledger row")
        else:
            parent_withheld = any(p.startswith(q + "!") for q in P if q not in D and lmap.get(q, {}).get("action") ==
                                  "WITHHELD")
            r = lmap.get(p)
            if not parent_withheld and (not r or r["action"] != "WITHHELD" or r["parent_sha256"] != sha256(b)):
                rep["problems"].append(f"{p}: missing without a WITHHELD ledger row")
    for p, r in lmap.items():
        if r["action"] != "WITHHELD" and (p not in D or sha256(D[p]) != r["derivative_sha256"]):
            rep["problems"].append(f"{p}: ledger derivative SHA-256 does not match")
    pf, df = _manifest_failures(P), _manifest_failures(D)
    rep["parent_manifest_failures"] = len(pf)
    rep["derivative_manifest_failures"] = len(df)
    rep["new_manifest_failures"] = sorted(df - pf)
    if df - pf:
        rep["problems"].append(f"{len(df - pf)} manifest line(s) fail in the derivative but not in the parent")
    rep["withheld"] = sum(r["action"] == "WITHHELD" for r in led)
    rep["redacted"] = sum(r["action"] == "REDACTED" for r in led)
    rep["verdict"] = "VERIFIED" if not rep["problems"] else "FAILED"
    text = json.dumps(rep, indent=1)
    if re.search(re.escape(token), text, re.I):
        raise SystemExit("refused: the verify report would contain the token")
    pathlib.Path(report_p).write_text(text, encoding="utf-8")
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("derive")
    a1.add_argument("parent")
    a1.add_argument("out")
    a1.add_argument("--public-root", required=True, help="top folder inside the archive for the note / ledger")
    a2 = sub.add_parser("verify")
    a2.add_argument("parent")
    a2.add_argument("out")
    for s in (a1, a2):
        s.add_argument("--identity-file", required=True)
        s.add_argument("--key", default="allowed_folders")
        s.add_argument("--ledger", required=True)
        s.add_argument("--report", required=True)
    a = ap.parse_args(argv)
    token = load_token(a.identity_file, a.key)
    if a.cmd == "derive":
        rep = derive(pathlib.Path(a.parent), pathlib.Path(a.out), a.public_root, token, a.ledger, a.report)
        print(json.dumps({k: rep[k] for k in ("derivative", "derivative_sha256", "counts")}))
        print(f"notes: {len(rep['notes'])}")
        return 0
    rep = verify(pathlib.Path(a.parent), pathlib.Path(a.out), token, a.ledger, a.report)
    print(json.dumps({k: rep[k] for k in ("derivative", "verdict", "positive_control_parent_hit_members",
                                           "derivative_hit_members", "withheld", "redacted",
                                           "parent_manifest_failures", "derivative_manifest_failures")}))
    for p in rep["problems"][:20]:
        print("PROBLEM:", p)
    return 0 if rep["verdict"] == "VERIFIED" else 1


if __name__ == "__main__":
    sys.exit(main())
