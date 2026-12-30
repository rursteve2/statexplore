"""Original-to-public crosswalk of redacted evidence files (A180-03, v1.8.1).

Records cite the SHA-256 of the private original; the public Evidence ZIP holds its redacted derivative. For every
pair this tool proves the relation and writes one CSV row. It only reads the evidence.

    python -I tools/release/evidence_crosswalk.py --out CROSSWALK.csv --cite TRACKER.csv [--cite REGISTER.csv]
           [--identity-file PRIVATE.json --sanitizer] --pair ORIGINAL PUBLIC [--pair ORIGINAL PUBLIC ...]

ORIGINAL and PUBLIC are file paths; `archive.zip!member` (any depth) names a member of an archive.

Two independent proofs:
 1. alignment (needs no identity value): the public bytes are the original bytes with whole tokens replaced by
    REDACTED-USER / -COMPUTER / -EMAIL / -SID / -ORG and nothing else. In a ZIP every member is checked, and a hash
    manifest line may also change from the hash of the original member to the hash of the public member.
 2. --sanitizer: tools/sanitize_evidence_v151.py applied to the original gives the public bytes exactly.
JUnit files (also inside a ZIP) must have the same test ids, in the same order, with the same outcomes.

Exit status 0 only when every pair holds; 1 when anything else differs; 2 for unusable input. A replaced value is never
printed or written: a row names only the class of the field (for example `testsuite@hostname`) and the count.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOKEN = re.compile(rb"REDACTED-(?:USER|COMPUTER|EMAIL|SID|ORG)")
# what one token may stand for: a single name without quotes, markup, separators or a line end
MAX_NAME = 80
NAME = re.compile(rb"[^\\/\"'<>\r\n\t=,;:|]{1,80}")
HASH = re.compile(rb"\b[0-9a-f]{64}\b")
FIELDS = ["original_sha256", "original_size", "public_sha256", "public_size", "public_path", "transformation",
          "redaction_classes", "tests", "passed", "failed", "errors", "skipped", "same_ids", "same_outcomes",
          "only_redacted_fields_differ", "sanitizer_reproduces_public", "cited_by"]
sha = lambda b: hashlib.sha256(b).hexdigest()


class Differs(Exception):
    """Something other than a redacted field differs."""


def load(spec: str) -> bytes:
    path, *members = spec.split("!")
    data = Path(path).read_bytes()
    for m in members:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            data = z.read(m)
    return data


def align(orig: bytes, pub: bytes) -> list[bytes]:
    """The tokens that were put in, in order (b"" for a token the original already had). One pass: the text after a
    token must follow in the original within MAX_NAME bytes, and the replaced bytes must look like one name."""
    tokens, pieces = TOKEN.findall(pub), TOKEN.split(pub)
    if not orig.startswith(pieces[0]):
        raise Differs("bytes outside the redaction tokens differ")
    pos, out = len(pieces[0]), []
    for i, (token, piece) in enumerate(zip(tokens, pieces[1:])):
        if i == len(tokens) - 1:
            end = len(orig) - len(piece) if orig.endswith(piece) else -1
        else:       # the next token stands for something else than its own text: search only for the text up to it
            end = orig.find(piece, pos + 1, pos + MAX_NAME + len(piece)) if piece else -1
        old = orig[pos:end] if end > pos else b""
        if not NAME.fullmatch(old):
            raise Differs("bytes outside the redaction tokens differ")
        out.append(b"" if old == token else token)
        pos = end + len(piece)
    if pos != len(orig):
        raise Differs("bytes outside the redaction tokens differ")
    return out


def field_classes(pub: bytes, put_in: list[bytes], xml: bool) -> Counter:
    """Where the tokens stand: `element@attribute` or `element text` in XML, otherwise `text`."""
    c = Counter()
    for m, t in zip(TOKEN.finditer(pub), put_in):
        if not t:
            continue
        where = "text"
        if xml:
            lt = pub.rfind(b"<", 0, m.start())
            tag = re.compile(rb"<([\w.:-]+)").match(pub, lt)
            inside = pub[lt:m.start()]
            if tag and inside.count(b'"') % 2:                   # an open attribute value
                att = re.search(rb"([\w.:-]+)=$", inside[:inside.rfind(b'"')][-80:])
                where = f"{tag[1].decode()}@{att[1].decode() if att else '?'}"
            elif tag:
                where = f"{tag[1].decode()} text"
        c[f"{where} {t.decode()}"] += 1
    return c


def outcomes(data: bytes) -> list[tuple[str, str]] | None:
    root = ET.fromstring(data)
    if root.tag not in ("testsuites", "testsuite"):
        return None
    out = []
    for tc in root.iter("testcase"):
        tags = {ch.tag for ch in tc}
        out.append((f"{tc.get('classname')}::{tc.get('name')}",
                    next((o for t, o in (("error", "errors"), ("failure", "failed"), ("skipped", "skipped")) if t in tags),
                         "passed")))
    return out


def is_zip(b: bytes) -> bool:
    return b[:4] == b"PK\x03\x04"


def compare(name: str, orig: bytes, pub: bytes, hashes: dict | None = None):
    """(classes, outcomes of the original, outcomes of the public file, members changed); raises Differs."""
    if is_zip(orig) and is_zip(pub):
        with zipfile.ZipFile(io.BytesIO(orig)) as a, zipfile.ZipFile(io.BytesIO(pub)) as b:
            an, bn = a.infolist(), b.infolist()
            if len(an) != len(bn):
                raise Differs("number of members differs")
            pairs = [(i.filename, a.read(i), j.filename, b.read(j)) for i, j in zip(an, bn)]
        new_hash = {sha(o).encode(): sha(p).encode() for _, o, _, p in pairs if o != p}
        classes, ro, rp, changed = Counter(), [], [], 0
        for n, o, pn, p in pairs:
            if n != pn:
                align(n.encode(), pn.encode())
                classes["member name"] += 1
            try:
                c, x, y, k = compare(n, o, p, new_hash)
            except Differs as e:
                raise Differs(f"{pn}: {e}") from None
            classes += c
            ro += x or []
            rp += y or []
            changed += (o != p) if not is_zip(o) else k
        return classes, ro, rp, changed
    xml = name.lower().endswith(".xml")
    classes, src = Counter(), orig
    if orig != pub:
        if hashes and re.search(r"(?i)sha256|sums", name.rsplit("/", 1)[-1]):
            n = sum(h in hashes for h in HASH.findall(orig))
            src = HASH.sub(lambda m: hashes.get(m[0], m[0]), orig)
            classes["manifest hash re-issued"] += n
        classes += field_classes(pub, align(src, pub), xml)
    ro, rp = (outcomes(orig), outcomes(pub)) if xml else (None, None)
    return classes, ro, rp, int(orig != pub)


def sanitizer(identity_file: str | None):
    spec = importlib.util.spec_from_file_location("sx_sanitize_evidence", REPO / "tools" / "sanitize_evidence_v151.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    ident = mod.Identity.load(identity_file=identity_file)
    return mod, mod.Redactor(ident), mod.Scanner(ident)


def citing(files: list[str], digest: str) -> str:
    out = []
    for f in files:
        with open(f, newline="", encoding="utf-8") as fh:
            ids = [r[0] for r in csv.reader(fh) if any(digest in cell for cell in r)]
        if ids:
            out.append(f"{Path(f).name}: {' '.join(ids)}")
    return "; ".join(out)


def crosswalk(orig_spec: str, pub_spec: str, cite: list[str], san=None) -> tuple[dict, str]:
    """(row, problem or "")."""
    o, p = load(orig_spec), load(pub_spec)
    name = pub_spec.replace("\\", "/").rsplit("/", 1)[-1]
    row = {"original_sha256": sha(o), "original_size": len(o), "public_sha256": sha(p), "public_size": len(p),
           "public_path": (Path(pub_spec.split("!")[0].replace("\\", "/")).name + "!" + pub_spec.split("!", 1)[1])
           if "!" in pub_spec else name, "cited_by": citing(cite, sha(o))}
    problem = ""
    try:
        classes, ro, rp, changed = compare(name, o, p)
        row["only_redacted_fields_differ"] = "yes"
        row["transformation"] = "none" if o == p else \
            f"redacted members in ZIP ({changed} changed)" if is_zip(o) else "identity tokens replaced"
        row["redaction_classes"] = "; ".join(f"{k}={v}" for k, v in sorted(classes.items()))
        if ro or rp:
            n = Counter(x for _, x in rp)
            row.update(tests=len(rp), **{k: n[k] for k in ("passed", "failed", "errors", "skipped")})
            row["same_ids"] = "yes" if [x for x, _ in ro] == [x for x, _ in rp] else "NO"
            row["same_outcomes"] = "yes" if ro == rp else "NO"
            if ro != rp:
                problem = "test ids or outcomes differ"
    except (Differs, ET.ParseError) as e:
        row["only_redacted_fields_differ"], problem = "NO", str(e)
    if san:
        mod, red, scanner = san
        try:
            new = mod.sanitize_member(name, o, red, scanner, "crosswalk", mod.Result())[0]
        except mod.Refused as e:
            new, problem = b"", problem or f"sanitizer refused the original ({e.rid})"
        row["sanitizer_reproduces_public"] = "yes" if new == p else "NO"
        if new != p:
            problem = problem or "the sanitizer output is not the public file"
    return row, problem


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pair", nargs=2, action="append", required=True, metavar=("ORIGINAL", "PUBLIC"))
    ap.add_argument("--cite", action="append", default=[], help="CSV record; the first column names the citing row")
    ap.add_argument("--out")
    ap.add_argument("--identity-file")
    ap.add_argument("--sanitizer", action="store_true", help="also reproduce the public bytes with the sanitizer")
    a = ap.parse_args(argv)
    try:
        san = sanitizer(a.identity_file) if a.sanitizer else None
        done = [crosswalk(o, p, a.cite, san) for o, p in a.pair]
    except (OSError, KeyError, zipfile.BadZipFile) as e:
        print(f"UNUSABLE INPUT: {type(e).__name__}")        # no path: it can carry an identity
        return 2
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, FIELDS, lineterminator="\n", restval="")
    w.writeheader()
    w.writerows(r for r, _ in done)
    if san and san[2].hits(buf.getvalue().encode("utf-8"), "crosswalk"):
        print("REFUSED: the crosswalk itself would carry an identity; nothing written")
        return 2
    if a.out:
        Path(a.out).write_text(buf.getvalue(), encoding="utf-8", newline="")
    for r, problem in done:
        print(f"{'DIFFERS' if problem else 'ok'} {r['original_sha256'][:12]} -> {r['public_sha256'][:12]} {r['public_path']}"
              f" tests {r.get('tests', '-')} [{r.get('redaction_classes', '')}] {problem}")
    return 1 if any(p for _, p in done) else 0


if __name__ == "__main__":
    sys.exit(main())
