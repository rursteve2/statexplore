"""Alpha.5 WS-E: acceptance case A5 (SX-ACC-1.4.0a5-1) - Milestone C + D workflows in the fail-closed acceptance kit.

Pure tests: the declared inventory, the generated fixtures (same bytes as the ATA adapter's ATA-CONTRACT-1.5.0 fixtures
and the digests pinned in the contract), the exact p.adjust helper and the documented identity rules. R tests (marked
`r`): the case passes on this tree, and red controls - a renderer that draws one value differently, a changed fixture
pin, a wrong screening adjustment - fail their own check ids.
"""
from __future__ import annotations

V15 = ("C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # SX-ACC-1.5.0-1 / SX-ACC-1.5.1-1 (X151) / SX-ACC-1.6.0-1 (V16) / SX-ACC-1.6.1-1 (X161) / SX-ACC-1.6.2-1 (X162) / SX-ACC-1.6.3-1 (X163) / SX-ACC-1.7.0-1 (S170) successor cases (v1.5.0 kit): not part of this contract

import inspect
import re
from pathlib import Path

import pytest

from statexplore.acceptance import Ctx, cases, cases_a5, contract

ROOT = Path(__file__).resolve().parents[1]


def test_inventory_and_contract_version():
    # pre-beta (WS-KIT, intended): beta.1 = a7-1 cases and ids unchanged + case B1 (tests/test_pb_acceptance.py)
    # beta.2 (WS-KIT, intended): beta.2 = b1-1 unchanged + case B2 (tests/test_b2_kit.py); B2 is left out here
    # beta.3 (WS-KIT, intended): beta.3 = b2-1 unchanged + case B3 (tests/test_b3_kit.py); B3 is left out too;
    # v1.4.0 final: SX-ACC-1.4.0-1 = b3-1 unchanged + case F1 (tests/test_f140_kit.py); F1 is left out as well
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.4.0b1-1", "SX-ACC-1.4.0b2-1", "SX-ACC-1.4.0b3-1", "SX-ACC-1.4.0-1", "SX-ACC-1.5.0-1", "SX-ACC-1.5.1-1", "SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")
    assert [c for c in contract.CASE_ORDER if c not in ("B2", "B3", "F1") + V15][-4:] == ["A5", "A6", "A7", "B1"]
    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    inv = contract.INVENTORY["A5"]
    assert len(inv) == len(set(inv)) == 24 and contract.CASE_FIXTURES["A5"] == []
    src = inspect.getsource(cases_a5)
    literal = set(re.findall(r'ctx\.(?:check|close|blocked)\(\s*"([^"{]+)"', src))
    dynamic = {f"A5.studio.drawn.{e}" for e in ("ggplot2", "base")}          # f-string ids
    assert literal | dynamic == set(inv), sorted(set(inv) ^ (literal | dynamic))
    # the earlier cases are unchanged (alpha.3 inventory = 185 checks)
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in ("A5", "A6", "A7", "B1", "B2", "B3", "F1") + V15) == 185


def test_generated_fixtures_are_pinned_and_equal_the_adapter_fixtures(tmp_path):
    import hashlib

    files = cases_a5.write_fixtures(tmp_path)
    assert {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in files.items()} == \
        {n: contract.GENERATED_FIXTURES[n] for n in cases_a5.GENERATORS}
    for n, p in files.items():
        assert p.read_bytes() == (ROOT / "qa/ata_adapter/reference/x15/fixtures" / n).read_bytes(), n


def test_identity_rules_equal_the_adapter_references():
    import csv

    with open(ROOT / "qa/ata_adapter/reference/x15/ATA_X15_expected.csv", newline="", encoding="utf-8") as f:
        ref = {r["key"]: r["expected"] for r in csv.DictReader(f)}
    ids, fam = cases_a5.declared_ids()
    assert all(ref[f"scr.hid.{k}"] == v for k, v in ids.items()) and all(ref[f"scr.fid.{m}"] == v for m, v in fam.items())


def test_exact_padjust_and_multiset_helpers():
    p = [0.01, 0.02, 0.03, 0.5]
    assert [float(x) for x in cases_a5.padj_exact(p, 4, "holm", list("abcd"))] == [0.04, 0.06, 0.06, 0.5]
    assert [float(x) for x in cases_a5.padj_exact(p, 4, "BH", list("abcd"))] == [0.04, 0.04, 0.04, 0.5]
    want = [(1.0, 2.0), (2.0, 3.0)]
    assert cases_a5.same_multiset([(2.0, 3.0), (1.0, 2.0)], want, 1e-9) == ""
    assert cases_a5.same_multiset([(1.0, 3.0), (2.0, 2.0)], want, 1e-9)          # swapped
    assert cases_a5.same_multiset(None, want, 1e-9) == "not drawn"


def _run_case(tmp_path):
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True)
    ctx.case = "A5"
    cases_a5.case_a5(ctx)
    return {r["check_id"]: r["status"] for r in ctx.rows}


@pytest.mark.r
def test_case_a5_passes_and_red_controls_fail(tmp_path, monkeypatch):
    rows = _run_case(tmp_path / "ok")
    assert rows == {k: "PASS" for k in contract.INVENTORY["A5"]}, {k: v for k, v in rows.items() if v != "PASS"}
    from statexplore.analysis import multiplicity as M
    from statexplore.viz import render as R

    real_render, real_adjust = R.render, M.adjust_log

    def tampered(*a, **k):                     # base R draws one mean 1e-6 higher than the payload says
        out = real_render(*a, **k)
        if out["engine"] == "base":
            for r in out["drawn"].get("recorded") or []:
                if r.get("layer") == "means" and r.get("part") == "main":
                    r["y"][0] += 1e-6
        return out

    def wrong_by(log_p, method="BH", **k):     # BY adjusted as BH (a silently wrong method)
        return real_adjust(log_p, "BH" if method == "BY" else method, **k)

    monkeypatch.setattr(R, "render", tampered)
    monkeypatch.setattr(M, "adjust_log", wrong_by)
    monkeypatch.setitem(contract.GENERATED_FIXTURES, "x15_lm.csv", "0" * 64)
    rows = _run_case(tmp_path / "red")
    bad = {k for k, v in rows.items() if v != "PASS"}
    assert {"A5.studio.drawn.base", "A5.fixtures", "A5.screen.adjusted", "A5.amd.by"} <= bad, rows
    assert "A5.studio.drawn.ggplot2" not in bad and "A5.assist.tree" not in bad
