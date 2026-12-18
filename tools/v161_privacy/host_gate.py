"""Extended privacy gate (v1.6.1, FREEZE161-02): host, user-path, hostname-attribute and e-mail identifiers in public
assets and in git history. Complements tools/v160_closeout/identifier_gate.py (the withheld-folder token).

    python3 -I tools/v161_privacy/host_gate.py [--identity-file <private.json>] [--allow <allow.txt>]
            [--report <out.json>] [--list <assets.txt>] [--git <repo> --range <a..b>] [asset ...]
    python3 -I tools/v161_privacy/host_gate.py --self-test

Identifiers are taken from the RUNTIME environment (never from this repository, never printed or written):
  HOST       the machine's host name (COMPUTERNAME, else socket.gethostname()), anywhere, case-insensitive;
  USER_PATH  the Windows user name in path form (`Users\\<name>`, `Users/<name>`, `Users\\\\<name>`, `/home/<name>`) and
             the literal USERPROFILE path; the bare name is NOT searched (the public author first name, OWN-160-24);
  HOSTNAME_ATTR any `hostname="..."` attribute (pytest JUnit) whose value is not the neutral `REDACTED-HOST`;
  EMAIL      every e-mail of the private identity file (key "emails"), when --identity-file is given; plus the
             "computers" of that file under HOST.
Search: raw bytes (UTF-8 / Latin-1) and UTF-16-LE / -BE, decompressed zlib / gzip / bz2 / xz streams, ZIP member
names / comments, nested ZIPs at any depth (tools/v160_closeout/scan_identifier.Scanner, one authority). `--git`
scans every blob added or modified in the range and every commit message (author / committer lines are excluded:
the public commit identity is accepted, OWN-160-24).
`--allow` lines `CATEGORY|<member glob>` declare accepted residuals (e.g. a synthetic test address); a declared line
without a hit, or any other hit, fails. Report rows name category, asset / member, member SHA-256, encoding and count;
never the value. Exit 0 PASS, 1 FAIL, 2 usage / read error (fail closed). Standard library only.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import pathlib
import re
import socket
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v160_closeout"))
import scan_identifier as S  # noqa: E402

GATE_VERSION = "1.0.0"
NEUTRAL_HOST = b"REDACTED-HOST"
ATTR = re.compile(rb'hostname\s*=\s*["\']([^"\']*)["\']', re.I)
ATTR16 = [re.compile(b"".join(re.escape(bytes([c])) + b"\x00" for c in b"hostname=")),
          re.compile(b"".join(b"\x00" + re.escape(bytes([c])) for c in b"hostname="))]


def _ci(text: str) -> bytes:
    return b"".join(b"[" + bytes([c]).lower() + bytes([c]).upper() + b"]" if chr(c).isalpha() else re.escape(bytes([c]))
                    for c in text.encode("utf-8"))


def _forms(rx: bytes) -> dict[str, re.Pattern]:
    """UTF-8 pattern + UTF-16 forms built from a pattern made only of [xX] classes and escaped bytes."""
    atoms = re.findall(rb"\[..\]|\\.|.", rx, re.S)
    le = b"".join(a + b"\x00" for a in atoms)
    be = b"".join(b"\x00" + a for a in atoms)
    return {"utf8": re.compile(rx), "utf16le": re.compile(le), "utf16be": re.compile(be)}


class GateScanner(S.Scanner):
    """scan_identifier.Scanner with several categorised patterns and the hostname-attribute rule."""
    declared_values: frozenset = frozenset()   # exact hostname= values declared by `HOSTNAME_VALUE|<value>` allow lines

    def __init__(self, cats: dict[str, list[dict[str, re.Pattern]]]):
        self.token, self.context = "", False
        self.cats = cats
        self.hits: list[dict] = []
        self.declared_used: dict[str, int] = {}
        self.counts = {"archives": 0, "zip_containers": 0, "leaf_members": 0, "decoded_streams": 0,
                       "opaque_compressed_candidates": 0, "bytes_scanned": 0}

    def _mask(self, text: str) -> str:
        return text

    def _search(self, data: bytes, where: str, member_sha: str, layer: str) -> None:
        for cat, plist in self.cats.items():
            for pats in plist:
                for enc, pat in pats.items():
                    n = len(pat.findall(data))
                    if n:
                        self.hits.append({"category": cat, "member": where, "member_sha256": member_sha, "layer": layer,
                                          "encoding": enc, "count": n})
        bad = []
        for m in ATTR.finditer(data):
            v = m.group(1)
            if v == NEUTRAL_HOST:
                continue
            if v.decode("latin-1") in self.declared_values:      # reviewed non-identifying value (allow file)
                self.declared_used[v.decode("latin-1")] = self.declared_used.get(v.decode("latin-1"), 0) + 1
                continue
            bad.append(m)
        if bad:
            self.hits.append({"category": "HOSTNAME_ATTR", "member": where, "member_sha256": member_sha, "layer": layer,
                              "encoding": "utf8", "count": len(bad)})
        for pat in ATTR16:
            if pat.search(data):
                self.hits.append({"category": "HOSTNAME_ATTR", "member": where, "member_sha256": member_sha,
                                  "layer": layer, "encoding": "utf16", "count": len(pat.findall(data))})


def categories(host: str | None, user: str | None, profile: str | None, identity: dict | None) -> dict:
    cats: dict[str, list] = {"HOST": [], "USER_PATH": [], "EMAIL": []}
    hosts = [h for h in ([host] + list((identity or {}).get("computers", []))) if h and len(h) >= 3]
    for h in sorted(set(hosts)):
        cats["HOST"].append(_forms(_ci(h)))
    if user and len(user) >= 2:
        u = _ci(user)
        for sep in (b"\\", b"\\\\", b"/"):          # one backslash, two (JSON / escaped), slash
            cats["USER_PATH"].append(_forms(_ci("Users") + re.escape(sep) + u))
        cats["USER_PATH"].append(_forms(_ci("/home/") + u))
    if profile and len(profile) >= 4:
        cats["USER_PATH"].append(_forms(_ci(profile)))
        cats["USER_PATH"].append(_forms(_ci(profile.replace("\\", "/"))))
    for e in (identity or {}).get("emails", []):
        if e and "@" in e:
            cats["EMAIL"].append(_forms(_ci(e)))
    return cats


def runtime_identity() -> tuple[str | None, str | None, str | None]:
    host = os.environ.get("COMPUTERNAME") or socket.gethostname() or None
    user = os.environ.get("USERNAME") or os.environ.get("USER") or None
    prof = os.environ.get("USERPROFILE") or None
    return host, user, prof


def load_allow(path: str | None) -> list[tuple[str, str]]:
    """`CATEGORY|<member glob>` lines, plus `HOSTNAME_VALUE|<exact value>` lines that declare one reviewed,
    non-identifying hostname= value (e.g. a historical placeholder); an unused declaration fails the gate."""
    if not path:
        return []
    out = []
    for ln in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            cat, _s, glob = ln.partition("|")
            out.append((cat.strip(), glob.strip()))
    return out


def git_items(repo: str, rng: str):
    """(label, bytes) for every blob added / modified in the range and every commit message (no author lines)."""
    raw = subprocess.run(["git", "-C", repo, "log", "--raw", "--no-abbrev", "--no-renames", "--format=%H", rng],
                         capture_output=True, check=True).stdout.decode("utf-8", "replace")
    blobs, commit = {}, ""
    for ln in raw.splitlines():
        if re.fullmatch(r"[0-9a-f]{40}", ln):
            commit = ln
        elif ln.startswith(":"):
            meta, _t, path = ln.partition("\t")
            new = meta.split()[3]
            if new != "0" * 40 and new not in blobs:
                blobs[new] = f"git:{commit[:12]}:{path}"
    for sha, label in blobs.items():
        yield label, subprocess.run(["git", "-C", repo, "cat-file", "blob", sha], capture_output=True, check=True).stdout
    for c in subprocess.run(["git", "-C", repo, "rev-list", rng], capture_output=True, check=True).stdout.decode().split():
        msg = subprocess.run(["git", "-C", repo, "log", "-1", "--format=%B", c], capture_output=True, check=True).stdout
        yield f"git:{c[:12]}:<message>", msg


def run(items, cats, allow) -> dict:
    hits, per, n = [], [], 0
    values = frozenset(g for c, g in allow if c == "HOSTNAME_VALUE")
    allow = [(c, g) for c, g in allow if c != "HOSTNAME_VALUE"]
    value_used: dict[str, int] = {}
    for label, data in items:
        sc = GateScanner(cats)
        sc.declared_values, sc.declared_used = values, value_used
        sc.dispatch(data, label)
        n += 1
        per.append({"asset": label, "sha256": hashlib.sha256(data).hexdigest(), "hits": len(sc.hits)}) \
            if not label.startswith("git:") else None
        hits += sc.hits
    allowed, used = [], set()
    for h in hits:
        rule = next(((c, g) for c, g in allow if c == h["category"] and fnmatch.fnmatchcase(h["member"], g)), None)
        if rule:
            used.add(rule)
            allowed.append(h)
    unexpected = [h for h in hits if h not in allowed]
    unused = [f"{c}|{g}" for c, g in allow if (c, g) not in used] + \
        [f"HOSTNAME_VALUE|{v}" for v in sorted(values) if v not in value_used]
    verdict = "FAIL" if unexpected or unused else "PASS"
    return {"gate": GATE_VERSION, "verdict": verdict, "items_scanned": n, "per_asset": [p for p in per if p],
            "categories_searched": {k: len(v) for k, v in cats.items()} | {"HOSTNAME_ATTR": 1},
            "hits": unexpected, "allowed_hits": allowed, "allow_unused": unused,
            "declared_hostname_values": dict(sorted(value_used.items()))}


def self_test() -> int:
    import io
    import zipfile
    cats = categories("Probe-Host7", "Probeuser", "C:\\Users\\Probeuser", {"emails": ["probe.person@example.invalid"]})
    def z(members):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as zz:
            for k, v in members.items():
                zz.writestr(k, v)
        return b.getvalue()
    junit = b'<testsuite name="pytest" timestamp="2026-01-01T00:00:00" hostname="PROBE-HOST7"><testcase/></testsuite>'
    clean = b'<testsuite name="pytest" timestamp="2026-01-01T00:00:00" hostname="REDACTED-HOST"><testcase/></testsuite>'
    cases = [("planted junit in nested zip", z({"a/b.zip": z({"native_results/junit.xml": junit})}), {"HOST", "HOSTNAME_ATTR"}),
             ("other hostname value", b'hostname="build-agent-1"', {"HOSTNAME_ATTR"}),
             ("neutral junit", z({"junit.xml": clean}), set()),
             ("user path", b"C:\\\\Users\\\\probeuser\\\\x", {"USER_PATH"}),
             ("user path utf16", "C:/Users/Probeuser/x".encode("utf-16-le"), {"USER_PATH"}),
             ("user path single backslash", b"C:\\Users\\Probeuser\\Desktop", {"USER_PATH"}),
             ("user path utf16 backslash", "C:\\Users\\Probeuser\\x".encode("utf-16-le"), {"USER_PATH"}),
             ("bare first name", b"Copyright Probeuser", set()),
             ("e-mail", b"mail: PROBE.person@example.invalid", {"EMAIL"}),
             ("host in gzip", __import__("gzip").compress(b"x probe-host7 y"), {"HOST"})]
    bad = []
    for name, data, want in cases:
        got = {h["category"] for h in run([(name, data)], cats, [])["hits"]}
        if got != want:
            bad.append((name, sorted(want), sorted(got)))
    r = run([("t/x.py", b"probe.person@example.invalid")], cats, [("EMAIL", "t/x.py")])
    if r["verdict"] != "PASS" or run([("t/y.py", b"ok")], cats, [("EMAIL", "t/x.py")])["verdict"] != "FAIL":
        bad.append(("allow list", "PASS / unused FAIL", r["verdict"]))
    if bad:
        print("self-test FAILED:", bad)
        return 1
    print(f"self-test passed ({len(cases)} cases + allow rules)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--identity-file")
    ap.add_argument("--allow")
    ap.add_argument("--report")
    ap.add_argument("--list")
    ap.add_argument("--git")
    ap.add_argument("--range")
    ap.add_argument("assets", nargs="*")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    host, user, prof = runtime_identity()
    if not host:
        print("ERROR: no host name in the runtime environment (fail closed)")
        return 2
    ident = json.loads(pathlib.Path(a.identity_file).read_text(encoding="utf-8")) if a.identity_file else None
    cats = categories(host, user, prof, ident)
    paths = list(a.assets) + ([ln.strip() for ln in pathlib.Path(a.list).read_text(encoding="utf-8").splitlines()
                               if ln.strip()] if a.list else [])
    if not paths and not a.git:
        print("ERROR: nothing to scan (fail closed)")
        return 2
    def items():
        for p in paths:
            yield pathlib.Path(p).name, pathlib.Path(p).read_bytes()
        if a.git:
            yield from git_items(a.git, a.range)
    try:
        rep = run(items(), cats, load_allow(a.allow))
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"ERROR: {type(e).__name__}")
        return 2
    if a.report:
        pathlib.Path(a.report).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print(f"host gate {GATE_VERSION}: {rep['verdict']} - {rep['items_scanned']} items, {len(rep['hits'])} hit rows, "
          f"{len(rep['allowed_hits'])} allowed, unused allow lines {rep['allow_unused']}")
    for h in rep["hits"][:40]:
        print(f"  HIT {h['category']} {h['member']} ({h['encoding']}, x{h['count']})")
    return 0 if rep["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
