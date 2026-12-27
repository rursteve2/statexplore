"""v1.8.0 teaching texts of a meta-analysis (rules MA-030, tests/fixtures/v180/rules/MA-030_teaching.md): three levels,
every number traced to the stored result, no forbidden wording; the lesson, the lesson on unsupported syntheses, glossary,
exercises, example, routes and the assistant agree."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from pathlib import Path

import pytest

from statexplore.analysis.meta import engine as E
from statexplore.analysis.meta import teaching as T
from statexplore.analysis.meta.state import Status, result_status
from statexplore.teaching_library import datasets as D
from statexplore.teaching_library import examples as X
from statexplore.teaching_library import examples_meta as XM
from statexplore.teaching_library import load
from tests import v180_meta_cases as C
from tests.v180_rlib import need_meta_r

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "v180" / "teach"
FORBIDDEN = ("proves", "proven", "causes the", "caused by", "because of the training", "publication bias",
             "statistically homogeneous", "studies are homogeneous", "should be used in practice", "clinicians should",
             "recommend the treatment", "nurses who", "significant subgroup", "marginally significant",
             "trend towards significance", "no effect", "times as likely")
NUMBER = re.compile(r"[-−]?\d+(?:\.\d+)?(?:e[-+]?\d+)?")


@pytest.fixture(scope="module")
def lab(tmp_path_factory):
    need_meta_r()
    x = C.Lab(tmp_path_factory.mktemp("teach"))
    yield x
    x.close()


def contract(lab, name):
    return lab.case(name)[1].values["meta"]


def text(c, level, **kw):
    return " ".join(T.explain(c, level, **kw))


# ---- numbers ---------------------------------------------------------------------------------------------------------

@pytest.mark.r
@pytest.mark.parametrize("name", sorted(C.CASES))
def test_MA030_every_number_is_traced(lab, name):
    c = contract(lab, name)
    stored = []                                              # every number anywhere in the stored result

    def collect(x):
        if isinstance(x, dict):
            [collect(v) for v in x.values()]
        elif isinstance(x, (list, tuple)):
            [collect(v) for v in x]
        elif isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x):
            stored.append(float(x))

    collect(c)
    for level in T.LEVELS:
        for item in T.trace(c, level):
            rest = list(item["sentence"])
            for n in item["numbers"]:
                assert item["sentence"][n["start"]:n["end"]] == n["text"]
                rest[n["start"]:n["end"]] = " " * (n["end"] - n["start"])
                v = T.resolve(c, n["path"])
                assert v == n["value"], n
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    shown = [float(m.replace("−", "-")) for m in NUMBER.findall(n["text"])]
                    want = 100 * v if n["path"] == "level" else v
                    digits = NUMBER.findall(n["text"])[0]
                    step = 10.0 ** -len(digits.partition("e")[0].partition(".")[2]) * 10.0 ** int(digits.partition("e")[2] or 0)
                    assert len(shown) == 1 and abs(shown[0] - want) <= 0.5000001 * step, n
                    if not n["path"].startswith("count:"):
                        assert v in stored, n
            free = NUMBER.findall("".join(rest).replace("It is below the lower limit of 1, so 1 was used", ""))
            assert free == [], (name, level, item["sentence"], free)


@pytest.mark.r
def test_MA030_reference_example_at_each_level(lab):
    c = contract(lab, "rr_reml")
    mid = text(c, "intermediate")
    assert all(x in mid for x in ("12 studies", "0.71", "0.56", "0.90", "0.41", "1.22", "The prediction interval includes 1."))
    low = text(c, "beginner")
    assert "On average, the risk of the event was lower in the intervention groups" in low
    assert "value for no difference is 1" in low and "may differ in another setting" in low and "Odds are something else" in low
    assert not re.search(r"τ|\bQ\b|\blog", low)
    top = text(c, "advanced")
    assert all(x in top for x in ("-0.343", "REML", "0.98", "lower limit of 1, so 1 was used", "11 degrees of freedom",
                                  "τ² is 0.0466 on the log scale", "I² is 31.8%", "calculated from Q"))
    assert "32.8" not in mid + top and all(t.startswith(XM.INVENTED) for t in (low, mid, top))


@pytest.mark.r
def test_MA030_no_forbidden_wording_and_no_model_choice_by_a_test(lab):
    for name in C.CASES:
        c = contract(lab, name)
        for level in T.LEVELS:
            t = text(c, level).lower()
            assert [p for p in FORBIDDEN if p in t] == [], (name, level)
            assert "chosen by" not in t and "selected by" not in t
    assert "do not decide which model is right" in text(contract(lab, "rr_reml"), "advanced")


@pytest.mark.r
def test_MA030_direction_reverses_with_the_arms_and_odds_are_not_risk(lab):
    c = contract(lab, "rd_swapped")
    assert c["main"]["estimate"] > 0
    for level in ("beginner", "intermediate"):
        assert "the risk of the event was higher in the intervention groups" in text(c, level)
    for level in T.LEVELS:
        t = text(contract(lab, "or_mh"), level)
        assert "odds" in t and "risk" not in t


@pytest.mark.r
def test_MA030_special_states_have_their_own_text_at_each_level(lab):
    for level in T.LEVELS:
        assert "only two studies" in text(contract(lab, "two"), level)
        assert "Mantel-Haenszel method pools the original counts" in text(contract(lab, "or_mh"), level)
        t = text(contract(lab, "z01_half"), level)
        assert "half an event was added" in t and "1 study" in t
        t = text(contract(lab, "z03_mh"), level)
        assert "had the event in every participant of both arms" in t and "does not contribute" in t
        t = text(contract(lab, "single"), level)
        assert "Nothing was pooled" in t and "pooled risk ratio" not in t and "11 rows were excluded" in t
        t = text(contract(lab, "md"), level)                       # the interval contains zero, fewer than five studies
        assert "compatible with no difference" in t and "A prediction interval is not shown" in t
    c = copy.deepcopy(contract(lab, "rr_reml"))
    c["main"]["tau2"] = c["main"]["tau"] = 0.0
    for level in T.LEVELS:
        assert "spread between studies is zero. This does not show that the true effects are equal" in text(c, level)
    assert "common-effect model" in text(contract(lab, "rr_common"), "intermediate")
    assert "one weighted average" in text(contract(lab, "rr_common"), "beginner")


@pytest.mark.r
def test_MA030_withheld_parts_never_show_their_number(lab):
    c = copy.deepcopy(contract(lab, "rr_reml"))
    fit = next(x for x in c["compare"] if x["id"] == "DL")
    fit["fit"] = {"withheld": {"id": "meta.fit.warning", "reason": "The statistics package gave a warning; the result is withheld",
                               "detail": "", "alternative": "check extreme variances and units"}, "warnings": []}
    c["leave_one_out"]["fits"][3]["fit"] = dict(fit["fit"])
    t = text(c, "intermediate")
    assert 'DerSimonian-Laird, modified Knapp-Hartung": no result is shown' in t and "At least one leave-one-out analysis has no result" in t
    assert "stays between" not in t
    main = copy.deepcopy(c)                                                  # the whole result withheld
    main.update(state="withheld", refusal=fit["fit"]["withheld"])
    for level in T.LEVELS:
        t = text(main, level)
        assert "its result is not shown" in t and "0.71" not in t and "What you can do" in t


@pytest.mark.r
def test_MA030_filtered_rows_and_missing_moderators_are_counted(lab):
    c = copy.deepcopy(contract(lab, "setting"))
    for x in c["studies"][:2]:
        x.update(state="excluded", reason_id="meta.row.filtered", moderator=None)
    c["moderator"].update(rows=c["moderator"]["rows"][3:], left_out=[3])
    for level in T.LEVELS:
        t = text(c, level)
        assert "2 rows were left out by the data filter" in t and "uses 9 of 12 studies" in t and "excluded by the user" not in t


def test_MA030_a_paused_analysis_explains_the_reason_without_numbers(tmp_path):
    res, _ = E.fit(None, C.dataset("Z01"), C.binary())                       # zero cell, no decision: R is not started
    c = res.values["meta"]
    assert c["state"] == "refused"
    for level in T.LEVELS:
        t = text(c, level)
        assert "was not run" in t and "Mantel-Haenszel" in t and "pooled risk ratio" not in t


@pytest.mark.r
def test_MA030_out_of_date_comes_first_and_a_level_changes_only_the_text(lab):
    p, res = lab.case("rr_reml")
    c = res.values["meta"]
    before = json.dumps(c, sort_keys=True)
    assert result_status(res, p.meta, p.dataset).current
    assert len({text(c, lv) for lv in T.LEVELS}) == 3 and json.dumps(c, sort_keys=True) == before
    for level in T.LEVELS:
        first = T.explain(c, level, Status("stale", ("the data changed after the analysis",)))[0]
        assert first.startswith("This result is out of date: the data changed after the analysis.")


@pytest.mark.r
def test_MA030_ratio_too_large_to_show_is_named_in_words(lab):
    c = copy.deepcopy(contract(lab, "rr_reml"))
    c["main"].update(high=900.0, high_shown=None)
    assert "to a value too large to show" in text(c, "beginner")


# ---- example, lesson, glossary, exercises, routes ---------------------------------------------------------------------

def test_teaching_registry_pins_the_invented_table_and_the_reference():
    reg = json.loads((FIX / "REGISTRY_v180.json").read_text(encoding="utf-8"))
    for ds_id, rel in reg["datasets"].items():
        assert D.DATASETS[ds_id].csv_text().encode("utf-8") == (FIX / rel).read_bytes()
        assert (C.INP / "restraints.csv").read_text(encoding="utf-8").split() == (FIX / rel).read_text(encoding="utf-8").split()
    for rel, meta in reg["references"].items():
        b = (FIX / rel).read_bytes()
        assert hashlib.sha256(b).hexdigest() == meta["sha256"] and (ROOT / meta["script"]).is_file()
        from statexplore.teaching_library.examples_expected_v180 import EXPECTED

        assert EXPECTED == json.loads(b) and all(X.expected()[k] == v for k, v in EXPECTED.items())
    # the approved reference values (handoff), calculated by another program
    ref = json.loads((C.FIX / "reference" / "handoff" / "reference.json").read_text(encoding="utf-8"))["RR_REML"]
    e = X.expected()["ex.META01"]
    for k, r in (("estimate", "mean"), ("ci_low", "lower"), ("ci_high", "upper"), ("pi_low", "pi_low"), ("pi_high", "pi_high")):
        assert math.log(e[k]) == pytest.approx(ref[r], abs=1e-9)


@pytest.mark.r
def test_worked_example_matches_the_reference(lab, tmp_path):
    res = X.run_example(X.EXAMPLES["ex.META01"], lab.session, tmp_path)
    for chk in X.checks("ex.META01"):
        assert X.find_cell(res, chk) == pytest.approx(X.expected()["ex.META01"][chk.name], rel=1e-6, abs=1e-9), chk
    assert XM.is_example_result(res.values["meta"])


def test_lessons_glossary_and_exercises_name_the_page_and_keep_the_refusals():
    lib = load()
    new, old = lib.lessons["method.META01"], lib.lessons["unsupported.meta_analysis"]
    assert new["status"] == "supported" and set(new["routes"]) == set(T.ROUTES) and new["examples"] == ["ex.META01"]
    assert all(lib.lessons_for_route(r) == [new] for r in T.ROUTES)
    assert old["status"] == "unsupported" and old["routes"] == []
    t = json.dumps(old, ensure_ascii=False).lower()
    for word in ("network", "multilevel", "multivariate", "individual participant data", "screening", "grade", "automatic extraction"):
        assert word in t, word
    assert "page meta-analysis" in t and "1.5" not in t and "invented" in json.dumps(new).lower()
    g = next(x for x in lib.glossary if x["term"] == "Meta-analysis")
    assert "Not available" not in g["definition"] and g["see"][0] == "method.META01"
    assert lib.exercises["exr.meta_analysis.quiz"]["lessons"] == ["method.META01"]
    assert lib.exercises["exr.meta_unsupported.dependent"]["lessons"] == ["unsupported.meta_analysis"]
    from statexplore.teaching_library import search

    assert search("forest plot")[0][1] in ("method.META01", "Forest plot")
    assert ("lesson", "unsupported.meta_analysis") == search("network meta-analysis")[0]


@pytest.mark.r
def test_result_opens_the_lesson(lab):
    from statexplore.teaching_library.render import lessons_for_result

    for name, first in (("rr_reml", "meta:binary"), ("or_mh", "meta:mh"), ("generic", "meta:generic")):
        link = lessons_for_result(lab.case(name)[1])
        assert link.routes[0] == first and link.lessons[0] == "method.META01" and link.specific


# ---- Guided Assistant ------------------------------------------------------------------------------------------------

@pytest.fixture
def page_registered(monkeypatch):
    """The page comes from its own registration module; without it a stand-in with the same title is enough here."""
    from statexplore import extensions as ext

    pages = ext.pages()
    if not any(p.title == "Meta-analysis" for p in pages):
        monkeypatch.setattr(ext, "pages", lambda: [*pages, ext.PageEntry(
            "Meta-analysis", "statexplore.gui.pages.assistant_v160:V180AssistantPanel", "CFA / SEM")])


def test_assistant_leads_supported_goals_to_the_page_and_keeps_the_refusals(page_registered):
    from statexplore.analysis import assistant as A
    from statexplore.analysis import assistant_v160 as A6
    from statexplore.analysis import assistant_v170 as A7
    from statexplore.analysis import assistant_v180 as A8

    assert (A8.RULESET_VERSION, A7.RULESET_VERSION, A6.RULESET_VERSION, A.RULESET_VERSION) == ("v180-1", "v170-1", "v160-1", "c07-2")
    leaves = list(A8.iter_leaves())
    assert len(leaves) == 4 + 4 + 3 + 3
    lib = load()
    for leaf in leaves:
        adv = A8.recommend(leaf)
        if leaf["goal"] in ("dependent", "network", "ipd", "rating"):
            assert adv.status == "unsupported" and not adv.recommendations and "Not available" in adv.reason
            assert "Supported alternative" in adv.reason
            continue
        (r,) = adv.recommendations
        assert adv.status == "recommend" and r.target.page == "Meta-analysis" and lib.lessons_for_route(r.target.route)
        assert r.limitations and all("[meta." in x for x in r.not_offered)
        t = " ".join((r.reason, r.estimand, *r.limitations, *adv.caveats)).lower()
        assert [p for p in FORBIDDEN if p in t] == []
    assert A8.recommend({"goal": "pool", "data": "binary", "events": "few"}).recommendations[0].target.route == "meta:mh"
    assert A8.recommend({"goal": "nonsense"}).status == "clarify" and A8.recommend({}).status == "incomplete"


def test_assistant_tab_shows_reason_and_lesson(qapp, page_registered):
    from statexplore.gui.main_window import SECTIONS, MainWindow

    w = MainWindow()
    try:
        tab = w.pages["Guided Assistant"].v180
        w.pages["Guided Assistant"].tabs.setCurrentWidget(tab)
        tab.answer("goal", "network")
        assert tab.advice.status == "unsupported" and "Network meta-analysis is not offered" in tab.status_label.text()
        assert tab.open_buttons == []
        tab.why_btn.click()
        assert w.sidebar.currentRow() == SECTIONS.index("Teaching Studio 2.0")
        assert w.pages["Teaching Studio 2.0"].lesson_id == "unsupported.meta_analysis"
        tab.answer("goal", "pool")
        tab.answer("data", "continuous")
        assert tab.why_btn is None and tab.open_buttons[0][1].page == "Meta-analysis"
        tab.learn_buttons[0][0].click()
        assert w.pages["Teaching Studio 2.0"].lesson_id == "method.META01"
    finally:
        w.close()
