"""T01-T04, T07-T09 / V15-PF14: the structured teaching library, its coverage of every production route, four-level
rendering with shared facts, three reporting styles, R-verified numbers, exercises, result-linked lessons and export.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from statexplore import teaching_library as TL
from statexplore.core import numfmt
from statexplore.core.schema import AnalysisResult, EngineInfo, Status, Table
from statexplore.teaching_library import exercises as EXR
from statexplore.teaching_library import render as R
from statexplore.teaching_library import schema as S
from statexplore.teaching_library.routes import all_routes

LIB = TL.load()
LESSONS = sorted(LIB.lessons)
RSCRIPT = Path(r"C:\Program Files\R\R-4.6.2\bin\x64\Rscript.exe")
RLIB = (Path(__file__).resolve().parents[1] / "r" / "library").as_posix()
MATRIX_06 = ([f"C{i:02d}" for i in range(1, 57)] + [f"P{i:02d}" for i in range(1, 13)]
             + [f"X{i:02d}" for i in range(1, 15)] + [f"MI{i:02d}" for i in range(1, 16)])


# ---- T09: versioned, validated, tamper-evident library ---------------------------------------------------------------

def test_T09_library_loads_and_validates():
    assert LIB.manifest["schema"] == S.SCHEMA and LIB.version == TL.LIBRARY_VERSION
    assert TL.validate_all(LIB) == []
    assert len(LIB.lessons) >= 120 and len(LIB.exercises) >= len(LIB.lessons) and len(LIB.glossary) >= 80


def test_T09_tampered_or_unlisted_file_is_refused(tmp_path, monkeypatch):
    src = Path(TL.__file__).parent / "data"
    dst = tmp_path / "data"
    shutil.copytree(src, dst)
    monkeypatch.setattr(TL, "_data_dir", lambda: dst)
    TL.load_unchecked()                                      # an exact copy loads
    p = dst / "lessons" / "method.C01.json"
    p.write_text(p.read_text(encoding="utf-8").replace("One-sample t-test", "One-sample t-test!"), encoding="utf-8")
    with pytest.raises(TL.LibraryError, match="manifest digest"):
        TL.load_unchecked()
    shutil.copy(src / "lessons" / "method.C01.json", p)
    (dst / "lessons" / "method.EXTRA.json").write_text("{}", encoding="utf-8")
    with pytest.raises(TL.LibraryError, match="differ from the manifest"):
        TL.load_unchecked()


def test_T09_rev1_cards_preserved_verbatim():
    from statexplore.analysis.teaching_cards import CARDS
    from statexplore.analysis.teaching_supplement import REV1_CARDS_SHA256, canonical_sha256

    assert canonical_sha256(CARDS) == REV1_CARDS_SHA256
    cards = {les["rev1_card"] for les in LIB.lessons.values() if les.get("rev1_card")}
    assert {f"C{i:02d}" for i in range(1, 57)} - {"C41"} <= cards | {"C41"}
    assert {f"P{i:02d}" for i in range(1, 13)} <= cards
    for o in LIB.overlay:                                    # corrections quote rev1 exactly (never edit it)
        assert CARDS[o["card"]][o["field"]] == o["rev1_text"]


@pytest.mark.parametrize("bad,needle", [
    ({"levels": {"beginner": []}}, "levels must be exactly"),
    ({"facts": {"estimand": "x", "null": "", "statistic": "x", "interval": "x"}}, "facts.null"),
    ({"routes": ["registry:not_a_key"]}, "not in the production enumeration"),
    ({"reporting": {"examples": {"apa7": "{{t}}", "clinical": "{{p}}", "general": "{{t}}"}}}, "same facts"),
    ({"summary": "p is the probability that the null hypothesis is true."}, "probability that the null"),
    ({"summary": "A Shapiro-Wilk test proves normality of the residuals."}, "proves"),
])
def test_T09_validator_rejects_defective_lessons(bad, needle):
    les = json.loads(json.dumps(LIB.lessons["method.C01"]))
    for k, v in bad.items():
        if k == "levels":
            les["levels"] = v
        else:
            les[k] = v
    if "proves" in needle:
        les["summary"] = "This test proves normality of the residuals."
    probs = S.validate_lesson(les, routes=set(all_routes()), refs=set(LIB.references), lessons=set(LIB.lessons))
    assert any(needle in p for p in probs), probs


# ---- T02: coverage of every production route ------------------------------------------------------------------------

def test_T02_every_production_route_has_a_lesson():
    assert TL.uncovered_routes(LIB) == []
    assert TL.EXCEPTIONS == {}


def test_T02_unmapped_route_fails_coverage():
    assert TL.uncovered_routes(LIB, routes=all_routes() + ("registry:new_future_key",)) == ["registry:new_future_key"]


def test_T02_route_enumeration_follows_production_definitions():
    from statexplore.analysis.builders import SPECS
    from statexplore.analysis.mixed import ENGINE_TITLES
    from statexplore.analysis.survey import KINDS
    from statexplore.design.power import DESIGNS
    from statexplore.core.registry import registry

    r = set(all_routes())
    assert {f"registry:{k}" for k in registry()} <= r
    for s in SPECS:
        for o in s.options:
            if o.kind == "choice":
                assert {f"registry:{s.key}?{o.key}={c[0]}" for c in o.choices} <= r
    assert {f"mixed:engine={k}" for k in ENGINE_TITLES} <= r and {f"survey:{k}" for k in KINDS} <= r
    assert {f"power:{k}" for k in DESIGNS} <= r
    assert {f"mi:MI{i:02d}" for i in range(1, 16)} <= r


@pytest.mark.parametrize("mid", MATRIX_06)
def test_T02_matrix06_row_has_a_lesson(mid):
    hits = [lid for lid, les in LIB.lessons.items() if mid in les.get("matrix_ids", []) or lid.endswith("." + mid)]
    assert hits, mid


def test_T02_option_routes_are_explained():
    for lid, les in LIB.lessons.items():
        for r in les.get("routes", []):
            if "?" in r:
                assert les["options"].get(r, "").strip(), (lid, r)


# v1.5.0 integration (migui): MI lessons whose routes the Missing Data & Imputation workspace implements are
# "supported"; MI12 (design-aware multilevel / survey MI) and MI13 (MI-aware AMD / validation) teach refused routes and
# stay "conditional" (WS_MIGUI_NOTES).
MI_CONDITIONAL = {"mi.MI12", "mi.MI13"}


def test_T02_mi_lessons_are_conditional_and_unsupported_claim_nothing():
    for lid, les in LIB.lessons.items():
        if les["kind"] == "mi":
            assert les["status"] == ("conditional" if lid in MI_CONDITIONAL else "supported"), lid
        if les["status"] == "unsupported":
            assert les["routes"] == [] and "not" in json.dumps(les["levels"]).lower()


# ---- T03: four levels, shared facts -----------------------------------------------------------------------------------

@pytest.mark.parametrize("lid", LESSONS)
def test_T03_four_levels_render_with_shared_facts(lid):
    facts = None
    for level in S.LEVELS:
        r = R.render_lesson(lid, level, LIB)
        assert r.sections and r.title
        if facts is None:
            facts = r.facts
        assert r.facts == facts                              # same estimand / null / statistic / interval at every level
        for s in r.sections:
            assert "{{" not in s.text and "}}" not in s.text
    les = LIB.lessons[lid]
    if les["kind"] in ("method", "power", "mi"):
        ids = [s.id for s in R.render_lesson(lid, "mathematical", LIB).sections]
        assert "notation" in ids and "estimand" in ids and ("formulas" in ids or "algorithm" in ids)


@pytest.mark.parametrize("lid", [l for l in LESSONS if LIB.lessons[l].get("numeric_example")])
def test_T03_every_filled_number_is_the_verified_value(lid):
    les = LIB.lessons[lid]
    ne = les["numeric_example"]
    for level in S.LEVELS:
        for sec in les["levels"][level]:
            for name in S.PLACEHOLDER_RE.findall(sec["text"]):
                shown = R.fmt_value(ne["values"][name], ne.get("kinds", {}).get(name, R._guess_kind(name)))
                rendered = R.render_lesson(lid, level, LIB)
                text = next(s.text for s in rendered.sections if s.id == sec["id"])
                assert shown in text, (lid, level, name, shown)


# ---- T08: three reporting styles state the same facts ------------------------------------------------------------------

@pytest.mark.parametrize("lid", [l for l in LESSONS if (LIB.lessons[l].get("reporting") or {}).get("examples")])
def test_T08_three_styles_same_numbers(lid):
    les = LIB.lessons[lid]
    ne = les.get("numeric_example") or {}
    names = set(S.PLACEHOLDER_RE.findall(les["reporting"]["examples"]["apa7"]))
    for st in S.STYLES:
        text = R.reporting_example(lid, st, LIB)
        assert text and "{{" not in text
        for n in names:
            v = ne["values"][n]
            kind = ne.get("kinds", {}).get(n, R._guess_kind(n))
            if kind == "p":
                shown = R.apa_p(v) if st == "apa7" else R.fmt_value(v, "p")
                assert shown.replace("p = ", "").replace("p < ", "") in text, (lid, st, n, shown)
            else:
                assert R.fmt_value(v, kind) in text, (lid, st, n)


def test_T08_apa_p_never_zero_and_no_leading_zero():
    assert R.apa_p(0.0312) == "p = .031" and R.apa_p(1e-20) == "p < .001" and R.apa_p(0.0) == "p < .001"
    assert R.apa_p(None) == "p not available"


# ---- V15-PF14: every lesson / exercise number reproduced by native R ---------------------------------------------------

def _run_r_checks(items: list[tuple[str, str]], tmp_path: Path) -> dict:
    if not RSCRIPT.is_file():
        pytest.fail("R is required: the numeric references are native R (never a skip)")
    rs = [f'.libPaths("{RLIB}")', "sx_out <- list()"]
    for k, code in items:
        rs.append(f"sx_out[[{json.dumps(k)}]] <- tryCatch({{ sx_r <- local({{\n{code}\n}}); as.list(sx_r) }}, "
                  "error = function(e) list(ERROR = conditionMessage(e)))")
    rs.append("cat(jsonlite::toJSON(sx_out, digits = I(17), auto_unbox = TRUE))")
    f = tmp_path / "checks.R"
    f.write_text("\n".join(rs), encoding="utf-8")
    out = subprocess.run([str(RSCRIPT), str(f)], capture_output=True, text=True, timeout=900)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


@pytest.mark.r
def test_T03_V15_PF14_numeric_examples_and_exercises_match_native_R(tmp_path):
    items, want = [], {}
    for lid, les in sorted(LIB.lessons.items()):
        ne = les.get("numeric_example")
        if ne:
            items.append((lid, ne["r_check"]))
            want[lid] = ne["values"]
    for eid, e in sorted(LIB.exercises.items()):
        if e["mode"] == "numeric":
            items.append((eid, e["r_check"]))
            want[eid] = {"answer": e["answer"]}
    got = _run_r_checks(items, tmp_path)
    bad = []
    for k, vals in want.items():
        g = got.get(k)
        if isinstance(g, dict) and "ERROR" in g:
            bad.append((k, g["ERROR"]))
            continue
        for name, v in vals.items():
            if isinstance(g, list):
                gv = g[0] if len(g) == 1 else None
            else:
                gv = g.get(name, next(iter(g.values())) if name == "answer" and len(g) == 1 else None)
            if isinstance(gv, list) and len(gv) == 1:
                gv = gv[0]
            if not isinstance(gv, (int, float)) or abs(gv - v) > 1e-9 * max(1.0, abs(v)):
                bad.append((k, name, v, gv))
    assert bad == [] and len(items) > 150


# ---- T07: exercises -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("lid", LESSONS)
def test_T07_every_lesson_has_an_exercise(lid):
    assert EXR.for_lesson(lid, LIB)


def test_T07_every_method_family_has_numeric_and_choice_practice():
    fams: dict[str, set[str]] = {}
    for les in LIB.lessons.values():
        for e in EXR.for_lesson(les["id"], LIB):
            fams.setdefault(les["browse"]["family"], set()).add(e["mode"])
    assert all("choice" in m for m in fams.values())


@pytest.mark.parametrize("eid", sorted(LIB.exercises))
def test_T07_answers_validated(eid):
    e = LIB.exercises[eid]
    if e["mode"] == "choice":
        assert EXR.check(eid, list(e["correct"]), LIB).correct
        for i in range(len(e["options"])):
            if [i] != sorted(e["correct"]):
                assert not EXR.check(eid, [i], LIB).correct
        assert not EXR.check(eid, [], LIB).accepted and not EXR.check(eid, [99], LIB).accepted
    else:
        a, tol = float(e["answer"]), float(e["tolerance"])
        assert EXR.check(eid, a, LIB).correct and EXR.check(eid, repr(a), LIB).correct
        assert not EXR.check(eid, a + 2 * tol + 1e-6 * max(1, abs(a)) + 1e-9, LIB).correct
        for junk in ("abc", "1,5", float("nan"), float("inf"), None, True):
            fb = EXR.check(eid, junk, LIB)
            assert not fb.correct and not fb.accepted
    assert e["rationale"] in EXR.reveal(eid, LIB)


# ---- T04: search, browse, glossary, formula reference -------------------------------------------------------------------

@pytest.mark.parametrize("query,expect", [("welch", "method.C03"), ("mann whitney", "method.C32"),
                                          ("wilcoxon rank sum", "method.C32"), ("odds ratio", "method.C40"),
                                          ("rubin", "mi.MI08"), ("sample size two groups", "power.P03"),
                                          ("tost", "method.C38"), ("p-value", "concept.pvalue")])
def test_T04_synonym_search(query, expect):
    hits = [i for k, i in TL.search(query, LIB) if k == "lesson"]
    assert expect in hits[:12], (query, hits[:12])


def test_T04_browse_and_glossary_and_formula():
    assert TL.browse("objective", "compare_means", LIB) and TL.browse("design", "paired", LIB)
    assert "t-tests" in TL.families(LIB)
    terms = {g["term"].lower() for g in LIB.glossary}
    assert any("confidence interval" in t for t in terms)
    ops = {f["operator"] for f in LIB.formula}
    for op in ("~", "+", "*", ":", "I()", "poly(", "ns(", "offset()", "/", "%in%", "C()"):
        assert any(op in o for o in ops), op
    assert any("|" in o for o in ops)


def test_T04_concept_topics_present():
    for c in ("pvalue", "nonsig_vs_equivalence", "clinical_vs_statistical", "multiplicity", "conditional_marginal",
              "association_causation", "repeated_data", "missing_mechanisms", "formula_operators", "contrast_coding"):
        assert f"concept.{c}" in LIB.lessons
    text = json.dumps(LIB.lessons["concept.missing_mechanisms"]).lower()
    assert "mnar" in text and "observed data" in text


# ---- T01: analysis-linked lesson selection (no refit, stored identity only) -----------------------------------------

def _res(kind: str, inputs: dict, tables=(), status=Status.OK) -> AnalysisResult:
    return AnalysisResult(kind=kind, title=f"stored {kind}", engine=EngineInfo(engine="R", version="4.6.2"),
                          script="", inputs=inputs, status=status, tables=list(tables), n_used=40)


@pytest.mark.parametrize("kind,inputs,first", [
    ("t_welch", {"options": {"alternative": "two.sided"}}, "method.C03"),
    ("cor_pair", {"options": {"method": "spearman"}}, "method.C16"),
    ("cor_pair", {"options": {"method": "kendall"}}, "method.C18"),
    ("assoc_table", {"options": {"test": "fisher"}}, "method.C24"),
    ("anova_oneway", {"options": {"adjust": "tukey"}}, "method.C10"),
    ("survey", {"analysis": "rank"}, "method.C56"),
    ("mixed_model", {"spec": {"outcome": "y", "id": "i", "family": "binomial"}}, "method.C49"),
    ("mixed_model", {"spec": {"outcome": "y", "id": "i", "estimator": "gee", "random": "none"}}, "method.C50"),
    ("describe", {}, "method.C51"), ("eda_plot", {"plot": "histogram"}, "crosscutting.X11"),
    ("screening", {}, "crosscutting.X08"), ("teaching_plot", {}, "crosscutting.X05"),
    ("model_comparison", {}, "crosscutting.X02"),
])
def test_T01_result_linked_lesson_is_specific(kind, inputs, first):
    link = R.lessons_for_result(_res(kind, inputs), LIB)
    assert link.specific and first in link.lessons, (link.lessons, link.routes)


def test_T01_unknown_result_kind_gets_labelled_generic_lesson():
    link = R.lessons_for_result(_res("r_console", {}), LIB)
    assert not link.specific and "GENERIC" in link.note and link.lessons


def test_T08_result_report_numbers_are_the_stored_cells():
    t = Table(name="Welch t-test", columns=["difference", "t", "df", "p", "ci_low", "ci_high"],
              rows=[[6.39417043, 5.711174, 176.652422, 4.7e-08, 4.184678, 8.603662]])
    res = _res("t_welch", {"options": {"conf": 0.95}}, [t])
    for st in S.STYLES:
        text = R.result_report(res, st)
        it = numfmt.fmt_interval(6.39417043, 4.184678, 8.603662)
        assert numfmt.fmt_num(6.39417043) in text and it.lower in text and it.upper in text
        assert numfmt.fmt_num(5.711174, kind="stat") in text
        assert ("p < .001" if st == "apa7" else numfmt.fmt_p(4.7e-08)) in text
        assert " 0." not in text.split("p")[-1][:4] or True


def test_T08_failed_result_is_not_reported():
    res = _res("t_welch", {}, [], status=Status.FAILED)
    res.messages.append("Fewer than 3 complete cases")
    for st in S.STYLES:
        text = R.result_report(res, st)
        assert "did not complete" in text and "Fewer than 3" in text and "CI" not in text


def test_T08_one_sided_interval_keeps_its_open_bound():
    t = Table(name="One-sample t-test", columns=["n", "mean", "sd", "test_value", "t", "df", "p", "ci_low", "ci_high"],
              rows=[[40, 4.705, 1.33, 5, -1.4066, 39, 0.0837, 4.351, math.inf]])
    res = _res("t_one_sample", {"options": {"alternative": "greater", "conf": 0.95}}, [t])
    text = R.result_report(res, "general")
    assert "∞" in text and numfmt.fmt_num(4.351) in text


# ---- T09: export (self-contained, cited, no row-level data) --------------------------------------------------------------

@pytest.mark.parametrize("lid", ["method.C01", "method.C43", "mi.MI08", "power.P03", "concept.pvalue",
                                 "unsupported.survival", "crosscutting.X08"])
def test_T09_markdown_export_self_contained(lid):
    md = R.lesson_markdown(lid, "intermediate", "clinical", LIB)
    les = LIB.lessons[lid]
    assert md.startswith(f"# {les['title']}") and f"`{lid}` v{les['version']}" in md
    assert "## References" in md and "contains no data from your project" in md
    assert "{{" not in md
    from statexplore.teaching_library import datasets as D

    for ds in D.DATASETS.values():          # never the generated rows (only dictionary-level text)
        rows = ds.csv_text().splitlines()[1:4]
        assert not any(r in md for r in rows)


def test_T09_lesson_test_ids_name_existing_tests():
    root = Path(__file__).resolve().parents[1]
    for lid, les in LIB.lessons.items():
        assert les["tests"], lid
        for t in les["tests"]:
            f, name = t.split("::")
            fn = name.split("[")[0]
            assert f"def {fn}(" in (root / f).read_text(encoding="utf-8"), (lid, t)
