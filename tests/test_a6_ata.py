"""Alpha.6 WS-F (ATA adapter 0.6.0 / acceptance kit SX-ACC-1.4.0a6-1): regression tests named after the directive IDs.

EXT-A5-07 (testing interface): the adapter blocked every case of the Alpha.5 candidate because it accepted only the
historical Alpha.2 R runtime (144 packages). The candidate runtime is now verified against a pinned candidate inventory
that is itself proved against the unchanged Alpha.2 trust anchors and an explicit approved-additions list. The adapter's
own unittest suite (qa/ata_adapter/tests, test_x16.py) holds the full negative controls; these pytest tests are the
red / green record in the application's suite. R / runtime tests skip without the environment named in each skip.
"""
from __future__ import annotations

V15 = ("C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # SX-ACC-1.5.0-1 / SX-ACC-1.5.1-1 (X151) / SX-ACC-1.6.0-1 (V16) / SX-ACC-1.6.1-1 (X161) / SX-ACC-1.6.2-1 (X162) / SX-ACC-1.6.3-1 (X163) / SX-ACC-1.7.0-1 (S170) successor cases (v1.5.0 kit): not part of this contract

import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ATA = ROOT / "qa/ata_adapter"
sys.path.insert(0, str(ATA))
from controller import adapter as A, review, runtime, x15, x16, x16gui  # noqa: E402

CAND = os.environ.get("ATA_CANDIDATE_PORTABLE_DIR")      # an extracted candidate portable (157-package runtime)
A2_ZIP = os.environ.get("ATA_PORTABLE_ZIP")              # the accepted Alpha.2 portable ZIP (trust anchor)


def _x16_tests():
    spec = importlib.util.spec_from_file_location("ata_test_x16", ATA / "tests/test_x16.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


# ---- EXT-A5-07 -------------------------------------------------------------------------------------------------------------
def test_ext_a5_07_historical_trust_anchors_unchanged():
    """The Alpha.2 anchors and the historical lock stay byte-identical (pins unchanged since Alpha.2)."""
    assert (A.SRC_PIN, A.PORTABLE_PIN) == ("b9c24312434938cf11927f6712e19405172381e62d21a92505f51c74bee94d82",
                                           "b81784d2571323782aa1a32f5d1920cce49c8d08699f69dfe3e24df6b757380b")
    assert hashlib.sha256((ATA / "reference/Accepted_R_Package_Lock.json").read_bytes()).hexdigest() == runtime.BASELINE_LOCK_PIN
    assert len(runtime.baseline_lock()["packages"]) == 144


def test_ext_a5_07_candidate_inventory_is_lock_plus_approved_additions():
    # alpha.7 (WS-K, intended): adapter 0.7.0 keeps the alpha.6 rule (inventory and pin unchanged) for 0.6.0 replays and
    # adds the alpha.7 rule with the same package set (qa/ata_adapter/tests/test_x17.py)
    inv = runtime.inventory(runtime.RULE_CANDIDATE_A6)       # pinned (code constant) and consistent with the anchors
    base, add = runtime.baseline_lock()["packages"], runtime.approved_additions()
    assert len(add) == 13 and add["flexplot"] == "0.27.0" and not set(add) & set(base)
    assert {k: v["version"] for k, v in inv["packages"].items()} == {**base, **add}
    assert len(inv["packages"]) == 157 and inv["candidate"] == A.CANDIDATE_RULE["0.6.0"] == "1.4.0-alpha.6"
    assert runtime.INVENTORY_PIN_A6 == "778cc861ad537edbff57e1b945c32725fb5045a0ad2fb9bfaa71cde2810fbadc"


@pytest.mark.parametrize("name", ["test_unapproved_extra_package", "test_extra_unapproved_files", "test_missing_files",
                                  "test_altered_files", "test_wrong_versions", "test_altered_candidate_lock",
                                  "test_trust_files_and_pins", "test_optional_uninstall_log"])
def test_ext_a5_07_integrity_gates_fail_closed(name):
    """Synthetic runtimes: every unapproved extra, missing / altered file, wrong version, altered lock or other trust file
    is refused (the adapter's own negative controls, run here as well)."""
    m = _x16_tests()
    t = m.SyntheticRuntime(name)
    getattr(t, name)()


def test_ext_a5_07_valid_synthetic_runtime_verifies():
    m = _x16_tests()
    with m.synthetic() as (tmp, base, zp):
        assert m.verify(base, zp) == 9


@pytest.mark.skipif(not (CAND and A2_ZIP), reason="ATA_CANDIDATE_PORTABLE_DIR / ATA_PORTABLE_ZIP not set")
def test_ext_a5_07_candidate_runtime_red_under_old_rule_green_under_new():
    c = Path(CAND)
    with pytest.raises(ValueError):            # red: the 0.5.0 rule (accepted Alpha.2 files only) blocks the candidate
        A.verify_runtime(Path(A2_ZIP), c / "R/bin/x64/Rscript.exe", c / "rlib")
    # v1.5.0: the candidate is the 1.5.0 portable (+ mice 3.20.0): the alpha.6 rule (8844 files) refuses its extra files,
    # the current rule verifies every file (adapter 0.10.0; the same check as qa/ata_adapter/tests/test_x16.py)
    with pytest.raises(ValueError, match="unexpected runtime files"):
        A.verify_runtime(Path(A2_ZIP), c / "R/bin/x64/Rscript.exe", c / "rlib", runtime.RULE_CANDIDATE_A6)
    assert A.verify_runtime(Path(A2_ZIP), c / "R/bin/x64/Rscript.exe", c / "rlib", runtime.RULE_CURRENT) == \
        len(runtime.inventory(runtime.RULE_CURRENT)["files"])


def test_ext_a5_07_new_contract_identity_and_versions():
    # alpha.7 (WS-K, intended): adapter 0.7.0 / ATA-CONTRACT-1.7.0 = 1.6.0 unchanged + ATA-210..213 (test_x17.py);
    # pre-beta (WS-KIT, intended): adapter 0.8.0 / ATA-CONTRACT-1.8.0 = 1.7.0 unchanged + ATA-214, ATA-215 (test_x18.py);
    # Beta.2 (intended): adapter 0.9.0 keeps ATA-CONTRACT-1.8.0 (test_v090.py, tests/test_b2_ata.py)
    # v1.5.0 (WS kit): adapter 0.10.0 / ATA-CONTRACT-1.9.0 = 1.8.0 unchanged + v1.5 cases (qa/ata_adapter/tests/test_v0100.py)
    # v1.5.1: adapter 0.10.1 keeps ATA-CONTRACT-1.9.0, candidate 1.5.1 (qa/ata_adapter/tests/test_v0101.py)
    # v1.6.1: adapter 0.11.1 keeps ATA-CONTRACT-1.10.0, candidate 1.6.1 (qa/ata_adapter/tests/test_v0111.py)
    # v1.6.2: adapter 0.11.2 keeps ATA-CONTRACT-1.10.0, candidate 1.6.2 (qa/ata_adapter/tests/test_v0112.py)
    # v1.6.3: adapter 0.11.3 keeps ATA-CONTRACT-1.10.0, candidate 1.6.3 (qa/ata_adapter/tests/test_v0113.py)
    # v1.7.0: adapter 0.12.0, ATA-CONTRACT-1.11.0 = 1.10.0 + ATA-228 ... ATA-233, candidate 1.7.0 (qa/ata_adapter/tests/test_v0120.py)
    # v1.7.1: adapter 0.12.1, ATA-CONTRACT-1.11.0 unchanged, candidate 1.7.1 (qa/ata_adapter/tests/test_v0121.py)
    # v1.8.0: adapter 0.13.0, ATA-CONTRACT-1.11.0 unchanged, candidate 1.8.0 (qa/ata_adapter/tests/test_v0130.py)
    # v1.8.1: adapter 0.13.1, ATA-CONTRACT-1.11.0 unchanged, candidate 1.8.1 (qa/ata_adapter/tests/test_v0131.py)
    # v1.9.0: adapter 0.14.0, ATA-CONTRACT-1.11.0 unchanged, candidate 1.9.0 (qa/ata_adapter/tests/test_v0140.py)
    assert (A.ADAPTER_VERSION, x16.VERSION, x15.VERSION) == ("0.14.0", "ATA-CONTRACT-1.6.0", "ATA-CONTRACT-1.5.0")
    assert A.CANDIDATE_RULE["0.5.0"] == "1.4.0-alpha.5" and A.CANDIDATE_RULE["0.6.0"] == "1.4.0-alpha.6"
    assert A.IDS[:30] == A.IDS_15 and A.IDS[30:33] == x16.IDS and A.IDS_16 == A.IDS[:33]
    assert review.LEGACY["0.5.0"]["contract"] == x15.VERSION     # 0.5.0 archives replay under their own rules
    assert len(x16.load_contract()) == 41 and len(x16gui.load_contract()) == 69


def test_ext_a5_07_gui_routes_declared():
    assert A.GUI_2XX_16 == x16gui.IDS and "ATA-206" not in A.GUI_2XX and A.GUI_2XX[:len(x16gui.IDS)] == x16gui.IDS
    assert not any(A.gui_planned(c, "0.5.0") for c in x15.IDS)
    assert all(A.gui_planned(c) for c in x16gui.IDS)


def test_ext_a4_07_ata209_declares_strict_binding():
    """EXT-A4-07 (reopened) as an adapter contract: a missing / empty / absent script fingerprint must be unverifiable,
    a changed one a mismatch; the scorer fails the old 'verified' verdict (negative control)."""
    rows = {r["check_id"]: r for r in x16.load_contract() if r["case_id"] == "ATA-209"}
    for k in ("missing_script_hash", "missing_script_hash_with_binding", "absent_script_hash", "empty_script_hash", "incomplete_binding"):
        assert rows[f"ATA-209.{k}"]["oracle"] == 'EXACT:"unverifiable"'
    for k in ("changed_script", "changed_script_hash"):
        assert rows[f"ATA-209.{k}"]["oracle"] == 'EXACT:"mismatch"'
    old = {"status": "verified", "ok": True, "problems": [], "checked": ["a", "b", "c", "d", "e"]}
    assert not x16._status(old, "unverifiable", "script")
    assert x16._status({"status": "unverifiable", "ok": False, "problems": ["no script fingerprint (SHA-256) was recorded"]}, "unverifiable", "script")
    assert x16._status({"status": "verified", "ok": True, "problems": [], "checked": list("abcde")}, "verified")


# ---- acceptance kit SX-ACC-1.4.0a6-1 ---------------------------------------------------------------------------------------
def test_acceptance_kit_a6_identity_with_unchanged_inventory():
    """alpha.7 (WS-K, intended): the kit is now SX-ACC-1.4.0a7-1 = this a6-1 contract unchanged + case A7
    (tests/test_a7_acceptance.py). The a6-1 part (232 checks, A6 = 23) is still asserted here in full."""
    from statexplore.acceptance import contract

    # pre-beta (WS-KIT, intended): beta.1 = a7-1 unchanged + case B1 (tests/test_pb_acceptance.py); B1 is left out here
    # beta.2 (WS-KIT, intended): SX-ACC-1.4.0b2-1 = b1-1 unchanged + case B2 (tests/test_b2_kit.py); B2 is left out too
    # beta.3 (WS-KIT, intended): SX-ACC-1.4.0b3-1 = b2-1 unchanged + case B3 (tests/test_b3_kit.py); B3 is left out too;
    # v1.4.0 final: SX-ACC-1.4.0-1 = b3-1 unchanged + case F1 (tests/test_f140_kit.py); F1 is left out as well
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.4.0a6-1", "SX-ACC-1.4.0a7-1", "SX-ACC-1.4.0b1-1", "SX-ACC-1.4.0b2-1",
                                         "SX-ACC-1.4.0b3-1",
                                         "SX-ACC-1.4.0-1", "SX-ACC-1.5.0-1", "SX-ACC-1.5.1-1", "SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")
    a6 = {k: v for k, v in contract.INVENTORY.items() if k not in ("A7", "B1", "B2", "B3", "F1") + V15}
    assert sum(len(v) for v in a6.values()) == 232 and len(contract.INVENTORY["A6"]) == 23
    # every case, check id, measurement and pin of SX-ACC-1.4.0a5-1 unchanged (digest of the a5-1 tables without A6 / A7)
    a5 = lambda d: {k: v for k, v in d.items() if k not in ("A6", "A7", "B1", "B2", "B3", "F1") + V15}          # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(("a6_", "a7_", "b1_", "b2_", "b3_", "f1_", "g15_"))}
    digest = hashlib.sha256(json.dumps([a5(contract.INVENTORY), a5(contract.MEASUREMENTS), [c for c in contract.CASE_ORDER if c not in ("A6", "A7", "B1", "B2", "B3", "F1") + V15],
                                        a5(contract.inherited_case_fixtures()), contract.inherited_pins(), gen], sort_keys=True).encode()).hexdigest()
    assert digest == "941adfeb9958983b21d22838b7e15b429de0d00a2c18b6108d72c38095366d52"
    assert [c for c in contract.CASE_ORDER if c not in ("A7", "B1", "B2", "B3", "F1") + V15][-1] == "A6" and "A6" not in contract.MEASUREMENTS


def test_acceptance_case_a6_inventory_fixtures_and_embedded_data(tmp_path):
    import csv
    import inspect
    import re as _re

    from statexplore.acceptance import a6_data, cases, cases_a6, contract

    inv = contract.INVENTORY["A6"]
    assert inv == cases_a6.CHECK_IDS and len(set(inv)) == 23
    assert set(_re.findall(r'ctx\.check\(\s*"(A6\.[^"]+)"', inspect.getsource(cases_a6))) == set(inv)
    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    files = cases_a6.write_fixtures(tmp_path)
    assert {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in files.items()} == \
        {n: v for n, v in contract.GENERATED_FIXTURES.items() if n.startswith("a6_")}
    # the embedded reference data are verbatim copies of the repository fixtures
    rec = json.loads((ROOT / "tests/fixtures/a3/r8d0a0c6/8d0a0c6_records.json").read_text(encoding="utf-8"))["lm_pi_extrapolated"]
    assert json.dumps(rec, sort_keys=True, separators=(",", ":")) == a6_data.TYPED_09_JSON
    assert hashlib.sha256(a6_data.TYPED_09_JSON.encode()).hexdigest() == a6_data.TYPED_09_SHA256
    base = ROOT / "tests/fixtures/a6/mean_equiv_power"
    for name, rows in (("reference_tost.csv", a6_data.MEQ_TOST), ("reference_noninf.csv", a6_data.MEQ_NONINF),
                       ("reference_min_n.csv", a6_data.MEQ_MIN_N)):
        ref = {r["id"]: r for r in csv.DictReader((base / name).open(encoding="utf-8", newline=""))}
        assert all(ref[r["id"]] == r for r in rows) and rows, name


def test_acceptance_kit_texts_name_alpha6():
    """alpha.7 (WS-K, intended): the launchers now name alpha.7 (tests/test_a7_acceptance.py); the README still
    describes the a6-1 contract it extends, and the alpha.6 manual guide stays in place."""
    kit = ROOT / "packaging/acceptance_kit"
    for f in ("README.md", "Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert ("alpha.6" in t or "alpha.7" in t or "beta.1" in t or "beta.2" in t or "beta.3" in t) and "alpha.5-portable" not in t and "v1.4.0-alpha.5 contract" not in t, f
    assert "SX-ACC-1.4.0a6-1" in (kit / "README.md").read_text(encoding="utf-8")
    assert (ROOT / "docs/v1.4.0-alpha.6/manual_acceptance_v1.4.0-alpha.6.md").is_file()   # tools/make_acceptance_kit.py needs it


def _run_a6(tmp_path):
    import shutil

    from statexplore.acceptance import Ctx, cases_a6, contract

    name = "StatExplore_Test50S_Reproducibility.sxp"        # SX-ACC-1.6.0-1: the sanitized 50 (OWN-160-14)
    staged = tmp_path / "staged"
    staged.mkdir(parents=True)
    shutil.copy2(ROOT / "tests/fixtures/v160/OWN160_14_sanitized" / name, staged / name)
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={name: staged / name})
    ctx.case = "A6"
    cases_a6.case_a6(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["A6"])   # every declared check, once
    return {r["check_id"]: r["status"] for r in ctx.rows}


@pytest.mark.r
def test_acceptance_case_a6_passes_and_red_controls_fail(tmp_path, monkeypatch):
    """Case A6 passes on this tree; three red controls fail their own checks: a changed fixture pin, a binding verifier
    that again accepts a missing script fingerprint (the alpha.5 rule), a group table that reports the planned instead of
    the analysed n."""
    from statexplore.acceptance import contract
    from statexplore.analysis import effect_table as ET
    from statexplore.core import binding as B

    rows = _run_a6(tmp_path / "ok")
    assert rows == {k: "PASS" for k in contract.INVENTORY["A6"]}, {k: v for k, v in rows.items() if v != "PASS"}
    real_verify, real_groups = B.verify_result, ET.group_tables

    def old_rule(result, **kw):                    # alpha.5: an absent script fingerprint counted as agreement
        v = real_verify(result, **kw)
        if v.status == "unverifiable" and all("script fingerprint" in p for p in v.problems):
            return B.BindingVerdict("verified", [], v.checked)
        return v

    def planned_n(result):
        out = real_groups(result)
        for t in out:
            i = t.columns.index("n")
            for r in t.rows:
                r[i] = r[i] + 1
        return out
    monkeypatch.setattr(B, "verify_result", old_rule)
    monkeypatch.setattr(ET, "group_tables", planned_n)
    monkeypatch.setitem(contract.GENERATED_FIXTURES, "a6_expo.csv", "0" * 64)
    rows = _run_a6(tmp_path / "red")
    bad = {k for k, v in rows.items() if v != "PASS"}
    assert {"A6.fixtures", "A6.binding.missing_script", "A6.anova.groups"} <= bad, rows
    assert "A6.equiv.power" not in bad and "A6.split.roster" not in bad
