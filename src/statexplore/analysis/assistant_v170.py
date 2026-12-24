"""Guided Assistant: v1.7.0 CFA / SEM (workstream integ).

A third, separately versioned rule set (v1.6.0 versioning rule: the inherited rule set c07-2 and the v1.6.0 rule set
v160-1 stay byte-identical; a new method family gets its own rule set and tab). It routes a user to the CFA / SEM
workspace and explains each recommendation (estimand, assumptions, limitations, teaching route) and the refused
neighbours with their typed SEM refusal ids (analysis/sem/refusals.py). Like the other rule sets it never reads the
data, never fits, selects or recodes anything: "Open CFA / SEM" only shows the workspace after confirmation.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Iterator, Mapping

from .assistant_v160 import Advice, AssistantError, Question, Recommendation, Target

RULESET_VERSION = "v170-1"
LOG_KEY = "assistant_log"
SEM = "CFA / SEM"
FACTOR = "Factor Analysis"
PAGES = (SEM, FACTOR)

CAVEATS = (
    "The assistant does not look at your data: the measurement level of the items, the groups and the missing-data "
    "situation are what you declared.",
    "It never builds the model for you: the workspace opens empty and you specify the factors, paths and options.",
    "A well-fitting model is not proof that it is correct, observational paths are not proof of causation, and an "
    "indirect association is not causal mediation.",
)

_Q = [
    Question("goal", "What do you want to do? (v1.7.0 CFA / SEM)", (
        ("cfa", "Test a factor structure you specified in advance (confirmatory factor analysis)"),
        ("explore", "Find out how many factors there are / which items belong together"),
        ("paths", "Estimate regressions among observed variables or latent factors (path / structural model)"),
        ("mediation", "Estimate an indirect association X -> M -> Y (mediation)"),
        ("groups", "Check whether a measurement model is the same in two or more groups (invariance)"),
        ("moderation", "Test an interaction between latent factors (latent moderation)"))),
    Question("items", "How are the indicators measured?", (
        ("continuous", "Continuous (or Likert items you deliberately analyse as continuous)"),
        ("ordinal", "Ordinal categories analysed as ordered (few categories)"))),
    Question("missing", "Are values missing?", (
        ("none", "No (or only a few incomplete rows)"),
        ("some", "Yes: some values are missing (assumed missing at random)"))),
]
QUESTIONS: Mapping[str, Question] = {q.key: q for q in _Q}


def _registered_pages() -> set[str]:
    from .. import extensions as ext

    return {p.title for p in ext.pages()}


def validate_target(t: Target) -> None:
    if t.page not in PAGES or t.page not in _registered_pages():
        raise AssistantError(f"unknown v1.7.0 workspace {t.page!r}")
    if t.route:
        from ..teaching_library import load

        if not load().lessons_for_route(t.route):
            raise AssistantError(f"no lesson for teaching route {t.route!r}")


def _ref(rid: str) -> str:
    from .sem import refusals as SR
    from .sem import cfa_copy, invariance, modindex, nested  # noqa: F401  (register their SEM refusal ids)

    d = SR.definitions().get(rid)
    if d is None:
        raise AssistantError(f"undeclared SEM refusal id {rid!r}")
    return f"{d.reason} [{rid}]; supported alternative: {d.alternative}"


def _rec(t: Target, title: str, when: str, reason: str, estimand: str, assumptions: tuple[str, ...],
         limitations: tuple[str, ...], alts: tuple[tuple[Target, str, str], ...] = (),
         not_offered: tuple[str, ...] = ()) -> Recommendation:
    validate_target(t)
    for a, _t, _w in alts:
        validate_target(a)
    return Recommendation(t, title, when, reason, estimand, assumptions, limitations, alts, not_offered,
                          "IMPLEMENTED")


def path(answers: Mapping[str, Any]) -> list[str]:
    a = {k: v for k, v in answers.items() if v not in (None, "", [])}
    keys = ["goal"]
    g = a.get("goal")
    if g is None or g in ("explore", "moderation"):
        return keys
    for k in ("items", "missing"):
        keys.append(k)
        if k not in a:
            return keys
    return keys


def next_questions(answers: Mapping[str, Any]) -> list[Question]:
    return [QUESTIONS[k] for k in path(answers) if k not in answers or answers[k] in (None, "")]


def _estimation(a: dict[str, Any]) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    if a["items"] == "ordinal":
        not_off = (_ref("sem.options.ordinal_fiml"),) if a["missing"] == "some" else ()
        return ("WLSMV (ordered indicators: thresholds, polychoric correlations; complete cases only)",
                ("Ordered items are coarse versions of normally distributed latent responses.",) +
                (("Rows with missing values are excluded (listwise); FIML is not offered for ordered items.",)
                 if a["missing"] == "some" else ()), not_off)
    if a["missing"] == "some":
        return ("ML or MLR with full-information ML (FIML) for the missing values",
                ("Values are missing at random given the modelled variables (FIML).",), ())
    return ("ML (or MLR when the items are clearly non-normal)",
            ("Approximately multivariate normal indicators for ML; MLR gives robust SEs and a scaled test.",), ())


def _rules(a: dict[str, Any]) -> list[Recommendation]:
    g = a["goal"]
    if g == "explore":
        return [_rec(Target(FACTOR, "fa_efa", "registry:fa_efa"), "Exploratory factor analysis",
                     "the number of factors or the item assignment is not specified in advance",
                     "Explore the structure first (retention evidence, EFA). A CFA tests a structure you specify; "
                     "testing it on the same cases that suggested it is not an independent confirmation (the CFA / "
                     "SEM workspace warns when the cases overlap).",
                     "the exploratory factor structure of the items (no test of a prespecified model)", (),
                     ("Rotations are not unique; nothing is selected automatically.",),
                     ((Target(SEM, "", "sem:cfa"), "CFA / SEM", "then copy the EFA explicitly into a CFA "
                       "('Copy to CFA / SEM…' on the Factor Analysis page) and confirm it on new or held-out "
                       "cases"),))]
    if g == "moderation":
        return [_rec(Target(SEM, "", "sem:latent"), "CFA / SEM (latent moderation is not offered)",
                     "an interaction of latent factors",
                     "Latent interactions (XWITH, products of factors) are deferred in v1.7.0: they are refused and "
                     "no reduced model is fitted in their place. Latent mediation and group comparisons are "
                     "available.", "not offered", (),
                     ("Latent moderation is deferred to a later version.",),
                     not_offered=(_ref("sem.model.latent_interaction"),))]
    est, assum, not_off = _estimation(a)
    base_assum = ("The model is correctly specified: every relation not drawn is fixed at zero.",
                  "Observations are independent (no clustering, weights or survey design are modelled).") + assum
    design_refusals = (_ref("sem.options.design_not_supported"),)
    if g == "cfa":
        return [_rec(Target(SEM, "", "sem:ordered" if a["items"] == "ordinal" else "sem:cfa"),
                     "Confirmatory factor analysis", "a factor structure specified before seeing these data",
                     f"Specify each factor's indicators in the guided builder, the diagram or as syntax; estimation: "
                     f"{est}. Admissibility (convergence, identification, Heywood cases) is checked before any "
                     "interpretation; fit indices are described with their variants, without universal cut-offs.",
                     "loadings, factor (co)variances and residual variances of the specified measurement model",
                     base_assum, ("Reliability / AVE / HTMT describe the measurement; they do not validate a clinical "
                                  "measure.", "Modification indices are exploratory prompts, applied only after "
                                  "your explicit confirmation as a new model version."),
                     ((Target(FACTOR, "fa_efa", "registry:fa_efa"), "Exploratory factor analysis",
                       "when the structure is not specified in advance"),),
                     not_off + design_refusals)]
    if g == "paths":
        return [_rec(Target(SEM, "", "sem:path"),
                     "Path analysis / structural equation model", "regressions among observed variables or factors",
                     f"Recursive path models with observed and latent variables; estimation: {est}. Cycles and a "
                     "covariance beside a directed path are refused.",
                     "regression paths (associations under the assumed model) and their standardized values",
                     base_assum, ("Observational paths are associations, not proof of causation.",),
                     not_offered=(_ref("sem.model.nonrecursive"), _ref("sem.model.latent_interaction")) + not_off)]
    if g == "mediation":
        return [_rec(Target(SEM, "", "sem:defined"), "Mediation (indirect, direct and total effects)",
                     "X -> M -> Y with observed or latent variables, parallel or serial mediators",
                     "The mediation builder names every indirect effect, the direct and the total effect; delta-method "
                     "SEs by default, seeded percentile bootstrap intervals for complete-case single-group ML.",
                     "indirect / direct / total associations defined from the fitted paths", base_assum,
                     ("An indirect association is causal mediation only under strong, untestable assumptions (no "
                      "unmeasured confounding of any path, correct temporal order).",
                      "Bootstrap intervals are percentile only (no BCa)."),
                     not_offered=(_ref("sem.bootstrap.unsupported_route"),) + not_off)]
    if g == "groups":
        return [_rec(Target(SEM, "", "sem:multigroup"), "Multigroup CFA and measurement invariance",
                     "the same measurement model in two or more groups",
                     "Choose a group variable, then run the invariance sequence (configural, metric, scalar, optional "
                     "strict; ordered items: Wu & Estabrook) with explicit partial releases. Latent means are "
                     "compared only after the gate (equal intercepts / thresholds, two anchor items per factor).",
                     "differences in loadings / intercepts / thresholds across groups and, after the gate, latent "
                     "mean differences", base_assum + ("Groups are independent samples.",),
                     ("The app never declares that invariance holds: the tests are read with the per-group "
                      "estimates.",),
                     not_offered=(_ref("sem.invariance.latent_means_not_comparable"),) + not_off)]
    raise AssistantError(f"no rule for goal {g!r}")


def _has(rid: str) -> bool:
    from .sem import refusals as SR

    return rid in SR.definitions()


def recommend(answers: Mapping[str, Any]) -> Advice:
    a = {k: v for k, v in answers.items() if v not in (None, "", [])}
    bad = [k for k in a if k not in QUESTIONS] + [k for k, v in a.items() if k in QUESTIONS
                                                    and v not in {c[0] for c in QUESTIONS[k].choices}]
    if bad:
        return Advice("clarify", "Some answers are not valid: " + ", ".join(sorted(set(bad))) + ".", caveats=CAVEATS)
    keys = path(a)
    rel = {k: a[k] for k in keys if k in a}
    why = [f"{QUESTIONS[k].text} -> {QUESTIONS[k].label(v)}" for k, v in rel.items()]
    pending = [QUESTIONS[k] for k in keys if k not in rel]
    if pending:
        return Advice("incomplete", "Answer the remaining question(s).", questions=tuple(pending),
                      rationale=tuple(why), caveats=CAVEATS)
    recs = tuple(_rules(rel))
    why.append("recommended: " + ", ".join(f"{r.target.page}:{r.target.key or r.target.route}" for r in recs))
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
