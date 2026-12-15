"""v1.6.0 KIT: case V16 of SX-ACC-1.6.0-1 runs FROM SOURCE in-process (the `--acceptance` seam: acceptance.Ctx and the case
function the frozen application runs; offscreen Qt here - the kit run of record is the frozen candidate on the real
display). Every declared check must be recorded exactly once and PASS on this tree; red controls show that a wrong
reference / a broken route fails its own check only.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytestmark = pytest.mark.r


def _ctx(tmp_path):
    from statexplore.acceptance import Ctx

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "V16"
    return ctx


def test_KIT160_V16_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import cases_v160 as K
    from statexplore.acceptance import contract

    ctx = _ctx(tmp_path)
    dict(K.CASES)["V16"](ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["V16"])        # every check, once
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {k: "PASS" for k in contract.INVENTORY["V16"]}, \
        [(r["check_id"], r["expected"], r["actual"]) for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["V16"], ctx.rows, ctx.measures, ["V16"], ["V16"]) == [] and ctx.measures == []


def test_KIT160_red_wrong_reference_fails_its_family_result_only(tmp_path, monkeypatch):
    """A reference value perturbed by 1e-6 (relative) in the embedded agreement reference: V16.agree.result fails, every
    other family's result check still passes (the evaluator compares against the pinned references, not the app)."""
    from statexplore.acceptance import cases_v160 as K

    real = K.ref_value
    monkeypatch.setattr(K, "ref_value", lambda spec: (real(spec) * (1 + 1e-6)) if spec.startswith("pf109_expected_numpy.csv#k2_nominal|kappa.none.kappa") else real(spec))
    monkeypatch.setattr(K, "_gui", lambda ctx: None)                     # GUI / lineage / power not needed for this control
    for name in ("_lineage", "_power", "_runtime"):
        monkeypatch.setattr(K, name, lambda *a, **k: None)
    ctx = _ctx(tmp_path)
    K.case_v16(ctx)
    st = {r["check_id"]: r["status"] for r in ctx.rows}
    assert st["V16.agree.result"] == "FAIL"
    assert all(st[f"V16.{f}.result"] == "PASS" for f in ("rel", "fa", "mixed", "long"))


@pytest.mark.parametrize("case", ["G16", "I16", "A16"])
def test_KIT160_round2_cases_pass_on_this_tree(tmp_path, case):
    """Workstreams G / I / V (round 2): every declared check recorded once and PASS."""
    from statexplore.acceptance import cases_v160 as K
    from statexplore.acceptance import contract

    ctx = _ctx(tmp_path)
    ctx.case = case
    dict(K.CASES)[case](ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY[case])
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {k: "PASS" for k in contract.INVENTORY[case]}, \
        [(r["check_id"], r["expected"], r["actual"]) for r in ctx.rows if r["status"] != "PASS"]


def test_KIT160_red_i16_old_reader_accepting_fails_reader_only(tmp_path, monkeypatch):
    """A reader that ignores the schema (accepts anything) put back: I16.reader fails (the v1.5.1 reader must refuse 1.1)."""
    from statexplore.acceptance import cases_v160 as K
    from statexplore.mi import records as MR

    real = MR.verify
    monkeypatch.setattr(MR, "verify", lambda rec: {**rec} if MR.READABLE == ("sx-mi-pooled-result/1.0",) else real(rec))
    ctx = _ctx(tmp_path); ctx.case = "I16"
    K.case_i16(ctx)
    st = {r["check_id"]: r["status"] for r in ctx.rows}
    assert st.pop("I16.reader") == "FAIL" and set(st.values()) == {"PASS"}, st
