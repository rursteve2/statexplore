"""Beta.3 workstream KIT: acceptance kit SX-ACC-1.4.0b3-1 = SX-ACC-1.4.0b2-1 unchanged + case B3 (the Beta.3 corrections
executed inside the application that runs the kit), and the 1.4.0 / beta.3 candidate identity.

These tests pin the contract identity (every b2-1 case, check id, measurement and pin unchanged: the digest of the b2-1
tables at 2d83bdc, and therefore of b1-1 / a7-1 / a6-1 / a5-1; B3 purely additive), the B3 inventory against the case
source, the generated fixtures and their designed properties, the embedded genuine beta.2 records, the fidelity of the
case's own oracles, the kit texts, and run the case: it must pass on this tree, and red controls (the beta.2 behaviour
of one corrected item put back by monkeypatching) must fail exactly that item's checks. The red evidence of the whole
case against the beta.2 tree itself is recorded by the workstream (docs/v1.4.0-beta.3/WS_KIT_NOTES.md).
"""
from __future__ import annotations

V15 = ("C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # SX-ACC-1.5.0-1 / SX-ACC-1.5.1-1 (X151) / SX-ACC-1.6.0-1 (V16) / SX-ACC-1.6.1-1 (X161) / SX-ACC-1.6.2-1 (X162) / SX-ACC-1.6.3-1 (X163) / SX-ACC-1.7.0-1 (S170) successor cases (v1.5.0 kit): not part of this contract

import hashlib
import inspect
import json
import re
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
B2_1_DIGEST = "cf00e484139d798fa332c95991e9b239c3232dc0cf5f06dd0a9b78a5c99e92c7"   # SX-ACC-1.4.0b2-1 tables at 2d83bdc
B1_1_DIGEST = "71e100365d8576a397a3f1da5d30555fb8a5be2f55dcf075d0a46956bace8889"   # SX-ACC-1.4.0b1-1 tables at 120cf45
# v1.4.0 final: SX-ACC-1.4.0-1 = this b3-1 contract unchanged + case F1 (tests/test_f140_kit.py pins the b3-1 digest);
# F1 is left out of every b3-1 assertion here (historical meaning kept)
NEXT = ("F1",) + V15


def _digest(contract, drop: tuple[str, ...]) -> str:
    """The digest of the contract tables without the cases in `drop` (the formula of test_b2_kit.py)."""
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(contract.inherited_case_fixtures()),
                                      contract.inherited_pins(), gen], sort_keys=True).encode()).hexdigest()


# ---- version and contract identity ----------------------------------------------------------------------------------------
def test_candidate_version_is_1_4_0_candidate_beta_3():
    """Versioned successor of test_b2_kit.py::test_candidate_version_is_1_4_0_candidate_beta_2: the build reports the
    version it would be promoted as (1.4.0) and records the candidate label beta.3."""
    import statexplore

    # v1.5.0: the successor stable build (1.5.0, no candidate label) keeps this identity wiring
    assert (statexplore.__version__, statexplore.__candidate__) in (
        ("1.4.0", "beta.3"), ("1.4.0", None), ("1.5.0", None), ("1.5.1", None), ("1.6.0", None), ("1.6.1", None), ("1.6.2", None), ("1.6.3", None), ("1.7.0", None), ("1.7.1", None), ("1.8.0", None), ("1.8.1", None), ("1.9.0", None))  # v1.4.0 final / v1.5.0 / v1.5.1 / v1.6.0 / v1.6.1 / v1.6.2 / v1.6.3 / v1.7.0: no label
    v = statexplore.__version__
    assert '"candidate": __candidate__' in (ROOT / "packaging/build.py").read_text(encoding="utf-8")
    assert f'version = "{v}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "packaging/statexplore.iss").read_text(encoding="utf-8")
    assert f"AppVersion={v}\n" in iss and f"OutputBaseFilename=StatExplore-{v}-Setup" in iss


def test_acceptance_kit_b3_identity_with_unchanged_b2_inventory():
    from statexplore.acceptance import contract

    assert contract.CONTRACT_VERSION in ("SX-ACC-1.4.0b3-1", "SX-ACC-1.4.0-1", "SX-ACC-1.5.0-1", "SX-ACC-1.5.1-1", "SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")   # b3-1, or its successor (+ F1)
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in NEXT) == 330 and len(contract.INVENTORY["B3"]) == 23
    assert sum(len(v) for k, v in contract.MEASUREMENTS.items() if k not in NEXT) == 12 and "B3" not in contract.MEASUREMENTS
    # every case, check id, measurement and pin of SX-ACC-1.4.0b2-1 unchanged (digest of the beta.2 tables) ...
    assert _digest(contract, ("B3",) + NEXT) == B2_1_DIGEST
    # ... and therefore of b1-1, a7-1, a6-1 and a5-1 (pinned by test_b2_kit / test_pb_acceptance / test_a7 / test_a6_ata)
    assert _digest(contract, ("B2", "B3") + NEXT) == B1_1_DIGEST
    assert _digest(contract, ("B1", "B2", "B3") + NEXT) == "ffe76d8b06d159bc49b568ba1ce3eb64e1cfaf963b853fa9090ba4edd78275ec"
    assert _digest(contract, ("A6", "A7", "B1", "B2", "B3") + NEXT) == \
        "941adfeb9958983b21d22838b7e15b429de0d00a2c18b6108d72c38095366d52"
    assert [c for c in contract.CASE_ORDER if c not in NEXT][-3:] == ["B1", "B2", "B3"]
    assert contract.CASE_FIXTURES["B3"] == []
    assert len(contract.PINNED_FIXTURES) == 10                         # the official fixture set is unchanged
    assert sum(k.startswith("b3_") for k in contract.GENERATED_FIXTURES) == 12      # the only new generated pins
    inherited = {k for c, v in contract.INVENTORY.items() if c not in ("B3",) + NEXT for k in v}
    assert not inherited & set(contract.INVENTORY["B3"])              # B3 ids are new
    assert all(k.startswith("B3.") for k in contract.INVENTORY["B3"])
    assert contract.verify(["B3"], [], [], ["B3"], ["B3"])            # an empty B3 run never satisfies the contract
    assert contract.resolve({"B3"}) == (["B3"], [], "targeted")


def test_acceptance_case_b3_inventory_and_generated_fixtures(tmp_path):
    from statexplore.acceptance import cases, cases_b3, contract

    inv = contract.INVENTORY["B3"]
    assert inv == cases_b3.CHECK_IDS and len(set(inv)) == 23
    assert contract.MEASUREMENTS.get("B3", []) == cases_b3.MEASURE_IDS == []
    src = inspect.getsource(cases_b3)
    literal = set(re.findall(r'check\(\s*"(B3\.[^"]+)"', src)) | set(re.findall(r'check, "(B3\.[^"]+)"', src))
    groups = {c for g in (cases_b3.C23, cases_b3.D03_FITS, cases_b3.D03_HIST, cases_b3.VAL, cases_b3.ISO01) for c, _ in g}
    assert literal == set(inv)                                  # every declared id is recorded by the case, nothing else
    assert groups == set(inv) - {"B3.fixtures"}                  # every guarded step declares exactly its own ids
    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    files = cases_b3.write_fixtures(tmp_path)
    assert {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in files.items()} == \
        {n: v for n, v in contract.GENERATED_FIXTURES.items() if n.startswith("b3_")}
    rows = {n: cases_b3._rows(p) for n, p in files.items()}

    def counts(name, rn=None, cn=None):
        rn = rn or sorted({r["r"] for r in rows[name] if r["r"]})
        cn = cn or sorted({r["c"] for r in rows[name] if r["c"]})
        return [[sum(1 for r in rows[name] if (r["r"], r["c"]) == (a, b)) for b in cn] for a in rn]
    assert counts("b3_c23_3x4.csv") == cases_b3.T3X4 and counts("b3_c23_2x2.csv") == cases_b3.T2X2
    assert counts("b3_c23_2x2_zero.csv") == cases_b3.T2X2_ZERO
    assert counts("b3_c23_3x4_named.csv", cases_b3.RN, cases_b3.CN) == cases_b3.T3X4      # same table, renamed
    m = rows["b3_c23_margin.csv"]
    assert counts("b3_c23_margin.csv", ["r1", "r2"]) == cases_b3.T_MARGIN
    assert [r for r in m if not r["r"] or not r["c"]] == [{"r": "r3", "c": ""}] * 2 + [{"r": "", "c": "c1"}]

    def sd(name, col):
        return float(np.std([float(r[col]) for r in rows[name]], ddof=1))
    ill = rows["b3_d03_ill.csv"]
    assert len(ill) == 300 and 4980 < np.mean([float(r["cost"]) for r in ill]) < 5020
    assert 85 < sd("b3_d03_ill.csv", "cost") < 115 and 0.0085 < sd("b3_d03_ill.csv", "rate") < 0.0115
    assert 0.7e8 < sd("b3_d03_r1e8.csv", "u") / sd("b3_d03_r1e8.csv", "w") < 1.3e8
    k4 = rows["b3_d03_k4.csv"]
    assert {r["y"] for r in k4} == set("abcd") and {r["g"] for r in k4} == set("uvw") and len(k4) == 400
    assert {r["y"] for r in rows["b3_val_mn.csv"]} == {"1", "2", "3"} and len(rows["b3_val_g.csv"]) == 200
    a, b = rows["b3_iso_a.csv"], rows["b3_iso_b.csv"]
    assert list(a[0]) == list(b[0]) == ["g", "x", "y", "resp", "k"] and len(a) == len(b) == 80
    assert 95 < np.mean([float(r["y"]) for r in b]) - np.mean([float(r["y"]) for r in a]) < 105


def test_acceptance_b3_embedded_records_are_the_genuine_beta2_fixtures(monkeypatch):
    from statexplore.acceptance import b3_data

    sxp = ROOT / "tests/fixtures/b3_d03/beta2_multinomial_ill_scaled.sxp"
    assert b3_data.load("D03_SXP") == sxp.read_bytes()
    assert b3_data.D03_SXP_SHA256 == "32987487fc74f6ba3fd6d04954f51a9842101242c2c3f26aab39da63ca028a35"
    recs = json.loads((ROOT / "tests/fixtures/a3/ree01adb/ee01adb_assoc_records.json").read_text(encoding="utf-8"))
    assert json.loads(b3_data.load("C23_B2_RECORD")) == recs["assoc_table_chisq_rxc"]
    monkeypatch.setattr(b3_data, "C23_B2_RECORD_SHA256", "0" * 64)           # a changed embedding is refused
    with pytest.raises(ValueError, match="changed"):
        b3_data.load("C23_B2_RECORD")


def test_acceptance_b3_oracles_agree_with_the_source_suite_references(tmp_path):
    """The case's own oracles (closed-form residuals; Newton-Raphson multinomial ML) equal the source suite's
    independent references (tests/test_b3_c23.py::adjusted, tests/b3_d03_ref.py) - the port is faithful."""
    from b3_d03_ref import codes, design, mle
    from test_b3_c23 import adjusted

    import pandas as pd

    from statexplore.acceptance import cases_b3

    for t in (cases_b3.T3X4, cases_b3.T2X2, cases_b3.T2X2_ZERO):
        np.testing.assert_allclose(np.array(cases_b3._adjusted(t)), adjusted(t), rtol=1e-14)
    files = cases_b3.write_fixtures(tmp_path)
    rows = cases_b3._rows(files["b3_d03_k4.csv"])
    X, names, assign = cases_b3._design(rows, [("x",), ("g",), ("x", "g")], {"g": ["u", "v", "w"]})
    df = pd.DataFrame(rows).astype({"x": float})
    X2, names2, assign2 = design(df, [("x",), ("g",), ("x", "g")], {"g": ["u", "v", "w"]})
    assert np.array_equal(X, X2) and assign == assign2
    assert names == [n.replace("gv", "g=v").replace("gw", "g=w") for n in names2]
    order = ["d", "a", "b", "c"]
    a = cases_b3._mle(X, np.array([order.index(r["y"]) for r in rows]), 4)
    b = mle(X2, codes(df["y"], order), 4)
    np.testing.assert_allclose(a["B"], b["B"], rtol=1e-9, atol=1e-12)
    np.testing.assert_allclose(a["se"], b["se"], rtol=1e-9)
    assert abs(a["deviance"] - b["deviance"]) < 1e-8 and a["decrement"] < 1e-12


def test_acceptance_kit_texts_name_b3():
    kit = ROOT / "packaging/acceptance_kit"
    for f in ("README.md", "Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert "beta.3" in t and "candidate beta.2" not in t and "1.4.0-beta.2-portable" not in t, f
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.4.0b3-1" in readme and "330 mandatory checks" in readme and "| B3 |" in readme
    assert "SX-ACC-1.4.0b2-1" in readme and "307 mandatory checks" in readme and "| B2 |" in readme
    assert "StatExplore-1.4.0-portable.zip" in readme and "manual_acceptance_v1.4.0.md" in readme
    assert "typed schema 0.10 round trip" not in readme                # A6 text no longer stale


def test_acceptance_b3_red_pin_fails_only_the_fixture_check(tmp_path, monkeypatch):
    from statexplore.acceptance import Ctx, cases_b3, contract

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B3"
    cases_b3.fixtures(ctx)
    monkeypatch.setitem(contract.GENERATED_FIXTURES, "b3_d03_ill.csv", "0" * 64)
    cases_b3.fixtures(ctx)
    assert [r["status"] for r in ctx.rows] == ["PASS", "FAIL"]


# ---- the case on this tree ------------------------------------------------------------------------------------------------
@pytest.mark.r
@pytest.mark.qt_no_exception_capture
def test_acceptance_case_b3_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import Ctx, cases_b3, contract

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B3"
    cases_b3.case_b3(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["B3"])        # every check, once
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {k: "PASS" for k in contract.INVENTORY["B3"]}, \
        [r for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["B3"], ctx.rows, ctx.measures, ["B3"], ["B3"]) == []


# ---- red controls: the beta.2 behaviour of ONE corrected item at a time ----------------------------------------------------
def _beta2_code_window(monkeypatch):
    """B3-ISO-01 as in beta.2: the code window never checks for a project switch."""
    from statexplore.gui.pages import eda

    monkeypatch.setattr(eda.CodeDialog, "_withdrawn", lambda self: False)


def _beta2_multinom_stop(monkeypatch):
    """B2-STAT-D03 as in beta.2 (the estimate): nnet's own stop, no Newton stage."""
    from statexplore.analysis import multinom_rule as MR

    old = "st <- sx_mn_polish(m, formula, data)"
    monkeypatch.setattr(MR, "MULTINOM_R_HELPERS", MR.MULTINOM_R_HELPERS.replace(old, old[:-1] + ", maxit = 0L)"))


RED = {   # item: (patch, step, checks that must fail)
    "B3-ISO-01": (_beta2_code_window, "iso", {"B3.iso01.switch_refused"}),
    "B2-STAT-D03": (_beta2_multinom_stop, "d03_ill", {"B3.d03.ill_scaled_mle"}),
}


@pytest.mark.r
@pytest.mark.qt_no_exception_capture
@pytest.mark.parametrize("item", sorted(RED))
def test_acceptance_case_b3_red_controls_fail_exactly_their_checks(tmp_path, monkeypatch, item):
    from statexplore.acceptance import Ctx, cases_b3
    from statexplore.acceptance.cases_a7 import _guarded
    from statexplore.analysis.session import RSession

    patch, step, must = RED[item]
    patch(monkeypatch)
    monkeypatch.setenv("SX_B2_STEP_TIMEOUT", "12")          # steps that never come (the predecessor) end sooner
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B3"
    files = cases_b3.write_fixtures(ctx.dir("data"))
    w = ctx.worker()
    try:
        ses = RSession(w, ctx.dir("session"))
        if step == "iso":
            cases_b3._with_window(ctx, "iso01", cases_b3.ISO01, lambda g, check: cases_b3._iso01(ctx, g, files, ses, check))
        else:
            _guarded(ctx, cases_b3.D03_FITS[:1], lambda check: cases_b3._mle_check(
                ctx, ses, files, check, "B3.d03.ill_scaled_mle", "b3_d03_ill.csv", ("cost", "rate"), "red control"))
    finally:
        w.stop()
    rows = {r["check_id"]: r["status"] for r in ctx.rows}
    assert {k for k, v in rows.items() if v != "PASS"} == must, rows
    assert len(rows) == len(ctx.rows)
