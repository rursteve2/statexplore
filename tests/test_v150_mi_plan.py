"""v1.5.0 M04 / M05: imputation plan identity, recommendation with rationale and flags, adaptive m (V15-PF13 rule
cases pinned in tests/fixtures/v150/V15-PF13/pf13_cases.json before the implementation)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.core.dataset import Dataset, SourceInfo
from statexplore.core.variables import Measure, Role, Storage, VariableMeta, make_alias
from statexplore.mi import defaults as D
from statexplore.mi.capabilities import MI_CAPABILITIES, MIRefusal
from statexplore.mi.missingness import freeze_view
from statexplore.mi.plan import (
    Expr, ImputationPlan, TargetSpec, assess, m_from_pct, monte_carlo_precision, recommend, require_runnable)

FIX = Path(__file__).parent / "fixtures" / "v150"
PF13 = json.loads((FIX / "V15-PF13" / "pf13_cases.json").read_text())


def _frame_ds(df: pd.DataFrame, measures: dict[str, Measure] | None = None, roles: dict[str, Role] | None = None):
    metas = [VariableMeta(c, make_alias(i), Storage.NUMERIC, (measures or {}).get(c, Measure.CONTINUOUS),
                          role=(roles or {}).get(c, Role.NONE)) for i, c in enumerate(df.columns)]
    return Dataset(df, metas, SourceInfo(path="t.csv", format="csv"))


def _pf13():
    raw = pd.read_csv(FIX / "V15-PF13" / "pf13_mc.csv")
    ds = _frame_ds(raw)
    return ds, freeze_view(ds, ["x", "y"])


@pytest.mark.parametrize("case", PF13["rule_cases"])
def test_M05_pf13_adaptive_m_rule_cases(case):
    if "capability_id" in case["expect"]:
        with pytest.raises(MIRefusal) as e:
            m_from_pct(case["pct"])
        assert e.value.capability_id == case["expect"]["capability_id"]
    else:
        assert m_from_pct(case["pct"])["m_recommended"] == case["expect"]["m"]


@pytest.mark.parametrize("case", PF13["budget_cases"])
def test_M05_pf13_budget_never_silently_lowers_m(case):
    r = m_from_pct(case["pct"], D.ResourceLimits(max_m=case["max_m"]))
    assert r["m_recommended"] == case["expect"]["m"]
    assert r["within_budget"] is (case["expect"]["blocking_flag"] is None)
    if case["expect"]["blocking_flag"]:
        assert r["alternative_m"] == case["expect"]["alternative_m"]


def test_M05_budget_flag_blocks_run_until_explicit_override():
    ds, view = _pf13()
    rec = recommend(view, ["y"], auxiliaries=["x"], limits=D.ResourceLimits(max_m=25))
    pct = 100 * int(view.missing_mask("y").sum()) / view.n_rows
    assert rec.plan.m == max(20, D.round_half_up(pct)) == rec.m_rule["m_recommended"]
    assert rec.plan.m > 25
    assert any(f.capability_id == "mi.plan.budget_exceeded" and f.severity == "blocking" for f in rec.flags)
    assert not rec.runnable
    with pytest.raises(MIRefusal) as e:
        require_runnable(rec.plan, view, D.ResourceLimits(max_m=25))
    assert e.value.capability_id == "mi.plan.unresolved_blocking"
    chosen = rec.plan.with_m(25, recommended=rec.plan.m)
    flags = require_runnable(chosen, view, D.ResourceLimits(max_m=25))
    assert ("m", rec.plan.m, 25) in chosen.user_overrides
    assert any(f.capability_id == "mi.plan.user_override_m" for f in flags)        # recorded, visible, not silent
    assert chosen.plan_id != rec.plan.plan_id


@pytest.mark.parametrize("bad", PF13["invalid_m"])
def test_M05_pf13_invalid_m_refused(bad):
    ds, view = _pf13()
    plan = recommend(view, ["y"], auxiliaries=["x"]).plan
    with pytest.raises(MIRefusal) as e:
        plan.with_m(bad["m"])
    assert e.value.capability_id == bad["capability_id"]
    with pytest.raises(MIRefusal) as e:
        assess(plan.with_changes(m=bad["m"]), view)
    assert e.value.capability_id == bad["capability_id"]


@pytest.mark.parametrize("bad", PF13["invalid_maxit"])
def test_M05_pf13_invalid_maxit_refused(bad):
    ds, view = _pf13()
    plan = recommend(view, ["y"], auxiliaries=["x"]).plan
    with pytest.raises(MIRefusal) as e:
        assess(plan.with_changes(maxit=bad["maxit"]), view)
    assert e.value.capability_id == bad["capability_id"]


def test_M04_plan_identity_canonical_json_roundtrip_and_tamper_refused():
    ds, view = _pf13()
    plan = recommend(view, ["y"], auxiliaries=["x"], seed=7).plan
    text = plan.to_json()
    back = ImputationPlan.from_json(text)
    assert back.plan_id == plan.plan_id and back == plan and back.to_json() == text
    d = json.loads(text)
    d["maxit"] = 11
    with pytest.raises(MIRefusal) as e:
        ImputationPlan.from_json(json.dumps(d))
    assert e.value.capability_id == "mi.plan.schema"
    assert plan.with_changes(rationale=()).plan_id == plan.plan_id                  # rationale is not identity
    assert plan.with_changes(seed=8).plan_id != plan.plan_id


def test_M04_recommendation_has_rationale_for_every_choice():
    raw = pd.read_csv(FIX / "V15-PF04" / "pf04_categorical.csv")
    ds = _frame_ds(raw, {"grp": Measure.NOMINAL, "b": Measure.BINARY, "c": Measure.NOMINAL, "o": Measure.ORDINAL})
    view = freeze_view(ds, ["x", "grp", "b", "c", "o", "z"])
    rec = recommend(view, ["b", "c", "o", "z"], auxiliaries=["x", "grp"])
    keys = {k for k, _ in rec.plan.rationale}
    for t in ("b", "c", "o", "z"):
        assert f"method:{t}" in keys and f"predictors:{t}" in keys
    for k in ("m", "maxit", "seed", "purpose"):
        assert k in keys
    d = rec.to_dict()
    json.dumps(d)
    assert d["plan"]["plan_id"] == rec.plan.plan_id
    desc = rec.plan.describe()
    assert desc["visit_sequence"] == ["b", "c", "o", "z"] and "not automatically valid" in desc["note"]


def test_M04_flags_all_missing_zero_variance_donors_collinearity_incomplete_predictor():
    rng = np.random.default_rng(3)
    n = 60
    x = rng.normal(size=n)
    df = pd.DataFrame({"x": x, "x2": x * 2.0 + 1.0, "k": np.ones(n), "a": np.full(n, np.nan),
                       "y": np.where(np.arange(n) < 56, np.nan, rng.normal(size=n)),
                       "w": np.where(np.arange(n) % 5 == 0, np.nan, rng.normal(size=n)),
                       "aux": np.where(np.arange(n) % 7 == 0, np.nan, rng.normal(size=n))})
    view = freeze_view(_frame_ds(df), list(df.columns))
    rec = recommend(view, ["a", "y", "w"], auxiliaries=["x", "x2", "k", "aux"])
    ids = {(f.capability_id, f.variable) for f in rec.flags}
    assert ("mi.plan.all_missing_target", "a") in ids
    assert ("mi.plan.too_few_donors", "y") in ids                     # 4 observed < 5 donors
    assert ("mi.plan.few_donors", "w") in ids
    assert any(c == "mi.plan.collinearity" for c, _ in ids)
    assert not rec.runnable
    w = rec.plan.target("w")
    assert "aux" not in w.predictors and "k" not in w.predictors       # left out with a rationale, never silently
    assert any(k == "predictor:w:aux" for k, _ in rec.plan.rationale)
    assert any(k == "predictor:w:k" for k, _ in rec.plan.rationale)
    forced = rec.plan.with_changes(targets=tuple(TargetSpec(t.name, t.method, t.predictors + ("aux",), t.donors)
                                                 if t.name == "w" else t for t in rec.plan.targets))
    ids2 = {(f.capability_id, f.variable, f.severity) for f in assess(forced, view)}
    assert ("mi.plan.incomplete_predictor", "aux", "blocking") in ids2


def test_M04_method_eligibility_constraints_and_no_silent_fallback():
    ds, view = _pf13()
    plan = recommend(view, ["y"], auxiliaries=["x"]).plan
    for meth, cid in (("logreg", "mi.plan.method_ineligible"), ("cart", "mi.plan.method_unknown"),
                      ("mnar.norm", "mi.plan.method_unknown")):
        bad = plan.with_changes(targets=(TargetSpec("y", meth, ("x",)),))
        with pytest.raises(MIRefusal) as e:
            assess(bad, view)
        assert e.value.capability_id == cid
    lo = float(np.nanmin(view.values["y"]))
    ok = plan.with_changes(targets=(TargetSpec("y", "pmm", ("x",), 5, lo, None),))
    assess(ok, view)
    for t, cid in ((TargetSpec("y", "pmm", ("x",), 5, lo + 0.5, None), "mi.plan.constraint_impossible"),
                   (TargetSpec("y", "pmm", ("x",), 5, 5.0, 1.0), "mi.plan.constraint_impossible"),
                   (TargetSpec("y", "norm", ("x",), None, lo, None), "mi.plan.constraint_method")):
        with pytest.raises(MIRefusal) as e:
            assess(plan.with_changes(targets=(t,)), view)
        assert e.value.capability_id == cid
    with pytest.raises(MIRefusal) as e:
        assess(plan.with_changes(targets=(TargetSpec("y", "pmm", ("x",), 0),)), view)
    assert e.value.capability_id == "mi.plan.donors_invalid"


def test_M04_prediction_purpose_never_imputes_or_uses_outcome():
    ds, view = _pf13()
    df = pd.read_csv(FIX / "V15-PF13" / "pf13_mc.csv")
    df["x"] = df["x"].where(np.arange(len(df)) % 4 != 0)
    df["out"] = np.arange(len(df)) % 2
    view = freeze_view(_frame_ds(df), ["x", "y", "out"])
    with pytest.raises(MIRefusal):
        recommend(view, ["y", "out"], purpose="prediction", outcome="out")
    rec = recommend(view, ["x"], purpose="prediction", outcome="out", auxiliaries=["y"])
    assert "out" not in rec.plan.target("x").predictors
    assert any(k == "predictor:x:out" for k, _ in rec.plan.rationale)
    inf = recommend(view, ["x"], purpose="inference", outcome="out", auxiliaries=["y"])
    assert "out" in inf.plan.target("x").predictors


def test_M04_passive_expression_grammar_closed():
    with pytest.raises(MIRefusal):
        Expr({"var": "a", "extra": 1})
    with pytest.raises(MIRefusal):
        Expr({"fn": "system", "arg": {"var": "a"}})
    with pytest.raises(MIRefusal):
        Expr.var("a") ** Expr.var("b")
    with pytest.raises(MIRefusal):
        Expr.const(float("inf"))
    e = Expr.var("w") / Expr.var("h") ** 2 - 3
    assert e.to_r({"w": "v001", "h": "v002"}) == "((v001 / (v002 ^ 2.0)) - 3.0)"
    assert e.sources() == ["w", "h"]
    assert np.allclose(e.evaluate({"w": np.array([80.0]), "h": np.array([2.0])}), [17.0])


def test_M05_monte_carlo_precision_formula_and_suggestion():
    q = [1.0, 1.2, 0.9, 1.1, 1.05]
    u = [0.04] * 5
    r = monte_carlo_precision(q, u)
    b = np.var(q, ddof=1)
    t = 0.04 + 1.2 * b
    assert r["mc_se"] == pytest.approx(math.sqrt(b / 5), rel=1e-14)
    assert r["relative_mc_se"] == pytest.approx(math.sqrt(b / 5) / math.sqrt(t), rel=1e-14)
    assert r["m_needed"] == math.ceil(b / (0.1 * math.sqrt(t)) ** 2) and r["adequate"] is (r["relative_mc_se"] <= 0.1)
    with pytest.raises(MIRefusal):
        monte_carlo_precision([1.0], [0.1])


def test_M07_every_capability_id_has_reason_and_registry_lookup():
    from statexplore.core.registry import RegistryError, mi_capability

    for cid, cap in MI_CAPABILITIES.items():
        assert cid.startswith("mi.") and cap.reason and cap.kind in ("refusal", "blocking", "warning", "unavailable")
        assert mi_capability(cid) is cap
    with pytest.raises(RegistryError):
        mi_capability("mi.nope")
