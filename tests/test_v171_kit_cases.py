"""v1.7.1 KIT: case X171 of SX-ACC-1.7.1-1 runs FROM SOURCE in-process (the `--acceptance` seam; offscreen Qt, no window). Every
declared check must be recorded exactly once and PASS on this tree. Red controls put the two v1.7.0 defects back and show that
exactly the checks that cover them fail. (Before the corrections were merged the first test was red on the v1.7.0 code itself:
docs/v1.7.1/WS_REC_NOTES.md.)"""
from __future__ import annotations

import os
import re

import pytest
from tests.v170_rlib import need_sem_r

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytestmark = pytest.mark.r

ABSENT = {"X171.coverage.item_absent_in_group", "X171.recovery.fit_after_refusal"}


def _run(tmp_path) -> tuple:
    from statexplore.acceptance import Ctx, contract
    from statexplore.acceptance import cases_v171 as K

    need_sem_r()
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X171"
    K.case_x171(ctx)
    assert sorted(r["check_id"] for r in ctx.rows) == sorted(contract.INVENTORY["X171"])      # every check, once
    return ctx, {r["check_id"]: r["status"] for r in ctx.rows}


def _failed(tmp_path) -> set:
    return {k for k, v in _run(tmp_path)[1].items() if v != "PASS"}


def test_KIT171_X171_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import contract

    ctx, st = _run(tmp_path)
    assert st == {k: "PASS" for k in contract.INVENTORY["X171"]}, \
        [(r["check_id"], r["expected"], r["actual"], r["evidence"][:300]) for r in ctx.rows if r["status"] != "PASS"]
    assert contract.verify(["X171"], ctx.rows, ctx.measures, ["X171"], ["X171"]) == [] and ctx.measures == []


def _drop_issues(monkeypatch, gone) -> None:
    from statexplore.analysis.sem import preflight as PF

    real = PF.run

    def run(b, ds):
        p = real(b, ds)
        p.issues[:] = [i for i in p.issues if not gone(i, p)]
        return p
    monkeypatch.setattr(PF, "run", run)


def _absent_item(i, p) -> bool:
    """the problem names a1 AND group B and is neither of the two that v1.7.0 already reported"""
    text = f"{i.detail} {i.facts}"
    return bool(re.search(r"\ba1\b", text) and re.search(r"\bB\b", text)) and \
        i.rid not in ("sem.data.zero_variance", "sem.data.not_positive_definite")


def test_KIT171_red_absent_item_not_reported(tmp_path, monkeypatch):
    """AUD170-001 put back: the problem of the absent item is dropped from the preflight."""
    _drop_issues(monkeypatch, _absent_item)
    assert _failed(tmp_path) == ABSENT


def test_KIT171_red_genuine_singularity_silenced(tmp_path, monkeypatch):
    """An over-correction of AUD170-002: every singularity problem dropped."""
    _drop_issues(monkeypatch, lambda i, p: i.rid == "sem.data.not_positive_definite")
    assert _failed(tmp_path) == {"X171.magnitude.genuine_singularity"}


def test_KIT171_red_units_called_singular(tmp_path, monkeypatch):
    """AUD170-002 put back: a tiny finite scale is called not positive definite."""
    from statexplore.analysis.sem import preflight as PF

    real = PF.run

    def run(b, ds):
        p = real(b, ds)
        if float(ds.raw["a1"].abs().max()) < 1e-100:
            p.issues.append(PF.Issue("sem.data.not_positive_definite", "warn", "smallest eigenvalue 0", {}))
        return p
    monkeypatch.setattr(PF, "run", run)
    assert _failed(tmp_path) == {"X171.magnitude.large_small"}
