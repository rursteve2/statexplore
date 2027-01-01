"""v1.6.1 KIT: acceptance kit SX-ACC-1.6.1-1 = SX-ACC-1.6.0-1 unchanged (483 checks, 12 measurements; every case, id,
measurement, threshold, order, fixture pin, case fixture list and shipped-content pin) + case X161 (12 checks, module
cases_v161, no measurement, no fixture, no R).

Pure tests: contract identity (the digest of the SX-ACC-1.6.0-1 tables of the v1.6.0 build 3b4309b reproduced without
X161), the X161 inventory against the case source and the registry, the audit pins in the case against the audit
handoff text, kit texts. The case runs from source in test_v161_kit_cases.py.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# SX-ACC-1.6.0-1 at 3b4309b (the published v1.6.0 build): _digest(contract, (), PINNED_FIXTURES, CASE_FIXTURES)
ACC_160_1_DIGEST = "4fa01f9ae6d094dee68ef930550f586694c2cc7f37411138126ee95188bc8972"
V161 = ("X161",)
V162 = ("X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # v1.6.2 successor rule: SX-ACC-1.6.2-1 = SX-ACC-1.6.1-1 unchanged + X162 (tests/test_v162_kit.py); v1.6.3: + X163 (tests/test_v163_kit.py); v1.7.0: + S170 (tests/test_v170_kit.py); left out here


def _digest(contract, drop, pins, case_fixtures) -> str:
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(case_fixtures), pins, gen],
                                     sort_keys=True).encode()).hexdigest()


def test_KIT161_contract_identity_inherited_483_unchanged():
    from statexplore.acceptance import contract

    assert contract.CONTRACT_VERSION in ("SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")   # v1.6.1, or its successor (+ X162; + X163; + S170)
    assert _digest(contract, V161 + V162, contract.PINNED_FIXTURES, contract.CASE_FIXTURES) == ACC_160_1_DIGEST
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V161 + V162) == 483
    assert len(contract.INVENTORY["X161"]) == 12 and sum(len(v) for k, v in contract.INVENTORY.items() if k not in V162) == 495
    assert sum(len(v) for v in contract.MEASUREMENTS.values()) == 12 and "X161" not in contract.MEASUREMENTS
    assert [c for c in contract.CASE_ORDER if c not in V162][-1] == "X161" and contract.CASE_FIXTURES["X161"] == []
    assert contract.REAL_DISPLAY_CASES == ["N1"] and contract.PENDING_CASES == {}
    # shipped-content pins unchanged (v1.6.1 changes no lesson, no simulation)
    # v1.7.0 successor rule: SX-ACC-1.7.0-1 re-derives the pin for the v1.7.0 teaching library (tests/test_v170_kit.py);
    # the v1.6.0 .. v1.6.3 value stays recorded in contract.py
    import inspect

    from statexplore.teaching_library import file_digest

    shipped = file_digest(ROOT / "src/statexplore/teaching_library/data/manifest.json")          # v1.8.0 successor: a new lesson
    assert contract.TEACHING_LIBRARY_MANIFEST in ("84c3c78cc8ed874ce70c9a7d8e0aeb3593ac1395522e4a75f217386eb0e2ae5d", "ed2cd8613f985b728d86d21e3eab2c2b62e5efcc3433514fe61ecf5c10a27285", shipped)
    assert "84c3c78cc8ed874ce70c9a7d8e0aeb3593ac1395522e4a75f217386eb0e2ae5d" in inspect.getsource(contract)
    assert contract.SIM_REPLAY_SHA256 == "a5faf641b2ce252df7257ff1d4036f09dd674a12c2f038d68beb1afc2d119717"
    inherited = {k for c, v in contract.INVENTORY.items() if c not in V161 + V162 for k in v}
    assert not inherited & set(contract.INVENTORY["X161"]) and all(k.startswith("X161.") for k in contract.INVENTORY["X161"])
    assert contract.verify(["X161"], [], [], ["X161"], ["X161"])            # an empty run never satisfies the contract
    assert "(495 checks, 12 measurements)" in contract.__doc__ and "(483 checks, 12 measurements)" in contract.__doc__


def test_KIT161_X161_inventory_is_the_case_source():
    from statexplore.acceptance import cases, cases_v161, contract

    assert [c for c, _n in cases_v161.X161_CHECKS] == contract.INVENTORY["X161"]
    assert ("X161", cases_v161.case_x161) in cases.CASES and [c for c, _ in cases.CASES] == contract.CASE_ORDER
    src = (ROOT / "src/statexplore/acceptance/cases_v161.py").read_text(encoding="utf-8")
    assert "_with_window" in src and 'page._inspector()' in src                      # the real page route, not API only
    assert "import pandas" not in src.split("def _oracle")[1].split("def _got")[0]  # the oracle shares no pandas code


def test_KIT161_audit_pins_are_the_handoff_expectations():
    """The pinned expectations are the audit's own statements (handoff README), not values read from the fix."""
    from statexplore.acceptance import cases_v161 as K

    assert K.AUDIT_001 == {"n_persons": 3, "eligible_distinct": {"y": 1}, "gap_range": (1.0, 1.0)}
    assert K.AUDIT_002 == {"key": ["site", "pid"], "incomplete_key_rows": 1, "eligible_distinct": {"y": 1}}
    assert K.AUD001_DATA == {"pid": [1, 1, 2, 2, 3, 3, None, None], "visit": [0, 0, 0, 1, 0, None, 0, 1],
                             "y": list(range(1, 9))}                         # = the audit's reproduce.py data
    assert K.RID == "d03.reshape.invalid_spec"


def test_KIT161_oracle_on_hand_examples():
    from statexplore.acceptance import cases_v161 as K

    o = K._oracle(K._rows_y(K.AUD001_DATA), False)
    assert (o["n_persons"], o["eligible_y"], o["gap_range"], o["incomplete"], o["missing_time"]) == (3, 1, (1.0, 1.0), 2, 1)
    assert (o["dup_cells"], o["ties"], o["conflicts_y"], o["conflict_persons_y"], o["row_metric"]) == (1, 1, 1, 1, 3)
    o2 = K._oracle(K._rows_y({"pid": [1, 1, 2, 2], "site": ["A", None, "B", "B"], "visit": [0, 1, 0, 1],
                              "y": [1, 2, 3, 4]}), True)
    assert (o2["n_persons"], o2["incomplete"], o2["eligible_y"], o2["singletons"]) == (2, 1, 1, 1)


def test_KIT161_kit_texts_name_the_v161_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.6.1-1" in readme and "495 mandatory checks" in readme and "| X161 |" in readme
    assert "StatExplore-1.6.1-portable.zip" in readme and any(f"StatExplore_v{v}_Acceptance_Results" in readme
                                                              for v in ("1.6.1", "1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0"))   # v1.6.2 / v1.6.3 / v1.7.0 successor kit
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert "SX-ACC-1.6.1-1" in t and "X161" in t, f
    assert not re.search(r"C:\\\\Users\\\\[A-Za-z]", readme)
    assert (ROOT / "docs/v1.6.1/manual_acceptance_v1.6.1.md").exists()            # the kit builder needs it
