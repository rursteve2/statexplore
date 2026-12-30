"""v1.8.1: planned checks of 1.8.0 that were still open (acceptance_tracker_v1.8.0.csv): the rest of the state table MA-031, MA-003
(which scale the published effects have) and the acceptance case X181."""
from __future__ import annotations

import pandas as pd
import pytest

from statexplore.analysis.meta import engine as E
from statexplore.analysis.meta.model import Synthesis
from statexplore.analysis.meta.state import MetaSlot, MetaStore, result_status
from statexplore.core.derive import FilterSpec
from tests.test_v180_meta_engine import INP, data, definition, session  # noqa: F401
from tests.test_v180_meta_plan import _changed, table

pytestmark = pytest.mark.r


def fitted(session, d, s):  # noqa: F811
    slot = MetaSlot(s)
    res, _ = E.fit(session, d, s)
    assert slot.record_fit(res, d) and slot.status(d).current
    return slot, res


def test_MA031_a_filter_and_its_removal(session):  # noqa: F811
    d, s = data("restraints"), definition("restraints", "RR")
    slot, res = fitted(session, d, s)
    d.add_filter(FilterSpec("total_T", ">", 1))
    assert slot.status(d).state == "stale" and "view changed" in slot.status(d).reasons[0]
    d.filters.clear()
    assert slot.status(d).current and result_status(res, MetaStore([slot]), d).current


def test_MA031_a_cell_of_an_unused_column_counts_because_the_whole_table_is_compared(session, tmp_path):  # noqa: F811
    df = pd.read_csv(INP / "restraints.csv")
    df["unused"] = "x"
    slot, _res = fitted(session, table(tmp_path, df, "a"), definition("restraints", "RR"))
    assert slot.status(table(tmp_path, _changed(df, "unused", 0, "y"), "b")).state == "stale"
    assert slot.status(table(tmp_path, df, "c")).current                                  # the same content from another file


def test_MA031_a_value_changed_and_changed_back(session, tmp_path):  # noqa: F811
    df = pd.read_csv(INP / "restraints.csv")
    slot, _res = fitted(session, table(tmp_path, df, "a"), definition("restraints", "RR"))
    other = _changed(df, "event_T", 0, int(df.loc[0, "event_T"]) + 1)
    assert slot.status(table(tmp_path, other, "b")).state == "stale"
    assert slot.status(table(tmp_path, _changed(other, "event_T", 0, int(df.loc[0, "event_T"])), "c")).current


def test_MA031_two_syntheses_never_share_a_result(session):  # noqa: F811
    d = data("restraints")
    a, ra = fitted(session, d, definition("restraints", "RR"))
    b, rb = fitted(session, d, definition("restraints", "OR"))
    store = MetaStore([a, b])
    a.set(a.synthesis.with_(level=0.9))
    assert not result_status(ra, store, d).current and result_status(rb, store, d).current


def test_MA003_positive_logarithms_entered_as_ratios_are_shown_before_the_run(session, tmp_path):  # noqa: F811
    """Nothing in the numbers tells 0.693 (a ratio) from 0.693 (a logarithm). The check shows what the program does with them."""
    d = table(tmp_path, pd.DataFrame({"study": ["A", "B"], "yi": [0.693, 1.1], "se": [0.1, 0.2]}))
    s = Synthesis(kind="generic", measure="GEN", scale="ratio", columns={"study": "study", "yi": "yi", "se": "se"}, direction_confirmed=True)
    c = E.fit(session, d, s)[0]
    note = next(i for i in c.values["meta"]["issues"] if i["id"] == "meta.map.log_once")
    assert note["detail"] == "A: 0.693 becomes -0.3667" and "Logarithms of ratios" in note["alternative"]
    assert any("0.693 becomes" in str(row) for t in c.tables for row in t.rows)                 # and it stays with the result


def test_X181_case_passes_on_this_tree(tmp_path):
    from statexplore.acceptance import Ctx, cases_v181 as X

    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X181"
    X.case_x181(ctx)
    assert [r["check_id"] for r in ctx.rows] == X.CHECK_IDS["X181"]
    assert not {r["check_id"]: (r["expected"], r["actual"], r["evidence"][:300]) for r in ctx.rows if r["status"] != "PASS"}


@pytest.mark.parametrize("switch,check", [("arms", "X181.arms.refused"), ("decimals", "X181.decimals.csv")])
def test_X181_red_the_rules_of_180_are_found(tmp_path, monkeypatch, switch, check):
    from statexplore.acceptance import Ctx, cases_v181 as X
    from statexplore.analysis.meta import check as CK
    from statexplore.core import cell_decimals

    if switch == "arms":
        monkeypatch.setattr(CK, "_arms", lambda *_a: None)
    else:                                                           # no record and no question: what 1.8.0 did
        monkeypatch.setattr(cell_decimals, "of", lambda *_a: None)
        monkeypatch.setitem(CK.DIGITS_FROM, "assumed", "x")
        monkeypatch.setattr(CK, "_interval", lambda r, s, ratio: CK.FX.from_interval(
            *(r.raw[k] for k in ("yi", "ci_low", "ci_high")), s.ci_level, ratio, tuple(r.digits[k] for k in ("yi", "ci_low", "ci_high"))))
    monkeypatch.setattr(X, "STEPS", [s for s in X.STEPS if s[0] == check])
    ctx = Ctx(tmp_path / "fx", tmp_path / "work", quick=True, staged={})
    ctx.case = "X181"
    X.case_x181(ctx)
    assert [r["status"] for r in ctx.rows] == ["FAIL"]
