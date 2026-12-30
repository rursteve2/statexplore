"""Plain texts of the Meta-analysis page: names, sentences, formulas and column suggestions. No Qt, no statistics beyond
writing out the numbers of a checked row."""
from __future__ import annotations

import math
import re
from typing import Any

from ...analysis.meta import effects as FX
from ...analysis.meta.check import DIGITS_FROM
from ...analysis.meta.model import BINARY_ROLES, CONTINUOUS_ROLES, Synthesis
from ...core import numfmt

STEPS = ("Define", "Map", "Check", "Specify", "Run", "Interpret")
# one choice for the person: kind of data and measure together
MEASURE_CHOICES = (
    ("binary", "RR", "Risk ratio (counts of two groups)"), ("binary", "OR", "Odds ratio (counts of two groups)"),
    ("binary", "RD", "Risk difference (counts of two groups)"),
    ("continuous", "MD", "Mean difference (means and SDs of two groups)"),
    ("continuous", "SMD", "Standardized mean difference, Hedges g (means and SDs of two groups)"),
    ("generic", "GEN", "Published effects with their uncertainty"))
MODEL_TEXT = {
    "random": ("Random effects (REML)", "The true effects may differ between the studies. The result is their average."),
    "common": ("Common effect", "All studies are assumed to estimate one and the same effect."),
    "mh": ("Common effect, Mantel-Haenszel", "One common ratio from the original counts. It can use studies with one zero cell. "
           "For risk ratios and odds ratios.")}
TEST_TEXT = {"adhoc": "Modified Knapp-Hartung (default)", "knha": "Plain Knapp-Hartung", "z": "Normal limits"}
SENS_TEXT = {"DL": "DerSimonian-Laird estimate", "knha": "Plain Knapp-Hartung interval", "z": "Normal limits",
             "common": "Common effect"}
DESIGN_TEXT = (("independent", "Two independent groups"), ("adjusted", "The published effect is adjusted for the design"),
               ("cluster_unadjusted", "Groups or wards were allocated, and the numbers are not adjusted"),
               ("paired", "The same or matched persons are in both groups"))
STATE_TEXT = {"included": "Included", "held": "Needs a choice", "excluded": "Left out by you",
              "not contributing": "Adds no information"}
ROLE_TEXT = {
    "study": "Study name", "event_t": "Events, intervention", "total_t": "Total, intervention",
    "event_c": "Events, comparison", "total_c": "Total, comparison", "mean_t": "Mean, intervention",
    "sd_t": "SD, intervention", "n_t": "Participants, intervention", "mean_c": "Mean, comparison", "sd_c": "SD, comparison",
    "n_c": "Participants, comparison", "yi": "Effect", "se": "Standard error", "vi": "Variance", "ci_low": "Lower limit",
    "ci_high": "Upper limit", "cohort": "Group of participants (cohort)", "report": "Publication",
    "arm_t": "ID of the intervention arm", "arm_c": "ID of the comparison arm", "outcome": "Outcome", "time": "Time point",
    "design": "Study design", "adjustment": "Adjusted or unadjusted", "moderator": "Study feature (moderator)",
    "note": "Note", "risk_of_bias": "Risk of bias"}
ROLE_WHY = {
    "cohort": "finds the same participants in two rows", "report": "finds two rows from one publication",
    "arm_c": "finds a group that is used twice, also as intervention", "arm_t": "finds a group that is used twice, also as comparison",
    "outcome": "finds different outcomes", "time": "finds different time points", "design": "finds cluster and paired designs",
    "adjustment": "finds adjusted and unadjusted effects together", "moderator": "for subgroups or meta-regression",
    "note": "shown with the study", "risk_of_bias": "shown with the study"}
OPTIONAL_ROLES = ("cohort", "report", "arm_t", "arm_c", "outcome", "time", "design", "adjustment", "moderator", "note",
                  "risk_of_bias")
TOO_LARGE = "too large or too small to show"


def state_text(r: Any) -> str:
    return "Left out by a filter" if r.reason_id == "meta.row.filtered" else STATE_TEXT[r.state]


def low(text: str) -> str:
    """For use inside a sentence: "Random effects (REML)" -> "random effects (REML)"; the remark "(default)" goes."""
    return text[:1].lower() + text[1:].replace(" (default)", "")


def num(x: Any) -> str:
    if x is None:
        return "–"
    return numfmt.fmt_num(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else str(x)


def result_texts(c: dict[str, Any]) -> Any:
    """f(record, "estimate" | "low" | "high") -> text, exactly as in the forest plot: one number format for a result."""
    from ...viz import meta_plots

    return meta_plots._texts(c)


_IN_DETAIL = ("meta.row.missing", "meta.row.not_finite")       # their detail lists roles


def plain_detail(rid: str, detail: str, s: Synthesis) -> str:
    """The detail of a finding with names instead of the program's own words."""
    if rid in _IN_DETAIL:
        return ", ".join(f"{ROLE_TEXT[x]}" + (f" (column {s.columns[x]})" if s.columns.get(x) else "") if x in ROLE_TEXT else x
                         for x in detail.split(", "))
    if rid == "meta.mh.no_comparison":
        return ", ".join(SENS_TEXT.get(x, x) for x in detail.split(", "))
    return detail


def finding(i: Any, s: Synthesis, advice: bool = True) -> str:
    from ...analysis.meta.refusals import lookup

    d, detail = lookup(i.rid), plain_detail(i.rid, i.detail, s)
    return d.reason + (f": {detail}" if detail else "") + (f". {d.alternative[0].upper()}{d.alternative[1:]}." if advice else "")


def reason(r: Any, s: Synthesis) -> str:
    """The reason of a checked row, with names instead of role ids."""
    head, sep, detail = r.reason.partition(": ")
    return head + sep + plain_detail(r.reason_id, detail, s) if r.reason_id in _IN_DETAIL and sep else r.reason


def names(s: Synthesis) -> tuple[str, str, str]:
    q = s.question
    return (q.get("intervention", "").strip() or "the intervention", q.get("comparator", "").strip() or "the comparison",
            q.get("outcome", "").strip() or "the outcome")


def estimand(s: Synthesis) -> str:
    """What the number means, and which value means "no difference"."""
    t, c, o = names(s)
    unit = s.question.get("unit", "").strip()
    unit = f" (in {unit})" if unit else ""
    head = {"RR": f"Risk ratio: the risk of {o} with {t}, divided by the risk with {c}.",
            "OR": f"Odds ratio: the odds of {o} with {t}, divided by the odds with {c}. Odds are not the same as risk.",
            "RD": f"Risk difference: the risk of {o} with {t}, minus the risk with {c}.",
            "MD": f"Mean difference: the mean of {o}{unit} with {t}, minus the mean with {c}.",
            "SMD": f"Hedges g: the difference in {o} between {t} and {c}, in units of the standard deviation.",
            "GEN": f"Published effect: the effect on {o} of {t} compared with {c}, "
                   + ("turned around from what the studies report." if s.swap_arms else "as the studies report it.")}[s.measure]
    null = "1 means no difference; below 1 means less" if s.is_ratio else "0 means no difference; below 0 means less"
    out = f"{head} {null} with {t}."
    b = s.question.get("better", "")
    if b:
        side = "below" if b == "lower" else "above"
        out += f" You said that {b} is better, so values {side} {s.null:g} favor {t}."
    return out


def direction(s: Synthesis, row: Any | None) -> str:
    """The comparison in words, with the numbers of one study as an example."""
    t, c, _o = names(s)
    if s.kind == "generic":
        what = "The sign of the published effects is turned around: " if s.swap_arms else ""
        return (f"{what}a value {'above 1' if s.scale == 'ratio' else 'above 0'} in the data means "
                f"{'less' if s.swap_arms else 'more'} with {t} than with {c}.")
    pair = [(s.columns.get(f"{a}_t"), s.columns.get(f"{a}_c")) for a in (("event", "total") if s.kind == "binary" else
                                                                         ("mean", "sd", "n"))]
    tc, cc = [", ".join(x or "?" for x in side) for side in zip(*pair)]
    if s.swap_arms:
        tc, cc = cc, tc
    text = f"Intervention group ({t}): columns {tc}. Comparison group ({c}): columns {cc}."
    if row is not None and row.cells:
        v = row.cells
        if s.kind == "binary":
            text += (f" Example {row.label}: {num(v['event_t'])} of {num(v['total_t'])} with {t}, "
                     f"{num(v['event_c'])} of {num(v['total_c'])} with {c}.")
        else:
            text += f" Example {row.label}: mean {num(v['mean_t'])} with {t}, {num(v['mean_c'])} with {c}."
    return text


def formula(s: Synthesis, r: Any) -> list[str]:
    """From the entered cells of one checked row to its effect, line by line."""
    if r.state == "excluded":
        head = [f"{r.label}: {low(state_text(r))}. {r.reason}" if r.reason_id == "meta.row.filtered" else
                f"{r.label}: left out by you. Reason: {r.reason}"]
    elif r.state != "included":
        head = [f"{r.label}: {low(STATE_TEXT[r.state])}. {reason(r, s)}."]
    else:
        head = []
    if r.yi is None or r.vi is None:
        return head or [f"{r.label}: no effect can be calculated."]
    v, L, n = r.cells, [f"{r.label}"], num
    if s.kind == "binary":
        a, n1, c, n2 = (v[k] for k in BINARY_ROLES)
        if r.corrected:
            L.append("0.5 was added to all four cells of this study.")
            a, n1, c, n2 = a + 0.5, n1 + 1, c + 0.5, n2 + 1
        A, N1, C, N2 = n(a), n(n1), n(c), n(n2)
        if s.measure == "RR":
            L += [f"Risk ratio = ({A} / {N1}) / ({C} / {N2}) = {n(FX.display(r.yi, True))}",
                  f"Variance of its logarithm = 1/{A} − 1/{N1} + 1/{C} − 1/{N2} = {n(r.vi)}"]
        elif s.measure == "OR":
            b, d = n(n1 - a), n(n2 - c)
            L += [f"Odds ratio = ({A} / {b}) / ({C} / {d}) = {n(FX.display(r.yi, True))}",
                  f"Variance of its logarithm = 1/{A} + 1/{b} + 1/{C} + 1/{d} = {n(r.vi)}"]
        else:
            L += [f"Risk difference = {A} / {N1} − {C} / {N2} = {n(r.yi)}",
                  f"Variance = p1 (1 − p1) / {N1} + p2 (1 − p2) / {N2} = {n(r.vi)}"]
    elif s.kind == "continuous":
        m1, s1, n1, m2, s2, n2 = (n(v[k]) for k in CONTINUOUS_ROLES)
        if s.measure == "MD":
            L += [f"Mean difference = {m1} − {m2} = {n(r.yi)}", f"Variance = {s1}² / {n1} + {s2}² / {n2} = {n(r.vi)}"]
        else:
            df = v["n_t"] + v["n_c"] - 2
            sp = math.sqrt(((v["n_t"] - 1) * v["sd_t"] ** 2 + (v["n_c"] - 1) * v["sd_c"] ** 2) / df)
            L += [f"Pooled SD = {n(sp)}", f"Hedges g = {n(FX.j_factor(df))} × ({m1} − {m2}) / {n(sp)} = {n(r.yi)}",
                  f"Variance = 1/{n1} + 1/{n2} + g² / (2 × ({n1} + {n2})) = {n(r.vi)}"]
    else:
        x = r.raw
        ratio = s.scale == "ratio"
        sign = "−" if s.swap_arms else ""
        L.append(f"Effect used = {sign}log({n(x['yi'])}) = {n(r.yi)}" if ratio else f"Effect used = {sign}{n(x['yi'])}"
                 + (f" = {n(r.yi)}" if s.swap_arms else ""))
        if s.uncertainty == "se":
            L.append(f"Variance = {n(x['se'])}² = {n(r.vi)}")
        elif s.uncertainty == "variance":
            L.append(f"Variance = {n(r.vi)} (as entered)")
        else:
            f = "log " if ratio else ""
            L.append(f"Standard error = ({f}{n(x['ci_high'])} − {f}{n(x['ci_low'])}) / (2 × "
                     f"{n(FX.z_value(s.ci_level))}) = {n(r.se)}")
            if r.off_center and abs(r.off_center) > 1e-12:
                L.append(f"The effect is {n(abs(r.off_center))} away from the middle of its limits; rounding explains this.")
            if r.digits_from:
                d = sorted(set(r.digits.values()))
                L.append(f"Decimals of the effect and its limits: {', '.join(str(x) for x in d)} "
                         f"({DIGITS_FROM[r.digits_from]}).")
            if r.se_range:
                L.append(f"Rounding of the entered digits allows a standard error from {n(r.se_range[0])} to "
                         f"{'no upper limit' if r.se_range[1] is None else n(r.se_range[1])}.")
    if r.vi > 0:
        z = FX.z_value(s.level)
        lo, hi = r.yi - z * r.se, r.yi + z * r.se
        a, b = (num(x) if x is not None else TOO_LARGE for x in (FX.display(v, s.is_ratio) for v in (lo, hi)))
        L.append(f"Standard error = {n(r.se)}{' (log scale)' if s.is_ratio else ''}. {100 * s.level:g}% interval of this study: "
                 f"{a} to {b}")
    return head + L


# ---- suggestions from column names -----------------------------------------------------------------------------------

_T = {"t", "trt", "treat", "treated", "treatment", "int", "interv", "intervention", "exp", "experimental", "e", "tx"}
_C = {"c", "ctl", "ctrl", "control", "controls", "con", "comp", "comparator", "comparison", "pla", "placebo"}
_BASE = {"event": {"event", "events", "cases", "responders", "deaths"}, "total": {"total", "totals", "tot"},
         "n": {"n", "size", "participants", "patients"}, "mean": {"mean", "means", "avg", "average"},
         "sd": {"sd", "std", "stdev"}}
_WHOLE = {
    "study": {"study", "study name", "study id", "studlab", "author", "trial", "slab"},
    "cohort": {"cohort", "cohort id", "sample id"}, "report": {"report", "report id", "publication", "pmid", "doi", "citation"},
    "arm_t": {"treatment arm id", "intervention arm id", "arm t", "arm t id"},
    "arm_c": {"control arm id", "comparator arm id", "arm c", "arm c id", "control group id"},
    "outcome": {"outcome", "endpoint"}, "time": {"time", "timepoint", "time point", "timepoint days", "follow up", "follow up days",
                                "followup", "days", "weeks",
                                                "months"},
    "design": {"design", "study design"}, "adjustment": {"adjustment", "adjusted"}, "moderator": {"moderator", "subgroup"},
    "note": {"note", "notes", "comment"}, "risk_of_bias": {"risk of bias", "rob", "bias"},
    "yi": {"yi", "effect", "estimate", "effect size", "es", "te", "logrr", "logor", "loghr", "log rr", "log or", "log hr", "rr",
           "or", "hr"},
    "se": {"se", "sei", "std error", "standard error", "stderr", "se te"}, "vi": {"vi", "var", "variance"},
    "ci_low": {"ci low", "ci lower", "lower", "lcl", "ci lb", "lower ci", "low", "ci l"},
    "ci_high": {"ci high", "ci upper", "upper", "ucl", "ci ub", "upper ci", "high", "ci u"},
    "event_t": {"ai"}, "total_t": {"n1i"}, "event_c": {"ci"}, "total_c": {"n2i"}, "mean_t": {"m1i"}, "sd_t": {"sd1i"},
    "n_t": {"n1i"}, "mean_c": {"m2i"}, "sd_c": {"sd2i"}, "n_c": {"n2i"}}


def _words(name: str) -> list[str]:
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
    return re.sub(r"[^a-z0-9]+", " ", s.casefold()).split()


def _fits(role: str, name: str) -> bool:
    w = _words(name)
    if " ".join(w) in _WHOLE.get(role, ()):
        return True
    if role in (*BINARY_ROLES, *CONTINUOUS_ROLES) and len(w) == 2:
        base, arm = role.rsplit("_", 1)
        kinds = _BASE[base] | (_BASE["n"] if base == "total" else _BASE["total"] if base == "n" else set())
        arms = (_T | {"1"}) if arm == "t" else (_C | {"2", "0"})
        return (w[0] in kinds and w[1] in arms) or (w[1] in kinds and w[0] in arms)
    return False


def suggest(s: Synthesis, columns: list[str]) -> dict[str, str]:
    """Role -> the only column whose name fits. Two fitting columns give no suggestion. Nothing is assigned here."""
    out: dict[str, str] = {}
    for role in (*s.required_roles(), *OPTIONAL_ROLES):
        hit = [c for c in columns if _fits(role, c)]
        if len(hit) == 1 and hit[0] not in out.values():
            out[role] = hit[0]
    return out


def header(s: Synthesis, k: int | None) -> str:
    from ...analysis.meta.model import MEASURE_NAMES

    q = s.question
    what = (f"{q['intervention']} compared with {q.get('comparator') or '?'}: {q.get('outcome') or 'outcome not stated'}"
            if q.get("intervention") else q.get("outcome") or "Question not written yet")
    return (f"{what}  |  {MEASURE_NAMES[s.measure]}  |  {low(MODEL_TEXT[s.model][0])}  |  "
            f"{'studies: not known yet' if k is None else f'{k} studies included'}")
