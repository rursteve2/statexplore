"""v1.8.1: the two findings of the independent audit of 1.8.0 (A180-01 shared study arms, A180-02 decimals of published limits).

`test_audit_*` are the proposed tests of the auditor with the auditor's files (tests/fixtures/v181/audit), unchanged in what they
demand; every refusal is also checked for its reason. All three refusal cases fail on the program of 1.8.0."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from statexplore.analysis.meta import check as CK
from statexplore.analysis.meta import engine as E
from statexplore.analysis.meta.model import Decision, LocalArm, Synthesis
from statexplore.analysis.meta.refusals import MetaRefused
from statexplore.analysis.meta.state import MetaSlot, MetaStore, export_guard, result_status
from statexplore.core import cell_decimals as CD
from statexplore.core.identity import content_id
from statexplore.core.importers import import_file
from statexplore.core.project import Project
from tests.test_v180_meta_engine import session  # noqa: F401

AUDIT = Path(__file__).parent / "fixtures" / "v181" / "audit"
CELLS = ("study", "event_t", "total_t", "event_c", "total_c")
CI = ("study", "yi", "ci_low", "ci_high")


class NoR:
    def run(self, *a, **k):
        raise AssertionError("R was started")


def binary(*extra, **kw):
    return Synthesis(**{"columns": {c: c for c in (*CELLS, *extra)}, "direction_confirmed": True, **kw})


def interval(**kw):
    return Synthesis(**{"kind": "generic", "measure": "GEN", "scale": "difference", "uncertainty": "ci", "ci_normal_confirmed": True,
                        "columns": {c: c for c in CI}, "direction_confirmed": True, **kw})


def text(tmp_path, body, name="t.csv"):
    (tmp_path / name).write_text(body, encoding="utf-8")
    return import_file(tmp_path / name)


def arms(tmp_path, pairs, name="arms.csv"):
    """One row per (intervention arm, comparison arm); the numbers of the auditor."""
    n = [(5, 50, 8, 52), (8, 52, 9, 61), (3, 40, 6, 41), (7, 60, 9, 61)]
    rows = "".join(f"S{i + 1},{','.join(map(str, n[i % 4]))},{t},{c}\n" for i, (t, c) in enumerate(pairs))
    return text(tmp_path, ",".join((*CELLS, "arm_t", "arm_c")) + "\n" + rows, name)


def blocks(ck):
    return [i.rid for i in ck.blockers()]


def refused(ds, syn):
    """The run ends before R and gives no estimate."""
    res, _ = E.fit(NoR(), ds, syn)
    c = res.values["meta"]
    assert c["state"] == "refused" and c["main"] is None and c["single"] is None
    return c["refusal"]["id"]


# ---- the auditor's tests ----------------------------------------------------------------------------------------------

def audit_case(name, precision=None):
    path = AUDIT / f"{name}.csv"
    roles = path.read_text().splitlines()[0].split(",")
    syn = interval(ci_decimals=precision) if "yi" in roles else binary("arm_t", "arm_c")
    return CK.run(import_file(path), syn), import_file(path), syn


@pytest.mark.parametrize("case,rid", [("A180-01_cross_role", "meta.dep.arm"), ("A180-01_same_row", "meta.dep.same_arm"),
                                      ("A180-02_precision", "meta.row.ci_asymmetric")])
def test_audit_hold_unresolved(case, rid):
    ck, ds, syn = audit_case(case)
    assert ck.blocked and blocks(ck) == [rid] and refused(ds, syn) == rid


def test_audit_two_decimal_override():
    assert blocks(audit_case("A180-02_precision", 2)[0]) == ["meta.row.ci_asymmetric"]


@pytest.mark.parametrize("case,k", [("independent", 3), ("centered", 2)])
def test_audit_valid_inputs(case, k):
    ck = audit_case(case)[0]
    assert not ck.blocked and ck.k == k


# ---- A180-01: one group of participants enters once --------------------------------------------------------------------

@pytest.mark.parametrize("pairs,rid,rows", [
    ([("A", "B"), ("B", "D"), ("E", "F")], "meta.dep.arm", (1, 2)),                # comparison, then intervention
    ([("B", "A"), ("D", "B"), ("E", "F")], "meta.dep.arm", (1, 2)),                # the other way round
    ([("A", "arm 7"), ("  ARM   7 ", "D"), ("E", "F")], "meta.dep.arm", (1, 2)),   # capital letters and spaces
    ([("A", "7"), ("7", "D"), ("E", "F")], "meta.dep.arm", (1, 2)),                # one column of numbers, one of text
    ([("A", "B"), ("C", "B"), ("E", "F")], "meta.dep.control", (1, 2)),            # the shared control of 1.8.0
    ([("A", "B"), ("A", "D"), ("E", "F")], "meta.dep.control", (1, 2)),            # the shared intervention of 1.8.0
    ([("A", "B"), ("D", " d"), ("E", "F")], "meta.dep.same_arm", (2,)),
    ([("A", "B"), ("B", "C"), ("C", "B")], "meta.dep.arm", (1, 2, 3))])
def test_a_group_used_twice_is_held(tmp_path, pairs, rid, rows):
    ds, syn = arms(tmp_path, pairs), binary("arm_t", "arm_c")
    ck = CK.run(ds, syn)
    hit = next(i for i in ck.blockers() if i.rid == rid)
    assert hit.rows == rows and all(ck.rows[r - 1].state == CK.HELD for r in rows)
    assert refused(ds, syn).startswith("meta.dep.")
    assert not CK.run(ds, syn.with_(swap_arms=True)).k == len(pairs)               # reversing the comparison hides nothing


def test_the_message_names_group_rows_and_sides(tmp_path):
    ck = CK.run(arms(tmp_path, [("A", "B"), ("B", "D"), ("E", "F")]), binary("arm_t", "arm_c"))
    assert ck.blockers()[0].detail == "B in S1 (row 1, comparison), S2 (row 2, intervention)"
    assert "key" not in ck.blockers()[0].to_dict()


@pytest.mark.parametrize("pairs", [[("A", "B"), ("C", "D"), ("E", "F")], [("", ""), ("", ""), ("", "")], [("A", ""), ("", "B"), (" ", " ")]])
def test_separate_groups_and_blank_ids_stay(tmp_path, pairs):
    ck = CK.run(arms(tmp_path, pairs), binary("arm_t", "arm_c"))
    assert not ck.blocked and ck.k == 3


def test_one_mapped_arm_column_is_enough_to_find_its_own_reuse(tmp_path):
    ds = arms(tmp_path, [("A", "B"), ("B", "D"), ("E", "F")])
    ck = CK.run(ds, binary("arm_c"))
    assert not ck.blocked and [i.rid for i in ck.issues] == ["meta.dep.arm_one_side"]     # said, because nothing can be compared


def test_an_excluded_row_frees_the_group_and_its_reason_is_kept(tmp_path):
    ds, syn = arms(tmp_path, [("A", "B"), ("B", "D"), ("E", "F")]), binary("arm_t", "arm_c")
    ck = CK.run(ds, syn.with_(decisions=(Decision(2, "exclude", "same participants as S1", label="S2"),)))
    assert not ck.blocked and ck.k == 2 and ck.rows[1].reason == "same participants as S1"


def test_a_local_label_needs_a_reason_and_covers_only_that_name(tmp_path):
    ds, syn = arms(tmp_path, [("A", "Usual care"), ("usual  care", "D"), ("D", "F")]), binary("arm_t", "arm_c")
    assert blocks(CK.run(ds, syn)) == ["meta.dep.arm"] * 2                         # ambiguous: never presumed to be local
    said = syn.with_(local_arms=(LocalArm("usual care", "each trial recruited its own patients", ("S1", "S2")),))
    assert [i.key for i in CK.run(ds, said).blockers()] == ["d"]
    both = said.with_(local_arms=(*said.local_arms, LocalArm("d", "two different drugs", ("S2", "S3"))))
    assert not CK.run(ds, both).blocked and both.model_hash() != said.model_hash() != syn.model_hash()
    with pytest.raises(MetaRefused):
        syn.with_(local_arms=(LocalArm("usual care", " ", ("S1",)),))
    same = arms(tmp_path, [("usual care", "usual care"), ("C", "D")], "same.csv")   # inside one row a label is one group
    assert blocks(CK.run(same, said)) == ["meta.dep.same_arm"]
    more = arms(tmp_path, [("A", "Usual care"), ("usual  care", "D"), ("X", "F"), ("Usual care", "Y")], "more.csv")
    assert blocks(CK.run(more, said)) == ["meta.dep.arm"]                            # a study that the statement does not name


@pytest.mark.parametrize("a,b", [("caf\u00e9", "cafe\u0301"), ("B", "\uff22"), ("B1", "B\u200b1"), ("B-1", "B\u20111"), ("B 1", "b\u00a01")])
def test_one_name_stored_in_two_ways_is_one_group(tmp_path, a, b):
    assert blocks(CK.run(arms(tmp_path, [("A", a), (b, "D")]), binary("arm_t", "arm_c"))) == ["meta.dep.arm"]


def test_names_that_differ_only_in_zeros_get_a_note(tmp_path):
    ck = CK.run(arms(tmp_path, [("A", "01"), ("1", "D")]), binary("arm_t", "arm_c"))
    assert not ck.blocked and [(i.rid, i.rows) for i in ck.issues] == [("meta.dep.arm_similar", (1, 2))]


def test_coded_arms_are_compared_by_their_labels(tmp_path):
    """An SPSS file: code 1 is another group in each column."""
    import pyreadstat

    df = pd.DataFrame([["S1", 5, 50, 8, 52, 1, 1], ["S2", 8, 52, 9, 61, 2, 2]], columns=[*CELLS, "arm_t", "arm_c"])
    pyreadstat.write_sav(df, str(tmp_path / "a.sav"), variable_value_labels={
        "arm_t": {1: "Drug A", 2: "Drug B"}, "arm_c": {1: "Placebo X", 2: "Drug A"}})
    ds = import_file(tmp_path / "a.sav")
    ck = CK.run(ds, binary("arm_t", "arm_c"))
    assert blocks(ck) == ["meta.dep.arm"] and ck.blockers()[0].detail.startswith("Drug A in S1")


def test_the_sides_are_named_as_analysed(tmp_path):
    ck = CK.run(arms(tmp_path, [("A", "B"), ("B", "D")]), binary("arm_t", "arm_c", swap_arms=True))
    assert ck.blockers()[0].detail == "B in S1 (row 1, intervention), S2 (row 2, comparison)"


# ---- A180-02: decimals of the published interval ------------------------------------------------------------------------

@pytest.mark.parametrize("token,d", [("2.00", 2), ("2", 0), ("2.", 0), (".50", 2), ("-0.10", 2), (" 3.0 ", 1), ("2.00e0", 2), ("1.5E-3", 4),
                                     ("1.50e1", 1), ("15e2", 0), ("+7.000", 3), ("NR", -1), ("inf", -1), ("0e-999999", 400)])
def test_decimals_of_a_number_text(token, d):
    assert CD.count(pd.Series([token, None])) == [d, None]


BODY = "study,yi,ci_low,ci_high\nA,{}\nB,3.00,2.00,4.00\n"


@pytest.mark.parametrize("row,rid", [
    ("2.00,1.00,4.00", "meta.row.ci_asymmetric"), ("2.00e0,1.00e0,4.00e0", "meta.row.ci_asymmetric"),
    ("20.0e-1,10.0e-1,40.0e-1", "meta.row.ci_asymmetric"),
    ("2,1.00,4", "meta.row.ci_precision"),                  # different decimals in one row: were zeros left out?
    ("2,1.1,3.5", "meta.row.ci_precision"), ("2.3,1.10,3.50", None), ("9,1.10,3.50", "meta.row.ci_order"),
    ("2,1,4", None),                                        # written without decimals: rounding explains the distance
    ("2.51,1.00,4.00", None), ("2.52,1.00,4.00", "meta.row.ci_asymmetric"), ("2.50,1.00,4.00", None)])
def test_numbers_of_a_csv_keep_their_written_decimals(tmp_path, row, rid):
    ck = CK.run(text(tmp_path, BODY.format(row)), interval())
    assert (ck.rows[0].reason_id or None) == rid and ck.rows[1].state == CK.INCLUDED and ck.rows[0].digits_from == "data"


def test_text_columns_and_ratios_follow_the_same_rule(tmp_path):
    for note in ("B,3.00,2.00,4.00\n", "B,3.00,2.00,4.00\nC,NR,NR,NR\n"):             # the second file has text columns
        ds = text(tmp_path, "study,yi,ci_low,ci_high\nA,2.00,1.00,4.00\n" + note)
        assert CK.run(ds, interval()).rows[0].reason_id == "meta.row.ci_asymmetric"
        assert CK.run(ds, interval(scale="ratio")).rows[0].state == CK.INCLUDED       # exactly centered on the log scale
    ds = text(tmp_path, "study,yi,ci_low,ci_high\nA,2.0,1.0,5.0\nB,3.00,2.00,4.50\n")
    assert CK.run(ds, interval(scale="ratio")).rows[0].reason_id == "meta.row.ci_asymmetric"


def excel(tmp_path, rows, name="t.xlsx"):
    pd.DataFrame(rows, columns=list(CI)).to_excel(tmp_path / name, index=False)
    return import_file(tmp_path / name)


def test_excel_numbers_need_a_confirmation_only_when_it_matters(tmp_path):
    ds, syn = excel(tmp_path, [["A", 2.0, 1.0, 4.0], ["B", 3.0, 2.0, 4.0]]), interval()
    ck = CK.run(ds, syn)
    assert blocks(ck) == ["meta.row.ci_precision"] and refused(ds, syn) == "meta.row.ci_precision"
    assert ck.blockers()[0].detail == "0 decimals visible in the entered numbers"
    assert ck.rows[1].state == CK.INCLUDED and ck.rows[1].digits_from == "assumed"     # centered: decimals do not matter
    assert blocks(CK.run(ds, syn.with_(ci_decimals=2))) == ["meta.row.ci_asymmetric"]
    for kw, said in (({"ci_decimals": 0}, "stated"), ({"ci_decimals_confirmed": True}, "confirmed")):
        ck = CK.run(ds, syn.with_(**kw))
        assert not ck.blocked and {r.digits_from for r in ck.rows} == {said}
    # a rounded interval stays usable after the confirmation; an impossible one is refused in any case
    ds = excel(tmp_path, [["A", 1.23, 0.98, 1.47], ["B", 3.0, 2.0, 4.0], ["C", 1.3, 0.98, 1.47]], "r.xlsx")
    assert [r.reason_id for r in CK.run(ds, syn).rows] == ["meta.row.ci_precision", "", "meta.row.ci_asymmetric"]
    assert CK.run(ds, syn.with_(ci_decimals_confirmed=True)).rows[0].state == CK.INCLUDED


def test_stated_decimals_never_hide_visible_ones(tmp_path):
    ds = text(tmp_path, BODY.format("2.00,1.00,4.00"))
    assert blocks(CK.run(ds, interval(ci_decimals=0))) == ["meta.row.ci_asymmetric"]
    ds = excel(tmp_path, [["A", 2.0, 1.0, 4.0], ["B", 1.95, 1.02, 3.05], ["C", 3.0, 2.0, 4.0]], "two.xlsx")
    assert [r.reason_id for r in CK.run(ds, interval(ci_decimals=0)).rows] == ["", "meta.row.ci_asymmetric", ""]


def test_different_decimals_in_one_row_can_be_confirmed(tmp_path):
    for note in ("", "C,NR,NR,NR\n"):
        ds = text(tmp_path, BODY.format("2,1.1,3.5") + note)
        assert CK.run(ds, interval()).rows[0].reason_id == "meta.row.ci_precision"
        r = CK.run(ds, interval(ci_decimals_confirmed=True)).rows[0]
        assert r.state == CK.INCLUDED and r.digits == {"yi": 0, "ci_low": 1, "ci_high": 1}


def test_excel_texts_count_as_written_and_numbers_beside_them_do_not(tmp_path):
    ds = excel(tmp_path, [["A", "2.00", "1.00", "4.00"], ["B", "3.00", "2.00", "4.00"]])
    assert CK.run(ds, interval()).rows[0].reason_id == "meta.row.ci_asymmetric"
    ds = excel(tmp_path, [["A", 2, 1, 4], ["B", "NR", "NR", "NR"], ["C", "3.00", "2.00", "4.00"]], "mixed.xlsx")
    ck = CK.run(ds, interval())
    assert ck.rows[0].reason_id == "meta.row.ci_precision" and ck.rows[2].digits_from == "data"
    ds.source.options.pop(CD.KEY)                                                       # saved by 1.8.0, or a large table
    ck = CK.run(ds, interval())
    assert ck.rows[0].reason_id == "meta.row.ci_precision" and ck.rows[2].digits_from == "assumed"


def test_the_record_does_not_survive_other_values_or_damage(tmp_path):
    ds = text(tmp_path, BODY.format("2.00,1.00,4.00"))
    assert CD.of(ds, "yi") == [2, 2] and CD.of(ds, "study") is None and CD.of(ds, "nothing") is None
    new = ds.raw.copy()
    new["yi"] = [2.5, 3.0]
    ds.raw = new
    assert CD.of(ds, "yi") is None and CD.of(ds, "ci_low") == [2, 2]
    for bad in ([2], "2", [2, "2"], [2, -5], None):
        ds.source.options[CD.KEY]["ci_low"]["d"] = bad
        assert CD.of(ds, "ci_low") is None
    for bad in ([], "x", 3, None):
        ds.source.options[CD.KEY] = bad
        assert CD.of(ds, "yi") is None and not CK.run(ds, interval()).rows[1].reason_id


def test_large_tables_have_no_record_and_the_identity_does_not_change(tmp_path):
    ds = text(tmp_path, BODY.format("2.00,1.00,4.00"))
    before = content_id(ds)
    ds.source.options.pop(CD.KEY)
    assert content_id(ds) == before
    big = pd.DataFrame({"x": ["1.0"] * (CD.MAX_ROWS + 1)})
    assert CD.record(big, big.astype(float)) == {}


# ---- definition, project, results ----------------------------------------------------------------------------------------

def test_definitions_of_180_keep_their_text_and_hash():
    d = binary().to_dict()
    assert "local_arms" not in d and "ci_decimals_confirmed" not in d
    x = interval(ci_decimals_confirmed=True)
    y = binary("arm_t", local_arms=(LocalArm("b", "r", ("S1",)), LocalArm("a", "q", ("S2", "S1"))))
    for s in (x, y):
        t = Synthesis.from_dict(json.loads(json.dumps(s.to_dict())))
        assert t.model_hash() == s.model_hash() and t.to_dict() == s.to_dict()


def test_open_questions_and_choices_survive_save_and_reopen(tmp_path):
    ds = text(tmp_path, BODY.format("2.00,1.00,4.00"))
    p = Project(ds)
    p.meta.add(MetaSlot(interval(), "limits"))
    p.save(tmp_path / "p.sxp")
    q = Project.open(tmp_path / "p.sxp")
    assert blocks(CK.run(q.dataset, q.meta.slots[0].synthesis)) == ["meta.row.ci_asymmetric"]
    assert CD.of(q.dataset, "yi") == [2, 2]
    a = arms(tmp_path, [("A", "B"), ("B", "D"), ("E", "F")])
    p = Project(a)
    slot = p.meta.add(MetaSlot(binary("arm_t", "arm_c"), "arms"))
    slot.set(slot.synthesis.with_(local_arms=(LocalArm("b", "local", ("S1", "S2")),)))
    p.save(tmp_path / "a.sxp")
    q = Project.open(tmp_path / "a.sxp").meta.slots[0]
    assert q.synthesis.local_arms[0].reason == "local" and q.undo().local_arms == ()        # the step stays in the history


@pytest.mark.r
@pytest.mark.parametrize("kind", ["arms", "limits"])
def test_a_result_of_180_stays_readable_but_is_not_current(tmp_path, session, monkeypatch, kind):  # noqa: F811
    """The result is made with the rule of 1.8.0, saved, and opened with this version."""
    if kind == "arms":
        ds, syn = arms(tmp_path, [("A", "B"), ("B", "D"), ("E", "F")]), binary("arm_t", "arm_c", leave_one_out=False)
        monkeypatch.setattr(CK, "_arms", lambda *_a: None)
        fix = {"decisions": (Decision(2, "exclude", "same participants", label="S2"),)}
    else:
        ds, syn = text(tmp_path, BODY.format("2.00,1.00,4.00")), interval(leave_one_out=False)
        ds.source.options.pop(CD.KEY)                                                         # a project of 1.8.0 has no record
        real = CK._interval
        monkeypatch.setattr(CK, "_interval", lambda r, s, ratio: (setattr(r, "digits_from", "data"), real(r, s, ratio))[1])
        fix = {"ci_decimals": 0}
    p = Project(ds)
    slot = p.meta.add(MetaSlot(syn))
    res, _ = E.fit(session, ds, syn)
    assert res.values["meta"]["state"] == "fitted" and slot.record_fit(res, ds)
    p.add_result(res) if hasattr(p, "add_result") else p.results.append(res)
    numbers = json.dumps(res.values["meta"]["main"], sort_keys=True)
    p.save(tmp_path / "old.sxp")
    monkeypatch.undo()
    from statexplore.analysis.meta import state

    state._HELD.clear()
    q = Project.open(tmp_path / "old.sxp")
    r = q.results[-1]
    assert json.dumps(r.values["meta"]["main"], sort_keys=True) == numbers                    # nothing is rewritten
    st = result_status(r, q.meta, q.dataset)
    assert st.state == "stale" and "the input check of this version stops this analysis" in st.reasons[0]
    assert q.meta.slots[0].status(q.dataset).state == "stale"
    assert "S1" not in st.reasons[0] and "(row" not in st.reasons[0]
    from statexplore.export.code_views import result_views

    for v in result_views(r, q.dataset, q).values():                       # the mark must not name what the export leaves out
        assert "in S1 (row" not in (getattr(v, "text", "") or getattr(v, "code", "") or "")
    with pytest.raises(MetaRefused) as e:
        export_guard(q, [r])
    assert e.value.rid == "meta.state.stale"
    new = q.meta.slots[0]
    new.set(new.synthesis.with_(**fix))
    again, _ = E.fit(session, q.dataset, new.synthesis)
    assert new.record_fit(again, q.dataset) and new.status(q.dataset).current
    export_guard(q, [again])
    if kind == "limits":
        assert again.values["meta"]["studies"][0]["digits_from"] == "stated"
        t = next(t for t in again.tables if t.name == "Standard errors from intervals")
        assert t.rows[0][t.columns.index("decimals")] == "0" and t.rows[0][t.columns.index("decimals_from")] == "stated by the user"


def test_ratio_input_shows_its_one_logarithm(tmp_path):
    ds = text(tmp_path, "study,yi,se\nA,0.693,0.1\nB,1.2,0.2\n")
    s = Synthesis(kind="generic", measure="GEN", scale="ratio", columns={"study": "study", "yi": "yi", "se": "se"}, direction_confirmed=True)
    ck = CK.run(ds, s)
    note = next(i for i in ck.issues if i.rid == "meta.map.log_once")
    assert note.level == "note" and note.detail == f"A: 0.693 becomes {math.log(0.693):.4g}" and not ck.blocked
    assert all(i.rid != "meta.map.log_once" for i in CK.run(ds, s.with_(scale="log_ratio")).issues)


def test_store_status_does_not_repeat_the_check(tmp_path, monkeypatch):
    from statexplore.analysis.meta import state

    ds, syn, n = arms(tmp_path, [("A", "B"), ("C", "D")]), binary("arm_t", "arm_c"), []
    real = CK.run
    monkeypatch.setattr(CK, "run", lambda *a: (n.append(1), real(*a))[1])
    state._HELD.clear()
    assert [state.held_now(syn, ds, "v") for _ in range(5)] == [""] * 5 and len(n) == 1
    assert MetaStore().slots == []
