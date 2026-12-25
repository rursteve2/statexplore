"""v1.7.1 REC (V171-11): tools/provenance171/q_ledger.py, the original -> public ledger of sealed archives, on SYNTHETIC
archives with the real evidence sanitizer. The real v1.7.0 ledger is private; the committed summary holds digests and counts only.
Red controls: a changed byte that the sanitizer did not make, a dropped member, a stale manifest line, a wrong seal."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
USER, HOST = "Synthperson", "SYNTH-PC42"


def _tool():
    spec = importlib.util.spec_from_file_location("_sx171_q_ledger", ROOT / "tools" / "provenance171" / "q_ledger.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


QL = _tool()
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def _zip(members: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in members.items():
            z.writestr(zipfile.ZipInfo(n, date_time=(2026, 1, 1, 0, 0, 0)), d, compress_type=zipfile.ZIP_DEFLATED)
    return b.getvalue()


def _sums(members: dict) -> bytes:
    return "".join(f"{sha(d)}  {n}\n" for n, d in members.items()).encode()


def _round() -> bytes:
    inner = {"a.txt": b"no identity", "log.txt": f"C:\\Users\\{USER}\\x".encode()}
    m = {"plain/stage.json": b'{"status": "PASS"}', "s/junit.xml": f'<testsuite hostname="{HOST}" tests="1"/>'.encode(),
         "s/run.log": f"at C:\\Users\\{USER}\\AppData and {USER} again\r\n".encode(), "n/inner.zip": _zip({**inner, "SHA256SUMS.txt": _sums(inner)})}
    return _zip({**m, "SHA256SUMS.txt": _sums(m)})


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("USERNAME", USER); monkeypatch.setenv("COMPUTERNAME", HOST); monkeypatch.setenv("USERPROFILE", f"C:\\Users\\{USER}")
    ident = tmp_path / "identity.json"; ident.write_text("{}")
    S = QL._sanitizer()
    name = "SX_TEST_Q1_20260101_000000_abcd1234.zip"
    orig = _round()
    pub = S.sanitize_archive(orig, name, S.Identity.load(identity_file=str(ident)))[0]
    seals = tmp_path / "seals"; seals.mkdir()
    (seals / name).write_bytes(orig)
    man = zipfile.ZipFile(io.BytesIO(orig)).read("SHA256SUMS.txt")
    seal = {"archive": name, "sha256": sha(orig), "entries": 4, "manifest_sha256": sha(man), "late_writes": [], "status": "SEALED"}
    (seals / (name + ".seal.json")).write_text(json.dumps(seal))
    commits = tmp_path / "c.json"; commits.write_text(json.dumps([{"commit": "0" * 40, "what": "synthetic"}]))

    def run(public=pub, raw=orig, out="out"):
        (tmp_path / "raw.zip").write_bytes(_zip({f"evidence/q/{name}": raw}))
        (tmp_path / "pub.zip").write_bytes(_zip({f"Top/evidence/q/{name}": public}))
        rc = QL.main(["--identity-file", str(ident), "--seals", str(seals), "--raw-evidence", str(tmp_path / "raw.zip"), "--public-evidence",
                      str(tmp_path / "pub.zip"), "--commits", str(commits), "--out", str(tmp_path / out)])
        return rc, tmp_path / out
    return {"run": run, "orig": orig, "pub": pub, "seals": seals, "name": name, "seal": seal}


def _repack(raw: bytes, change: dict, drop=()) -> bytes:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return _zip({n: change.get(n, z.read(n)) for n in z.namelist() if n not in drop})


def test_V171_11_every_member_is_mapped_and_every_change_is_explained(world, capsys):
    rc, out = world["run"]()
    text = capsys.readouterr().out
    assert rc == 0 and "LEDGER OK" in text and USER not in text and HOST not in text
    s = json.loads((out / "SUMMARY.json").read_text())["archives"][world["name"]]
    assert all(s["chain"].values()) and s["failed"] == 0 and s["original_sha256"] == sha(world["orig"]) != s["public_sha256"] == sha(world["pub"])
    assert s["relations"] == {"identical": 2, "rebuilt container": 1, "reissued manifest": 2, "sanitized": 3} and s["manifest_lines_reissued"] == 3
    for f in out.iterdir():
        t = f.read_text(encoding="utf-8")
        assert USER not in t and HOST not in t, f.name                      # rules and counts, never a value


def test_V171_11_red_controls(world, capsys):
    pub = world["pub"]
    log = zipfile.ZipFile(io.BytesIO(pub)).read("s/run.log")
    assert world["run"](_repack(pub, {"s/run.log": log.replace(b"again", b"AGAIN")}), out="r1")[0] == 1       # one more change than the rules
    assert world["run"](_repack(pub, {"plain/stage.json": b'{"status": "FAIL"}'}), out="r2")[0] == 1          # a member without identity changed
    assert world["run"](_repack(pub, {}, drop=("plain/stage.json",)), out="r3")[0] == 1                       # a member dropped
    man = zipfile.ZipFile(io.BytesIO(pub)).read("SHA256SUMS.txt")
    first = man.split()[0]
    assert world["run"](_repack(pub, {"SHA256SUMS.txt": man.replace(first, b"0" * 64)}), out="r4")[0] == 1    # a manifest line that is no member's hash
    assert world["run"](raw=world["orig"] + b" ", out="r5")[0] == 1                                          # the raw evidence copy is not the original
    seal = {**world["seal"], "sha256": "1" * 64}
    (world["seals"] / (world["name"] + ".seal.json")).write_text(json.dumps(seal))
    assert world["run"](out="r6")[0] == 1                                                                   # not the sealed archive
    assert "FAILED" in capsys.readouterr().out


def test_V171_11_token_alignment_is_independent_of_the_redactor():
    ok = QL.token_alignment
    assert ok(b"a Xyz b Xyz c", b"a REDACTED-USER b REDACTED-USER c") and ok(b"same", b"same")
    assert not ok(b"a Xyz b", b"a REDACTED-USER c") and not ok(b"a Xyz b", b"A REDACTED-USER b") and not ok(b"a b", b"a b REDACTED-USER c")


def test_V171_11_output_inside_the_repository_is_refused(world, tmp_path):
    with pytest.raises(SystemExit, match="private"):
        QL.main(["--identity-file", str(tmp_path / "identity.json"), "--seals", str(world["seals"]), "--raw-evidence", "x", "--public-evidence", "x",
                 "--commits", "x", "--out", str(ROOT / "docs" / "v1.7.1" / "ledger")])


def test_V171_11_committed_summary_names_the_sealed_and_public_digests():
    """docs/v1.7.1/Q_LEDGER_v1.7.0.md: digests, counts and commits only; the seal values equal the committed v1.7.0 records."""
    t = (ROOT / "docs" / "v1.7.1" / "Q_LEDGER_v1.7.0.md").read_text(encoding="utf-8")
    for h in ("c19373fa3d10fc80ea99ea08e7edb991c8ba8b3aeb03643f98682f84f360fc3a", "1486fae4e9b1c4a17c05f5e3f07d01675e2a85bd5cedb2a9fb2f62dcdbd54c99",
              "089de6b2783d996becaa59be0c73d2bf670eb9660d5bf00b8beb16e54d6770cc", "13eb56cd396a7dd23d3d1f7c17d38f1b8bae5dd812a196be4f315ab078774822",
              "f4805f96", "3c916918", "364c3dee", "7b014070"):
        assert h in t, h
    notes = (ROOT / "docs" / "v1.7.0" / "WS_FREEZE_NOTES.md").read_text(encoding="utf-8")
    assert "c19373fa" in notes and "089de6b2" in notes
    assert not re.search(r"[A-Za-z]:[\\/]|/mnt/|\\Users\\", t)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__]))
