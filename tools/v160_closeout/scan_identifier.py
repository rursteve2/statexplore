"""Recursive privacy scan for one withheld identifier token (INT-151-11 closeout, v1.6.0).

    python3 -I tools/v160_closeout/scan_identifier.py --identity-file <private.json> [--key allowed_folders]
                                                      --out <report.json> <archive-or-file> ...
    python3 -I tools/v160_closeout/scan_identifier.py --self-test

The token is NEVER taken from this repository: it is read from a private JSON file kept outside the repository
(default key "allowed_folders", the third-party user-folder identifier of the public Test50 fixture project). The
report never contains the token: hits are reported by member path, member SHA-256, encoding and count; the optional
context excerpts replace the token by <ID>.

What is searched, per leaf member (ZIP members are opened recursively, nested ZIPs at any depth, members addressed as
outer!inner!leaf):
- the raw bytes, case-insensitive, as UTF-8 / Latin-1 bytes and as UTF-16-LE / UTF-16-BE;
- every zlib / raw-deflate / gzip / bz2 / xz stream found in the member (PDF / PNG / SVGZ / gzip payloads), decompressed
  (bounded) and searched the same way.
Members compressed with codecs the standard library cannot open (snappy / zstd / brotli, e.g. inside Parquet pages)
are counted as `opaque_compressed_candidates` when their magic is recognised; the report states this verification
limit. Standard library only (run with `python3 -I`).
"""
from __future__ import annotations

import argparse
import bz2
import hashlib
import io
import json
import lzma
import pathlib
import re
import sys
import zipfile
import zlib

SCANNER_VERSION = "1.0.0"
MAX_INFLATE = 64 * 1024 * 1024
ZLIB_HEADS = (b"\x78\x01", b"\x78\x5e", b"\x78\x9c", b"\x78\xda")


def _patterns(token: str) -> dict[str, re.Pattern]:
    t = token.encode("ascii")
    ci = b"".join(b"[" + bytes([c]).lower() + bytes([c]).upper() + b"]" if chr(c).isalpha() else re.escape(bytes([c]))
                  for c in t)
    u16le = b"".join(b"[" + bytes([c]).lower() + bytes([c]).upper() + b"]\x00" if chr(c).isalpha()
                     else re.escape(bytes([c])) + b"\x00" for c in t)
    u16be = b"".join(b"\x00[" + bytes([c]).lower() + bytes([c]).upper() + b"]" if chr(c).isalpha()
                     else b"\x00" + re.escape(bytes([c])) for c in t)
    return {"utf8": re.compile(ci), "utf16le": re.compile(u16le), "utf16be": re.compile(u16be)}


def _bounded(data: bytes, m: re.Match, step: int) -> bool:
    """True when the hit is not glued to an ASCII letter / digit on either side (a whole token, e.g. a folder name)."""
    def alnum(b: bytes) -> bool:
        return len(b) == 1 and (chr(b[0]).isalnum())
    s, e = m.start(), m.end()
    if step == 1:
        before, after = data[s - 1:s] if s else b"", data[e:e + 1]
    else:   # utf-16: take the significant byte of the neighbouring code unit
        before = data[s - 2:s] if s >= 2 else b""
        after = data[e:e + 2]
        before = bytes([max(before)]) if len(before) == 2 and min(before) == 0 else b""
        after = bytes([max(after)]) if len(after) == 2 and min(after) == 0 else b""
    return not alnum(before) and not alnum(after)


def _streams(data: bytes):
    """Yield (kind, offset, decompressed) for decodable compressed streams inside a member."""
    if data[:2] == b"\x1f\x8b":
        try:
            d = zlib.decompressobj(31)
            yield "gzip", 0, d.decompress(data, MAX_INFLATE)
        except zlib.error:
            pass
    if data[:3] == b"BZh":
        try:
            yield "bz2", 0, bz2.decompress(data)[:MAX_INFLATE]
        except (OSError, ValueError):
            pass
    if data[:6] == b"\xfd7zXZ\x00":
        try:
            yield "xz", 0, lzma.decompress(data)[:MAX_INFLATE]
        except lzma.LZMAError:
            pass
    for head in ZLIB_HEADS:
        start = 0
        while True:
            i = data.find(head, start)
            if i < 0:
                break
            start = i + 1
            try:
                d = zlib.decompressobj()
                out = d.decompress(data[i:i + MAX_INFLATE], MAX_INFLATE)
                if len(out) >= 8 and (d.eof or len(out) >= 1024):
                    yield "zlib", i, out
            except zlib.error:
                continue


OPAQUE_MAGIC = {b"PAR1": "parquet", b"\x28\xb5\x2f\xfd": "zstd"}


class Scanner:
    def __init__(self, token: str, context: bool = False):
        if not re.fullmatch(r"[A-Za-z0-9._-]{3,64}", token):
            raise SystemExit("token: 3 - 64 letters / digits / . _ - expected")
        self.token = token
        self.pats = _patterns(token)
        self.context = context
        self.hits: list[dict] = []
        self.counts = {"archives": 0, "zip_containers": 0, "leaf_members": 0, "decoded_streams": 0,
                       "opaque_compressed_candidates": 0, "bytes_scanned": 0}

    def _mask(self, text: str) -> str:
        return re.sub(re.escape(self.token), "<ID>", text, flags=re.I)

    def _search(self, data: bytes, where: str, member_sha: str, layer: str) -> None:
        for enc, pat in self.pats.items():
            ms = list(pat.finditer(data))
            if not ms:
                continue
            step = 1 if enc == "utf8" else 2
            row = {"member": self._mask(where), "member_sha256": member_sha, "layer": layer, "encoding": enc, "count": len(ms),
                   "bounded": sum(_bounded(data, m, step) for m in ms)}
            if self.context:
                ctx = []
                for m in ms[:5]:
                    raw = data[max(0, m.start() - 40 * step):m.end() + 40 * step]
                    txt = raw.decode("utf-16-le" if enc == "utf16le" else "utf-16-be" if enc == "utf16be"
                                     else "latin-1", errors="replace")
                    ctx.append(self._mask(txt).encode("ascii", "backslashreplace").decode())
                row["context_masked"] = ctx
            self.hits.append(row)

    def leaf(self, data: bytes, where: str) -> None:
        self.counts["leaf_members"] += 1
        self.counts["bytes_scanned"] += len(data)
        sha = hashlib.sha256(data).hexdigest()
        self._search(data, where, sha, "raw")
        if data[:4] in OPAQUE_MAGIC:
            self.counts["opaque_compressed_candidates"] += 1
        for kind, off, out in _streams(data):
            self.counts["decoded_streams"] += 1
            self._search(out, where, sha, f"{kind}@{off}")

    def container(self, data: bytes, where: str) -> None:
        self.counts["zip_containers"] += 1
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if z.comment:
                self._search(z.comment, where + "!<zip-comment>", "-", "raw")
            for info in z.infolist():
                if info.is_dir():
                    self._search(info.filename.encode("utf-8"), f"{where}!{info.filename}<name>", "-", "raw")
                    continue
                self._search(info.filename.encode("utf-8"), f"{where}!{info.filename}<name>", "-", "raw")
                if info.comment:
                    self._search(info.comment, f"{where}!{info.filename}<comment>", "-", "raw")
                body = z.read(info)
                self.dispatch(body, f"{where}!{info.filename}")

    def dispatch(self, data: bytes, where: str) -> None:
        if data[:4] == b"PK\x03\x04" or (data[:4] == b"PK\x05\x06" and len(data) == 22):
            try:
                self.container(data, where)
                return
            except zipfile.BadZipFile:
                pass
        self.leaf(data, where)

    def scan_path(self, p: pathlib.Path, label: str | None = None) -> None:
        self.counts["archives"] += 1
        self.dispatch(p.read_bytes(), label or p.name)


def load_token(identity_file: str, key: str) -> str:
    data = json.loads(pathlib.Path(identity_file).read_text(encoding="utf-8"))
    vals = data.get(key) or []
    if len(vals) != 1:
        raise SystemExit(f"identity file: exactly one value expected under {key!r} (got {len(vals)})")
    return str(vals[0])


def self_test() -> int:
    """Positive and negative controls with a synthetic token (no private data involved)."""
    tok = "Zqxwv"
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("a.txt", "C:\\Users\\zqXWV\\Desktop\\x.csv")
        z.writestr("b.bin", "C:\\Users\\ZQXWV\\y".encode("utf-16-le"))
        z.writestr("c.pdf", b"%PDF " + zlib.compress(b"/Users/zqxwv/z"))
        z.writestr("d.txt", "nothing here")
    outer = io.BytesIO()
    with zipfile.ZipFile(outer, "w", zipfile.ZIP_STORED) as z:
        z.writestr("nested/inner.zip", inner.getvalue())
        z.writestr("glued.txt", "AZqxwvB")
        z.writestr("clean.txt", "Zqxw v")
    s = Scanner(tok)
    s.dispatch(outer.getvalue(), "outer.zip")
    got = {(h["member"], h["encoding"], h["layer"].split("@")[0], h["bounded"]) for h in s.hits}
    want = {("outer.zip!nested/inner.zip!a.txt", "utf8", "raw", 1),
            ("outer.zip!nested/inner.zip!b.bin", "utf16le", "raw", 1),
            ("outer.zip!nested/inner.zip!b.bin", "utf16be", "raw", 1),   # LE text read one byte shifted
            ("outer.zip!nested/inner.zip!c.pdf", "utf8", "zlib", 1),
            ("outer.zip!glued.txt", "utf8", "raw", 0)}
    ok = got == want
    clean = io.BytesIO()
    with zipfile.ZipFile(clean, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("n/inner.zip", inner.getvalue().replace(b"PK", b"PK"))   # nested ZIP kept
        z.writestr("a.txt", "C:\\Users\\someone\\x.csv")
        z.writestr("c.pdf", b"%PDF " + zlib.compress(b"/Users/other/z"))
    neg = Scanner("Qqqqj")
    neg.dispatch(clean.getvalue(), "neg")
    ok = ok and not neg.hits and neg.counts["decoded_streams"] >= 1
    print(json.dumps({"self_test": "PASS" if ok else "FAIL", "got": sorted(map(list, got))}, indent=1))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--identity-file")
    ap.add_argument("--key", default="allowed_folders")
    ap.add_argument("--out")
    ap.add_argument("--context", action="store_true", help="add masked context excerpts (keep the report private)")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not (a.identity_file and a.out and a.paths):
        ap.error("--identity-file, --out and at least one path are required")
    token = load_token(a.identity_file, a.key)
    report = {"scanner": "tools/v160_closeout/scan_identifier.py", "scanner_version": SCANNER_VERSION,
              "token": "third-party user-folder identifier (withheld; private identity file key " + a.key + ")",
              "archives": []}
    for p in a.paths:
        path = pathlib.Path(p)
        s = Scanner(token, a.context)
        s.scan_path(path)
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        report["archives"].append({"archive": path.name, "sha256": sha, "size": path.stat().st_size, **s.counts,
                                   "hit_members": sorted({h["member"] for h in s.hits}), "hits": s.hits})
        print(f"{path.name}: {len({h['member'] for h in s.hits})} member(s) with hits; "
              f"{s.counts['leaf_members']} leaves, {s.counts['zip_containers']} zips, "
              f"{s.counts['opaque_compressed_candidates']} opaque")
    text = json.dumps(report, indent=1)
    if re.search(re.escape(token), text, re.I):
        raise SystemExit("report refused: it would contain the token")
    pathlib.Path(a.out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
