"""v1.5.1 replacements of inherited assertions that a v1.5.1 correction intentionally changed
(docs/v1.5.1/SUPERSEDED_TESTS.md). The inherited tests keep their v1.5.0 assertion and run on the v1.5.0 build tree only
(tests/v151_binding.superseded_v151); these tests assert the corrected behaviour and repeat every other check of the
superseded test unchanged.

V150-REV-06 (owner default for v1.5.1): the MI educational code generator `for_plan()` without a binding to the app's own
imputation set is never labelled EXACT_EQUIVALENT (the draws of a single mice() call are not StatExplore's per-chain
draws), consistent with the stored-record route; it is EQUIVALENT_ESTIMAND_DIFFERENT_METHOD with PLAN_ONLY_DIFFERENCES.
"""
from __future__ import annotations

import pytest

from tests import v150_rcode_harness as H
from tests.test_v150_migui_pf15 import mi_set  # noqa: F401  (the module fixture: a real mice 3.20.0 set)

pytestmark = pytest.mark.r


def test_V150_REV_06_for_plan_unbound_not_exact_code_pools_by_rubin(tmp_path):
    """Supersedes tests/test_v150_rcode_routes.py::test_R04_MI_plan_code_fits_per_imputation_and_pools_by_rubin: same
    data, plan and fresh-R Rubin oracle (qbar, Ubar + (1 + 1/m) B recomputed from the m per-imputation fits, never
    stacking); only the status assertion follows V150-REV-06."""
    import numpy as np
    import pandas as pd

    from statexplore.export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, EXACT_EQUIVALENT
    from statexplore.export.edu_code_routes.mi import PLAN_ONLY_DIFFERENCES, for_plan
    from statexplore.export.edu_code_routes.static import check

    rng = np.random.default_rng(1504)
    n = 120
    df = pd.DataFrame({"age (y)": rng.uniform(20, 70, n).round(1), "arm": rng.choice(["a", "b"], n)})
    df["out come"] = (5 + 0.1 * df["age (y)"] + (df["arm"] == "b") * 2 + rng.normal(0, 2, n)).round(3)
    df.loc[rng.choice(n, 20, replace=False), "out come"] = np.nan
    df.loc[rng.choice(n, 10, replace=False), "age (y)"] = np.nan
    df.to_csv(tmp_path / "analysis_data.csv", index=False, na_rep="")
    plan = {"methods": {"out come": "pmm", "age (y)": "pmm", "arm": ""}, "m": 5, "maxit": 5, "seed": 1501,
            "predictorMatrix": {"out come": ["age (y)", "arm"], "age (y)": ["out come", "arm"]},
            "levels": {"arm": ["a", "b"]}, "n_rows": n}
    s = for_plan(plan, {"model": "lm", "outcome": "out come", "predictors": ["age (y)", "arm"]},
                 {"age (y)": "numeric", "arm": "character", "out come": "numeric"})
    code = s.render()
    assert s.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD != EXACT_EQUIVALENT
    assert s.differences == PLAN_ONLY_DIFFERENCES and "L'Ecuyer-CMRG" in s.differences
    assert check(code) == [] and "with(imp" in code and "pool(" in code
    assert "rbind" not in code and "complete(imp, \"long\"" not in code         # no stacking
    (tmp_path / "analysis.R").write_bytes(code.encode("utf-8"))
    probes = {
        "pooled": "summary(pooled)$estimate",
        "manual": "rowMeans(sapply(fit$analyses, coef))",
        "pooled_se": "summary(pooled)$std.error",
        "manual_se": "local({Q <- sapply(fit$analyses, coef); U <- Reduce(`+`, lapply(fit$analyses, vcov)) / ncol(Q); "
                     "B <- cov(t(Q)); sqrt(diag(U + (1 + 1 / ncol(Q)) * B))})",
        "m": "length(fit$analyses)"}
    run = H.run_fresh(tmp_path, probes)
    assert run.returncode == 0, run.stderr[-1500:]
    assert run.values["m"][0] == 5
    for a, b in zip(run.values["pooled"], run.values["manual"]):
        assert H.close(a, b, 1e-12)
    for a, b in zip(run.values["pooled_se"], run.values["manual_se"]):
        assert H.close(a, b, 1e-10)


def test_V150_REV_06_bound_and_unbound_plan_code_never_exact(mi_set):  # noqa: F811
    """Supersedes tests/test_v150_migui_pf15.py::test_R04_V15_PF15_MI_ADV_status_never_exact_and_unbound_record_keeps_
    rcode_contract: a bound record is never EXACT (draws differ) - unchanged; an UNBOUND plan is not EXACT either
    (V150-REV-06) and its code still has no app section; the plan transcription checks are unchanged."""
    from statexplore.export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes.mi import APP_DIFFERENCES, PLAN_ONLY_DIFFERENCES, for_plan
    from statexplore.mi import edu_binding, routes

    ds, plan, s, _ = mi_set
    spec = routes.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x", "g"]}, {})
    vals = edu_binding.edu_values(plan, s, spec, ds, {"route_id": "MI-R03"})
    bound = for_plan(vals["plan"], vals["analysis"], vals["columns"], app=vals["app"])
    assert bound.status != EXACT_EQUIVALENT and bound.differences == APP_DIFFERENCES
    unbound = for_plan(vals["plan"], vals["analysis"], vals["columns"])
    assert unbound.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD and unbound.differences == PLAN_ONLY_DIFFERENCES
    assert "imp_app" not in unbound.render()
    # the generator and the stored-record route agree (one label for one situation)
    from types import SimpleNamespace

    rec = SimpleNamespace(values={"mi_edu": {k: vals[k] for k in ("plan", "analysis", "columns")}},
                          status=SimpleNamespace(value="ok"))
    edu = for_result(rec)
    assert (edu.status, edu.differences) == (unbound.status, unbound.differences)
    # the confirmed plan is transcribed, not re-derived: methods, predictors, seed, m, maxit, visit order
    assert vals["plan"]["m"] == plan.m and vals["plan"]["seed"] == plan.seed and vals["plan"]["maxit"] == plan.maxit
    assert vals["plan"]["predictorMatrix"] == {t.name: list(t.predictors) for t in plan.targets}
    assert vals["plan"]["visitSequence"] == plan.visit_sequence()
    assert vals["app"]["set_id"] == s.set_id and vals["app"]["manifest_sha256"] == s.manifest_sha256
