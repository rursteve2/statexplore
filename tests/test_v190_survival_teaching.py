"""v1.9.0 teaching of the time-to-event analyses: dataset, worked examples and lesson numbers equal the independent
reference (tests/fixtures/v190/survival: numpy and scipy, without R), and no lesson still says that the methods are missing."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import pytest

from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import datasets_surv as DS
from statexplore.teaching_library import examples_surv as XS
from statexplore.teaching_library import load, search

FIX = Path(__file__).parent / "fixtures" / "v190"
REF = json.loads((FIX / "survival" / "expected.json").read_text(encoding="utf-8"))
SPEC = D.DATASETS["ds.restraint_admissions"]


def test_dataset_is_pinned_and_equals_the_reference_table():
    assert SPEC.csv_text().encode() == (FIX / "teach" / "ds.restraint_admissions.csv").read_bytes()
    f, c = SPEC.frame(), pd.read_csv(FIX / "survival" / "cohort.csv")
    assert f["id"].tolist() == c["id"].tolist() and f["day"].tolist() == c["day"].tolist()
    assert f["age"].tolist() == c["age"].tolist() and f["unit"].tolist() == c["unit"].tolist()
    assert [DS.STATUS.index(x) for x in f["ending"]] == c["status"].tolist()
    assert [DS.ADMISSION.index(x) for x in f["admission"]] == c["group"].tolist()


def test_example_values_equal_the_reference():
    km, lr = REF["kaplan_meier"]["cohort"], REF["logrank"]["cohort_group"]
    aj = [REF["aalen_johansen"]["cohort"][g][-1]["cause_1"] for g in ("group_0", "group_1")]
    cox = REF["cox"]["cohort_group_age_unit__efron"]["coefficients"]
    ph = REF["proportional_hazards"]["cohort_group_age_unit__efron"]["tests"]["km"]["per_term"]["group"]["p"]
    a, b = km["group_0"], km["group_1"]
    assert {k: v for k, v in XS.EXPECTED.items() if k < "ex.S04"} == {
        "ex.S01": {"median_elective": a["median"], "median_emergency": b["median"], "median_emergency_low": b["median_lower"],
                   "median_emergency_high": b["median_upper"], "s30_elective": a["table"][-1]["survival"],
                   "s30_emergency": b["table"][-1]["survival"], "chi2": lr["chi_square"], "p": lr["p"]},
        "ex.S02": {"cif_elective": aj[0]["cif"], "cif_elective_low": aj[0]["lower_loglog"], "cif_elective_high": aj[0]["upper_loglog"],
                   "cif_emergency": aj[1]["cif"], "cif_emergency_low": aj[1]["lower_loglog"],
                   "cif_emergency_high": aj[1]["upper_loglog"], "one_minus_km_emergency": aj[1]["one_minus_km"]},
        "ex.S03": {"b": cox["group"]["coef"], "se": cox["group"]["se"], "p": cox["group"]["p"], "hr": cox["group"]["hazard_ratio"],
                   "hr_low": cox["group"]["hr_lower"], "hr_high": cox["group"]["hr_upper"], "hr_age": cox["age"]["hazard_ratio"],
                   "ph_p": ph}}


def test_extension_examples_and_datasets_equal_their_reference():
    ref = json.loads((FIX / "extensions" / "expected.json").read_text(encoding="utf-8"))
    for name in ("ds.falls_start_stop", "ds.readmission_times"):
        assert D.DATASETS[name].csv_text().encode() == (FIX / "teach" / f"{name}.csv").read_bytes()
    a, b = D.DATASETS["ds.falls_start_stop"].frame(), pd.read_csv(FIX / "extensions" / "startstop.csv")
    assert a[["id", "start", "stop", "age", "site"]].equals(b[["id", "start", "stop", "age", "site"]])
    assert (a["ending"] == "Fall").astype(int).tolist() == b["event"].tolist() and (a["programme"] == "Started").astype(int).tolist() == b["treated"].tolist()
    a, b = D.DATASETS["ds.readmission_times"].frame(), pd.read_csv(FIX / "extensions" / "aft.csv")
    assert a["days"].tolist() == b["time"].tolist() and a["age"].tolist() == b["age"].tolist()
    assert (a["ending"] == "Readmitted").astype(int).tolist() == b["event"].tolist() and (a["programme"] == "Programme").astype(int).tolist() == b["group"].tolist()
    fg = ref["fine_gray"]["models"]["cohort_group_age_unit__breslow"]["coefficients"]["group"]
    ss = ref["start_stop"]["models"]["treated_age_strata_site__efron"]["coefficients"]
    w = ref["aft"]["aft_csv"]["weibull"]
    t = w["coefficients"]["group"]
    assert {k: v for k, v in XS.EXPECTED.items() if k >= "ex.S04"} == {
        "ex.S04": {"shr": fg["subdistribution_hazard_ratio"], "low": fg["shr_lower"], "high": fg["shr_upper"], "p": fg["p"]},
        "ex.S05": {"hr": ss["treated"]["hazard_ratio"], "low": ss["treated"]["hr_lower"], "high": ss["treated"]["hr_upper"],
                   "p": ss["treated"]["p"], "hr_age": ss["age"]["hazard_ratio"]},
        "ex.S06": {"tr": t["time_ratio"], "low": t["tr_lower"], "high": t["tr_upper"], "shape": w["shape"]["value"],
                   "hr": w["proportional_hazards_form"]["group"]["hazard_ratio"], "aic": w["aic"]}}


def test_lesson_numbers_equal_the_reference():
    lib = load()
    v = {i: lib.lesson(f"method.S0{i}")["numeric_example"]["values"] for i in (1, 2, 3)}
    day4 = REF["kaplan_meier"]["admissions"]["overall"]["table"][3]
    assert day4["time"] == 4 and (v[1]["s4"], v[1]["s4_low"], v[1]["s4_high"]) == (day4["survival"], day4["lower"], day4["upper"])
    assert v[1]["chi2"] == REF["logrank"]["ties_group"]["chi_square"]
    last = REF["aalen_johansen"]["admissions"]["overall"][-1]
    assert (v[2]["cif"], v[2]["other"], v[2]["free"]) == (last["cause_1"]["cif"], last["cause_2"]["cif"], last["event_free"])
    assert v[2]["km"] == last["cause_1"]["one_minus_km"]
    assert v[3]["b"] == REF["cox"]["ties_group__efron"]["coefficients"]["group"]["coef"]
    assert v[3]["b_breslow"] == REF["cox"]["ties_group__breslow"]["coefficients"]["group"]["coef"]


@pytest.mark.parametrize("query,lid", [("kaplan meier", "method.S01"), ("log-rank", "method.S01"), ("competing risks", "method.S02"),
                                       ("hazard ratio", "method.S03"), ("cox regression", "method.S03"),
                                       ("fine gray", "method.S04"), ("time-varying covariates", "method.S05"), ("time ratio", "method.S06")])
def test_search_finds_the_lesson(query, lid):
    assert ("lesson", lid) in search(query)[:3]


def test_nothing_still_says_that_survival_analysis_is_missing():
    lib = load()
    stale = re.compile(r"(surviv|kaplan|time-to-event)[^.]{0,80}not (available )?in StatExplore 1\.5", re.I)
    for name, x in [*lib.lessons.items(), *((g["term"], g) for g in lib.glossary)]:
        m = stale.search(json.dumps(x, ensure_ascii=False))
        assert not m, (name, m.group(0))
    u = lib.lesson("unsupported.survival")
    assert u["version"] == 2 and u["status"] == "generic" and u["routes"] == []
