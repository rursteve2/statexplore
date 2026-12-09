"""Sanitized copies of raw pytest JUnit XML and console logs for publication (beta.3 correction request: "provide
missing Beta.2 raw sanitized JUnit if available; preserve originals").

    python tools/sanitize_junit.py OUT_DIR FILE... [--groups-csv suite_groups.csv] [--commit GROUP=COMMIT ...]
                                   [--manifest NAME.csv]

Each FILE (a group's `.xml` JUnit or `.txt` console log; the group is the file stem) is copied to OUT_DIR with:

  (placeholders are XML-escaped in a JUnit file: &lt;user&gt;, so the copy stays well-formed)
  computer name     the builder's COMPUTERNAME, anywhere (any case)                  -> <host>
  user profile      USERPROFILE (back- or forward-slash form)                        -> C:\\Users\\<user>
  user folders      Users\\<name>\\ / Users/<name>/ for any name except the synthetic test names the suite itself uses
                    (Probeuser, <you>, <user>) and the system folders Public / Default -> Users\\<user>\\
  host attribute    the JUnit `hostname="..."` attribute of a testsuite                -> removed
  temp roots        TEMP / TMP of this run (when outside the profile)                 -> <TEMP>
  user name         BETA3-AUD-11: USERNAME anywhere else as a whole word (any case: pytest-of-<name>,
                    /home/<name>, <name>@..., a bare name) and its 8.3 short form (NAME~1) -> <user>

and nothing else: node ids, outcomes, durations, skip / xfail reasons and messages are kept byte for byte (verified:
the per-testcase (node id, outcome, type, time) list of the copy equals the original's, every testsuite attribute
except hostname is unchanged, and a console keeps its line count and summary line). Identity values are read from the
environment (never hard-coded, never printed or written): run it under the account whose files they are.

Verification, all required for exit 0:
  positive control  a planted copy (profile path, Users\\<USERNAME>, COMPUTERNAME, hostname attribute) is detected by
                    both scanners and is clean after sanitizing;
  scanners          the build privacy scanner (packaging/build.py identity_patterns / _scan: escaped and UTF-16 forms)
                    and the beta.2 final-evidence scanner (docs/v1.4.0-beta.2/final_evidence/make_final_evidence.py
                    BAD) find nothing in OUT_DIR, and USERNAME / COMPUTERNAME occur nowhere as a whole word;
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


def _word(value: str) -> re.Pattern:
    """`value` as a whole word, any case: not preceded or followed by a letter or digit (BETA3-AUD-11)."""
    return re.compile(rb"(?i)(?<![A-Za-z0-9])" + re.escape(value.encode("utf-8")) + rb"(?![A-Za-z0-9])")


def _short83(user: str) -> re.Pattern | None:
    """Windows 8.3 short form of a long profile folder name (ZEDPER~1)."""
    base = re.sub(r"[^A-Za-z0-9]", "", user).upper()
    if len(user) <= 8 and base == user.upper():
        return None
    return re.compile(rb"(?i)(?<![A-Za-z0-9])" + re.escape(base[:6].encode()) + rb"~\d(?![0-9])")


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
        data = self._sub_ci(data, self.host, ph("host"), c, "computer name")
        # BETA3-AUD-11: the user name outside profile paths (pytest-of-<name>, /home/<name>, an e-mail, a bare name)
        data, k = _word(self.user).subn(lambda _m: ph("user"), data)
        c["user name"] += k
        short = _short83(self.user)
        if short is not None:
            data, k = short.subn(lambda _m: ph("user"), data)
            c["user name (8.3)"] += k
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
        # BETA3-AUD-11: the identity itself, read from the environment (never hard-coded), anywhere as a whole word
        for what, value in (("user name", self.user), ("computer name (word)", self.host)):
            if _word(value).search(data):
                hits.append(f"{where}: the {what}")
        short = _short83(self.user)
        if short is not None and short.search(data):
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


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("out_dir"); a.add_argument("files", nargs="+")
    a.add_argument("--groups-csv"); a.add_argument("--commit", action="append", default=[])
    a.add_argument("--manifest", default="MANIFEST.csv")
    args = a.parse_args(argv)
    s = Sanitizer()
    s.positive_control()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    groups = {}
    if args.groups_csv:
        with open(args.groups_csv, newline="", encoding="utf-8") as fh:
            groups = {r["group"]: r for r in csv.DictReader(fh)}
    commits = dict(x.split("=", 1) for x in args.commit)
    problems, rows = [], []
    for f in map(Path, args.files):
        raw = f.read_bytes()
        before = sha256(raw)
        is_xml = f.suffix.lower() == ".xml"
        clean, counts = s.sanitize(raw, is_xml)
        dest = out / f.name
        dest.write_bytes(clean)
        g = f.stem
        row = {"group": g, "kind": "junit" if is_xml else "console", "commit": commits.get(g, groups.get(g, {}).get("commit", "")),
               "original_file": f.name, "original_sha256": before, "sanitized_file": dest.name,
               "sanitized_sha256": sha256(clean), "replacements": "; ".join(f"{k} {v}" for k, v in sorted(counts.items()) if v)}
        if is_xml:
            r0, r1 = ET.fromstring(raw), ET.fromstring(clean)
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
    with open(out / args.manifest, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    problems += s.scan((out / args.manifest).read_bytes(), args.manifest)
    for r in rows:
        print(f"{r['sanitized_file']}: {r['sanitized_sha256'][:12]}  {r['replacements'] or 'no replacement'}"
              + (f"  testcases {r['testcases']} groups_csv {r.get('groups_csv_match', '-')}" if r["kind"] == "junit" else ""))
    if problems:
        print("SANITIZATION FAILED:")
        for p in problems:
            print("  -", p)
        return 1
    print(f"privacy scan: {len(rows) + 1} files clean (build scanner + final-evidence scanner); originals unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
