"""Guided Assistant: v1.9.0 time to an event, counts with many zeros, diagnostic accuracy.

A separately versioned rule set (the rule sets c07-2, v160-1, v170-1 and v180-1 stay unchanged). It leads to the analyses of
the three new families in the Analysis Builder, or gives the reason why a design is not offered. It never reads the data
and fits nothing; opening a recommendation only preselects the analysis.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Iterator, Mapping

from .assistant_v160 import Advice, AssistantError, Question, Recommendation, Target

RULESET_VERSION = "v190-1"
LOG_KEY = "assistant_log"
BUILDER = "Analysis Builder"
PAGES = (BUILDER,)
SURV = ("surv_km", "surv_cif", "surv_cox", "surv_fg", "surv_cox_ss", "surv_aft")
KEYS = (*SURV, "cnt_zi", "cnt_hurdle", "cnt_trunc", "dx_table", "dx_roc")
PRESELECT = True                   # the Analysis Builder opens with the recommended analysis selected (nothing is fitted)
UNSUPPORTED_LESSONS = {"time": "unsupported.survival", "counts": "unsupported.zero_inflated", "accuracy": "unsupported.diagnostic_accuracy"}
UNSUPPORTED_LESSON = "unsupported.survival"

CAVEATS = (
    "The assistant does not look at your data. It uses only your answers.",
    "A relation found in data without random assignment is not proof of an effect.",
    "These analyses do not use survey weights and do not combine imputed data sets. If your data need either, the results here do not apply.",
)

_Q = [
    Question("topic", "What is your question about? (v1.9.0)", (
        ("time", "The time until an event, when some people are not observed until the event"),
        ("counts", "How often something happens, with many zeros or without any zero"),
        ("accuracy", "How well a test or a score detects a condition"))),
    Question("goal", "What do you want to know about the time?", (
        ("describe", "How long it takes until an event, or how likely it is by a certain time, also compared between groups"),
        ("relate", "How several characteristics are related to the rate of the event"),
        ("relate_risk", "How several characteristics are related to the probability of the event, when another event can come first"),
        ("relate_time", "How many times longer or shorter the time to the event is for some people"))),
    Question("rows", "How often can the event happen to one person?", (
        ("one", "Once, or only the first event counts: one row per person or admission"),
        ("repeated", "Several times, and every event counts"))),
    Question("timing", "Is the time of the event known?", (
        ("exact", "Yes, and everybody is observed from the same starting point (day 0)"),
        ("interval", "No, only that it happened between two visits"),
        ("late", "Yes, but some people come under observation later than day 0"))),
    Question("competing", "Can something else happen first and make your event impossible? (Example: discharge before a first restraint)", (
        ("no", "No"), ("yes", "Yes"))),
    Question("known", "When are the characteristics known?", (
        ("start", "At the start of observation, and they stay the same"),
        ("later", "Some are only known later or change during observation"))),
    Question("count_rows", "What is one row in your data?", (
        ("person", "One person with the total count"), ("repeated", "One of several shifts, visits or periods of the same person"))),
    Question("zeros", "How do zeros arise?", (
        ("two", "There are two reasons: some people could not have an event at all, others happened to have none"),
        ("step", "I ask first whether any event happens, and then how many"),
        ("none", "A zero cannot occur, because of how the data were collected"),
        ("one", "One process explains zeros and other counts, or I do not know"))),
    Question("reference", "Do you have a better answer for every person, found without knowing the test?", (
        ("yes", "Yes, a reference with condition present or absent"),
        ("raters", "No, only two raters or tests that are equally good"),
        ("later", "The condition shows only later, and follow-up is incomplete for some people"))),
    Question("cutoff", "What do you have?", (
        ("fixed", "A yes/no test, or a score with a cutoff that was fixed in advance"),
        ("open", "A score, and I want to see all cutoffs"),
        ("compare", "Two scores of the same people, or one score in two groups"))),
]
QUESTIONS: Mapping[str, Question] = {q.key: q for q in _Q}

_NOT_OFFERED = {
    ("rows", "repeated"): ("Models for repeated events are not offered. Supported alternatives: analyse the time to the first event only and say "
                           "so, or count the events and use Poisson or negative binomial regression with the time at risk as the exposure."),
    ("count_rows", "repeated"): ("These models need independent rows. Supported alternatives: add up counts and exposure per person, or use a mixed count "
                                 "model for repeated counts (page Structured Mixed Models)."),
    ("zeros", "one"): ("No special model is needed for zeros alone. Supported alternative: ordinary Poisson or negative binomial regression in the Analysis "
                       "Builder; then compare the observed and the expected number of zeros."),
    ("reference", "raters"): ("Without a reference, accuracy cannot be calculated. Supported alternative: agreement between the two (page Agreement)."),
    ("reference", "later"): ("People with unfinished follow-up must not count as free of the condition. Supported alternative: the analyses of the time to an event "
                             "(first question), with the score as a predictor."),
    ("timing", "interval"): ("Methods for events that are only known to lie between two visits are not offered. Supported alternative: if all "
                             "people had the same visits, analyse whether the event had happened by a fixed visit as a yes or no outcome."),
}


def validate_target(t: Target) -> None:
    from .builders import BY_KEY
    from ..teaching_library import load

    if t.page not in PAGES or t.key not in KEYS or t.key not in BY_KEY:
        raise AssistantError(f"unknown v1.9.0 target {t.page!r} {t.key!r}")
    if not load().lessons_for_route(t.route):
        raise AssistantError(f"no lesson for teaching route {t.route!r}")


def _target(key: str) -> Target:
    t = Target(BUILDER, key, f"registry:{key}")
    validate_target(t)
    return t


def _ref(rid: str) -> str:
    from ..core import refusals

    d = refusals.lookup(rid)
    return f"{d.reason} [{rid}]; supported alternative: {d.alternative}"


def path(answers: Mapping[str, Any]) -> list[str]:
    a = {k: v for k, v in answers.items() if v not in (None, "", [])}
    keys = ["topic"]
    topic = a.get("topic")
    if topic is None:
        return keys
    if topic != "time":
        for k in (("count_rows", "zeros") if topic == "counts" else ("reference", "cutoff")):
            if (keys[-1], a.get(keys[-1])) in _NOT_OFFERED or keys[-1] not in a:
                break
            keys.append(k)
        return keys
    keys.append("goal")
    if "goal" not in a:
        return keys
    for k in ("rows", "timing", *(("competing",) if a["goal"] != "relate_risk" else ()), *(("known",) if a["goal"] != "describe" else ())):
        if (keys[-1], a.get(keys[-1])) in _NOT_OFFERED or keys[-1] not in a:
            break
        keys.append(k)
    return keys


def next_questions(answers: Mapping[str, Any]) -> list[Question]:
    return [QUESTIONS[k] for k in path(answers) if answers.get(k) in (None, "")]


class _Stop(Exception):
    """A combination that is not offered; the text gives the reason and an alternative."""


_ASSUME = ("One independent row per person or admission.", "The same starting point (time 0) for everybody.",
           "Leaving observation is not related to the remaining risk.")


_ROWS = ("Every row is an independent person.",)


def _other(a: dict[str, Any]) -> list[Recommendation]:
    """Counts and diagnostic accuracy."""
    zi, hu, tr, tab, roc = (_target(k) for k in KEYS[len(SURV):])
    if a["topic"] == "counts":
        both = "ratio of mean counts, and the odds of "
        look = "No part alone gives the overall difference. Read the predicted overall means."
        return [{"two": Recommendation(
            zi, "Zero-inflated count model", "a second reason for zeros can be named", "It separates extra zeros from the zeros of the count distribution.",
            both + "an extra zero", _ROWS + ("The second reason for zeros is plausible.",), (look, "The model cannot say who is an extra zero."),
            ((hu, "Hurdle model", "any event first, then how many; no second kind of zero is needed"),), (_ref("n02.zeros.none"),), "IMPLEMENTED"),
            "step": Recommendation(
            hu, "Hurdle count model", "two questions: any event, and how many", "Each step has its own predictors and ratios.", both + "any event",
            _ROWS + ("Positive counts follow the chosen distribution without its zeros.",), (look, "People with events are a selected group."),
            ((zi, "Zero-inflated model", "if zeros have two different reasons"),), (_ref("n02.zeros.none"),), "IMPLEMENTED"),
            "none": Recommendation(
            tr, "Zero-truncated count model", "zeros are impossible by design", "An ordinary count model expects zeros and would be wrong.",
            "ratio of the means before zeros are cut off", _ROWS + ("A zero cannot occur, and you can say why.",),
            ("The data say nothing about people without an event.",), ((hu, "Hurdle model", "if zeros were recorded"),), (_ref("n03.trunc.zeros"), _ref("n03.trunc.reason")),
            "IMPLEMENTED")}[a["zeros"]]]
    care = "Accuracy does not show that using the test helps patients."
    base = _ROWS + ("The reference is right and does not depend on the test.", "People were not selected by their test result.")
    if a["cutoff"] == "fixed":
        return [Recommendation(tab, "Diagnostic accuracy at one cutoff", "one yes/no result per person", "It gives sensitivity, specificity, predictive values and likelihood ratios "
                               "with limits.", "share of people with (or without) the condition whom the test classifies correctly", base,
                               ("Predictive values depend on how common the condition is.", care), ((roc, "ROC curve", "all cutoffs of a score"),),
                               (_ref("d01.reference.unmapped"),), "IMPLEMENTED")]
    return [Recommendation(roc, "ROC curve and AUC" + (" with a comparison" if a["cutoff"] == "compare" else ""), "a score with many values",
                           "It shows sensitivity and specificity for every cutoff" + (" and compares two curves." if a["cutoff"] == "compare" else "."),
                           "probability that a person with the condition has the more positive score", base + ("The direction of the score was fixed in advance.",),
                           ("A best cutoff found in the same data looks too good.", care), ((tab, "Accuracy at one cutoff", "if the cutoff is fixed"),),
                           (_ref("d01.class.empty"),), "IMPLEMENTED")]


def _rules(a: dict[str, Any]) -> list[Recommendation]:
    if a["topic"] != "time":
        return _other(a)
    km, cif, cox, fg, ss, aft = (_target(k) for k in SURV)
    comp, late, later = a.get("competing") == "yes", a["timing"] == "late", a.get("known") == "later"
    if a["goal"] in ("relate_risk", "relate_time") and (late or later) or a["goal"] == "describe" and late and comp:
        raise _Stop("This question cannot be answered here when " + ("people come under observation late" if late else "predictors change during observation")
                    + ". Supported alternative: " + ("cause-specific hazard ratios with Cox regression with late entry or changing predictors."
                                                     if a["goal"] != "describe" else "define a starting point from which everybody is observed, and include only "
                                                     "people without an event at that point."))
    if a["goal"] == "relate_risk":
        return [Recommendation(
            fg, "Fine-Gray model", "another event can come first and you ask who has the event in the end",
            "Its ratio follows the cumulative incidence: above 1 the event is more likely over time, below 1 less likely.",
            "subdistribution hazard ratio", _ASSUME + ("The ratio does not change over time.",),
            ("The size of the ratio is not a risk ratio. Report the cumulative incidence too.", "A lower probability can come from an earlier other event."),
            ((cox, "Cox regression", "the rate of the event among the people still at risk"), (cif, "Cumulative incidence", "the probabilities without a model")),
            (_ref("s04.fg.size"),), "IMPLEMENTED")]
    if a["goal"] == "relate_time":
        return [Recommendation(
            aft, "Accelerated failure time model", "a ratio of times is wanted and a distribution of the times is plausible",
            "A time ratio of 1.5 means that the time to the event is one and a half times as long." + (
                " The other event must be treated as censored, so the times describe a setting without it." if comp else ""),
            "time ratio", _ASSUME + ("The times follow the chosen distribution (Weibull, exponential or log-normal).",),
            ("Predicted times after the last observed time rest on the model only.",), ((cox, "Cox regression", "no distribution has to be chosen"),),
            (_ref("s06.aft.zero_time"),), "IMPLEMENTED")]
    if a["goal"] == "relate" and (late or later):
        return [Recommendation(
            ss, "Cox regression with late entry or changing predictors", "several rows per person, each with a start and an end",
            "People count as at risk from their entry on, and each row uses the values of its own period." + (
                " With a competing event the result is a cause-specific hazard ratio." if comp else ""),
            "ratio of the event rates at the same time, for the current value of a predictor",
            ("Persons are independent, with at most one event each.", "Every value is known at the start of its row."),
            ("The program cannot see whether a value was known in time.", "A change can be a sign that the event is near."),
            ((km, "Survival curves", "curves with late entry, without predictors"),), (_ref("s05.ss.overlap"), _ref("s05.ss.future")), "IMPLEMENTED")]
    if a["goal"] == "relate":
        return [Recommendation(
            cox, "Cox regression (hazard ratios)", "one or more predictors that are known at the start",
            "It uses the time of everybody, also of people without the event." + (
                " With a competing event the result is a cause-specific hazard ratio." if comp else ""),
            "ratio of the event rates among the people still at risk, assumed constant over time",
            _ASSUME + ("Hazard ratios do not change over time.",),
            ("A hazard ratio is not a ratio of probabilities or of times.", "It needs enough events, not only enough people.")
            + (("It does not say how the probability of the event changes. Look at cumulative incidence too.",) if comp else ()),
            ((cif, "Cumulative incidence", "the probability of the event while the other event can come first"),) if comp else
            ((km, "Survival curves", "the curves themselves, without adjustment"),),
            (_ref("s03.cox.monotone"),), "IMPLEMENTED")]
    if comp:
        return [Recommendation(
            cif, "Cumulative incidence with a competing event", "another event can come first and prevent the event",
            "It gives the observed risk. A survival curve that treats the other event as censored would show a higher risk.",
            "probability that the event has happened by a given time, with the competing event present",
            _ASSUME + ("The two events exclude each other as the first event.",),
            ("No test between groups.", "A lower curve can mean that the other event comes earlier. Look at both events."),
            ((cox, "Cox regression", "cause-specific hazard ratios, adjusted for other variables"),), (_ref("s01.km.competing"),), "IMPLEMENTED")]
    return [Recommendation(
        km, "Survival curves and log-rank test", "one event, and nothing else can prevent it",
        "The curves use the time of everybody, also of people without the event. The log-rank test compares groups over the whole period.",
        "probability of being without the event up to a given time", _ASSUME,
        ("The log-rank test gives no size of a difference.", "There is no median if the curve does not reach one half.")
        + (("Give the time of entry, so that people count as at risk only from then on.",) if late else ()),
        ((cox, "Cox regression", "the size of a difference, or an adjustment for other variables"),), (_ref("s01.km.competing"),), "IMPLEMENTED")]


def recommend(answers: Mapping[str, Any]) -> Advice:
    a = {k: v for k, v in answers.items() if v not in (None, "", [])}
    bad = [k for k, v in a.items() if k not in QUESTIONS or v not in {c[0] for c in QUESTIONS[k].choices}]
    if bad:
        return Advice("clarify", "Some answers are not valid: " + ", ".join(sorted(bad)) + ".", caveats=CAVEATS)
    rel = {k: a[k] for k in path(a) if k in a}
    why = [f"{QUESTIONS[k].text} -> {QUESTIONS[k].label(v)}" for k, v in rel.items()]
    stop = next((_NOT_OFFERED[x] for x in rel.items() if x in _NOT_OFFERED), None)
    if stop:
        return Advice("unsupported", "Not available. " + stop, rationale=tuple(why), caveats=CAVEATS)
    pending = next_questions(rel)
    if pending:
        return Advice("incomplete", "Answer the remaining question(s).", questions=tuple(pending), rationale=tuple(why), caveats=CAVEATS)
    try:
        recs = tuple(_rules(rel))
    except _Stop as e:
        return Advice("unsupported", "Not available. " + str(e), rationale=tuple(why), caveats=CAVEATS)
    why.append("recommended: " + ", ".join(f"{r.target.page}:{r.target.key}" for r in recs))
    return Advice("recommend", "Recommendation", recs, rationale=tuple(why), caveats=CAVEATS)


def record(answers: Mapping[str, Any], advice: Advice, chosen: Target | None = None) -> dict[str, Any]:
    return {"time": _dt.datetime.now().isoformat(timespec="seconds"), "ruleset_version": RULESET_VERSION, "answers": dict(answers),
            "status": advice.status, "reason": advice.reason, "rationale": list(advice.rationale),
            "recommended": [r.target.as_dict() for r in advice.recommendations], "chosen": chosen.as_dict() if chosen else None}


def iter_leaves(answers: Mapping[str, Any] | None = None) -> Iterator[dict[str, Any]]:
    a = dict(answers or {})
    pend = next_questions(a)
    if not pend:
        yield a
        return
    for v, _lab in pend[0].choices:
        yield from iter_leaves({**a, pend[0].key: v})
