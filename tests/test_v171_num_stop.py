"""NUM-5: an invariance sequence stops at the first step that does not converge (or fails, or is not admissible). Earlier
steps and their tests stay, that step is shown with the reason, later steps are not run, and no surface claims more.
The failure is real: the generated R call of one step gets an optimizer limit of 2 iterations."""
from __future__ import annotations

import json

import pytest

from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import invariance as I
from tests.v171_num_common import CFA, CONTINUOUS, ITEMS, ORDERED, app_session, dataset

ROUTES = {"ML": ("continuous", CONTINUOUS, "delta", dict(estimator="ML")),
          "MLR-FIML": ("missing", CONTINUOUS, "delta", dict(estimator="MLR", missing="fiml")),
          "WLSMV-theta": ("num_ordinal", ORDERED, "theta", dict(estimator="WLSMV", ordered=ITEMS))}
STAT_KEYS = ("chisq", "df", "chisq.scaled", "cfi", "rmsea", "srmr", "pvalue")


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    yield from app_session(tmp_path_factory, "num_stop")


def _run(app, monkeypatch, route, step=None, error=False):
    data, steps, par, opts = ROUTES[route]
    base = parse(CFA, SemOptions(group="group", **opts))
    spec = I.InvarianceSpec(steps=steps, parameterization=par)
    orig = I._step_args

    def limited(b, s, pl):
        args = orig(b, s, pl)
        if s["name"] != step:
            return args
        if error:
            return [*args, ("optim.method", '"no_such_method"')] if not any(k == "optim.method" for k, _ in args) else [
                (k, '"no_such_method"' if k == "optim.method" else v) for k, v in args]
        args = [(k, v) for k, v in args if k not in ("control", "optim.method", "gn.args")]
        return [*args, ("control", "list(iter.max = 2L)")]

    monkeypatch.setattr(I, "_step_args", limited)
    return I.run(app.sess, dataset(data, "ordered" in opts), base, spec), steps


def _surfaces(res, tmp_path):
    from PySide6.QtGui import QTextDocument

    from statexplore.analysis import reporting
    from statexplore.export.exporters import write_docx, write_xlsx
    from statexplore.gui.result_view import build_html
    from docx import Document
    from openpyxl import load_workbook

    write_xlsx([res], tmp_path / "s.xlsx")
    write_docx([res], {}, tmp_path / "s.docx")
    return {"html": build_html(QTextDocument(), res, {}),
            "xlsx": " ".join(str(x.value) for ws in load_workbook(tmp_path / "s.xlsx") for row in ws.iter_rows()
                             for x in row if x.value is not None),
            "docx": " ".join(p.text for p in Document(tmp_path / "s.docx").paragraphs),
            "report": " ".join(reporting.render(res).sections.values())}


@pytest.mark.r
@pytest.mark.parametrize("where", ["first", "middle", "last"])
@pytest.mark.parametrize("route", list(ROUTES))
def test_NUM5_sequence_stops_at_a_step_that_does_not_converge(app, monkeypatch, tmp_path, route, where):
    names = ROUTES[route][1]
    i = {"first": 0, "middle": 2, "last": len(names) - 1}[where]
    res, _ = _run(app, monkeypatch, route, names[i])
    full, _ = _run(app, monkeypatch, route)
    c, ref = res.values[I.KIND], full.values[I.KIND]
    assert res.status.value == "warning" and c["state"] == "fitted", res.messages
    assert [s["name"] for s in c["steps"]] == list(names)
    for k, s in enumerate(c["steps"]):
        if k < i:                                        # completed steps and their tests: exactly as without the failure
            assert s["fit"] == ref["steps"][k]["fit"] and s["parameters"] == ref["steps"][k]["parameters"]
            assert s["converged"] and s["interpretable"]
        elif k == i:
            assert s["converged"] is False and s["interpretable"] is False and not s.get("error")
            assert not s["fit"] and "converge" in I._step_unusable(s)
        else:
            assert s["not_run"] is True and s["stopped_by"] == names[i] and "fit" not in s
    q = c["sequence"]
    assert (q["index"], q["step"], q["last_valid"]) == (i, names[i], names[i - 1] if i else None)
    assert q["not_evaluated"] == list(names[i + 1:])
    for k, x in enumerate(c["comparisons"]):
        if k < i - 1:
            assert x == ref["comparisons"][k] and x["available"]
        else:
            assert x["available"] is False and x["reason"]
            assert all(x.get(v) is None for v in ("chisq_diff", "df_diff", "pvalue"))
    lm = c["latent_means"]                               # after a valid scalar / intercepts step only
    assert lm["available"] is (where == "last") and (lm["available"] or lm["reason"])
    seq = next(t for t in res.tables if t.name == "Invariance sequence")
    rows = {r[0]: dict(zip(seq.columns, r)) for r in seq.rows}
    assert rows[names[i]]["converged"] == "no" and "NOT CONVERGED" in rows[names[i]]["note"]
    for n in names[i:]:
        assert all(rows[n][k] is None for k in ("npar", "chisq", "df", "chisq (scaled)", "CFI", "RMSEA", "SRMR")), n
    for n in names[i + 1:]:
        assert rows[n]["converged"] == "not run" and f"stopped at the {names[i]} step" in rows[n]["note"]
    said = f"The last valid step is {names[i - 1]}; nothing is concluded beyond it." if i else \
        "there is no valid step and no comparison, and nothing is concluded about invariance."
    assert said in res.messages[0] and "did not converge" in res.messages[0] and said in seq.notes
    for name, text in _surfaces(res, tmp_path).items():
        assert said in text, name
    assert all(f'sx_steps[["{n}"]]' in res.script for n in names)
    json.dumps(c, default=str, allow_nan=False)


@pytest.mark.r
def test_NUM5_a_step_that_errors_stops_the_sequence_too(app, monkeypatch):
    res, names = _run(app, monkeypatch, "ML", "scalar", error=True)
    c = res.values[I.KIND]
    assert res.status.value == "warning" and c["steps"][2]["error"] and c["steps"][3]["not_run"]
    assert c["comparisons"][0]["available"] and not c["comparisons"][1]["available"]
    assert c["sequence"]["last_valid"] == "metric"


@pytest.mark.r
def test_NUM5_gui_shows_the_stop(app, monkeypatch, qtbot):
    from types import SimpleNamespace

    from statexplore.gui.sem import tools

    res, _ = _run(app, monkeypatch, "ML", "scalar")
    shown = {}
    panel = SimpleNamespace(result=None, _html="", tables=[], out=SimpleNamespace(setText=lambda t: None),
                            refresh_status=lambda: None)
    cls = next(v for v in vars(tools).values() if isinstance(v, type) and hasattr(v, "run") and hasattr(v, "_finished")
               and "run_invariance" in v.run.__code__.co_names)
    cls._finished(panel, "invariance", res)
    shown = panel._html
    assert "The last valid step is metric; nothing is concluded beyond it." in shown and "not run" in shown
    assert "NOT CONVERGED" in shown


def test_NUM5_an_inadmissible_step_uses_the_same_path():
    """Decided after the run (group B's verdict, or a solution check): later steps are not evaluated either, and their
    statistics are not tabulated."""
    fit = {"npar": 9, "chisq": 1.5, "df": 2, "cfi": 0.99}
    ok = {"name": "configural", "converged": True, "interpretable": True, "group_equal": [], "releases": [], "fit": fit}
    bad = dict(ok, name="metric", interpretable=False, admissibility={"reasons": ["solution check failed"]})
    steps = [ok, bad, dict(ok, name="scalar")]
    c = {"steps": steps, "sequence": I._sequence_stop(steps), "family": "measurement", "comparisons": [],
         "latent_means": {"reason": "x"}, "reference_group": "A"}
    t = I.tables(c)[0]
    assert t.rows[0][4] == 1.5 and t.rows[1][4] == 1.5 and "NOT INTERPRETABLE" in t.rows[1][-1]
    assert t.rows[2][4] is None and "not evaluated: the sequence stops at the metric step" in t.rows[2][-1]
    assert "The last valid step is configural" in t.notes and "Not evaluated: scalar." in t.notes


@pytest.mark.r
def test_R3_3_no_second_message_for_a_step_behind_the_stop(app, monkeypatch):
    """The configural step is found inadmissible after the run; the metric step, already fitted, did not converge: only the
    first is reported, the second stays in the record."""
    orig = I._step_admissibility

    def verdict(rec, raw, b, *a):
        orig(rec, raw, b, *a)
        if rec["name"] == "configural":
            rec["admissibility"].update(interpretable=False, reasons=["solution check failed"])
            rec["interpretable"] = False

    monkeypatch.setattr(I, "_step_admissibility", verdict)
    res, _ = _run(app, monkeypatch, "ML", "metric")
    c = res.values[I.KIND]
    assert c["steps"][1]["converged"] is False and c["steps"][2]["not_run"] and c["sequence"]["step"] == "configural"
    text = " ".join(res.messages)
    assert res.messages[0].startswith("NOT INTERPRETABLE: the configural step") and res.status.value == "warning"
    assert "Step(s) without a usable fit" not in text and "metric step" not in text and "NOT been found" not in text
    note = next(t for t in res.tables if t.name == "Invariance sequence").rows[1][-1]
    assert "not evaluated: the sequence stops at the configural step" in note and "NOT CONVERGED" not in note
    assert any("NOT been found" in w for w in c["warnings"])                                      # in the record
