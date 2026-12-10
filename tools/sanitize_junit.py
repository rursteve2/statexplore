"""Sanitized copies of raw pytest JUnit XML and console logs for publication (beta.3 correction request: "provide
missing Beta.2 raw sanitized JUnit if available; preserve originals").

    python tools/sanitize_junit.py OUT_DIR FILE... [--groups-csv suite_groups.csv] [--commit GROUP=COMMIT ...]
                                   [--manifest NAME.csv]

Each FILE (a group's `.xml` JUnit or `.txt` console log; the group is the file stem) is copied to OUT_DIR with:

  (placeholders are XML-escaped in a JUnit file: &lt;user&gt;, so the copy stays well-formed)
  computer name     the builder's COMPUTERNAME as a token of its own (any case; BETA3-RB-08: never inside another
                    word - a host SERVER in 'observers' is refused by the residual scan instead)  -> <host>
  user profile      USERPROFILE (back- or forward-slash form)                        -> C:\\Users\\<user>
  user folders      Users\\<name>\\ / Users/<name>/ for any name except the synthetic test names the suite itself uses
                    (Probeuser, <you>, <user>) and the system folders Public / Default -> Users\\<user>\\
  host attribute    the JUnit `hostname="..."` attribute of a testsuite                -> removed
  temp roots        TEMP / TMP of this run (when outside the profile)                 -> <TEMP>
  user name         BETA3-AUD-11 / RA-10: USERNAME anywhere else as a token of its own (any Unicode case; also right
                    after an escape sequence \\n \\t %5C \\x5c \\u005c, followed by digits <name>2, XML-escaped):
                    pytest-of-<name>, /home/<name>, <name>@..., a bare name; and its 8.3 short forms as a path
                    component (exactly the first 7-d letters before a d-digit tail: NAMEXY~1, NAMEX~12, and the hashed
                    NA3F2A~1; BETA3-RB-08: never a shorter prefix, so 'y~1+x' stays) -> <user>. A name glued to other letters (x<name>) is NOT rewritten (that
                    would change unrelated words): the residual scan below refuses the file instead.
  minimum length    USERNAME / COMPUTERNAME shorter than 5 characters are refused (they occur inside ordinary words)

and nothing else: node ids, outcomes, durations, skip / xfail reasons and messages are kept byte for byte (verified:
the per-testcase (node id, outcome, type, time) list of the copy equals the original's, every testsuite attribute
except hostname is unchanged, and a console keeps its line count and summary line). Identity values are read from the
environment (never hard-coded, never printed or written): run it under the account whose files they are.

Verification, all required for exit 0:
  positive control  a planted copy (profile path, Users\\<USERNAME>, COMPUTERNAME, hostname attribute) is detected by
                    both scanners and is clean after sanitizing;
  scanners          the build privacy scanner (packaging/build.py identity_patterns / _scan: escaped and UTF-16 forms)
                    and the beta.2 final-evidence scanner (docs/v1.4.0-beta.2/final_evidence/make_final_evidence.py
                    BAD) find nothing in OUT_DIR, and a fail-closed residual scan finds USERNAME / COMPUTERNAME
                    nowhere - any case, glued to other text, split by separators or line breaks, inside XML / URL /
                    \\u escapes (BETA3-RA-10);
  nothing written   every file is sanitized, parsed (XML) and scanned in memory first: on any failure no file and no
                    manifest is written (exit 1, named reasons, never a traceback - also for malformed / truncated XML);
  output folder     BETA3-RB-08: OUT_DIR must be absent, empty, or hold only the files this command writes (an earlier
                    run of the same command); those are deleted before anything else, so a refused run leaves no output
                    of any run; any other file in OUT_DIR is refused (exit 1) and nothing is touched;
  residual decoding BETA3-RB-08: the residual scan compares NFKD-normalised, accent-free, case-folded letters and digits
                    of the identity and of every reading of the file, the readings decoded repeatedly (XML entities, URL
                    escapes, \\u / \\x escapes) until nothing changes: NFD, doubly escaped and doubly URL-encoded names
                    are refused;
  originals         the SHA-256 of every original is the same before and after the run (read-only use);
  counts            with --groups-csv, each XML's testcases / passed / skipped / xfailed / failed / errors equal that
                    group's row (the outcome rules of make_final_evidence.py).

The manifest (OUT_DIR/<manifest>) lists group, kind, commit, original and sanitized file / SHA-256, the counts and the
replacement counts per category. Standard library only (plus the two scanner modules of this repository).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "packaging" / "build.py"
FINAL_EVIDENCE = ROOT / "docs" / "v1.4.0-beta.2" / "final_evidence" / "make_final_evidence.py"
SYNTHETIC_USERS = ("probeuser", "<you>", "<user>", "public", "default", "all users", "default user")
USERS = re.compile(rb"(?i)(Users)(\\\\|\\|/)([A-Za-z0-9._ -]{1,40}?)(?=\\|/)")
HOSTNAME = re.compile(rb' hostname="[^"]*"')


MIN_NAME = 5     # BETA3-RA-10: shorter user / computer names cannot be replaced without rewriting ordinary words
# a name is replaced only as a token of its own: not preceded by a letter / digit - except when the preceding characters
# are an escape sequence (\\n, \\t, %5C, \\x5c, \\u005c) - and not followed by a letter (trailing digits allowed:
# a second profile folder <name>2). Glued forms (x<name>) are NOT replaced (that would rewrite unrelated words): the
# fail-closed residual scan refuses them instead.
_LEAD = (r"(?:(?<![^\W_])|(?<=\\[ntrfvab0])|(?<=%[0-9A-Fa-f]{2})|(?<=\\x[0-9A-Fa-f]{2})|(?<=\\u[0-9A-Fa-f]{4}))")
_TRAIL = r"(?=\d*(?![^\W_]))"


def _name_rx(value: str) -> re.Pattern:
    """`value` as a token (see _LEAD / _TRAIL), any case (Unicode case folding: ZOE / zoe, umlauts)."""
    return re.compile(_LEAD + re.escape(value) + _TRAIL, re.I)


_PATH_END = r"(?=[\\/\s\"'<>;,:|)\]&]|%5[Cc]|%2[Ff]|$)"


def _short83(user: str, bounded: bool = True) -> re.Pattern | None:
    """Windows 8.3 short forms of a long profile folder name, any case: exactly the first 7 - d characters of the name
    before a d-digit tail (ZEDPER~1, ZEDPE~10, ZEDP~123; never a shorter prefix: BETA3-RB-08, 'y~1' is an R formula)
    and the hashed form (ZE3F2A~1). bounded=True (replacement): only as a path component - followed by a separator,
    whitespace, a quote / bracket or the end; bounded=False (residual scan): anywhere it is not glued after a letter."""
    base = re.sub(r"[^A-Za-z0-9]", "", user).upper()
    if len(user) <= 8 and base == user.upper() or len(base) < 2:
        return None
    alts = [re.escape(base[:7 - d]) + r"~\d{%d}" % d for d in (1, 2, 3)] + [re.escape(base[:2]) + r"[0-9A-F]{4}~\d"]
    return re.compile(r"(?<![^\W_])(?:" + "|".join(alts) + r")(?!\d)" + (_PATH_END if bounded else ""), re.I)


def _norm(text: str) -> str:
    """Letters and digits only, compatibility-decomposed with combining marks dropped and case-folded: separators, spaces,
    line breaks and accents between / on parts of a name disappear (BETA3-RB-08: an NFD form equals the NFC name)."""
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", text.casefold()) if ch.isalnum())


def _decoded(text: str) -> list[str]:
    """The text and its decoded readings (XML entities, URL escapes, \\uXXXX / \\xXX escapes) for the residual scan:
    each decoder alone and all of them repeated until nothing changes (BETA3-RB-08: doubly escaped / encoded names)."""
    import html
    from urllib.parse import unquote

    def esc(t: str) -> str:
        return re.sub(r"\\u([0-9A-Fa-f]{4})|\\x([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1) or m.group(2), 16)), t)
    out = [text, html.unescape(text), unquote(text), esc(text)]
    cur = text
    for _ in range(16):
        nxt = esc(unquote(html.unescape(cur)))
        if nxt == cur:
            break
        out.append(nxt)
        cur = nxt
    return out


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Sanitizer:
    def __init__(self, env: dict | None = None):
        env = dict(os.environ if env is None else env)
        self.user, self.host = env.get("USERNAME", ""), env.get("COMPUTERNAME", "")
        self.home = env.get("USERPROFILE", "")
        if not (self.user and self.host and self.home):
            raise SystemExit("sanitize_junit: USERNAME / COMPUTERNAME / USERPROFILE are not set; the identity to remove "
                             "cannot be known (run it under the Windows account that produced the files)")
        short = [k for k, v in (("USERNAME", self.user), ("COMPUTERNAME", self.host)) if len(v.strip()) < MIN_NAME]
        if short:
            raise SystemExit(f"sanitize_junit: {' / '.join(short)} is shorter than {MIN_NAME} characters: it cannot be "
                             "replaced without rewriting ordinary words (BETA3-RA-10); sanitize these files by hand")
        temps = {env.get(k, "") for k in ("TEMP", "TMP")}
        self.temps = sorted((t for t in temps if t and not t.lower().startswith(self.home.lower())), key=len, reverse=True)
        self.env = env
        self.build = _load(BUILD, "sx_build_privacy")
        self.final = _load(FINAL_EVIDENCE, "sx_b2_final_evidence")

    @staticmethod
    def _sub_ci(data: bytes, old: str, new: bytes, counts: Counter, what: str) -> bytes:
        rx = re.compile(re.escape(old.encode("utf-8")), re.I)
        data, k = rx.subn(lambda _m: new, data)
        counts[what] += k
        return data

    def sanitize(self, data: bytes, is_xml: bool) -> tuple[bytes, Counter]:
        c: Counter = Counter()

        def ph(name: str) -> bytes:         # placeholders must not break the XML: &lt;user&gt; in a JUnit file
            return (f"&lt;{name}&gt;" if is_xml else f"<{name}>").encode()
        for form in (self.home, self.home.replace("\\", "/"), self.home.replace("\\", "\\\\")):
            sep = "/" if "/" in form else "\\\\" if "\\\\" in form else "\\"
            data = self._sub_ci(data, form, f"C:{sep}Users{sep}".encode() + ph("user"), c, "user profile")

        def users(m: re.Match) -> bytes:
            if m.group(3).lower().decode("utf-8", "replace") in SYNTHETIC_USERS:
                return m.group(0)
            c["user folder"] += 1
            return m.group(1) + m.group(2) + ph("user")
        data = USERS.sub(users, data)
        # BETA3-AUD-11 / RA-10: the user name outside profile paths (pytest-of-<name>, /home/<name>, an e-mail, a bare
        # name, after an escape sequence; any Unicode case; its XML-escaped form) and its 8.3 short forms
        text = data.decode("utf-8", "surrogateescape")
        # BETA3-RB-08: the computer name only as a token of its own (a common word such as SERVER is never rewritten
        # inside 'observers': the residual scan refuses that file instead)
        text, k = _name_rx(self.host).subn(lambda _m: ph("host").decode(), text)
        c["computer name"] += k
        forms = dict.fromkeys([self.user] + ([self.user.replace("&", "&amp;").replace("<", "&lt;")] if is_xml else []))
        for form in forms:
            text, k = _name_rx(form).subn(lambda _m: ph("user").decode(), text)
            c["user name"] += k
        short = _short83(self.user)
        if short is not None:
            text, k = short.subn(lambda _m: ph("user").decode(), text)
            c["user name (8.3)"] += k
        data = text.encode("utf-8", "surrogateescape")
        for t in self.temps:
            for form in (t, t.replace("\\", "/")):
                data = self._sub_ci(data, form, ph("TEMP"), c, "temp root")
        if is_xml:
            data, k = HOSTNAME.subn(b"", data)
            c["hostname attribute"] += k
        return data, c

    def scan(self, data: bytes, where: str) -> list[str]:
        """Hits of the build privacy scanner and of the beta.2 final-evidence scanner (never the matched text)."""
        hits: list[str] = []
        self.build._scan(data, self.build.identity_patterns(self.env), where, 0, hits)
        hits += [f"{where}: final-evidence pattern {i}" for i, rx in enumerate(self.final.BAD) if re.search(rx, data)]
        for m in USERS.finditer(data):
            if m.group(3).lower().decode("utf-8", "replace") not in SYNTHETIC_USERS:
                hits.append(f"{where}: a Users folder name")
        # BETA3-AUD-11 / RA-10 (fail closed): the identity itself, read from the environment (never hard-coded), anywhere -
        # glued to other text, in any case, with separators or line breaks inside it, after decoding XML / URL / \\u
        # escapes - is a hit; the tool then writes nothing
        readings = _decoded(data.decode("utf-8", "replace"))
        for what, value in (("user name", self.user), ("computer name (word)", self.host)):
            if any(_norm(value) in _norm(t) for t in readings):
                hits.append(f"{where}: the {what} (residual scan: any case, escapes decoded, separators ignored)")
        short = _short83(self.user, bounded=False)
        if short is not None and any(short.search(t) for t in readings):
            hits.append(f"{where}: the user name (8.3 short form)")
        return hits

    def positive_control(self) -> None:
        planted = (b'<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" tests="1" hostname="'
                   + self.host.encode() + b'"><testcase classname="tests.test_x" name="t" time="0.1"><skipped message="'
                   + self.home.encode() + b'\\x.py and C:/Users/' + self.user.encode() + b'/y on '
                   + self.host.lower().encode() + b'"/></testcase></testsuite></testsuites>')
        hits = self.scan(planted, "planted")
        need = ("computer name", "user folder", "home folder", "final-evidence pattern 3")
        missing = [w for w in need if not any(w in h for h in hits)]
        if missing:
            raise SystemExit(f"positive control FAILED: the scanners did not detect the planted {missing}")
        clean, _ = self.sanitize(planted, True)
        if self.scan(clean, "planted-sanitized"):
            raise SystemExit("positive control FAILED: the sanitized planted file still has identifiers")
        print(f"positive control: planted identifiers detected ({len(hits)} hits) and removed")


def _wellformed(data: bytes) -> bool:
    try:
        ET.fromstring(data)
        return True
    except ET.ParseError:
        return False


def outcomes(root: ET.Element) -> tuple[list[tuple], Counter]:
    """(node id, outcome, type, time) per testcase and the counts, with make_final_evidence.py's rules."""
    rows, c = [], Counter()
    for tc in root.iter("testcase"):
        o, typ = "passed", ""
        for ch in tc:
            if ch.tag in ("failure", "error"):
                o, typ = ch.tag, ch.get("type") or ""
            elif ch.tag == "skipped":
                typ = ch.get("type") or ""
                o = "xfailed" if "xfail" in typ else "skipped"
        rows.append((tc.get("classname"), tc.get("name"), o, typ, tc.get("time")))
        c[o] += 1
    return rows, c


def _refuse(problems: list[str]) -> int:
    print("SANITIZATION FAILED (nothing written):")
    for p in problems:
        print("  -", p)
    return 1


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("out_dir"); a.add_argument("files", nargs="+")
    a.add_argument("--groups-csv"); a.add_argument("--commit", action="append", default=[])
    a.add_argument("--manifest", default="MANIFEST.csv")
    args = a.parse_args(argv)
    # BETA3-RB-08 (stale outputs): OUT_DIR must be absent or hold nothing but the files THIS command writes (an earlier
    # run of the same command); those are deleted first, so after a refusal the folder holds no output of any run
    out = Path(args.out_dir)
    mine = {Path(f).name for f in args.files} | {args.manifest}
    if out.exists():
        other = sorted(p.name for p in out.iterdir() if p.name not in mine or not p.is_file()) if out.is_dir() else [out.name]
        if other:
            return _refuse([f"{out}: the output folder holds other files {other[:5]} (use an empty or new folder)"])
        for name in mine:
            (out / name).unlink(missing_ok=True)
    try:
        return _run(args, out)
    except SystemExit:
        raise
    except Exception as e:      # BETA3-RB-08: never a traceback; nothing has been written at this point
        return _refuse([f"unexpected {type(e).__name__} while sanitizing ({e})"])


def _run(args, out: Path) -> int:
    s = Sanitizer()
    s.positive_control()
    groups = {}
    if args.groups_csv:
        with open(args.groups_csv, newline="", encoding="utf-8") as fh:
            groups = {r["group"]: r for r in csv.DictReader(fh)}
    commits = dict(x.split("=", 1) for x in args.commit)
    problems, rows = [], []
    outputs = []        # BETA3-RA-10: written only after every check passed (nothing is written on a failure)
    for f in map(Path, args.files):
        raw = f.read_bytes()
        before = sha256(raw)
        is_xml = f.suffix.lower() == ".xml"
        clean, counts = s.sanitize(raw, is_xml)
        dest = out / f.name
        outputs.append((dest, clean))
        g = f.stem
        row = {"group": g, "kind": "junit" if is_xml else "console", "commit": commits.get(g, groups.get(g, {}).get("commit", "")),
               "original_file": f.name, "original_sha256": before, "sanitized_file": dest.name,
               "sanitized_sha256": sha256(clean), "replacements": "; ".join(f"{k} {v}" for k, v in sorted(counts.items()) if v)}
        if is_xml:
            try:
                r0, r1 = ET.fromstring(raw), ET.fromstring(clean)
            except ET.ParseError as e:      # BETA3-RA-10: parsed before anything is written; named, no traceback
                problems.append(f"{f.name}: not well-formed XML {'after' if _wellformed(raw) else 'before'} sanitizing "
                                f"({e})")
                rows.append(row)
                continue
            (o0, c0), (o1, c1) = outcomes(r0), outcomes(r1)
            if o0 != o1:
                problems.append(f"{f.name}: node ids / outcomes / types / times changed by sanitizing")
            for e0, e1 in zip(r0.iter("testsuite"), r1.iter("testsuite")):
                if {k: v for k, v in e0.attrib.items() if k != "hostname"} != dict(e1.attrib):
                    problems.append(f"{f.name}: testsuite attributes other than hostname changed")
            row.update(testcases=sum(c1.values()), passed=c1["passed"], skipped=c1["skipped"], xfailed=c1["xfailed"],
                       failed=c1["failure"], errors=c1["error"], node_ids_identical="yes" if o0 == o1 else "NO")
            want = groups.get(g)
            if groups:
                got = {k: str(row[k]) for k in ("testcases", "passed", "skipped", "xfailed", "failed", "errors")}
                ok = want is not None and all(want[k] == got[k] for k in got)
                row["groups_csv_match"] = "yes" if ok else "NO"
                if not ok:
                    problems.append(f"{f.name}: counts {got} differ from the groups CSV row {want}")
        else:
            l0, l1 = raw.splitlines(), clean.splitlines()
            summ = re.compile(rb"^=* ?\d+ (passed|failed|skipped|error|errors|xfailed|deselected)\b.* in [0-9.]+s")
            if len(l0) != len(l1) or [x for x in l0 if summ.match(x)] != [x for x in l1 if summ.match(x)]:
                problems.append(f"{f.name}: line count or pytest summary line changed by sanitizing")
        problems += s.scan(clean, dest.name)
        if sha256(f.read_bytes()) != before:
            problems.append(f"{f.name}: the ORIGINAL changed during the run")
        rows.append(row)
    cols = ["group", "kind", "commit", "original_file", "original_sha256", "sanitized_file", "sanitized_sha256",
            "testcases", "passed", "skipped", "xfailed", "failed", "errors", "node_ids_identical", "groups_csv_match",
            "replacements"]
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    manifest = buf.getvalue().encode("utf-8")
    problems += s.scan(manifest, args.manifest)
    if not problems:
        out.mkdir(parents=True, exist_ok=True)
        for dest, clean in outputs:
            dest.write_bytes(clean)
        (out / args.manifest).write_bytes(manifest)
    for r in rows:
        print(f"{r['sanitized_file']}: {r['sanitized_sha256'][:12]}  {r['replacements'] or 'no replacement'}"
              + (f"  testcases {r.get('testcases', '-')} groups_csv {r.get('groups_csv_match', '-')}"
                 if r["kind"] == "junit" else ""))
    if problems:
        return _refuse(problems)
    print(f"privacy scan: {len(rows) + 1} files clean (build scanner + final-evidence scanner); originals unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
