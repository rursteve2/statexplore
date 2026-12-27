"""v1.8.0 R views and exports of a meta-analysis (rules MA-029 and MA-033, tests/fixtures/v180/rules)."""
from __future__ import annotations

import csv
import io
import json
import re
import zipfile

import pytest

from statexplore.analysis.meta import rviews as RV
from statexplore.analysis.meta.model import Decision, ExclusionSet
from statexplore.export import meta_export as MX
from statexplore.export import meta_fields as MF
from statexplore.export.bundle import INVENTORY, ExportError
from statexplore.export.code_views import VIEW_ORDER, result_views
from tests import v180_meta_cases as C
from tests.v180_rlib import need_meta_r

pytestmark = pytest.mark.r
REL = 1e-6


@pytest.fixture(scope="module")
def lab(tmp_path_factory):
    need_meta_r()
    x = C.Lab(tmp_path_factory.mktemp("export"))
    yield x
    x.close()


def pdf_text(path):
    """(number of pages, text and document information)"""
    from PySide6.QtPdf import QPdfDocument

    d = QPdfDocument()
    d.load(str(path))
    out = [d.getAllText(i).text() for i in range(d.pageCount())]
    out += [str(d.metaData(x)) for x in QPdfDocument.MetaDataField]
    n = d.pageCount()
    d.close()
    return n, "\n".join(out)


def run(folder, text, name="view.R"):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(text.encode("utf-8"))
    done = C.rscript(folder, name)
    assert done.returncode == 0, done.stderr[-3000:]
    return done.stdout


def numbers(out, label):
    line = next(x for x in out.splitlines() if x.startswith(label))
    return [float(x) for x in line.split(":", 1)[1].split()]


# ---- MA-029: the five views ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", sorted(C.CASES))
def test_MA029_complete_view_replays_with_identical_numbers(lab, name, tmp_path):
    p, r = lab.case(name)
    c = r.values["meta"]
    v = result_views(r, p.dataset, p)["complete"]
    assert v.available, v.reason
    dump = "\ncat(jsonlite::toJSON(sx_out, digits = I(17), auto_unbox = TRUE, null = \"null\", na = \"null\"), file = \"o.json\")\n"
    out = run(tmp_path, v.text + dump)
    got = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))
    one = lambda x: x[0] if isinstance(x, list) else x  # noqa: E731
    fit = c["single"] or c["main"]
    raw = got.get("main") or got["single"]
    assert [one(raw[k]) for k in ("b", "lb", "ub")] == [fit["estimate"], fit["low"], fit["high"]]
    assert numbers(out, "estimate, lower, upper:") == [fit["estimate"], fit["low"], fit["high"]]
    inc = [x for x in c["studies"] if x["state"] == "included"]
    assert [x["row"] for x in inc] == (got["rows"] if isinstance(got["rows"], list) else [got["rows"]])
    if c["main"] and c["main"].get("tau2") is not None:
        assert raw["tau2"] == c["main"]["tau2"] and raw["Q"] == c["main"]["Q"]
        assert numbers(out, "I2 from Q, in percent:") == [c["main"]["I2"]]
        assert raw["weights"] == [x["weight"] for x in inc]
    for x in c["compare"]:
        if "withheld" in x["fit"]:
            assert x["id"] not in got["compare"]
            continue
        assert one(got["compare"][x["id"]]["b"]) == x["fit"]["estimate"], x["id"]
    for x, g in zip((c["leave_one_out"] or {}).get("fits") or [], got.get("loo") or []):
        assert (g["row"], one(g["b"])) == (x["row"], x["fit"]["estimate"])
    if c["regression"]:
        assert got["regression"]["b"] == c["regression"]["b"]


@pytest.mark.parametrize("name", sorted(C.CASES))
def test_MA029_short_code_agrees_with_the_stored_result(lab, name, tmp_path):
    from statexplore.export.edu_code import for_result

    p, r = lab.case(name)
    c = r.values["meta"]
    edu = for_result(r, project=p)
    assert edu.status == "EXACT_EQUIVALENT", edu.reason
    assert edu.code == result_views(r, p.dataset, p)["educational"].text and "sx_" not in edu.code
    out = run(tmp_path, edu.code + "\ncat(\"numbers:\", sprintf(\"%.17g\", result[1:3]), \"\\n\")\n")
    assert "Agrees with the stored result." in out
    fit = c["single"] or c["main"]
    for a, b in zip(numbers(out, "numbers:"), (fit["estimate"], fit["low"], fit["high"])):
        assert abs(a - b) <= REL * max(1, abs(b))
    # the check in the code is real: a changed stored number stops it
    bad = edu.code.replace("stored <- c(", "stored <- 1 + c(", 1)
    (tmp_path / "bad.R").write_text(bad, encoding="utf-8")
    assert C.rscript(tmp_path, "bad.R").returncode != 0


@pytest.mark.parametrize("name", ["rr_reml", "z01_mh", "generic", "md"])
def test_MA029_visualization_draws_from_the_same_fit(lab, name, tmp_path, qapp):
    p, r = lab.case(name)
    t = result_views(r, p.dataset, p)["visualization"].text
    assert t.startswith(result_views(r, p.dataset, p)["complete"].text.rstrip("\n")) and "metafor::rma" not in t.split("# ---- Plots")[1]
    run(tmp_path, t)
    b = (tmp_path / "meta_plots.pdf").read_bytes()
    assert b.startswith(b"%PDF") and len(b) > 4000
    pages = {"generic": 3}.get(name, 2)                                        # forest, funnel (and bubble plot)
    assert pdf_text(tmp_path / "meta_plots.pdf")[0] == pages


def test_MA029_sensitivity_lists_every_selected_fit_with_names(lab, tmp_path):
    p, r = lab.case("excluded")
    out = run(tmp_path, result_views(r, p.dataset, p)["sensitivity"].text)
    c = r.values["meta"]
    assert "Without two wards" in out and all(f"Without {x['label']}" in out for x in c["leave_one_out"]["fits"])
    # a fit that fails stays in the table with its reason and without a number
    ds = C.dataset("Z01")
    syn = C.binary(sparse="add_half", exclusion_sets=(ExclusionSet("Only one", tuple(range(2, 13)), "check"),))
    p2, r2 = lab.project(ds, syn)
    out = run(tmp_path, result_views(r2, ds, p2)["sensitivity"].text, "s2.R")
    assert re.search(r"Only one\s+NA\s+NA\s+NA.*One study cannot be pooled", out)


def test_MA029_design_and_unavailable_views_give_reasons(lab):
    p, r = lab.case("rr_common")
    v = result_views(r, p.dataset, p)
    assert tuple(v) == VIEW_ORDER and not v["design"].available and "planned" in v["design"].reason
    from statexplore.analysis.meta import engine as E

    ds = C.dataset("Z01")
    r0, _ = E.fit(None, ds, C.binary())
    for k, x in result_views(r0, ds, None).items():
        assert not x.available and x.text == "" and (k == "design" or "Zero cells" in x.reason)


def test_MA029_code_has_no_path_installation_or_attached_package(lab):
    for name in C.CASES:
        p, r = lab.case(name)
        for k, v in result_views(r, p.dataset, p).items():
            t = v.text
            assert not re.search(r"install\.packages|library\(|require\(|[A-Za-z]:[\\/]|/Users/|https?://|data\.csv|32\.82", t), (name, k)


def test_MA029_changed_script_gives_no_view(lab):
    import dataclasses

    p, r = lab.case("rr_common")
    bad = dataclasses.replace(r, script=r.script.replace('"FE"', '"DL"'))
    v = RV.views(bad, p)
    assert not v["complete"].available and "cannot be rebuilt" in v["complete"].reason


def test_MA029_hostile_names_stay_text_and_survive(lab, tmp_path):
    names = ['A"); stop("x"); ("', "B\\n' `x`", "=1+1", "C # not a comment", "Żółć 病院", "D\u2028stop('y')", "%s %d"]
    src = (C.INP / "restraints.csv").read_text(encoding="utf-8").splitlines()
    rows = [r.split(",") for r in src]
    for i, n in enumerate(names, 1):
        rows[i][0] = n
        rows[i][2] = 'g"); quit(status = 3); ("' if i % 2 else "ok"
    for r in rows[8:]:
        r[2] = "ok" if rows.index(r) % 2 else 'g"); quit(status = 3); ("'
    f = tmp_path / "names.csv"
    with f.open("w", newline="", encoding="utf-8") as h:
        csv.writer(h).writerows(rows)
    ds = C.import_file(f)
    syn = C.binary(extra={"moderator": "setting"}, moderator_type="subgroup", exclusion_sets=(
        ExclusionSet('S"\n); quit(status = 4) #', (1,), "x\nquit(status = 5)"),))
    p, r = lab.project(ds, syn)
    assert r.values["meta"]["state"] == "fitted", r.messages
    for k in ("complete", "educational", "visualization", "sensitivity"):
        v = result_views(r, ds, p)[k]
        assert v.available, v.reason
        out = run(tmp_path / k, v.text)
        if k == "sensitivity":
            assert 'Without A"); stop("x"); ("' in out.replace("\\", "") and "Without =1+1" in out


# ---- exports ---------------------------------------------------------------------------------------------------------

def table(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8"))))


def test_export_writes_what_the_preview_lists(lab, tmp_path):
    p, r = lab.case("excluded")
    pre = MX.preview(p, r, include_data=True)
    paths = MX.export_publication(p, r.id, tmp_path, include_data=True)
    root = next(x for x in paths if x.name == INVENTORY).parent
    have = {x.relative_to(root).as_posix() for x in root.rglob("*") if x.is_file()}
    assert have == {x["file"] for x in pre["files"]} and "R/complete.R" in have
    assert pre["excluded_rows"] == [{"row": 3, "study": "Ward-03", "reason": "other outcome"}]
    c = r.values["meta"]
    eff = table((root / "effects.csv").read_bytes())
    inc = [x for x in c["studies"] if x["state"] == "included"]
    assert [float(x["yi_analysis_scale"]) for x in eff] == [x["yi"] for x in inc] and len(eff) == 11
    assert [float(x["weight_percent"]) / 100 for x in eff] == pytest.approx([x["weight"] for x in inc], rel=1e-15)
    out = table((root / "excluded_rows.csv").read_bytes())
    assert [(x["row"], x["state"], x["reason"]) for x in out] == [("3", "excluded", "other outcome")]
    sens = table((root / "sensitivity.csv").read_bytes())
    assert sens[1]["analysis"] == "Without two wards" and sens[1]["rows_left_out"] == "1 2" and len(sens) == 2 + 11
    man = json.loads((root / "versions.json").read_text(encoding="utf-8"))
    assert man["versions"]["packages"]["metafor"].startswith("5.2") and "4.6.2" in man["versions"]["r"]
    assert set(man["files"]) == have - {"versions.json", INVENTORY}
    m = (root / "methods.md").read_text(encoding="utf-8")
    assert "modified Knapp-Hartung" in m and "metafor 5.2" in m and "none were made up" in m
    para = (root / "manuscript.md").read_text(encoding="utf-8")
    assert "We combined 11 studies" in para and not re.search(r"\(\d{4}\)|et al\.", para + m)
    assert "Agrees with the stored result" in run(root / "R", (root / "R" / "educational.R").read_text(encoding="utf-8"), "again.R")


def test_figures_come_from_the_plot_module_with_the_redacted_contract(lab, monkeypatch):
    import sys
    import types

    import statexplore.viz as viz

    seen = []

    class Plot:
        def __init__(self, kind, pages):
            self.kind, self.pages, self.ok = kind, pages, bool(pages)

        def render(self, fmt, page=0):
            return f"{self.kind}-{fmt}-{page}".encode()

        def render_pdf(self, progress=None):
            return f"{self.kind}-pdf-{self.pages}".encode()

    def make(kind, pages):
        return lambda c, options=None: seen.append(c) or Plot(kind, pages)

    fake = types.ModuleType("statexplore.viz.meta_plots")
    for kind, n in (("forest", 2), ("funnel", 1), ("bubble", 0), ("leave_one_out", 1)):
        setattr(fake, kind, make(kind, n))
    monkeypatch.setitem(sys.modules, fake.__name__, fake)
    monkeypatch.setattr(viz, "meta_plots", fake, raising=False)
    p, r = lab.case("rr_reml")
    data = MX.files(p, r, fields=(), include_data=False)
    assert {k for k in data if k.startswith(("forest", "funnel", "bubble", "leave"))} == {
        "forest_1.svg", "forest_2.svg", "forest.pdf", "forest_1.png", "forest_2.png", "funnel.svg", "funnel.pdf", "funnel.png",
        "leave_one_out.svg", "leave_one_out.pdf", "leave_one_out.png"}
    assert data["forest_2.svg"] == b"forest-svg-1" and data["forest.pdf"] == b"forest-pdf-2"
    assert len(seen) == 4 and all(x["studies"][0]["label"] == "Row 1" for x in seen)
    assert "forest.pdf" in json.loads(data["versions.json"])["figures"]


def test_export_without_consent_holds_no_entered_numbers_and_no_code(lab, tmp_path):
    p, r = lab.case("rr_reml")
    data = MX.files(p, r, include_data=False)
    assert not [k for k in data if k.endswith(".R") or "study_data" in k]
    assert "chose not to export" in data["R/NOT_AVAILABLE.txt"].decode()
    assert "events_intervention" not in data["effects.csv"].decode() and "events_intervention" in MX.files(
        p, r, include_data=True)["effects.csv"].decode()
    MX.export_publication(p, r.id, tmp_path, include_data=False)
    for name, shown in (("excluded", "12 / 90"), ("md", "20 (4), 42")):              # the arm columns of the forest plot
        p2, r2 = lab.case(name)
        assert f">{shown}<" in MX.files(p2, r2, include_data=True, formats=("svg",))["forest.svg"].decode()
        t = MX.files(p2, r2, include_data=False, formats=("svg",))["forest.svg"].decode()
        assert not re.search(r">\d+ / \d+<|\d \([\d.]+\), \d+<|entered counts are shown", t), name
    with pytest.raises(ExportError, match="consent"):
        MX.files(p, r, include_data=None)


def test_out_of_date_result_is_not_exported_and_its_code_carries_the_mark(lab, tmp_path):
    from statexplore.export.exporters import export

    p, r = lab.project(C.dataset("restraints"), C.binary(model="common"))
    slot = p.meta.slots[0]
    slot.set(slot.synthesis.with_(question={"outcome": "another outcome"}))
    for call in (lambda: MX.export_publication(p, r.id, tmp_path, include_data=True),
                 lambda: export(p, [r.id], tmp_path, {"xlsx"})):
        with pytest.raises(ExportError, match="out of date"):
            call()
    assert list(tmp_path.iterdir()) == []
    assert result_views(r, p.dataset, p)["complete"].text.startswith("# OUT OF DATE: the definition changed")
    slot.undo()
    assert "OUT OF DATE" not in result_views(r, p.dataset, p)["complete"].text


def test_csv_cells_cannot_run_as_formulas(lab, tmp_path):
    src = (C.INP / "restraints.csv").read_text(encoding="utf-8")
    f = tmp_path / "f.csv"
    f.write_text(src.replace("Ward-01", "=1+1").replace("Ward-02", "+cmd").replace("Ward-03", "-x").replace("Ward-04", "@y"),
                 encoding="utf-8")
    ds = C.import_file(f)
    p, r = lab.project(ds, C.binary(decisions=(Decision(4, "exclude", "=2+2"),)))
    data = MX.files(p, r, include_data=True)
    for k in ("effects.csv", "excluded_rows.csv", "sensitivity.csv", "R/study_data.csv"):
        for row in csv.reader(io.StringIO(data[k].decode("utf-8"))):
            for cell in row:
                assert not cell.startswith(("=", "@", "+")) and not re.match(r"-[^\d.]", cell), (k, cell)
    assert "'=1+1" in data["effects.csv"].decode() and "'=2+2" in data["excluded_rows.csv"].decode()


MARKS = {"study": "MARKSTUDY", "cohort": "MARKCOHORT", "report": "MARKREPORT", "arm_t": "MARKARMT", "arm_c": "MARKARMC",
         "outcome": "MARKOUTCOME", "time": "MARKTIME", "design": "MARKDESIGN parallel", "adjustment": "MARKADJ",
         "risk_of_bias": "MARKROB", "note": "MARKNOTE"}
SAME = ("outcome", "time", "design", "adjustment")


@pytest.fixture(scope="module")
def marked(lab, tmp_path_factory):
    """Marker texts in every identifier column, their column names, the reasons, the question, notes, an unused column and
    an excluded row."""
    folder = tmp_path_factory.mktemp("mark")
    rows = list(csv.DictReader((C.INP / "restraints.csv").open(encoding="utf-8")))
    for i, x in enumerate(rows, 1):
        for role, m in MARKS.items():
            x[f"COL{m.split()[0]}"] = m if role in SAME else f"{m}{i:02d}"
        x["MARKUNUSED"] = f"MARKUNUSEDCELL{i}"
        x["COLMARKMODERATOR"] = "MARKGROUPA" if i % 2 else "MARKGROUPB"
    f = folder / "MARKFILE.csv"
    with f.open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ds = C.import_file(f)
    ds.set_variable_field("COLMARKNOTE", "display_name", "MARKNOTELABEL")
    cols = {r: f"COL{m.split()[0]}" for r, m in MARKS.items()}
    syn = C.binary(extra={**cols, "moderator": "COLMARKMODERATOR"}, moderator_type="subgroup", notes="MARKFREENOTE",
                   sensitivities=("DL",), question={"outcome": "MARKQUESTION in MARKSTUDY05"},
                   decisions=(Decision(3, "exclude", "MARKREASON, same as MARKSTUDY04 and MARKNOTE04", label="MARKSTUDY03"),),
                   exclusion_sets=(ExclusionSet("MARKSET without MARKCOHORT01", (1, 3), "MARKSETREASON",
                                               labels=("MARKSTUDY01", "MARKSTUDY03")),))
    p, r = lab.project(ds, syn)
    assert r.values["meta"]["state"] == "fitted", r.messages
    return p, r


def words(root):
    """All text of an export: names, plain files, unpacked Office files, PDF text."""
    out = {}
    for f in root.rglob("*"):
        if not f.is_file():
            continue
        t = f.relative_to(root).as_posix() + "\n"
        if f.suffix in (".xlsx", ".docx"):
            with zipfile.ZipFile(f) as z:
                t += "\n".join(z.read(n).decode("utf-8", "replace") for n in z.namelist())
        elif f.suffix == ".pdf":
            t += pdf_text(f)[1].replace("\n", "")
        else:
            t += f.read_bytes().decode("utf-8", "replace")
        out[t.split("\n", 1)[0]] = t
    return out


def exports(p, r, folder, fields):
    from statexplore.export.exporters import export

    MF.set_fields(p, fields)
    MX.export_publication(p, r.id, folder / "a", include_data=True)
    export(p, [r.id], folder / "b", {"xlsx", "docx", "pdf", "R", "py"}, include_data=True)
    # The PDF report is printed from this HTML; without screen fonts (offscreen) the PDF itself has no readable text
    from PySide6.QtGui import QTextDocument

    from statexplore.gui.result_view import build_html

    page = build_html(QTextDocument(), MX.for_export(p, r, True), p.artifacts, width=620, plots_first=None, project=p)
    return {**words(folder / "a"), **words(folder / "b"), "pdf-source.html": "pdf-source.html\n" + page}


def test_MA033_left_out_fields_are_in_no_file(marked, tmp_path, qapp):
    p, r = marked
    files = exports(p, r, tmp_path, ())
    assert any(k.endswith(".docx") for k in files) and any(k.endswith(".xlsx") for k in files) and any(k.endswith("complete.R") for k in files)
    for k, t in files.items():
        assert "MARK" not in t, (k, t[max(0, t.index("MARK") - 80):t.index("MARK") + 60])
        if not k.endswith(".png"):                                  # pixels are not text; their metadata was searched above
            assert not re.search(r"[A-Za-z]:\\|/Users/", t.split("\n", 1)[1]), k
    eff = next(t for k, t in files.items() if k.endswith("effects.csv"))
    assert "Row 1," in eff.replace("1,Row 1,", "Row 1,") and "moderator" not in eff
    assert "You chose not to export it" in next(t for k, t in files.items() if k.endswith("methods.md"))
    code = next(t.split("\n", 1)[1] for k, t in files.items() if k.endswith("R/complete.R"))
    got = numbers(run(tmp_path / "again", code), "estimate, lower, upper:")
    m = r.values["meta"]["main"]
    assert got == [m["estimate"], m["low"], m["high"]]                  # the numbers do not depend on the selection


def test_MA033_selected_fields_appear_where_the_preview_says(marked, tmp_path, qapp):
    p, r = marked
    files = exports(p, r, tmp_path, tuple(MF.FIELDS))
    pick = lambda end: next(t for k, t in files.items() if k.endswith(end))  # noqa: E731
    eff = pick("effects.csv")
    for role in ("study", "cohort", "report", "arm_t", "arm_c", "risk_of_bias", "note"):
        assert f"{MARKS[role]}01" in eff, role
    assert "MARKGROUPA" in eff and "MARKFREENOTE" in pick("notes.md") and "MARKQUESTION" in pick("methods.md")
    assert "MARKSTUDY01" in pick("forest.svg") and "MARKSTUDY01" in pick("forest.pdf")       # figures are searched too
    assert "MARKREASON" in pick("excluded_rows.csv") and "MARKSET" in pick("sensitivity.csv")
    assert all("MARKUNUSED" not in t for k, t in files.items() if not k.endswith("variable_changes.csv"))
    for end in (".xlsx", ".docx", "pdf-source.html", "R/complete.R", "R/sensitivity.R"):      # the search really reads these files
        assert "MARKSTUDY01" in pick(end), end
    fields = {x["field"]: x for x in MX.preview(p, r, include_data=True)["fields"]}
    assert all(x["selected"] and x["values"] > 0 for x in fields.values()), fields


def test_MA033_each_field_alone_removes_only_its_text(marked):
    p, r = marked
    everything = tuple(MF.FIELDS)
    for leave in ("study", "cohort", "note", "risk_of_bias", "reasons", "free_notes", "question", "moderator"):
        data = MX.files(p, r, fields=[f for f in everything if f != leave], include_data=True)
        blob = b"\n".join(data.values()).decode("utf-8", "replace")
        gone = {"reasons": "MARKREASON", "free_notes": "MARKFREENOTE", "question": "MARKQUESTION",
                "moderator": "MARKGROUP"}.get(leave) or MARKS[leave]
        assert gone not in blob, leave
        assert ("MARKREPORT01" in blob) and (leave == "study" or "MARKSTUDY01" in blob)
    assert MF.redact(r.values["meta"], everything)["studies"][0]["label"] == "MARKSTUDY01"


def test_field_choice_is_stored_with_the_project_and_checked(marked):
    p, _r = marked
    MF.set_fields(p, ["note", "study"])
    assert MF.fields_of(p) == ("study", "note") and p.settings[MF.KEY] == ["study", "note"]
    with pytest.raises(ValueError):
        MF.set_fields(p, ["everything"])
    del p.settings[MF.KEY]
    assert "note" not in MF.fields_of(p) and "study" in MF.fields_of(p)


def test_study_name_of_a_decision_that_no_longer_fits_is_left_out(lab, tmp_path):
    """The recorded name is not in the table any more, so only the decision itself holds it."""
    from statexplore.analysis.meta import engine as E
    from statexplore.core.project import Project
    from statexplore.export.exporters import export

    ds = C.dataset("restraints")
    r, _ = E.fit(None, ds, C.binary(decisions=(Decision(2, "exclude", "doubled MARKGONE", label="MARKGONE"),
                                               Decision(99, "exclude", "x", label="MARKAWAY"))))
    assert r.values["meta"]["refusal"]["id"] == "meta.decision.unknown"
    p = Project(ds)
    p.results.append(r)
    for i, fields in enumerate(((), [f for f in MF.FIELDS if f != "study"])):
        MF.set_fields(p, fields)
        export(p, [r.id], tmp_path / str(i), {"xlsx", "docx", "R"}, include_data=True)
        assert all("MARK" not in t for t in words(tmp_path / str(i)).values())
    with pytest.raises(ExportError, match="does not fit"):
        MX.files(p, r, include_data=True)


def test_general_code_bundle_refuses_meta_results(lab, tmp_path):
    from statexplore.export.exporters import write_portable

    p, r = lab.case("rr_common")
    with pytest.raises(ValueError, match="Meta-analysis page"):
        write_portable(r.script, tmp_path, p.dataset, kind=r.kind)


@pytest.mark.parametrize("name", sorted(C.CASES))
def test_every_kind_of_result_can_be_exported(lab, name):
    p, r = lab.case(name)
    data = MX.files(p, r, include_data=True)
    paragraph = data["manuscript.md"].decode("utf-8")
    c = r.values["meta"]
    if c["state"] == "fitted":
        assert f"We combined {c['counts']['k']} studies" in paragraph and ("Q was" in paragraph) == ("I2" in c["main"])
        assert ("prediction interval for a new" in paragraph) == ("low" in c["prediction"])
    assert len(table(data["effects.csv"])) == c["counts"]["k"]


def test_single_result_exports(lab):
    p, r = lab.case("single")
    data = MX.files(p, r, include_data=True)
    assert "nothing was pooled" in data["manuscript.md"].decode() and "one study" in data["R/NOT_AVAILABLE.txt"].decode()
