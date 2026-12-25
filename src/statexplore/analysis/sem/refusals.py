"""Typed refusals of the v1.7.0 CFA/SEM workspace.

Every refusal has a stable id, a visible reason and a supported alternative (the v1.6.0 refusal pattern of
core.refusals), but SEM ids live in THIS registry, not in the v1.6.0 extensions REFUSALS hook: the v1.6.0 route roster
and capability register are historical records and must not grow. A later workstream adds its ids with
`declare(...)` at import time of its own module (see docs/v1.7.0/SEM_API.md, "Adding a refusal"); an undeclared id
raises KeyError (fail closed), so code can never show an id that has no reason and alternative.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SemRefusalDef:
    rid: str
    reason: str
    alternative: str


_DEFS: dict[str, SemRefusalDef] = {}


def declare(rid: str, reason: str, alternative: str) -> None:
    """Register a refusal id. Re-declaring an id with different text raises (two owners of one id)."""
    if not (rid.startswith("sem.") and reason.strip() and alternative.strip()):
        raise ValueError(f"SEM refusal {rid!r}: id must start with 'sem.' and reason / alternative must be non-empty")
    new = SemRefusalDef(rid, reason, alternative)
    old = _DEFS.get(rid)
    if old is not None and old != new:
        raise ValueError(f"SEM refusal {rid!r} is already declared with different text")
    _DEFS[rid] = new


def lookup(rid: str) -> SemRefusalDef:
    try:
        return _DEFS[rid]
    except KeyError:
        raise KeyError(f"undeclared SEM refusal id {rid!r}") from None


def definitions() -> dict[str, SemRefusalDef]:
    return dict(_DEFS)


class SemRefused(ValueError):
    """A typed SEM refusal. `detail` names the concrete cause (name, line, option); reason and alternative always come
    from the registry. `facts` carries machine-readable context (e.g. line / column of a syntax error)."""

    def __init__(self, rid: str, detail: str = "", **facts: Any):
        d = lookup(rid)
        self.rid, self.reason, self.alternative, self.detail, self.facts = rid, d.reason, d.alternative, detail, facts
        super().__init__(self.text())

    def text(self) -> str:
        return (f"{self.reason}" + (f": {self.detail}" if self.detail else "") + f" [{self.rid}]. "
                f"Supported alternative: {self.alternative}")

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.rid, "reason": self.reason, "detail": self.detail, "alternative": self.alternative,
                "facts": {k: v for k, v in self.facts.items() if isinstance(v, (str, int, float, bool, type(None)))}}


_LAT_MOD = ("latent moderation (interactions between latent variables) is deferred in v1.7.0 (owner decision "
            "OWN-170-01): it needs a separate estimation and validation plan. The model was NOT fitted, and no reduced "
            "model without the interaction was fitted in its place; your model text is kept unchanged")

for _rid, _reason, _alt in (
    # ---- syntax allowlist ----
    ("sem.syntax.parse_error", "the model syntax could not be read",
     "correct the statement; each line is one of: factor =~ indicators, outcome ~ predictors, a ~~ b, y ~ 1, "
     "name := expression, or a constraint (==, <, >)"),
    ("sem.syntax.operator_not_allowed", "this operator is not in the supported model syntax",
     "use only =~ ~ ~~ ~1 := == < > (thresholds, formative <~ and other lavaan operators are not offered)"),
    ("sem.syntax.modifier_not_allowed", "this parameter modifier is not in the supported model syntax",
     "use a number (fixed value), NA (free), a label, start(value) or c(...) of these per group"),
    ("sem.syntax.free_form", "the text contains R code or characters outside the model syntax; nothing is evaluated "
     "as R code", "write the model with variable / factor names, the listed operators and modifiers only"),
    ("sem.syntax.duplicate", "the same parameter is specified twice",
     "specify each parameter once (combine its modifiers in one term)"),
    ("sem.syntax.bad_name", "a name is empty or contains a backtick, a line break or a control character",
     "rename the factor / label; dataset variables with unusual names are back-quoted automatically, except names "
     "with a backtick, a line break or a control character (rename that column first)"),
    # ---- model structure ----
    ("sem.model.latent_interaction", _LAT_MOD,
     "fit the model without the latent interaction only if that is the model you intend, or compare observed "
     "groups with a multigroup model"),
    ("sem.model.observed_interaction", "product terms (a:b) are not part of the supported model syntax",
     "create the product as a derived variable and use that variable, or compare groups with a multigroup model"),
    ("sem.model.nonrecursive", "the directed paths form a cycle (a non-recursive model); only recursive models are "
     "supported", "remove one direction of the feedback loop, or model the association as a covariance (~~)"),
    ("sem.model.unknown_name", "a name is neither a factor defined with =~ nor a variable of the dataset",
     "check the spelling, define the factor with =~, or import the variable"),
    ("sem.model.ambiguous_name", "a name is used for two different things (a factor and a dataset variable, or a "
     "label and a variable / factor)", "rename the factor or the label so every name means one thing"),
    ("sem.model.id_as_indicator", "an identifier (ID role, cluster or a name / label that marks an ID) cannot be an "
     "indicator, predictor or outcome", "remove it from the model; IDs identify units, they are not measurements"),
    ("sem.model.sequential_id", "the variable's values are distinct consecutive integers (1, 2, 3, ... on every row): "
     "it looks like a record number or ID, and an ID is never used as a measurement silently",
     "remove it from the model, or, if it really is a measurement, confirm that explicitly ('not an identifier' in the "
     "builder; option not_identifiers)"),
    ("sem.model.group_in_model", "the grouping variable of a multigroup model cannot also be a model variable",
     "remove it from the model statements; group comparisons come from the multigroup setting"),
    ("sem.model.excluded_variable", "an excluded variable cannot be used in a model",
     "change its role back to a normal variable in the Variables view, or remove it from the model"),
    ("sem.model.nominal_indicator", "nominal (unordered) variables are not supported as model variables",
     "declare an ordered variable as ordinal, use a binary variable as an ordered indicator, or list a numeric "
     "variable whose codes are quantities in 'treat as continuous'"),
    ("sem.model.ordinal_undeclared", "an ordinal variable is used without saying how to treat it; it is never "
     "treated as continuous or ordered silently", "declare it in 'ordered indicators' (WLSMV) or explicitly in "
     "'treat as continuous'"),
    ("sem.model.empty", "the model has no parameters", "add at least one factor (=~) or one regression (~)"),
    ("sem.model.undefined_label", "an expression uses a name that is not a parameter label or a defined parameter",
     "label the parameter in the model (e.g. y ~ b*m) or define the name before using it"),
    ("sem.model.bad_constraint", "the parameter constraint or partial-invariance release is not valid for this model",
     "constrain labelled parameters only; release parameters that exist in the model"),
    # ---- options ----
    ("sem.options.unsupported", "this estimation option or option combination is not supported",
     "choose ML or MLR (continuous; listwise or FIML) or WLSMV (ordered indicators; listwise)"),
    ("sem.options.ordinal_fiml", "full-information ML is not available for ordered indicators with this engine",
     "use WLSMV with complete cases (the excluded cases are reported), or treat the items as continuous explicitly"),
    ("sem.options.ordered_requires_wlsmv", "ordered indicators need the WLSMV estimator in this version",
     "choose WLSMV, or treat the items as continuous explicitly"),
    ("sem.options.design_not_supported", "survey weights, clustering, pooled multiple imputation and similar design "
     "settings are not qualified for SEM in v1.7.0; they are never discarded to obtain a fit",
     "fit without the design setting only if the design allows it, or use a separately qualified route"),
    ("sem.options.group_invalid", "the grouping variable is not a usable categorical variable",
     "choose a categorical variable with at least two groups, each with data"),
    # ---- data preflight ----
    ("sem.data.zero_variance", "a model variable has the same value in every analysed row (zero variance)",
     "remove the variable from the model or check filters and missing-data codes"),
    ("sem.data.duplicate_columns", "two model variables have identical values (duplicate columns)",
     "remove one of them; identical indicators make the covariance matrix singular"),
    ("sem.data.not_positive_definite", "the sample covariance matrix of the model variables is not positive "
     "definite (a variable is a linear combination of others, or there are too few rows)",
     "remove redundant variables or add data"),
    ("sem.data.empty_category", "a declared category of an ordered indicator has no observations (in a group); "
     "categories are never merged or recoded silently", "recode the categories explicitly (Derived variables > "
     "Recode) or remove the item"),
    ("sem.data.too_few_rows", "too few usable rows for the model", "check filters and missing data"),
    ("sem.data.empty_group", "a group of the multigroup model has no usable rows", "remove or merge that group "
     "explicitly, or filter it out"),
    # ---- v171/pre: item coverage (AUD170-001) and units (AUD170-002) ----
    ("sem.data.item_not_observed", "an item has no observed value in the analysed rows (of a group), so parameters of "
     "the model have no data that determine them", "remove the item or the group explicitly, correct the missing-data "
     "codes or filters, or, for an item that was really not asked in one group, constrain every parameter that "
     "involves it (loading, intercept and residual variance) to a group that observed it"),
    ("sem.data.item_not_observed_constrained", "an item has no observed value in a group; the model is estimated "
     "because its equality constraints or fixed values take every parameter of that item from elsewhere",
     "read these parameters as assumptions, not findings, for that group: nothing in its data can support or "
     "contradict them; no chi-square test or fit index exists, because the saturated model needs the missing moments"),
    ("sem.data.pair_not_observed", "two items are never observed together (in a group), and parameters of the model "
     "depend on exactly that covariance", "remove the parameter that needs the pair (for example their residual "
     "covariance) or one of the items, or collect rows that hold both"),
    ("sem.data.pair_not_observed_identified", "two items are never observed together (in a group); the model stays "
     "identified through the other items", "read the association of these items as implied by the model, not "
     "observed; no chi-square test or fit index exists, because the saturated model needs the missing covariance"),
    ("sem.data.low_item_coverage", "an item has very few observed values (in a group)",
     "read the parameters of that item with caution: they rest on these values only"),
    ("sem.data.no_saturated_model", "an item or a pair of items has no observed values (in a group), so the saturated "
     "model does not exist and this analysis, which needs it, is not available",
     "fit the model itself (estimates and standard errors are available when it is identified), or remove the item"),
    ("sem.data.scale_unsupported", "the units of a variable are outside the range the engine can estimate with (this "
     "says nothing about the variable's information; the data are never rescaled silently)",
     "create a derived variable in other units (for example divide by 1,000 or multiply by 100) and use it in the "
     "model; the standardized results and the fit do not depend on the units"),
    ("sem.data.scale_se_unreliable", "the units of a variable make the engine's standard errors inaccurate (its "
     "information matrix is differentiated numerically); standard errors, intervals and p values are withheld",
     "create a derived variable in other units (for example divide by 1,000 or multiply by 100) and fit again: the "
     "standardized results and the fit do not depend on the units"),
    ("sem.data.scale_caution", "the variables are measured in very different or extreme units, which can disturb the "
     "numerical estimation", "if the solution is reported as not converged, not identified or not interpretable, "
     "put the variables on similar units (derived variables) and fit again before blaming the model or the data"),
    # ---- engine / state ----
    ("sem.engine.failed", "lavaan did not return a usable fit", "read the engine message; simplify or correct the "
     "model, check identification and starting values"),
    ("sem.state.stale", "the result does not belong to the current model and data: the model or the data changed "
     "after it was fitted", "refit the model; the earlier result stays visible labelled as a previous result"),
    ("sem.state.binding_mismatch", "the result's recorded model or data identity does not match the model it is "
     "being attached to", "fit the current model again"),
):
    declare(_rid, _reason, _alt)
