"""V171-07, finding NUM-1 (proposed restriction OWN-171-10): robust CFI / TLI / NNFI / RNI of WLSMV fits with more than one
group are withheld with a reason on every surface; a stored v1.7.0 result that holds them keeps its record unchanged and
carries a visible notice wherever it is shown, narrated or exported."""
from __future__ import annotations

import copy
import json

import pytest

from statexplore.analysis.sem import SemOptions, parse
from statexplore.analysis.sem import engine as E
from statexplore.analysis.sem import report as RP
from statexplore.analysis.sem.state import SemSlot
from tests.v171_num_common import CFA, ITEMS, app_session, dataset, ref

pytestmark = pytest.mark.r
KEYS = ("cfi.robust", "tli.robust", "nnfi.robust", "rni.robust")
WLS = {"estimator": "WLSMV", "ordered": ITEMS, "group": "group"}
# what v1.7.0 stored for this fit (lavaan 0.7-4; WS_NUM_NOTES.md NUM-1)
OLD = {"cfi.robust": 0.9376809401858135, "tli.robust": 0.8831517628484004, "nnfi.robust": 0.8831517628484004,
       "rni.robust": 0.9376809401858135}


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    yield from app_session(tmp_path_factory, "num_withhold")


@pytest.fixture(scope="module")
def project(app):
    """(project, new result, the same result as v1.7.0 stored it); both are current fits of their own slot."""
    from statexplore.core.project import Project

    ds = dataset("num_ordinal", True)
    proj = Project(ds)
    new = app.fit("num_ordinal", **WLS)
    old = copy.deepcopy(new)
    old.id = "v170stored01"
    c = old.values["sem"]
    c["blocks"]["fit_full"].pop("withheld", None)
    c["blocks"]["fit_full"]["measures"].update(OLD)
    c["fit_report"]["indices"]["robust"].update(cfi=OLD["cfi.robust"], tli=OLD["tli.robust"])
    c["fit_report"]["unavailable"] = [u for u in c["fit_report"]["unavailable"] if "null-model" not in u["reason"]]
    old.tables = E.mark_tables([tb for build in E.TABLE_BUILDERS for tb in build(c)], c)
    for t in old.tables:                               # v1.7.0 wrote no notice into its tables
        t.notes = (t.notes or "").replace(_rw().NOTICE + " ", "")
    for r in (new, old):
        slot = proj.sem.add(SemSlot(parse(CFA, SemOptions(**WLS)), name=r.id))
        assert slot.record_fit(r, ds)
        proj.add_result(r, {})
    return proj, new, old


def _rw():
    from statexplore.analysis.sem import robust_wls

    return robust_wls


def _sn():
    from statexplore.analysis.sem import stored_notices

    return stored_notices


def _text(res):
    return json.dumps(res.to_dict(), default=str, sort_keys=True)


def test_new_result_holds_none_of_the_values_and_says_why(project):
    _p, new, _o = project
    c = new.values["sem"]
    fm = c["blocks"]["fit_full"]["measures"]
    assert not any(k in fm for k in KEYS) and isinstance(fm["rmsea.robust"], float)
    rob = c["fit_report"]["indices"]["robust"]
    assert rob["cfi"] is None and rob["tli"] is None and rob["rmsea"] == fm["rmsea.robust"]
    listed = {u["quantity"]: u["reason"] for u in c["fit_report"]["unavailable"]}
    assert all(listed[k.replace(".robust", " (robust)")] == _rw().REASON for k in KEYS)
    tab = next(t for t in new.tables if t.name.startswith("Fit statistics"))
    rows = {r[0]: r for r in tab.rows}
    assert rows["cfi (robust)"][1] is None and rows["cfi (scaled)"][1] == fm["cfi.scaled"] and _rw().REASON in tab.notes
    s = RP.fit_sentence(c)
    assert f"CFI = {fm['cfi.scaled']:.3f} (scaled)" in s and f"TLI = {fm['tli.scaled']:.3f} (scaled)" in s
    assert "(robust)" in s and _rw().REASON in s
    assert "0.93768" not in _text(new) and _sn().result_text(new) == ""
    assert all(k in new.script for k in KEYS)            # the recorded script drops them by name: a replay agrees


def test_other_fits_are_not_restricted(app):
    single = app.fit("num_ordinal", estimator="WLSMV", ordered=ITEMS).values["sem"]
    mlr = app.fit("num_fiml", estimator="MLR", missing="fiml", group="group").values["sem"]
    for c in (single, mlr):
        fm = c["blocks"]["fit_full"]["measures"]
        assert all(isinstance(fm[k], float) for k in KEYS) and "withheld" not in c["blocks"]["fit_full"]
        assert not any("null-model" in u["reason"] for u in c["fit_report"]["unavailable"])
        assert "CFI = " in RP.fit_sentence(c) and "(robust)" in RP.fit_sentence(c)
        assert _sn().text(c) == ""


def surfaces_of(proj, old, folder):
    """Every place a stored SEM result is shown, narrated or exported -> its text."""
    from docx import Document
    from openpyxl import load_workbook
    from PySide6.QtGui import QTextDocument

    from statexplore.analysis import reporting
    from statexplore.analysis.interpret import tables_tsv
    from statexplore.analysis.read_time_notices import notices
    from statexplore.export.exporters import write_docx, write_xlsx
    from statexplore.export.sem_export import export_publication
    from statexplore.gui.result_view import build_html
    from statexplore.gui.sem.results import header_html
    from statexplore.gui.widgets.result_actions import table_csv_noticed
    from statexplore.teaching_library import render as TR

    c = old.values["sem"]
    plain = lambda t: t.replace("&#x27;", "'").replace("&gt;", ">").replace("&lt;", "<")  # noqa: E731
    fit_tab = next(t for t in old.tables if t.name.startswith("Fit statistics"))
    live = next(t for t in RP.block_tables(c) if t.name.startswith("Fit statistics"))
    pub = export_publication(proj, old.id, folder / "pub")[0].parent
    files = {p.name: p.read_text(encoding="utf-8") for p in pub.rglob("*") if p.suffix in (".md", ".html", ".csv", ".R")}
    write_xlsx([old], folder / "o.xlsx")
    write_docx([old], {}, folder / "o.docx")
    sheets = {ws.title: " ".join(str(x.value) for row in ws.iter_rows() for x in row if x.value is not None)
              for ws in load_workbook(folder / "o.xlsx")}
    out = {"read_time": " ".join(notices(old)), "html": plain(build_html(QTextDocument(), old, {})), "table": live.notes,
           "complete.R": files["complete.R"], "visualization.R": files["visualization.R"],
           "narrative": files["narrative.md"], "explanation": files["explanation_advanced.md"],
           "intermediate": files["explanation_intermediate.md"], "beginner": files["explanation_beginner.md"],
           "results_html": plain(files["results_table.html"]), "panel": plain(header_html(c)),
           "xlsx": " ".join(sheets.values()), "docx": " ".join(p.text for p in Document(folder / "o.docx").paragraphs),
           "tsv": tables_tsv(old), "csv": table_csv_noticed(old, fit_tab),
           "report": " ".join(reporting.render(old).sections.values()), "teaching": TR.result_report(old, "apa7")}
    return out, files, sheets


def test_stored_v170_result_is_unchanged_and_noticed_everywhere(project, tmp_path):
    from PySide6.QtGui import QTextDocument

    from statexplore.analysis.read_time_notices import notices
    from statexplore.gui.result_view import build_html

    proj, new, old = project
    n, before = _rw().NOTICE, _text(old)
    c = old.values["sem"]
    assert abs(OLD["cfi.robust"] - ref("wls_num_ordinal")["robust_configural"]["measures"]["cfi.robust"]) > 1e-3
    s = RP.fit_sentence(c)
    assert n in s and "CFI = 0.938 (robust)" not in s and "(scaled)" in s       # the narrative never quotes them
    surfaces, files, _sheets = surfaces_of(proj, old, tmp_path)
    missing = [k for k, v in surfaces.items() if n not in v]
    assert not missing, missing
    block = [v for k, v in files.items() if k.startswith("block_") and "(robust)" in v]
    assert block and all(n in v for v in block)
    assert _text(old) == before                          # the stored record is never edited
    assert notices(new) == [] and n not in build_html(QTextDocument(), new, {})
