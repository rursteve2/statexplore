"""Alpha.4 Milestone C-07: Guided Analysis Assistant.

Decision table (every leaf of the question tree, plus an independent expected table for the primary recommendation),
contradictions, unknown / unsupported combinations, registry parity, the record, the "necessary questions only" rule,
no data / R / network access, and a GUI smoke test (answer a path, open with a patched confirmation, nothing fitted)."""
from __future__ import annotations

import os
import socket

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from statexplore.analysis import assistant as A  # noqa: E402
from statexplore.core.registry import REGISTRY_VERSION, registry  # noqa: E402

BASE = {"survey": "no", "missing": "none"}


def _leaves():
    return list(A.iter_leaves())


def _ask(**kw):
    return A.recommend({**BASE, **kw})


# ---- decision table: every leaf ----------------------------------------------------------------------------------
def test_every_leaf_is_decided_and_every_target_exists():
    leaves = _leaves()
    assert len(leaves) > 300
    seen_status = set()
    for leaf in leaves:
        adv = A.recommend(leaf)
        seen_status.add(adv.status)
        assert adv.status in ("recommend", "clarify", "unsupported"), (leaf, adv)
        assert A.next_questions(leaf) == [] or adv.status != "recommend"
        if adv.status == "recommend":
            assert adv.recommendations and not adv.questions
            for r in adv.recommendations:
                A.validate_target(r.target)
                assert r.title and r.when and r.reason and r.estimand and r.assumptions and r.limitations
                for alt in r.alternatives:
                    A.validate_target(alt.target)
                    assert alt.target != r.target and alt.why
        else:
            assert adv.reason and not adv.recommendations
            if adv.status == "unsupported":
                assert A.MANUAL_ACCESS in adv.reason          # explicit, with direct manual access
        assert adv.caveats == A.CAVEATS and adv.manual == A.MANUAL_ACCESS
    assert seen_status == {"recommend", "clarify", "unsupported"}


def test_rules_are_deterministic():
    leaves = _leaves()
    assert [A.recommend(x) for x in leaves[:200]] == [A.recommend(dict(x)) for x in leaves[:200]]
    assert A.RULESET_VERSION == "c07-2"          # alpha.5: EXT-A4-10 / EXT-A4-11 rule changes


# Independent expected table (written from the spec / method definitions, not from the rules' code):
# answers -> (status, primary targets)
D = frozenset
TABLE = [
    # compare, independent, continuous
    (dict(objective="compare", outcome="continuous", groups="two", dependence=["independent"], clusters="no",
          concern="none"), ["t_welch"]),
    (dict(objective="compare", outcome="continuous", groups="two", dependence=["independent"], clusters="no",
          concern="unequal_var"), ["t_welch"]),
    (dict(objective="compare", outcome="continuous", groups="two", dependence=["independent"], clusters="no",
          concern="non_normal"), ["mann_whitney"]),
    (dict(objective="compare", outcome="continuous", groups="three_plus", dependence=["independent"], clusters="no",
          concern="none"), ["anova_oneway"]),
    (dict(objective="compare", outcome="continuous", groups="three_plus", dependence=["independent"], clusters="no",
          concern="unequal_var"), ["anova_welch"]),
    (dict(objective="compare", outcome="continuous", groups="three_plus", dependence=["independent"], clusters="no",
          concern="non_normal"), ["kruskal_wallis"]),
    (dict(objective="compare", outcome="continuous", groups="one", clusters="no", shape="none"), ["t_one_sample"]),
    (dict(objective="compare", outcome="continuous", groups="one", clusters="no", shape="non_normal"),
     ["wilcoxon_one_sample"]),
    # paired
    (dict(objective="compare", outcome="continuous", groups="two", dependence=["paired"], shape="none"), ["t_paired"]),
    (dict(objective="compare", outcome="continuous", groups="two", dependence=["paired"], shape="non_normal"),
     ["wilcoxon_paired"]),
    (dict(objective="compare", outcome="continuous", groups="three_plus", dependence=["paired"], shape="none"),
     ["anova_rm"]),
    (dict(objective="compare", outcome="continuous", groups="three_plus", dependence=["paired"], shape="non_normal"),
     ["friedman"]),
    (dict(objective="compare", outcome="binary", groups="two", dependence=["paired"]), ["mcnemar"]),
    (dict(objective="compare", outcome="binary", groups="three_plus", dependence=["paired"]), ["cochran_q"]),
    # EXT-A4-10 (alpha.5): no signed-rank test for ordinal outcomes (registry C31 refuses ordinal inputs)
    (dict(objective="compare", outcome="ordinal", groups="two", dependence=["paired"]), ["sign_paired"]),
    # categorical / count / skewed, independent
    (dict(objective="compare", outcome="binary", groups="two", dependence=["independent"], clusters="no"), ["prop_two"]),
    (dict(objective="compare", outcome="binary", groups="three_plus", dependence=["independent"], clusters="no"),
     ["assoc_table"]),
    (dict(objective="compare", outcome="binary", groups="one", clusters="no"), ["prop_one"]),
    (dict(objective="compare", outcome="nominal", groups="two", dependence=["independent"], clusters="no"),
     ["assoc_table"]),
    (dict(objective="compare", outcome="ordinal", groups="two", dependence=["independent"], clusters="no"),
     ["mann_whitney"]),
    (dict(objective="compare", outcome="ordinal", groups="three_plus", dependence=["independent"], clusters="no"),
     ["kruskal_wallis"]),
    (dict(objective="compare", outcome="count", groups="two", dependence=["independent"], clusters="no",
          dispersion="no"), ["glm_poisson"]),
    (dict(objective="compare", outcome="count", groups="two", dependence=["independent"], clusters="no",
          dispersion="yes"), ["glm_nb2"]),
    (dict(objective="compare", outcome="count", groups="two", dependence=["independent"], clusters="no",
          dispersion="unsure"), ["glm_poisson", "glm_nb2"]),           # conditional, never an automatic switch
    (dict(objective="compare", outcome="skewed", groups="two", dependence=["independent"], clusters="no"),
     ["glm_gamma"]),
    # relationship / prediction
    (dict(objective="relationship", outcome="continuous", clusters="no", predictors="one_numeric", concern="none"),
     ["cor_pair"]),
    (dict(objective="relationship", outcome="continuous", clusters="no", predictors="several", concern="none"), ["lm"]),
    (dict(objective="relationship", outcome="continuous", clusters="no", predictors="several",
          concern="unequal_var"), ["lm_robust"]),
    (dict(objective="relationship", outcome="binary", clusters="no", predictors="several"), ["logistic"]),
    (dict(objective="relationship", outcome="ordinal", clusters="no", predictors="several"), ["ordinal_reg"]),
    (dict(objective="relationship", outcome="nominal", clusters="no", predictors="several"), ["multinom_reg"]),
    (dict(objective="predict", outcome="binary", clusters="no"), ["logistic"]),
    (dict(objective="predict", outcome="continuous", clusters="no", concern="none"), ["lm"]),
    (dict(objective="predict", outcome="skewed", clusters="no"), ["glm_gamma"]),
    # describe
    (dict(objective="describe", outcome="continuous", clusters="no"), ["t_one_sample"]),
    (dict(objective="describe", outcome="binary", clusters="no"), ["prop_one"]),
    # change over time
    (dict(objective="change", outcome="continuous", occasions="two", between="no", shape="none"), ["t_paired"]),
    (dict(objective="change", outcome="continuous", occasions="three_plus", between="no", shape="none"), ["anova_rm"]),
    (dict(objective="change", outcome="continuous", occasions="three_plus", between="yes"), ["anova_mixed"]),
    (dict(objective="change", outcome="binary", occasions="two", between="no"), ["mcnemar"]),
    (dict(objective="change", outcome="ordinal", occasions="three_plus", between="no"), ["friedman"]),
]
WS_TABLE = [   # workspace targets: (answers, [(page, key, estimator)])
    (dict(objective="change", outcome="continuous", occasions="unbalanced"), [(A.MIXED, "gaussian", "mixed")]),
    (dict(objective="change", outcome="binary", occasions="unbalanced"), [(A.MIXED, "binomial", "mixed")]),
    (dict(objective="change", outcome="nominal", occasions="two", between="no"), [(A.MIXED, "multinomial", "mixed")]),
    (dict(objective="relationship", outcome="ordinal", clusters="yes"), [(A.MIXED, "ordinal", "mixed")]),
    (dict(objective="compare", outcome="continuous", groups="two", dependence=["independent"], clusters="yes"),
     [(A.MIXED, "gaussian", "mixed")]),
    (dict(objective="survey", survey="yes", outcome="continuous"), [(A.SURVEY, "mean", "")]),
    (dict(objective="survey", survey="yes", outcome="binary"), [(A.SURVEY, "proportion", "")]),
    # EXT-A4-11 (alpha.5): survey comparisons state the number of groups and the pairing
    (dict(objective="compare", survey="yes", outcome="binary", groups="two", dependence=["independent"]),
     [(A.SURVEY, "crosstab", "")]),
    (dict(objective="relationship", survey="yes", outcome="continuous"), [(A.SURVEY, "linear", "")]),
    (dict(objective="predict", survey="yes", outcome="binary"), [(A.SURVEY, "logistic", "")]),
]


@pytest.mark.parametrize("answers, keys", TABLE)
def test_decision_table_builder(answers, keys):
    adv = _ask(**answers)
    assert adv.status == "recommend", adv
    assert [r.target.production_key for r in adv.recommendations] == keys
    assert all(r.target.page == A.BUILDER for r in adv.recommendations)
    assert len(adv.recommendations) == 1 or all(r.when for r in adv.recommendations)


@pytest.mark.parametrize("answers, targets", WS_TABLE)
def test_decision_table_workspaces(answers, targets):
    adv = _ask(**answers)
    assert adv.status == "recommend", adv
    assert [(r.target.page, r.target.key, r.target.estimator) for r in adv.recommendations] == targets


def test_explanations_come_from_registry_and_cards():
    from statexplore.analysis.teaching_cards import CARDS

    r = _ask(**TABLE[0][0]).recommendations[0]
    cap = registry()["t_welch"]
    assert r.capability_id == cap.capability_id == "C03" and r.estimand == cap.estimand
    assert CARDS["C03"]["assumptions"] in r.assumptions and CARDS["C03"]["safeguard"] in r.assumptions
    assert all(x in r.limitations for x in cap.limitations) and r.feature_status == cap.feature_status.name
    assert [a.target.key for a in r.alternatives] == ["t_independent", "mann_whitney"]
    ws = _ask(objective="change", outcome="continuous", occasions="unbalanced").recommendations[0]
    assert ws.capability_id == "C48" and CARDS["C48"]["assumptions"] in ws.assumptions
    assert [a.target for a in ws.alternatives] == [A.M("gaussian", "gee")]


def test_missing_and_prediction_caveats():
    paired = dict(objective="compare", outcome="continuous", groups="two", dependence=["paired"], shape="none")
    r = A.recommend({**paired, "survey": "no", "missing": "some"}).recommendations[0]
    assert any("complete cases" in x for x in r.limitations)
    assert A.M("gaussian") in [a.target for a in r.alternatives]         # all occasions under MAR, offered, not chosen
    r0 = _ask(**paired).recommendations[0]
    assert not any("complete cases" in x for x in r0.limitations)
    rp = _ask(objective="predict", outcome="binary", clusters="no").recommendations[0]
    assert any("held-out" in x and "causal" in x for x in rp.limitations)


# ---- only necessary questions ---------------------------------------------------------------------------------------
def test_next_questions_ask_only_what_the_path_needs():
    assert [q.key for q in A.next_questions({})] == ["objective"]
    assert [q.key for q in A.next_questions({"objective": "compare"})] == ["survey"]
    assert [q.key for q in A.next_questions({"objective": "compare", "survey": "no"})] == ["outcome"]
    a = {"objective": "compare", "survey": "no", "outcome": "binary", "groups": "two", "dependence": ["paired"]}
    assert [q.key for q in A.next_questions(a)] == ["missing"]       # paired binary: no clusters / concern question
    a = {"objective": "compare", "survey": "no", "outcome": "continuous", "groups": "one"}
    assert [q.key for q in A.next_questions(a)] == ["clusters"]      # one group: no dependence question
    assert A.path({"objective": "survey", "survey": "yes", "outcome": "binary"}) == ["objective", "survey", "outcome",
                                                                                      "missing"]
    # an unsupported or clarification path asks nothing more
    assert A.next_questions({"objective": "change", "survey": "yes", "outcome": "continuous"}) == []
    assert A.next_questions({"objective": "compare", "survey": "unsure"}) == []
    # concern questions appear only for continuous outcomes; the dispersion question only for counts
    for leaf in _leaves():
        p = A.path(leaf)
        if "concern" in p or "shape" in p:
            assert leaf["outcome"] in ("continuous", "skewed")
        if "dispersion" in p:
            assert leaf["outcome"] == "count"


def test_irrelevant_answers_are_ignored_and_noted():
    a = {**BASE, **TABLE[0][0], "occasions": "two", "dispersion": "yes"}
    adv = A.recommend(a)
    assert [r.target.key for r in adv.recommendations] == ["t_welch"]
    assert any("ignored: dispersion, occasions" in x for x in adv.rationale)
    # an irrelevant 'clusters' answer on a paired path does not remove the shape question
    a = {"objective": "compare", "survey": "no", "outcome": "continuous", "groups": "two", "dependence": ["paired"],
         "clusters": "yes"}
    assert [q.key for q in A.next_questions(a)] == ["shape"]


# ---- contradictions, unknown, unsupported ----------------------------------------------------------------------------
def test_contradictions_lead_to_clarification_not_a_fit():
    adv = _ask(objective="compare", outcome="continuous", groups="two", dependence=["independent", "paired"])
    assert adv.status == "clarify" and "both independent and paired" in adv.reason and not adv.recommendations
    adv = A.recommend({"objective": "survey", "survey": "no"})
    assert adv.status == "clarify" and "no survey design" in adv.reason
    # 'paired' with three groups is NOT a contradiction
    adv = _ask(objective="compare", outcome="continuous", groups="three_plus", dependence=["paired"], shape="none")
    assert adv.status == "recommend"
    # a contradiction in an answer the path does not use is not reported
    adv = _ask(objective="compare", outcome="continuous", groups="one", dependence=["independent", "paired"],
               clusters="no", shape="none")
    assert adv.status == "recommend"


@pytest.mark.parametrize("answers, phrase", [
    (dict(objective="compare", outcome="unknown"), "does not guess"),
    (dict(objective="compare", survey="unsure", outcome="continuous"), "cannot be inferred"),
    (dict(objective="relationship", outcome="binary", clusters="unsure"), "cannot be read from the data"),
    (dict(objective="compare", outcome="fancy"), "not one of the offered answers"),
    (dict(objective="compare", colour="blue"), "unknown question"),
])
def test_unknown_answers_ask_for_clarification(answers, phrase):
    adv = _ask(**answers)
    assert adv.status == "clarify" and phrase in adv.reason and not adv.recommendations


@pytest.mark.parametrize("answers, phrase", [
    (dict(objective="relationship", survey="yes", outcome="count"), "count regression"),
    (dict(objective="compare", survey="yes", outcome="count", groups="two", dependence=["independent"]),
     "count regression"),
    (dict(objective="predict", survey="yes", outcome="ordinal"), "ordinal regression"),
    (dict(objective="change", survey="yes", outcome="continuous"), "change over waves"),
    (dict(objective="change", outcome="count", occasions="two", between="no"), "Repeated count"),
    (dict(objective="change", outcome="skewed", occasions="unbalanced"), "Gamma mixed"),
    (dict(objective="compare", outcome="nominal", groups="two", dependence=["paired"]), "Paired / repeated nominal"),
    (dict(objective="compare", outcome="count", groups="one", clusters="no"), "reference rate"),
    (dict(objective="relationship", outcome="count", clusters="yes"), "Clustered count"),
    (dict(objective="describe", outcome="continuous", clusters="yes"), "Cluster-aware"),
])
def test_unsupported_combinations_are_explicit_with_manual_access(answers, phrase):
    adv = _ask(**answers)
    assert adv.status == "unsupported" and phrase in adv.reason and A.MANUAL_ACCESS in adv.reason
    assert not adv.recommendations


# ---- registry parity --------------------------------------------------------------------------------------------------
def test_registry_parity():
    """Every Analysis Builder target the rules can produce is a registry production key with an Analysis Builder entry
    and a teaching card; every workspace target exists in its workspace; unknown targets fail closed."""
    from statexplore.analysis import mixed, survey
    from statexplore.analysis.builders import BY_KEY
    from statexplore.analysis.teaching_cards import CARDS

    targets = set()
    for leaf in _leaves():
        for r in A.recommend(leaf).recommendations:
            targets.add(r.target)
            targets.update(a.target for a in r.alternatives)
    builder = {t.key for t in targets if t.page == A.BUILDER}
    assert builder <= set(registry()) and builder <= set(BY_KEY)
    assert len(builder) >= 40
    for t in targets:
        cid = A.card_id(t)
        if t.page == A.BUILDER:
            cap = registry()[t.key]
            assert cid == cap.capability_id or (cap.capability_id.startswith("L") and cid in CARDS)
        else:
            assert cid in CARDS, t
        if t.page == A.MIXED:
            assert t.key in mixed.FAMILIES and t.estimator in mixed.ESTIMATORS
        if t.page == A.SURVEY:
            assert t.key in survey.KINDS
    assert {t.key for t in targets if t.page == A.SURVEY} == set(survey.KINDS)
    for bad in (A.B("no_such_analysis"), A.M("poisson"), A.S("ratio"), A.Target("Elsewhere", "lm")):
        with pytest.raises(A.AssistantError):
            A.validate_target(bad)


# ---- record ------------------------------------------------------------------------------------------------------------
def test_record_contents():
    answers = {**BASE, **TABLE[0][0]}
    adv = A.recommend(answers)
    rec = A.record(answers, adv, adv.recommendations[0].target)
    assert rec["ruleset_version"] == A.RULESET_VERSION and rec["registry_version"] == REGISTRY_VERSION
    assert rec["answers"]["dependence"] == ["independent"] and rec["answers"]["objective"] == "compare"
    assert rec["status"] == "recommend" and rec["rationale"] == list(adv.rationale) and rec["rationale"]
    assert rec["recommended"] == [{"page": A.BUILDER, "key": "t_welch", "estimator": ""}]
    assert rec["chosen"] == {"page": A.BUILDER, "key": "t_welch", "estimator": ""} and rec["time"]
    import json

    json.dumps(rec)                                         # serialisable into the project file
    ref = A.record({"objective": "survey", "survey": "no"}, A.recommend({"objective": "survey", "survey": "no"}))
    assert ref["status"] == "clarify" and ref["chosen"] is None and ref["recommended"] == []


# ---- offline / no data / no R --------------------------------------------------------------------------------------------
def test_no_network_no_r_no_data(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("the assistant must not open connections or start R")

    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    import subprocess

    monkeypatch.setattr(subprocess, "Popen", boom)
    for leaf in _leaves()[:150]:
        A.recommend(leaf)
    import inspect

    src = inspect.getsource(A)
    for word in ("core.dataset", "import_file", "RWorker", "run_r", "rbridge", "requests", "urllib", "http",
                 "anthropic", "openai"):
        assert word not in src, word


# ---- GUI ---------------------------------------------------------------------------------------------------------------
@pytest.fixture
def window(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from statexplore.gui.main_window import MainWindow
    from statexplore.gui.state import AppState

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "settings"))
    w = MainWindow(AppState())
    yield w
    w.state.dirty = False
    w.state.shutdown_r()
    w.close()


def _answer_path(pg, answers):
    for k, v in answers.items():
        assert pg.boxes[k].isVisibleTo(pg), k            # the question is on the path before it is answered
        pg.answer(k, v)


def test_gui_answer_path_and_open_with_confirmation(window, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QMessageBox

    from statexplore.core.importers import import_file
    from statexplore.core.project import Project
    from statexplore.gui.main_window import SECTIONS
    from statexplore.gui.pages.assistant import LOG_KEY, AssistantPage

    assert SECTIONS.index("Guided Assistant") == SECTIONS.index("Dataset Explorer") + 1
    csv = tmp_path / "d.csv"
    csv.write_text("y,g\n1,a\n2,b\n3,a\n4,b\n", encoding="utf-8")
    window.state.set_project(Project(import_file(csv)))
    pg = window.pages["Guided Assistant"]
    assert isinstance(pg, AssistantPage)
    assert not pg.boxes["groups"].isVisibleTo(pg)          # not needed yet
    _answer_path(pg, {"objective": "compare", "survey": "no", "outcome": "continuous", "groups": "two",
                      "dependence": ["independent"], "clusters": "no", "concern": "none", "missing": "none"})
    assert not pg.boxes["occasions"].isVisibleTo(pg)
    assert pg.advice.status == "recommend" and [t.key for _b, t in pg.open_buttons] == ["t_welch"]

    fits = []
    monkeypatch.setattr(window.state, "run_r", lambda *a, **k: fits.append(a))
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: (asked.append(a), QMessageBox.No)[1])
    btn, target = pg.open_buttons[0]
    btn.click()                                            # declined: nothing happens
    assert asked and window.sidebar.currentRow() != SECTIONS.index("Analysis Builder")
    assert not window.state.project.settings.get(LOG_KEY)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    btn.click()
    assert window.sidebar.currentRow() == SECTIONS.index("Analysis Builder")
    ab = window.pages["Analysis Builder"]
    assert ab.tree.currentItem() is not None and ab.tree.currentItem().data(0, 0x0100) == "t_welch"
    assert fits == [] and not window.state.project.results          # preselected only, never fitted
    log = window.state.project.settings[LOG_KEY]
    assert len(log) == 1 and log[0]["chosen"]["key"] == "t_welch" and log[0]["registry_version"] == REGISTRY_VERSION
    assert log[0]["answers"]["concern"] == "none"

    # workspace targets: Mixed (family + estimator) and Survey (kind), still nothing fitted
    pg.reset()
    assert pg.advice.status == "incomplete" and not pg.boxes["outcome"].isVisibleTo(pg)
    _answer_path(pg, {"objective": "change", "survey": "no", "outcome": "binary", "occasions": "unbalanced",
                      "missing": "some"})
    assert pg.open_target(A.M("binomial", "gee"))
    mx = window.pages["Mixed & Longitudinal Models"]
    assert window.sidebar.currentRow() == SECTIONS.index("Mixed & Longitudinal Models")
    assert mx.family.currentData() == "binomial" and mx.estimator.currentData() == "gee"
    pg.reset()
    _answer_path(pg, {"objective": "survey", "survey": "yes", "outcome": "binary", "missing": "none"})
    assert pg.open_target(pg.open_buttons[0][1])
    assert window.pages["Survey Analysis"].kind.currentData() == "proportion"
    assert fits == [] and not window.state.project.results


def test_gui_contradiction_unsupported_and_manual_access(window):
    from statexplore.gui.main_window import SECTIONS

    pg = window.pages["Guided Assistant"]
    _answer_path(pg, {"objective": "compare", "survey": "no", "outcome": "continuous", "groups": "two"})
    pg.answer("dependence", ["independent", "paired"])
    assert pg.advice.status == "clarify" and not pg.open_buttons
    assert "Clarification" in pg.status_label.text()
    pg.reset()
    _answer_path(pg, {"objective": "relationship", "survey": "yes", "outcome": "count"})
    assert pg.advice.status == "unsupported" and not pg.open_buttons
    pg.manual_btn.click()                                  # direct manual access, no project needed
    assert window.sidebar.currentRow() == SECTIONS.index("Analysis Builder")
