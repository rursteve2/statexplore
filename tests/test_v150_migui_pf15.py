"""V15-PF15 MI cases (migui item 3): the educational MI code bound to a STORED pooled MI result.

Oracle A = the app's pooled record (statexplore.mi.routes.run on a real mice 3.20.0 set made by the engine).
Oracle B = the exported educational script (exactly the shown code) + the consented long export (.imp = 0 included),
run in a FRESH ordinary Rscript: its "Pool StatExplore's own imputations" section (mice::as.mids -> with -> pool) must
agree with A within the case's pinned tolerance (tests/fixtures/v150/V15-PF15/mi_cases.json, committed before the
binding). The script's own mice(m, seed) draws differ by design: the status is EQUIVALENT_ESTIMAND_DIFFERENT_METHOD,
never EXACT_EQUIVALENT (WS_MI_NOTES section 9).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from tests import v150_rcode_harness as H
from tests.v150_migui_data import dataset
from tests.v151_binding import superseded_v151  # v1.5.1, docs/v1.5.1/SUPERSEDED_TESTS.md

pytestmark = pytest.mark.r
FIX = Path(__file__).parent / "fixtures" / "v150" / "V15-PF15" / "mi_cases.json"
CASES = json.loads(FIX.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def mi_set(tmp_path_factory):
    from statexplore.mi import engine, missingness, plan as PL

    tmp = tmp_path_factory.mktemp("pf15mi")
    d = CASES["data"]
    ds = dataset(tmp, d["seed"], d["n"])
    view = missingness.freeze_view(ds, ds.names())
    p = CASES["plan"]
    rec = PL.recommend(view, p["targets"], p["purpose"], auxiliaries=p["auxiliaries"], seed=p["seed"],
                       maxit=p["maxit"])
    plan = rec.plan.with_m(p["m"], recommended=rec.plan.m)
    s = engine.run(plan, view, tmp / "run", ds=ds)
    assert s.is_complete and s.m == p["m"]
    return ds, plan, s, tmp


def _pooled(r_worker, mi_set, key, variables, options, tmp):
    from statexplore.mi import edu_binding, results, routes

    ds, plan, s, _ = mi_set
    spec = routes.MIAnalysisSpec(key, variables, options)
    rec = routes.run(r_worker, ds, spec, s.completed_all(), results.set_identity(s), workdir=tmp / "pool")
    res = results.pooled_result(rec, s, spec, ds, edu_binding.edu_values(plan, s, spec, ds, rec))
    return rec, res


def _close(a, b, rel, abs_=1e-12) -> bool:
    if isinstance(b, str):
        b = math.inf if b == "Inf" else float(b)
    if a is None or b is None:
        return False
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= max(abs_, rel * max(abs(a), abs(b)))


@pytest.mark.parametrize("case", CASES["cases"], ids=[c["case_id"] for c in CASES["cases"]])
def test_R04_V15_PF15_MI_educational_pooling_of_app_imputations_agrees(case, r_worker, mi_set, tmp_path):
    from statexplore.export.edu_code import EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, for_result
    from statexplore.export.edu_code_routes.static import check
    from statexplore.mi.store import ExportConsent

    ds, plan, s, _ = mi_set
    rec, res = _pooled(r_worker, mi_set, case["key"], case["variables"], case["options"], tmp_path)
    assert rec["status"] == "ok" and rec["route_id"] == case["route"], rec.get("message")
    edu = for_result(res)
    assert edu.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, edu.reason
    assert "imputation draws differ" in edu.differences and check(edu.code) == []
    assert "with(imp_app" in edu.code and "rbind" not in edu.code            # per-imputation fits, never stacked
    (tmp_path / "analysis.R").write_bytes(edu.code.encode("utf-8"))           # exactly the shown code
    s.export_long(tmp_path / "imputations_long.csv", ExportConsent(row_level=True, include_original=True))
    run = H.run_fresh(tmp_path, CASES["probes"])
    assert run.returncode == 0, run.stderr[-2000:]
    tol = CASES["tolerance"][case["class"]]
    k = case["terms"]
    terms = rec["terms"]
    assert len(terms) == k and run.values["m"][0] == s.m == rec["m"]
    est, se, df = (run.values[n][-k:] for n in ("est", "se", "df"))     # the analysis' terms are the last k rows
    for j, t in enumerate(terms):
        assert _close(est[j], t["qbar"], tol["rel"], tol["abs"]), (t["term"], est[j], t["qbar"])
        assert _close(se[j], t["se"], tol["rel"], tol["abs"]), (t["term"], se[j], t["se"])
        assert _close(df[j], t["df"], tol["rel"], tol["abs"]), (t["term"], df[j], t["df"])


def test_R04_V15_PF15_MI_ADV_welch_has_no_concise_route_and_points_to_exact_code(r_worker, mi_set, tmp_path):
    from statexplore.export.edu_code import EXACT_POINTER, NOT_AVAILABLE, for_result

    adv = next(a for a in CASES["adverse"] if a["case_id"] == "PF15-MI-ADV-welch")
    rec, res = _pooled(r_worker, mi_set, adv["key"], adv["variables"], {}, tmp_path)
    assert rec["status"] == "ok"
    edu = for_result(res)
    assert edu.status == NOT_AVAILABLE and edu.code == "" and "Welch" in edu.reason and EXACT_POINTER in edu.reason


# v1.5.1: the unbound-plan status assertion (EXACT_EQUIVALENT) was intentionally changed by V150-REV-06
@superseded_v151("V150-REV-06", "tests/test_v151_superseded.py::test_V150_REV_06_bound_and_unbound_plan_code_never_exact")
def test_R04_V15_PF15_MI_ADV_status_never_exact_and_unbound_record_keeps_rcode_contract(mi_set):
    """A bound record is never EXACT (draws differ); the rcode contract for an UNBOUND plan record is unchanged."""
    from statexplore.export.edu_code import EXACT_EQUIVALENT
    from statexplore.export.edu_code_routes.mi import APP_DIFFERENCES, for_plan

    ds, plan, s, _ = mi_set
    from statexplore.mi import edu_binding, routes

    spec = routes.MIAnalysisSpec("lm", {"dependent": ["y"], "predictors": ["x", "g"]}, {})
    vals = edu_binding.edu_values(plan, s, spec, ds, {"route_id": "MI-R03"})
    bound = for_plan(vals["plan"], vals["analysis"], vals["columns"], app=vals["app"])
    assert bound.status != EXACT_EQUIVALENT and bound.differences == APP_DIFFERENCES
    unbound = for_plan(vals["plan"], vals["analysis"], vals["columns"])
    assert unbound.status == EXACT_EQUIVALENT and "imp_app" not in unbound.render()
    # the confirmed plan is transcribed, not re-derived: methods, predictors, seed, m, maxit, visit order
    assert vals["plan"]["m"] == plan.m and vals["plan"]["seed"] == plan.seed and vals["plan"]["maxit"] == plan.maxit
    assert vals["plan"]["predictorMatrix"] == {t.name: list(t.predictors) for t in plan.targets}
    assert vals["plan"]["visitSequence"] == plan.visit_sequence()
    assert vals["app"]["set_id"] == s.set_id and vals["app"]["manifest_sha256"] == s.manifest_sha256
