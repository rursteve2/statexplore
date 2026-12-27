"""Guided Assistant: v1.8.0 meta-analysis.

A fourth, separately versioned rule set (the rule sets c07-2, v160-1 and v170-1 stay unchanged). It leads a user with one
result per study to the page Meta-analysis and keeps the refusal, with its reason, for the kinds of evidence synthesis that
are not offered. It never reads the data and never chooses a model: "Open Meta-analysis" only shows the page.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Iterator, Mapping

from .assistant_v160 import Advice, AssistantError, Question, Recommendation, Target

RULESET_VERSION = "v180-1"
LOG_KEY = "assistant_log"
META = "Meta-analysis"
PAGES = (META,)
UNSUPPORTED_LESSON = "unsupported.meta_analysis"

CAVEATS = (
    "The assistant does not look at your data. It uses only your answers.",
    "It does not choose between a common effect and random effects. That follows from your research question, not from Q, I² or "
    "a p value.",
    "A pooled result is an average of studies. It does not show a cause and does not decide about care.",
)

_Q = [
    Question("goal", "What do you want to do? (v1.8.0 meta-analysis)", (
        ("pool", "Combine the results of several independent studies of one question"),
        ("moderator", "Compare groups of studies, or relate the results to one study characteristic"),
        ("asymmetry", "Look at small-study effects (funnel plot)"),
        ("dependent", "Use several results of the same study together (outcomes, time points, arms)"),
        ("network", "Compare more than two treatments across studies"),
        ("ipd", "Analyse the records of the participants of several studies together"),
        ("rating", "Screen publications, extract results automatically, or rate the evidence (GRADE)"))),
    Question("data", "What do you have for each study?", (
        ("binary", "Persons with the event and all persons, for both arms"),
        ("continuous", "Mean, standard deviation and number of persons, for both arms"),
        ("generic", "A published effect with its standard error, variance or confidence interval"))),
    Question("events", "How common are the events?", (
        ("usual", "Every arm of every study has some persons with and some without the event"),
        ("few", "Few events, or a study with no event in an arm"))),
]
QUESTIONS: Mapping[str, Question] = {q.key: q for q in _Q}

_NOT_OFFERED = {
    "dependent": ("Several results of the same study are not independent. Models for them (multilevel, multivariate, robust "
                  "variance) are not offered, and no simpler model is fitted in their place. Supported alternative: choose one "
                  "result per study by a rule written down before you see the results, then use the page Meta-analysis."),
    "network": ("Network meta-analysis is not offered, and separate pairwise results give no ranking. Supported alternative: one "
                "comparison of two treatments on the page Meta-analysis."),
    "ipd": ("A joint analysis of individual participant data is not offered. Supported alternative: analyse each study in the same "
            "way, then enter one estimate with its standard error per study on the page Meta-analysis."),
    "rating": ("Screening, automatic extraction and GRADE ratings are not offered. These are judgments of people. Supported "
               "alternative: enter the study results yourself on the page Meta-analysis and export the table of studies."),
}


def _registered_pages() -> set[str]:
    from .. import extensions as ext

    return {p.title for p in ext.pages()}


def validate_target(t: Target) -> None:
    if t.page not in PAGES or t.page not in _registered_pages():
        raise AssistantError(f"unknown v1.8.0 workspace {t.page!r}")
    from ..teaching_library import load

    if not load().lessons_for_route(t.route):
        raise AssistantError(f"no lesson for teaching route {t.route!r}")


def _ref(rid: str) -> str:
    from .meta.refusals import lookup

    d = lookup(rid)
    return f"{d.reason} [{rid}]; supported alternative: {d.alternative}"


def path(answers: Mapping[str, Any]) -> list[str]:
    a = {k: v for k, v in answers.items() if v not in (None, "", [])}
    if a.get("goal") not in ("pool", "moderator", "asymmetry"):
        return ["goal"]
    keys = ["goal", "data"]
    if a.get("data") == "binary" and a["goal"] == "pool":
        keys.append("events")
    return keys


def next_questions(answers: Mapping[str, Any]) -> list[Question]:
    return [QUESTIONS[k] for k in path(answers) if answers.get(k) in (None, "")]


def _rules(a: dict[str, Any]) -> list[Recommendation]:
    g, d = a["goal"], a["data"]
    route = {"moderator": "meta:moderator", "asymmetry": "meta:small_study"}.get(g) or (
        "meta:mh" if a.get("events") == "few" else f"meta:{d}")
    t = Target(META, "", route)
    validate_target(t)
    measure = {"binary": "Measures: risk ratio, odds ratio or risk difference.",
               "continuous": "Measures: mean difference (same units) or Hedges g (different scales).",
               "generic": "Enter ratios as log ratios with their standard error, or as ratios with symmetric normal limits."}[d]
    assume = ("Every study gives one independent estimate.", "The studies ask the same question with comparable outcomes and times.",
              "The study variances are correct.")
    if g == "moderator":
        return [Recommendation(t, "Subgroups or meta-regression", "one study characteristic that was chosen in advance",
                               "The page shows an estimate per group and a joint test of the difference with one shared "
                               f"between-study variance. {measure}", "the difference of the mean effects between groups of "
                               "studies, or the change per unit of a study characteristic", assume,
                               ("It is an association between studies and does not apply to single persons.",
                                "Only one moderator at a time."), (), (_ref("meta.mod.few"), _ref("meta.mod.common")), "IMPLEMENTED")]
    if g == "asymmetry":
        no = () if d != "binary" else (_ref("meta.egger.measure"),)
        return [Recommendation(t, "Funnel plot and, for mean differences, the Egger test", "at least ten studies for the test",
                               f"The funnel plot shows effect against standard error. {measure}",
                               "the relation between effect and precision of the studies", assume,
                               ("An uneven plot has many possible causes. It does not show that studies are missing.",
                                "Nothing is corrected automatically."), (), no + (_ref("meta.egger.few"),), "IMPLEMENTED")]
    if a.get("events") == "few":
        return [Recommendation(t, "Mantel-Haenszel, or a labelled choice for zero cells", "few events or zero cells",
                               "Mantel-Haenszel pools the original counts for a risk ratio or odds ratio. The page never adds "
                               "0.5 by itself: you choose, and the choice is shown with the result.",
                               "one common ratio, weighted by the counts", assume,
                               ("No between-study variance and no prediction interval with Mantel-Haenszel.",), (),
                               (_ref("meta.sparse.pause"), _ref("meta.sparse.double_zero")), "IMPLEMENTED")]
    return [Recommendation(t, "Pool one estimate per study", "independent studies of one question",
                           f"{measure} Choose random effects if the true effects may differ and you want their mean; choose a common "
                           "effect if you want one weighted average of these studies.",
                           "the mean of the true effects (random effects) or one weighted average (common effect)", assume,
                           ("With few studies the between-study variance is uncertain.",
                            "A prediction interval needs random effects and at least five studies."), (),
                           (_ref("meta.dep.cohort"), _ref("meta.dep.cluster")), "IMPLEMENTED")]


def recommend(answers: Mapping[str, Any]) -> Advice:
    a = {k: v for k, v in answers.items() if v not in (None, "", [])}
    bad = [k for k, v in a.items() if k not in QUESTIONS or v not in {c[0] for c in QUESTIONS[k].choices}]
    if bad:
        return Advice("clarify", "Some answers are not valid: " + ", ".join(sorted(bad)) + ".", caveats=CAVEATS)
    rel = {k: a[k] for k in path(a) if k in a}
    why = [f"{QUESTIONS[k].text} -> {QUESTIONS[k].label(v)}" for k, v in rel.items()]
    if rel.get("goal") in _NOT_OFFERED:
        return Advice("unsupported", "Not available. " + _NOT_OFFERED[rel["goal"]], rationale=tuple(why), caveats=CAVEATS)
    pending = next_questions(rel)
    if pending:
        return Advice("incomplete", "Answer the remaining question(s).", questions=tuple(pending), rationale=tuple(why),
                      caveats=CAVEATS)
    recs = tuple(_rules(rel))
    why.append("recommended: " + ", ".join(f"{r.target.page}:{r.target.route}" for r in recs))
    return Advice("recommend", "Recommendation", recs, rationale=tuple(why), caveats=CAVEATS)


def record(answers: Mapping[str, Any], advice: Advice, chosen: Target | None = None) -> dict[str, Any]:
    return {"time": _dt.datetime.now().isoformat(timespec="seconds"), "ruleset_version": RULESET_VERSION,
            "answers": dict(answers), "status": advice.status, "reason": advice.reason,
            "rationale": list(advice.rationale), "recommended": [r.target.as_dict() for r in advice.recommendations],
            "chosen": chosen.as_dict() if chosen else None}


def iter_leaves(answers: Mapping[str, Any] | None = None) -> Iterator[dict[str, Any]]:
    a = dict(answers or {})
    pend = next_questions(a)
    if not pend:
        yield a
        return
    for v, _lab in pend[0].choices:
        yield from iter_leaves({**a, pend[0].key: v})
