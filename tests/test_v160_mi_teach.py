"""v1.6.0 workstream I teaching (T01-T03): lessons mi.MI16-MI18 map every workstream-I teaching route, their numeric
examples and exercises equal independent Python recomputation (the native-R check runs in
tests/test_v150_teach_library.py), and they make no universal / MAR-proof claims."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from statexplore import teaching_library as TL

LESSONS = Path(TL.__file__).parent / "data" / "lessons"


def _l(i):
    return json.loads((LESSONS / f"mi.{i}.json").read_text(encoding="utf-8"))


def test_T01_mi_routes_mapped_and_numbers_match_native_formulas():
    from statexplore.extensions import ws_mi

    mapped = {r for i in ("MI16", "MI17", "MI18") for r in _l(i)["routes"]}
    assert set(ws_mi.mi_teaching_routes) <= mapped
    from statexplore.teaching_library.routes import all_routes
    assert set(ws_mi.mi_teaching_routes) <= set(all_routes())
    v = _l("MI16")["numeric_example"]["values"]
    q = [0.62, 0.70, 0.55, 0.66, 0.59]
    m = 5
    mean = sum(q) / m
    b = sum((x - mean) ** 2 for x in q) / (m - 1)
    ubar = sum([0.05, 0.052, 0.049, 0.051, 0.05]) / m
    t = ubar + (1 + 1 / m) * b
    assert v["t"] == pytest.approx(t, rel=1e-12)
    assert v["df"] == pytest.approx((m - 1) / ((1 + 1 / m) * b / t) ** 2, rel=1e-12)
    assert [v["holm1"], v["holm2"], v["holm3"]] == pytest.approx([0.03, 0.06, 0.06])
    v = _l("MI18")["numeric_example"]["values"]
    assert v["theta"] == pytest.approx(math.log(0.2)) and v["z"] == pytest.approx(0.5 * math.log(1.6 / 0.8))
    assert _l("MI17")["numeric_example"]["values"] == {"share": pytest.approx(0.15), "flag": 1}


def test_T01_lessons_validate_and_avoid_universal_claims():
    lib = TL.load_unchecked()
    probs = [p for p in TL.validate_all(lib) if any(f"mi.MI1{k}" in p for k in (6, 7, 8))]
    assert probs == []
    for i in ("MI16", "MI17", "MI18"):
        txt = json.dumps(_l(i)).lower()
        for bad in ("always valid", "proves mar", "guarantees", "data are mar"):
            assert bad not in txt.replace("'pmm is always valid.'", "").replace("'the data are mar.'", ""), (i, bad)


def test_T03_exercises_answers_equal_their_formulas():
    ex = {e["id"]: e for e in json.loads((LESSONS.parent / "exercises" / "groupMI16.json").read_text())}
    assert ex["exr.MI16.total_variance"]["answer"] == pytest.approx(0.05 + 1.2 * 0.0035)
    assert ex["exr.MI16.holm"]["answer"] == pytest.approx(0.03)
    assert ex["exr.MI17.flag"]["answer"] == int(2 / 50 >= 0.05 or 18 / 50 >= 0.30)
    assert abs(ex["exr.MI18.theta"]["answer"] - (1 - math.exp(-1.5))) <= ex["exr.MI18.theta"]["tolerance"]
    assert abs(ex["exr.MI18.z"]["answer"] - 4 / 228) <= ex["exr.MI18.z"]["tolerance"]
