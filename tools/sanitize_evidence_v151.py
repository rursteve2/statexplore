"""Format-aware public derivatives of qualification evidence archives (SX150-EVD-001, v1.5.1).

The v1.5.0 release packager replaced the builder's identity inside text members by `<host>` / `<user>` (not valid in
XML text or attribute values) and re-compressed every nested ZIP, without re-issuing the member manifests: 27 XML files
of the public Q1/Q2 archives no longer parsed and 39 manifest lines no longer verified. This tool replaces that step.

    python -I tools/sanitize_evidence_v151.py sanitize ORIGINAL.zip PUBLIC.zip --ledger LEDGER.csv [--report R.json]
    python -I tools/sanitize_evidence_v151.py verify ARCHIVE.zip [--report R.json]
    python -I tools/sanitize_evidence_v151.py counts ARCHIVE.zip [--glob PATTERN]
    python -I tools/sanitize_evidence_v151.py compare ORIGINAL.zip PUBLIC.zip --ledger LEDGER.csv

Identity values are never hard-coded, printed or written: they are read from the environment of the account whose
evidence it is (USERNAME / COMPUTERNAME / USERPROFILE, as packaging/build.py does) plus an optional private JSON file
(`--identity-file`, keys "users", "computers", "emails" and "allowed_folders"; keep it outside the repository).
"allowed_folders" names extra user folders that are public evidence content (e.g. the folder inside a public fixture
project); such names are never written in this repository.

sanitize
  * A member that carries no identity is copied unchanged (transform `identity`); a nested ZIP none of whose members
    changes is copied byte for byte, so manifests that list it still verify.
  * Identity occurrences become XML/JSON/CSV-neutral tokens REDACTED-USER / REDACTED-COMPUTER / REDACTED-EMAIL
    (letters and '-' only); the user name also in its 8.3 short form (STEM~n), Windows account SIDs become
    REDACTED-SID and the organisation of an `OneDrive - <organisation>` folder becomes REDACTED-ORG. The replacement is made in the raw bytes (encoding, BOM, line endings and every other byte
    are kept), and is then verified format-aware: the original and the derivative are both parsed (XML: ElementTree;
    JSON; JSON Lines; CSV/TSV with csv strict mode) and the derivative must equal the original with the same
    redaction applied to every parsed string (tags, attribute names and values, text, keys, cells). JUnit outcome
    counts are compared as well.
  * Every hash manifest (`*SHA256*` / `*SUMS*` text members with `<sha256>  <path>` lines) that lists a changed member
    is re-issued with the derivative's SHA-256 (iterated, so manifests that list manifests are covered). A line that
    did not verify in the ORIGINAL is reported, never silently "fixed".
  * ZIP metadata is redacted too (archive comment, member comments, directory-entry names); manifest lines written with
    Windows separators (`sub\\a.xml`) name the member `sub/a.xml`; a manifest line of a redacted member that cannot
    be re-issued refuses the run (SX-EVID-MANIFEST-NOT-REISSUED).
  * A binary member that carries an identity cannot be redacted safely: the run is refused (SX-EVID-BINARY-IDENTITY),
    nothing is written.
  * The ledger lists every member (nested ZIPs that changed are listed member by member): original path, original
    SHA-256 and size -> public path, public SHA-256 and size, transform, redaction counts per category.
  * The ORIGINAL file is only read; its SHA-256 is checked before and after the run.

verify (strict, any archive, any depth): every XML / JSON / JSON Lines / CSV / TSV member must parse; every manifest
line must name an existing member with that SHA-256; the privacy scan (member bytes, member and directory names, ZIP
archive and member comments; packaging/build.py identity patterns and
decompressed-stream scan, plus the bare user name and its 8.3 short form, the e-mail addresses, any `Users/<name>` or
`home/<name>` folder outside the allow list (ASCII or not, 8.3 short names included), Windows account SIDs,
`OneDrive - <organisation>` folders and identities inside parsed XML/JSON strings, e.g. entity-escaped) must be clean. A positive control (the
identities planted in raw, escaped, UTF-16, zip and zlib forms) must be detected first, otherwise the scan is invalid.
Exit status 0 only when everything holds.

The tool never claims anything about the private original from the derivative alone: `compare` needs both files.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import zipfile
import zlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath

TOOL_VERSION = "1.0.1"
REPO = Path(__file__).resolve().parents[1]
PLACEHOLDERS = {"email": "REDACTED-EMAIL", "computer": "REDACTED-COMPUTER", "user": "REDACTED-USER",
                "sid": "REDACTED-SID", "org": "REDACTED-ORG"}
# synthetic or generic user-folder names that legitimately occur in StatExplore evidence: system folders, the test
# suite's own synthetic names and the placeholders. Public evidence content with a real-looking folder name (the pinned
# public Test50 fixture project) is allowed through the private identity file ("allowed_folders"), never listed here.
DEFAULT_ALLOWED_FOLDERS = ("public", "default", "all users", "default user", "probeuser", "me", "<you>",
                           "<user>", "redacted-user", "you", "user", "username", "runneradmin")
MIN_IDENTITY = 5          # shorter values occur inside ordinary words (same rule as tools/sanitize_junit.py)
XML_EXT = {".xml"}
JSON_EXT = {".json"}
JSONL_EXT = {".jsonl"}
CSV_EXT = {".csv": ",", ".tsv": "\t"}
TEXT_EXT = {".txt", ".md", ".log", ".html", ".htm", ".r", ".py", ".ps1", ".bat", ".cmd", ".ini", ".cfg", ".yaml",
            ".yml", ".toml", ".sh", ".rmd", ".tex", ".keep", ".tmp", ".out", ".err", ".sql", ".js", ".css"}
MANIFEST_LINE = re.compile(rb"^([0-9a-fA-F]{64})([ \t]+\*?)(.+?)\s*$")
# a user folder under Users\ or home/ (Windows, WSL / Linux); the name may contain non-ASCII letters and '~' (8.3)
_SEP_BEFORE = rb"(?:(?<![A-Za-z0-9])|(?<=%5C)|(?<=%5c)|(?<=%2F)|(?<=%2f))"
FOLDER = re.compile(rb"(?i)(?:Users|" + _SEP_BEFORE + rb"home)(?:\\+|/|%5C|%2F)((?:[A-Za-z0-9._ <>~-]|[\x80-\xff]){1,64}?)"
                    rb"(?=[\\/%\"',;:)\]\s]|$)")
SID = re.compile(rb"S-1-5-21(?:-[0-9]{1,10}){3,4}(?![0-9])")
ONEDRIVE_ORG = re.compile(rb"(?i)(?<=OneDrive - )([^\\/%\"'<>\r\n]{1,80}?)(?=[\\/%\"'<>\r\n]|$)")
EMAIL = re.compile(rb"(?i)[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}")
# v1.7.0 freeze (reviewed exception, integrator decision 2026-12-25): R S4 slot chains that StatExplore itself emits into
# its executed R scripts (src/statexplore/analysis/sem/fit_blocks.py: `sx_fit@Model@ceq.JAC`) are shaped like an address
# (`Model@ceq.JAC`). Exempt ONLY an exact token of this list, and only when it is directly preceded by `<identifier>@`
# (a slot chain); identity values are checked before and independently of this rule.
R_SLOT_TOKENS = (b"Model@ceq.JAC",)
_R_SLOT_PREFIX = re.compile(rb"[A-Za-z_.][A-Za-z0-9_.]*@\Z")
# v1.7.1 (reviewed exception after the build, same reason): the fitting method of 1.7.1 emits more slot expressions into the executed R
# scripts (src/statexplore/analysis/sem). Exempt ONLY these exact, case-sensitive tokens; a test keeps each of them in that source.
R_CODE_TOKENS = (b"lavmodel@ceq.JAC", b"lavmodel@ceq.nonlinear.idx", b"lavmodel@ceq.simple.only",
                 b"lavmodel@cin.linear.idx", b"lavmodel@cin.nonlinear.idx", b"lavmodel@cin.simple.only",
                 b"lavmodel@eq.constraints", b"lavmodel@m.free.idx", b"lavmodel@nx.free", b"lavmodel@x.free.idx",
                 b"m@ceq.JAC", b"m@ceq.function", b"m@ceq.nonlinear.idx", b"m@ceq.rhs", b"m@cin.function",
                 b"m@eq.constraints", b"ss@missing.flag",
                 b"lavmodel@cin.function")           # v1.8.0 (after the build): one more expression of the same method
# the node ids of the sanitizer's own red cases (tests/test_v170_register_sanitizer.py) stand in every test roster: exempt only inside such an id
_OWN_RED_CASE = re.compile(rb"test_FRZ170_real_looking_addresses_stay_hits\[[^\]\r\n]{0,40}\Z")
ALLOWED_EMAIL_DOMAINS = (b"example.com", b"example.org", b"example.net", b"noreply.github.com", b"users.noreply.github.com")
sha256 = lambda b: hashlib.sha256(b).hexdigest()


class Refused(Exception):
    """A typed refusal: stable id + human reason. Nothing is written when one is raised."""

    def __init__(self, rid: str, reason: str):
        super().__init__(f"{rid}: {reason}")
        self.rid, self.reason = rid, reason


def _build_module():
    spec = importlib.util.spec_from_file_location("sx_packaging_build_evid", REPO / "packaging" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---- identities ----------------------------------------------------------------------------------------------------
@dataclass
class Identity:
    users: list[str] = field(default_factory=list)
    computers: list[str] = field(default_factory=list)
    emails: list[str] = field(default_factory=list)
    homes: list[str] = field(default_factory=list)
    allowed_folders: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, env: dict | None = None, identity_file: str | None = None) -> "Identity":
        env = dict(os.environ if env is None else env)
        ident = cls()
        if env.get("USERNAME"):
            ident.users.append(env["USERNAME"])
        if env.get("COMPUTERNAME"):
            ident.computers.append(env["COMPUTERNAME"])
        if env.get("USERPROFILE"):
            ident.homes.append(env["USERPROFILE"])
        if identity_file:
            data = json.loads(Path(identity_file).read_text(encoding="utf-8"))
            ident.users += list(data.get("users", []))
            ident.computers += list(data.get("computers", []))
            ident.emails += list(data.get("emails", []))
            ident.allowed_folders += [str(f).lower() for f in data.get("allowed_folders", [])]
        for k in ("users", "computers", "emails", "homes", "allowed_folders"):
            setattr(ident, k, list(dict.fromkeys(v for v in getattr(ident, k) if v)))
        ident.validate()
        return ident

    def validate(self) -> None:
        if not (self.users or self.computers):
            raise Refused("SX-EVID-NO-IDENTITY", "no user or computer name is known (set USERNAME / COMPUTERNAME or "
                                                 "pass --identity-file); the evidence cannot be checked")
        for v in self.users + self.computers:
            if len(v) < MIN_IDENTITY:
                raise Refused("SX-EVID-SHORT-IDENTITY", f"an identity value has fewer than {MIN_IDENTITY} characters "
                                                        "and would match inside ordinary words")
            if not re.fullmatch(r"[A-Za-z0-9._-]+", v):
                raise Refused("SX-EVID-IDENTITY-CHARS", "an identity value contains characters other than letters, "
                                                        "digits, '.', '_' and '-'; byte-level redaction would not be "
                                                        "format-neutral")
        for e in self.emails:
            if not re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+", e):
                raise Refused("SX-EVID-IDENTITY-CHARS", "an e-mail value is not a plain address")


def short_stem(user: str) -> str:
    """The 8.3 short-name stem Windows derives from a long account folder name: 'JOHNSO~' for 'Johnsonville'."""
    return re.sub(r"[ .]", "", user)[:6].upper() + "~"


class Redactor:
    """Byte-level replacement of identity tokens by format-neutral placeholders."""

    def __init__(self, ident: Identity):
        self.ident = ident
        # an identity token: not glued to letters/digits, except right after an escape sequence (\n, \t, %5C, \u005c..)
        pre = rb"(?:(?<![A-Za-z0-9])|(?<=\\n)|(?<=\\t)|(?<=%5C)|(?<=%5c)|(?<=%2F)|(?<=%2f)|(?<=\\u005c)|(?<=\\x5c))"
        self.rules: list[tuple[str, re.Pattern]] = []
        for e in ident.emails:
            self.rules.append(("email", re.compile(re.escape(e.encode()), re.I)))
        for c in ident.computers:
            self.rules.append(("computer", re.compile(pre + re.escape(c.encode()) + rb"(?![A-Za-z0-9])", re.I)))
        for u in ident.users:
            # digits may follow a user name (name2); letters may not (a longer, different word)
            self.rules.append(("user", re.compile(pre + re.escape(u.encode()) + rb"(?![A-Za-z])", re.I)))
            # its 8.3 short form (Windows: first six letters without spaces / dots, '~', a number)
            self.rules.append(("user", re.compile(pre + re.escape(short_stem(u).encode()) + rb"[0-9]{1,6}(?![A-Za-z0-9])",
                                                  re.I)))
        self.rules.append(("sid", SID))
        self.rules.append(("org", ONEDRIVE_ORG))

    def redact_bytes(self, data: bytes) -> tuple[bytes, dict]:
        counts = {}
        if data[:2] in (b"\xff\xfe", b"\xfe\xff"):          # UTF-16 text: redact in decoded form, re-encode
            enc = "utf-16"
            text = data.decode(enc)
            new, counts = self.redact_bytes(text.encode("utf-8"))
            if not counts:
                return data, {}
            return data[:2] + new.decode("utf-8").encode("utf-16-le" if data[:2] == b"\xff\xfe" else "utf-16-be"), counts
        for cat, rx in self.rules:
            data, n = rx.subn(PLACEHOLDERS[cat].encode(), data)
            if n:
                counts[cat] = counts.get(cat, 0) + n
        return data, counts

    def redact_str(self, s: str) -> str:
        return self.redact_bytes(s.encode("utf-8"))[0].decode("utf-8")


# ---- formats ---------------------------------------------------------------------------------------------------------
def kind_of(name: str, data: bytes) -> str:
    suf = PurePosixPath(name).suffix.lower()
    if data[:4] == b"PK\x03\x04":
        try:
            zipfile.ZipFile(io.BytesIO(data)).close()    # central directory readable; CRCs are checked by verify
            return "zip"
        except (zipfile.BadZipFile, ValueError, NotImplementedError, OSError, EOFError):
            return "binary"
    if suf in XML_EXT:
        return "xml"
    if suf in JSON_EXT:
        return "json"
    if suf in JSONL_EXT:
        return "jsonl"
    if suf in CSV_EXT:
        # a case input written as JSON under a .csv name (ATA case inputs) is checked as the JSON it is
        return "json" if data.lstrip(b"\xef\xbb\xbf \r\n\t")[:1] in (b"{", b"[") else "csv"
    if suf in TEXT_EXT:
        return "text"
    if suf == "" or suf not in {".png", ".pdf", ".rds", ".rdata", ".sxp", ".exe", ".dll", ".pyd", ".gz", ".xlsx",
                                ".sqlite", ".db", ".jpg", ".jpeg", ".gif", ".svg", ".parquet", ".feather", ".sav",
                                ".dta", ".pkl", ".npy"}:
        if b"\x00" not in data[:65536]:
            try:
                data.decode("utf-8")
                return "text"
            except UnicodeDecodeError:
                pass
    return "binary"


def _decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    return data.decode("utf-8-sig")


def parse(kind: str, name: str, data: bytes):
    """Strict parse; returns a comparable structure. Raises ValueError with a reason on failure."""
    try:
        if kind == "xml":
            root = ET.fromstring(data)
            return [(e.tag, sorted(e.attrib.items()), e.text, e.tail) for e in root.iter()]
        if kind == "json":
            return json.loads(_decode(data))
        if kind == "jsonl":
            return [json.loads(line) for line in _decode(data).splitlines() if line.strip()]
        if kind == "csv":
            delim = CSV_EXT[PurePosixPath(name).suffix.lower()]
            return list(csv.reader(io.StringIO(_decode(data), newline=""), delimiter=delim, strict=True))
    except (ET.ParseError, ValueError, csv.Error, UnicodeDecodeError) as e:
        raise ValueError(f"{type(e).__name__}: {e}") from None
    raise ValueError(f"not a structured kind: {kind}")


def _map_strings(obj, f):
    if isinstance(obj, str):
        return f(obj)
    if isinstance(obj, list):
        return [_map_strings(x, f) for x in obj]
    if isinstance(obj, tuple):
        return tuple(_map_strings(x, f) for x in obj)
    if isinstance(obj, dict):
        return {f(k): _map_strings(v, f) for k, v in obj.items()}
    return obj


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, (list, tuple)):
        for x in obj:
            yield from _strings(x)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _strings(v)


def junit_counts(data: bytes) -> dict | None:
    """Outcome counts of a JUnit XML (None when the XML is not JUnit). Each testcase: error / failure / skipped child,
    otherwise passed."""
    root = ET.fromstring(data)
    if root.tag not in ("testsuites", "testsuite"):
        return None
    c = {"tests": 0, "passed": 0, "skipped": 0, "failures": 0, "errors": 0}
    for tc in root.iter("testcase"):
        c["tests"] += 1
        tags = {ch.tag for ch in tc}
        if "error" in tags:
            c["errors"] += 1
        elif "failure" in tags:
            c["failures"] += 1
        elif "skipped" in tags:
            c["skipped"] += 1
        else:
            c["passed"] += 1
    return c


# ---- manifests ---------------------------------------------------------------------------------------------------------
def is_manifest(name: str, data: bytes) -> bool:
    base = PurePosixPath(name).name
    if not re.search(r"(?i)sha256|sums", base) or kind_of(name, data) != "text":
        return False
    return any(MANIFEST_LINE.match(l) for l in data.splitlines()[:50])


def manifest_entries(name: str, data: bytes, names: set[str]):
    """Yields (line index, listed hash, listed path, resolved member or None)."""
    folder = PurePosixPath(name).parent
    for i, line in enumerate(data.splitlines()):
        m = MANIFEST_LINE.match(line.lstrip(b"\xef\xbb\xbf"))
        if not m:
            continue
        # Windows separators normalised: `sub\a.xml` names the member `sub/a.xml` (otherwise the line would keep a stale
        # hash after redaction and be mistaken for a pre-existing problem)
        listed = m.group(3).decode("utf-8", "replace").strip().replace("\\", "/").removeprefix("./")
        cands = [str(folder / listed) if str(folder) != "." else listed, listed]
        member = next((c for c in cands if c in names), None)
        yield i, m.group(1).decode().lower(), listed, member


# ---- sanitize ----------------------------------------------------------------------------------------------------------
@dataclass
class Result:
    ledger: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)          # pre-existing original problems, secondary references
    totals: dict = field(default_factory=dict)


def _row(container, oname, odata, pname, pdata, transform, counts=None, detail=""):
    return {"container": container, "original_member": oname, "original_sha256": sha256(odata),
            "original_size": len(odata), "public_member": pname, "public_sha256": sha256(pdata),
            "public_size": len(pdata), "transform": transform,
            "redactions": ";".join(f"{k}={v}" for k, v in sorted((counts or {}).items())), "detail": detail}


def sanitize_member(name: str, data: bytes, red: Redactor, scanner: "Scanner", container: str, res: Result):
    """Returns (new bytes, transform, counts). Raises Refused."""
    kind = kind_of(name, data)
    where = f"{container}!{name}"
    if kind == "zip":
        new = sanitize_zip_bytes(data, red, scanner, where, res)
        return new, ("identity" if new == data else "rebuild:zip"), {}
    if kind == "binary":
        if scanner.hits(data, where, text=False):
            raise Refused("SX-EVID-BINARY-IDENTITY", f"binary member {where} carries an identity; a binary member cannot "
                                                     "be redacted safely - the archive needs a manual decision")
        return data, "identity", {}
    new, counts = red.redact_bytes(data)
    if not counts:
        return data, "identity", {}
    if kind in ("xml", "json", "jsonl", "csv"):
        try:
            before = parse(kind, name, data)
        except ValueError as e:
            raise Refused("SX-EVID-ORIGINAL-MALFORMED", f"{where} carries an identity but the ORIGINAL does not parse "
                                                        f"as {kind} ({e}); its redaction cannot be verified") from None
        try:
            after = parse(kind, name, new)
        except ValueError as e:
            raise Refused("SX-EVID-REDACTION-BROKE-FORMAT", f"{where}: redaction made the {kind} invalid ({e})") from None
        if _map_strings(before, red.redact_str) != after:
            raise Refused("SX-EVID-SEMANTIC-CHANGE", f"{where}: the parsed derivative differs from the redacted original")
        if kind == "xml":
            jo, jn = junit_counts(data), junit_counts(new)
            if jo != jn:
                raise Refused("SX-EVID-COUNTS-CHANGED", f"{where}: JUnit outcome counts changed")
    return new, f"redact:{kind}", counts


def sanitize_zip_bytes(raw: bytes, red: Redactor, scanner: "Scanner", container: str, res: Result) -> bytes:
    with zipfile.ZipFile(io.BytesIO(raw)) as zi:
        infos = zi.infolist()
        datas = {i.filename: zi.read(i) for i in infos if not i.is_dir()}
        comment = zi.comment
    names = set(datas)
    out, rows, changed = {}, {}, {}
    for info in infos:
        if info.is_dir():
            continue
        n, d = info.filename, datas[info.filename]
        new, transform, counts = sanitize_member(n, d, red, scanner, container, res)
        pname = red.redact_str(n)
        if pname != n:
            transform += "+rename"
        out[n] = (pname, new)
        rows[n] = (transform, counts)
        if new != d or pname != n:
            changed[n] = new
    # re-issue manifests listing changed members, until nothing changes
    for _ in range(8):
        again = False
        for n, (pname, cur) in list(out.items()):
            if not is_manifest(n, datas[n]):
                continue
            lines = cur.splitlines(keepends=True)
            touched = False
            for i, listed_hash, listed, member in manifest_entries(n, datas[n], names):
                if member is None:
                    res.notes.append(f"{container}!{n}: lists {listed}, which is not in the ORIGINAL archive")
                    continue
                if sha256(datas[member]) != listed_hash:
                    res.notes.append(f"{container}!{n}: {listed} did not verify in the ORIGINAL (kept as is)")
                    continue
                now = sha256(out[member][1])
                if now != listed_hash and now.encode() not in lines[i].lower():     # not re-issued yet
                    if listed_hash.encode() not in lines[i].lower():
                        raise Refused("SX-EVID-MANIFEST-NOT-REISSUED", f"{container}!{n}: the line for {listed} cannot "
                                      "be re-issued for the redacted member; the derivative would carry a stale hash")
                    pos = lines[i].lower().index(listed_hash.encode())
                    lines[i] = lines[i][:pos] + now.encode() + lines[i][pos + 64:]
                    touched = True
            if touched:
                new = b"".join(lines)
                if new != cur:
                    out[n] = (pname, new)
                    t, c = rows[n]
                    rows[n] = (t if "reissue:manifest" in t else ("reissue:manifest" if t == "identity" else
                                                                  t + "+reissue:manifest"), c)
                    changed[n] = new
                    again = True
        if not again:
            break
    # ZIP metadata: the archive comment, member comments and directory-entry names are redacted as well
    comment_new = red.redact_bytes(comment)[0]
    meta_changed = comment_new != comment or any(red.redact_bytes(i.comment)[0] != i.comment for i in infos) or \
        any(red.redact_str(i.filename) != i.filename for i in infos if i.is_dir())
    if not changed and not meta_changed:
        res.ledger += [_row(container, n, datas[n], n, datas[n], "identity") for n in datas]
        return raw
    if meta_changed:
        res.notes.append(f"{container}: ZIP comment / directory-entry identity redacted")
    # secondary references: an original hash of a changed member still quoted in another text member
    for n in changed:
        oh = sha256(datas[n]).encode()
        for m, (pm, cur) in out.items():
            if m != n and kind_of(m, cur) in ("text", "json", "jsonl", "csv", "xml") and oh in cur.lower():
                res.notes.append(f"{container}!{m}: still quotes the ORIGINAL SHA-256 of changed member {n} "
                                 "(secondary reference, verifiable only with the private original)")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zo:
        for info in infos:
            zinfo = zipfile.ZipInfo(red.redact_str(info.filename), date_time=info.date_time)
            zinfo.compress_type = info.compress_type
            zinfo.external_attr = info.external_attr
            zinfo.create_system = info.create_system
            zinfo.comment = red.redact_bytes(info.comment)[0]
            if info.is_dir():
                zo.writestr(zinfo, b"")
                continue
            zo.writestr(zinfo, out[info.filename][1])
        zo.comment = comment_new
    new_raw = buf.getvalue()
    for n in datas:
        t, c = rows[n]
        res.ledger.append(_row(container, n, datas[n], out[n][0], out[n][1], t, c))
    return new_raw


def sanitize_archive(raw: bytes, cname: str, ident: Identity) -> tuple[bytes, dict, list[dict]]:
    """Sanitizes one evidence archive in memory: (public bytes, summary, ledger rows). `cname` is the public name of the
    archive (the ledger's container root). Raises Refused; never returns a derivative that fails strict verification."""
    red, scanner = Redactor(ident), Scanner(ident)
    res = Result()
    new = sanitize_zip_bytes(raw, red, scanner, cname, res)
    # a format / manifest problem that the ORIGINAL has at the same place (byte-identical member) is pre-existing
    # evidence content (e.g. an adverse control): declared and reported, never "fixed"
    orig_rep = verify_bytes(raw, cname, scanner)
    pre = pre_existing_problems(orig_rep, raw, new, cname)
    rep = verify_bytes(new, cname, scanner, expected=pre)
    if not rep["ok"]:
        raise Refused("SX-EVID-DERIVATIVE-INVALID", f"the derivative of {cname} fails strict verification: "
                      + "; ".join(rep["problems"][:10]))
    co, cn = junit_totals(orig_rep), junit_totals(rep)
    if co != cn:
        raise Refused("SX-EVID-COUNTS-CHANGED", f"{cname}: JUnit totals differ (original {co}, public {cn})")
    summary = {"tool": f"sanitize_evidence_v151 {TOOL_VERSION}", "public": cname, "original_sha256": sha256(raw),
               "public_sha256": sha256(new), "members": len(res.ledger),
               "changed_members": sum(1 for r in res.ledger if r["transform"] != "identity"),
               "transforms": _count(r["transform"] for r in res.ledger), "notes": res.notes,
               "pre_existing_original_problems": pre, "junit_totals_original": co, "junit_totals_public": cn,
               "verification": {k: rep[k] for k in ("sha256", "members", "parsed", "parse_errors", "manifests",
                                                    "manifest_entries", "manifest_mismatches", "manifest_missing",
                                                    "privacy_hits", "expected", "problems", "ok")}}
    return new, summary, res.ledger


def sanitize_file(src: Path, dst: Path, ident: Identity, ledger: Path | None = None, report: Path | None = None,
                  public_name: str | None = None) -> dict:
    before = sha256(src.read_bytes())
    new, summary, rows = sanitize_archive(src.read_bytes(), public_name or dst.name, ident)
    if sha256(src.read_bytes()) != before:
        raise Refused("SX-EVID-ORIGINAL-CHANGED", f"{src.name} changed while it was read")
    dst.write_bytes(new)
    summary["original"] = src.name
    if ledger:
        write_ledger(ledger, rows)
    if report:
        report.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


def _member_at(raw: bytes, path: list[str]) -> bytes | None:
    data = raw
    for part in path:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                data = z.read(part)
        except (KeyError, zipfile.BadZipFile):
            return None
    return data


def pre_existing_problems(orig_rep: dict, raw: bytes, new: bytes, cname: str) -> list[dict]:
    """Problems of the ORIGINAL that the derivative may carry as declared pre-existing evidence content. Privacy hits
    never. A "manifest missing" entry (a listed path absent from the archive, e.g. a historical manifest copy whose
    paths are relative to another root) is pre-existing by its identical problem text even when the manifest member
    was re-issued for other, redacted entries: re-issuing never adds or removes listed paths. Every other class
    (mismatch, parse error) needs the named member byte-identical in both."""
    out = []
    for p in orig_rep["problems"]:
        if p.startswith("privacy "):
            continue
        if p.startswith("manifest missing ") or _same_member_bytes(p, raw, new, cname):
            out.append({"problem": p, "reason": "present in the original evidence (pre-existing, not caused by "
                                                "sanitization)"})
    return out


def _same_member_bytes(problem: str, raw: bytes, new: bytes, cname: str) -> bool:
    """True when the member a problem text names (the manifest for a manifest problem) is byte-identical in both."""
    loc = problem.split(" ", 2)[-1] if problem.startswith("manifest ") else problem
    loc = loc.split(": ", 1)[0]
    if not loc.startswith(cname + "!"):
        return False
    parts = loc[len(cname) + 1:].split("!")       # cname itself may contain "!" (an archive inside an archive)
    a, b = _member_at(raw, parts), _member_at(new, parts)
    return a is not None and a == b


def _count(it):
    out = {}
    for x in it:
        out[x] = out.get(x, 0) + 1
    return dict(sorted(out.items()))


LEDGER_FIELDS = ["container", "original_member", "original_sha256", "original_size", "public_member", "public_sha256",
                 "public_size", "transform", "redactions", "detail"]


def write_ledger(path: Path, rows: list[dict], mode: str = "w") -> None:
    new = mode == "w" or not path.exists()
    with open(path, mode, newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, LEDGER_FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerows(rows)


# ---- privacy scan + strict verification ----------------------------------------------------------------------------
class Scanner:
    """The existing build privacy scan (packaging/build.py identity_patterns + decompressed-stream _scan) extended for
    evidence: bare user names, e-mail addresses, user folders outside the allow list, identities in parsed strings."""

    def __init__(self, ident: Identity, allowed_folders=DEFAULT_ALLOWED_FOLDERS):
        self.ident = ident
        self.build = _build_module()
        pats = []
        for u in ident.users or [""]:
            for c in ident.computers or [""]:
                pats += self.build.identity_patterns({"USERNAME": u, "COMPUTERNAME": c, "USERPROFILE": ""})
        for h in ident.homes:
            pats += self.build.identity_patterns({"USERPROFILE": h})
        for label, vals in (("user name", ident.users), ("e-mail", ident.emails),
                            ("8.3 short path", [short_stem(u) for u in ident.users])):
            for v in vals:
                for enc in ("utf-8", "utf-16-le", "utf-16-be"):
                    pats.append((label, v.lower().encode(enc)))
        self.pats = list(dict.fromkeys(pats))
        self.allowed = {a.lower().encode() for a in tuple(allowed_folders) + tuple(ident.allowed_folders)}
        self.ids_lower = [v.lower() for v in ident.users + ident.computers + ident.emails]

    def hits(self, data: bytes, where: str, text: bool = True) -> list[str]:
        """Identity hits in `data` (and in everything compressed inside it). Generic e-mail addresses are looked for in
        text only: random binary bytes (SQLite pages, PNG) contain address-shaped noise."""
        out: list[str] = []
        self._scan(data, where, 0, out)
        py = where.lower().endswith(".py")
        for m in (EMAIL.finditer(data) if text else ()):
            dom = m.group(0).lower().rsplit(b"@", 1)[1]
            if py and data[m.end():m.end() + 1] == b"(":
                continue        # Python source: `a@np.linalg.inv(b)` is the matrix-multiplication operator, not an address
            if m.group(0) in R_SLOT_TOKENS and _R_SLOT_PREFIX.search(data[max(0, m.start() - 64):m.start()]):
                continue        # an R S4 slot chain emitted by the application (`sx_fit@Model@ceq.JAC`), not an address
            if m.group(0) in R_CODE_TOKENS or _OWN_RED_CASE.search(data[max(0, m.start() - 90):m.start()]):
                continue        # an R slot expression of the application, or the name of one of this tool's own tests
            if not any(dom == d or dom.endswith(b"." + d) for d in ALLOWED_EMAIL_DOMAINS):
                out.append(f"{where}: e-mail address")
                break
        return out

    def _scan(self, data: bytes, where: str, depth: int, out: list[str]) -> None:
        """packaging/build.py's identity scan (same patterns, same nested-stream walk) plus the structural forms: user
        folders outside the allow list, Windows SIDs, OneDrive organisation folders - at every depth."""
        low = data.lower()
        found = sorted({what for what, b in self.pats if b in low})
        if found:
            out.append(f"{where}: {', '.join(found)}")
        for m in FOLDER.finditer(data):
            if m.group(1).lower().rstrip(b". ") not in self.allowed:
                out.append(f"{where}: user folder outside the allow list")
                break
        if SID.search(data):
            out.append(f"{where}: Windows SID")
        for m in ONEDRIVE_ORG.finditer(data):
            if m.group(1).strip().upper() != PLACEHOLDERS["org"].encode():
                out.append(f"{where}: OneDrive organisation folder")
                break
        if depth >= self.build._MAX_DEPTH:
            return
        for label, inner in self.build._streams(data):
            self._scan(inner, where + label, depth + 1, out)

    def string_hits(self, obj, where: str) -> list[str]:
        for s in _strings(obj):
            low = s.lower()
            if any(i in low for i in self.ids_lower):
                return [f"{where}: identity inside a parsed string"]
        return []

    def positive_control(self) -> list[str]:
        """Plants every identity in several forms; returns the forms that were NOT detected (must be empty)."""
        missed = []
        forms = []
        for u in self.ident.users:
            forms += [("raw user folder", f"C:\\Users\\{u}\\x".encode()), ("escaped", f"C:\\\\Users\\\\{u}\\\\x".encode()),
                      ("utf-16", f"C:\\Users\\{u}\\x".encode("utf-16-le")), ("bare user", f"by {u} today".encode())]
            forms += [("8.3 short path", f"C:\\Users\\{short_stem(u)}1\\x".encode()),
                      ("8.3 short path escaped", f"C:\\\\Users\\\\{short_stem(u)}1\\\\x".encode()),
                      ("home folder", f"/home/{u.lower()}/x".encode()),
                      ("non-ASCII user folder", "C:\\Users\\Zo\u00eb Probe\\x".encode()),
                      ("other 8.3 folder", b"C:\\Users\\PROBEP~1\\x")]
        forms += [("Windows SID", b"owner S-1-5-21-1111111111-2222222222-3333333333-1001 x"),
                  ("OneDrive organisation", b"C:\\Users\\REDACTED-USER\\OneDrive - Probe Org Ltd\\x")]
        for c in self.ident.computers:
            forms += [("computer", f'hostname="{c}"'.encode())]
        for e in self.ident.emails:
            forms += [("e-mail", f"mail {e} x".encode())]
        for label, b in forms:
            zb = io.BytesIO()
            with zipfile.ZipFile(zb, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("inner/planted.txt", b)
            for wrap, data in (("plain", b), ("zip", zb.getvalue()), ("zlib", b"\x00\x01" + zlib.compress(b * 8))):
                if not self.hits(data, f"control[{label}/{wrap}]"):
                    missed.append(f"{label}/{wrap}")
        # an identity hidden by an XML character reference is found in the parsed strings
        for u in self.ident.users[:1]:
            x = f"<a b=\"&#{ord(u[0])};{u[1:]}\"/>".encode()
            if not self.string_hits(parse("xml", "c.xml", x), "control[xml-entity]"):
                missed.append("xml-entity")
        return missed


def verify_bytes(raw: bytes, name: str, scanner: Scanner, expected: list[dict] | None = None) -> dict:
    """Strict verification. `expected` declares problems that are present in the ORIGINAL evidence too (e.g. the ATA
    adverse control `bad_checksum.zip`, whose manifest is wrong on purpose): [{"problem": <fnmatch pattern over the
    problem text>, "reason": ...}]. A declared problem is reported under "expected" and does not fail the check;
    a privacy hit can never be declared."""
    rep = {"archive": name, "sha256": sha256(raw), "members": 0, "parsed": {}, "parse_errors": [],
           "manifests": 0, "manifest_entries": 0, "manifest_mismatches": [], "manifest_missing": [],
           "privacy_hits": [], "junit": {}, "problems": [], "expected": []}

    def walk(data: bytes, where: str):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if z.testzip() is not None:
                rep["problems"].append(f"{where}: CRC error")
            members = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
            # ZIP metadata is published too: archive comment, member comments, directory-entry names
            if z.comment and scanner.hits(z.comment, where + " (archive comment)"):
                rep["privacy_hits"].append(f"{where}: archive comment")
            for i in z.infolist():
                if i.comment and scanner.hits(i.comment, f"{where}!{i.filename} (comment)"):
                    rep["privacy_hits"].append(f"{where}!{i.filename}: member comment")
                if i.is_dir() and scanner.hits(i.filename.encode(), f"{where}!{i.filename} (name)"):
                    rep["privacy_hits"].append(f"{where}!{i.filename}: directory name")
        names = set(members)
        for n, d in members.items():
            rep["members"] += 1
            loc = f"{where}!{n}"
            k = kind_of(n, d)
            if scanner.hits(n.encode(), loc + " (name)"):
                rep["privacy_hits"].append(f"{loc}: member name")
            if k == "zip":
                walk(d, loc)
                continue
            if k in ("xml", "json", "jsonl", "csv"):
                try:
                    obj = parse(k, n, d)
                    rep["parsed"][k] = rep["parsed"].get(k, 0) + 1
                    rep["privacy_hits"] += scanner.string_hits(obj, loc)
                    if k == "xml":
                        jc = junit_counts(d)
                        if jc is not None:
                            rep["junit"][loc] = jc
                except ValueError as e:
                    rep["parse_errors"].append(f"{loc}: {e}")
            rep["privacy_hits"] += scanner.hits(d, loc, text=k != "binary")
            if is_manifest(n, d):
                rep["manifests"] += 1
                for _i, h, listed, member in manifest_entries(n, d, names):
                    rep["manifest_entries"] += 1
                    if member is None:
                        rep["manifest_missing"].append(f"{loc}: {listed}")
                    elif sha256(members[member]) != h:
                        rep["manifest_mismatches"].append(f"{loc}: {listed}")

    walk(raw, name)
    rep["problems"] += rep["parse_errors"] + [f"manifest mismatch {x}" for x in rep["manifest_mismatches"]] + \
        [f"manifest missing {x}" for x in rep["manifest_missing"]]
    for e in expected or []:
        hit = [p for p in rep["problems"] if p == e["problem"] or fnmatch(p, e["problem"])]
        rep["expected"] += [{"problem": p, "reason": e.get("reason", "")} for p in hit]
        rep["problems"] = [p for p in rep["problems"] if p not in hit]
    rep["problems"] += [f"privacy {x}" for x in rep["privacy_hits"]]
    rep["ok"] = not rep["problems"]
    return rep


def junit_totals(rep: dict, pattern: str = "*") -> dict:
    tot = {"files": 0, "tests": 0, "passed": 0, "skipped": 0, "failures": 0, "errors": 0}
    for loc, c in rep["junit"].items():
        if fnmatch(loc, pattern):
            tot["files"] += 1
            for k in c:
                tot[k] += c[k]
    return tot


def counts_of(raw: bytes, pattern: str = "*") -> dict:
    """JUnit totals of every XML member matching `pattern` (at any depth; malformed XML is reported, not counted)."""
    tot = {"files": 0, "tests": 0, "passed": 0, "skipped": 0, "failures": 0, "errors": 0, "malformed": []}

    def walk(data, where):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for i in z.infolist():
                if i.is_dir():
                    continue
                d, loc = z.read(i), f"{where}!{i.filename}"
                if kind_of(i.filename, d) == "zip":
                    walk(d, loc)
                elif i.filename.lower().endswith(".xml") and fnmatch(loc, pattern):
                    try:
                        c = junit_counts(d)
                    except ET.ParseError as e:
                        tot["malformed"].append(f"{loc}: {e}")
                        continue
                    if c is not None:
                        tot["files"] += 1
                        for k in c:
                            tot[k] += c[k]
    walk(raw, "")
    return tot


def compare(orig: Path, public: Path, ledger: Path, ident: Identity) -> dict:
    """For holders of the private original: every ledger row matches both archives, every changed structured member
    is the redacted original (re-checked) and the JUnit totals are equal."""
    o_raw, p_raw = orig.read_bytes(), public.read_bytes()
    red = Redactor(ident)
    rows = list(csv.DictReader(open(ledger, encoding="utf-8")))
    problems = []

    def members(raw, prefix):
        out = {}

        def walk(data, where):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for i in z.infolist():
                    if not i.is_dir():
                        d = z.read(i)
                        out[(where, i.filename)] = d
                        if kind_of(i.filename, d) == "zip":
                            walk(d, f"{where}!{i.filename}")
        walk(raw, prefix)
        return out

    cname = rows[0]["container"].split("!")[0] if rows else public.name
    om, pm = members(o_raw, cname), members(p_raw, cname)
    for r in rows:
        o = om.get((r["container"], r["original_member"]))
        p = pm.get((red.redact_str(r["container"]), r["public_member"]))
        if o is None or sha256(o) != r["original_sha256"]:
            problems.append(f"original {r['container']}!{r['original_member']}: missing or hash differs")
            continue
        if p is None or sha256(p) != r["public_sha256"]:
            problems.append(f"public {r['container']}!{r['public_member']}: missing or hash differs")
            continue
        if r["transform"].startswith("redact:"):
            k = r["transform"].split(":")[1].split("+")[0]
            if k in ("xml", "json", "jsonl", "csv"):
                if _map_strings(parse(k, r["original_member"], o), red.redact_str) != parse(k, r["public_member"], p):
                    problems.append(f"{r['container']}!{r['original_member']}: not the redacted original")
    co, cp = counts_of(o_raw), counts_of(p_raw)
    co.pop("malformed"); cp_m = cp.pop("malformed")
    if co != cp or cp_m:
        problems.append(f"JUnit totals differ: original {co} public {cp} malformed {len(cp_m)}")
    return {"original_sha256": sha256(o_raw), "public_sha256": sha256(p_raw), "rows": len(rows),
            "junit_original": co, "junit_public": cp, "problems": problems, "ok": not problems}


# ---- CLI ---------------------------------------------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--identity-file")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sanitize"); s.add_argument("original"); s.add_argument("public")
    s.add_argument("--ledger", required=True); s.add_argument("--report"); s.add_argument("--force", action="store_true")
    v = sub.add_parser("verify"); v.add_argument("archive"); v.add_argument("--report")
    v.add_argument("--expect", help="JSON list of declared pre-existing problems [{problem, reason}]")
    c = sub.add_parser("counts"); c.add_argument("archive"); c.add_argument("--glob", default="*")
    k = sub.add_parser("compare"); k.add_argument("original"); k.add_argument("public"); k.add_argument("--ledger", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "counts":
            print(json.dumps(counts_of(Path(a.archive).read_bytes(), a.glob), indent=1))
            return 0
        ident = Identity.load(identity_file=a.identity_file)
        if a.cmd == "sanitize":
            dst = Path(a.public)
            if dst.exists() and not a.force:
                raise Refused("SX-EVID-OUTPUT-EXISTS", f"{dst.name} exists (use --force to replace a previous run)")
            if Path(a.original).resolve() == dst.resolve():
                raise Refused("SX-EVID-IN-PLACE", "the original must never be overwritten")
            summ = sanitize_file(Path(a.original), dst, ident, Path(a.ledger), Path(a.report) if a.report else None)
            print(json.dumps({k2: summ[k2] for k2 in ("original_sha256", "public_sha256", "members", "changed_members",
                                                      "transforms")}, indent=1))
            for n in summ["notes"]:
                print("NOTE", n)
            return 0
        scanner = Scanner(ident)
        missed = scanner.positive_control()
        if a.cmd == "verify":
            exp = json.loads(Path(a.expect).read_text(encoding="utf-8")) if a.expect else None
            rep = verify_bytes(Path(a.archive).read_bytes(), Path(a.archive).name, scanner, expected=exp)
            rep["positive_control_missed"] = missed
            if missed:
                rep["problems"].append(f"positive control not detected: {missed}")
                rep["ok"] = False
            rep["junit_totals"] = junit_totals(rep)
            if a.report:
                Path(a.report).write_text(json.dumps(rep, indent=1), encoding="utf-8")
            print(json.dumps({x: rep[x] for x in ("archive", "sha256", "members", "parsed", "manifests",
                                                  "manifest_entries", "junit_totals", "ok")}, indent=1))
            print(f"positive control: {'all forms detected' if not missed else 'MISSED ' + str(missed)}")
            print(f"parse errors {len(rep['parse_errors'])}, manifest mismatches {len(rep['manifest_mismatches'])}, "
                  f"missing {len(rep['manifest_missing'])}, privacy hits {len(rep['privacy_hits'])}, "
                  f"declared pre-existing {len(rep['expected'])}")
            for e in rep["expected"]:
                print("EXPECTED", e["problem"], "|", e["reason"])
            for p in rep["problems"][:60]:
                print("PROBLEM", p)
            return 0 if rep["ok"] else 1
        if a.cmd == "compare":
            rep = compare(Path(a.original), Path(a.public), Path(a.ledger), ident)
            print(json.dumps(rep, indent=1))
            return 0 if rep["ok"] else 1
    except Refused as e:
        print(f"REFUSED {e.rid}: {e.reason}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
