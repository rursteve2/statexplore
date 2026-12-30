"""Typed refusals and check findings of the meta-analysis workspace (v1.8.0).

Every id has a stable name, a visible reason and a safe next step. Ids live here, not in the v1.6.0 REFUSALS hook (its
roster is a historical record). An undeclared id raises KeyError, so nothing is ever shown without a reason.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MetaRefusalDef:
    rid: str
    reason: str
    alternative: str


_DEFS: dict[str, MetaRefusalDef] = {}


def declare(rid: str, reason: str, alternative: str) -> None:
    if not (rid.startswith("meta.") and reason.strip() and alternative.strip()):
        raise ValueError(f"meta refusal {rid!r}: id must start with 'meta.', reason and alternative must not be empty")
    new, old = MetaRefusalDef(rid, reason, alternative), _DEFS.get(rid)
    if old is not None and old != new:
        raise ValueError(f"meta refusal {rid!r} is already declared with different text")
    _DEFS[rid] = new


def lookup(rid: str) -> MetaRefusalDef:
    try:
        return _DEFS[rid]
    except KeyError:
        raise KeyError(f"undeclared meta refusal id {rid!r}") from None


def definitions() -> dict[str, MetaRefusalDef]:
    return dict(_DEFS)


class MetaRefused(ValueError):
    """A typed refusal. `detail` names the concrete cause; `facts` carries machine-readable context (e.g. rows)."""

    def __init__(self, rid: str, detail: str = "", **facts: Any):
        d = lookup(rid)
        self.rid, self.reason, self.alternative, self.detail, self.facts = rid, d.reason, d.alternative, detail, facts
        super().__init__(self.text())

    def text(self) -> str:
        return (self.reason + (f": {self.detail}" if self.detail else "") + f" [{self.rid}]. "
                f"What you can do: {self.alternative}")

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.rid, "reason": self.reason, "detail": self.detail, "alternative": self.alternative,
                "facts": dict(self.facts)}


for _rid, _reason, _alt in (
    # definition and mapping
    ("meta.model.invalid", "The synthesis definition is not valid", "correct the named setting"),
    ("meta.model.layout", "This synthesis was saved in a layout this version cannot read",
     "open the project with the version that saved it"),
    ("meta.map.missing", "A required column is not assigned", "assign the column in the Map step"),
    ("meta.map.unknown", "An assigned column is not in the data", "assign an existing column in the Map step"),
    ("meta.map.direction", "The direction of the comparison is not confirmed",
     "confirm which arm is the intervention in the Map step"),
    ("meta.map.participants", "The data look like one row per participant, not one row per study",
     "use a study-level table, or confirm that every row is a study"),
    ("meta.map.holdout", "A holdout sample is set, so some studies would be left out without a reason",
     "remove the holdout; a synthesis uses all studies"),
    ("meta.decision.unknown", "A saved exclusion does not fit the data any more",
     "check which study was meant and record the exclusion again"),
    ("meta.set.no_change", "None of these studies is in the main analysis, so there is nothing to compare",
     "change or delete the comparison set"),
    ("meta.mh.no_comparison", "The requested comparison methods do not apply to Mantel-Haenszel",
     "use an inverse-variance model to compare them"),
    # rows
    ("meta.row.filtered", "Rows are left out by the project's filters", "change the filters if these studies belong here"),
    ("meta.row.missing", "A needed value is missing", "complete the row, or exclude it with a reason"),
    ("meta.row.not_finite", "A value is not a finite number", "correct the value, or exclude the row with a reason"),
    ("meta.row.count", "A count is negative, not a whole number, or larger than its total",
     "correct the counts, or exclude the row with a reason"),
    ("meta.row.denominator", "An arm has no participants", "correct the total, or exclude the row with a reason"),
    ("meta.row.sd", "A standard deviation is negative", "correct the SD, or exclude the row with a reason"),
    ("meta.row.sd_zero", "The standardized difference is not defined because both SDs are zero",
     "correct the SDs, or exclude the row with a reason"),
    ("meta.row.arm_size", "An arm has fewer than two participants, so its variance cannot be used",
     "correct the size, or exclude the row with a reason"),
    ("meta.row.se", "A standard error or variance is zero or negative",
     "correct the value, or exclude the row with a reason"),
    ("meta.row.ratio", "A ratio is zero or negative, so it has no logarithm",
     "check whether the values are already log ratios, or exclude the row with a reason"),
    ("meta.row.ci_order", "The confidence limits are not in order around the estimate",
     "correct the limits, or exclude the row with a reason"),
    ("meta.row.ci_asymmetric", "The interval is not symmetric on the analysis scale, and rounding of the entered digits "
     "does not explain it", "enter the standard error from the source, or exclude the row with a reason"),
    ("meta.row.ci_precision", "The data do not show how many decimals were published, and the interval is accepted only if "
     "rounding explains why it is off center",
     "state the published decimals, confirm that the entries show all of them, or exclude the row with a reason"),
    ("meta.row.ci_unconfirmed", "Limits can be converted only if they are symmetric normal limits",
     "confirm the kind of interval in the Map step, or enter standard errors"),
    ("meta.map.log_once", "The program takes the logarithm of each published ratio once",
     "check the example; if the values already are logarithms, choose \"Logarithms of ratios\" in the Map step"),
    ("meta.row.overflow", "A value is too large or too small to calculate with",
     "check the units, or exclude the row with a reason"),
    # independence and comparability
    ("meta.dep.cohort", "The same participants appear in more than one included row",
     "keep one row per cohort and exclude the others with a reason"),
    ("meta.dep.control", "Rows share the same control arm", "keep one comparison, or combine the arms before import"),
    ("meta.dep.arm", "The same group of participants is the intervention in one place and the comparison in another",
     "keep one independent comparison and exclude the others with a reason, or state that the name is only a local label"),
    ("meta.dep.same_arm", "A row names the same group as intervention and as comparison",
     "correct the arm names, or exclude the row with a reason"),
    ("meta.dep.arm_similar", "Names of groups differ only in zeros", "use one spelling if they mean the same participants"),
    ("meta.dep.arm_one_side", "Only one of the two columns with group names is assigned",
     "assign the other one too; otherwise a group that is an intervention in one study and a comparison in another is not found"),
    ("meta.dep.report", "Rows come from the same publication",
     "confirm that the cohorts are independent, or exclude rows with a reason"),
    ("meta.dep.report_linked", "Different cohorts come from the same publication",
     "nothing, if the cohorts have no participants in common"),
    ("meta.dep.adjusted", "Declared as adjusted for the study design",
     "check in the source that estimate and standard error are both adjusted; the program cannot check this"),
    ("meta.dep.cluster", "Counts or means of a cluster design are not adjusted for the clusters",
     "enter the design-adjusted estimate with its standard error as a published effect"),
    ("meta.dep.paired", "A paired or crossover design cannot be treated as two independent arms",
     "enter the paired estimate with its standard error as a published effect"),
    ("meta.dep.design", "The meaning of a study design is not known",
     "state for this design whether the arms are independent and whether the estimate is adjusted"),
    ("meta.cmp.outcome", "The included rows measure different outcomes or use different denominators",
     "keep one outcome per synthesis"),
    ("meta.cmp.time", "The included rows have different time points",
     "keep one time window, or record why the time points can be combined"),
    ("meta.cmp.adjustment", "Adjusted and unadjusted estimates are mixed",
     "keep one kind, or record why they can be combined"),
    # sparse data
    ("meta.sparse.pause", "Zero cells make an estimate or its variance unavailable",
     "choose Mantel-Haenszel, a labelled sensitivity that adds 0.5, or exclude the study with a reason"),
    ("meta.sparse.double_zero", "No events in either arm: the study has no information on a relative effect",
     "the row stays listed and does not contribute; a risk difference may be used instead"),
    ("meta.sparse.double_all", "Every participant in both arms had the event: the study does not contribute",
     "the row stays listed and does not contribute"),
    ("meta.sparse.zero_variance", "The sampling variance is zero, so the study cannot be weighted",
     "confirm that such studies are left out"),
    ("meta.mh.not_estimable", "The Mantel-Haenszel estimate does not exist for these counts",
     "show the studies without pooling, or use a risk difference"),
    # analysis
    ("meta.fit.no_study", "No study is included", "include at least one study"),
    ("meta.fit.one_study", "One study cannot be pooled", "read the study's own estimate and interval"),
    ("meta.fit.too_many", "Models are fitted for up to 1,000 studies",
     "divide the question; tables and plots work up to 10,000 studies"),
    ("meta.fit.import_limit", "The study table is limited to 10,000 rows", "divide the table"),
    ("meta.fit.loo_confirm", "Leave-one-out repeats the analysis for every study and takes long above 100 studies",
     "confirm the run, or switch leave-one-out off"),
    ("meta.fit.loo_small", "Leave-one-out needs at least three studies", "read the study table instead"),
    ("meta.fit.failed", "The calculation did not succeed; no result is shown",
     "check extreme variances and units; another method must be chosen deliberately, it is never switched automatically"),
    ("meta.fit.warning", "The statistics package gave a warning; the result is withheld",
     "check extreme variances and units"),
    ("meta.fit.not_highest", "The between-study variance found is not the best solution; the result is withheld",
     "use the labelled DerSimonian-Laird sensitivity and report the reason"),
    ("meta.fit.degenerate", "The standard error is zero, so there is no usable interval",
     "use the modified Knapp-Hartung method"),
    ("meta.fit.mismatch", "The independent check of the study effects does not agree; the result is withheld",
     "report this as a program error"),
    ("meta.pi.unavailable", "No prediction interval", "it needs a random-effects model without moderators and at least "
     "five studies"),
    # moderators and small-study effects
    ("meta.mod.common", "The subgroup test and meta-regression need a random-effects model",
     "read the subgroup estimates as description, or choose random effects"),
    ("meta.mod.few", "Too few studies for this many coefficients (ten studies per coefficient are needed)",
     "read the table and plot as description"),
    ("meta.mod.subgroup", "A subgroup has fewer than two studies", "read the estimates as description"),
    ("meta.mod.one_level", "The moderator has the same value in every study", "choose another moderator"),
    ("meta.mod.similar", "Subgroup names differ only in capital letters", "use one spelling if they mean the same group"),
    ("meta.mod.missing", "Studies without a moderator value are left out of the moderator analysis",
     "complete the values, or accept the smaller set"),
    ("meta.mod.mh", "Moderators are not available with Mantel-Haenszel", "choose a random-effects model"),
    ("meta.egger.measure", "The asymmetry test is offered only for mean differences",
     "read the funnel plot as description"),
    ("meta.egger.few", "The asymmetry test needs at least ten studies", "read the funnel plot as description"),
    ("meta.egger.precision", "All studies have the same precision, so the asymmetry test cannot be calculated",
     "read the funnel plot as description"),
    # state
    ("meta.state.mismatch", "The result belongs to another definition or other data", "run the analysis again"),
    ("meta.state.stale", "A result that is out of date cannot be exported as current", "run the analysis again"),
):
    declare(_rid, _reason, _alt)
