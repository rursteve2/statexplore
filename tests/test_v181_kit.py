"""v1.8.1 KIT: acceptance kit SX-ACC-1.8.1-1 = SX-ACC-1.8.0-1 unchanged (581 checks, 12 measurements) + the case X181 (8 checks, cases_v181). The
byte copy of the published v1.8.0 contract is tests/fixtures/v181/contract_SX-ACC-1.8.0-1.py. The case runs in test_v181_kit_cases.py."""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
from pathlib import Path

import statexplore

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "tests" / "fixtures" / "v181" / "contract_SX-ACC-1.8.0-1.py"       # = git show e94dbf2e:src/statexplore/acceptance/contract.py
OLD_SHA256 = "bb3ae6accb0f03bfda3a4dea40609b8497bb3da45aa946c119d40ad73466d142"
NEW = ("X181",)
V190 = ("X190",)   # v1.9.0 successor rule: SX-ACC-1.9.0-1 = SX-ACC-1.8.1-1 unchanged + X190 (tests/test_v190_kit.py); left out here


def old_contract():
    assert hashlib.sha256(OLD.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == OLD_SHA256
    spec = importlib.util.spec_from_file_location("contract_sx_acc_180_1", OLD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_KIT181_inherited_581_unchanged():
    from statexplore.acceptance import cases, cases_v181 as K, contract as C

    old = old_contract()
    assert old.CONTRACT_VERSION == "SX-ACC-1.8.0-1" and sum(map(len, old.INVENTORY.values())) == 581
    assert C.CONTRACT_VERSION in ("SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1") and C.CASE_ORDER == [c for c, _f in cases.CASES]   # v1.8.1, or its successor (+ X190)
    assert [c for c in C.CASE_ORDER if c not in V190] == old.CASE_ORDER + ["X181"]
    assert {c: v for c, v in C.INVENTORY.items() if c not in NEW + V190} == old.INVENTORY and sum(len(v) for c, v in C.INVENTORY.items() if c not in V190) == 589
    assert {c: v for c, v in C.CASE_FIXTURES.items() if c not in NEW + V190} == old.CASE_FIXTURES and C.CASE_FIXTURES["X181"] == []
    for n in ("MEASUREMENTS", "PINNED_FIXTURES", "GENERATED_FIXTURES", "MANUAL_FIXTURES", "FIXTURE_SET", "REAL_DISPLAY_CASES", "SIM_REPLAY_SHA256",
              "PENDING_CASES"):
        assert getattr(C, n) == getattr(old, n), n
    assert C.INVENTORY["X181"] == K.CHECK_IDS["X181"] and len(set(C.INVENTORY["X181"])) == 8
    assert C.verify(["X181"], [], [], ["X181"], ["X181"])                          # an empty run never satisfies the contract
    assert old.__doc__.split("(581 checks, 12 measurements).")[0] in C.__doc__ and "(589 checks, 12 measurements)" in C.__doc__


def test_KIT181_kit_texts_name_the_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert any(f"contract SX-ACC-{v}-1)" in readme.splitlines()[0] for v in ("1.8.1", "1.9.0")) and "`SX-ACC-1.8.1-1` = 589" in readme and "589 mandatory checks" in readme and "| X181 |" in readme
    assert "`SX-ACC-1.8.0-1` = 581 mandatory checks" in readme and "| X180 |" in readme and "| P180 |" in readme
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        assert "SX-ACC-1.8.1-1 = SX-ACC-1.8.0-1 + " in (kit / f).read_text(encoding="utf-8"), f


def test_KIT181_version():
    assert statexplore.__version__ in ("1.8.1", "1.9.0") and statexplore.__candidate__ is None
    if statexplore.__version__ != "1.8.1":             # v1.9.0 successor: pinned by tests/test_v190_kit.py
        return
    spec = importlib.util.spec_from_file_location("_sx181_version_step", ROOT / "tools/fq181/version_step.py")
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    state, texts = v.plan()
    assert state == "DONE" and len(texts) == 4 and all("1.8.1" in t for t in texts.values())
    from statexplore.core import project

    assert project.PROJECT_VERSION_V180 == 6        # a corrective release: the file format of 1.8.0


def test_KIT181_new_public_files_have_no_host_paths_or_names():
    pat = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]+(?:Users|sx)|/mnt/|\\Users\\|/home/|sx_v1\d\d_work|@(?:yahoo|gmail|outlook)", re.I)
    who = [t for t in (os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME")) if t and len(t) >= 5]
    files = [p for d in ("tools/fq181", "tests/fixtures/v181/bound_v1.8.0-e94dbf2e") for p in (ROOT / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    files += [*(ROOT / "tests").glob("test_v181_kit*.py"), ROOT / "tools/release/mk_release_v181.py", *(ROOT / "tools").glob("perf_protocol_v181_*.json"),
              ROOT / "src/statexplore/acceptance/cases_v181.py", ROOT / "qa/ata_adapter/tests/test_v0131.py"]
    for p in files:
        t = p.read_text(encoding="utf-8", errors="replace")
        assert not any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t, re.I) for w in who), (p.name, "identifier")
        assert p.suffix != ".json" or not pat.search(t), (p.name, pat.search(t))
