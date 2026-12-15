"""v1.6.0 workstream I, I08 (PF122): survey-design MI feasibility route (OWN-160-08). Release gate by the predeclared
C5 calibration (refused as mi.route.r14.refused unless PASS); design / imputation-model refusals; and, with the gate
open, the pooled svyglm / svymean values on the FROZEN completions of tests/fixtures/v160/PF122_survey_mi against the
independent native-R oracle (survey per completion + Barnard-Rubin with degf written out, MIcombine cross-check).
Tier CF on identical per-imputation fits."""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
import pytest

from statexplore.core.importers import import_file
from statexplore.mi import routes as R
from statexplore.mi import survey_mi as SM

FX = Path(__file__).parent / "fixtures" / "v160" / "PF122_survey_mi"
EXP = {r["key"]: float(r["expected"]) for r in csv.DictReader((FX / "expected.csv").open(encoding="utf-8"))}
DESIGN = {"weight": "w", "psu": "psu", "strata": "stratum"}
PLAN = {"variables": ["stratum", "psu", "w", "logw", "x", "y"],
        "targets": [{"name": "y", "method": "pmm", "predictors": ["stratum", "psu", "logw", "x"]}]}
ID = R.SetIdentity(set_id="PF122-svy", m_planned=5)


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("svy")
    p = tmp / "survey_data.csv"
    p.write_bytes((FX / "survey_data.csv").read_bytes())
    ds = import_file(p)
    for v in ("stratum", "psu"):
        ds.set_variable_field(v, "measure", "nominal")
        ds.var(v).value_labels = {c: str(int(c)) for c in ds.levels(v)}
    for v in ("w", "logw", "x", "y"):
        ds.set_variable_field(v, "measure", "continuous")
    long = pd.read_csv(FX / "survey_completions.csv")
    frames = []
    for i in sorted(long[".imp"].unique()):
        f = long[long[".imp"] == i].drop(columns=[".imp", ".id"]).reset_index(drop=True)
        f.index = ds.raw.index
        frames.append(f)
    return ds, frames


def test_I08_refused_until_calibration_passes(data, r_worker):
    ds, fr = data
    assert SM.CALIBRATION["survey_feasibility"] in ("NOT_RUN", "FAIL", "PASS")
    if SM.CALIBRATION["survey_feasibility"] != "PASS":
        rec = SM.run(r_worker, ds, DESIGN, "y", ["x"], fr, ID, set_plan=PLAN)
        assert rec["status"] == "refused" and rec["capability_id"] == "mi.route.r14.refused"
        assert "design-based complete-case" in rec["message"]


def test_I08_design_and_imputation_model_refusals(data, r_worker, monkeypatch):
    ds, fr = data
    monkeypatch.setitem(SM.CALIBRATION, "survey_feasibility", "PASS")
    for design, plan, why in (
            ({**DESIGN, "fpc": "x"}, PLAN, "design elements"),
            ({"weight": "w", "psu": "psu"}, PLAN, "all required"),
            ({**DESIGN, "psu": "x"}, PLAN, "categorical"),
            (DESIGN, {**PLAN, "targets": [{"name": "y", "method": "pmm", "predictors": ["x", "logw"]}]}, "omits"),
            (DESIGN, {**PLAN, "targets": [{"name": "y", "method": "pmm", "predictors": ["stratum", "psu", "x"]}]},
             "log(weight)"),
            (DESIGN, {**PLAN, "targets": PLAN["targets"] + [{"name": "w", "method": "pmm", "predictors": ["x"]}]},
             "was imputed"),
            (DESIGN, {**PLAN, "targets": [{"name": "y", "method": "2l.lmer", "cluster": "psu",
                                           "predictors": ["stratum", "logw", "x"]}]}, "two-level")):
        rec = SM.run(r_worker, ds, design, "y", ["x"], fr, ID, set_plan=plan)
        assert rec["capability_id"] == "i08.survey.unsupported_design" and why in rec["message"], (why, rec["message"])


def test_I08_feasibility_pooling_matches_oracle_when_released(data, r_worker, monkeypatch, tmp_path):
    ds, fr = data
    monkeypatch.setitem(SM.CALIBRATION, "survey_feasibility", "PASS")
    rec = SM.run(r_worker, ds, DESIGN, "y", ["x"], fr, ID, set_plan=PLAN, workdir=tmp_path)
    assert rec["status"] == "ok", rec.get("message")
    assert rec["df_com"] == EXP["degf"] and rec["flags"][0]["id"] == "i08.survey.feasibility"
    keys = {0: "b1", 1: "b2", 2: "mean"}
    for j, t in enumerate(rec["terms"]):
        for k, o in (("qbar", "qbar"), ("t", "t"), ("df", "df"), ("ci_low", "lo"), ("ci_high", "hi")):
            want = EXP[f"{keys[j]}.{o}"]
            assert abs(float(t[k]) - want) <= 1e-10 * max(1.0, abs(want)), (keys[j], k, t[k], want)
    assert rec["terms"][1]["qbar"] == pytest.approx(EXP["b2.micombine"], rel=1e-12)
