"""v1.6.0 closeout (INT-151-11): privacy derivative tooling (tools/v160_closeout).

Synthetic token and archives only (no private data): positive controls (text, JSON, UTF-16, zlib stream, nested ZIP,
binary member), manifest re-issue / removal, byte-identical copy of untouched nested ZIPs, independent verify, and adverse
controls (an unledgered change and a remaining token make verify fail).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import sys
import zipfile
import zlib
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools" / "v160_closeout"
TOK = "Zqxwv"


def _load(name):
    sys.path.insert(0, str(TOOLS))
    try:
        spec = importlib.util.spec_from_file_location(f"v160close_{name}", TOOLS / f"{name}.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    finally:
        sys.path.remove(str(TOOLS))


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _zip(members: dict, method=zipfile.ZIP_DEFLATED) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", method) as z:
        for n, b in members.items():
            z.writestr(n, b)
    return buf.getvalue()


@pytest.fixture()
def parent(tmp_path):
    clean_inner = _zip({"a.txt": b"nothing"})
    sqlite = b"SQLite format 3\x00" + b"\x00" * 40 + b'{"path": "C:\\\\Users\\\\' + TOK.encode() + b'\\\\x.csv"}'
    inner = {"res/result.json": json.dumps({"code": f"C:/Users/{TOK.lower()}/run/data.csv", "n": 3}).encode(),
             "res/p57.sxp": sqlite, "res/ok.txt": b"fine"}
    inner["SHA256SUMS.txt"] = "".join(f"{_sha(b)}  {n}\n" for n, b in inner.items()).encode()
    inner_zip = _zip(inner)
    top = {"R/notes.md": f"folder {TOK} here\n".encode(), "R/u16.bin": f"x {TOK} y".encode("utf-16-le"),
           "R/stream.pdf": b"%PDF " + zlib.compress(f"/Users/{TOK}/z".encode()) + b" end",
           "R/q/inner.zip": inner_zip, "R/clean.zip": clean_inner, "R/plain.txt": b"plain"}
    top["R/SHA256SUMS.txt"] = "".join(f"{_sha(b)}  {n[2:]}\n" for n, b in top.items()).encode()
    p = tmp_path / "parent.zip"
    p.write_bytes(_zip(top))
    ident = tmp_path / "id.json"
    ident.write_text(json.dumps({"allowed_folders": [TOK]}), encoding="utf-8")
    return p, ident, clean_inner


def test_INT_151_11_scanner_self_test_positive_and_negative_controls():
    assert _load("scan_identifier").self_test() == 0


def test_INT_151_11_derivative_removes_token_reissues_manifests_and_verifies(parent, tmp_path):
    pd = _load("privacy_derivative")
    p, ident, clean_inner = parent
    out, led, rep, ver = (tmp_path / n for n in ("d.zip", "l.csv", "r.json", "v.json"))
    assert pd.main(["derive", str(p), str(out), "--public-root", "R", "--identity-file", str(ident), "--ledger",
                    str(led), "--report", str(rep)]) == 0
    rows = {(r["container"].split("!", 1)[-1] if "!" in r["container"] else "", r["member"]): r
            for r in csv.DictReader(led.open(encoding="utf-8"))}
    assert rows[("", "R/notes.md")]["action"] == "REDACTED"
    assert rows[("", "R/u16.bin")]["action"] == "WITHHELD"            # UTF-16: not a raw UTF-8 token
    assert rows[("", "R/stream.pdf")]["action"] == "WITHHELD"         # inside a compressed stream
    assert rows[("R/q/inner.zip", "res/p57.sxp")]["action"] == "WITHHELD"   # binary project member
    assert rows[("R/q/inner.zip", "res/result.json")]["action"] == "REDACTED"
    assert rows[("R/q/inner.zip", "SHA256SUMS.txt")]["action"] == "REISSUED_MANIFEST"
    assert rows[("", "R/q/inner.zip")]["action"] == "REBUILT_NESTED_ZIP"
    assert rows[("", "R/SHA256SUMS.txt")]["action"] == "REISSUED_MANIFEST"
    data = out.read_bytes()
    assert TOK.lower().encode() not in data.lower()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = set(z.namelist())
        assert z.read("R/clean.zip") == clean_inner                  # untouched nested ZIP byte-identical
        assert "R/u16.bin" not in names and "R/PRIVACY_DERIVATIVE_LEDGER.csv" in names
        sums = z.read("R/SHA256SUMS.txt").decode()
        assert "u16.bin" not in sums and _sha(z.read("R/q/inner.zip")) in sums
        inner = zipfile.ZipFile(io.BytesIO(z.read("R/q/inner.zip")))
        assert "res/p57.sxp" not in inner.namelist()
        assert json.loads(inner.read("res/result.json"))["code"] == "C:/Users/REDACTED-USER/run/data.csv"
        assert _sha(inner.read("res/result.json")) in inner.read("SHA256SUMS.txt").decode()
    assert pd.main(["verify", str(p), str(out), "--identity-file", str(ident), "--ledger", str(led), "--report",
                    str(ver)]) == 0
    v = json.loads(ver.read_text(encoding="utf-8"))
    assert v["verdict"] == "VERIFIED" and v["positive_control_parent_hit_members"] >= 5
    assert v["derivative_hit_members"] == 0 and v["new_manifest_failures"] == []
    assert TOK.lower() not in (led.read_text(encoding="utf-8") + rep.read_text(encoding="utf-8")).lower()


def test_INT_151_11_verify_adverse_controls(parent, tmp_path):
    pd = _load("privacy_derivative")
    p, ident, _ = parent
    out, led, rep, ver = (tmp_path / n for n in ("d.zip", "l.csv", "r.json", "v.json"))
    pd.main(["derive", str(p), str(out), "--public-root", "R", "--identity-file", str(ident), "--ledger", str(led),
             "--report", str(rep)])
    # adverse 1: an unledgered change of an untouched member
    with zipfile.ZipFile(io.BytesIO(out.read_bytes())) as z:
        members = {i.filename: z.read(i) for i in z.infolist()}
    members["R/plain.txt"] = b"tampered"
    bad = tmp_path / "bad.zip"
    bad.write_bytes(_zip(members))
    assert pd.main(["verify", str(p), str(bad), "--identity-file", str(ident), "--ledger", str(led), "--report",
                    str(ver)]) == 1
    assert any("plain.txt" in x for x in json.loads(ver.read_text(encoding="utf-8"))["problems"])
    # adverse 2: the parent itself as "derivative" still carries the token
    assert pd.main(["verify", str(p), str(p), "--identity-file", str(ident), "--ledger", str(led), "--report",
                    str(ver)]) == 1
    assert json.loads(ver.read_text(encoding="utf-8"))["derivative_hit_members"] >= 5
