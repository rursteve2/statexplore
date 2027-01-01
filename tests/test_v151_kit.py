"""v1.5.1 KIT: acceptance kit SX-ACC-1.5.1-1 = SX-ACC-1.5.0-1 unchanged (396 checks, 12 measurements; every case, id,
measurement, order, fixture policy and pin) except the shipped-content pin TEACHING_LIBRARY_MANIFEST (the corrected
v1.5.1 teaching library) + the corrective case X151 (12 checks, module cases_v151, no R, no measurement).

Pure tests here: contract identity (digest of the published SX-ACC-1.5.0-1 tables at 241076d), the X151 inventory
against the case source, the re-derived teaching pin, the pinned native references of X151 against the oracle record
(docs/v1.5.1/KIT_X151_ORACLE.md), kit texts. The case itself runs from source in tests/test_v151_kit_cases.py.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V151 = ("X151",)
V160 = ("V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # v1.7.0: + S170 (tests/test_v170_kit.py); v1.6.3: + X163 (tests/test_v163_kit.py); v1.6.2: + X162 (tests/test_v162_kit.py); v1.6.1: + X161 (tests/test_v161_kit.py); v1.6.0: SX-ACC-1.6.0-1 = SX-ACC-1.5.1-1 + V16 (tests/test_v160_kit.py); left out here
ACC_150_1_DIGEST = "11da249f67fe8cd7b534f51427807836300a0a69b0a3e53416070f5612e2d056"   # SX-ACC-1.5.0-1 at 241076d
TEACHING_150 = "25ca19271260fa09655ca8f7db9874413a3884c88b47f6f63842f1623f70416f"       # the v1.5.0 pin (history)


def _digest(contract, drop: tuple[str, ...]) -> str:
    """The digest of the contract tables without the cases in `drop` (the formula of test_v150_kit / test_f140_kit)."""
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(contract.inherited_case_fixtures()),
                                      contract.inherited_pins(), gen], sort_keys=True).encode()).hexdigest()


def test_KIT151_contract_identity_inherited_396_unchanged():
    from statexplore.acceptance import contract

    assert contract.CONTRACT_VERSION in ("SX-ACC-1.5.1-1", "SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")   # v1.5.1, or its successor (+ V16; + X161; + X162; + X163; + S170)
    assert _digest(contract, V151 + V160) == ACC_150_1_DIGEST                # every inherited case / id / pin / order
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in V151 + V160) == 396
    assert sum(len(v) for v in contract.MEASUREMENTS.values()) == 12 and "X151" not in contract.MEASUREMENTS
    assert len(contract.INVENTORY["X151"]) == 12 and sum(len(v) for k, v in contract.INVENTORY.items() if k not in V160) == 408
    assert [c for c in contract.CASE_ORDER if c not in V160][-1] == "X151" and contract.CASE_FIXTURES["X151"] == []
    assert contract.REAL_DISPLAY_CASES == ["N1"]
    assert not any(k.startswith("x151_") for k in contract.GENERATED_FIXTURES)          # no generated file
    inherited = {k for c, v in contract.INVENTORY.items() if c != "X151" for k in v}
    assert not inherited & set(contract.INVENTORY["X151"])
    assert all(k.startswith("X151.") for k in contract.INVENTORY["X151"])
    assert contract.verify(["X151"], [], [], ["X151"], ["X151"])             # an empty run never satisfies the contract
    assert contract.resolve({"X151"}) == (["X151"], [], "targeted")
    assert contract.resolve(None)[0] == contract.CASE_ORDER
    assert "(408 checks, 12 measurements)" in contract.__doc__ and "SX-ACC-1.5.1-1" in contract.__doc__   # lineage kept by 1.6.0
    assert "(396 checks, 12 measurements)" in contract.__doc__                        # lineage kept


def test_KIT151_X151_inventory_is_the_case_source():
    from statexplore.acceptance import cases, cases_v151, contract

    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    assert contract.INVENTORY["X151"] == cases_v151.CHECK_IDS["X151"]
    src = inspect.getsource(cases_v151)
    assert set(re.findall(r'check\(\s*"(X151\.[^"]+)"', src)) == set(contract.INVENTORY["X151"])
    # no R: the case never starts a worker or Rscript (it must run on any kit machine without the R runtime)
    assert "RSession" not in src and "ctx.rscript" not in src and "subprocess" not in src and "r_worker" not in src


def test_KIT151_teaching_manifest_pin_is_the_shipped_library():
    from statexplore import teaching_library as TL
    from statexplore.acceptance import contract

    man = ROOT / "src/statexplore/teaching_library/data/manifest.json"
    # SX-ACC-1.6.0-1 re-derives the pin for the v1.6.0 library (tests/test_v160_kit.py); the v1.5.1 value stays recorded
    assert TL.file_digest(man) == contract.TEACHING_LIBRARY_MANIFEST
    assert "3a05b2a6056388061627f5934133469e2e1123a7ce4f3f7c15bbd3a13f6e06ca" in inspect.getsource(contract)
    assert contract.TEACHING_LIBRARY_MANIFEST != TEACHING_150 and TEACHING_150 in inspect.getsource(contract)


def test_KIT151_X151_native_pins_equal_the_oracle_record():
    """The native values pinned in cases_v151 are the ones recorded in docs/v1.5.1/KIT_X151_ORACLE.md (produced by
    plain R 4.6.2 / mice 3.20.0 from the inputs recorded there), digit for digit."""
    from statexplore.acceptance import cases_v151 as K

    doc = (ROOT / "docs/v1.5.1/KIT_X151_ORACLE.md").read_text(encoding="utf-8")
    m = re.search(r"## 3\. Output.*?```json\n(\{.*?\})\n```", doc, re.S)
    out = json.loads(m.group(1))
    assert tuple(out["sim11_ci80"]) == K.NATIVE_SIM11_CI80
    assert (out["t1_qbar"], out["t1_se"], out["t1_df"]) == (K.NATIVE_T1["qbar"], K.NATIVE_T1["se"], K.NATIVE_T1["df"])
    assert {"greater": out["t1_p_greater"], "less": out["t1_p_less"], "two.sided": out["t1_p_two"]} == K.NATIVE_T1["p"]
    assert (out["t1_lower_greater"], out["t1_upper_less"]) == (K.NATIVE_T1["lower_greater"], K.NATIVE_T1["upper_less"])
    assert tuple(out["tost_1"]) == K.NATIVE_TOST[1.0] and tuple(out["tost_0.1"]) == K.NATIVE_TOST[0.1]
    assert "pool.scalar" in doc and "t.test" in doc and "conf.level = 0.8" in doc


def test_KIT151_kit_texts_name_the_v151_contract():
    kit = ROOT / "packaging/acceptance_kit"
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.5.1-1" in readme and "408 mandatory checks" in readme and "| X151 |" in readme   # lineage kept by 1.6.0
    assert "SX-ACC-1.5.0-1" in readme and "396 mandatory checks" in readme              # lineage kept
    for f in ("Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert ("SX-ACC-1.5.1-1" in t or "SX-ACC-1.6.0-1" in t or "SX-ACC-1.6.1-1" in t or "SX-ACC-1.6.2-1" in t or "SX-ACC-1.6.3-1" in t or "SX-ACC-1.7.0-1" in t or "SX-ACC-1.7.1-1" in t or "SX-ACC-1.8.0-1" in t or "SX-ACC-1.8.1-1" in t) and "X151" in t, f
    guide = (ROOT / "docs/v1.5.1/manual_acceptance_v1.5.1.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.5.1-1" in guide and "408" in guide and "X151" in guide
    assert not re.search(r"\b[0-9a-f]{40}\b", guide)
