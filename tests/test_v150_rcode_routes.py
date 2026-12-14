"""R02 / R04 / R05 / V15-PF15: every educational code route, generated from the recorded result, exported with
consent and run in a FRESH ordinary Rscript process; its numbers must agree with the app's typed result."""
from __future__ import annotations

import json
import math
import re
import shutil

import pytest

from tests import v150_rcode_harness as H
from tests.v151_binding import superseded_v151  # noqa: E402  (v1.5.1, docs/v1.5.1/SUPERSEDED_TESTS.md)

pytestmark = pytest.mark.r
CASES = H.load_cases()


@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_R04_V15_PF15_route_agrees_in_fresh_R(case, r_session, tmp_path):
    from statexplore.export import edu_data
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result
    from statexplore.export.edu_code_routes import route_key, routes

    ds = H.dataset(tmp_path, case["data"], case.get("measures"))
    res = H.run_case_app(r_session, ds, case)
    assert res.status.value in ("ok", "warning"), res.messages
    edu = for_result(res)
    assert edu.status == routes()[route_key(res)].status == EXACT_EQUIVALENT, edu.reason
    assert edu.code.count("your_data") > 0 and "analysis_data.csv" in edu.code
    folder = edu_data.export(edu, res, ds, tmp_path / "out", include_data=True, name="export")
    assert (folder / "analysis.R").read_bytes() == edu.code.encode("utf-8")      # exported == shown
    man = json.loads((folder / "input_manifest.json").read_text(encoding="utf-8"))
    assert man["data_included"] and man["data_file"] == "analysis_data.csv" and not re.search(r"[A-Za-z]:\\\\|/Users/",
                                                                                              json.dumps(man))
    run = H.run_fresh(folder, {c[0]: c[4] for c in case["compare"]})
    assert run.returncode == 0, run.stderr[-2000:]
    assert H.compare(res, run, case["compare"], case["rel"]) == []
    assert case["compare"], "every case compares at least one output"


DESIGNS = [
    dict(design="one_t", effect=0.5), dict(design="paired_t", effect=-0.4, sides=1),
    dict(design="two_t", effect=0.5), dict(design="two_t", effect=0.6, ratio=2.0, attrition=0.1),
    dict(design="one_prop", effect=0.65, p0=0.5), dict(design="two_prop", effect=0.45, p0=0.3),
    dict(design="correlation", effect=0.3), dict(design="anova", effect=0.25, k=3, cluster_size=10, icc=0.05),
    dict(design="regression_overall", effect=0.15, k=3), dict(design="regression_incremental", effect=0.05, k=5, u=2),
    dict(design="chi_square", effect=0.3, u=2),
]


@pytest.mark.parametrize("spec", DESIGNS, ids=[f"P_{d['design']}_{i}" for i, d in enumerate(DESIGNS)])
def test_R04_V15_PF15_design_route_minimal_n_and_power(spec, tmp_path):
    from statexplore.design.power import DesignSpec, report
    from statexplore.export.edu_code import EXACT_EQUIVALENT, for_result

    rep = report(DesignSpec(**spec), n=60 if spec["design"] != "anova" else 60)
    edu = for_result(None, design=rep)
    assert edu.status == EXACT_EQUIVALENT and edu.route_id == f"edu.design.{spec['design']}"
    (tmp_path / "analysis.R").write_bytes(edu.code.encode("utf-8"))
    assert edu.packages == ()                                   # base R only
    run = H.run_fresh(tmp_path, {"n": "n", "pw": "power_at(n)", "pN": "power_at(60)"})
    assert run.returncode == 0, run.stderr[-1500:]
    assert run.values["n"][0] == rep["sample_size"]["min_n"]
    assert H.close(run.values["pw"][0], rep["sample_size"]["power_at_min"], 1e-6)
    assert H.close(run.values["pN"][0], rep["power_at_n"]["power"], 1e-6)


# v1.5.1: the unbound-plan status assertion (EXACT_EQUIVALENT) was intentionally changed by V150-REV-06
@superseded_v151("V150-REV-06", "tests/test_v151_superseded.py::test_V150_REV_06_for_plan_unbound_not_exact_code_pools_by_rubin")
def test_R04_MI_plan_code_fits_per_imputation_and_pools_by_rubin(tmp_path):
    """The MI analysis code: mice with the confirmed plan, the model in every completed set, Rubin pooling. Oracle:
    Rubin's rules recomputed from the m per-imputation fits (qbar, Ubar + (1 + 1/m) B), never stacking."""
    import numpy as np
    import pandas as pd

    from statexplore.export.edu_code import EXACT_EQUIVALENT
    from statexplore.export.edu_code_routes.mi import for_plan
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
    assert s.status == EXACT_EQUIVALENT and check(code) == [] and "with(imp" in code and "pool(" in code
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
