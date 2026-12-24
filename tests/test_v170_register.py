"""v1.7.0 register scaffold (correction item "Integrated 1") and the v1.6.3 lineage records (internal v1.6.4).

- register_v1.7.0.csv keeps the 36 inherited v1.6.3 rows byte-identical (pinned to the committed v1.6.3 register and to the
  owner handoff copy, which differs only by one trailing LF) and adds the nine new columns; inherited rows are
  INHERITED_HISTORICAL with no Actual / Build / Evidence / Reviewer: no inherited runtime pass is transferred.
- Red controls: the validator rejects a transferred pass, a changed inherited byte, a fresh row on the v1.6.3 build, a
  fresh row reusing an inherited evidence archive, a PENDING row with an Actual value and an unknown status.
- verification_tracker_v1.7.0.csv keeps the owner's 33 tracker rows byte-identical plus the "Test ID mapping" column.
- docs/v1.7.0/v1.6.4: the sanitized lineage (35 references; 34 point to the two final Q archives, sanitized with every
  referenced member identical) and the SX163OB manifest; no host paths.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "docs" / "v1.7.0"
L = D / "v1.6.4"
HANDOFF = Path(os.environ.get("SX_V170_HANDOFF", r"E:\sx_v170_work\in"))


def _gen():
    spec = importlib.util.spec_from_file_location("v170_make_register", D / "make_register.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _reg_rows():
    with (D / "register_v1.7.0.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_V170REG_inherited_source_pinned():
    g = _gen()
    v163 = g.V163_REGISTER.read_bytes()
    assert _sha(v163) == g.V163_REGISTER_SHA256
    assert _sha(v163 + b"\n") == g.HANDOFF_REGISTER_SHA256          # handoff = committed v1.6.3 file + one stray LF
    h = HANDOFF / "history" / "register.csv"
    if h.exists():
        assert h.read_bytes() == v163 + b"\n"
    t = HANDOFF / "03_Verification_tracker.csv"
    if t.exists():
        assert _sha(t.read_bytes()) == g.TRACKER_SHA256


def test_V170REG_36_inherited_rows_byte_identical():
    g = _gen()
    orig = g.V163_REGISTER.read_bytes().decode("utf-8").split("\r\n")
    new = (D / "register_v1.7.0.csv").read_bytes().decode("utf-8").split("\r\n")
    assert new[0].startswith("\ufeff") and orig[0].startswith("\ufeff")
    assert len([x for x in orig if x]) == 37
    for k in range(37):
        assert new[k].startswith(orig[k] + ","), k
    rows = _reg_rows()
    with g.V163_REGISTER.open(encoding="utf-8-sig", newline="") as f:
        old = list(csv.DictReader(f))
    assert len(old) == 36 and [r["Register row"] for r in rows[:36]] == [r["Register row"] for r in old]
    for o, n in zip(old, rows):
        assert {k: n[k] for k in o} == o
    assert list(rows[0])[16:] == g.NEW_COLS and list(rows[0])[:16] == list(old[0])


def test_V170REG_no_inherited_runtime_pass_and_no_fresh_rows_yet():
    g = _gen()
    rows = _reg_rows()
    # successor (records rec7): fresh rows F### are appended by the workstreams (kit F001 - F011); the 36 inherited rows
    # stay first and unchanged, and no fresh row may claim a run before a frozen v1.7.0 build exists
    inh, fresh = rows[:36], rows[36:]
    assert len(inh) == 36 and all(r["Origin"] != g.FRESH_ORIGIN for r in inh)
    for r in inh:
        assert r["Status"] == g.INHERITED_STATUS
        for c in ("Exact inputs", "Expected", "Actual", "Build", "Evidence", "Reviewer"):
            assert r[c] == "", (r["Register row"], c)
    # freeze successor preset in the build commit (lesson FREEZE162-06): before the freeze nothing has run on new bytes;
    # once make_register.FROZEN names the frozen build, a fresh row may carry a result of exactly that build
    for r in fresh:
        assert r["Origin"] == g.FRESH_ORIGIN, r["Register row"]
        if r["Status"] in ("PENDING", "NOT_RUN", "OWNER_DEFERRED"):
            assert r["Actual"] == "", r["Register row"]
            assert r["Build"].startswith("PENDING_FREEZE") or (g.FROZEN and r["Build"].startswith(g.FROZEN)), r["Register row"]
        else:
            assert g.FROZEN and r["Build"].startswith(g.FROZEN) and r["Actual"] and r["Evidence"], r["Register row"]
    assert g.check_register((D / "register_v1.7.0.csv").read_bytes()) == []


def test_V170REG_regenerates_byte_identically():
    g = _gen()
    reg = (D / "register_v1.7.0.csv").read_bytes()
    trk = (D / "verification_tracker_v1.7.0.csv").read_bytes()
    head = b"\r\n".join(reg.split(b"\r\n")[:37]) + b"\r\n"     # successor (rec7): fresh rows appended after the 36
    assert g.build_register(reg) == reg and g.build_register(None) == head
    assert g.build_tracker(None, trk) == trk
    assert g.main(["--check"]) == 0


def _free_ids(k=2):
    """successor (rec7): the next unused F### ids (the workstreams append F001 ...)."""
    used = {r["Register row"] for r in _reg_rows()}
    return [f"F{i:03d}" for i in range(1, 1000) if f"F{i:03d}" not in used][:k]


def _fresh(g, **kw):
    cols = list(_reg_rows()[0])
    r = dict.fromkeys(cols, "")
    r.update({"Origin": g.FRESH_ORIGIN, "Register row": _free_ids()[0], "Requirement": "AUD163-001",
              "Test IDs": "tests/test_x.py::test_a", "Exact inputs": "fixture X", "Expected": "3600",
              "Actual": "3600", "Build": "abcdef1", "Evidence": "E.zip (" + "1" * 64 + ")", "Reviewer": "R",
              "Status": "PASS"})
    r.update(kw)
    return g._csvline([r[c] for c in cols]) + "\r\n"


@pytest.mark.parametrize("case", ["transfer", "byte", "v163_build", "reuse_evidence", "pending_actual",
                                  "status", "owner_deferred_without_id", "fresh_ok"])
def test_V170REG_validator_red_controls(case):
    g = _gen()
    data = (D / "register_v1.7.0.csv").read_bytes().decode("utf-8")
    lines = data.split("\r\n")
    if case == "transfer":
        lines[1] = lines[1][: -len(g.INHERITED_STATUS)] + "PASS"
        data = "\r\n".join(lines)
    elif case == "byte":
        lines[5] = lines[5].replace("Q1", "Q2", 1)
        data = "\r\n".join(lines)
    elif case == "v163_build":
        data += _fresh(g, Build="45b4b871")
    elif case == "reuse_evidence":
        data += _fresh(g, Evidence="SX_F163_Q1_20261223_150323_812f862a.zip "
                                   "(8a5ba17628ea3ea798c123ce628a4e1896b04a6c53b65bf6ea7c5367c4c07d9c)")
    elif case == "pending_actual":
        data += _fresh(g, Status="PENDING")
    elif case == "status":
        data += _fresh(g, Status="PASSED")
    elif case == "owner_deferred_without_id":
        data += _fresh(g, Status="OWNER_DEFERRED", Actual="", Evidence="")
    elif case == "fresh_ok":
        data += _fresh(g) + _fresh(g, **{"Register row": _free_ids()[1], "Status": "OWNER_DEFERRED", "Actual": "",
                                         "Evidence": "OWN-170-01"})
    errs = g.check_register(data.encode("utf-8"))
    assert (errs == []) == (case == "fresh_ok"), errs


def test_V170REG_tracker_preserved_with_mapping_column():
    g = _gen()
    data = (D / "verification_tracker_v1.7.0.csv").read_bytes()
    assert g.check_tracker(data) == []
    with (D / "verification_tracker_v1.7.0.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 33 and list(rows[0])[-1] == g.TRACKER_COL and list(rows[0])[5] == "Test IDs"
    bad = data.decode("utf-8").replace("PENDING,,,,", "PASS,,,,", 1).encode("utf-8")
    assert g.check_tracker(bad)


def test_V170REG_v163_lineage_public_records():
    with (L / "V163_LINEAGE.csv").open(encoding="utf-8", newline="") as f:
        lin = list(csv.DictReader(f))
    refs = {r["Register row"]: r["Evidence path and hash"] for r in _reg_rows() if r["Evidence path and hash"]}
    assert len(lin) == len(refs) == 35 and {r["Register row"] for r in lin} == set(refs)
    q = [r for r in lin if r["Archive"].startswith("SX_F163_Q")]
    assert len(q) == 34 and {r["Archive"] for r in q} == {"SX_F163_Q1_20261223_150323_812f862a.zip",
                                                          "SX_F163_Q2_20261223_165101_3f64f3f8.zip"}
    for r in lin:
        assert r["Register SHA-256"] in refs[r["Register row"]] and r["Archive"] in refs[r["Register row"]]
        assert r["Raw archive SHA-256"] == r["Register SHA-256"]
        assert r["Lineage status"].startswith("RAW_MATCHES_REGISTER")
    for r in q:
        assert r["Member"] in refs[r["Register row"]]
        assert r["Archive hashes equal"] == "False" and "ARCHIVE_SANITIZED" in r["Lineage status"]
        assert r["Member in raw"] == r["Member in public"] == "True"
        assert r["Raw member SHA-256"] == r["Public member SHA-256"] and r["Member transform"] == "identity"
    ob = (L / "SX163OB_SHA256SUMS.txt").read_bytes()
    assert _sha(ob) == "fb42a45975deae7889355dede71adfdb1649688001c9936da7eaf055db88a584"
    assert len(ob.decode("ascii").splitlines()) == 32                # 32 files + the manifest itself = 33


def test_V170REG_public_records_have_no_host_paths():
    pat = re.compile(r"[A-Za-z]:\\|/mnt/|\\Users\\|/home/|sx_v1\d\d_work", re.I)
    for p in [*L.iterdir(), D / "register_v1.7.0.csv", D / "verification_tracker_v1.7.0.csv", D / "make_register.py"]:
        if p.is_file():
            assert not pat.search(p.read_text(encoding="utf-8-sig")), p
