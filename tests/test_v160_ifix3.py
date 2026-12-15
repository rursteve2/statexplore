"""v1.6.0 integration round 3 (ifix3): registration / routing of the med, amd and mi workstreams, typed records of the
structured model discovery kinds, owner decisions OWN-160-17 / -18 / -19 and the stale-text updates.

Oracles are the stored records / lesson files and the owner decision texts (docs/v1.6.0/OWNER_DECISIONS_CHAT.md); every
check has an adverse control where a check could pass vacuously.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest


# ---------------------------------------------------------------------------------------------- task 1: MI routing

@pytest.mark.parametrize("key,rid,custom,first", [
    ("mixed_lmm", "MI-R12", False, "mi.MI18"), ("mixed_glmm", "MI-R13", False, "mi.MI18"),
    ("mi_alpha", "I05.pool.alpha.transformed", False, "mi.MI18"), ("mi_efa", "I06.efa.aligned_summary", False, "mi.MI18"),
    ("mi_survey_glm", "I08.survey.design_predictors", False, "mi.MI18"), ("lm", "MI-R05", True, "mi.MI16")])
def test_INT3_mi_v160_pooled_records_reach_the_v160_lessons_first(key, rid, custom, first):
    """RED on aa8e211: a pooled mixed model (recorded as MI-R12 / MI-R13) reached only the v1.5 lessons (mi.MI12 /
    mi.MI09, whose text says these routes are refused); custom contrasts did not reach mi.MI16."""
    from statexplore.teaching_library import load, render

    spec = {"production_key": key} | ({"custom": {"contrasts": [{"id": "c1"}]}} if custom else {})
    res = NS(kind="mi_pooled", inputs={"production_key": key, "route_id": rid, "spec": spec}, id="p", title="pooled")
    link = render.lessons_for_result(res, load())
    assert link.specific and link.lessons[0] == first, link.lessons
    assert "mi.MI09" in link.lessons                                   # the v1.5 pooling-route lesson stays listed


def test_INT3_mi_inherited_pooled_record_routes_unchanged():
    from statexplore.teaching_library import render

    res = NS(kind="mi_pooled", inputs={"production_key": "lm", "route_id": "MI-R05", "spec": {"production_key": "lm"}})
    assert render.routes_for_result(res) == ["mi:MI-R05", "mi:MI09", "mi:MI08"]
    res = NS(kind="mi_pooled", inputs={"production_key": "t_one_sample", "route_id": "MI-R01"})
    assert render.routes_for_result(res) == ["mi:MI-R01", "mi:MI09", "mi:MI08"]
