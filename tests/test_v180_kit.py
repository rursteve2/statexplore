"""v1.8.0 KIT: acceptance kit SX-ACC-1.8.0-1 = SX-ACC-1.7.1-1 unchanged (551 checks, 12 measurements) + the cases X180 (20 checks, cases_v180) and P180
(10 checks, cases_v180_gui). The byte copy of the published v1.7.1 contract is tests/fixtures/v180/contract_SX-ACC-1.7.1-1.py. The cases run in
test_v180_kit_cases.py."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "tests" / "fixtures" / "v180" / "contract_SX-ACC-1.7.1-1.py"       # = git show ce067660:src/statexplore/acceptance/contract.py
OLD_SHA256 = "1dff604107ae33c0da35753bd42b7d2e6ba53d70790e18970389c715cd3f9306"
ACC_170_1_DIGEST = "9ab40dbf42d29fa10a6f5dd2483a40c5b199f63ec6e39852a155e5c68af5d267"     # its lineage (tests/test_v171_kit.py)

NEW = ("X180", "P180")
V181 = ("X181", "X190")   # v1.8.1 successor rule: SX-ACC-1.8.1-1 = SX-ACC-1.8.0-1 unchanged + X181 (tests/test_v181_kit.py); left out here


def old_contract():
    assert hashlib.sha256(OLD.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == OLD_SHA256
    spec = importlib.util.spec_from_file_location("contract_sx_acc_171_1", OLD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_KIT180_the_copy_is_the_v171_contract():
    old = old_contract()
    assert old.CONTRACT_VERSION == "SX-ACC-1.7.1-1" and sum(map(len, old.INVENTORY.values())) == 551
    f = lambda d: {k: v for k, v in d.items() if k != "X171"}                       # noqa: E731
    digest = hashlib.sha256(json.dumps([f(old.INVENTORY), f(old.MEASUREMENTS), [c for c in old.CASE_ORDER if c != "X171"], f(old.CASE_FIXTURES),
                                        old.PINNED_FIXTURES, old.GENERATED_FIXTURES], sort_keys=True).encode()).hexdigest()
    assert digest == ACC_170_1_DIGEST


def test_KIT180_inherited_551_unchanged():
    from statexplore.acceptance import cases, cases_v180 as K, cases_v180_gui as KG, contract as C

    old = old_contract()
    assert C.CONTRACT_VERSION in ("SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1") and C.CASE_ORDER == [c for c, _f in cases.CASES]   # v1.8.0, or its successor (+ X181)
    assert [c for c in C.CASE_ORDER if c not in V181] == old.CASE_ORDER + ["X180", "P180"]
    assert {c: v for c, v in C.INVENTORY.items() if c not in NEW + V181} == old.INVENTORY and sum(len(v) for c, v in C.INVENTORY.items() if c not in V181) == 581
    assert {c: v for c, v in C.CASE_FIXTURES.items() if c not in NEW + V181} == old.CASE_FIXTURES and C.CASE_FIXTURES["X180"] == C.CASE_FIXTURES["P180"] == []
    for n in ("MEASUREMENTS", "PINNED_FIXTURES", "GENERATED_FIXTURES", "MANUAL_FIXTURES", "FIXTURE_SET", "REAL_DISPLAY_CASES", "SIM_REPLAY_SHA256",
              "PENDING_CASES"):
        assert getattr(C, n) == getattr(old, n), n
    assert C.INVENTORY["P180"] == KG.CHECK_IDS["P180"] and len(set(C.INVENTORY["P180"])) == 10
    assert C.INVENTORY["X180"] == K.CHECK_IDS["X180"] and len(set(C.INVENTORY["X180"])) == 20
    assert C.verify(["X180"], [], [], ["X180"], ["X180"])                          # an empty run never satisfies the contract
    assert old.__doc__.split("(551 checks, 12 measurements).")[0] in C.__doc__ and "(581 checks, 12 measurements)" in C.__doc__


def test_KIT180_kit_texts_name_the_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert any(f"contract SX-ACC-{v}-1)" in readme.splitlines()[0] for v in ("1.8.0", "1.8.1", "1.9.0")) and "`SX-ACC-1.8.0-1`" in readme and "581 mandatory checks" in readme and "| X180 |" in readme and "| P180 |" in readme
    assert "`SX-ACC-1.7.1-1` = 551 mandatory checks" in readme and "| X171 |" in readme
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        assert "SX-ACC-1.8.0-1 = SX-ACC-1.7.1-1 + " in (kit / f).read_text(encoding="utf-8"), f
