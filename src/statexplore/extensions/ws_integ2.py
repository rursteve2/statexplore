"""v1.6.0 workstream J (integ2): registration of the integration-owned teaching routes (docs/v1.6.0/EXTENDING.md).

T01.lessons.D_scoring: the D02 questionnaire-scoring workflow (Scale Development > Score definition) is taught by
lesson method.D02; its routes are derived from core.scoring's declared choices (rules, aggregates, structural rules).
"""
from __future__ import annotations


def TEACHING_ROUTES():
    from statexplore.core.scoring import AGGREGATES, RULES, STRUCTURAL_RULES

    return (["scoring:definition", "scoring:reverse"] + [f"scoring:rule={r}" for r in RULES]
            + [f"scoring:aggregate={a}" for a in AGGREGATES] + [f"scoring:structural={s}" for s in STRUCTURAL_RULES])
