"""v1.7.1 workstream pre (OWN-171-14): ML / MLR results stored by v1.7.0, whose numerics depended on the variables' units.

`fixtures/v171/pre/stored_v170_units.json` holds contracts written by the v1.7.0 SEM code (its files are byte-identical to the
published build) on copies of continuous.csv: a1 x 700 (wrong solution, stored as interpretable), unchanged data, a2 x 10
(right solution, details affected) and an invariance sequence with a1 x 700. The case rows are left out.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from statexplore.analysis.read_time_notices import notices
from statexplore.analysis.sem import report as RP
from statexplore.analysis.sem import stored_notices as SN
from statexplore.analysis.sem import stored_units as SU
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table

DATA = Path(__file__).resolve().parent / "fixtures" / "v171" / "pre" / "stored_v170_units.json"


@pytest.fixture(scope="module")
def stored():
    return json.loads(DATA.read_text(encoding="utf-8"))


def _result(rec, name="sem"):
    r = AnalysisResult(kind=rec["kind"], title="stored", engine=EngineInfo("R", "4"), script="", inputs={},
                       status=Status(rec["status"]), messages=list(rec["messages"]))
    r.values[name] = copy.deepcopy(rec[name])
    return r


def test_PRE_wrong_v170_solution_carries_the_notice_on_every_text_surface(stored):
    from statexplore.gui.sem.results import header_html

    r = _result(stored["x700"])
    c, before = r.values["sem"], json.dumps(r.values, sort_keys=True)
    assert c["fit"]["chisq"] > 450 and c["admissibility"]["interpretable"] is True            # what v1.7.0 said
    text = SN.result_text(r)
    assert "a1 has a standard deviation of about" in text and "Do not report this result" in text
    for shown in (" ".join(notices(r)), RP.narrative(r), RP.explanation(r, "beginner"), header_html(c),
                  SN.table_text(r, Table("Parameter estimates", [], []))):
        assert "refit the model in this version" in shown
    assert json.dumps(r.values, sort_keys=True) == before                                     # record unchanged


def test_PRE_right_v170_solution_is_not_accused(stored):
    assert SN.result_text(_result(stored["x1"])) == "" and notices(_result(stored["x1"])) == []
    assert SN.result_text(_result(stored["x10"])) == ""          # round 2 (R2-3): one SD of 10 changed nothing


@pytest.mark.parametrize("k, said, not_said", [
    ({"a1": 12.0, "a2": 12.0}, "list of modification indices", "residual z values"),
    ({"b2": 0.2}, "residual z values", "list of modification indices")])
def test_PRE_only_the_affected_part_of_a_right_v170_solution_is_named(stored, k, said, not_said):
    r = _result(stored["x1"])
    for p in r.values["sem"]["parameters"]:                      # the same solution in other units (markers a1, b1)
        u = lambda n: k.get({"A": "a1", "B": "b1"}.get(n, n), 1.0)  # noqa: E731
        p["est"] *= {"=~": lambda: u(p["rhs"]) / u(p["lhs"]), "~~": lambda: u(p["lhs"]) * u(p["rhs"]),
                     "~1": lambda: u(p["lhs"])}[p["op"]]()
    text = SN.result_text(r)
    assert said in text and not_said not in text
    assert "estimates, standard errors and fit statistics are not affected" in text and "Do not report" not in text
    assert SN.table_text(r, Table("Modification indices (exploratory)", [], [])) == text
    assert SN.table_text(r, Table("Parameter estimates", [], [])) == ""


def test_PRE_stored_invariance_and_nested_results(stored):
    r = _result(stored["inv_x700"], "sem_invariance")
    assert "a1 has a standard deviation" in SN.result_text(r)
    n = _result({"kind": "sem_nested", "status": "ok", "messages": [], "sem_nested": {
        "state": "computed", "estimator": "ML"}}, "sem_nested")
    assert "does not record the units" in SN.result_text(n)
    n.values["sem_nested"]["numerical_method"] = "x"
    assert SN.result_text(n) == ""


def test_PRE_units_that_cannot_be_read_get_the_general_notice(stored):
    c = copy.deepcopy(stored["x1"]["sem"])
    c["parameters"][3]["est"] = None
    assert "cannot be read from this record" in SN.text(c)
    c = copy.deepcopy(stored["x700"]["sem"])          # the solution hides the unit; the stored data moment does not
    for p in c["parameters"]:
        for name in ("lhs", "rhs"):
            if p[name] == "a1" and p["op"] in ("~~", "~1"):
                p["est"] = p["est"] / 700 ** 2
        if p["op"] == "~~" and "A" in (p["lhs"], p["rhs"]):
            p["est"] = p["est"] / 700 ** 2
    assert "Do not report" in SN.text(c)


def test_PRE_new_and_other_results_get_no_notice(stored):
    c = copy.deepcopy(stored["x700"]["sem"])
    c["numerical_method"] = "observed information ..."
    assert SN.text(c) == ""
    c = copy.deepcopy(stored["x700"]["sem"])
    c["options"]["estimator"] = "WLSMV"
    assert SU.rule(c, None) is None


@pytest.mark.r
def test_PRE_result_of_this_version_has_no_notice(r_session, tmp_path):
    from statexplore.analysis.sem import SemOptions, engine, parse
    from statexplore.core.importers import import_file
    from tests.test_v171_pre_preflight import CFA, frame
    from tests.v170_rlib import need_sem_r

    need_sem_r()
    df = frame()
    df["a1"] *= 700
    df.to_csv(tmp_path / "d.csv", index=False)
    r, _ = engine.fit(r_session, import_file(tmp_path / "d.csv"), parse(CFA, SemOptions(group="group")))
    assert r.values["sem"]["fit"]["chisq"] == pytest.approx(21.446133, abs=1e-5) and SN.result_text(r) == ""
