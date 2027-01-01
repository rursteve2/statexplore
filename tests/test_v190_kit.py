"""v1.9.0 KIT: acceptance kit SX-ACC-1.9.0-1 = SX-ACC-1.8.1-1 unchanged (589 checks, 12 measurements) + the case X190 (10 checks, cases_v190). The
byte copy of the published v1.8.1 contract is tests/fixtures/v190/contract_SX-ACC-1.8.1-1.py. The case runs in test_v190_kit_cases.py."""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
from pathlib import Path

import statexplore

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "tests" / "fixtures" / "v190" / "contract_SX-ACC-1.8.1-1.py"       # = git show d0d2b185:src/statexplore/acceptance/contract.py
OLD_SHA256 = "d1f7e662e8bc44c5b20b48aa1b932c1521724d42c341f6b6fac18587699d4cfe"
NEW = ("X190",)


def old_contract():
    assert hashlib.sha256(OLD.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == OLD_SHA256
    spec = importlib.util.spec_from_file_location("contract_sx_acc_181_1", OLD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_KIT190_inherited_589_unchanged():
    from statexplore.acceptance import cases, cases_v190 as K, contract as C

    old = old_contract()
    assert old.CONTRACT_VERSION == "SX-ACC-1.8.1-1" and sum(map(len, old.INVENTORY.values())) == 589
    assert C.CONTRACT_VERSION == "SX-ACC-1.9.0-1" and C.CASE_ORDER == old.CASE_ORDER + ["X190"] == [c for c, _f in cases.CASES]
    assert {c: v for c, v in C.INVENTORY.items() if c not in NEW} == old.INVENTORY and sum(map(len, C.INVENTORY.values())) == 599
    assert {c: v for c, v in C.CASE_FIXTURES.items() if c not in NEW} == old.CASE_FIXTURES and C.CASE_FIXTURES["X190"] == []
    for n in ("MEASUREMENTS", "PINNED_FIXTURES", "GENERATED_FIXTURES", "MANUAL_FIXTURES", "FIXTURE_SET", "REAL_DISPLAY_CASES", "SIM_REPLAY_SHA256", "PENDING_CASES"):
        assert getattr(C, n) == getattr(old, n), n
    assert C.INVENTORY["X190"] == K.CHECK_IDS["X190"] and len(set(C.INVENTORY["X190"])) == 10
    assert C.verify(["X190"], [], [], ["X190"], ["X190"])                          # an empty run never satisfies the contract
    assert old.__doc__.split("(589 checks, 12 measurements).")[0] in C.__doc__ and "(599 checks, 12 measurements)" in C.__doc__


def test_KIT190_kit_texts_name_the_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.9.0-1" in readme.splitlines()[0] and "599 mandatory checks" in readme and "| X190 |" in readme and "| X181 |" in readme
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        assert "SX-ACC-1.9.0-1 = SX-ACC-1.8.1-1 + " in (kit / f).read_text(encoding="utf-8"), f


def test_KIT190_manual_guide_and_excel_checklist_exist():
    """make_acceptance_kit.py and mk_owner_bundle_f190.py refuse without them (found by the first trial build)."""
    t = (ROOT / "docs/v1.9.0/manual_acceptance_v1.9.0.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.9.0-1" in t and "599 of 599" in t and len(list((ROOT / "docs").rglob("manual_acceptance_v1.9.0.md"))) == 1
    assert (ROOT / "docs/v1.9.0/EXCEL_CHECKLIST_v1.9.0.md").is_file()


def test_KIT190_version():
    from statexplore.core import project

    assert statexplore.__version__ == "1.9.0" and statexplore.__candidate__ is None and project.PROJECT_VERSION_V190 == 7
    assert 'version = "1.9.0"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "packaging" / "statexplore.iss").read_text(encoding="utf-8")
    assert "AppVersion=1.9.0" in iss and "OutputBaseFilename=StatExplore-1.9.0-Setup" in iss


def test_KIT190_new_public_files_have_no_host_paths_or_names():
    pat = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]+(?:Users|sx)|/mnt/|\\Users\\|/home/|sx_v1\d\d|@(?:yahoo|gmail|outlook)", re.I)
    who = [t for t in (os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME")) if t and len(t) >= 5]
    files = [p for d in ("tests/fixtures/v190", "tools/planning190", "docs/v1.9.0") for p in (ROOT / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    files += [*(ROOT / "tests").glob("test_v190_*.py"), *(ROOT / "src/statexplore/extensions").glob("ws_*.py"), ROOT / "src/statexplore/acceptance/cases_v190.py",
              ROOT / "r/packages_v190_additions.lock.json"]
    for p in files:
        t = p.read_text(encoding="utf-8", errors="replace")
        assert not any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t, re.I) for w in who), (p.name, "identifier")
        assert p.name == "test_v190_kit.py" or not pat.search(t), (p.name, pat.search(t))
    tools = [p for p in (ROOT / "tools/fq190").rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    tools += [ROOT / "tools/release/mk_release_v190.py", *(ROOT / "tools").glob("perf_protocol_v190_*.json"), ROOT / "qa/ata_adapter/tests/test_v0140.py",
              ROOT / "qa/ata_adapter/reference/runtime/emulate_190.py", ROOT / "qa/ata_adapter/reference/runtime/Candidate_Runtime_Inventory_1.9.0.json"]
    for p in tools:
        t = p.read_text(encoding="utf-8", errors="replace")
        assert not any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t, re.I) for w in who), (p.name, "identifier")
        assert "GENERATED by tools/fq190/port_f190.py" in t or not pat.search(t), (p.name, pat.search(t))      # a ported file keeps the example folders of its source
