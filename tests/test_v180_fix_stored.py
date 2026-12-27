"""v1.8.0 work package F, CR-1: results stored by v1.7.1 whose chi-square belongs to the point before the last steps of the fit.

`fixtures/v171/stored_v171/stored_v171_chisq.json` holds contracts written by the unmodified v1.7.1 (make_cr1.py beside it)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from statexplore.analysis.read_time_notices import notices
from statexplore.analysis.sem import report as RP
from statexplore.analysis.sem import stored_notices as SN
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table

DATA = Path(__file__).resolve().parent / "fixtures" / "v171" / "stored_v171" / "stored_v171_chisq.json"
SAID = "The chi-square of this result is slightly too high (shown {}, right {}). Estimates and standard errors are right. Run the model again to correct it."


@pytest.fixture(scope="module")
def stored():
    return json.loads(DATA.read_text(encoding="utf-8"))


def _result(rec):
    r = AnalysisResult(kind=rec["kind"], title="stored", engine=EngineInfo("R", "4"), script="", inputs={},
                       status=Status(rec["status"]), messages=list(rec["messages"]))
    for name in ("sem", "sem_nested", "sem_invariance"):
        if name in rec:
            r.values[name] = copy.deepcopy(rec[name])
    return r


def _measures(rec):
    return rec["sem"]["blocks"]["fit_full"]["measures"]


def test_MA037_affected_v171_record_shows_both_values_and_stays_unchanged(stored):
    from statexplore.gui.sem.results import header_html

    r = _result(stored["cr1"])
    c, before, m = r.values["sem"], json.dumps(r.values, sort_keys=True), _measures(stored["cr1"])
    # the right value is that of the same model with the predictor at zero, which v1.7.1 stored correctly
    right = _measures(stored["right"])["chisq"]
    assert m["chisq"] == pytest.approx(14.455539, abs=1e-6) and right == pytest.approx(14.455035, abs=1e-6)
    text = SAID.format(f"{m['chisq']:,.6f}", f"{right:,.6f}")
    for shown in (SN.result_text(r), " ".join(notices(r)), RP.narrative(r), header_html(c),
                  SN.table_text(r, Table("Model fit", [], [])),
                  SN.table_text(r, Table("Fit statistics (standard / scaled / robust)", [], []))):
        assert text in shown
    assert SN.table_text(r, Table("Parameter estimates", [], [])) == ""
    assert SN.reasons(c) == () and RP.not_interpretable(c) == ()                              # the result stays usable
    assert json.dumps(r.values, sort_keys=True) == before


@pytest.mark.parametrize("kind", ["right", "withheld", "invariance", "nested"])
def test_MA037_other_v171_records_carry_no_notice(kind, stored):
    r = _result(stored[kind])
    assert SN.result_text(r) == "" and notices(r) == []
    if kind == "withheld":                                             # FIX180-1: refused by v1.7.1 itself, with its reason
        assert r.values["sem"]["admissibility"]["interpretable"] is False
    if kind in ("invariance", "nested"):                               # these records cannot tell
        assert "unrestricted.logl" not in json.dumps(r.values)


def test_MA037_rule_limits(stored):
    def text(change=None, **measures):
        rec = copy.deepcopy(stored["cr1"])
        _measures(rec).update(measures)
        if change:
            change(rec["sem"])
        return SN.chisq_before_last_steps(rec["sem"], None)

    m = _measures(stored["cr1"])
    right = 2 * (m["unrestricted.logl"] - m["logl"])
    assert text() and text(chisq=right * (1 + 1.1e-6)) and not text(chisq=right * (1 + 0.9e-6))
    assert not text(chisq=right * (1 - 1e-3))                                                 # only "too high" is this error
    assert not text(**{"unrestricted.logl": None}) and not text(logl=None) and not text(chisq=float("nan"))
    assert not text(lambda c: c["admissibility"].update(interpretable=False))
    assert not text(lambda c: c["options"].update(estimator="WLSMV"))
    # a saturated model: rounding of two large log-likelihoods is no difference
    assert not text(chisq=0.0, logl=-1e6, **{"unrestricted.logl": -1e6 - 1e-9}) and not text(chisq=1e-9, logl=-5.0, **{
        "unrestricted.logl": -5.0})


@pytest.mark.r
def test_MA037_the_same_model_run_again_has_no_notice(r_session, tmp_path):
    from statexplore.analysis.sem import SemOptions, engine, parse
    from statexplore.core.importers import import_file
    from tests.test_v180_fix_sem import ALL_EQUAL, LATENT, two_groups
    from tests.v170_rlib import need_sem_r

    need_sem_r()
    two_groups(0, 1900).to_csv(tmp_path / "d.csv", index=False)
    r, _ = engine.fit(r_session, import_file(tmp_path / "d.csv"), parse(LATENT, SemOptions(
        group="group", missing="fiml", group_equal=ALL_EQUAL)))
    c = r.values["sem"]
    assert c["admissibility"]["interpretable"] and SN.result_text(r) == ""
    assert c["fit"]["chisq"] == pytest.approx(14.455034797, rel=1e-6)
