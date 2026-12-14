"""v1.5.1 workstream teach: MI educational-code status for plan-only records (V150-REV-06) and the multiple-imputation
disclosure (m, imputation methods, pooling rule) in the Teaching Studio report of a pooled MI result (V150-REV-09).

Oracle: the stored record's own fields (contract 05 status definitions; contract 03 reporting requirement), compared
with what the report / status states; no recomputation by the code under test.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from statexplore.core.schema import AnalysisResult, EngineInfo, Status
from statexplore.export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, EXACT_EQUIVALENT, for_result
from statexplore.export.edu_code_routes import mi as MI
from statexplore.export.edu_code_routes.mi import for_plan
from statexplore.teaching_library import render

PLAN = {"methods": {"y": "pmm", "x": "norm", "g": ""}, "m": 5, "maxit": 5, "seed": 1501,
        "predictorMatrix": {"y": ["x", "g"], "x": ["y", "g"]}, "levels": {"g": ["a", "b"]}, "n_rows": 40}
ANALYSIS = {"model": "lm", "outcome": "y", "predictors": ["x", "g"]}
COLUMNS = {"y": "numeric", "x": "numeric", "g": "character"}


@pytest.mark.parametrize("key,payload", [
    ("mi_plan_edu", {"plan": PLAN, "analysis": ANALYSIS, "columns": COLUMNS}),               # legacy key
    ("mi_edu", {"plan": PLAN, "analysis": ANALYSIS, "columns": COLUMNS}),                    # no app binding
])
def test_V150_REV_06_plan_only_record_never_exact(key, payload):
    rec = SimpleNamespace(values={key: payload}, status=SimpleNamespace(value="ok"))
    edu = for_result(rec)
    assert edu.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD
    assert edu.differences == getattr(MI, "PLAN_ONLY_DIFFERENCES", None) and "L'Ecuyer-CMRG" in edu.differences
    assert edu.code and "mice::pool(" in edu.code                 # the workflow is still shown, honestly labelled


def test_V150_REV_06_direct_generator_unbound_is_not_exact_either():
    """Integration (v1.5.1, owner default for V150-REV-06): the generator itself labels an unbound plan like the record
    route (it replaced this workstream's positive control that pinned the v1.5.0 EXACT label of direct calls; see
    docs/v1.5.1/SUPERSEDED_TESTS.md)."""
    s = for_plan(PLAN, ANALYSIS, COLUMNS)
    assert s.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD != EXACT_EQUIVALENT
    assert s.differences == MI.PLAN_ONLY_DIFFERENCES


def _pooled(record: dict, kind: str = "mi_pooled") -> AnalysisResult:
    return AnalysisResult(kind=kind, title="Pooled MI: lm (MI-R03, m = 20)", engine=EngineInfo("R", "R", {}),
                          script="", inputs={"route_id": "MI-R03"}, status=Status.OK, n_used=40,
                          values={"mi_pooled": record})


REC = {"m": 20, "route_id": "MI-R03", "df_convention": "Barnard-Rubin (complete-data df n - p)",
       "pooling_version": "sx-mi-pooling/1.0",
       "identity": {"method_summary": "y: pmm, x: norm", "m_planned": 20, "set_id": "abc"}}


@pytest.mark.parametrize("style", ["apa7", "clinical", "general"])
def test_V150_REV_09_pooled_mi_report_restates_m_method_and_pooling(style):
    txt = render.result_report(_pooled(REC), style)
    assert "m = 20 completed data sets" in txt
    assert "imputation method(s): y: pmm, x: norm" in txt
    assert "pooled by Rubin's rules" in txt and "Barnard-Rubin" in txt and "sx-mi-pooling/1.0" in txt


def test_V150_REV_09_partial_set_states_planned_m_and_non_mi_unchanged():
    rec = dict(REC, m=18, identity=dict(REC["identity"], m_planned=20))
    assert "m = 18 completed data sets (of 20 planned)" in render.result_report(_pooled(rec), "apa7")
    assert "Multiple imputation" not in render.result_report(_pooled(REC, kind="lm"), "apa7")   # other results unchanged
