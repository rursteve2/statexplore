"""v1.6.2 KIT: acceptance kit SX-ACC-1.6.2-1 = SX-ACC-1.6.1-1 unchanged (495 checks, 12 measurements; every case, id,
measurement, threshold, order, fixture pin, case fixture list and shipped-content pin) + case X162 (7 checks, module
cases_v162, no measurement, no fixture, no R).

Pure tests: contract identity (the digest of the SX-ACC-1.6.1-1 tables of the published v1.6.1 build e23cff2 reproduced
without X162; the byte copy of that build's contract.py is tests/fixtures/v162/contract_SX-ACC-1.6.1-1.py), the X162
inventory against the case source and the registry, the audit pins in the case against the audit handoff text, kit
texts. The case runs from source in test_v162_kit_cases.py.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# SX-ACC-1.6.1-1 at e23cff2 (the published v1.6.1 build): _digest(contract, (), PINNED_FIXTURES, CASE_FIXTURES)
ACC_161_1_DIGEST = "7582015ff8d64256a3e51d1c6bb331fdff3eebe3b7dd4e3d72a117a7c7a9f27d"
OLD = ROOT / "tests" / "fixtures" / "v162" / "contract_SX-ACC-1.6.1-1.py"   # = git show e23cff2:src/statexplore/acceptance/contract.py
OLD_SHA256 = "6e21f2cc2b206fee36b72819ad6849467dc22730082d6f9d3cbcbcc9c082f7f7"
V162 = ("X162",)
V163 = ("X163", "S170", "X171", "X180", "P180", "X181", "X190")   # v1.6.3 successor rule: SX-ACC-1.6.3-1 = SX-ACC-1.6.2-1 unchanged + X163 (tests/test_v163_kit.py); v1.7.0: + S170 (tests/test_v170_kit.py); left out here
X162 = ["X162.date.excel_blank_refused", "X162.date.positive_control", "X162.date.oracle_grid", "X162.date.type_safety",
        "X162.reshape.declared_coding", "X162.inspect.decimal_spacing", "X162.gui.inspector_dates"]
# the independent audit of v1.6.1 (StatExplore_161_Independent_Audit.zip, extracted); read when present
AUDIT = Path(os.environ.get("SX_AUD161_DIR", r"E:\sx_v162_work\in\audit"))


def _digest(contract, drop, pins, case_fixtures) -> str:
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(case_fixtures), pins, gen],
                                     sort_keys=True).encode()).hexdigest()


def _old_contract():
    assert hashlib.sha256(OLD.read_bytes()).hexdigest() == OLD_SHA256
    spec = importlib.util.spec_from_file_location("contract_sx_acc_161_1", OLD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_KIT162_pinned_digest_is_the_v161_build_contract():
    old = _old_contract()
    assert old.CONTRACT_VERSION == "SX-ACC-1.6.1-1" and sum(len(v) for v in old.INVENTORY.values()) == 495
    assert _digest(old, (), old.PINNED_FIXTURES, old.CASE_FIXTURES) == ACC_161_1_DIGEST
    # its own lineage: the SX-ACC-1.6.0-1 digest pinned by tests/test_v161_kit.py
    assert _digest(old, ("X161",), old.PINNED_FIXTURES, old.CASE_FIXTURES) == \
        "4fa01f9ae6d094dee68ef930550f586694c2cc7f37411138126ee95188bc8972"


def test_KIT162_contract_identity_inherited_495_unchanged():
    from statexplore.acceptance import contract

    old = _old_contract()
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")   # v1.6.2, or its successor (+ X163; + S170)
    assert _digest(contract, V162 + V163, contract.PINNED_FIXTURES, contract.CASE_FIXTURES) == ACC_161_1_DIGEST
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V162 + V163) == 495
    assert len(contract.INVENTORY["X162"]) == 7 and sum(len(v) for k, v in contract.INVENTORY.items() if k not in V163) == 495 + 7 == 502
    assert sum(len(v) for v in contract.MEASUREMENTS.values()) == 12 and "X162" not in contract.MEASUREMENTS
    order = [c for c in contract.CASE_ORDER if c not in V163]
    assert order[-1] == "X162" and order[:-1] == old.CASE_ORDER
    assert contract.CASE_FIXTURES["X162"] == []
    assert contract.REAL_DISPLAY_CASES == old.REAL_DISPLAY_CASES == ["N1"] and contract.PENDING_CASES == {}
    # fixture set, manual fixtures and shipped-content pins unchanged (v1.6.2 changes no lesson, no simulation)
    assert (contract.FIXTURE_SET, contract.MANUAL_FIXTURES) == (old.FIXTURE_SET, old.MANUAL_FIXTURES)
    assert old.TEACHING_LIBRARY_MANIFEST == "84c3c78cc8ed874ce70c9a7d8e0aeb3593ac1395522e4a75f217386eb0e2ae5d"
    # v1.7.0 successor rule: SX-ACC-1.7.0-1 re-derives the pin for the v1.7.0 teaching library (tests/test_v170_kit.py);
    # the v1.6.0 .. v1.6.3 value stays recorded in contract.py
    import inspect

    from statexplore.teaching_library import file_digest

    shipped = file_digest(ROOT / "src/statexplore/teaching_library/data/manifest.json")          # v1.8.0 successor: a new lesson
    assert contract.TEACHING_LIBRARY_MANIFEST in ("84c3c78cc8ed874ce70c9a7d8e0aeb3593ac1395522e4a75f217386eb0e2ae5d", "ed2cd8613f985b728d86d21e3eab2c2b62e5efcc3433514fe61ecf5c10a27285", shipped)
    assert "84c3c78cc8ed874ce70c9a7d8e0aeb3593ac1395522e4a75f217386eb0e2ae5d" in inspect.getsource(contract)
    assert contract.SIM_REPLAY_SHA256 == old.SIM_REPLAY_SHA256 == \
        "a5faf641b2ce252df7257ff1d4036f09dd674a12c2f038d68beb1afc2d119717"
    assert contract.inherited_pins() == old.inherited_pins()
    assert {c: v for c, v in contract.inherited_case_fixtures().items() if c not in V163} == \
        {**old.inherited_case_fixtures(), "X162": []}
    inherited = {k for c, v in contract.INVENTORY.items() if c not in V162 + V163 for k in v}
    assert not inherited & set(contract.INVENTORY["X162"]) and all(k.startswith("X162.") for k in contract.INVENTORY["X162"])
    assert contract.verify(["X162"], [], [], ["X162"], ["X162"])            # an empty run never satisfies the contract
    assert "(502 checks, 12 measurements)" in contract.__doc__ and "(495 checks, 12 measurements)" in contract.__doc__


def test_KIT162_X162_inventory_is_the_case_source():
    from statexplore.acceptance import cases, cases_v162, contract

    assert [c for c, _n in cases_v162.X162_CHECKS] == contract.INVENTORY["X162"] == X162
    assert cases_v162.CHECK_IDS == {"X162": X162}
    assert ("X162", cases_v162.case_x162) in cases.CASES and [c for c, _ in cases.CASES] == contract.CASE_ORDER
    src = (ROOT / "src/statexplore/acceptance/cases_v162.py").read_text(encoding="utf-8")
    assert "_with_window" in src and "page._inspector()" in src                      # the real page route, not API only
    assert "from openpyxl import Workbook" in src and "import_xlsx(" in src          # a genuine workbook, the app importer
    assert "from .cases_v161 import _oracle" in src                                  # the independent brute-force oracle


def test_KIT162_audit_pins_are_the_handoff_expectations():
    """The pinned expectations are the audit's own statements (developer handoff, gui.log, dates311.log, probes311.log),
    not values read from the fix."""
    import datetime as dt

    from statexplore.acceptance import cases_v162 as K

    assert K.AUDIT_ROWS == [(1, dt.datetime(2020, 1, 1), 5), (1, None, 6)]          # handoff table (blank date cell)
    assert K.POSITIVE_ROWS == [(1, dt.datetime(2020, 1, 1), 5), (1, dt.datetime(2020, 1, 3), 6)]
    assert K.AUDIT_DATE_CONTROL == {"missing_time_rows": 1, "distinct_visits": {"y": 1}, "eligible_distinct": {"y": 0},
                                    "gap_range": None, "repeated_eligible": 1}
    assert K.V161_NUMERIC == "1 eligible person, gaps between distinct times 9.22495e+18 to 9.22495e+18"
    assert (K.RID, K.EQUI, K.ORIGIN) == ("d03.reshape.invalid_spec", "d03.time.equidistant_substitution", "2020-01-01")


def _audit_file(name: str) -> str:
    p = AUDIT / name
    if not p.exists():
        pytest.skip(f"audit handoff not present ({p}); set SX_AUD161_DIR")
    return p.read_text(encoding="utf-8")


def test_KIT162_audit_pins_match_the_audit_handoff_text():
    """Cross-check of the pins against the audit files themselves (when the extracted audit is present)."""
    from statexplore.acceptance import cases_v162 as K

    hand = _audit_file("StatExplore_161_Developer_Handoff.md")
    assert "| 1 | 2020-01-01 | 5 |" in hand and "| 1 | leave empty | 6 |" in hand                    # AUDIT_ROWS
    assert "Date / time, days and origin 2020-01-01" in hand                                     # ORIGIN
    assert ("Date / time reports one missing time, zero eligible people and no gap" in hand
            and "The separate row metric of one is correct" in hand)                             # AUDIT_DATE_CONTROL
    assert "['0','bad','1'] and ['0','Inf'] are accepted" in hand and "[0,2,7] is also accepted under occasion" in hand
    assert "flags [0,0.1,0.2,0.3] as irregular" in hand
    gui = _audit_file("results/gui.log")
    numeric, datetime_ = gui.split("\ndatetime ")
    assert K.V161_NUMERIC.split(", ", 1)[1] in numeric and "repeated-measures eligible): y 1" in numeric
    for line in ("Rows with a missing time value (excluded from the visit checks below): 1",
                 "Persons with >= 2 distinct observed visits (repeated-measures eligible): y 0 -- no person is eligible",
                 "Row count, not visits: persons with >= 2 rows holding an observed value: 1"):
        assert line in datetime_, line
    assert "gaps between distinct times" not in datetime_                                      # no gap
    src = (ROOT / "src/statexplore/acceptance/cases_v162.py").read_text(encoding="utf-8")
    assert '"Rows with a missing time value (excluded from the visit checks below): 1" in d' in src
    assert '"repeated-measures eligible): y 0 -- no person is eligible" in d' in src
    dates = _audit_file("results/dates311.log")
    assert "us datetime [0.0, nan] 1 {'y': 0} None" in dates and "ns datetime [0.0, nan] 1 {'y': 0} None" in dates
    assert "us numeric [1577836800000000.0, -9.223372036854776e+18] 0 {'y': 1}" in dates          # the v1.6.1 defect
    probes = {r["case"]: r for r in map(json.loads, _audit_file("results/probes311.log").splitlines())}
    for kind in ("numeric", "occasion_index"):
        for label in ("bad", "text_inf"):
            assert probes[f"{kind}/{label}/wide_to_long"]["expected"] == K.RID
    assert probes["occasion_index/irregular/wide_to_long"]["expected"] == K.EQUI
    assert "'time': {0: '0', 1: '1', 2: 'bad'}" in probes["numeric/bad/wide_to_long"]["actual"]
    assert "'time': {0: '0', 1: 'Inf'}" in probes["numeric/text_inf/wide_to_long"]["actual"]
    assert "'time': {0: 0.0, 1: 2.0, 2: 7.0}" in probes["occasion_index/irregular/wide_to_long"]["actual"]
    dec = probes["decimal"]
    assert dec["verdict"] == "DIFFERENCE" and dec["mismatches"] == ["persons_irregular_gaps"]
    assert (dec["expected"]["persons_irregular_gaps"], tuple(dec["expected"]["gap_range"])) == (0, (0.09999999999999998, 0.1))
    assert "(0, (0.09999999999999998, 0.1), 1)" in src                                          # the case pin


def test_KIT162_kit_texts_name_the_v162_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.6.2-1" in readme and "502 mandatory checks" in readme and "| X162 |" in readme
    assert "SX-ACC-1.6.1-1" in readme and "495 mandatory checks" in readme and "| X161 |" in readme   # lineage kept
    assert "StatExplore-1.6.2-portable.zip" in readme and any(f"StatExplore_v{v}_Acceptance_Results" in readme
                                                              for v in ("1.6.2", "1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0"))   # v1.6.3 / v1.7.0 successor kit
    assert readme.splitlines()[0].startswith(("# StatExplore 1.6.2 ", "# StatExplore 1.6.3 ", "# StatExplore 1.7.0 ", "# StatExplore 1.7.1 ", "# StatExplore 1.8.0 ", "# StatExplore 1.8.1 ", "# StatExplore 1.9.0 "))
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert "SX-ACC-1.6.2-1 = SX-ACC-1.6.1-1 + " in t and "X162" in t, f
    assert not re.search(r"C:\\\\Users\\\\[A-Za-z]", readme)


def test_KIT162_manual_acceptance_guide_exists():
    """The kit builder (tools/make_acceptance_kit.py) needs docs/*/manual_acceptance_v<version>.md (records workstream)."""
    assert (ROOT / "docs/v1.6.2/manual_acceptance_v1.6.2.md").exists()
