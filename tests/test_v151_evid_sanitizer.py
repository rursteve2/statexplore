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
