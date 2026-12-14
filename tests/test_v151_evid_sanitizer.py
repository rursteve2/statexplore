"""SX150-EVD-001 (v1.5.1, workstream evid): format-aware public derivatives of qualification evidence.

The v1.5.0 release packager (release/mk_release_v150.py, outside the repository) replaced the builder's identity by
`<host>` / `<user>` inside every text member and re-compressed every nested ZIP without re-issuing manifests: 27 XML
members of the public Q1 / Q2 archives stopped parsing and 39 manifest lines stopped verifying.
tools/sanitize_evidence_v151.py replaces that step.

Independent oracle: the checks below never call the tool's own verifier. They parse with the standard library
(xml.etree / json / csv), recompute SHA-256 with hashlib, count JUnit outcomes themselves and search identities with a
plain case-insensitive substring scan over every member at every depth (the same rules as the auditor's
evidence_probe.py: ET.fromstring of every .xml, every `SHA256SUMS.txt` line re-hashed). Synthetic identities only.

Red run: SX_EVID_TOOL_ROOT pointing at the released 241076d tree (which has no format-aware sanitizer) makes every
test fail; the characterization test of the v1.5.0 packager shows the oracle detects the original defect.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL_ROOT = Path(os.environ.get("SX_EVID_TOOL_ROOT", REPO))
TOOL = TOOL_ROOT / "tools" / "sanitize_evidence_v151.py"

USER, HOST, MAIL = "Qzxuserx", "WS-QZX12345", "qzx.mail@mailhost-test.net"
ENV = {"USERNAME": USER, "COMPUTERNAME": HOST, "USERPROFILE": f"C:\\Users\\{USER}"}
sha = lambda b: hashlib.sha256(b).hexdigest()


@pytest.fixture(scope="module")
def sev():
    if not TOOL.is_file():
        pytest.fail(f"SX150-EVD-001: no format-aware evidence sanitizer at {TOOL}")
    spec = importlib.util.spec_from_file_location("sev_v151_test", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sev_v151_test"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def ident(sev, tmp_path):
    f = tmp_path / "identity.json"
    f.write_text(json.dumps({"emails": [MAIL]}), encoding="utf-8")
    return sev.Identity.load(env=ENV, identity_file=str(f))


# ---- synthetic evidence --------------------------------------------------------------------------------------------
def junit(host: str, user: str) -> bytes:
    return (f'<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests"><testsuite name="pytest" errors="0" '
            f'failures="1" skipped="1" tests="4" hostname="{host}">'
            f'<testcase classname="tests.a" name="t1" time="0.1" />'
            f'<testcase classname="tests.a" name="t2"><skipped type="pytest.skip" message="needs C:\\Users\\{user}\\data">'
            f'skip</skipped></testcase>'
            f'<testcase classname="tests.a" name="t3"><failure message="x">C:\\Users\\{user}\\x &amp; y</failure></testcase>'
            f'<testcase classname="tests.b" name="t4"><system-out><![CDATA[run by {user} on {host}]]></system-out>'
            f'</testcase></testsuite></testsuites>').encode()


def zbytes(members: dict[str, bytes], manifest: str | None = "SHA256SUMS.txt") -> bytes:
    if manifest:
        members = dict(members)
        members[manifest] = "".join(f"{sha(b)}  {n}\n" for n, b in members.items()).encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in members.items():
            z.writestr(zipfile.ZipInfo(n, date_time=(2026, 12, 13, 1, 2, 3)), b)
    return buf.getvalue()


def evidence(user=USER, host=HOST) -> bytes:
    clean_nested = zbytes({"cases/c1/result.json": b'{"estimate": 1.25, "path": "C:\\\\Users\\\\Probeuser\\\\a.csv"}',
                           "cases/c1/plot.png": b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4})
    dirty_nested = zbytes({"env.txt": f"PY=C:\\Users\\{user}\\venv\\python.exe\r\nHOST={host}\r\n".encode(),
                           "suite/junit.xml": junit(host, user)}, manifest="RESULT_SHA256SUMS.txt")
    adverse = zbytes({"a.txt": b"payload", "RESULT_SHA256SUMS.txt": b"0" * 64 + b"  a.txt\n"}, manifest=None)
    return zbytes({
        "suite_g1/junit.xml": junit(host, user),
        "suite_g1/collection.json": json.dumps({"python": f"C:\\Users\\{user}\\py.exe", "host": host,
                                                "nodes": ["tests/test_a.py::t1"], "synthetic": "C:/Users/me/a.csv"},
                                               indent=1).encode(),
        "suite_g1/rows.csv": f'id,note\r\n1,"C:\\Users\\{user}\\data, with comma"\r\n2,"say ""hi"" {host}"\r\n'.encode(),
        "suite_g1/events.jsonl": "\n".join(json.dumps({"i": i, "who": user}) for i in range(3)).encode(),
        "config/ata_env.txt": f"MAIL={MAIL}\nPY=C:\\Users\\{user}\\AppData\\py.exe\n".encode(),
        "config/utf16.log": f"host {host} user folder C:\\Users\\{user}\\x".encode("utf-16"),
        "ata/clean.zip": clean_nested,
        "ata/dirty.zip": dirty_nested,
        "ata_adverse/bad_checksum.zip": adverse,
        "session.json": b'{"run_id": "abc", "status": "REVIEW_REQUIRED"}',
    })


def walk(raw: bytes, where="") -> dict[str, bytes]:
    out = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for i in z.infolist():
            b = z.read(i)
            out[f"{where}{i.filename}"] = b
            if b[:4] == b"PK\x03\x04":
                out.update(walk(b, f"{where}{i.filename}!"))
    return out


def oracle_identity_hits(raw: bytes) -> list[str]:
    hits = []
    for n, b in walk(raw).items():
        texts = [b.lower()]
        if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
            texts.append(b.decode("utf-16").lower().encode())
        for v in (USER, HOST, MAIL):
            if any(v.lower().encode() in t for t in texts):
                hits.append(f"{n}: {v[:2]}…")
    return hits


def oracle_parse_errors(raw: bytes) -> list[str]:
    bad = []
    for n, b in walk(raw).items():
        try:
            if n.endswith(".xml"):
                ET.fromstring(b)
            elif n.endswith(".json"):
                json.loads(b.decode("utf-8-sig"))
            elif n.endswith(".jsonl"):
                [json.loads(l) for l in b.decode("utf-8-sig").splitlines() if l.strip()]
            elif n.endswith(".csv"):
                list(csv.reader(io.StringIO(b.decode("utf-8-sig"), newline=""), strict=True))
        except (ET.ParseError, ValueError, csv.Error) as e:
            bad.append(f"{n}: {e}")
    return bad


def oracle_manifest_mismatches(raw: bytes) -> list[str]:
    """every *SHA256SUMS.txt line of every (nested) archive, re-hashed (evidence_probe.py rule, at every depth)."""
    bad = []

    def one(data, where):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = set(z.namelist())
            for n in names:
                b = z.read(n)
                if b[:4] == b"PK\x03\x04":
                    one(b, f"{where}{n}!")
                if n.endswith("SHA256SUMS.txt"):
                    folder = n.rsplit("/", 1)[0] + "/" if "/" in n else ""
                    for line in b.decode("utf-8-sig").splitlines():
                        parts = line.split(None, 1)
                        if len(parts) != 2 or len(parts[0]) != 64:
                            continue
                        path = folder + parts[1].lstrip("*")
                        if path not in names or sha(z.read(path)) != parts[0]:
                            bad.append(f"{where}{path}")
    one(raw, "")
    return bad


def oracle_junit(b: bytes) -> tuple:
    r = ET.fromstring(b)
    out = []
    for tc in r.iter("testcase"):
        kids = {k.tag for k in tc}
        out.append((tc.get("classname"), tc.get("name"),
                    "error" if "error" in kids else "failure" if "failure" in kids else
                    "skipped" if "skipped" in kids else "passed"))
    return tuple(out)


def oracle_redact(s: str) -> str:
    s = re.sub(re.escape(MAIL), "REDACTED-EMAIL", s, flags=re.I)
    s = re.sub(re.escape(HOST), "REDACTED-COMPUTER", s, flags=re.I)
    return re.sub(re.escape(USER), "REDACTED-USER", s, flags=re.I)


def v150_packager(raw: bytes) -> bytes:
    """The v1.5.0 release step (mk_release_v150.py sub() / sanitize_zip()), with the synthetic identity."""
    subs = [(HOST.encode(), b"<host>"), (HOST.lower().encode(), b"<host>"), (USER.encode(), b"<user>"),
            (USER.lower().encode(), b"<user>")]
    text = (".txt", ".csv", ".json", ".xml", ".md", ".log", ".jsonl", "")

    def sub(d):
        for a, b in subs:
            d = d.replace(a, b)
        return d

    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as zi, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zo:
        for info in zi.infolist():
            d = zi.read(info)
            if info.filename.lower().endswith(".zip"):
                d = v150_packager(d)
            elif Path(info.filename).suffix in text:
                d = sub(d)
            zi2 = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi2.compress_type = zipfile.ZIP_DEFLATED                  # as mk_release_v150.py did
            zo.writestr(zi2, d)
    return buf.getvalue()


# ---- tests -------------------------------------------------------------------------------------------------------------
def test_SX150_EVD_001_oracle_detects_v150_packager_defect():
    """Characterization of the released behaviour: the v1.5.0 packager's output fails the oracle (malformed XML and
    manifest mismatches, here also a nested ZIP whose bytes changed although nothing in it needed redaction)."""
    raw = evidence()
    old = v150_packager(raw)
    errors = oracle_parse_errors(old)
    assert any(e.startswith("suite_g1/junit.xml") for e in errors)
    assert any(e.startswith("ata/dirty.zip!suite/junit.xml") for e in errors)
    mism = oracle_manifest_mismatches(old)
    assert "suite_g1/junit.xml" in mism and "ata/clean.zip" in mism      # clean nested zip re-compressed
    assert not oracle_parse_errors(raw) and set(oracle_manifest_mismatches(raw)) == {"ata_adverse/bad_checksum.zip!a.txt"}


def test_SX150_EVD_001_derivative_parses_and_equals_redacted_original(sev, ident):
    raw = evidence()
    new, summary, rows = sev.sanitize_archive(raw, "Q.zip", ident)
    assert oracle_parse_errors(new) == []
    o, n = walk(raw), walk(new)
    assert set(o) == set(n)                                           # no member added, dropped or renamed
    for name in o:
        if name.endswith(".xml"):
            eo, en = ET.fromstring(o[name]), ET.fromstring(n[name])
            assert [(e.tag, {k: oracle_redact(v) for k, v in e.attrib.items()}, oracle_redact(e.text or ""),
                     oracle_redact(e.tail or "")) for e in eo.iter()] == \
                   [(e.tag, e.attrib, e.text or "", e.tail or "") for e in en.iter()]
            assert oracle_junit(o[name]) == oracle_junit(n[name])
        elif name.endswith(".json"):
            assert json.loads(oracle_redact(json.dumps(json.loads(o[name])))) == json.loads(n[name])
        elif name.endswith(".csv"):
            ro = list(csv.reader(io.StringIO(o[name].decode(), newline="")))
            rn = list(csv.reader(io.StringIO(n[name].decode(), newline="")))
            assert [[oracle_redact(c) for c in r] for r in ro] == rn
    # the hostname attribute keeps its place, with an XML-valid token; the synthetic Probeuser / me paths stay
    assert b'hostname="REDACTED-COMPUTER"' in n["suite_g1/junit.xml"]
    assert b"Probeuser" in n["ata/clean.zip!cases/c1/result.json"] and b"C:/Users/me/a.csv" in n["suite_g1/collection.json"]
    assert summary["junit_totals_original"] == summary["junit_totals_public"] == \
        {"files": 2, "tests": 8, "passed": 4, "skipped": 2, "failures": 2, "errors": 0}


def test_SX150_EVD_001_manifests_reissued_identity_members_byte_identical(sev, ident):
    raw = evidence()
    new, summary, rows = sev.sanitize_archive(raw, "Q.zip", ident)
    # only the deliberate adverse control (wrong on purpose in the original) still mismatches - declared, not fixed
    assert oracle_manifest_mismatches(new) == ["ata_adverse/bad_checksum.zip!a.txt"]
    assert [e["problem"] for e in summary["pre_existing_original_problems"]] == \
        ["manifest mismatch Q.zip!ata_adverse/bad_checksum.zip!RESULT_SHA256SUMS.txt: a.txt"]
    o, n = walk(raw), walk(new)
    for name in ("ata/clean.zip", "ata_adverse/bad_checksum.zip", "session.json", "ata/clean.zip!cases/c1/plot.png"):
        assert o[name] == n[name]
    assert o["ata/dirty.zip"] != n["ata/dirty.zip"]
    changed = sorted(r["container"] + "!" + r["original_member"] for r in rows if r["transform"] != "identity")
    assert changed == sorted(["Q.zip!suite_g1/junit.xml", "Q.zip!suite_g1/collection.json", "Q.zip!suite_g1/rows.csv",
                              "Q.zip!suite_g1/events.jsonl", "Q.zip!config/ata_env.txt", "Q.zip!config/utf16.log",
                              "Q.zip!ata/dirty.zip", "Q.zip!SHA256SUMS.txt", "Q.zip!ata/dirty.zip!env.txt",
                              "Q.zip!ata/dirty.zip!suite/junit.xml", "Q.zip!ata/dirty.zip!RESULT_SHA256SUMS.txt"])


def test_SX150_EVD_001_ledger_maps_every_member(sev, ident, tmp_path):
    src, dst, led = tmp_path / "orig.zip", tmp_path / "public.zip", tmp_path / "ledger.csv"
    src.write_bytes(evidence())
    before = sha(src.read_bytes())
    sev.sanitize_file(src, dst, ident, led)
    assert sha(src.read_bytes()) == before                           # the original is only read
    rows = list(csv.DictReader(open(led, encoding="utf-8")))
    o, n = walk(src.read_bytes()), walk(dst.read_bytes())
    listed = {(r["container"], r["original_member"]) for r in rows}
    for name in o:
        parts = name.split("!")
        assert ("!".join(["public.zip"] + parts[:-1]), parts[-1]) in listed, name
    for r in rows:
        key = "!".join(r["container"].split("!")[1:] + [r["original_member"]])
        assert sha(o[key]) == r["original_sha256"] and sha(n[key]) == r["public_sha256"]
        assert (r["transform"] == "identity") == (o[key] == n[key])
    rep = sev.compare(src, dst, led, ident)
    assert rep["ok"], rep["problems"]


def test_SX150_EVD_001_no_identity_left_positive_control(sev, ident):
    raw = evidence()
    assert len(oracle_identity_hits(raw)) >= 8                       # positive control of the oracle itself
    new, _s, _r = sev.sanitize_archive(raw, "Q.zip", ident)
    assert oracle_identity_hits(new) == []
    assert sev.Scanner(ident).positive_control() == []               # the tool's own scan detects every planted form


def test_SX150_EVD_001_binary_member_with_identity_is_refused(sev, ident, tmp_path):
    raw = zbytes({"a/plot.png": b"\x89PNG\r\n\x1a\n\x00\x00" + f"C:\\Users\\{USER}\\x".encode() + b"\x00\xff"})
    with pytest.raises(sev.Refused) as e:
        sev.sanitize_archive(raw, "Q.zip", ident)
    assert e.value.rid == "SX-EVID-BINARY-IDENTITY"


def test_SX150_EVD_001_glued_identity_fails_closed(sev, ident):
    """A name glued to other letters is not rewritten (it could be another word); the derivative's privacy check then
    refuses instead of publishing it."""
    raw = zbytes({"log.txt": f"user x{USER}y here".encode()})
    with pytest.raises(sev.Refused) as e:
        sev.sanitize_archive(raw, "Q.zip", ident)
    assert e.value.rid == "SX-EVID-DERIVATIVE-INVALID"


def test_SX150_EVD_001_entity_hidden_identity_detected(sev, ident):
    x = f'<a b="&#{ord(USER[0])};{USER[1:]}"/>'.encode()
    rep = sev.verify_bytes(zbytes({"r.xml": x}), "Q.zip", sev.Scanner(ident))
    assert not rep["ok"] and any("parsed string" in h for h in rep["privacy_hits"])


def test_SX150_EVD_001_short_or_unsafe_identity_refused(sev):
    with pytest.raises(sev.Refused) as e:
        sev.Identity.load(env={"USERNAME": "abc"})
    assert e.value.rid == "SX-EVID-SHORT-IDENTITY"
    with pytest.raises(sev.Refused) as e:
        sev.Identity.load(env={"USERNAME": "ab<cd>ef"})
    assert e.value.rid == "SX-EVID-IDENTITY-CHARS"
    with pytest.raises(sev.Refused) as e:
        sev.Identity.load(env={})
    assert e.value.rid == "SX-EVID-NO-IDENTITY"


def test_SX150_EVD_001_cli_sanitize_verify_counts(sev, tmp_path):
    src, dst, led = tmp_path / "orig.zip", tmp_path / "pub.zip", tmp_path / "l.csv"
    old = tmp_path / "v150.zip"
    src.write_bytes(evidence()); old.write_bytes(v150_packager(evidence()))
    idf = tmp_path / "id.json"
    idf.write_text(json.dumps({"emails": [MAIL]}), encoding="utf-8")
    env = {**os.environ, **ENV}
    run = lambda *a: subprocess.run([sys.executable, "-I", str(TOOL), "--identity-file", str(idf), *a],
                                    capture_output=True, text=True, env=env, timeout=300)
    r = run("sanitize", str(src), str(dst), "--ledger", str(led), "--report", str(tmp_path / "r.json"))
    assert r.returncode == 0, r.stderr
    r2 = run("sanitize", str(src), str(dst), "--ledger", str(led))
    assert r2.returncode == 2 and "SX-EVID-OUTPUT-EXISTS" in r2.stderr
    r3 = run("sanitize", str(src), str(src), "--ledger", str(led), "--force")
    assert r3.returncode == 2 and "SX-EVID-IN-PLACE" in r3.stderr
    exp = tmp_path / "exp.json"
    exp.write_text(json.dumps(json.loads((tmp_path / "r.json").read_text())["pre_existing_original_problems"]))
    ok = run("verify", str(dst), "--expect", str(exp))
    assert ok.returncode == 0, ok.stdout
    assert "positive control: all forms detected" in ok.stdout
    bad = run("verify", str(old))
    assert bad.returncode == 1 and "ParseError" in bad.stdout and "manifest mismatch" in bad.stdout
    c = run("counts", str(dst))
    assert json.loads(c.stdout)["tests"] == 8 and json.loads(c.stdout)["skipped"] == 2


def test_SX150_EVD_001_pre_existing_problem_declared_for_archive_inside_archive(sev, ident):
    """The container name of an archive packed inside the public evidence ZIP contains '!'; the adverse control's
    pre-existing manifest mismatch must still be recognised as pre-existing (not refused, not fixed)."""
    new, summary, _r = sev.sanitize_archive(evidence(), "Evidence.zip!E/qualification/Q2.zip", ident)
    assert [e["problem"] for e in summary["pre_existing_original_problems"]] == [
        "manifest mismatch Evidence.zip!E/qualification/Q2.zip!ata_adverse/bad_checksum.zip!RESULT_SHA256SUMS.txt: a.txt"]
    assert oracle_manifest_mismatches(new) == ["ata_adverse/bad_checksum.zip!a.txt"]


# ---- release-records review R-04 / R-05 (2026-12-14): further leak forms and the private allow list -------------------
SHORT = USER[:6].upper() + "~1"                    # Windows 8.3 short form of the synthetic account folder
LEAKS = {   # form -> member bytes; none may pass the strict verifier
    "own 8.3 short path": f"C:\\Users\\{SHORT}\\AppData\\x".encode(),
    "own 8.3 short path, JSON-escaped": f'{{"p": "C:\\\\Users\\\\{SHORT}\\\\x"}}'.encode(),
    "other account 8.3": b"C:\\Users\\PROBEP~1\\x",
    "WSL home": b"/home/probeotherx/project/x",
    "WSL UNC home": b"\\\\wsl.localhost\\Ubuntu\\home\\probeotherx\\x",
    "non-ASCII account": "C:\\Users\\Zo\u00eb Probe\\x".encode(),
    "Windows SID": b"owner S-1-5-21-1111111111-2222222222-3333333333-1001 x",
    "OneDrive organisation": b"C:\\Users\\REDACTED-USER\\OneDrive - Probe Org Ltd\\x",
}


@pytest.mark.parametrize("form", sorted(LEAKS))
def test_SX151_EVID_R04_strict_verify_flags_further_leak_forms(sev, ident, form):
    for raw in (zbytes({"log.txt": LEAKS[form]}), zbytes({"inner.zip": zbytes({"log.txt": LEAKS[form]})})):
        rep = sev.verify_bytes(raw, "Q.zip", sev.Scanner(ident))
        assert not rep["ok"] and rep["privacy_hits"], form
    # positive control: the same archive without the leak verifies
    assert sev.verify_bytes(zbytes({"log.txt": b"C:\\Users\\REDACTED-USER\\x"}), "Q.zip", sev.Scanner(ident))["ok"]


def test_SX151_EVID_R04_own_short_form_sid_and_organisation_are_redacted(sev, ident):
    doc = {"path": f"C:\\Users\\{SHORT}\\AppData\\Local\\Temp", "owner": "S-1-5-21-1111111111-2222222222-3333333333-1001",
           "docs": f"C:\\Users\\{USER}\\OneDrive - Probe Org Ltd\\Documents", "n": 3}
    raw = zbytes({"a/info.json": json.dumps(doc).encode(), "a/log.txt": f"tmp C:\\Users\\{SHORT}\\x".encode()})
    new, summary, _rows = sev.sanitize_archive(raw, "Q.zip", ident)
    with zipfile.ZipFile(io.BytesIO(new)) as z:                     # independent oracle: stdlib parse + substring scan
        got = json.loads(z.read("a/info.json"))
        text = (z.read("a/info.json") + z.read("a/log.txt")).decode().lower()
    for leaked in (SHORT.lower(), USER.lower(), "s-1-5-21-", "probe org"):
        assert leaked not in text, leaked
    assert got["n"] == 3 and got["owner"] == "REDACTED-SID" and got["docs"].endswith("OneDrive - REDACTED-ORG\\Documents")
    assert summary["verification"]["ok"]


def test_SX151_EVID_R04_unknown_account_folder_fails_closed(sev, ident):
    """Another account's folder cannot be redacted (it is not a known identity): the run refuses instead of
    publishing it."""
    with pytest.raises(sev.Refused) as e:
        sev.sanitize_archive(zbytes({"log.txt": b"/home/probeotherx/x"}), "Q.zip", ident)
    assert e.value.rid == "SX-EVID-DERIVATIVE-INVALID"


def test_SX151_EVID_R05_public_fixture_folder_allowed_only_through_the_private_identity_file(sev, tmp_path):
    folder = "Fixturefolderx_"
    raw = zbytes({"log.txt": f"C:\\Users\\{folder}\\OneDrive\\x".encode()})
    plain = sev.Identity.load(env=ENV)
    assert not sev.verify_bytes(raw, "Q.zip", sev.Scanner(plain))["ok"]
    f = tmp_path / "identity.json"
    f.write_text(json.dumps({"emails": [MAIL], "allowed_folders": [folder]}), encoding="utf-8")
    allowed = sev.Identity.load(env=ENV, identity_file=str(f))
    assert sev.verify_bytes(raw, "Q.zip", sev.Scanner(allowed))["ok"]
    assert sev.Scanner(allowed).positive_control() == []
    # the tracked default allow list holds generic / synthetic names only
    assert set(sev.DEFAULT_ALLOWED_FOLDERS) == {"public", "default", "all users", "default user", "probeuser", "me",
                                                "<you>", "<user>", "redacted-user", "you", "user", "username",
                                                "runneradmin"}


# ---- diff review F1 / F5 (2026-12-14): ZIP metadata and Windows-separator manifests ----------------------------------
def _with_comments(inner_changed: bool) -> bytes:
    u = f"C:\\Users\\{USER}\\evidence built on {HOST}".encode()
    nb = io.BytesIO()
    with zipfile.ZipFile(nb, "w") as z:                               # nested zip: archive + member comment
        zi = zipfile.ZipInfo("a.txt"); zi.comment = u
        z.writestr(zi, f"hello {USER}".encode() if inner_changed else b"hello")
        z.comment = u
    ob = io.BytesIO()
    with zipfile.ZipFile(ob, "w") as z:
        zi = zipfile.ZipInfo("log.txt"); zi.comment = u
        z.writestr(zi, b"plain log\n")
        z.writestr("nested.zip", nb.getvalue())
        z.writestr(zipfile.ZipInfo(f"Users/{USER}/"), b"")            # directory entry carrying the account folder
        z.comment = u
    return ob.getvalue()


@pytest.mark.parametrize("inner_changed", [False, True])
def test_SX151_EVID_F1_zip_comments_and_directory_names_redacted_and_verified(sev, ident, inner_changed):
    raw = _with_comments(inner_changed)
    assert not sev.verify_bytes(raw, "Q.zip", sev.Scanner(ident))["ok"]       # verify now sees the metadata
    new, summary, _rows = sev.sanitize_archive(raw, "Q.zip", ident)
    low = new.lower()                                                     # independent oracle: raw byte scan
    assert USER.lower().encode() not in low and HOST.lower().encode() not in low
    with zipfile.ZipFile(io.BytesIO(new)) as z:                           # stored (uncompressed) metadata, stdlib
        comments = [z.comment] + [i.comment for i in z.infolist()]
        inner = zipfile.ZipFile(io.BytesIO(z.read("nested.zip")))
        comments += [inner.comment] + [i.comment for i in inner.infolist()]
        names = [i.filename for i in z.infolist()]
    assert all(USER.lower().encode() not in c.lower() and HOST.lower().encode() not in c.lower() for c in comments)
    assert "Users/REDACTED-USER/" in names and summary["verification"]["ok"]


def test_SX151_EVID_F1_other_account_directory_entry_fails_closed(sev, ident):
    ob = io.BytesIO()
    with zipfile.ZipFile(ob, "w") as z:
        z.writestr("log.txt", f"run by {USER}".encode())
        z.writestr(zipfile.ZipInfo("Users/probeotherx/"), b"")
    assert not sev.verify_bytes(ob.getvalue(), "Q.zip", sev.Scanner(ident))["ok"]
    with pytest.raises(sev.Refused) as e:
        sev.sanitize_archive(ob.getvalue(), "Q.zip", ident)
    assert e.value.rid == "SX-EVID-DERIVATIVE-INVALID"


@pytest.mark.parametrize("sep", ["/", "\\"])
def test_SX151_EVID_F5_manifest_with_windows_separators_is_reissued(sev, ident, sep):
    a = f'<testsuite name="x" hostname="{HOST}"><testcase name="t"/></testsuite>'.encode()
    b = b"plain member\n"
    man = f"{sha(a)}  sub{sep}a.xml\r\n{sha(b)}  sub{sep}b.txt\r\n".encode()
    raw = zbytes({"sub/a.xml": a, "sub/b.txt": b, "SHA256SUMS.txt": man}, manifest=None)
    new, summary, _rows = sev.sanitize_archive(raw, "Q.zip", ident)
    with zipfile.ZipFile(io.BytesIO(new)) as z:                           # independent oracle: hashlib per line
        m2, a2, b2 = z.read("SHA256SUMS.txt"), z.read("sub/a.xml"), z.read("sub/b.txt")
    assert a2 != a and HOST.encode() not in a2
    lines = [l.split() for l in m2.decode().splitlines()]
    assert lines == [[sha(a2), f"sub{sep}a.xml"], [sha(b2), f"sub{sep}b.txt"]]
    assert summary["verification"]["ok"] and summary["pre_existing_original_problems"] == []


# ---- SX151-EVID-A02: historical manifest copies with entries relative to another root (runner derivative) ----------
def _hist_archive(extra_missing: str | None = None) -> tuple[bytes, bytes]:
    a = f'<testsuite name="x" hostname="{HOST}"><testcase name="t"/></testsuite>'.encode()
    lines = [f"{sha(a)}  hist/a.xml", f"{'1' * 64}  tools/run_from_old_root.bat"]   # second path: other root
    if extra_missing:
        lines.append(f"{'2' * 64}  {extra_missing}")
    man = ("\r\n".join(lines) + "\r\n").encode()
    return zbytes({"hist/a.xml": a, "hist/SHA256SUMS_old.txt": man}, manifest=None), a


def test_SX151_EVID_A02_pre_existing_missing_entry_survives_manifest_reissue(sev, ident):
    raw, a = _hist_archive()
    new, summary, _rows = sev.sanitize_archive(raw, "R.zip", ident)
    with zipfile.ZipFile(io.BytesIO(new)) as z:                           # independent oracle: hashlib per line
        a2, m2 = z.read("hist/a.xml"), z.read("hist/SHA256SUMS_old.txt")
        names = set(z.namelist())
    assert a2 != a and HOST.encode() not in a2                            # redacted -> manifest re-issued
    lines = [l.split() for l in m2.decode().splitlines()]
    assert lines[0] == [sha(a2), "hist/a.xml"]
    assert lines[1][1] == "tools/run_from_old_root.bat" and "tools/run_from_old_root.bat" not in names
    pre = [e["problem"] for e in summary["pre_existing_original_problems"]]
    assert pre == ["manifest missing R.zip!hist/SHA256SUMS_old.txt: tools/run_from_old_root.bat"]
    assert summary["verification"]["ok"]


def test_SX151_EVID_A02_new_missing_entry_still_refuses(sev, ident):
    raw, _a = _hist_archive()
    forged, _ = _hist_archive(extra_missing="tools/added_after.bat")          # a derivative with one MORE missing path
    scanner = sev.Scanner(ident)
    pre = sev.pre_existing_problems(sev.verify_bytes(raw, "R.zip", scanner), raw, forged, "R.zip")
    rep = sev.verify_bytes(forged, "R.zip", scanner, expected=pre)
    assert not rep["ok"]
    assert any("tools/added_after.bat" in p for p in rep["problems"])


def test_SX151_EVID_A02_privacy_and_mismatch_never_declared_by_text(sev, ident):
    raw, _a = _hist_archive()
    changed, _ = _hist_archive(extra_missing="x")                    # same names, manifest bytes differ
    orig = {"problems": ["privacy R.zip!hist/a.xml: user",
                         "manifest mismatch R.zip!hist/SHA256SUMS_old.txt: hist/a.xml"]}
    same = [e["problem"] for e in sev.pre_existing_problems(orig, raw, raw, "R.zip")]
    assert same == [orig["problems"][1]]                             # privacy never; mismatch only if bytes identical
    assert sev.pre_existing_problems(orig, raw, changed, "R.zip") == []


def test_SX151_EVID_A02_python_matmul_is_not_an_address_but_addresses_still_flagged(sev, ident):
    scanner = sev.Scanner(ident)
    code = b"beta = np.linalg.inv(x.T@x)@x.T@y\nr = y-x@np.linalg.lstsq(x, y)[0]\nh = u@np.linalg.inv(s)@u\n"
    assert scanner.hits(code, "R.zip!alpha5/reference_checks.py") == []
    # negative controls: a real address in Python source, and the same call text outside Python source
    assert scanner.hits(b'CONTACT = "someone@example-mail.org"\n', "R.zip!a.py")
    assert scanner.hits(b"y-x@np.linalg.lstsq(x, y)\n", "R.zip!notes.txt")
