"""Alpha.4 Milestone C-02: AMD predictor order controls.

The exhaustive candidate set is invariant to the predictor order (only the order of evaluation changes); a budgeted
prefix is deterministic for a given order; the order is recorded with the search, so a changed order never continues a
search (fail closed) and is a new search instead; the GUI order (buttons, keyboard, drag) is the order in SearchSettings.
Oracles: canonical candidate keys and plain itertools enumeration written here, no R."""
from __future__ import annotations

import json
import os
from itertools import combinations
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from statexplore.core.importers import import_file  # noqa: E402
from statexplore.discovery import engine  # noqa: E402
from statexplore.discovery.space import (  # noqa: E402
    SearchSettings, candidate_key, count_candidates, enumerate_candidates,
)

FX = Path(__file__).parent / "fixtures" / "v134" / "StatExplore_Test51C_ThreeWayInteraction.csv"
PREDS = ["Sleep", "Anxiety", "Attendance", "Gender"]


def _s(order, strategy="combinations", **kw):
    base = dict(outcome="TestScore", candidates=list(order), strategy=strategy, max_predictors=3, max_order=2,
                family="gaussian", include_main=True, mode="C")
    base.update(kw)
    return SearchSettings(**base)


def _keys(s, start=0):
    return [candidate_key(c) for c in enumerate_candidates(s, start)]


@pytest.mark.parametrize("strategy", ["combinations", "main", "factorial", "focal"])
def test_candidate_set_invariant_to_order_but_evaluation_order_differs(strategy):
    a, b = _s(PREDS, strategy), _s(list(reversed(PREDS)), strategy)
    ka, kb = _keys(a), _keys(b)
    assert count_candidates(a) == count_candidates(b) == len(ka) == len(kb)
    assert len(set(ka)) == len(ka)                      # canonical keys: no duplicate model
    assert set(ka) == set(kb)                           # exhaustive set: identical
    assert ka != kb                                     # only the order of evaluation changes


def test_main_effects_order_follows_the_user_order():
    """Independent oracle: the main-effects block is itertools.combinations over the user's order, by size."""
    for order in (PREDS, ["Gender", "Sleep", "Attendance", "Anxiety"]):
        s = _s(order, "main", max_predictors=2)
        got = [tuple(c.covariates) for c in enumerate_candidates(s)]
        want = [sub for k in (1, 2) for sub in combinations(order, k)]
        assert got == want
    first = [c.covariates for c in enumerate_candidates(_s(["Gender", "Sleep"], "main", max_predictors=1))]
    assert first == [("Gender",), ("Sleep",)]


@pytest.mark.parametrize("order", [PREDS, ["Attendance", "Gender", "Anxiety", "Sleep"]])
def test_budgeted_prefix_is_deterministic(order):
    s = _s(order)
    full = _keys(s)
    for budget in (1, 5, 17, len(full) - 1):
        assert _keys(s)[:budget] == full[:budget]                       # same prefix on every enumeration
        assert _keys(s, budget) == full[budget:]                        # continuation = exactly the remainder
        assert set(full[:budget]) | set(_keys(s, budget)) == set(full)  # prefix + continuation = whole space


# ---- resume: the order is part of the search -------------------------------------------------------------------------
@pytest.fixture(scope="module")
def ds():
    return import_file(FX)


def _partial(ds, order, strategy="main", n_done=2):
    s = _s(order, strategy, max_predictors=2)
    run = engine.create_run(ds, s)
    run.status, run.n_done = "partial", n_done
    run.engine = {"r_version": "4.6.2", "packages": {k: "1" for k in engine.ENGINE_PACKAGES},
                  "fit_rules": engine.FIT_RULES}
    run.rows = [{"idx": c.index, "key": candidate_key(c), "status": "ok"} for c in enumerate_candidates(s)
                if c.index < n_done]
    return run


def test_order_recorded_and_round_tripped(ds):
    run = _partial(ds, PREDS)
    assert run.candidate_order == PREDS
    assert run.compatibility(ds, deep=True) == "" and run.resume_reason(ds) == "" and run.resumable
    back = engine.DiscoveryRun.from_meta(json.loads(json.dumps(run.meta_dict(), default=str)), run.rows)
    assert back.candidate_order == PREDS and back.settings.candidates == PREDS
    assert back.compatibility(ds, deep=True) == ""


def test_changed_order_refuses_resume_even_when_retained_keys_still_match(ds):
    """Swapping two later predictors leaves the retained prefix (#0 Sleep, #1 Anxiety) unchanged, so the key check alone
    would accept the continuation; the recorded order refuses it (fail closed)."""
    run = _partial(ds, PREDS, n_done=2)
    run.settings.candidates = ["Sleep", "Anxiety", "Gender", "Attendance"]
    assert run.order_problem()
    for why in (run.compatibility(ds, deep=True), run.resume_reason(ds)):
        assert "candidate order differs" in why
    assert not run.resumable
    before = json.dumps(run.meta_dict(), sort_keys=True, default=str)
    with pytest.raises(engine.ResumeRefused, match="candidate order differs"):
        engine.execute(run, ds)                                      # refused before any worker starts
    assert json.dumps(run.meta_dict(), sort_keys=True, default=str) == before     # history not rewritten


def test_new_order_is_a_new_search_and_legacy_runs_keep_resuming(ds):
    old = _partial(ds, PREDS)
    new = engine.create_run(ds, _s(list(reversed(PREDS)), "main", max_predictors=2))
    assert new.id != old.id and new.candidate_order == list(reversed(PREDS)) and new.total == old.total
    assert old.candidate_order == PREDS and old.resume_reason(ds) == ""          # the old search is unchanged
    legacy = _partial(ds, PREDS)
    legacy.candidate_order = []                       # searches saved before C-02: the saved settings carry the order
    assert legacy.order_problem() == "" and legacy.compatibility(ds, deep=True) == ""
    meta = legacy.meta_dict()
    del meta["candidate_order"]
    assert engine.DiscoveryRun.from_meta(json.loads(json.dumps(meta, default=str)), legacy.rows).candidate_order == []


def test_restart_keeps_the_parent_order(ds):
    run = _partial(ds, ["Gender", "Sleep", "Anxiety"])
    child = engine.restart_from(run, ds)
    assert child.candidate_order == ["Gender", "Sleep", "Anxiety"] and child.parent_id == run.id


# ---- GUI -------------------------------------------------------------------------------------------------------------
@pytest.fixture
def window(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    w = MainWindow(AppState())
    yield w
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def test_gui_order_controls_feed_search_settings(window, qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractItemView

    from statexplore.core.project import Project

    window.state.set_project(Project(import_file(FX)))
    pg = window.pages["Automated Model Discovery"]
    pg.outcome.setCurrentIndex(pg.outcome.findData("TestScore"))
    pg.family.setCurrentIndex(pg.family.findData("gaussian"))
    sel = pg.cand_sel
    assert sel.list.dragDropMode() == QAbstractItemView.InternalMove          # drag / drop reordering
    assert sel.buttons["up"].accessibleName() and sel.buttons["down"].accessibleName()
    sel.set_selected(["Sleep", "Anxiety", "Attendance"])
    sel._regroup()
    assert pg._settings().candidates == ["Sleep", "Anxiety", "Attendance"]

    def pick(name):
        sel.list.setCurrentItem(next(it for it in sel.items() if it.data(Qt.UserRole) == name))

    pick("Attendance")
    sel.buttons["up"].click()
    assert pg._settings().candidates == ["Sleep", "Attendance", "Anxiety"]
    pick("Sleep")
    sel.buttons["down"].click()
    assert pg._settings().candidates == ["Attendance", "Sleep", "Anxiety"]
    from PySide6.QtGui import QKeySequence, QShortcut

    pick("Anxiety")
    sc = {x.key().toString(): x for x in sel.list.findChildren(QShortcut)}           # keyboard: Ctrl+Up on the list
    assert {"Ctrl+Up", "Ctrl+Down"} <= set(sc) and sc["Ctrl+Up"].context() == Qt.WidgetShortcut
    assert sc["Ctrl+Up"].key() == QKeySequence("Ctrl+Up")
    sc["Ctrl+Up"].activated.emit()
    assert pg._settings().candidates == ["Attendance", "Anxiety", "Sleep"]
    # the order the user sees is the order written into a new search
    run = engine.create_run(window.state.dataset, pg._settings())
    assert run.candidate_order == run.settings.candidates == ["Attendance", "Anxiety", "Sleep"]
    first = next(iter(enumerate_candidates(run.settings)))
    assert set(first.variables) & {"Attendance", "Anxiety", "Sleep"} <= {"Attendance", "Anxiety"}  # evaluated first
    st = pg.form_state()                                                      # persisted in the form configuration
    assert st["candidates"] == ["Attendance", "Anxiety", "Sleep"]
