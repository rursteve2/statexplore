"""Versioned supplements to the Statistical Teaching and Reporting Library rev1 (analysis.teaching_cards).

The rev1 library (its cards, its source hash LIBRARY_SHA256 and the card-content hash REV1_CARDS_SHA256 below) is
historical and is never edited. A supplement adds or supersedes teaching text for named, verified routes only; it has
its own identifier and its own content hash, and a report names the supplement it used.

Supplement S1 (owner decision 3, 2026-12-05; C56 survey rank teaching): the design-based rank test as StatExplore runs it
(survey::svyranktest, Lumley & Scott). It applies ONLY to a survey result of the rank analysis whose stored table
matches the eligible route:
  * scores: Wilcoxon (= Kruskal-Wallis), van der Waerden or median;
  * a Taylor-linearisation design or an accepted replicate design (JK1, BRR, bootstrap); JKn / Fay are refused;
  * an outcome with a defined order (continuous, or ordinal with an order) and ONE grouping variable of independent
    groups; the domain is a subset() of the full design;
  * two groups: estimate = difference in mean rank score (comparison minus reference), design-based t on
    df = degf(design) - 1, two-sided, no interval;
  * k >= 3 groups: omnibus F = Chisq / (k - 1) on (k - 1, degf(design) - k + 1), two-sided.
Anything else (pairing, an unordered outcome, JKn / Fay, inconsistent degrees of freedom, a missing table) gets an
explicit refusal of the supplement with the reason; no median difference, ordinary weighted-row test, pairwise
comparison or interval is ever claimed.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Any

from .teaching_cards import CARDS, LIBRARY, LIBRARY_SHA256

# the rev1 card content as shipped since alpha.3 (canonical JSON of CARDS); pinned so that a supplement can never be
# introduced by editing rev1 in place
REV1_CARDS_SHA256 = "3af510a64150741ebb352ea16a37a56d66ec403771baeab2dde34c29777d145a"

SUPPLEMENT_ID = "TRL-rev1-S1"
SUPPLEMENT = (f"{LIBRARY}, supplement S1 ({SUPPLEMENT_ID}: C56 design-based survey rank test, owner decision 3 of "
              "2026-12-05)")

SUPPLEMENT_CARDS: dict[str, dict[str, str]] = {
    "C56": {
        "title": "Survey-weighted ranks (design-based rank test)",
        "purpose": "Compare the distribution of an ordered outcome between independent groups of a complex survey, "
                   "using estimated population ranks and the variance of the survey design.",
        "design": "Lumley-Scott design-based rank test (survey::svyranktest) with Wilcoxon / Kruskal-Wallis, van der "
                  "Waerden or median scores; design weights and design-based variance; the analysed domain is a "
                  "subset of the full design. Ordered outcome (continuous, or ordinal with a defined order); one "
                  "grouping variable of independent groups.",
        "assumptions": "The declared design (weights, PSUs, strata, FPC or accepted replicate weights) describes how "
                       "the sample was drawn; groups are independent (no pairing or repeated measurements); the "
                       "outcome order is meaningful; enough PSUs for the design degrees of freedom.",
        "math": "Ranks are estimated population ranks from the sampling weights, transformed to the chosen scores. "
                "Two groups: estimate = difference in mean rank score (comparison minus reference); t = estimate / "
                "design SE on df = degf(design) - 1; two-sided p. k >= 3 groups: a design-based Wald chi-square of "
                "the group mean scores, reported as F = Chisq / (k - 1) on k - 1 and degf(design) - k + 1 degrees "
                "of freedom; two-sided.",
        "r_pattern": "survey::svyranktest(y ~ group, subset(design, domain), test = \"wilcoxon\")  "
                     "# or \"vanderWaerden\" / \"median\"",
        "results": "Two groups: mean rank-score difference, design t, df, two-sided p; no confidence interval under "
                   "the current contract. Three or more groups: omnibus F, df1, df2, p. Plot candidate: weighted "
                   "distributions by group.",
        "safeguard": "Not an ordinary rank test on weighted rows, not a median difference and not a pairwise "
                     "comparison: a significant omnibus test does not say which groups differ, and no interval is "
                     "reported.",
        "refusals": "Refused: paired or repeated-measures comparisons, unordered (nominal) outcomes or text ordinal "
                    "outcomes without an explicit order, JKn and Fay replicate weights, calibrated / PPS and other "
                    "unqualified designs, one-sided alternatives and intervals.",
        "scope": "C",
    },
}

ELIGIBLE_SCORES = {"wilcoxon": "Wilcoxon (Kruskal-Wallis) rank scores", "vanderWaerden": "van der Waerden normal scores",
                   "median": "median scores"}
REFUSED_REPLICATES = ("JKn", "Fay")
RANK_TABLE = "Design-based rank test"
TWO_GROUP_COLS = ("reference", "comparison", "estimate", "t", "df", "p")
K_GROUP_COLS = ("groups", "chisq", "F", "df1", "df2", "p")


def canonical_sha256(cards: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(cards, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                          .encode("utf-8")).hexdigest()


SUPPLEMENT_SHA256 = "8de87456c46e9964dda1d652516a44592b9876ca0ad9fd5041005611ae48e498"   # canonical_sha256(SUPPLEMENT_CARDS), pinned


@dataclass
class SupplementUse:
    """The S1 decision for one result: `card` when eligible (with result-specific facts), else `refusal`."""
    card_id: str
    card: dict[str, str] | None
    refusal: str = ""
    facts: dict[str, Any] = field(default_factory=dict)


def _num(v: Any) -> float | None:
    if isinstance(v, (list, tuple)) and len(v) == 1:
        v = v[0]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    v = float(v)
    return v if math.isfinite(v) else None


def _table(result, name: str):
    return next((t for t in result.tables if t.name == name), None)


def _row(t) -> dict[str, Any] | None:
    if t is None or len(t.rows) != 1:
        return None
    return dict(zip(t.columns, t.rows[0]))


def survey_rank(result, dataset=None) -> SupplementUse | None:
    """S1 for a survey rank result; None for every other result (rev1 teaching applies unchanged)."""
    inputs = result.inputs if isinstance(result.inputs, dict) else {}
    if result.kind != "survey" or inputs.get("analysis") != "rank":
        return None

    def refuse(why: str) -> SupplementUse:
        return SupplementUse("C56", None, refusal=f"The survey rank teaching supplement ({SUPPLEMENT_ID}) does not "
                                                  f"apply to this result: {why}")

    design = inputs.get("design") if isinstance(inputs.get("design"), dict) else {}
    if any(inputs.get(k) for k in ("paired", "pairing", "pair_id", "repeated")):
        return refuse("paired or repeated-measures comparisons have no design-based rank test here.")
    if design.get("replicate_weights") and design.get("replicate_type") in REFUSED_REPLICATES:
        return refuse(f"{design.get('replicate_type')} replicate weights are not a qualified design for this test.")
    scores = inputs.get("rank_scores")
    if scores not in ELIGIBLE_SCORES:
        return refuse(f"the rank scores ({scores!r}) are not one of the eligible scores (Wilcoxon / Kruskal-Wallis, "
                      "van der Waerden, median).")
    outcome = inputs.get("outcome")
    if dataset is not None and outcome in getattr(dataset, "variables", {}):
        from ..core.variables import Measure, Storage

        v = dataset.var(outcome)
        ordered = ((v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC)
                   or (v.measure is Measure.ORDINAL and (v.storage is Storage.NUMERIC or v.category_order)))
        if not ordered:
            return refuse(f"the outcome {v.display_name} has no defined order (unordered outcome).")
    row = _row(_table(result, RANK_TABLE))
    if row is None:
        return refuse(f"the result has no single-row '{RANK_TABLE}' table.")
    info = _row(_table(result, "Survey design")) or {}
    degf = _num(info.get("design_df"))
    facts: dict[str, Any] = {"scores": scores, "scores_label": ELIGIBLE_SCORES[scores], "design_df": degf,
                             "rows_analysed": _num(info.get("rows_analysed")), "outcome": outcome,
                             "replicate": bool(design.get("replicate_weights")),
                             "replicate_type": design.get("replicate_type")}
    if all(c in row for c in TWO_GROUP_COLS):
        df, t, est = _num(row["df"]), _num(row["t"]), _num(row["estimate"])
        if df is None or t is None or est is None:
            return refuse("the stored estimate, t or df is not a finite number.")
        if degf is not None and df != degf - 1:
            return refuse(f"the stored df ({df:g}) is not degf(design) - 1 = {degf - 1:g}.")
        facts.update(groups=2, reference=str(row["reference"]), comparison=str(row["comparison"]), estimate=est,
                     t=t, df=df, p=_num(row["p"]))
    elif all(c in row for c in K_GROUP_COLS):
        k, chisq, F, df1, df2 = (_num(row[c]) for c in ("groups", "chisq", "F", "df1", "df2"))
        if None in (k, chisq, F, df1, df2) or k < 3:
            return refuse("the stored omnibus statistics are incomplete or not for three or more groups.")
        if df1 != k - 1 or abs(F - chisq / (k - 1)) > 1e-9 * max(1.0, abs(F)):
            return refuse("the stored F is not Chisq / (k - 1) on k - 1 numerator degrees of freedom.")
        if degf is not None and df2 != degf - k + 1:
            return refuse(f"the stored denominator df ({df2:g}) is not degf(design) - k + 1 = {degf - k + 1:g}.")
        facts.update(groups=int(k), chisq=chisq, F=F, df1=df1, df2=df2, p=_num(row["p"]))
    else:
        return refuse(f"the '{RANK_TABLE}' table does not have the columns of an eligible route.")
    return SupplementUse("C56", SUPPLEMENT_CARDS["C56"], facts=facts)


def _v(v: float) -> str:
    """A11: a non-integer number of the supplement text: the display policy at view time (exact view: the stored value),
    the v1.4 text (4 significant digits) in stored / exported text."""
    from ..core import numfmt

    if numfmt.v14_active():
        return f"{v:.4g}"
    return numfmt.raw(v) if numfmt.show_exact() else numfmt.fmt_num(v)


def _g(v: float | None) -> str:
    return "not recorded" if v is None else (f"{int(v):,}" if float(v).is_integer() else _v(v))


def explanation(use: SupplementUse, level: str) -> str:
    """Result-specific teaching text of S1 (method, design, sample, direction, limitations) at a teaching level."""
    if use.card is None:
        return use.refusal
    f = use.facts
    design = (f"replicate weights ({f['replicate_type']})" if f["replicate"] else "Taylor linearisation of the declared "
              "design (weights / PSUs / strata / FPC)")
    out = [f"Method: the Lumley-Scott design-based rank test (survey::svyranktest) with {f['scores_label']}; ranks are "
           f"estimated population ranks from the sampling weights and the variance is the design variance ({design}). "
           "The analysed domain is a subset of the full design, so the design degrees of freedom are those of the "
           f"whole design (degf = {_g(f['design_df'])})."]
    out.append(f"Sample: {_g(f['rows_analysed'])} rows analysed (unweighted count; group sizes are in the data, not "
               "in this result).")
    if f["groups"] == 2:
        sign = ("higher" if f["estimate"] > 0 else "lower" if f["estimate"] < 0 else "neither higher nor lower")
        out.append(f"Direction: the estimate {_v(f['estimate'])} is the difference in mean rank score, comparison "
                   f"({f['comparison']}) minus reference ({f['reference']}); the comparison group tends to have "
                   f"{sign} outcome ranks in the population the weights represent.")
        if level != "beginner":
            out.append(f"Test: design-based t = {_v(f['t'])} on df = degf(design) - 1 = {_g(f['df'])}, two-sided. No "
                       "confidence interval is reported under the current contract.")
    else:
        out.append(f"Test: an omnibus comparison of {f['groups']} groups; it says whether the rank distributions "
                   "differ somewhere, not which groups differ or in which direction.")
        if level != "beginner":
            out.append(f"F = Chisq / (k - 1) = {_v(f['F'])} (Chisq = {_v(f['chisq'])}) on {_g(f['df1'])} and "
                       f"degf(design) - k + 1 = {_g(f['df2'])} degrees of freedom, two-sided.")
    out.append("Limitations: this is not a median difference, not an ordinary rank test on weighted rows and not a "
               "pairwise comparison; no interval is available. " + use.card["refusals"])
    return " ".join(out)


def _insert_before(sections: dict[str, str], anchor: str, name: str, text: str) -> dict[str, str]:
    """`name` placed before `anchor` (a supplement section belongs with the teaching sections, before Methods)."""
    out: dict[str, str] = {}
    for k, v in sections.items():
        if k == anchor:
            out[name] = text
        out[k] = v
    out.setdefault(name, text)
    return out


def apply(result, sections: dict[str, str], level: str, dataset=None) -> dict[str, str]:
    """Add S1 to a rendered report (reporting.render). Sections of other results are returned unchanged."""
    use = survey_rank(result, dataset)
    if use is None:
        return sections
    out = dict(sections)
    name = f"Survey rank test (teaching supplement {SUPPLEMENT_ID})"
    if use.card is None:
        out = _insert_before(out, "Methods", name, use.refusal)
        out["Limitations"] = (out.get("Limitations", "") + " " + use.refusal).strip()
        out["Source"] = out.get("Source", "") + f" Teaching supplement {SUPPLEMENT_ID} refused for this result."
        return out
    card = use.card
    if "What question does this answer?" in out:
        out["What question does this answer?"] = card["purpose"] + " " + out["What question does this answer?"]
    if "Objective and estimand" in out:
        out["Objective and estimand"] = card["design"]
    if "Estimator and table fields" in out:
        tables = out["Estimator and table fields"].partition(" Tables in this result: ")[2]
        out["Estimator and table fields"] = card["results"] + (" Tables in this result: " + tables if tables else "")
    if "Assumptions and diagnostics" in out:
        out["Assumptions and diagnostics"] = card["assumptions"] + " " + out["Assumptions and diagnostics"].lstrip()
    if level != "beginner":
        out["Educational R pattern (illustrative only)"] = (
            card["r_pattern"] + "\n(Illustrative; the exact code that produced these numbers is in View Code.)")
    if level == "advanced":
        out["Mathematical foundation"] = card["math"]
        out["Interpretation safeguard"] = card["safeguard"]
    out = _insert_before(out, "Methods", name, explanation(use, level))
    out["Limitations"] = (out.get("Limitations", "") + " Key caution: " + card["safeguard"] + " "
                          + card["refusals"]).strip()
    out["Source"] = out.get("Source", "").replace("(card none)", "(card C56)") + (
        f" Teaching text for C56 from the {SUPPLEMENT} (content SHA-256 {SUPPLEMENT_SHA256}).")
    return out
