"""v1.7.1 KIT: acceptance kit SX-ACC-1.7.1-1 = SX-ACC-1.7.0-1 unchanged (532 checks, 12 measurements; every case, id, measurement,
threshold, order, fixture pin, case fixture list and shipped-content pin) + case X171 (19 checks, modules cases_v171 / cases_v171_gui, no
measurement, no fixture).

Pure tests: contract identity (the digest of the SX-ACC-1.7.0-1 tables of the published v1.7.0 build 3d2316f9 reproduced without
X171; the byte copy of that build's contract.py is tests/fixtures/v171/contract_SX-ACC-1.7.0-1.py), the X171 inventory against the
case source and the registry, kit texts and version metadata. The case runs from source in test_v171_kit_cases.py.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "tests" / "fixtures" / "v171" / "contract_SX-ACC-1.7.0-1.py"   # = git show 3d2316f9:src/statexplore/acceptance/contract.py
OLD_SHA256 = "78b8a4b8699b12e609293946123290677c6c7deb55bb2841cb0558f8fbdfac23"
ACC_170_1_DIGEST = "9ab40dbf42d29fa10a6f5dd2483a40c5b199f63ec6e39852a155e5c68af5d267"      # _digest(contract, (), PINNED_FIXTURES, CASE_FIXTURES) at 3d2316f9
ACC_163_1_DIGEST = "436270e84e7984a924df9a1ab9ba51714e8e93f7bd5777a653f764c9b4fa926d"   # its lineage (tests/test_v170_kit.py)
V171 = ("X171",)
V180 = ("X180", "P180", "X181", "X190")   # v1.8.0 successor rule: SX-ACC-1.8.0-1 = SX-ACC-1.7.1-1 unchanged + X180 + P180 (tests/test_v180_kit.py); left out here
X171 = ["X171.inputs.regenerated", "X171.coverage.item_absent_in_group", "X171.coverage.one_value_blocks",   # = f171_rules.X171_IDS
        "X171.coverage.overlap_control", "X171.magnitude.large_small", "X171.magnitude.genuine_singularity",
        "X171.recovery.fit_after_refusal",
        "X171.stop.queued", "X171.stop.starting_r", "X171.stop.preparing_data", "X171.stop.active_fit",
        "X171.stop.finished_not_shown", "X171.stop.invariance", "X171.stop.refit_identical", "X171.stop.saved_project",
        "X171.diagram.six_factor_view", "X171.diagram.controls", "X171.diagram.exports", "X171.diagram.small_control"]


def _digest(contract, drop, pins, case_fixtures) -> str:
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(case_fixtures), pins, gen],
                                     sort_keys=True).encode()).hexdigest()


def _old_contract():
    assert hashlib.sha256(OLD.read_bytes()).hexdigest() == OLD_SHA256
    spec = importlib.util.spec_from_file_location("contract_sx_acc_170_1", OLD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_KIT171_pinned_digest_is_the_v170_build_contract():
    old = _old_contract()
    assert old.CONTRACT_VERSION == "SX-ACC-1.7.0-1" and sum(len(v) for v in old.INVENTORY.values()) == 532
    assert _digest(old, (), old.PINNED_FIXTURES, old.CASE_FIXTURES) == ACC_170_1_DIGEST
    assert _digest(old, ("S170",), old.PINNED_FIXTURES, old.CASE_FIXTURES) == ACC_163_1_DIGEST


def test_KIT171_contract_identity_inherited_532_unchanged():
    from statexplore.acceptance import contract

    old = _old_contract()
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")   # v1.7.1, or its successor (+ X180)
    assert _digest(contract, V171 + V180, contract.PINNED_FIXTURES, contract.CASE_FIXTURES) == ACC_170_1_DIGEST
    assert {c: v for c, v in contract.INVENTORY.items() if c not in V171 + V180} == old.INVENTORY
    assert sum(len(v) for c, v in contract.INVENTORY.items() if c not in V180) == 532 + 19 == 551
    assert contract.MEASUREMENTS == old.MEASUREMENTS and sum(len(v) for v in contract.MEASUREMENTS.values()) == 12
    assert [c for c in contract.CASE_ORDER if c not in V180] == old.CASE_ORDER + ["X171"] and contract.CASE_FIXTURES["X171"] == []
    assert contract.REAL_DISPLAY_CASES == old.REAL_DISPLAY_CASES == ["N1"] and contract.PENDING_CASES == {}
    for name in ("FIXTURE_SET", "MANUAL_FIXTURES", "SIM_REPLAY_SHA256", "PINNED_FIXTURES", "GENERATED_FIXTURES"):
        assert getattr(contract, name) == getattr(old, name), name                     # v1.7.1 changes no shipped content
    from statexplore.teaching_library import file_digest

    shipped = file_digest(ROOT / "src/statexplore/teaching_library/data/manifest.json")          # v1.8.0 successor: a new lesson
    assert contract.TEACHING_LIBRARY_MANIFEST in (old.TEACHING_LIBRARY_MANIFEST, shipped)
    assert contract.inherited_pins() == old.inherited_pins()
    assert contract.verify(["X171"], [], [], ["X171"], ["X171"])            # an empty run never satisfies the contract
    assert "(551 checks, 12 measurements)" in contract.__doc__ and old.__doc__.split("(532 checks, 12 measurements).")[0] in contract.__doc__


def test_KIT171_X171_inventory_is_the_case_source():
    from statexplore.acceptance import cases, cases_v171, contract

    assert [c for c, _n in cases_v171.X171_CHECKS + cases_v171.STOP_CHECKS + cases_v171.DIAGRAM_CHECKS] == contract.INVENTORY["X171"] == X171 and cases_v171.CHECK_IDS == {"X171": X171}
    assert ("X171", cases_v171.case_x171) in cases.CASES and [c for c, _ in cases.CASES] == contract.CASE_ORDER
    src = (ROOT / "src/statexplore/acceptance/cases_v171.py").read_text(encoding="utf-8")
    assert "_guarded(" in src and "ctx.measure(" not in src and "ctx.fixture" not in src
    assert "issue code" not in src and "sem.data.not_positive_definite" in src         # no assumed id of a new issue: only the old false claim


def test_KIT171_kit_texts_name_the_v171_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.7.1-1" in readme and "551 mandatory checks" in readme and "| X171 |" in readme
    assert "SX-ACC-1.7.0-1" in readme and "532 mandatory checks" in readme and "| S170 |" in readme   # lineage kept
    assert "StatExplore-1.7.1-portable.zip" in readme and any(f"StatExplore_v{v}_Acceptance_Results" in readme for v in ("1.7.1", "1.8.0", "1.8.1", "1.9.0"))   # v1.8.0 successor kit
    assert "StatExplore-1.7.0-portable.zip" in readme and readme.splitlines()[0].startswith(("# StatExplore 1.7.1 ", "# StatExplore 1.8.0 ", "# StatExplore 1.8.1 ", "# StatExplore 1.9.0 "))
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert "SX-ACC-1.7.1-1 = SX-ACC-1.7.0-1 + " in t and "X171" in t and "SX-ACC-1.7.0-1 = SX-ACC-1.6.3-1 + " in t, f
    assert not re.search(r"C:\\\\Users\\\\[A-Za-z]", readme)


def test_KIT171_version_metadata_1_7_1_without_candidate_label():
    import statexplore

    v = statexplore.__version__        # v1.8.0 successor rule: 1.8.0 (pinned exactly by tests/test_v180_kit.py)
    assert v in ("1.7.1", "1.8.0", "1.8.1", "1.9.0") and statexplore.__candidate__ is None
    assert f'version = "{v}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "packaging" / "statexplore.iss").read_text(encoding="utf-8")
    assert f"AppVersion={v}\n" in iss and f"OutputBaseFilename=StatExplore-{v}-Setup" in iss
    assert '"**Current version: 1.7.1**"' in (ROOT / "docs/v1.4.0-beta.3/make_registers.py").read_text(encoding="utf-8")


def test_KIT171_manual_acceptance_guide_exists():
    """The kit builder (tools/make_acceptance_kit.py) needs docs/*/manual_acceptance_v<version>.md."""
    t = (ROOT / "docs/v1.7.1/manual_acceptance_v1.7.1.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.7.1-1" in t and "551" in t and "OWNER_DEFERRED" in t
