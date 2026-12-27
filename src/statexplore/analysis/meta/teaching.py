"""Plain explanations of a meta-analysis result at three levels (v1.8.0).

Every number in a sentence is a slot filled from the result contract. `trace` names the contract path of each slot, so a
sentence can never state a number that the contract does not hold. Nothing is calculated here except counts, minimum and
maximum over contract values (`resolve` repeats them from the path).

Rules: no cause, no statement that studies are missing or unpublished, no recommendation. A withheld part is named with
its recorded reason. User text (labels, notes, reasons) is not used, except names of comparison sets and column names.
"""
from __future__ import annotations

import re
import string
from dataclasses import dataclass, field
from typing import Any, Callable

from ...core import numfmt

LEVELS = ("beginner", "intermediate", "advanced")
DEFAULT_LEVEL = "intermediate"
# short sentences: two significant digits for estimates and limits, three for the rest; numfmt adds digits when a rounded
# number would cross the null value or merge different numbers
SHORT, FINE = numfmt.Policy(sig=2, floor_decimals=2), numfmt.Policy(sig=3, floor_decimals=2)
PERCENT = numfmt.Policy(sig=3, floor_decimals=1)
NOT_ADVICE = "These numbers describe the studies. They do not show why the results differ, and they are not advice for care."


# ---- sentences with traced slots -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Slot:
    text: str
    path: str
    value: Any


@dataclass(frozen=True)
class Sentence:
    text: str
    slots: tuple[tuple[int, int, Slot], ...] = field(default=())        # start, end, slot


def say(template: str, **slots: Slot) -> Sentence:
    """Fill a template. A field that starts a sentence is capitalized only through the template text itself."""
    out, spans, at = [], [], 0
    for lit, name, _spec, _conv in string.Formatter().parse(template):
        out.append(lit)
        at += len(lit)
        if name is not None:
            s = slots[name]
            out.append(s.text)
            spans.append((at, at + len(s.text), s))
            at += len(s.text)
    return Sentence("".join(out), tuple(spans))


_STEP = re.compile(r"([^.\[\]]+)|\[(\d+|\*)\]")


def _walk(obj: Any, path: str) -> list[Any]:
    vals = [obj]
    for key, idx in _STEP.findall(path):
        nxt: list[Any] = []
        for v in vals:
            if key:
                if key not in v:
                    raise KeyError(path)
                nxt.append(v[key])
            else:
                nxt += list(v) if idx == "*" else [v[int(idx)]]
        vals = nxt
    return vals


def resolve(contract: dict[str, Any], path: str) -> Any:
    """The contract value behind a slot. Forms: `main.estimate_shown`, `compare[0].fit.k`,
    `count:studies?state=included&corrected=True`, `min:leave_one_out.fits[*].fit.estimate_shown`, `max:...`,
    `len:moderator.rows`."""
    op, sep, rest = path.partition(":")
    if not sep:
        return _walk(contract, path)[0]
    if op == "count":
        name, _, cond = rest.partition("?")
        tests = [c.split("=", 1) for c in cond.split("&") if c]
        return sum(all(str(x.get(k)) == v for k, v in tests) for x in _walk(contract, name)[0] or [])
    if op == "len":
        return len(_walk(contract, rest)[0])
    vals = [v for v in _walk(contract, rest) if v is not None]
    return {"min": min, "max": max}[op](vals)


class _C:
    """Reads the contract through paths only."""

    def __init__(self, c: dict[str, Any]):
        self.c = c
        self.syn = c["synthesis"]
        self.ratio = bool(c.get("ratio"))

    def raw(self, path: str) -> Any:
        return resolve(self.c, path)

    def num(self, path: str, kind: str = "estimate", refs: tuple[float, ...] = ()) -> Slot:
        v = self.raw(path)
        return Slot(numfmt.fmt_num(v, kind=kind, refs=refs, policy=PERCENT if kind == "percent" else FINE), path, v)

    def count(self, path: str) -> Slot:
        v = int(self.raw(path))
        return Slot(numfmt.fmt_num(v, kind="count"), path, v)

    def text(self, path: str) -> Slot:
        v = self.raw(path)
        return Slot(re.sub(r"[\x00-\x1f\x7f\u0085\u2028\u2029]+", " ", str(v)).strip(), path, v)

    def level(self, path: str = "level") -> Slot:
        v = self.raw(path)
        return Slot(numfmt.fmt_level(v), path, v)

    def null(self) -> Slot:
        v = self.raw("null")
        return Slot(numfmt.fmt_param(v), "null", v)

    def p(self, path: str, log_path: str | None = None) -> Slot:
        v = self.raw(path)
        lg = self.raw(log_path) if log_path else None
        return Slot(numfmt.p_phrase(v, log10_p=lg), path, v)

    def shown(self, base: str, keys: tuple[str, str, str] = ("estimate_shown", "low_shown", "high_shown"),
              raw: tuple[str, str, str] = ("estimate", "low", "high")) -> dict[str, Slot]:
        """Estimate and limits on the reported scale. A ratio that cannot be written as a number is named in words."""
        d = self.raw(base)
        vals = [d.get(k) for k in keys]
        finite = [v for v in vals if v is not None]
        texts = iter(numfmt.fmt_many(finite, refs=(float(self.c["null"]),), policy=SHORT) if finite else [])
        out = {}
        for name, k, r in zip(("est", "lo", "hi"), keys, raw):
            if d.get(k) is not None:
                out[name] = Slot(next(texts), f"{base}.{k}", d[k])
            else:
                x = d.get(r)
                word = "a value too large to show" if x is not None and x > 0 else "a value too small to show"
                out[name] = Slot(word, f"{base}.{k}", None)
        return out


def _why(c: _C, base: str) -> dict[str, Slot]:
    return {"reason": c.text(f"{base}.reason")}


# ---- words for the measures ------------------------------------------------------------------------------------------

MEASURE = {"RR": "risk ratio", "OR": "odds ratio", "RD": "risk difference", "MD": "mean difference",
           "SMD": "standardized mean difference (Hedges g)", "GEN": "published effect"}
_SIDE = {"RR": ("the risk of the event was {} in the intervention groups than in the comparison groups"),
         "OR": ("the odds of the event were {} in the intervention groups than in the comparison groups"),
         "RD": ("the risk of the event was {} in the intervention groups than in the comparison groups"),
         "MD": ("the mean was {} in the intervention groups than in the comparison groups"),
         "SMD": ("the mean was {} in the intervention groups than in the comparison groups")}


def _direction(c: _C, est: float) -> str:
    m = c.syn["measure"]
    if est == 0:
        return "the estimate shows no difference in either direction"
    if m == "GEN":
        return f"the effect was {'below' if est < 0 else 'above'} the value for no difference"
    return _SIDE[m].format("lower" if est < 0 else "higher")


def _measure(c: _C) -> str:
    if c.syn["measure"] == "GEN":
        return "ratio" if c.ratio else "difference"
    return MEASURE[c.syn["measure"]]


def _covers_null(d: dict[str, Any]) -> bool:
    """Analysis scale: no difference is zero for every measure."""
    return d["low"] <= 0 <= d["high"]


def _null_sentence(c: _C, d: dict[str, Any], level: str) -> Sentence:
    if _covers_null(d):
        tail = "So the data are compatible with no difference, and also with other values in the interval. "
        tail += ("This does not mean that there is no difference." if level == "beginner" else
                 "They do not show that the effect is absent.")
        return say("The interval includes {null}, the value for no difference. " + tail, null=c.null())
    return say("The interval does not include {null}, the value for no difference.", null=c.null())


# ---- parts used by several levels ------------------------------------------------------------------------------------

def _cautions(c: _C, level: str) -> list[Sentence]:
    out: list[Sentence] = []
    k, s, pooled = c.raw("counts.k"), c.syn, c.c["state"] == "fitted"
    if k == 2:
        out.append(Sentence("There are only two studies. The spread between studies is then very uncertain. The interval "
                            "can be far too wide or misleading, so use this result with great caution."))
    elif pooled and k < 5 and s["model"] == "random":
        out.append(say("There are only {k} studies, so the spread between studies is uncertain.", k=c.count("counts.k")))
    if pooled and s["model"] == "random" and c.raw("main.tau2") == 0:
        out.append(Sentence("The estimated spread between studies is zero. This does not show that the true effects are "
                            "equal, because the spread is hard to estimate."))
    path = "count:studies?state=included&corrected=True"
    n = resolve(c.c, path)
    if n:
        out.append(say("Zero cells were corrected in {n} " + ("study" if n == 1 else "studies") + ": half an event was "
                       "added to each of the four cells. This is a labelled sensitivity choice. Compare it with the "
                       "result without " + ("this study." if n == 1 else "these studies."), n=c.count(path)))
    if pooled and s["model"] == "mh":
        out.append(Sentence("The Mantel-Haenszel method pools the original counts. It gives no spread between studies and "
                            "no prediction interval."))
    for rid, words in (("meta.sparse.double_zero", "had no event in either arm"),
                       ("meta.sparse.double_all", "had the event in every participant of both arms")):
        path = f"count:studies?state=not contributing&reason_id={rid}"
        n = resolve(c.c, path)
        if n:
            out.append(say("{n} " + ("study " if n == 1 else "studies ") + words + ". "
                           + ("It is" if n == 1 else "They are") + " listed, but " + ("does" if n == 1 else "do")
                           + " not contribute to the pooled result.", n=c.count(path)))
    path = "count:studies?state=not contributing&reason_id=meta.sparse.zero_variance"
    n = resolve(c.c, path)
    if n:
        tail = (" This can move the pooled difference away from zero." if s["measure"] == "RD" else
                " This can move the pooled ratio away from no difference.")
        out.append(say("{n} " + ("study has" if n == 1 else "studies have") + " a sampling variance of zero and "
                       + ("was" if n == 1 else "were") + " left out." + tail, n=c.count(path)))
    inc = [x for x in c.c["studies"] if x["state"] == "included"]
    if any(x.get("se_range") and (x["se_range"][1] is None or x["se_range"][1] - x["se_range"][0] > 0.2 * x["se"])
           for x in inc):
        out.append(Sentence("For at least one study the entered limits have few digits. Its standard error is therefore "
                            "uncertain."))
    if any(i["id"] == "meta.dep.adjusted" for i in c.c.get("issues") or []):
        out.append(Sentence("At least one estimate is declared as adjusted for its study design. The program cannot check "
                            "this."))
    for rid, words in (("user", " excluded by the user. The reasons are listed with the rows."),
                       ("meta.row.filtered", " left out by the data filter.")):
        path = f"count:studies?state=excluded&reason_id={rid}"
        n = resolve(c.c, path)
        if n:
            out.append(say("{n} " + ("row was" if n == 1 else "rows were") + words, n=c.count(path)))
    return out


def _prediction(c: _C, level: str) -> list[Sentence]:
    p = c.c.get("prediction") or {}
    if c.syn["model"] != "random":
        return []
    if "withheld" in p:
        return [say("A prediction interval is not shown. {reason}: {detail}.", reason=c.text("prediction.withheld.reason"),
                    detail=c.text("prediction.withheld.detail"))]
    x = c.shown("prediction", ("low_shown", "low_shown", "high_shown"), ("low", "low", "high"))
    lead = ("A new, similar study could have a different true effect. The prediction interval for it runs from {lo} to {hi}."
            if level == "beginner" else
            "The {lv} prediction interval for the true effect of a new, similar study runs from {lo} to {hi}.")
    slots = {"lo": x["lo"], "hi": x["hi"], **({} if level == "beginner" else {"lv": c.level()})}
    inc = _covers_null(p)
    return [say(lead, **slots),
            say("The prediction interval " + ("includes" if inc else "does not include") + " {null}.", null=c.null())]


def _heterogeneity(c: _C, level: str) -> list[Sentence]:
    if c.syn["model"] == "mh" or c.raw("main.I2") is None:
        return []
    if level == "beginner":
        return []
    out = [say("I² is {i2}. It is calculated from Q and is the share of the observed variation beyond chance. It is not "
               "the size of the differences between studies.", i2=c.num("main.I2", "percent"))]
    if c.syn["model"] == "random":
        scale = " on the log scale" if c.ratio else ""
        out.append(say("The estimated standard deviation of the true effects (τ) is {tau}" + scale + ".",
                       tau=c.num("main.tau", "se")))
    return out


def _comparisons(c: _C, level: str) -> list[Sentence]:
    out: list[Sentence] = []
    comp = c.c.get("compare") or []
    for i, x in enumerate(comp):
        base = f"compare[{i}].fit"
        if "withheld" in x["fit"]:
            out.append(say("Comparison \"{name}\": no result is shown. {reason}.", name=c.text(f"compare[{i}].name"),
                           **_why(c, f"{base}.withheld")))
        else:
            out.append(say("Comparison \"{name}\": {est} ({lv} CI {lo} to {hi}).", name=c.text(f"compare[{i}].name"),
                           lv=c.level(), **c.shown(base)))
    if out:
        out.append(Sentence("Comparisons do not replace the main result."))
    loo = c.c.get("leave_one_out")
    if loo and "withheld" in loo:
        out.append(say("Leave-one-out is not shown. {reason}.", **_why(c, "leave_one_out.withheld")))
    elif loo and loo.get("fits"):
        good = [f for f in loo["fits"] if "withheld" not in f["fit"]]
        bad = len(loo["fits"]) - len(good)
        if good and not bad and all(f["fit"]["estimate_shown"] is not None for f in good):
            p = "leave_one_out.fits[*].fit.estimate_shown"
            out.append(say("When one study at a time is left out, the pooled estimate stays between {a} and {b}.",
                           a=c.num(f"min:{p}"), b=c.num(f"max:{p}")))
        elif bad:
            out.append(Sentence("At least one leave-one-out analysis has no result. Its table gives the reason."))
    return out


def _moderators(c: _C, level: str) -> list[Sentence]:
    mod = c.c.get("moderator") or {"kind": "none"}
    if mod["kind"] == "none":
        return []
    sub, out = mod["kind"] == "subgroup", []
    if sub and c.c.get("groups"):
        out.append(Sentence("The subgroup estimates are separate analyses. A clear result in one group and an unclear one "
                            "in another do not show that the groups differ."))
    if mod.get("left_out"):
        out.append(say("The moderator analysis uses {n} of {k} studies. The others have no moderator value.",
                       n=c.count("len:moderator.rows"), k=c.count("counts.k")))
    r = c.c.get("regression")
    what = "test of a difference between subgroups" if sub else "meta-regression"
    if r and "withheld" not in r:
        o = r["omnibus"]
        f = "F" if o.get("df2") is not None else "chi-square"
        txt = "The joint " + ("test of a difference between subgroups" if sub else "test of the moderator") + " gave " + f \
            + " = {st}, {p}."
        out.append(say(txt, st=c.num("regression.omnibus.stat", "stat"), p=c.p("regression.omnibus.p")))
        if not sub and level != "beginner":
            scale = " on the log scale" if c.ratio else ""
            out.append(say("The estimate changes by {b} ({lv} CI {lo} to {hi})" + scale + " for each unit of the moderator.",
                           b=c.num("regression.b[1]"), lv=c.level(), lo=c.num("regression.lb[1]"),
                           hi=c.num("regression.ub[1]")))
        out.append(Sentence("This is an association between studies. Studies can differ in other ways too, and the result does "
                            "not apply to single persons."))
    elif r:
        out.append(say(f"The {what} is not shown. " + "{reason}.", **_why(c, "regression.withheld")))
    else:
        for i in range(len(mod.get("withheld") or [])):
            out.append(say(f"The {what} is not shown. " + "{reason}.", **_why(c, f"moderator.withheld[{i}]")))
    return out


def _egger(c: _C, level: str) -> list[Sentence]:
    e = c.c.get("egger")
    if not e:
        return []
    if "withheld" in e:
        return [say("The asymmetry test is not shown. {reason}.", **_why(c, "egger.withheld"))]
    return [say("The Egger test of asymmetry gave an intercept of {b} ({lv} CI {lo} to {hi}, {p}).", b=c.num("egger.b[0]"),
                lv=c.level(), lo=c.num("egger.lb[0]"), hi=c.num("egger.ub[0]"), p=c.p("egger.p[0]")),
            Sentence("Asymmetry has many possible causes, such as real differences between small and large studies. The test "
                     "does not tell which one applies, and nothing was corrected.")]


# ---- the three levels ------------------------------------------------------------------------------------------------

def _method_words(c: _C) -> str:
    return {"random": "random-effects model (REML)", "common": "common-effect model (inverse variance)",
            "mh": "Mantel-Haenszel common-effect method"}[c.syn["model"]]


def _beginner(c: _C) -> list[Sentence]:
    m, x = _measure(c), c.shown("main")
    out = [say("This analysis combines {k} studies.", k=c.count("counts.k")),
           say("On average, " + _direction(c, c.raw("main.estimate")) + f". The pooled {m} is " + "{est}.", est=x["est"]),
           say("The value for no difference is {null}.", null=c.null()),
           say("The {lv} confidence interval runs from {lo} to {hi}. It shows how uncertain the average is.",
               lv=c.level(), lo=x["lo"], hi=x["hi"]),
           _null_sentence(c, c.raw("main"), "beginner")]
    if c.syn["measure"] == "RR":
        out.append(Sentence("Risk is the share of all persons who had the event. A risk ratio compares two such shares. "
                            "Odds are something else: they compare persons with the event to persons without it."))
    elif c.syn["measure"] == "OR":
        out.append(Sentence("Odds compare persons with the event to persons without it. They are not the share of all persons "
                            "who had the event. An odds ratio is often further from the value for no difference than a "
                            "ratio of such shares."))
    elif c.syn["measure"] == "RD":
        out.append(Sentence("Risk is the share of all persons who had the event. The risk difference is one share minus the "
                            "other."))
    elif c.syn["measure"] == "SMD":
        out.append(Sentence("The difference is given in standard deviations, so studies with different scales can be "
                            "compared."))
    if c.syn["model"] == "random":
        out.append(Sentence("The studies may have different true effects. The pooled result is their average, and the result "
                            "may differ in another setting."))
    else:
        out.append(Sentence("The pooled result is one weighted average. It does not show how much the true effects differ "
                            "between settings."))
    return out + _prediction(c, "beginner") + _cautions(c, "beginner") + _moderators(c, "beginner") \
        + _egger(c, "beginner") + [Sentence(NOT_ADVICE)]


def _intermediate(c: _C) -> list[Sentence]:
    m, x = _measure(c), c.shown("main")
    out = [say("Across {k} studies, the pooled " + m + " was {est} ({lv} CI {lo} to {hi}, {p}).", k=c.count("counts.k"),
               lv=c.level(), p=c.p("main.p[0]", "main.log10p[0]"), **x),
           Sentence("On average, " + _direction(c, c.raw("main.estimate")) + "."),
           _null_sentence(c, c.raw("main"), "intermediate"),
           Sentence("Method: " + _method_words(c) + ", " + _interval_words(c) + ".")]
    return out + _prediction(c, "intermediate") + _heterogeneity(c, "intermediate") + _cautions(c, "intermediate") \
        + _comparisons(c, "intermediate") + _moderators(c, "intermediate") + _egger(c, "intermediate") \
        + [Sentence(NOT_ADVICE)]


def _interval_words(c: _C) -> str:
    if c.syn["model"] != "random":
        return "normal confidence limits"
    return {"adhoc": "modified Knapp-Hartung confidence interval", "knha": "plain Knapp-Hartung confidence interval",
            "z": "normal confidence limits"}[c.syn["test"]]


def _advanced(c: _C) -> list[Sentence]:
    s, x, m = c.syn, c.shown("main"), _measure(c)
    scale = "log scale" if c.ratio else "original scale"
    out = [say("Main result for {k} studies: pooled " + m + " {est} ({lv} CI {lo} to {hi}, {p}).", k=c.count("counts.k"), lv=c.level(),
               p=c.p("main.p[0]", "main.log10p[0]"), **x),
           say(f"The analysis uses the {scale}. " + "The estimate there is {b} with a standard error of {se}.",
               b=c.num("main.estimate"), se=c.num("main.se_used", "se")),
           _null_sentence(c, c.raw("main"), "advanced"),
           Sentence("Method: " + _method_words(c) + ", " + _interval_words(c) + ".")]
    if s["model"] != "mh":
        out.append(Sentence({"RR": "The variance of each log risk ratio comes from the four counts of the study.",
                             "OR": "The variance of each log odds ratio is the sum of the inverse cell counts.",
                             "RD": "The variance of each risk difference is the sum of the two binomial variances.",
                             "MD": "The variance of each mean difference uses the separate standard deviation of each arm.",
                             "SMD": "Each Hedges g has the exact small-sample correction. Its variance uses the total sample "
                                    "size and g itself.",
                             "GEN": "The study variances come from the entered standard errors, variances or limits. The program "
                                    "cannot check how they were obtained."}[s["measure"]]))
    if s["model"] == "mh":
        out.append(Sentence("The counts are pooled without a correction. The standard error of the log ratio uses the "
                            + ("Greenland-Robins" if s["measure"] == "RR" else "Robins-Breslow-Greenland") + " formula."))
    else:
        out.append(Sentence("The weight of a study is the inverse of its variance" + (
            " plus τ²" if s["model"] == "random" else "") + ". The weights are treated as known."))
    if s["model"] == "random":
        on = " on the log scale" if c.ratio else ""
        out.append(say("τ² is {t}" + on + " with a standard error of {se}. The confidence interval of the mean does not include the "
                       "uncertainty in τ².", t=c.num("main.tau2"), se=c.num("main.se_tau2", "se"))
                   if c.raw("main.se_tau2") is not None else say("τ² is {t}" + on + ".", t=c.num("main.tau2")))
        if s["test"] != "z":
            floor = (" It is below the lower limit of 1, so 1 was used." if c.raw("main.floor_used") else "") if s["test"] == "adhoc" else \
                " It is used without a lower limit."
            out.append(say("The Knapp-Hartung factor is {f}, with a t distribution on {df} degrees of freedom." + floor,
                           f=c.num("main.factor", "stat"), df=c.num("main.df", "df")))
    if s["model"] != "mh" and c.raw("main.Q") is not None:
        out.append(say("Q is {q} on {df} degrees of freedom ({p}). Q uses inverse-variance weights without τ².",
                       q=c.num("main.Q", "stat"), df=c.num("main.Q_df", "df"), p=c.p("main.Q_p", "main.Q_log10p")))
    out += _heterogeneity(c, "advanced")
    p = c.c.get("prediction") or {}
    out += _prediction(c, "advanced")
    if "low" in p:
        out.append(say("Its half-width combines τ² and the squared standard error, with a t distribution on {df} degrees of "
                       "freedom.", df=c.num("prediction.df", "df")))
    out += _cautions(c, "advanced") + _comparisons(c, "advanced") + _moderators(c, "advanced") + _egger(c, "advanced")
    out.append(Sentence("Q, I² and p values do not decide which model is right. The model follows from the question."))
    out.append(Sentence("The method assumes independent studies, correct study variances, and included studies that represent "
                        "the question. The analysis cannot check the last point."))
    return out + [Sentence(NOT_ADVICE)]


def _single(c: _C, level: str) -> list[Sentence]:
    x = c.shown("single")
    out = [Sentence("Only one study is included. Nothing was pooled."),
           say("Its " + _measure(c) + " is {est} ({lv} CI {lo} to {hi}, normal limits).", lv=c.level(), **x),
           Sentence("In this study, " + _direction(c, c.raw("single.estimate")) + "."),
           _null_sentence(c, c.raw("single"), level),
           Sentence("One study cannot show how results differ between studies.")]
    if level == "advanced":
        out.insert(2, say("On the " + ("log" if c.ratio else "original") + " scale the estimate is {b} with a standard error "
                          "of {se}.", b=c.num("single.estimate"), se=c.num("single.se_used", "se")))
    return out + _cautions(c, level) + [Sentence(NOT_ADVICE)]


def _no_result(c: _C) -> list[Sentence]:
    head = "The analysis was not run, so there is no result." if c.c["state"] == "refused" else \
        "The analysis ran, but its result is not shown."
    out = [Sentence(head)]
    if (c.c.get("refusal") or {}).get("detail"):
        out.append(say("Reason: {reason}: {detail}.", reason=c.text("refusal.reason"), detail=c.text("refusal.detail")))
    else:
        out.append(say("Reason: {reason}.", reason=c.text("refusal.reason")))
    return out + [say("What you can do: {alt}.", alt=c.text("refusal.alternative"))]


def _reversed(contract: dict[str, Any]) -> str:
    from .model import Synthesis

    return Synthesis.from_dict(contract["synthesis"]).reversed_text


def sentences(contract: dict[str, Any], level: str = DEFAULT_LEVEL, status: Any = None) -> list[Sentence]:
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}")
    c = _C(contract)
    build: dict[str, Callable[[_C], list[Sentence]]] = {"beginner": _beginner, "intermediate": _intermediate,
                                                       "advanced": _advanced}
    state = contract.get("state")
    out = build[level](c) if state == "fitted" else _single(c, level) if state == "single" else _no_result(c)
    turned = _reversed(contract)
    if turned and state in ("fitted", "single"):
        out.insert(0, Sentence(turned))
    from ...teaching_library.examples_meta import INVENTED, is_example_result

    if is_example_result(contract):
        out.insert(0, Sentence(INVENTED))
    if status is not None and getattr(status, "state", "") == "stale":
        why = "; ".join(status.reasons) or "the project changed"
        out.insert(0, Sentence(f"This result is out of date: {why}. The numbers below belong to the earlier analysis. Run the "
                               "analysis again before you use them."))
    return out


def explain(contract: dict[str, Any], level: str = DEFAULT_LEVEL, status: Any = None) -> list[str]:
    """Short plain sentences for one level. `status`: `state.result_status(...)`; an out-of-date result says so first."""
    return [s.text for s in sentences(contract, level, status)]


def trace(contract: dict[str, Any], level: str = DEFAULT_LEVEL, status: Any = None) -> list[dict[str, Any]]:
    """Every sentence with its slots: the shown text, the contract path (`resolve`) and the unrounded value."""
    return [{"sentence": s.text, "numbers": [{"start": a, "end": b, "text": x.text, "path": x.path, "value": x.value}
                                             for a, b, x in s.slots]} for s in sentences(contract, level, status)]


# ---- result -> teaching routes ---------------------------------------------------------------------------------------

ROUTES = ("meta:binary", "meta:continuous", "meta:generic", "meta:mh", "meta:moderator", "meta:small_study")


def routes_of(contract: dict[str, Any]) -> list[str]:
    s = contract.get("synthesis") or {}
    out = [f"meta:{s.get('kind', 'binary')}"]
    if s.get("model") == "mh":
        out.insert(0, "meta:mh")
    if s.get("moderator_type", "none") != "none":
        out.append("meta:moderator")
    if s.get("egger"):
        out.append("meta:small_study")
    return out
