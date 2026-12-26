"""NUM-6, stored results: ML / MLR results from before 1.7.1 whose model has an inequality carry a read-time notice on every
surface; when their estimates violate the constraint they are NOT INTERPRETABLE. The record stays unchanged. The stored results
are produced here with the v1.7.0 optimizer arguments (BFGS), which is what that version ran."""
from __future__ import annotations

from pathlib import Path

import pytest

from statexplore.analysis.sem import SemOptions, SemRefused, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import estimators as ES
from statexplore.analysis.sem import nested as N
from statexplore.analysis.sem import report as RP
from statexplore.analysis.sem import stored_notices as SN
from statexplore.analysis.sem.state import SemSlot
from tests.test_v171_num_withhold import _text, surfaces_of
from tests.v171_num_common import ITEMS, app_session, dataset

pytestmark = pytest.mark.r
MODEL = "A =~ a1 + l2*a2 + l3*a3\nB =~ b1 + m2*b2 + b3\n"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    yield from app_session(tmp_path_factory, "num_bound")


def _old_fit(app, line, est="ML", model=MODEL):
    """The result as v1.7.0 computed and stored it: BFGS whatever the constraints, no active-inequality check, no check of
    the solution and none of the fields that v1.7.1 adds for it."""
    from statexplore.analysis.sem import cfa, numerics

    m = parse(model + line, SemOptions(estimator=est))
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(ES, "_ml_nlminb", lambda model: {})
        mp.setattr(cfa, "active_inequalities", lambda c, b: [])
        mp.setattr(SN, "RULES", [])
        mp.setattr(numerics, "verdict", lambda s: None)
        old = E.fit(app.sess, dataset("continuous"), m)[0]
        c = old.values["sem"]
        c.pop("numerical_method", None)
        c["blocks"]["admissibility"].pop("solution", None)
        return m, old
    finally:
        mp.undo()


def _project(m, res, ds=None):
    from statexplore.core.project import Project

    ds = ds if ds is not None else dataset("continuous")
    proj = Project(ds)
    slot = proj.sem.add(SemSlot(m))
    assert slot.record_fit(res, ds)
    proj.add_result(res, {})
    return proj


@pytest.mark.parametrize("est", ["ML", "MLR"])
def test_violated_bound_is_not_interpretable_on_every_surface(app, tmp_path, est):
    m, old = _old_fit(app, "l2 > 1.2\n", est)
    c = old.values["sem"]
    l2 = next(p["est"] for p in c["parameters"] if p["rhs"] == "a2" and p["op"] == "=~")
    assert l2 == pytest.approx(0.8953, abs=1e-3) and abs(c["fit"]["chisq"] - 14.306) < 1e-2          # the v1.7.0 defect
    assert old.status.value == "ok" and c["admissibility"]["interpretable"] is True                  # as it was stored
    before = _text(old)
    n = SN.text(c)
    assert "ignored l2 > 1.2: the stored estimates violate it" in n and "NOT INTERPRETABLE" in n and "Refit" in n
    assert RP.not_interpretable(c) == (n,) == SN.reasons(c)
    surfaces, files, sheets = surfaces_of(_project(m, old), old, tmp_path)
    assert not [k for k, v in surfaces.items() if n not in v]
    assert all(n in v for k, v in files.items() if k.endswith(".csv"))               # every exported table
    assert all("NOT INTERPRETABLE" in v for k, v in sheets.items() if "summary" not in k)      # every sheet, the index too
    assert "Fit statistics are not reported for interpretation" in surfaces["narrative"]
    assert "CFI = " not in surfaces["narrative"] and "standardized loadings on" not in surfaces["narrative"]
    adm = next(t for t in RP.block_tables(c) if t.name == "Admissibility")
    assert adm.notes.startswith("Solution: NOT interpretable.") and n in adm.notes
    assert _text(old) == before
    from statexplore.analysis.sem.modindex import not_usable

    assert n in not_usable(old)                                          # nor a basis for modifications
    free = E.fit(app.sess, dataset("continuous"), parse(MODEL, SemOptions(estimator=est)))[0]
    with pytest.raises(SemRefused) as e:
        N.compatibility(old, free)
    assert e.value.rid == "sem.nested.not_interpretable"


def test_satisfied_bound_gets_the_milder_notice_everywhere(app, tmp_path):
    m, old = _old_fit(app, "l2 > 0.2\n")
    c, before = old.values["sem"], _text(old)
    n = SN.text(c)
    assert "may have ignored such a constraint. The stored estimates satisfy it." in n and "Refit" in n
    assert "NOT INTERPRETABLE" not in n and SN.reasons(c) == () and RP.not_interpretable(c) == ()
    surfaces, files, _sheets = surfaces_of(_project(m, old), old, tmp_path)
    assert not [k for k, v in surfaces.items() if n not in v]
    assert all(n in v for k, v in files.items() if k.endswith(".csv"))
    assert "CFI = " in surfaces["narrative"]                                       # still narrated, under the notice
    assert _text(old) == before


def test_estimate_on_the_bound_is_not_interpretable(app):
    """An ignored bound that the unconstrained estimate meets exactly: the standard errors are not valid there (R3-1)."""
    free = _old_fit(app, "")[1].values["sem"]
    l2 = next(p["est"] for p in free["parameters"] if p["rhs"] == "a2" and p["op"] == "=~")
    c = _old_fit(app, f"l2 > {l2 - 1e-6:.9f}\n")[1].values["sem"]
    assert "on the boundary" in SN.text(c) and RP.not_interpretable(c) == (SN.text(c),)


def _old_wlsmv(app, line, **o):
    """A WLSMV result as v1.7.0 stored it: judged by the engine's SE output only (R3-1 shape: interpretable)."""
    from statexplore.analysis.sem import cfa

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(cfa, "active_inequalities", lambda c, b: [])
        m = parse(MODEL + line, SemOptions(estimator="WLSMV", ordered=ITEMS, **o))
        return m, E.fit(app.sess, dataset("num_ordinal", True), m)[0]
    finally:
        mp.undo()


def test_R4_1_stored_wlsmv_result_on_a_bound_is_not_interpretable(app, tmp_path):
    m, old = _old_wlsmv(app, "l2 == l3*m2\nl3 > 0.95\n")
    c, before = old.values["sem"], _text(old)
    assert c["admissibility"]["interpretable"] is True and old.status.value == "ok"                # as v1.7.0 stored it
    n = SN.text(c)
    assert "l3 > 0.95 is active" in n and "NOT INTERPRETABLE" in n and "ignored" not in n
    assert RP.not_interpretable(c) == (n,) and SN.reasons(c) == (n,)
    surfaces, files, sheets = surfaces_of(_project(m, old, dataset("num_ordinal", True)), old, tmp_path)
    assert not [k for k, v in surfaces.items() if n not in v]
    assert all("NOT INTERPRETABLE" in v for k, v in sheets.items() if "summary" not in k) and _text(old) == before
    # inactive, or already judged by this version: no notice
    assert SN.result_text(_old_wlsmv(app, "l2 == l3*m2\nl3 > 0.2\n")[1]) == ""
    new = E.fit(app.sess, dataset("num_ordinal", True), m)[0]
    assert new.values["sem"]["admissibility"]["interpretable"] is False and SN.result_text(new) == ""


def test_R4_1_R4_2_project_written_by_v170(tmp_path):
    """The same two rules on a project file that the unmodified v1.7.0 wrote (fixtures/v171/stored_v170/make.py)."""
    import shutil

    from statexplore.core.project import Project
    from statexplore.gui.sem.results import header_html

    p = tmp_path / "stored.sxp"
    shutil.copyfile(Path(__file__).parent / "fixtures/v171/stored_v170/stored_v170_wlsmv_bound.sxp", p)
    proj = Project.open(p)
    old, = proj.results
    c, before = old.values["sem"], _text(old)
    l3 = next(x for x in c["parameters"] if x["rhs"] == "a3" and x["op"] == "=~")
    assert abs(l3["est"] - 0.95) < 1e-7 and l3["se"] > 0.05 and c["admissibility"]["interpretable"] is True      # what v1.7.0 stored
    assert "numerical_method" not in c
    n = SN.text(c)
    assert "l3 > 0.95 is active" in n and SN.reasons(c) == (n,) == RP.not_interpretable(c) and n in SN.result_text(old)
    surfaces, _files, _sheets = surfaces_of(proj, old, tmp_path)
    assert not [k for k, v in surfaces.items() if n not in v] and _text(old) == before
    c["model"]["constraints"][-1].pop("rhs")                                        # the same record, damaged
    n = SN.text(c)
    assert "could not be evaluated for this stored record" in n and "Error" not in n and SN.reasons(c) == () and n in header_html(c)


def test_R4_2_a_damaged_record_gets_a_neutral_notice_and_never_blocks_a_view(app):
    import copy

    from PySide6.QtGui import QTextDocument

    from statexplore.analysis.interpret import tables_tsv
    from statexplore.analysis.read_time_notices import notices
    from statexplore.gui.result_view import build_html
    from statexplore.gui.sem.results import header_html

    good = {"ML": _old_fit(app, "l2 > 0.2\n")[1], "WLSMV": _old_wlsmv(app, "l2 == l3*m2\nl3 > 0.95\n")[1]}

    def cut(c):
        c["model"]["constraints"][-1].pop("lhs")

    damage = {"constraint without a side": cut, "constraint is text": lambda c: c["model"].update(constraints=["l2 > 1"]),
              "constraints is a number": lambda c: c["model"].update(constraints=3),
              "unknown name": lambda c: c["model"]["constraints"].append({"lhs": "zz", "op": ">", "rhs": "0"}),
              "hash does not match": lambda c: c["model"].update(model_hash="0" * 64),
              "parameters missing": lambda c: c.update(parameters=None), "model missing a part": lambda c: c["model"].pop("params")}
    for est, res in good.items():
        for what, f in damage.items():
            old = copy.deepcopy(res)
            f(old.values["sem"])
            c = old.values["sem"]
            n = SN.text(c)
            assert "could not be " in n and "Error" not in n, (est, what, n)       # checked / evaluated: said, not hidden
            assert SN.reasons(c) == (), (est, what)
            assert n in header_html(c).replace("&#x27;", "'").replace("&gt;", ">") and n in " ".join(notices(old))
            assert "could not be " in build_html(QTextDocument(), old, {}) and n in tables_tsv(old)
            assert "could not be " in RP.fit_sentence(c), (est, what)
    for odd in (None, 5, [], {"state": "fitted", "options": 3}, {"options": {"estimator": "WLSMV", "group": "g"}, "blocks": 7}):
        SN.text(odd), SN.reasons(odd)                                              # never raises


def test_R4_2_a_rule_that_fails_is_reported_once(monkeypatch, caplog):
    def broken(c, result):
        raise ValueError("x")

    monkeypatch.setattr(SN, "RULES", [broken, broken, lambda c, r: SN.Notice("Other.")])
    t = SN.text({"state": "fitted"})
    assert t.count("could not be evaluated") == 1 and "ValueError" not in t and "damaged" not in t and "Other." in t
    assert "ValueError: x" in caplog.text                                           # the cause is in the log
    assert SN.reasons({"state": "fitted"}) == ()


def test_general_inequality_that_never_started_is_told_to_refit(app):
    _m, old = _old_fit(app, "l2 > l3 + 0.3\n")
    c = old.values["sem"]
    assert c["convergence"]["converged"] is False and RP.not_interpretable(c)
    assert "could not estimate such a model. Refit it" in SN.text(c)


def test_results_of_this_version_and_unaffected_old_ones_carry_no_notice(app):
    for line in ("l2 > 1.2\n", "l2 > 0.2\n", "l2 > l3 + 0.3\n", "l2 == l3*m2\n"):
        res = E.fit(app.sess, dataset("continuous"), parse(MODEL + line))[0]
        assert SN.result_text(res) == "", line
    for line in ("", "l2 == l3\n"):                                   # no inequality: nothing was ignored
        assert SN.result_text(_old_fit(app, line)[1]) == "", line


def test_stored_nested_comparison_with_an_ignored_bound(app):
    from statexplore.analysis import reporting
    from statexplore.analysis.interpret import tables_tsv
    from statexplore.analysis.read_time_notices import notices

    ds = dataset("continuous")
    r1 = _old_fit(app, "l2 > 0.2\n")[1]
    r0 = _old_fit(app, "l2 > 0.2\n", model=MODEL.replace("l3*a3", "0.8*a3"))[1]        # one loading fixed
    mp = pytest.MonkeyPatch()
    try:                                                             # as v1.7.0 ran it
        mp.setattr(ES, "_ml_nlminb", lambda model: {})
        old = N.compare(app.sess, ds, r0, r1)[0]
    finally:
        mp.undo()
    assert old.values[N.KIND]["state"] == "computed", old.messages
    before = _text(old)
    n = SN.result_text(old)
    assert "chi-square difference and its p value may be wrong" in n
    assert n in notices(old) and n in tables_tsv(old) and "repeat the comparison" in n
    assert n in " ".join(reporting.render(old).sections.values()) and _text(old) == before
    assert SN.result_text(N.compare(app.sess, ds, r0, r1)[0]) == ""       # repeated in this version


def test_a_new_reason_needs_only_a_rule(app, tmp_path, monkeypatch):
    """The extension point: one appended rule reaches the text, the verdict and the tables."""
    m, res = _old_fit(app, "")
    monkeypatch.setattr(SN, "RULES", [*SN.RULES, lambda c, result: SN.Notice("Units notice.", invalid=True)
                                     if c.get("state") == "fitted" else None])
    surfaces, files, _s = surfaces_of(_project(m, res), res, tmp_path)
    assert RP.not_interpretable(res.values["sem"]) == ("Units notice.",)
    assert not [k for k, v in surfaces.items() if "Units notice." not in v]
