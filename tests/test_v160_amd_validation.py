"""v1.6.0 workstream V - V02 grouped and time-aware predictive validation of structured candidates.

Oracles (independent of the application, committed before these runs in 702a3ae): tests/v160_amd_oracle.py (the
partition contract re-implemented in numpy; folds_<case>.csv) and PF125 reference.R (native refits on those folds:
lme4 predict(re.form = NA / NULL / ~ (1 | item)), glmer / clmm marginal means by stats::integrate, NB2 closed form,
mmrm x'b). Tiers (fixture README): partitions EXACT; predictions PAR (abs 1e-4 max(1, |o|)); marginal means abs 1e-4.
The conditional routes (GLMM / CLMM / MMRM) are compared with their calibration gate opened in-test (the exactness
comparison is part of their predeclared calibration, CALIBRATION.md)."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statexplore.analysis import long_struct as LS
from statexplore.analysis import model_builder as MB
from statexplore.core.importers import import_file
from statexplore.core.refusals import Refused
from statexplore.discovery import amd16_cv as CV

sys.path.insert(0, str(Path(__file__).parent))
import v160_amd_oracle as O  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "v160" / "PF125_amd_group_time"
REF = json.loads((FIX / "reference_r.json").read_text())


def load(tmp_path, name, ids, ordinal=()):
    p = tmp_path / name
    shutil.copyfile(FIX / name, p)
    ds = import_file(p)
    for c in ds.variables:
        ds.set_variable_field(c, "measure", "ordinal" if c in ordinal else "nominal" if c in ids else "continuous")
    return ds


def quad_model(ds, method="ML"):
    return LS.build(ds, "y", time="time", units="visits", subject="subj", form="quadratic", covariates=["trt", "w"],
                    random="linear", method=method, inference="satterthwaite")


CASES = {   # case -> (csv, ids, ordinal, model factory, ValidationSpec)
    "gauss_cluster": ("long_gauss.csv", {"subj", "trt"}, (), quad_model,
                      CV.ValidationSpec(target="cluster", k=5, seed=125)),
    "gauss_forecast": ("long_gauss.csv", {"subj", "trt"}, (), quad_model,
                       CV.ValidationSpec(target="forecast", origins=(3.0, 4.0))),
    "binary_cluster": ("clustered_binary.csv", {"clinic", "event"}, (),
                       lambda ds: MB.guided("event", predictors=["x"], groups=[{"group": ["clinic"]}],
                                            family="binomial", link="logit", method="ML", inference="z",
                                            approximation="laplace"),
                       CV.ValidationSpec(target="cluster", k=5, seed=125)),
    "ordinal_cluster": ("clustered_ordinal.csv", {"clinic"}, ("grade",),
                        lambda ds: MB.guided("grade", predictors=["x"], groups=[{"group": ["clinic"]}],
                                             family="ordinal", link="logit", method="ML", inference="z",
                                             approximation="laplace"),
                        CV.ValidationSpec(target="cluster", k=5, seed=125)),
    "count_cluster": ("long_count.csv", {"subj", "trt"}, (),
                      lambda ds: MB.guided("count", predictors=["trt", "time"], groups=[{"group": ["subj"]}],
                                           family="nb2", link="log", method="ML", inference="z",
                                           approximation="laplace"),
                      CV.ValidationSpec(target="cluster", k=4, seed=7)),
    "crossed_new_a": ("crossed.csv", {"rater", "item"}, (),
                      lambda ds: MB.parse_formula("y ~ x + (1 | rater) + (1 | item)", set(ds.variables), method="ML",
                                                  inference="satterthwaite", crossed=[("rater", "item")]),
                      CV.ValidationSpec(target="crossed", k=4, seed=125, crossed_a="rater", crossed_b="item",
                                        scenario="new_a")),
    "crossed_new_both": ("crossed.csv", {"rater", "item"}, (),
                         lambda ds: MB.parse_formula("y ~ x + (1 | rater) + (1 | item)", set(ds.variables),
                                                     method="ML", inference="satterthwaite",
                                                     crossed=[("rater", "item")]),
                         CV.ValidationSpec(target="crossed", k=3, seed=125, crossed_a="rater", crossed_b="item",
                                           scenario="new_both")),
    "mmrm_cluster": ("long_gauss.csv", {"subj", "trt"}, (),
                     lambda ds: LS.build(ds, "y", time="time", units="visits", subject="subj", form="linear",
                                         covariates=["trt", "w"], random="none", residual="ar1", method="REML",
                                         inference="satterthwaite"),
                     CV.ValidationSpec(target="cluster", k=5, seed=31)),
}
GATED = {"binary_cluster": "glmm", "count_cluster": "glmm", "ordinal_cluster": "clmm", "mmrm_cluster": "mmrm"}


def _setup(tmp_path, case):
    csv, ids, ordn, mk, v = CASES[case]
    ds = load(tmp_path, csv, ids, ordn)
    return ds, mk(ds), v


# ------------------------------------------------------------------------------------------------ partitions (no R)

@pytest.mark.parametrize("case", sorted(CASES))
def test_V02_partitions_equal_independent_numpy_oracle(tmp_path, case):
    ds, m, v = _setup(tmp_path, case)
    models = [(1, m)]
    u = CV.unit_frame(ds, models, v)
    parts = CV.partitions(u, v)
    ref = O.case_parts(FIX, case)
    assert len(parts) == len(ref)
    for p, o in zip(parts, ref):
        assert p["part"] == o["part"] and p["train"] == o["train"] and p["test"] == o["test"], case   # EXACT
    cov = CV.verify_parts(u, parts, v)
    assert all(c["units_test"] >= 2 and c["units_train"] >= 2 for c in cov)
    f = pd.read_csv(FIX / f"folds_{case}.csv")                      # the committed oracle file, too
    assert sorted(f.loc[(f.part == 1) & (f.role == "test"), "row_id"]) == parts[0]["test"]


def test_V02_leakage_check_detects_a_planted_leak(tmp_path):
    ds, m, v = _setup(tmp_path, "gauss_cluster")
    u = CV.unit_frame(ds, [(1, m)], v)
    parts = CV.partitions(u, v)
    bad = [dict(p) for p in parts]
    bad[0] = dict(bad[0], train=sorted(bad[0]["train"] + bad[0]["test"][:1]))     # one test row leaks into training
    with pytest.raises(Refused) as e:
        CV.verify_parts(u, bad, v)
    assert e.value.rid == "v02.cv.leakage"
    ds, m, v = _setup(tmp_path, "gauss_forecast")
    u = CV.unit_frame(ds, [(1, m)], v)
    parts = CV.partitions(u, v)
    late = int(u.loc[u.time == 5, "row_id"].iloc[0])
    bad = [dict(parts[0], train=sorted(parts[0]["train"] + [late]))]                # a future row in training
    with pytest.raises(Refused) as e:
        CV.verify_parts(u, bad, v)
    assert e.value.rid == "v02.cv.leakage"


def test_V02_refusals_before_any_split(tmp_path):
    ds, m, v = _setup(tmp_path, "gauss_cluster")
    models = [(1, m)]
    for spec, rid in ((CV.ValidationSpec(target="rows"), "v02.cv.leakage"),
                      (CV.ValidationSpec(row_split=True), "v02.cv.leakage"),
                      (CV.ValidationSpec(survey=True), "amd.validation.survey")):
        with pytest.raises(Refused) as e:
            CV.check_config(ds, models, spec)
        assert e.value.rid == rid and e.value.alternative
    v40 = CV.ValidationSpec(target="cluster", k=40, seed=1)                          # 40 subjects: one per fold
    u = CV.unit_frame(ds, models, v40)
    with pytest.raises(Refused) as e:
        CV.verify_parts(u, CV.partitions(u, v40), v40)
    assert e.value.rid == "v02.cv.singleton_folds"
    ds2, mm, _ = _setup(tmp_path, "mmrm_cluster")
    with pytest.raises(Refused) as e:
        CV.check_config(ds2, [(1, mm)], CV.ValidationSpec(target="forecast", origins=(4.0,)))
    assert e.value.rid in ("v02.forecast.unsupported_engine", "v02.validation.mmrm.uncalibrated")


@pytest.mark.parametrize("case,kind", [("binary_cluster", "glmm"), ("ordinal_cluster", "clmm"),
                                       ("mmrm_cluster", "mmrm")])
def test_V02_conditional_routes_gated_by_calibration(tmp_path, monkeypatch, case, kind):
    ds, m, v = _setup(tmp_path, case)
    monkeypatch.setitem(CV.CALIBRATION, kind, dict(CV.CALIBRATION[kind], status="failed"))
    with pytest.raises(Refused) as e:
        CV.check_config(ds, [(1, m)], v)
    assert e.value.rid == f"v02.validation.{kind}.uncalibrated"
    monkeypatch.setitem(CV.CALIBRATION, kind, dict(CV.CALIBRATION[kind], status="passed"))
    CV.check_config(ds, [(1, m)], v)


# ------------------------------------------------------------------------------------------------ predictions (R)

def _ref_preds(case):
    out = {}
    for part in REF[case]:                     # jsonlite data frames: one object per row
        for row in part:
            out[int(row["row_id"])] = (np.array([row[f"p{k}"] for k in (1, 2, 3, 4)]) if "p1" in row
                                       else float(row["pred"]))
    return out


@pytest.mark.r
@pytest.mark.parametrize("case", sorted(CASES))
def test_V02_heldout_predictions_vs_native_refits(r_session, tmp_path, monkeypatch, case):
    ds, m, v = _setup(tmp_path, case)
    if case in GATED:
        monkeypatch.setitem(CV.CALIBRATION, GATED[case], dict(CV.CALIBRATION[GATED[case]], status="passed"))
    res, _ = CV.run_validation(r_session, ds, m, v)
    rec = res.values["validation"]
    assert rec["counts"]["failed"] == 0, rec["failures"]
    ref = _ref_preds(case)
    got = rec["predictions"]
    assert sorted(g["row_id"] for g in got) == sorted(ref)                              # same held-out rows
    worst = 0.0
    for g in got:
        o = ref[g["row_id"]]
        if "probabilities" in g:
            d = float(np.max(np.abs(np.array(g["probabilities"]) - o)))
            assert abs(sum(g["probabilities"]) - 1) < 1e-12
        else:
            d = abs(g["predicted"] - o) / max(1.0, abs(o))
        worst = max(worst, d)
    assert worst <= 1e-4, (case, worst)
    kinds = {g["prediction"] for g in got}
    if case in ("gauss_cluster", "binary_cluster", "ordinal_cluster", "count_cluster", "mmrm_cluster",
                "crossed_new_both"):
        assert kinds == {"marginal"}
    elif case == "gauss_forecast":
        assert kinds == {"conditional"}
    # every training fit used only its training rows
    for p, cov in zip(rec["parts"], rec["coverage"]):
        fit = p["imputations"][0]["fits"][1]
        assert set(fit["rows"]) <= set(CV.partitions(CV.unit_frame(ds, [(1, m)], v), v)[p["part"] - 1]["train"])
    assert {t.name for t in res.tables} >= {"Partition coverage", "Held-out metrics", "Parts", "Limitations"}


@pytest.mark.r
def test_V02_metrics_recomputed_independently(r_session, tmp_path):
    ds, m, v = _setup(tmp_path, "gauss_cluster")
    res, _ = CV.run_validation(r_session, ds, m, v)
    rec = res.values["validation"]
    P = pd.DataFrame(rec["predictions"])
    y = pd.read_csv(FIX / "long_gauss.csv")["y"].to_numpy()
    for met in rec["metrics"]:
        if met["part"] == 0:
            g = P
            base = np.array([next(p["train_mean"] for p in rec["parts"] if p["part"] == k) for k in g["part"]])
        else:
            g = P[P.part == met["part"]]
            tr = O.case_parts(FIX, "gauss_cluster")[met["part"] - 1]["train"]
            base = np.full(len(g), y[np.array(tr) - 1].mean())
        obs = y[g["row_id"].to_numpy() - 1]
        assert np.allclose(obs, g["observed"], rtol=0, atol=0)
        e = obs - g["predicted"].to_numpy()
        assert abs(met["RMSE"] - np.sqrt(np.mean(e ** 2))) <= 1e-12 * met["RMSE"]
        assert abs(met["MAE"] - np.mean(np.abs(e))) <= 1e-12 * met["MAE"]
        r2 = 1 - np.sum(e ** 2) / np.sum((obs - base) ** 2)
        assert abs(met["R2_out_of_sample"] - r2) <= 1e-10


@pytest.mark.r
def test_V02_whole_pipeline_selects_inside_each_training_part(r_session, tmp_path):
    from statexplore.discovery import amd16 as A

    ds = load(tmp_path, "long_gauss.csv", {"subj", "trt"})
    spec = A.SearchSpec(roster="growth", outcome="y", subject="subj", time="time", units="visits",
                        covariates=("trt", "w"), forms=("linear", "quadratic"), random=("intercept", "linear"))
    search, _ = A.run_search(r_session, ds, spec)
    res, _ = CV.run_validation(r_session, ds, search, CV.ValidationSpec(target="cluster", k=5, seed=125,
                                                                         pipeline="pipeline"))
    rec = res.values["validation"]
    assert rec["counts"] == {"planned": 5, "scored": 5, "failed": 0}
    for p in rec["parts"]:
        fits = p["imputations"][0]["fits"]
        assert set(fits) == {1, 2, 3, 4}                                   # every candidate refitted in the part
        aic = {i: f["AIC"] for i, f in fits.items()}
        ll = {i: CV._hexf(f["logLik"]) for i, f in fits.items()}
        for i in fits:                                                    # AIC = -2 logLik + 2 k (CF)
            k = {1: 6, 2: 8, 3: 7, 4: 9}[i]
            assert abs(aic[i] - (-2 * ll[i] + 2 * k)) <= 1e-9 * abs(aic[i])
        assert p["selected"] == min(aic, key=lambda i: (aic[i], i))      # the rule applied to training fits only
    with pytest.raises(Refused) as e:                                     # MI + selection pipeline
        CV.run_validation(r_session, ds, search, CV.ValidationSpec(pipeline="pipeline",
                                                                   mi={"targets": ["w"], "method": "pmm"}))
    assert e.value.rid == "mi.route.r18.refused"


def test_V02_calibration_outcome_is_the_shipped_gate(tmp_path):
    """OWN-160-09: GLMM validation failed its predeclared calibration (CALIBRATION.md; 7.2 MCSE) and ships as the
    typed refusal; CLMM and MMRM passed and are enabled."""
    assert CV.CALIBRATION["glmm"]["status"] == "failed"
    assert CV.CALIBRATION["clmm"]["status"] == "passed" and CV.CALIBRATION["mmrm"]["status"] == "passed"
    for case in ("binary_cluster", "count_cluster"):
        ds, m, v = _setup(tmp_path, case)
        with pytest.raises(Refused) as e:
            CV.check_config(ds, [(1, m)], v)
        assert e.value.rid == "v02.validation.glmm.uncalibrated" and "7.2 MCSE" in e.value.detail
    for case in ("ordinal_cluster", "mmrm_cluster"):
        ds, m, v = _setup(tmp_path, case)
        CV.check_config(ds, [(1, m)], v)
    ds, m, _ = _setup(tmp_path, "ordinal_cluster")        # calibrated for new clusters only
    with pytest.raises(Refused) as e:
        CV.check_config(ds, [(1, m)], CV.ValidationSpec(target="forecast", origins=(1.0,)))
    assert e.value.rid == "v02.validation.clmm.uncalibrated" and "cluster" in e.value.detail
