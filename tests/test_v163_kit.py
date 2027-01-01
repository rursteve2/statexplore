"""v1.6.3 KIT: acceptance kit SX-ACC-1.6.3-1 = SX-ACC-1.6.2-1 unchanged (502 checks, 12 measurements; every case, id,
measurement, threshold, order, fixture pin, case fixture list and shipped-content pin) + case X163 (7 checks, module
cases_v163, no measurement, no fixture, no R).

Pure tests: contract identity (the digest of the SX-ACC-1.6.2-1 tables of the published v1.6.2 build dc386fb reproduced
without X163; the byte copy of that build's contract.py is tests/fixtures/v163/contract_SX-ACC-1.6.2-1.py), the X163
inventory against the case source and the registry, the review pins in the case, kit texts and version metadata. The case
runs from source in test_v163_kit_cases.py.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# SX-ACC-1.6.2-1 at dc386fb (the published v1.6.2 build): _digest(contract, (), PINNED_FIXTURES, CASE_FIXTURES)
ACC_162_1_DIGEST = "441eed6be9c7bfb5efc09210d3ce66d73b3ea3a112fa1c55c831f3413c20e4e9"
ACC_161_1_DIGEST = "7582015ff8d64256a3e51d1c6bb331fdff3eebe3b7dd4e3d72a117a7c7a9f27d"   # its lineage (tests/test_v162_kit.py)
OLD = ROOT / "tests" / "fixtures" / "v163" / "contract_SX-ACC-1.6.2-1.py"   # = git show dc386fb:src/statexplore/acceptance/contract.py
OLD_SHA256 = "88830892972c8757ef6806cfee3df31492c079148edcfcc95fba04597293bc8f"
V163 = ("X163",)
V170 = ("S170", "X171", "X180", "P180", "X181", "X190")   # v1.7.1: + X171 (tests/test_v171_kit.py); v1.7.0 successor rule: SX-ACC-1.7.0-1 = SX-ACC-1.6.3-1 unchanged + S170 (tests/test_v170_kit.py); left out here
# the runner workstream (tools/fq163) hard-codes these ids
X163 = ["X163.date.relative_text_refused", "X163.date.origin_fixed", "X163.date.fixed_duplicate_control",
        "X163.date.excel_blank_control", "X163.reshape.numeric_schedule_refused", "X163.reshape.iso_replay",
        "X163.preflight.ar1_date_note"]


def _digest(contract, drop, pins, case_fixtures) -> str:
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(case_fixtures), pins, gen],
                                     sort_keys=True).encode()).hexdigest()


def _old_contract():
    assert hashlib.sha256(OLD.read_bytes()).hexdigest() == OLD_SHA256
    spec = importlib.util.spec_from_file_location("contract_sx_acc_162_1", OLD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_KIT163_pinned_digest_is_the_v162_build_contract():
    old = _old_contract()
    assert old.CONTRACT_VERSION == "SX-ACC-1.6.2-1" and sum(len(v) for v in old.INVENTORY.values()) == 502
    assert _digest(old, (), old.PINNED_FIXTURES, old.CASE_FIXTURES) == ACC_162_1_DIGEST
    # its own lineage: the SX-ACC-1.6.1-1 digest pinned by tests/test_v162_kit.py
    assert _digest(old, ("X162",), old.PINNED_FIXTURES, old.CASE_FIXTURES) == ACC_161_1_DIGEST


def test_KIT163_contract_identity_inherited_502_unchanged():
    from statexplore.acceptance import contract

    old = _old_contract()
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")   # v1.6.3, or its successor (+ S170)
    assert _digest(contract, V163 + V170, contract.PINNED_FIXTURES, contract.CASE_FIXTURES) == ACC_162_1_DIGEST
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V163 + V170) == 502
    assert len(contract.INVENTORY["X163"]) == 7 and sum(len(v) for k, v in contract.INVENTORY.items() if k not in V170) == 502 + 7 == 509
    assert sum(len(v) for v in contract.MEASUREMENTS.values()) == 12 and "X163" not in contract.MEASUREMENTS
    assert contract.MEASUREMENTS == old.MEASUREMENTS
    order = [c for c in contract.CASE_ORDER if c not in V170]
    assert order[-1] == "X163" and order[:-1] == old.CASE_ORDER
    assert contract.CASE_FIXTURES["X163"] == []
    assert contract.REAL_DISPLAY_CASES == old.REAL_DISPLAY_CASES == ["N1"] and contract.PENDING_CASES == {}
    # fixture set, manual fixtures and shipped-content pins unchanged (v1.6.3 changes no lesson, no simulation)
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
    assert contract.PINNED_FIXTURES == old.PINNED_FIXTURES and contract.GENERATED_FIXTURES == old.GENERATED_FIXTURES
    assert contract.inherited_pins() == old.inherited_pins()
    assert {c: v for c, v in contract.inherited_case_fixtures().items() if c not in V170} == \
        {**old.inherited_case_fixtures(), "X163": []}
    inherited = {k for c, v in contract.INVENTORY.items() if c not in V163 + V170 for k in v}
    assert not inherited & set(contract.INVENTORY["X163"]) and all(k.startswith("X163.") for k in contract.INVENTORY["X163"])
    assert {c: v for c, v in contract.INVENTORY.items() if c not in V163 + V170} == old.INVENTORY
    assert contract.verify(["X163"], [], [], ["X163"], ["X163"])            # an empty run never satisfies the contract
    assert "(509 checks, 12 measurements)" in contract.__doc__ and "(502 checks, 12 measurements)" in contract.__doc__
    assert old.__doc__.split("(502 checks, 12 measurements).")[0] in contract.__doc__        # lineage text kept


def test_KIT163_X163_inventory_is_the_case_source():
    from statexplore.acceptance import cases, cases_v163, contract

    assert [c for c, _n in cases_v163.X163_CHECKS] == contract.INVENTORY["X163"] == X163
    assert cases_v163.CHECK_IDS == {"X163": X163}
    assert ("X163", cases_v163.case_x163) in cases.CASES and [c for c, _ in cases.CASES] == contract.CASE_ORDER
    assert [c for c in contract.CASE_ORDER if c not in V170][-1] == "X163"
    src = (ROOT / "src/statexplore/acceptance/cases_v163.py").read_text(encoding="utf-8")
    assert "from openpyxl import Workbook" in src and "import_xlsx(" in src          # genuine workbooks, the app importer
    assert "_guarded(" in src and "time.sleep(" in src                               # every step guarded; repeated calls
    assert "RSession" not in src and "ctx.fixture" not in src                        # no R, no fixture


def test_KIT163_review_pins_are_independent_of_the_fix():
    """The pinned inputs / expectations are the review's own (labels.py / fixed.py / clock.py / extra.py) and the
    AUD161-001 audit counts of cases_v162, not values read from the fix."""
    from statexplore.acceptance import cases_v162
    from statexplore.acceptance import cases_v163 as K

    assert K.RELATIVE_ROWS == [(1, "now", 5), (1, "now", 6), (1, "today", 7)]
    assert K.FIXED_ROWS == [(1, "2020-01-01", 5), (1, "2020-01-01", 6)]
    assert K.BAD_ORIGINS == ["now", "today", " Today ", "2020-01", "2020"]
    assert K.FIXED_ORIGINS == {"2020-01-01": [0.0, 2.0], "2019-12-31T12:00": [0.5, 2.5]}
    origin = dt.datetime(2020, 1, 1)
    for o, expect in (("2020-01-01", origin), ("2019-12-31T12:00", dt.datetime(2019, 12, 31, 12))):
        days = [(d - expect) / dt.timedelta(days=1) for d in (origin, dt.datetime(2020, 1, 3))]
        assert K.FIXED_ORIGINS[o] == days                                            # plain datetime arithmetic
    assert K.NUMERIC_SCHEDULES == {"[0,1]": [0, 1], "[1,2]": [1, 2], "[0,86400000000000]": [0, 86400000000000],
                                   "[datetime,1]": [dt.datetime(2020, 1, 1), 1]}
    assert (K.RID, K.ORIGIN) == ("d03.reshape.invalid_spec", "2020-01-01")
    assert cases_v162.AUDIT_DATE_CONTROL["eligible_distinct"] == {"y": 0}           # the reused AUD161-001 control


def test_KIT163_kit_texts_name_the_v163_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.6.3-1" in readme and "509 mandatory checks" in readme and "| X163 |" in readme
    assert "SX-ACC-1.6.2-1" in readme and "502 mandatory checks" in readme and "| X162 |" in readme   # lineage kept
    assert "StatExplore-1.6.3-portable.zip" in readme and any(f"StatExplore_v{v}_Acceptance_Results" in readme
                                                              for v in ("1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0"))   # v1.7.0 successor kit
    assert "StatExplore-1.6.2-portable.zip" in readme                                                  # v1.6.2 kits named
    assert readme.splitlines()[0].startswith(("# StatExplore 1.6.3 ", "# StatExplore 1.7.0 ", "# StatExplore 1.7.1 ", "# StatExplore 1.8.0 ", "# StatExplore 1.8.1 ", "# StatExplore 1.9.0 "))
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert "SX-ACC-1.6.3-1 = SX-ACC-1.6.2-1 + " in t and "X163" in t and "SX-ACC-1.6.2-1 = SX-ACC-1.6.1-1 + " in t, f
    assert not re.search(r"C:\\\\Users\\\\[A-Za-z]", readme)


def test_KIT163_version_metadata_1_6_3_without_candidate_label():
    import statexplore

    v = statexplore.__version__        # v1.7.0 successor rule: 1.7.0 (pinned exactly by tests/test_v170_kit.py)
    assert v in ("1.6.3", "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0") and statexplore.__candidate__ is None
    assert f'version = "{v}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "packaging" / "statexplore.iss").read_text(encoding="utf-8")
    assert f"AppVersion={v}\n" in iss and f"OutputBaseFilename=StatExplore-{v}-Setup" in iss


def test_KIT163_manual_acceptance_guide_exists():
    """The kit builder (tools/make_acceptance_kit.py) needs docs/*/manual_acceptance_v<version>.md (records workstream)."""
    assert (ROOT / "docs/v1.6.3/manual_acceptance_v1.6.3.md").exists()
