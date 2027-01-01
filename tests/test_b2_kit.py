"""Beta.2 workstream KIT: acceptance kit SX-ACC-1.4.0b2-1 = SX-ACC-1.4.0b1-1 unchanged + case B2 (the Beta.2 corrections
replayed inside the application that runs the kit), and the 1.4.0 / beta.2 candidate identity.

These tests pin the contract identity (every b1-1 case, check id, measurement and pin unchanged: the digest of the b1-1
tables, and therefore of a7-1 / a6-1 / a5-1; B2 purely additive), the B2 inventory against the case source, the generated
fixtures and their designed properties, the kit texts, and run the case: it must pass on this tree, and red controls (the
beta.1 behaviour of one corrected item put back by monkeypatching) must fail exactly that item's checks. The red evidence
of the whole case against the beta.1 tree itself is recorded by the workstream (docs/v1.4.0-beta.2/WS_KIT_NOTES.md).
"""
from __future__ import annotations

V15 = ("C15", "P15", "R15", "T15", "M15", "G15", "N1", "X151", "V16", "G16", "I16", "A16", "W16", "X161", "X162", "X163", "S170", "X171", "X180", "P180", "X181", "X190")   # SX-ACC-1.5.0-1 / SX-ACC-1.5.1-1 (X151) / SX-ACC-1.6.0-1 (V16) / SX-ACC-1.6.1-1 (X161) / SX-ACC-1.6.2-1 (X162) / SX-ACC-1.6.3-1 (X163) / SX-ACC-1.7.0-1 (S170) successor cases (v1.5.0 kit): not part of this contract

import hashlib
import inspect
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
B1_1_DIGEST = "71e100365d8576a397a3f1da5d30555fb8a5be2f55dcf075d0a46956bace8889"   # SX-ACC-1.4.0b1-1 tables at 120cf45


def _digest(contract, drop: tuple[str, ...]) -> str:
    """The digest of the contract tables without the cases in `drop` (the formula of test_pb_acceptance.py)."""
    f = lambda d: {k: v for k, v in d.items() if k not in drop}                       # noqa: E731
    gen = {k: v for k, v in contract.GENERATED_FIXTURES.items() if not k.startswith(tuple(c.lower() + "_" for c in drop))}
    return hashlib.sha256(json.dumps([f(contract.INVENTORY), f(contract.MEASUREMENTS),
                                      [c for c in contract.CASE_ORDER if c not in drop], f(contract.inherited_case_fixtures()),
                                      contract.inherited_pins(), gen], sort_keys=True).encode()).hexdigest()


# ---- version and contract identity ----------------------------------------------------------------------------------------
def test_candidate_version_is_1_4_0_candidate_beta_2():
    """Versioned successor of test_pb_acceptance.py::test_candidate_version_is_beta_1: the build reports the version it
    would be promoted as (1.4.0) and records the candidate label beta.2 (owner decision, Beta.2 directive section 11).
    beta.3 (WS-KIT, intended): the label is now beta.3, pinned by the versioned successor
    tests/test_b3_kit.py::test_candidate_version_is_1_4_0_candidate_beta_3; the version and the build wiring stay."""
    import statexplore

    # v1.5.0: the successor stable build (1.5.0, no candidate label) keeps this identity wiring
    assert (statexplore.__version__, statexplore.__candidate__) in (
        ("1.4.0", "beta.2"), ("1.4.0", "beta.3"), ("1.4.0", None), ("1.5.0", None), ("1.5.1", None), ("1.6.0", None), ("1.6.1", None), ("1.6.2", None), ("1.6.3", None), ("1.7.0", None), ("1.7.1", None), ("1.8.0", None), ("1.8.1", None), ("1.9.0", None))
    v = statexplore.__version__
    build = (ROOT / "packaging/build.py").read_text(encoding="utf-8")
    assert '"candidate": __candidate__' in build
    assert f'version = "{v}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "packaging/statexplore.iss").read_text(encoding="utf-8")
    assert f"AppVersion={v}\n" in iss and f"OutputBaseFilename=StatExplore-{v}-Setup" in iss


def test_acceptance_kit_b2_identity_with_unchanged_b1_inventory():
    from statexplore.acceptance import contract

    # beta.3 (WS-KIT, intended): SX-ACC-1.4.0b3-1 = this b2-1 contract unchanged + case B3 (tests/test_b3_kit.py pins
    # the b2-1 digest); B3 is left out here; v1.4.0 final: F1 (SX-ACC-1.4.0-1, tests/test_f140_kit.py) too
    assert contract.CONTRACT_VERSION in ("SX-ACC-1.4.0b2-1", "SX-ACC-1.4.0b3-1", "SX-ACC-1.4.0-1", "SX-ACC-1.5.0-1", "SX-ACC-1.5.1-1", "SX-ACC-1.6.0-1", "SX-ACC-1.6.1-1", "SX-ACC-1.6.2-1", "SX-ACC-1.6.3-1", "SX-ACC-1.7.0-1", "SX-ACC-1.7.1-1", "SX-ACC-1.8.0-1", "SX-ACC-1.8.1-1", "SX-ACC-1.9.0-1")
    assert sum(len(v) for k, v in contract.INVENTORY.items() if k not in ("B3", "F1") + V15) == 307 and len(contract.INVENTORY["B2"]) == 31
    assert sum(len(v) for k, v in contract.MEASUREMENTS.items() if k not in ("B3", "F1") + V15) == 12 and "B2" not in contract.MEASUREMENTS
    # every case, check id, measurement and pin of SX-ACC-1.4.0b1-1 unchanged (digest of the beta.1 tables) ...
    assert _digest(contract, ("B2", "B3", "F1") + V15) == B1_1_DIGEST
    # ... and therefore of a7-1, a6-1 and a5-1 (the digests pinned by test_pb_acceptance / test_a7_acceptance / test_a6_ata)
    assert _digest(contract, ("B1", "B2", "B3", "F1") + V15) == "ffe76d8b06d159bc49b568ba1ce3eb64e1cfaf963b853fa9090ba4edd78275ec"
    assert _digest(contract, ("A7", "B1", "B2", "B3", "F1") + V15) == \
        "4068c8739a1b4e6147b64b2fd11f27fec534544ef8171ab233db64b00a7bfbb6"
    assert _digest(contract, ("A6", "A7", "B1", "B2", "B3", "F1") + V15) == \
        "941adfeb9958983b21d22838b7e15b429de0d00a2c18b6108d72c38095366d52"
    assert [c for c in contract.CASE_ORDER if c not in ("B3", "F1") + V15][-2:] == ["B1", "B2"] and contract.CASE_FIXTURES["B2"] == []
    assert len(contract.PINNED_FIXTURES) == 10                         # the official fixture set is unchanged
    assert sum(k.startswith("b2_") for k in contract.GENERATED_FIXTURES) == 10      # the only new generated pins
    # B2 ids are new: no inherited id reused
    inherited = {k for c, v in contract.INVENTORY.items() if c not in ("B2", "B3", "F1") + V15 for k in v}
    assert not inherited & set(contract.INVENTORY["B2"])
    assert contract.verify(["B2"], [], [], ["B2"], ["B2"])            # an empty B2 run never satisfies the contract


def test_acceptance_case_b2_inventory_and_generated_fixtures(tmp_path):
    from statexplore.acceptance import cases, cases_b2, contract

    inv = contract.INVENTORY["B2"]
    assert inv == cases_b2.CHECK_IDS and len(set(inv)) == 31
    assert contract.MEASUREMENTS.get("B2", []) == cases_b2.MEASURE_IDS == []
    src = inspect.getsource(cases_b2)
    literal = set(re.findall(r'check\(\s*"(B2\.[^"]+)"', src))
    groups = {c for g in (cases_b2.AUD01, cases_b2.AUD02, cases_b2.AUD03, cases_b2.AUD04, cases_b2.AUD06,
                          cases_b2.SYS_CONSOLE, cases_b2.SYS_CANDIDATE, cases_b2.AUD05, cases_b2.STAT, cases_b2.HIST)
              for c, _ in g}
    assert literal == set(inv)                                  # every declared id is recorded by the case, nothing else
    assert groups == set(inv) - {"B2.fixtures"}                  # every guarded step declares exactly its own ids
    assert [c for c, _ in cases.CASES] == contract.CASE_ORDER
    files = cases_b2.write_fixtures(tmp_path)
    assert {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in files.items()} == \
        {n: v for n, v in contract.GENERATED_FIXTURES.items() if n.startswith("b2_")}
    rows = {n: cases_b2._rows(p) for n, p in files.items()}
    # A / B: same schema, other values (B's outcome about 100 higher); C = B with the binary outcome renamed only
    assert all(list(rows[n][0]) == ["g", "x", "y", "resp", "k"] and len(rows[n]) == 80
               for n in ("b2_iso_a.csv", "b2_iso_b.csv", "b2_iso_c.csv"))
    assert 95 < cases_b2._mean(files["b2_iso_b.csv"], "y") - cases_b2._mean(files["b2_iso_a.csv"], "y") < 105
    assert {r["resp"] for r in rows["b2_iso_a.csv"]} == {r["resp"] for r in rows["b2_iso_b.csv"]} == {"No", "Yes"}
    assert [{**r, "resp": {"Yes": "hi", "No": "lo"}[r["resp"]]} for r in rows["b2_iso_b.csv"]] == rows["b2_iso_c.csv"]
    # the Large search space is real: 32 candidates, at most 6 per model (the default) -> above 1,000,000
    from math import comb

    assert len(rows["b2_wide_a.csv"][0]) == 33 and sum(comb(32, k) for k in range(1, 7)) >= 1_000_000
    assert sorted(i for i, r in enumerate(rows["b2_med.csv"]) if r["xb"] == "1") == list(cases_b2.MED_ONES)
    assert {r["y"] for r in rows["b2_val.csv"]} == {"1", "2", "3"} and {r["yb"] for r in rows["b2_val.csv"]} == {"0", "1"}
    sv = rows["b2_survey.csv"]
    assert len(sv) == 96 and len({r["psu"] for r in sv}) == 12 and {r["N20"] for r in sv} == {"20"}


def test_acceptance_b2_exact_fisher_enumeration_is_independent_of_the_app():
    from scipy.stats import fisher_exact

    from statexplore.acceptance import cases_b2

    assert abs(cases_b2._fisher_exact_p(cases_b2.FISHER2) - fisher_exact(cases_b2.FISHER2).pvalue) < 1e-12
    assert abs(cases_b2._fisher_exact_p([[3, 1], [1, 3]]) - fisher_exact([[3, 1], [1, 3]]).pvalue) < 1e-12
    assert 0 < cases_b2._fisher_exact_p(cases_b2.FISHER3) < 1


def test_acceptance_kit_texts_name_b2():
    kit = ROOT / "packaging/acceptance_kit"
    for f in ("README.md", "Run_Acceptance.cmd", "Run_Acceptance.ps1"):
        t = (kit / f).read_text(encoding="utf-8")
        assert ("beta.2" in t or "beta.3" in t) and "1.4.0-beta.1-portable" not in t, f
    readme = (kit / "README.md").read_text(encoding="utf-8")
    assert "SX-ACC-1.4.0b2-1" in readme and "307 mandatory checks" in readme and "| B2 |" in readme
    assert "SX-ACC-1.4.0b1-1" in readme and "276 mandatory checks" in readme and "| B1 |" in readme
    assert "StatExplore-1.4.0-portable.zip" in readme and "manual_acceptance_v1.4.0.md" in readme
    assert 'glob(f"*/manual_acceptance_v{__version__}.md")' in (ROOT / "tools/make_acceptance_kit.py").read_text(
        encoding="utf-8")


def test_acceptance_b2_red_pin_fails_only_the_fixture_check(tmp_path, monkeypatch):
    from statexplore.acceptance import Ctx, cases_b2, contract

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B2"
    cases_b2.fixtures(ctx)
    monkeypatch.setitem(contract.GENERATED_FIXTURES, "b2_survey.csv", "0" * 64)
    cases_b2.fixtures(ctx)
    assert [r["status"] for r in ctx.rows] == ["PASS", "FAIL"]


# ---- the case on this tree ------------------------------------------------------------------------------------------------
@pytest.mark.r
@pytest.mark.qt_no_exception_capture
def test_acceptance_case_b2_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import Ctx, cases_b2, contract

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B2"
    cases_b2.case_b2(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["B2"])        # every check, once
    assert {r["check_id"]: r["status"] for r in ctx.rows} == {k: "PASS" for k in contract.INVENTORY["B2"]}, \
        [r for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["B2"], ctx.rows, ctx.measures, ["B2"], ["B2"]) == []


# ---- red controls: the beta.1 behaviour of ONE corrected item at a time ----------------------------------------------------
def _beta1_clean_stale_temps(monkeypatch):
    """B2-HIST-D01 as in beta.1: the first entry that cannot be removed ends the loop."""
    import time

    from statexplore.core import persistence

    def clean(folder, hours=24.0):
        try:
            for t in Path(folder).glob("tmp*.sxp.tmp"):
                if time.time() - t.stat().st_mtime > hours * 3600:
                    t.unlink(missing_ok=True)
        except OSError:
            pass
    monkeypatch.setattr(persistence, "clean_stale_temps", clean)


def _beta1_fpc_check(monkeypatch):
    """B2-STAT-D04 (refusal part) as in beta.1: no FPC consistency check before R."""
    from statexplore.analysis import survey as S

    monkeypatch.setattr(S, "_check_fpc", lambda ds, d: None)


RED = {   # item: (patch, step, checks that must fail)
    "B2-HIST-D01": (_beta1_clean_stale_temps, "hist", {"B2.hist.d01_stale_cleanup"}),
    "B2-STAT-D04 refusal": (_beta1_fpc_check, "d04", {"B2.stat.d04_fpc_refused"}),
}


@pytest.mark.r
@pytest.mark.parametrize("item", sorted(RED))
def test_acceptance_case_b2_red_controls_fail_exactly_their_checks(tmp_path, monkeypatch, item):
    from statexplore.acceptance import Ctx, cases_b2
    from statexplore.analysis.session import RSession

    patch, step, must = RED[item]
    patch(monkeypatch)
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "B2"
    files = cases_b2.write_fixtures(ctx.dir("data"))
    w = ctx.worker()
    try:
        ses = RSession(w, ctx.dir("session"))
        if step == "hist":
            cases_b2._hist(ctx, files)
        else:
            cases_b2._guarded(ctx, cases_b2.STAT[2:], lambda check: cases_b2._d04(ctx, ses, files, check))
    finally:
        w.stop()
    rows = {r["check_id"]: r["status"] for r in ctx.rows}
    assert {k for k, v in rows.items() if v != "PASS"} == must, rows
    assert len(rows) == len(ctx.rows)
