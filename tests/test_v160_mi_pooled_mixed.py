"""v1.6.0 workstream I, I04 (PF122 part A): pooled mixed-model fixed effects on the FROZEN two-level completed datasets
of tests/fixtures/v160/PF122_mixed_pool (made once by native mice 2l.lmer / 2l.bin), against the independent native-R
oracle (oracle.R: lme4 per completed dataset + Rubin's rules with infinite complete-data df written out). Tiers
(CONTRACTS.md 0.1, predeclared in the fixture README): CF for pooling algebra on identical fits (|a - o| <= 1e-10
max(1, |o|), log p 1e-8); the per-imputation lme4 fits are the same package call in the same R (REPLAY of the
optimiser), so CF applies to the pooled values too. EXACT for refusal ids."""
from __future__ import annotations

import csv
import math
from pathlib import Path

import pandas as pd
import pytest

from statexplore.analysis.model_builder import guided
from statexplore.core.importers import import_file
from statexplore.core.variables import Role
from statexplore.mi import pooled_mixed as PM
from statexplore.mi import records
from statexplore.mi import routes as R

FX = Path(__file__).parent / "fixtures" / "v160" / "PF122_mixed_pool"
EXP = {r["key"]: float(r["expected"]) for r in csv.DictReader((FX / "expected.csv").open(encoding="utf-8"))}
PLAN_2L = {"targets": [{"name": "x", "method": "2l.lmer", "cluster": "clinic"},
                       {"name": "y", "method": "2l.lmer", "cluster": "clinic", "random": ["x"]},
                       {"name": "b", "method": "2l.bin", "cluster": "clinic"}]}


def _ds(tmp):
    p = tmp / "PF122_data.csv"
    p.write_bytes((FX / "PF122_data.csv").read_bytes())
    ds = import_file(p)
    for v, lab in (("arm", {1: "A", 2: "B", 3: "C"}), ("b", {0: "no", 1: "yes"})):
        ds.set_variable_field(v, "measure", "nominal" if v == "arm" else "binary")
        ds.var(v).value_labels = lab
    for v in ("x", "y", "z"):
        ds.set_variable_field(v, "measure", "continuous")
    ds.set_variable_field("clinic", "role", Role.CLUSTER)
    return ds


def _completed(ds):
    long = pd.read_csv(FX / "PF122_completions.csv")
    out = []
    for i in sorted(long[".imp"].unique()):
        f = long[long[".imp"] == i].drop(columns=[".imp", ".id"]).reset_index(drop=True)
        f.index = ds.raw.index
        out.append(f)
    return out


def _model(kind):
    if kind == "REML":
        return guided("y", predictors=["x", "arm"], groups=[{"group": ["clinic"], "slopes": ["x"]}],
                      family="gaussian", method="REML", inference="z")
    if kind == "ML":
        return guided("y", predictors=["x", "arm"], groups=[{"group": ["clinic"]}], family="gaussian", method="ML",
                      inference="z")
    return guided("b", predictors=["x", "arm"], groups=[{"group": ["clinic"]}], family="binomial", method="ML",
                  inference="z", approximation="laplace", event=1)


@pytest.fixture(scope="module")
def runs(r_worker, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pf122")
    ds = _ds(tmp)
    comp = _completed(ds)
    ident = R.SetIdentity(set_id="PF122-fixed", plan_id="fixture", m_planned=6)
    out = {k: PM.run(r_worker, ds, _model(k), comp, ident, set_plan=PLAN_2L, workdir=tmp / k,
                     contrast_specs=[{"id": "CB", "label": "C - B", "weights": {"arm=C": 1, "arm=B": -1}}]
                     if k == "REML" else ())
           for k in ("REML", "ML", "GLMM")}
    return ds, comp, out


def _name(term):
    return term.replace("=", "")


def _cf(a, o, key):
    a = math.inf if a == "Inf" else float(a)
    assert abs(a - o) <= 1e-10 * max(1.0, abs(o)), (key, a, o)


@pytest.mark.parametrize("kind", ["REML", "ML", "GLMM"])
def test_I04_pooled_fixed_effects_match_native_oracle(runs, kind):
    _ds_, _c, out = runs
    rec = out[kind]
    assert rec["status"] in ("ok", "warning"), rec.get("message")
    assert rec["schema"] == R.RESULT_SCHEMA_V11 and rec["df_com"] == "Inf"
    assert rec["route_id"] == ("MI-R12" if kind != "GLMM" else "MI-R13")
    assert rec["native_crosscheck"].startswith("mice::pool.scalar")
    n = 0
    for t in rec["terms"]:
        nm = _name(t["term"])
        for k in ("qbar", "ubar", "b", "t", "df", "se", "fmi", "ci_low", "ci_high"):
            _cf(t[k], EXP[f"{kind}.{nm}.{k}"], f"{nm}.{k}")
            n += 1
        assert abs(t["log_p"] - EXP[f"{kind}.{nm}.logp"]) <= 1e-8
    assert n >= 36
    arm = next(x for x in rec["term_tests"] if x["term"] == "arm")
    for k in ("F", "df1", "df2"):
        _cf(arm[k], EXP[f"{kind}.D1arm.{k}"], f"D1.{k}")
    assert abs(arm["log_p"] - EXP[f"{kind}.D1arm.logp"]) <= 1e-8


def test_I04_glmm_ratio_scale_and_record_display(runs):
    rec = runs[2]["GLMM"]
    assert rec["ratio_name"] == "odds_ratio"
    t = next(x for x in rec["terms"] if x["term"] == "x")
    assert t["ratio"]["estimate"] == pytest.approx(math.exp(t["qbar"]), rel=1e-14)
    disp = records.display(records.seal(rec))
    assert disp["pooled"]["rows"] and disp["per_imputation"]["rows"]
    assert "large-sample" in disp["provenance"]


def test_I04_custom_contrast_on_mixed_fixed_effects(runs):
    rec = runs[2]["REML"]
    c = rec["custom"]["contrasts"][0]
    b = next(x for x in rec["terms"] if x["term"] == "arm=B")
    cc = next(x for x in rec["terms"] if x["term"] == "arm=C")
    assert c["status"] == "ok" and c["qbar"] == pytest.approx(cc["qbar"] - b["qbar"], abs=1e-12)
    assert c["df_convention"].startswith("Rubin (1987)")


def test_I04_refusals(runs, r_worker, tmp_path):
    ds, comp, _out = runs
    ident = R.SetIdentity(set_id="x", m_planned=6)
    flat = {"targets": [{"name": "y", "method": "pmm"}]}
    rec = PM.run(r_worker, ds, _model("REML"), comp, ident, set_plan=flat, workdir=tmp_path / "a")
    assert rec["status"] == "refused" and rec["capability_id"] == "i04.pool.imputation_design"
    other = {"targets": [{"name": "y", "method": "2l.lmer", "cluster": "arm"}]}
    assert PM.run(r_worker, ds, _model("REML"), comp, ident, set_plan=other,
                  workdir=tmp_path / "b")["capability_id"] == "i04.pool.imputation_design"
    from statexplore.analysis.model_builder import with_options

    aghq = with_options(_model("GLMM"), approximation="aghq")
    assert PM.run(r_worker, ds, aghq, comp, ident, workdir=tmp_path / "c")["capability_id"] == \
        "i04.pool.unsupported_model"
    two = guided("y", predictors=["x"], groups=[{"group": ["clinic"]}, {"group": ["arm"]}], family="gaussian",
                 method="REML", inference="z")
    assert PM.run(r_worker, ds, two, comp, ident, workdir=tmp_path / "d")["capability_id"] == \
        "i04.pool.unsupported_model"
    nomethod = guided("y", predictors=["x"], groups=[{"group": ["clinic"]}], family="gaussian")
    assert PM.run(r_worker, ds, nomethod, comp, ident, workdir=tmp_path / "e")["capability_id"] == \
        "i04.pool.unsupported_model"
    # a completed dataset whose grouping (design) differs from the original: refused, never pooled
    bad = [f.copy() for f in comp]
    bad[2].loc[bad[2].index[0], "clinic"] = 99
    r = PM.run(r_worker, ds, _model("REML"), bad, ident, workdir=tmp_path / "f")
    assert r["status"] == "refused" and r["capability_id"] == "i04.pool.estimand_mismatch"


def _fit(est, conv=()):
    return {"status": "ok", "terms": ["(Intercept)", "v004"], "est": list(est), "V": [[0.04, 0.001], [0.001, 0.01]],
            "rows": ["1", "2"], "n": 2, "levels": {}, "conv": list(conv), "singular": False, "warnings": [],
            "groups": {"v004": ["v004"]}}


@pytest.mark.parametrize("bad, why", [({"status": "failed", "error": "boom"}, "boom"),
                                      (_fit([1.0, 0.5], conv=["Model failed to converge"]), "converge")])
def test_I04_failed_or_nonconverged_fit_in_one_imputation_withholds_pooling(runs, bad, why):
    ds = runs[0]
    fits = [_fit([1.0 + 0.01 * i, 0.5 - 0.01 * i]) for i in range(5)] + [bad]
    rec = PM.assemble(ds, _model("ML"), {"fits": fits}, R.SetIdentity(set_id="x"), 6, 0.95, {"production_key": "x"})
    assert rec["status"] == "refused" and rec["capability_id"] == "i04.pool.failed_fit"
    assert rec["failed_imputations"] == [6] and why in rec["message"] and "terms" not in rec
    assert len(rec["per_imputation"]) == 6                    # every imputation's status is reported


def test_I04_singular_fit_reported_as_warning_and_names_mismatch_refused(runs):
    ds = runs[0]
    fits = [_fit([1.0 + 0.01 * i, 0.5 - 0.01 * i]) for i in range(6)]
    fits[2]["singular"] = True
    rec = PM.assemble(ds, _model("ML"), {"fits": fits}, R.SetIdentity(set_id="x"), 6, 0.95, {"production_key": "x"})
    assert rec["status"] == "warning" and any("Singular" in n for n in rec["notes"])
    fits[4] = dict(fits[4], terms=["(Intercept)", "v005"])
    rec = PM.assemble(ds, _model("ML"), {"fits": fits}, R.SetIdentity(set_id="x"), 6, 0.95, {"production_key": "x"})
    assert rec["capability_id"] == "i04.pool.estimand_mismatch"
