"""Every refusal id of the meta-analysis is reachable: a direct test for the ids that no other test of v1.8.0 names (no R), and a guard
that a new id does not stay without a test."""
from __future__ import annotations

import math
from pathlib import Path
from types import SimpleNamespace

import pytest
from tests.test_v180_meta_check import BASE, ROLES, ds, ids, syn

from statexplore.analysis.meta import check as CK
from statexplore.analysis.meta import engine as E
from statexplore.analysis.meta import state as S
from statexplore.analysis.meta.model import Decision
from statexplore.analysis.meta.refusals import MetaRefused, definitions
from statexplore.core.schema import AnalysisResult, EngineInfo

GEN = ("study", "yi", "se")
G3 = [["S1", 0.1, 0.1], ["S2", 0.3, 0.2], ["S3", 0.2, 0.1]]


def gen(cols=GEN, **kw):
    return syn(cols, kind="generic", measure="GEN", leave_one_out=False, **kw)


def refused(fn) -> MetaRefused:
    with pytest.raises(MetaRefused) as e:
        fn()
    return e.value


def test_mapping_is_refused_by_name(tmp_path):
    d = ds(tmp_path, BASE)
    e = refused(lambda: CK.run(d, syn(ROLES[:-1])))
    assert e.rid == "meta.map.missing" and e.facts["roles"] == ["total_c"]
    e = refused(lambda: CK.run(d, syn().with_(columns={**syn().columns, "total_c": "gone"})))
    assert e.rid == "meta.map.unknown" and e.facts["columns"] == ["gone"]


def test_one_row_per_participant_is_noticed_and_can_be_confirmed(tmp_path):
    d = ds(tmp_path, [[f"P{i}", i % 2, 1, 0, 1] for i in range(24)])
    assert "meta.map.participants" in ids(CK.run(d, syn()))
    assert "meta.map.participants" not in ids(CK.run(d, syn(rows_are_studies=True)))


def test_adjusted_design_is_a_note_for_published_effects(tmp_path):
    d = ds(tmp_path, [[*r, x] for r, x in zip(G3, ("cluster, adjusted", "parallel", "parallel"))], (*GEN, "design"))
    ck = CK.run(d, gen((*GEN, "design")))
    assert "meta.dep.adjusted" in ids(ck, "note") and not ck.blocked and ck.k == 3


def test_studies_without_information_do_not_contribute(tmp_path):
    rows = [*BASE, ["none", 0, 20, 0, 21], ["every", 20, 20, 21, 21]]
    ck = CK.run(ds(tmp_path, rows), syn(measure="OR"))
    assert {r.label: r.reason_id for r in ck.rows if r.state == CK.NO_CONTRIBUTION} == {"none": "meta.sparse.double_zero", "every": "meta.sparse.double_all"}
    assert ck.k == 3 and not ck.blocked


def test_one_study_is_a_note_and_too_many_rows_are_refused(tmp_path):
    assert "meta.fit.one_study" in ids(CK.run(ds(tmp_path, G3[:1], GEN), gen()), "note")
    d = ds(tmp_path, [[f"S{i}", 0.1, 0.1] for i in range(10001)], GEN, "many.csv")
    assert refused(lambda: CK.run(d, gen())).rid == "meta.fit.import_limit"


def test_moderator_findings(tmp_path):
    cols = (*GEN, "moderator")

    def plan(values, base=G3, roles=cols, make=gen, **kw):
        return CK.run(ds(tmp_path, [[*r, v] for r, v in zip(base, values)], roles, "m.csv"), make(roles, moderator_type="subgroup", **kw))
    assert "meta.mod.one_level" in [i.rid for i in plan(["a"] * 3).moderator.withheld]
    ck = plan(["Acute", "acute", "Acute"])
    assert "meta.mod.similar" in ids(ck, "note") and ck.moderator.groups == ("Acute", "acute")
    ck = plan(["a", "b", "a"], BASE, (*ROLES, "moderator"), syn, model="mh")
    assert "meta.mod.mh" in [i.rid for i in ck.moderator.withheld] and not ck.blocked


def _answer(tmp_path, **change):
    """What the program makes of an answer from R that is right except for `change`."""
    d, s = ds(tmp_path, G3, GEN), gen(model="common")
    ck = CK.run(d, s)
    w = [1 / r.vi for r in ck.included]
    raw = {"rows": [1, 2, 3], "yi": [r.yi for r in ck.included], "vi": [r.vi for r in ck.included],
           "main": {"b": 0.2, "se": 0.1, "lb": 0.0, "ub": 0.4, "stat": 2.0, "p": 0.05, "log10p": -1.3, "k": 3, "tau2": 0.0, "weights": [x / math.fsum(w) for x in w]}}
    raw.update({k: v for k, v in change.items() if k != "main"})
    raw["main"].update(change.get("main", {}))
    r = AnalysisResult(kind="meta_analysis", title="t", engine=EngineInfo("R", "x"), script="", inputs={})
    c = r.values["meta"] = E.contract_base(d, ck)
    E.read_answer(r, c, ck, raw)
    return c


@pytest.mark.parametrize("change,rid,detail", [
    ({"yi": [0.1, 0.3, 0.2001]}, "meta.fit.mismatch", ""), ({"rows": [1, 3, 2]}, "meta.fit.mismatch", ""),
    ({"main": {"k": 2}}, "meta.fit.mismatch", "number of studies"), ({"main": {"weights": [0.5, 0.25, 0.25]}}, "meta.fit.mismatch", "study weights"),
    ({"main": {"gain": 0.01}}, "meta.fit.not_highest", "higher by 0.01")])
def test_a_wrong_answer_of_the_engine_is_withheld(tmp_path, change, rid, detail):
    c = _answer(tmp_path, **change)
    assert c["state"] == "withheld" and c["refusal"]["id"] == rid and detail in c["refusal"]["detail"]


def test_results_of_other_data_or_an_older_definition(tmp_path):
    d, s = ds(tmp_path, G3, GEN), gen()

    def result(definition, data):
        r = AnalysisResult(kind="meta_analysis", title="t", engine=EngineInfo("R", "x"), script="", inputs={})
        r.values["meta"] = {**E.contract_base(data, CK.run(data, definition)), "state": "fitted"}
        return r
    slot, other = S.MetaSlot(s), ds(tmp_path, [["X", 0.9, 0.1], *G3[1:]], GEN, "o.csv")
    assert refused(lambda: S.contract(SimpleNamespace(values={}))).rid == "meta.state.mismatch"
    for r, data in ((result(s.with_(level=0.9), d), d), (result(s, other), d)):
        assert refused(lambda r=r, data=data: slot.record_fit(r, data)).rid == "meta.state.mismatch" and slot.fitted is None
    r, project = result(s, d), SimpleNamespace(meta=S.MetaStore([slot]), dataset=d)
    assert slot.record_fit(r, d)
    S.export_guard(project, [r])
    slot.set(s.with_(decisions=(Decision(1, "exclude", "later"),)))
    assert refused(lambda: S.export_guard(project, [r])).rid == "meta.state.stale"


def test_every_refusal_id_is_named_by_a_test():
    text = "".join(p.read_text(encoding="utf-8") for p in Path(__file__).parent.glob("test_v180_meta*.py"))
    assert sorted(i for i in definitions() if i not in text) == []
