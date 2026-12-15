"""v1.6.0 workstream V teaching (T01-T03): lessons method.V01-V03 (selection vs inference, grouped / time-aware
validation and leakage, training-only preprocessing), exercises groupAMD, glossary terms, and the 'Learn about this'
binding of the stored search / validation results.

Oracles are independent of the app: numpy / scipy formulas written here for every lesson number and exercise answer
(the native R reproduction of the same numbers runs in test_v150_teach_library.py's V15-PF14 check)."""
from __future__ import annotations

import json
import math
import re
from types import SimpleNamespace as NS

import numpy as np
import pytest
from scipy import integrate, stats

from statexplore import teaching_library as TL
from statexplore.teaching_library import render
from statexplore.teaching_library import schema as S
from statexplore.teaching_library.routes import all_routes

LIB = TL.load()
LESSONS = ["method.V01", "method.V02", "method.V03"]


def close(a, b, tol=1e-10):
    return abs(a - b) <= tol * max(1.0, abs(b))


def test_T01_amd_routes_all_mapped_and_lessons_valid():
    from statexplore.extensions import ws_amd

    mine = ws_amd.TEACHING_ROUTES()
    assert len(mine) == 9 and set(mine) <= set(all_routes())
    for r in mine:
        assert any(o in LESSONS for o in LIB.route_index.get(r, [])), r
    for lid in LESSONS:
        les = LIB.lessons[lid]
        assert les["status"] == "supported" and set(les["levels"]) == set(S.LEVELS)
        assert S.validate_lesson(les, routes=set(all_routes()), refs=set(LIB.references), lessons=set(LIB.lessons),
                                 exercises=set(LIB.exercises)) == []
        assert les["code"]["method_id"] is None          # OWN-160-10: AMD validation code stays NOT_AVAILABLE
    assert TL.uncovered_routes(LIB) == []


PINNED = {
    "method.V01": ["v01.amd.incompatible_likelihood", "v01.amd.reml_fixed", "v01.amd.auto_alter", "v04.causal_claim",
                   "v04.hidden_fallback", "v04.stale_fit", "exploratory", "post-selection", "same rows",
                   "l08.resid.unidentified_combo"],
    "method.V02": ["v02.cv.leakage", "v02.cv.singleton_folds", "amd.validation.survey", "v02.validation.glmm.uncalibrated",
                   "v02.forecast.unsupported_engine", "marginal", "before the origin", "30 nodes",
                   "whole selection pipeline"],
    "method.V03": ["v03.mi.ignore_categorical_leak", "mi.route.r18.refused", "v03.preprocess.full_data_learned",
                   "ignore", "masked", "bit-identical", "training"],
}


@pytest.mark.parametrize("lid", LESSONS)
def test_T01_lessons_state_pinned_conventions(lid):
    from statexplore.discovery import amd16 as A
    from statexplore.discovery import amd16_cv as CV
    from statexplore.extensions import ws_amd, ws_long, ws_mixed

    les = LIB.lessons[lid]
    text = json.dumps(les).lower()
    for phrase in PINNED[lid]:
        assert phrase.lower() in text, (lid, phrase)
    known = set(ws_amd.REFUSALS) | set(ws_long.REFUSALS) | set(ws_mixed.REFUSALS)
    for rid in re.findall(r"(?<![\w.])((?:v0\d|l0\d|mi\.route|amd)\.[a-z0-9_.]+[a-z0-9])", text):
        assert rid in known, rid
    for st in S.STYLES:
        assert "caus" not in les["reporting"]["examples"][st].lower()
    # facts the code pins
    assert CV.Q_MARG == 30 and CV.MI_METHODS == ("pmm", "norm") and CV.CALIBRATION["glmm"]["status"] == "failed"
    assert "7.2 MCSE" in CV.CALIBRATION["glmm"]["evidence"] and set(A.RULES) == {"AIC", "BIC"}


def _vals(lid):
    return LIB.lessons[lid]["numeric_example"]["values"]


def test_T01_lesson_numeric_examples_match_independent_numpy():
    v = _vals("method.V01")
    ll, k = np.array([-383.25, -338.0, -379.65, -330.15]), np.array([6, 8, 7, 9])
    aic = [-2 * a + 2 * b for a, b in zip(ll, k)]
    best = min(aic)
    d = sorted(a - best for a in aic)
    assert close(v["aic_best"], best) and close(v["delta_second"], d[1])
    w = [math.exp(-(a - best) / 2) for a in aic]
    assert close(v["weight_best"], 1 / sum(w))
    v = _vals("method.V02")
    assert v["units_per_fold"] == 8
    mse = [3.76, 2.82, 3.50, 3.03, 1.80]
    assert close(v["pooled_rmse"], math.sqrt(sum(m * 48 for m in mse) / 240))
    assert close(v["p_plugin"], 1 / (1 + math.exp(1)))
    pm = integrate.quad(lambda u: stats.norm.pdf(u, 0, 1.5) / (1 + math.exp(1 - u)), -40, 40, epsrel=1e-13)[0]
    assert close(v["p_marginal"], pm, 1e-9)
    x = np.array([2.0, 4, 6, 8])
    a = np.append(x, 10)
    v = _vals("method.V03")
    assert close(v["train_mean"], 5) and close(v["z_train"], 5 / x.std(ddof=1)) and close(v["z_leaky"], 4 / a.std(ddof=1))


def test_T03_exercise_answers_independent():
    e = LIB.exercises
    assert close(e["exr.V01.delta"]["answer"], (680 + 16) - (673 + 20))
    assert close(e["exr.V02.units"]["answer"], 15)
    pm = integrate.quad(lambda u: stats.norm.pdf(u) / (1 + math.exp(2 - u)), -40, 40, epsrel=1e-13)[0]
    assert close(e["exr.V02.marginal"]["answer"], round(pm, 3))
    assert close(e["exr.V03.z"]["answer"], (16 - 12) / np.std([10, 12, 14], ddof=1))
    for lid in LESSONS:
        modes = {x["mode"] for x in e.values() if lid in x["lessons"]}
        assert modes == {"choice", "numeric"}, lid
        assert set(LIB.lessons[lid]["exercises"]) == {k for k, x in e.items() if lid in x["lessons"]}
    for k, x in e.items():
        if k.startswith("exr.V0") and x["mode"] == "choice":
            assert x["correct"] == [1] and len(x["feedback"]) == len(x["options"])


def test_T03_glossary_terms_appended():
    terms = {g["term"] for g in LIB.glossary} if hasattr(LIB, "glossary") else \
        {g["term"] for g in json.loads((TL.Path(TL.__file__).parent / "data" / "glossary.json").read_text())}
    assert {"Grouped cross-validation", "Forward chaining", "Data leakage", "Post-selection inference",
            "Akaike weight"} <= terms


@pytest.mark.parametrize("kind,inputs,lesson", [
    ("amd_structured_search", {"spec": {"roster": "growth"}}, "method.V01"),
    ("amd_structured_search", {"spec": {"roster": "guided"}}, "method.V01"),
    ("amd_structured_validation", {"spec": {"target": "cluster", "pipeline": "fixed"}}, "method.V02"),
    ("amd_structured_validation", {"spec": {"target": "forecast", "pipeline": "pipeline"}}, "method.V02"),
    ("amd_structured_validation", {"spec": {"target": "cluster", "mi": {"targets": ["x"]}}}, "method.V03"),
])
def test_T01_learn_about_this_binds_the_stored_result(kind, inputs, lesson):
    link = render.lessons_for_result(NS(kind=kind, inputs=inputs, id="r", title="t"), LIB)
    assert link.specific and link.lessons[0] == lesson, link.lessons
