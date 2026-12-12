"""v1.5.0 fix workstream item 2 (docs/v1.5.0/WS_FIX_NOTES.md), owner decision 2026-12-12: public sanitized derivative
of the Permanent Fixtures v0.17.0 archive. tools/make_public_fixtures.py replaces owner identifiers by equal-length
neutral placeholders, rebuilds nested ZIPs member-preserving, updates manifests, adds a note member with the original /
derivative hashes and verifies that every other member is byte-identical. Synthetic stand-ins only (fake addresses);
the real archives are checked without any identifier value when they are present."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import os
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "tools" / "pf017"
PF_OUT = Path(os.environ.get("SX_PF017_OUT", "E:/sx_v150_work/fix/pf017"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mpub = _load("make_public_fixtures")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ---- item 2: synthetic library ---------------------------------------------------------------------------------------
FAKE = b"jane.doe7@example.org"                  # synthetic stand-in, never a real address
FAKE_ACCOUNT_ONLY = b"jdoe2024@example.net"      # given privately; only its local part occurs (as in a repository URL)
ROOT = "Lib_v9"
TIME = (2026, 12, 12, 0, 0, 0)


def _manifest(files: dict[str, bytes], base: str = "") -> bytes:
    pre = base + "/" if base else ""
    return "".join(f"{_sha(files[pre + k])}  {k}\n" for k in sorted(k[len(pre):] for k in files
                                                                    if k.startswith(pre))).encode()


def _zip(members: dict[str, bytes], level: int = 9) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n in sorted(members):
            zi = zipfile.ZipInfo(n, date_time=TIME)
            zi.create_system, zi.external_attr, zi.compress_type = 3, 0o100644 << 16, zipfile.ZIP_DEFLATED
            z.writestr(zi, members[n], compress_type=zipfile.ZIP_DEFLATED, compresslevel=level)
    return buf.getvalue()


def _library(account_url: bool = True) -> bytes:
    plan = (b"# Plan\nContact: " + FAKE + b" (owner).\n**Repository:** https://code.example/jdoe2024/proj  \n"
            if account_url else b"# Plan\nContact: " + FAKE + b" (owner).\n")
    inner = {"Cand/plan.md": plan, "Cand/data.csv": b"x,y\n1,2\n"}
    inner["Cand/SHA256SUMS.txt"] = _manifest(inner, "Cand")
    files = {
        "A/plan.md": plan,
        "A/other.csv": b"a,b\n3,4\n",
        "A/evidence/Cand.zip": _zip(inner, level=6),
        "B/calc.py": b"y = G@fit.params;se = 1\nz = Phi@L.T\n",    # code: matrix products, not addresses
        "B/data.bin": bytes(range(256)) * 4,
        "README.md": b"library\n",
    }
    files["A/SHA256SUMS.txt"] = _manifest({k: v for k, v in files.items() if k.startswith("A/")}, "A")
    files["SHA256SUMS_v0160.txt"] = _manifest({k: files[k] for k in ("A/plan.md", "A/evidence/Cand.zip",
                                                                     "A/SHA256SUMS.txt", "README.md")})
    files["SHA256SUMS_v0170.txt"] = _manifest(files)
    return _zip({f"{ROOT}/{k}": v for k, v in files.items()})


def _members(zbytes: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
        return {i.filename: z.read(i) for i in z.infolist()}


def _all_text(zbytes: bytes) -> bytes:
    out = b""
    for v in _members(zbytes).values():
        out += v + (_all_text(v) if v[:4] == b"PK\x03\x04" else b"")
    return out


def test_PF017_public_replaces_identifiers_equal_length_and_keeps_every_other_member():
    priv = _library()
    pub, report, n_ids = mpub.make_public(priv, {FAKE_ACCOUNT_ONLY})
    assert n_ids == 2                                                    # found by pattern + given privately
    pm, qm = _members(priv), _members(pub)
    note = f"{ROOT}/{mpub.NOTE}"
    assert list(qm) == list(pm) + [note]                                 # same order, the note appended
    changed = sorted(n for n in pm if pm[n] != qm[n])
    assert changed == [f"{ROOT}/{n}" for n in ("A/SHA256SUMS.txt", "A/evidence/Cand.zip", "A/plan.md",
                                               "SHA256SUMS_v0160.txt", "SHA256SUMS_v0170.txt")]
    for n in pm:
        if n not in changed:
            assert pm[n] == qm[n], n                                     # byte-identical
    assert len(qm[f"{ROOT}/A/plan.md"]) == len(pm[f"{ROOT}/A/plan.md"])
    assert b"Contact: user0@example.invalid (owner)" in qm[f"{ROOT}/A/plan.md"]   # neutral, equal length
    assert b"https://code.example/user0000/proj" in qm[f"{ROOT}/A/plan.md"]
    text = _all_text(pub)
    assert FAKE not in text and b"jdoe2024" not in text and b"jane.doe7" not in text
    assert qm[f"{ROOT}/B/calc.py"] == pm[f"{ROOT}/B/calc.py"]            # code shapes are not addresses
    # nested ZIP rebuilt member-preserving, its manifest updated
    pi = zipfile.ZipFile(io.BytesIO(pm[f"{ROOT}/A/evidence/Cand.zip"]))
    qi = zipfile.ZipFile(io.BytesIO(qm[f"{ROOT}/A/evidence/Cand.zip"]))
    assert [(i.filename, i.date_time, i.external_attr, i.compress_type) for i in pi.infolist()] == \
           [(i.filename, i.date_time, i.external_attr, i.compress_type) for i in qi.infolist()]
    assert qi.read("Cand/data.csv") == pi.read("Cand/data.csv")
    assert qi.read("Cand/SHA256SUMS.txt") == _manifest({k: qi.read(k) for k in ("Cand/plan.md", "Cand/data.csv")},
                                                       "Cand")
    # every manifest consistent; the complete manifest lists the note
    top = {k[len(ROOT) + 1:]: v for k, v in qm.items()}
    assert top["SHA256SUMS_v0170.txt"] == _manifest({k: v for k, v in top.items() if k != "SHA256SUMS_v0170.txt"})
    assert top["SHA256SUMS_v0160.txt"] == _manifest({k: top[k] for k in ("A/plan.md", "A/evidence/Cand.zip",
                                                                         "A/SHA256SUMS.txt", "README.md")})
    text_note = top[mpub.NOTE].decode()
    assert _sha(priv) in text_note
    for path, a, b, _n, _k in report:
        assert a in text_note and b in text_note
    assert "Cand.zip!Cand/plan.md" in text_note and "Cand.zip!Cand/SHA256SUMS.txt" in text_note
    r = mpub.verify(priv, pub, {FAKE_ACCOUNT_ONLY})
    assert r["identical"] == len(pm) - 5
    assert mpub.verify(priv, pub, None)["changed"] == r["changed"]
    assert mpub.make_public(priv, {FAKE_ACCOUNT_ONLY})[0] == pub          # deterministic


def test_PF017_public_detects_tampering_and_leftovers():
    priv = _library()
    pub, _r, _n = mpub.make_public(priv, {FAKE_ACCOUNT_ONLY})
    qm = _members(pub)
    infos = zipfile.ZipFile(io.BytesIO(pub)).infolist()

    def rebuilt(name: str, data: bytes) -> bytes:
        m = dict(qm)
        m[name] = data
        return mpub.write_zip(infos, m)

    other = f"{ROOT}/A/other.csv"
    with pytest.raises(mpub.VerifyError, match="manifest|differ|stale"):   # an unrelated member changed
        mpub.verify(priv, rebuilt(other, b"a,b\n3,5\n"), {FAKE_ACCOUNT_ONLY})
    plan = f"{ROOT}/A/plan.md"
    with pytest.raises(mpub.VerifyError):                                # a change outside the identifier spans
        mpub.verify(priv, rebuilt(plan, qm[plan].replace(b"# Plan", b"# Plun")), {FAKE_ACCOUNT_ONLY})
    with pytest.raises(mpub.VerifyError):                                # the account name left in place
        mpub.verify(priv, rebuilt(plan, qm[plan].replace(b"user0000", b"jdoe2024")), {FAKE_ACCOUNT_ONLY})
    with pytest.raises(mpub.VerifyError, match="note"):                  # no note
        m = {k: v for k, v in qm.items() if not k.endswith(mpub.NOTE)}
        mpub.verify(priv, mpub.write_zip([i for i in infos if not i.filename.endswith(mpub.NOTE)], m),
                    {FAKE_ACCOUNT_ONLY})
    swapped = qm[plan].replace(b"user0@example.invalid", b"jane.doe8@example.org")       # same length
    with pytest.raises(mpub.VerifyError, match="e-mail"):                # an address left (no ids needed)
        mpub.verify(priv, rebuilt(plan, swapped), None)


def test_PF017_public_placeholders_and_detection_rules():
    for ident in (b"a.b@c.de", b"someone@example.org", b"x" * 40 + b"@mail.example.com", b"jdoe2024"):
        p = mpub.placeholder(ident)
        assert len(p) == len(ident) and p.startswith(b"user")
        assert mpub.emails_in("doc.md", p) == set()                      # a placeholder is never an address
    assert mpub.placeholder(b"jane.doe7@example.org") == b"user0@example.invalid"
    assert mpub.emails_in("doc.md", b"mail " + FAKE + b".") == {FAKE}
    assert mpub.emails_in("calc.py", b"b = G@fit.params;\n") == set()     # code
    assert mpub.emails_in("calc.py", b"# by " + FAKE + b"\n") == {FAKE}   # ... but a comment is text
    assert mpub.emails_in("doc.md", b"inv(H.T@H) and Phi@L.T") == set()
    assert mpub.emails_in("blob.bin", b"\xff\xfe" + FAKE) == set()        # binary member
    out, n, spans = mpub.sanitize(b"see " + FAKE + b" now", mpub.identifiers({FAKE}))
    assert n == 1 and len(out) == len(FAKE) + 8 and spans == [(4, 4 + len(FAKE))]
    lib = _library(account_url=False)
    pub, report, _n = mpub.make_public(lib, set())                       # found by pattern only
    assert report and FAKE not in _all_text(pub)
    clean = _zip({f"{ROOT}/README.md": b"x\n", f"{ROOT}/SHA256SUMS_v0170.txt": _manifest({"README.md": b"x\n"})})
    assert mpub.make_public(clean, set()) == (clean, [], 0)              # nothing to do: public = private


def test_PF017_private_ids_are_read_from_file_or_environment_never_shown(tmp_path, monkeypatch, capsys):
    f = tmp_path / "ids.txt"
    f.write_bytes(b"# private\n" + FAKE_ACCOUNT_ONLY + b"\n")
    monkeypatch.setenv(mpub.IDS_ENV, FAKE.decode())
    assert mpub.read_ids(f) == {FAKE_ACCOUNT_ONLY, FAKE}
    f.write_bytes(b"not an address\n")
    with pytest.raises(SystemExit):
        mpub.read_ids(f)
    monkeypatch.setenv(mpub.IDS_ENV, FAKE_ACCOUNT_ONLY.decode())
    lib = tmp_path / "Lib_v9.zip"
    lib.write_bytes(_library())
    assert mpub.main([str(lib), str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert "VERIFY PASS" in out and "jdoe2024" not in out and "jane.doe7" not in out
    pub = tmp_path / "out" / "Lib_v9.public-1.zip"
    side = (tmp_path / "out" / "Lib_v9.public-1.zip.sha256").read_text(encoding="utf-8")
    assert side == f"{_sha(pub.read_bytes())}  {pub.name}\n"
    assert mpub.main([str(lib), str(pub), "--verify"]) == 0


# ---- the real v0.17.0 archives (present on the build machine; no identifier value is used) ----------------------------
def test_PF017_real_public_archive_matches_pins_and_differs_only_where_declared():
    priv_p = PF_OUT / "StatExplore_Permanent_Fixtures_v0.17.0.zip"
    pub_p = PF_OUT / "StatExplore_Permanent_Fixtures_v0.17.0.public-1.zip"
    if not (priv_p.is_file() and pub_p.is_file()):
        pytest.skip(f"v0.17.0 private / public archives not present in {PF_OUT} (set SX_PF017_OUT)")
    priv, pub = priv_p.read_bytes(), pub_p.read_bytes()
    assert _sha(priv) == (DATA / "expected_zip.sha256").read_text(encoding="utf-8").split()[0]
    assert _sha(pub) == (DATA / "expected_public_zip.sha256").read_text(encoding="utf-8").split()[0]
    r = mpub.verify(priv, pub, None)
    root = "StatExplore_Permanent_Fixtures_v0.17.0"
    assert r["changed"] == ["PF055_085/SHA256SUMS.txt", "PF055_085/evidence/StatExplore_PF055_085_Candidate.zip",
                            "PF055_085/planning/StatExplore_Development_Continuity_rev2.2.md",
                            "SHA256SUMS_v0160.txt", "SHA256SUMS_v0170.txt"]
    assert r["identical"] == r["members"] - 5
    qm = _members(pub)
    note = qm[f"{root}/{mpub.NOTE}"].decode()
    assert "Candidate.zip!StatExplore_PF055_085_Candidate/planning/StatExplore_Development_Continuity_rev2.2.md" in note
