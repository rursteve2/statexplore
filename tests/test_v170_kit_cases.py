"""v1.7.0 KIT: case S170 of SX-ACC-1.7.0-1 runs FROM SOURCE in-process (the `--acceptance` seam: acceptance.Ctx and the
case function the frozen application runs; offscreen Qt, no window). Every declared check must be recorded exactly once
and PASS on this tree. Red controls put a real defect class back (monkeypatched in the code under test) and show that
exactly the checks that cover it fail:
  * a latent interaction silently dropped (a reduced model fitted)       -> C08 only;
  * each indirect effect of the mediation builder defined as a sum of paths -> C06 (oracle) and C08 (reduced-form total);
  * FIML silently replaced by listwise deletion                           -> B03 only;
  * a stale result exported as current (the export guard disabled)       -> A03 only.
The whole case runs once per test (R / lavaan; about 1.5 minutes each), so every failing set is exact.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from tests.v170_rlib import have_sem_r, need_sem_r, sem_library  # noqa: E402,F401  (freeze fix: shared R guard)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
OLD_PROJECT = ROOT / "tests/fixtures/v160/OWN160_14_sanitized/StatExplore_Test52S_Persistence.sxp"
pytestmark = pytest.mark.r


def _need_r():
    from statexplore.rbridge.locate import find_rscript

    need_sem_r()                                   # freeze fix: the app's own R libraries (tests/v170_rlib.py)


def _ctx(tmp_path):
    from statexplore.acceptance import Ctx

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True,
              staged={"StatExplore_Test52S_Persistence.sxp": OLD_PROJECT})
    ctx.case = "S170"
    return ctx


def _run(tmp_path):
    """Run the whole case S170; (ctx, {check id: status})."""
    from statexplore.acceptance import cases_v170 as K
    from statexplore.acceptance import contract

    _need_r()
    ctx = _ctx(tmp_path)
    K.case_s170(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["S170"])     # every check, once
    return ctx, {r["check_id"]: r["status"] for r in ctx.rows}


def test_KIT170_S170_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import contract

    ctx, st = _run(tmp_path)
    assert st == {k: "PASS" for k in contract.INVENTORY["S170"]}, \
        [(r["check_id"], r["expected"], r["actual"], r["evidence"][:300]) for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["S170"], ctx.rows, ctx.measures, ["S170"], ["S170"]) == [] and ctx.measures == []


def _failed(tmp_path) -> set:
    _ctx_, st = _run(tmp_path)
    return {k for k, v in st.items() if v != "PASS"}


def test_KIT170_red_latent_interaction_silently_reduced(tmp_path, monkeypatch):
    """C08 defect class put back: a latent interaction term is silently dropped and the reduced model accepted
    (syntax, builder and imported models alike)."""
    import re

    from statexplore.analysis import sem
    from statexplore.analysis.sem import model as M
    from statexplore.analysis.sem import paths as P
    from statexplore.analysis.sem import syntax

    real = syntax.parse

    def reduced(text, *a, **k):
        return real(re.sub(r"\s*\+\s*\w+\s*(?::|XWITH)\s*\w+", "", text), *a, **k)
    monkeypatch.setattr(syntax, "parse", reduced)
    monkeypatch.setattr(sem, "parse", reduced)
    monkeypatch.setattr(M, "STRUCTURE_CHECKS", [c for c in M.STRUCTURE_CHECKS if c is not P._check_interaction_names])
    assert _failed(tmp_path) == {"S170.C08.latent_interaction_refused"}


def test_KIT170_red_indirect_effect_as_sum(tmp_path, monkeypatch):
    """Wrong indirect effect: the mediation builder defines each indirect effect as the SUM of its path coefficients
    instead of their product. C06 fails on the independent references; C08 fails because the fitted mediation model
    no longer passes the app's own reduced-form total check (total != the regression-implied total)."""
    from statexplore.analysis.sem import mediation as MED
    from statexplore.analysis.sem.model import Defined

    def wrong(name, expr):
        return Defined(name, expr.replace("*", " + ") if name.startswith("ind_") and name != "ind_total" else expr)
    monkeypatch.setattr(MED, "Defined", wrong)
    assert _failed(tmp_path) == {"S170.C06.latent_mediation", "S170.C08.latent_interaction_refused"}


def test_KIT170_red_fiml_silently_listwise(tmp_path, monkeypatch):
    """FIML requested but lavaan is asked for listwise deletion (ML and MLR)."""
    from statexplore.analysis.sem import estimators as ES

    for name in ("ML", "MLR"):
        monkeypatch.setitem(ES.ESTIMATORS[name].missing, "fiml", "listwise")
    assert _failed(tmp_path) == {"S170.B03.fiml_listwise_samples"}


def test_KIT170_red_stale_result_exported_as_current(tmp_path, monkeypatch):
    """The publication export no longer asks whether the result is the current fit."""
    from statexplore.analysis.sem import report as RP

    monkeypatch.setattr(RP, "require_current", lambda project, result: None)
    assert _failed(tmp_path) == {"S170.A03.roundtrip_stale_export"}


def test_KIT170_case_ids_are_the_contract_ids():
    from statexplore.acceptance import cases_v170, contract

    assert cases_v170.CHECK_IDS["S170"] == contract.INVENTORY["S170"]
    rows = {k.split(".")[1] for k in contract.INVENTORY["S170"]}
    assert rows == {"inputs", "A01", "A02", "A03", "B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "C05", "C06",
                    "C07", "C08", "D01", "D02", "D03", "D04", "E01", "E02", "E03"}
