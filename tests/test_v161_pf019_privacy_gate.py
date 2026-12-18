"""v1.6.1 FREEZE161-02: the extended privacy gate (tools/v161_privacy/host_gate.py) catches a planted host name / pytest
hostname attribute in a junit.xml (also nested in ZIPs and in git history), the user name in path form and identity
e-mails; the neutral REDACTED-HOST passes. Synthetic identifiers only (the runtime ones are never used here)."""
from __future__ import annotations

import io
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "v161_privacy"))
import host_gate as HG  # noqa: E402

CATS = HG.categories("Synthetic-Host9", "Synthuser", None, {"emails": ["synth.person@example.invalid"]})
PLANTED = (b'<?xml version="1.0"?><testsuites><testsuite name="pytest" timestamp="2026-12-17T02:09:18.889176-05:00" '
           b'hostname="SYNTHETIC-HOST9"><testcase classname="t" name="x"/></testsuite></testsuites>')


def _zip(members: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for k, v in members.items():
            z.writestr(k, v)
    return b.getvalue()


def _cats(rep):
    return {h["category"] for h in rep["hits"]}


def test_REL161_host_gate_self_test():
    assert HG.self_test() == 0


def test_REL161_host_gate_catches_planted_hostname_in_junit_nested():
    pf = _zip({"PF/PF105_130/PF128/native_results/junit.xml": PLANTED})
    rep = HG.run([("PF.public-1.zip", _zip({"inner.zip": pf}))], CATS, [])
    assert rep["verdict"] == "FAIL" and _cats(rep) == {"HOST", "HOSTNAME_ATTR"}
    assert any("junit.xml" in h["member"] for h in rep["hits"])
    neutral = PLANTED.replace(b"SYNTHETIC-HOST9", b"REDACTED-HOST")
    assert HG.run([("ok.zip", _zip({"junit.xml": neutral}))], CATS, [])["verdict"] == "PASS"
    other = PLANTED.replace(b"SYNTHETIC-HOST9", b"some-ci-agent")              # any real hostname value is flagged
    assert _cats(HG.run([("x.xml", other)], CATS, [])) == {"HOSTNAME_ATTR"}


def test_REL161_host_gate_user_path_email_and_allow():
    assert _cats(HG.run([("a", b"C:\\Users\\synthuser\\Desktop")], CATS, [])) == {"USER_PATH"}
    assert _cats(HG.run([("a", b"Copyright Synthuser")], CATS, [])) == set()     # bare (public) first name not searched
    assert _cats(HG.run([("a", b"to SYNTH.person@example.invalid")], CATS, [])) == {"EMAIL"}
    r = HG.run([("t/s.py", b"synth.person@example.invalid")], CATS, [("EMAIL", "t/s.py")])
    assert r["verdict"] == "PASS" and len(r["allowed_hits"]) == 1


def test_REL161_host_gate_scans_git_history(tmp_path):
    repo = tmp_path / "r"
    g = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)   # noqa: E731
    repo.mkdir()
    g("init", "-q"); g("config", "user.email", "x@example.invalid"); g("config", "user.name", "x")
    (repo / "a.txt").write_bytes(b"a\n"); g("add", "."); g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD").stdout.decode().strip()
    (repo / "junit.xml").write_bytes(PLANTED); g("add", "."); g("commit", "-qm", "add junit")
    (repo / "junit.xml").write_bytes(PLANTED.replace(b"SYNTHETIC-HOST9", b"REDACTED-HOST")); g("commit", "-qam", "fix")
    rep = HG.run(HG.git_items(str(repo), f"{base}..HEAD"), CATS, [])
    assert rep["verdict"] == "FAIL" and _cats(rep) == {"HOST", "HOSTNAME_ATTR"}            # the old blob stays in history
    rep2 = HG.run(HG.git_items(str(repo), "HEAD~1..HEAD"), CATS, [])
    assert rep2["verdict"] == "PASS"
