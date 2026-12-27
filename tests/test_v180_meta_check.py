"""v1.8.0 meta-analysis: definition, study checks, effect formulas and saved state (no R).

Expected values are written by hand or exact fractions; the numeric reference set is tested in test_v180_meta_engine.py.
"""
from __future__ import annotations

import math

import pandas as pd
import pytest

from statexplore.analysis.meta import check as CK
from statexplore.analysis.meta import effects as FX
from statexplore.analysis.meta.model import Decision, ExclusionSet, Synthesis
from statexplore.analysis.meta.refusals import MetaRefused, definitions
from statexplore.analysis.meta.state import MetaSlot, MetaStore
from statexplore.core.importers import import_file

ROLES = ("study", "event_t", "total_t", "event_c", "total_c")
BASE = [["S1", 5, 50, 8, 52], ["S2", 7, 60, 9, 61], ["S3", 3, 40, 6, 41]]


def ds(tmp_path, rows, cols=ROLES, name="t.csv"):
    p = tmp_path / name
    pd.DataFrame(rows, columns=list(cols)).to_csv(p, index=False)
    return import_file(p)


def syn(cols=ROLES, **kw):
    return Synthesis(**{"columns": {c: c for c in cols}, "direction_confirmed": True, **kw})


def ids(ck, level="block"):
    return [i.rid for i in ck.issues if i.level == level]


# ---- definition ----

def test_hash_covers_question_and_decisions_but_not_free_notes():
    a = syn()
    assert a.model_hash() == a.with_(notes="x").model_hash()
    for kw in ({"swap_arms": True}, {"model": "common"}, {"level": 0.9}, {"sparse": "add_half"}, {"measure": "OR"},
               {"decisions": (Decision(1, "exclude", "r"),)}, {"zero_variance_excluded": True}, {"question": {"outcome": "falls"}}):
        assert a.with_(**kw).model_hash() != a.model_hash(), kw


def test_definition_round_trip_and_unknown_content_refused():
    a = syn(decisions=(Decision(2, "exclude", "why"),), exclusion_sets=(ExclusionSet("s", (1, 3), "r"),),
            sensitivities=("z", "DL"))
    b = Synthesis.from_dict(a.to_dict())
    assert b.model_hash() == a.model_hash() and b.to_dict() == a.to_dict()
    for d in ({**a.to_dict(), "future": 1}, {**a.to_dict(), "schema": "sx-meta-model/2"}, None):
        with pytest.raises(MetaRefused) as e:
            Synthesis.from_dict(d)
        assert e.value.rid == "meta.model.layout"


@pytest.mark.parametrize("kw", [{"measure": "MD"}, {"model": "mh", "measure": "RD"}, {"level": 1.0}, {"test": "t"},
                                {"decisions": (Decision(1, "exclude", " "),)}, {"sensitivities": ("best",)},
                                {"exclusion_sets": (ExclusionSet("a", (), "r"),)}])
def test_invalid_definition_is_refused(kw):
    with pytest.raises(MetaRefused) as e:
        syn(**kw).validate()
    assert e.value.rid == "meta.model.invalid"


# ---- effects ----

def test_binary_effects_by_hand():
    y, v = FX.binary("RR", 5, 50, 8, 52)
    assert y == pytest.approx(math.log((5 / 50) / (8 / 52)), abs=1e-14)
    assert v == pytest.approx(1 / 5 - 1 / 50 + 1 / 8 - 1 / 52, abs=1e-15)
    assert FX.binary("RR", 0, 50, 8, 52) == (None, None) and FX.binary("OR", 50, 50, 8, 52) == (None, None)
    assert FX.binary("RR", 50, 50, 8, 52)[1] == pytest.approx(1 / 8 - 1 / 52, abs=1e-15)      # all-event arm is defined
    assert FX.binary("RD", 0, 50, 0, 52) == (0, 0)


def test_j_factor_on_both_sides_of_the_method_change():
    """Oracle: the exact recursion J(m + 2) = J(m) sqrt(m / (m + 2)) m / (m - 1) from J(2) = 1 / sqrt(pi)."""
    logs, m = [-0.5 * math.log(math.pi)], 2
    while m < 3000:
        if m in (2, 50, 998, 1000, 1002, 1200, 2998):
            assert abs(FX.j_factor(m) - math.exp(math.fsum(logs))) < 2e-12, m
        logs += [-0.5 * math.log1p(2 / m), -math.log1p(-1 / m)]
        m += 2


@pytest.mark.parametrize("level", [0.9, 0.95, 0.99])
@pytest.mark.parametrize("ratio", [False, True])
def test_symmetric_interval_gives_back_its_se(level, ratio):
    y, se = 0.4, 0.13
    z = FX.z_value(level)
    f = math.exp if ratio else float
    c = FX.from_interval(f(y), f(y - z * se), f(y + z * se), level, ratio, (15, 15, 15))
    assert c.yi == pytest.approx(y, abs=1e-12) and c.se == pytest.approx(se, abs=1e-12)


def test_interval_rounding_rule():
    assert FX.from_interval(0.8, 0.56, 1.13, 0.95, True, (1, 2, 2)).se > 0  # log middle 0.7955: rounding explains it
    for est, lo, hi, rid in ((0.8, 0.6, 1.4, "meta.row.ci_asymmetric"), (0.8, 0.9, 1.4, "meta.row.ci_order"),
                             (0.8, 1.1, 0.6, "meta.row.ci_order"), (0.8, 0.0, 1.4, "meta.row.ratio")):
        with pytest.raises(MetaRefused) as e:
            FX.from_interval(est, lo, hi, 0.95, True, (2, 2, 2))
        assert e.value.rid == rid


# ---- rows ----

def test_every_row_has_a_state_and_nothing_starts_without_direction(tmp_path):
    d = ds(tmp_path, BASE)
    ck = CK.run(d, syn(direction_confirmed=False))
    assert ids(ck) == ["meta.map.direction"] and [r.state for r in ck.rows] == ["included"] * 3
    ck = CK.run(d, syn(decisions=(Decision(2, "exclude", "wrong outcome"),)))
    assert [(r.state, r.reason) for r in ck.rows][1] == ("excluded", "wrong outcome") and ck.k == 2 and not ck.blocked
    assert ck.counts["imported_rows"] == 3 and ck.counts["excluded"] == 1


def test_event_free_totals_and_swapped_arms(tmp_path):
    a = CK.run(ds(tmp_path, BASE), syn())
    free = [[s, e, n - e, f, m - f] for s, e, n, f, m in BASE]
    b = CK.run(ds(tmp_path, free, name="f.csv"), syn(totals_are_nonevents=True))
    assert [(r.yi, r.vi) for r in a.rows] == [(r.yi, r.vi) for r in b.rows]
    for measure in ("RR", "OR", "RD"):
        x, y = CK.run(ds(tmp_path, BASE), syn(measure=measure)), CK.run(ds(tmp_path, BASE), syn(measure=measure, swap_arms=True))
        for r, q in zip(x.rows, y.rows):
            assert r.yi == pytest.approx(-q.yi, abs=1e-14) and r.vi == pytest.approx(q.vi, abs=1e-15)


@pytest.mark.parametrize("measure,model,sparse,state,rid", [
    ("RR", "random", "pause", "held", "meta.sparse.pause"), ("RR", "random", "add_half", "included", ""),
    ("RR", "mh", "pause", "included", ""), ("OR", "common", "pause", "held", "meta.sparse.pause"),
    ("RD", "random", "pause", "included", "")])
def test_single_zero_cell(tmp_path, measure, model, sparse, state, rid):
    ck = CK.run(ds(tmp_path, [["Z", 0, 50, 8, 52], *BASE]), syn(measure=measure, model=model, sparse=sparse))
    r = ck.rows[0]
    assert (r.state, r.reason_id) == (state, rid) and r.raw["event_t"] == 0 and r.cells["event_t"] == 0
    assert r.corrected == (sparse == "add_half")
    if r.corrected:
        assert (r.yi, r.vi) == FX.binary(measure, 0.5, 51, 8.5, 53)


@pytest.mark.parametrize("cells", [(0, 50, 0, 52), (50, 50, 52, 52)])
@pytest.mark.parametrize("measure,model", [("RR", "random"), ("OR", "random"), ("RD", "random"), ("RR", "mh"), ("OR", "mh")])
def test_double_zero_and_double_all_are_never_corrected(tmp_path, cells, measure, model):
    s = syn(measure=measure, model=model, sparse="add_half")
    d = ds(tmp_path, [["Z", *cells], *BASE])
    ck = CK.run(d, s)
    needs_ok = measure == "RD" or (measure == "RR" and model == "random" and cells[0] > 0)
    if needs_ok:
        assert ck.rows[0].reason_id == "meta.sparse.zero_variance" and ck.blocked
        ck = CK.run(d, s.with_(zero_variance_excluded=True))
    assert ck.rows[0].state == "not contributing" and not ck.rows[0].corrected and not ck.blocked and ck.k == 3


# ---- independence ----

@pytest.mark.parametrize("role,values,rid,fix", [
    ("cohort", ["a", "A ", "b"], "meta.dep.cohort", {"decisions": (Decision(2, "exclude", "same people"),)}),
    ("arm_c", ["x", "x", "y"], "meta.dep.control", {"decisions": (Decision(1, "exclude", "shared"),)}),
    ("report", ["d1", "d1", "d2"], "meta.dep.report", {"reports_independent": "two separate trials"}),
    ("time", ["30", "90", "30"], "meta.cmp.time", {"time_reason": "protocol"}),
    ("design", ["parallel", "cluster", "parallel"], "meta.dep.cluster", {"decisions": (Decision(2, "exclude", "c"),)}),
    ("design", ["parallel", "crossover", "parallel"], "meta.dep.paired", {"decisions": (Decision(2, "exclude", "c"),)}),
    ("design", ["parallel", "stepped", "parallel"], "meta.dep.design", {"design_classes": {"stepped": "independent"}}),
    ("adjustment", ["age", "none", "age"], "meta.cmp.adjustment", {"adjustment_reason": "same target"})])
def test_dependence_blocks_until_resolved(tmp_path, role, values, rid, fix):
    cols = (*ROLES, role)
    d = ds(tmp_path, [[*r, v] for r, v in zip(BASE, values)], cols)
    ck = CK.run(d, syn(cols))
    assert rid in ids(ck) and not CK.run(d, syn(cols, **fix)).blocked


@pytest.mark.parametrize("text,cls", [("Cluster RCT, not adjusted", "cluster_unadjusted"), ("Crossover, not adjusted", "paired"),
    ("cluster, without adjustment", "cluster_unadjusted"), ("cluster_unadjusted", "cluster_unadjusted"),
    ("cluster randomized, adjusted (GEE)", "adjusted"), ("paired_adjusted", "adjusted"), ("Parallel group", "independent")])
def test_design_words(text, cls):
    assert CK.classify_design(text, syn()) == cls


def test_filters_are_listed_and_a_holdout_blocks(tmp_path):
    from statexplore.core.dataset import HoldoutSpec
    from statexplore.core.derive import FilterSpec

    d = ds(tmp_path, BASE)
    d.add_filter(FilterSpec("event_t", ">", 4))
    ck = CK.run(d, syn())
    assert [(r.state, r.reason_id) for r in ck.rows][2] == ("excluded", "meta.row.filtered") and len(ck.rows) == 3 and ck.k == 2
    d = ds(tmp_path, BASE * 4)
    d.set_holdout(HoldoutSpec(0.3, 1))
    ck = CK.run(d, syn())
    assert "meta.map.holdout" in ids(ck) and len(ck.rows) == 12


def test_saved_exclusions_notice_a_changed_table(tmp_path):
    keep = syn(decisions=(Decision(3, "exclude", "wrong population", label="S3"),))
    assert not CK.run(ds(tmp_path, BASE), keep).blocked
    for rows in (BASE[1:] + [["S4", 5, 50, 8, 52]], BASE[:2]):
        assert "meta.decision.unknown" in ids(CK.run(ds(tmp_path, rows), keep))
    s = syn(exclusion_sets=(ExclusionSet("a", (1,), "r", labels=("S9",)),))
    assert "meta.decision.unknown" in ids(CK.run(ds(tmp_path, BASE), s))


def test_decimals_belong_to_their_row(tmp_path):
    cols = ("study", "yi", "ci_low", "ci_high")
    s = Synthesis(kind="generic", measure="GEN", scale="ratio", uncertainty="ci", ci_normal_confirmed=True,
                  direction_confirmed=True, columns={c: c for c in cols})
    rows = [["A", 1.3, 0.7, 2.2], ["B", 0.8, 0.5, 1.4], ["C", 1.104, 0.801, 1.522]]
    assert not CK.run(ds(tmp_path, rows, cols), s).blocked
    assert ids(CK.run(ds(tmp_path, rows, cols), s.with_(ci_decimals=3))) == ["meta.row.ci_asymmetric"] * 2


def test_different_outcomes_have_no_override(tmp_path):
    cols = (*ROLES, "outcome")
    d = ds(tmp_path, [[*r, v] for r, v in zip(BASE, ("falls", "falls", "falls per day"))], cols)
    assert ids(CK.run(d, syn(cols))) == ["meta.cmp.outcome"]


# ---- moderators and Egger ----

@pytest.mark.parametrize("n,groups,ok", [(10, 2, True), (9, 2, False), (19, 3, False), (20, 3, True)])
def test_ten_studies_per_coefficient(tmp_path, n, groups, ok):
    cols = (*ROLES, "moderator")
    d = ds(tmp_path, [[f"S{i}", 5 + i, 60, 8 + i % 3, 61, "abc"[i % groups]] for i in range(n)], cols)
    ck = CK.run(d, syn(cols, moderator_type="subgroup"))
    assert ck.moderator.test is ok and not ck.blocked
    assert ("meta.mod.few" in [i.rid for i in ck.moderator.withheld]) is not ok
    assert "meta.mod.common" in [i.rid for i in CK.run(d, syn(cols, moderator_type="subgroup", model="common")).moderator.withheld]


def test_missing_moderator_is_shown_and_the_limit_checked_again(tmp_path):
    cols = (*ROLES, "moderator")
    d = ds(tmp_path, [[f"S{i}", 5 + i, 60, 8 + i % 3, 61, None if i == 0 else i * 1.5] for i in range(10)], cols)
    ck = CK.run(d, syn(cols, moderator_type="continuous"))
    assert ck.moderator.left_out == (1,) and not ck.moderator.test and ck.k == 10 and "meta.mod.missing" in ids(ck, "note")


def test_limits_on_the_number_of_studies(tmp_path):
    rows = [[f"S{i}", 5 + i % 7, 60, 8 + i % 5, 61] for i in range(1001)]
    ck = CK.run(ds(tmp_path, rows), syn())
    assert ids(ck) == ["meta.fit.too_many"] and ck.k == 1001
    assert ids(CK.run(ds(tmp_path, rows[:101]), syn())) == ["meta.fit.loo_confirm"]
    assert not CK.run(ds(tmp_path, rows[:101]), syn(leave_one_out_confirmed=True)).blocked
    assert not CK.run(ds(tmp_path, rows[:1000]), syn(leave_one_out=False)).blocked


# ---- texts and state ----

def test_every_refusal_has_reason_and_next_step():
    for d in definitions().values():
        assert d.reason.strip() and d.alternative.strip() and not d.reason.endswith(".")


def test_slot_undo_and_store_round_trip():
    s = MetaSlot(syn(), "First")
    with pytest.raises(MetaRefused):
        s.set(s.synthesis.__class__(measure="MD"))
    old = s.synthesis
    s.set(old.with_(level=0.9))
    store = MetaStore([s])
    back = MetaStore.from_payload(store.to_payload())
    assert back.to_payload() == store.to_payload() and back.slots[0].undo() == old
    with pytest.raises(MetaRefused):
        MetaStore.from_payload({"schema": "sx-project-v180/2"})
