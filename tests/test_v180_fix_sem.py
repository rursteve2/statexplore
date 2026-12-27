"""v1.8.0 work package F: the SEM limits carried over from v1.7.1 (docs/v1.8.0/PLAN_v1.8.0.md section 2, validation rows MA-037
and MA-038). Every reference is an equivalent model or the same data in ordinary units."""
from __future__ import annotations

import numpy as np
import pytest

from tests.test_v171_pre_fits import CFA, _same_solution, fit, frame, sess  # noqa: F401  (sess: the R session fixture)

pytestmark = pytest.mark.r

FIXED = "A =~ a1 + {}a2 + a3\nB =~ b1 + b2 + b3\n"
DETERMINED = {                                   # one parameter fixed by constraints; what it is equivalent to
    "value": ("l2*", "l2 == 0.8\n"), "expression": ("l2*", "2*l2 == 1.6\n"), "group": ("c(p,q)*", "p == 0.8\nq == p\n")}


@pytest.mark.parametrize("estimator", ["ML", "MLR"])
@pytest.mark.parametrize("case", DETERMINED)
def test_PRE_R3_5_a_constraint_that_fixes_a_parameter_equals_the_fixed_value(case, estimator, sess, tmp_path):  # noqa: F811
    label, rule = DETERMINED[case]
    opt = {"missing": "listwise", "group": "group" if case == "group" else None, "estimator": estimator}
    c = fit(sess, tmp_path, frame(), FIXED.format(label) + rule, **opt)[1]
    base = fit(sess, tmp_path, frame(), FIXED.format("0.8*"), **opt)[1]
    assert base["admissibility"]["interpretable"]
    _same_solution(c, base, {})
    assert c["fit"]["npar"] == base["fit"]["npar"] and c["fit"]["aic"] == pytest.approx(base["fit"]["aic"], rel=1e-9)
    mine = [p for p in c["parameters"] if p["op"] == "=~" and p["rhs"] == "a2"]
    theirs = [p for p in base["parameters"] if p["op"] == "=~" and p["rhs"] == "a2"]
    for p, q in zip(mine, theirs):
        assert p["est"] == pytest.approx(0.8, abs=1e-9)
        assert {k: p[k] for k in ("z", "pvalue")} == {k: q[k] for k in ("z", "pvalue")} and p["se"] == q["se"] == 0


def test_PRE_R3_5_a_parameter_without_sampling_variance_for_another_reason_still_fails(sess, tmp_path):  # noqa: F811
    """The rule leaves out only what the equalities determine: an unidentified model with such a constraint stays refused."""
    text = "A =~ a1 + l2*a2\nB =~ b1 + b2 + b3\nA ~~ 0*B\nl2 == 0.8\n"
    ad = fit(sess, tmp_path, frame(), text, missing="listwise", group=None)[1]["admissibility"]
    assert ad["interpretable"] is True                                 # 2 items, one loading fixed: just identified
    text = "A =~ a1 + l2*a2 + a3\nB =~ b1 + b2\nA ~~ 0*B\nl2 == 0.8\n"
    ad = fit(sess, tmp_path, frame(), text, missing="listwise", group=None)[1]["admissibility"]
    assert ad["interpretable"] is False and ad["identified"] is False
