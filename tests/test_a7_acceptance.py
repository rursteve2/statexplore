"""Alpha.7 WS-K: acceptance kit SX-ACC-1.4.0a7-1 (case A7) and its red controls.

The kit's case A7 records one check (or more) per alpha.7 correction, positive and negative. These tests pin the contract
identity (every a6-1 case, check id, measurement and pin unchanged; A7 added), the generated fixtures and the verbatim
embedded reference data, and run the case: it must pass on this tree, and red controls (the alpha.6 behaviour put back
by monkeypatching) must fail exactly their own checks.
"""
from __future__ import annotations

V15 = ("C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # SX-ACC-1.5.0-1 / SX-ACC-1.5.1-1 (X151) / SX-ACC-1.6.0-1 (V16) / SX-ACC-1.6.1-1 (X161) / SX-ACC-1.6.2-1 (X162) / SX-ACC-1.6.3-1 (X163) / SX-ACC-1.7.0-1 (S170) successor cases (v1.5.0 kit): not part of this contract

import hashlib
import inspect
import json
import re
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


# ---- contract identity ---------------------------------------------------------------------------------------------------
def test_acceptance_kit_a7_identity_with_unchanged_a6_inventory():
    from statexplore.acceptance import contract

    # pre-beta (WS-KIT, intended): the kit is now SX-ACC-1.4.0b1-1 = this a7-1 contract unchanged + case B1
    # (tests/test_pb_acceptance.py, which also pins the a7-1 digest); B1 is left out here
    # beta.2 (WS-KIT, intended): SX-ACC-1.4.0b2-1 = b1-1 unchanged + case B2 (tests/test_b2_kit.py); B2 is left out too
    # beta.3 (WS-KIT, intended): SX-ACC-1.4.0b3-1 = b2-1 unchanged + case B3 (tests/test_b3_kit.py); B3 is left out too;
    # v1.4.0 final: SX-ACC-1.4.0-1 = b3-1 unchanged + case F1 (tests/test_f140_kit.py); F1 is left out as well
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.4.0a7-1", "SX-ACC-1.4.0b1-1", "SX-ACC-1.4.0b2-1", "SX-ACC-1.4.0b3-1", "SX-ACC-1.4.0-1", "SX-ACC-1.5.0-1", "SX-ACC-1.5.1-1", "SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in ("B1", "B2", "B3", "F1") + V15) == 255
    assert len(contract.INVENTORY["A7"]) == 23
    # every case, check id, measurement and pin of SX-ACC-1.4.0a5-1 unchanged (the digest pinned by test_a6_ata.py)
    a5 = lambda d: {k: v for k, v in d.items() if k not in ("A6", "A7", "B1", "B2", "B3", "F1") + V15}        # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(("a6_", "a7_", "b1_", "b2_", "b3_", "f1_", "g15_"))}
    digest = hashlib.sha256(json.dumps([a5(contract.INVENTORY), a5(contract.MEASUREMENTS),
                                        [c for c in contract.CASE_ORDER if c not in ("A6", "A7", "B1", "B2", "B3", "F1") + V15],
                                        a5(contract.inherited_case_fixtures()), contract.inherited_pins(), gen],
                                       sort_keys=True).encode()).hexdigest()
    assert digest == "941adfeb9958983b21d22838b7e15b429de0d00a2c18b6108d72c38095366d52"
    # ... and case A6 of SX-ACC-1.4.0a6-1 unchanged (ids, fixtures, pins)
    assert contract.INVENTORY["A6"] == [
        "A6.fixtures", "A6.binding.valid", "A6.binding.missing_script", "A6.binding.changed_script",
        "A6.binding.historical", "A6.typed.round_trip", "A6.typed.v09_reads", "A6.plot.exposure_tenfold",
        "A6.plot.nonpsd", "A6.drawn.extra_record", "A6.compare.different_data", "A6.grid.overflow_before_r",
        "A6.grid.edited_output", "A6.split.roster", "A6.anova.groups", "A6.design.invalid_numbers",
        "A6.design.prop_mde_domain", "A6.equiv.power", "A6.c56.supplement", "A6.mixed.centred_default",
        "A6.export.long_path", "A6.amd.exposure", "A6.flexplot.fitted_refused"]
    assert contract.inherited_case_fixtures()["A6"] == ["StatExplore_Test50_Reproducibility.sxp"] and contract.CASE_FIXTURES["A7"] == []
    assert {k: v for k, v in contract.GENERATED_FIXTURES.items() if k.startswith("a6_")} == {
        "a6_main.csv": "6e8c4bc3c7c5361a7d76c9370f6778219eb3dfc34c6ab919164e7ad01b9f111a",
        "a6_anova.csv": "bfc845934f67eb91bffe209a267ca5ecf23214886aa656cd04ae27d041372588",
        "a6_survey.csv": "24bff72bf2f3bbedfa5bb8daad28f47e8e85aa18843b1bc1dad62ea7d34eaadf",
        "a6_expo.csv": "8e80f487d32cc09e3e61dfc120811c25cf56e6076be1be710335b57cec21d7bb",
        "a6_calendar.csv": "fdc8e79a3deef53098e0412a7b80a462dd4ad0ec5ca53897516db58ed9172428"}
    assert [c for c in contract.CASE_ORDER if c not in ("B1", "B2", "B3", "F1") + V15][-2:] == ["A6", "A7"]
    assert "A7" not in contract.MEASUREMENTS


def test_acceptance_case_a7_inventory_fixtures_and_embedded_data(tmp_path):
    from statexplore.acceptance import a7_data, cases, cases_a7, contract

    inv = contract.INVENTORY["A7"]
    assert inv == cases_a7.CHECK_IDS and len(set(inv)) == 23
    src = inspect.getsource(cases_a7)
    literal = set(re.findall(r'check\(\s*"(A7\.[^"]+)"', src)) | {c for c, _ in cases_a7.STUDIO_CHECKS} \
        | set(re.findall(r'\("[a-z]+", "(A7\.amd\.[a-z_]+)"', src))           # the validation loop's ids
    assert literal == set(inv)                       # every declared id is recorded by the case, nothing else
    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    files = cases_a7.write_fixtures(tmp_path)
    assert {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in files.items()} == \
        {n: v for n, v in contract.GENERATED_FIXTURES.items() if n.startswith("a7_")}
    # the embedded reference data are verbatim copies of the repository sources
    zp = ROOT / "docs/v1.4.0-alpha.3/evidence/ata/ATA_Pilot_20261202_191209_bdf75a9c.zip"
    b = zipfile.ZipFile(zp).read("cases/ATA-108/raw/result.json")
    assert a7_data.ATA108_JSON.encode("ascii") == b
    assert hashlib.sha256(b).hexdigest() == a7_data.ATA108_SHA256
    import test_a7_teach

    assert [tuple(r) for r in a7_data.POWER_PINNED] == [tuple(r) for r in test_a7_teach.PINNED]


def test_acceptance_kit_texts_name_alpha7():
    """pre-beta (WS-KIT, intended): the launchers now name beta.1 (tests/test_pb_acceptance.py); the README still
    describes the a7-1 contract it extends (255 checks), and the alpha.7 manual guide stays in place. beta.2 (WS-KIT,
    intended): the launchers name the 1.4.0 / beta.2 candidate (tests/test_b2_kit.py)."""
    kit = ROOT / "packaging/acceptance_kit"
    for f in ("README.md", "Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert ("alpha.7" in t or "beta.1" in t or "beta.2" in t or "beta.3" in t) and "alpha.6-portable" not in t \
            and "v1.4.0-alpha.6 contract" not in t, f
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.4.0a7-1" in readme and "255 checks" in readme
    assert (ROOT / "docs/v1.4.0-alpha.7/manual_acceptance_v1.4.0-alpha.7.md").is_file()   # make_acceptance_kit.py needs it


# ---- the case on this tree, and red controls ------------------------------------------------------------------------------
def _run_a7(tmp_path):
    from statexplore.acceptance import Ctx, cases_a7, contract

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "A7"
    cases_a7.case_a7(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["A7"])   # every declared check, once
    return {r["check_id"]: r["status"] for r in ctx.rows}, ctx.rows


@pytest.mark.r
def test_acceptance_case_a7_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import contract

    rows, full = _run_a7(tmp_path)
    assert rows == {k: "PASS" for k in contract.INVENTORY["A7"]}, [r for r in full if r["status"] != "PASS"]


@pytest.mark.r
@pytest.mark.qt_no_exception_capture      # the alpha.6 slot raises inside Qt's event loop (that IS the red control)
def test_acceptance_case_a7_red_controls_fail_their_own_checks(tmp_path, monkeypatch):
    """The alpha.6 behaviour put back, one defect per correction, and a changed fixture pin:
    - EXT-A6-01: the Save button connected straight to save_plot again (clicked(bool) -> name False);
    - EXT-A3-03: the historical-band possibility checks removed (alpha.6 drew the band unverified);
    - EXT-A3-07: power() without its checked boundary (the alpha.6 kernel);
    - EXT-A4-21: the inherited split helper returning [] (alpha.6 ignored extra / missing / empty / illegal parts);
    - decision 2: Gamma exposure accepted again;
    - RM ANOVA: the cell block reporting observations as participants."""
    from statexplore.acceptance import contract
    from statexplore.analysis import effect_table as ET
    from statexplore.analysis import plots as std
    from statexplore.design import power as PW
    from statexplore.discovery import space as SP
    from statexplore.discovery import validate as V
    from statexplore.gui.pages import studio as ST

    real_init = ST.StudioPage.__init__

    def old_init(self, *a, **k):            # alpha.6 wiring: clicked(bool) delivered into save_plot(name)
        real_init(self, *a, **k)
        self.save_btn.clicked.disconnect()
        self.save_btn.clicked.connect(lambda checked=False: _old_save(self, checked))

    def _old_save(self, name):
        if name is not None:
            name = name.strip()             # AttributeError: 'bool' object has no attribute 'strip' (swallowed by Qt)
        return self.save_plot(name)
    monkeypatch.setattr(ST.StudioPage, "__init__", old_init)
    monkeypatch.setattr(std, "legacy_band_problems", lambda pd_, g: [])
    monkeypatch.setattr(PW, "power", lambda spec, n, effect=None: PW._power_at(spec, n, spec.effect if effect is None else effect))
    monkeypatch.setattr(V, "check_split", lambda *a, **k: [])
    real_validate = SP.validate_settings

    def gamma_ok(ds, s):
        if getattr(s, "family", "") == "gamma":
            return "gamma"
        return real_validate(ds, s)
    monkeypatch.setattr(SP, "validate_settings", gamma_ok)
    real_groups = ET.group_tables

    def obs_as_participants(result):
        out = real_groups(result)
        for t in out:
            if "n_participants" in t.columns:
                i, j = t.columns.index("n_participants"), t.columns.index("n_observations")
                for r in t.rows:
                    r[i] = r[j]
        return out
    monkeypatch.setattr(ET, "group_tables", obs_as_participants)
    monkeypatch.setitem(contract.GENERATED_FIXTURES, "a7_rm.csv", "0" * 64)
    rows, _ = _run_a7(tmp_path)
    bad = {k for k, v in rows.items() if v != "PASS"}
    assert {"A7.fixtures", "A7.studio.save_click", "A7.band.edited_bound_refused", "A7.power.invalid_inputs",
            "A7.partition.adverse", "A7.amd.exposure_refused", "A7.rm.cells"} <= bad, rows
    # controls that the red patches do not touch still pass (the failures are specific)
    assert {"A7.band.historical_withheld", "A7.amd.offset_once", "A7.pred.clm_probs", "A7.amd.ordinal_metrics",
            "A7.pred.spline_lm"}.isdisjoint(bad), rows


# ---- EXT-A6-01 found by the kit: Ctrl+Shift+S in the real main window ------------------------------------------------------
def test_ext_a6_01_ctrl_shift_s_on_the_studio_page_of_the_main_window_is_not_ambiguous(qtbot, monkeypatch, tmp_path):
    """Kit check A7.studio.save_shortcut found it: on Windows QKeySequence.SaveAs is Ctrl+Shift+S, so the main window's
    File > Save Project As and the Studio's 'Save plot' shortcut were both active and Qt fired NEITHER (ambiguous).
    WS-S's test used a standalone Studio page. Red on the merged alpha.7 tree before this change: ambiguous, no save."""
    import os

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeySequence, QShortcut
    from PySide6.QtWidgets import QFileDialog

    from statexplore.core import profile
    from statexplore.gui.main_window import SECTIONS, MainWindow
    from statexplore.gui.state import AppState

    monkeypatch.setenv(profile.PROFILE_ENV, str(tmp_path / "profile"))
    os.makedirs(tmp_path / "profile", exist_ok=True)
    save_as = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (save_as.append(1), ("", ""))[1]))
    w = MainWindow(AppState())
    qtbot.addWidget(w)
    w.resize(1536, 864)
    w.show()
    qtbot.waitExposed(w)
    w.sidebar.setCurrentRow(SECTIONS.index("Visualization Studio"))
    page = w.pages["Visualization Studio"]
    with qtbot.waitActive(w):
        w.activateWindow()
    hits, ambiguous = [], []
    sc = [s for s in page.findChildren(QShortcut) if s.key().toString() == "Ctrl+Shift+S"]
    assert len(sc) == 1
    sc[0].activated.connect(lambda: hits.append("shortcut"))
    sc[0].activatedAmbiguously.connect(lambda: ambiguous.append(1))
    page.gen_btn.setFocus(Qt.OtherFocusReason)
    qtbot.keyClick(page.gen_btn, Qt.Key_S, Qt.ControlModifier | Qt.ShiftModifier)
    assert hits == ["shortcut"] and not ambiguous and not save_as
    # on every other page Save Project As keeps its standard key; its menu entry stays available on the Studio page
    assert w._save_as_action.shortcut().isEmpty() and w._save_as_action.isEnabled()
    w.sidebar.setCurrentRow(0)
    assert w._save_as_action.shortcut() == QKeySequence(QKeySequence.SaveAs)
    w.state.dirty = False
    w.state.shutdown_r()


# ---- ATA adapter 0.7.0 / ATA-CONTRACT-1.7.0 (the adapter's own unittest suite: qa/ata_adapter/tests/test_x17.py) --------
def _ata():
    import sys

    ata = ROOT / "qa/ata_adapter"
    if str(ata) not in sys.path:
        sys.path.insert(0, str(ata))
    from controller import adapter, review, runtime, x16, x17

    return adapter, review, runtime, x16, x17


def test_ata_080_identity_preserves_070():
    """pre-beta (WS-KIT): adapter 0.8.0 / ATA-CONTRACT-1.8.0 = the 37 cases of 1.7.0 unchanged + ATA-214, ATA-215; the
    candidate runtime rule unchanged (beta.1 runtime = the alpha.7 inventory, pin 622b2490); 0.7.0 archives are legacy.
    Beta.2 (intended): the current adapter is 0.9.0 (same contract and cases; test_v090.py); 0.8.0 is legacy (1.4.0-beta.1)."""
    A, review, runtime, x16, x17 = _ata()
    from controller import x18

    assert (x18.VERSION, A.CANDIDATE_RULE["0.8.0"]) == ("ATA-CONTRACT-1.8.0", "1.4.0-beta.1")
    assert review.LEGACY["0.8.0"]["contract"] == x18.VERSION
    assert A.IDS == A.IDS_18 == A.IDS_17 + x18.IDS and len(A.IDS_17) == 37 and len(A.IDS) == 39
    assert A.GUI_2XX == A.GUI_2XX_18 == A.GUI_2XX_17 + ("ATA-215",) and "ATA-210" in A.GUI_2XX_17
    assert runtime.RULE_CANDIDATE == "CANDIDATE_INVENTORY_1.4.0-alpha.7"
    assert runtime.INVENTORY_PIN == "622b2490f1cda22cce9602183562986c0405d0686ba298c1468ebe3fc5cf7720"
    assert review.LEGACY["0.7.0"]["contract"] == x17.VERSION and A.CANDIDATE_RULE["0.7.0"] == "1.4.0-alpha.7"


def test_ata_070_identity_runtime_rule_and_legacy_060():
    A, review, runtime, x16, x17 = _ata()
    # pre-beta (WS-KIT, intended): the current adapter is 0.8.0 (test_ata_080_identity_preserves_070); every 1.7.0 part
    # is still asserted here
    assert x17.VERSION == "ATA-CONTRACT-1.7.0" and A.CANDIDATE_RULE["0.7.0"] == "1.4.0-alpha.7"
    assert A.IDS_17 == A.IDS_16 + x17.IDS and len(A.IDS_17) == 37 and "ATA-210" in A.GUI_2XX
    # no R package added in alpha.7: the alpha.7 inventory is the alpha.6 runtime (only its candidate differs)
    a7, a6 = runtime.inventory(runtime.RULE_CANDIDATE), runtime.inventory(runtime.RULE_CANDIDATE_A6)
    assert {k: v for k, v in a7.items() if k != "candidate"} == {k: v for k, v in a6.items() if k != "candidate"}
    assert review.LEGACY["0.6.0"]["contract"] == x16.VERSION and A.CANDIDATE_RULE["0.6.0"] == "1.4.0-alpha.6"


def test_ata_070_pure_suite():
    import unittest

    _ata()
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    import importlib.util

    spec = importlib.util.spec_from_file_location("ata_test_x17", ROOT / "qa/ata_adapter/tests/test_x17.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.setUpModule()
    for cls in (m.Pure17, m.Runtime17, m.Scorers17):
        suite.addTests(loader.loadTestsFromTestCase(cls))
    res = unittest.TextTestRunner(verbosity=0).run(suite)
    assert res.wasSuccessful() and res.testsRun == 17, (res.failures, res.errors)
