"""Stable capability ids of the missing-data / MI service (v1.5.0, M01-M07, M11 imputation side).

Every refusal, blocking flag and unavailable state of `statexplore.mi` carries one of these ids plus a visible human
reason (F140-AUD-T01 convention: id next to the disabled control, never a tooltip alone). Ids are stable identifiers,
never UI labels; the text is the default reason and may be extended by a call-specific detail.

Kinds: ``refusal`` (nothing is computed or stored), ``blocking`` (a plan flag that must be resolved before a run),
``warning`` (a plan / run flag shown with the result), ``unavailable`` (a state, e.g. a deleted set's replay).
The registry hook is `statexplore.core.registry.mi_capability` (single registry authority).
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

KINDS = ("refusal", "blocking", "warning", "unavailable")
MI_CAPABILITIES_VERSION = "mi-1"


@dataclass(frozen=True)
class MICapability:
    capability_id: str
    kind: str
    reason: str


def _c(cid: str, kind: str, reason: str) -> tuple[str, MICapability]:
    assert kind in KINDS, kind
    return cid, MICapability(cid, kind, reason)


MI_CAPABILITIES: Mapping[str, MICapability] = MappingProxyType(dict([
    # ---- frozen view / missingness (M01, M02) ----
    _c("mi.view.stale", "refusal", "The data view changed after it was frozen (filters, codes, values or variable "
       "metadata): the missingness summary, plan or set no longer describes the current data. Freeze the view again."),
    _c("mi.view.unknown_variable", "refusal", "A selected variable is not in the dataset."),
    _c("mi.view.no_rows", "refusal", "The frozen view has no rows."),
    _c("mi.view.duplicate_row_id", "refusal", "Row identities of the frozen view are not unique."),
    _c("mi.view.duplicate_variable", "refusal", "A variable is selected twice."),
    _c("mi.view.invalid_rule", "refusal", "A structural (not-applicable) rule or a declared code is invalid."),
    _c("mi.view.datetime_variable", "refusal", "Date/time variables are not imputed or tested for MCAR here."),
    # ---- Little's MCAR test (M03) ----
    _c("mi.mcar.categorical_variable", "refusal", "Little's MCAR test assumes continuous multivariate normal data; "
       "categorical (nominal, ordinal or binary) codes are not tested with a Gaussian model."),
    _c("mi.mcar.too_few_variables", "refusal", "Little's MCAR test needs at least two continuous variables."),
    _c("mi.mcar.complete_data", "refusal", "Not applicable: the selected variables have no missing values (a single "
       "missingness pattern), so there is nothing to test."),
    _c("mi.mcar.all_missing_variable", "refusal", "A selected variable has no observed values, so its mean and "
       "variance cannot be estimated."),
    _c("mi.mcar.too_few_observations", "refusal", "Too few usable observations for the EM estimates (each variable "
       "needs at least 3 observed values and the test at least p + 2 usable rows)."),
    _c("mi.mcar.too_few_patterns", "refusal", "The test has no degrees of freedom (sum of observed variables over "
       "patterns minus p is 0)."),
    _c("mi.mcar.singular_covariance", "refusal", "The estimated covariance matrix is singular or nearly singular "
       "(e.g. one variable is an exact combination of others); the statistic is not defined."),
    _c("mi.mcar.nonconvergence", "refusal", "The EM algorithm did not converge within the iteration limit; no "
       "statistic is reported."),
    _c("mi.mcar.structural_cells", "refusal", "Selected variables contain structural (not-applicable) cells; "
       "Little's test treats every cell as potentially observable and is not defined for them."),
    _c("mi.mcar.invalid_cells", "refusal", "Selected variables contain invalid (nonfinite) values; correct or "
       "declare them first."),
    # ---- plan (M04, M05) ----
    _c("mi.plan.no_targets", "refusal", "Choose at least one variable to impute."),
    _c("mi.plan.no_eligible_missing", "refusal", "The selected targets have no eligible missing values in the "
       "frozen view: there is nothing to impute."),
    _c("mi.plan.m_one", "refusal", "m = 1 is a single imputation: it does not capture imputation uncertainty and is "
       "never pooled as multiple imputation (minimum m = 2)."),
    _c("mi.plan.m_invalid", "refusal", "The number of imputations must be a whole number from 2 to the configured "
       "maximum."),
    _c("mi.plan.maxit_invalid", "refusal", "The number of iterations must be a whole number within the allowed "
       "range."),
    _c("mi.plan.seed_invalid", "refusal", "The seed must be a whole number from 1 to 2147483647."),
    _c("mi.plan.donors_invalid", "refusal", "The number of PMM donors must be a whole number within the allowed "
       "range."),
    _c("mi.plan.method_ineligible", "refusal", "The imputation method is not eligible for this variable's type "
       "(pmm / norm: continuous; logreg: binary; polyreg: nominal or binary; polr: ordinal)."),
    _c("mi.plan.method_unknown", "refusal", "Unknown or unverified imputation method; no other method is "
       "substituted."),
    _c("mi.plan.role_key_target", "refusal", "Identifiers, time, cluster and weight variables are never imputed "
       "by default; a separate defensible contract would be required."),
    _c("mi.plan.structural_target", "refusal", "Structural (not-applicable) cells are never imputed."),
    _c("mi.plan.invalid_cells", "refusal", "A plan variable contains invalid (nonfinite) values; correct them or "
       "declare them as missing first (never imputed automatically)."),
    _c("mi.plan.all_missing_target", "blocking", "A target has no observed values: there is no model to impute "
       "from."),
    _c("mi.plan.zero_variance", "blocking", "A target or predictor has fewer than two distinct observed values; "
       "mice would drop it or impute a constant."),
    _c("mi.plan.sparse_category", "warning", "A category of a categorical target is observed fewer than 5 times; "
       "its imputation model may be unstable."),
    _c("mi.plan.unobserved_level", "warning", "A declared category of a target is never observed; it can never be "
       "imputed."),
    _c("mi.plan.separation", "warning", "A predictor (quasi-)separates the categories of a categorical target; "
       "logistic imputation models may be unstable (mice augments the data and logs it)."),
    _c("mi.plan.collinearity", "warning", "Predictors are (nearly) collinear; mice may remove predictors. Review "
       "the predictor matrix."),
    _c("mi.plan.missing_key", "warning", "An identifier, time, cluster or weight variable has missing values; it "
       "is not imputed and rows cannot be placed in their unit."),
    _c("mi.plan.too_few_donors", "blocking", "A PMM target has fewer observed values than donors."),
    _c("mi.plan.few_donors", "warning", "A PMM target has fewer than 10 x donors observed values; donor reuse "
       "will be high."),
    _c("mi.plan.incomplete_predictor", "blocking", "A predictor has missing values but is not imputed; add it as "
       "a target or remove it from the predictor matrix (mice would otherwise drop or fail on it)."),
    _c("mi.plan.predictor_unimputed_missing", "blocking", "A predictor has structural or otherwise unimputed missing "
       "cells and cannot predict other variables."),
    _c("mi.plan.constraint_impossible", "refusal", "A constraint is impossible (lower > upper) or contradicted by "
       "observed values."),
    _c("mi.plan.constraint_method", "refusal", "This method cannot guarantee the declared bounds; draws are never "
       "rounded or clamped after the fact. Use PMM (draws observed values)."),
    _c("mi.plan.passive_invalid", "refusal", "Passive expression is invalid (unknown variable, non-numeric source, "
       "unsupported operation or nonfinite constant)."),
    _c("mi.plan.passive_cycle", "refusal", "Passive variables form a cycle (a variable is derived from itself)."),
    _c("mi.plan.passive_inconsistent", "refusal", "Observed values of a passive variable do not equal its expression "
       "of the observed sources (or are observed while a source is missing)."),
    _c("mi.plan.passive_predicts_source", "refusal", "A passive variable may not predict its own sources "
       "(circular imputation)."),
    _c("mi.plan.block_multivariate", "refusal", "Multivariate (joint) blocks are not verified in this release; each "
       "target is its own block."),
    _c("mi.plan.budget_exceeded", "blocking", "The plan exceeds the configured resource budget; the recommendation "
       "is not lowered silently: confirm an explicit smaller plan or raise the limit."),
    _c("mi.plan.view_mismatch", "refusal", "The plan was made for another frozen view."),
    _c("mi.plan.unresolved_blocking", "refusal", "The plan has unresolved blocking flags."),
    _c("mi.plan.schema", "refusal", "The plan document has an unknown schema or does not match its identity."),
    _c("mi.plan.single_level_fcs", "warning", "The data have clusters or repeated rows per unit, but chained "
       "equations here are single-level: the imputation model does not represent the clustering. Such sets are not "
       "valid input for multilevel / longitudinal / survey pooled analyses without a dedicated design-aware contract."),
    # v1.6.0 I01 (CF-03 / V150-PF17-01): plan-time PMM guidance (warnings only; the method is never changed silently)
    _c("mi.plan.pmm_tail_risk", "warning", "PMM can only impute observed donor values: a share of the rows to be "
       "imputed lies beyond the range (or in the outer tail) of the values predicted for the observed rows, where "
       "PMM cannot extrapolate. In the v1.5.0 calibration such tail-concentrated missingness attenuated slopes and CI "
       "coverage fell below nominal. Compare with the norm alternative (Bayesian linear regression) after checking "
       "that a normal linear model is plausible; nothing is changed automatically."),
    _c("mi.plan.pmm_interaction_risk", "warning", "A PMM target enters an interaction or nonlinear term of the "
       "substantive analysis model. Interaction effects were attenuated with PMM in the v1.5.0 calibration even with "
       "the product term in the plan (coverage 0.856 for 0.95). Keep the compatible substantive term (passive product "
       "or square) in the imputation model and compare with the norm alternative; no universal guarantee."),
    _c("mi.plan.user_override_m", "warning", "m is below the documented recommendation by explicit user override."),
    # ---- engine (M04, M07) ----
    _c("mi.engine.r_unavailable", "refusal", "R or the pinned mice package is not available."),
    _c("mi.engine.method_changed", "refusal", "mice used a method other than the planned one; the set is refused "
       "(no silent fallback)."),
    _c("mi.engine.predictor_removed", "warning", "mice logged events (e.g. removed collinear / constant predictors); "
       "the set needs explicit review before it can be pooled."),
    _c("mi.engine.chain_failed", "warning", "An imputation chain failed; the set is incomplete."),
    _c("mi.engine.cancelled", "unavailable", "The run was cancelled; the set is explicitly INCOMPLETE and not "
       "eligible for pooling."),
    _c("mi.engine.invariant_failed", "refusal", "A verified invariant failed (observed values, donor membership, "
       "level membership, bounds or passive relation); the chain is rejected."),
    _c("mi.engine.stale_context", "unavailable", "The project changed while the run was in progress; the output was "
       "discarded."),
    # ---- MNAR sensitivity (M11) ----
    _c("mi.mnar.unsupported_type", "refusal", "Delta-adjusted MNAR imputation is verified only for continuous (norm "
       "model + delta shift) and binary (logistic + log-odds shift) targets; ordinal and nominal MNAR are refused."),
    _c("mi.mnar.multilevel", "refusal", "MNAR delta adjustment for clustered / multilevel data is not verified; "
       "refused."),
    _c("mi.mnar.delta_invalid", "refusal", "The delta must be a finite number."),
    _c("mi.mnar.no_target", "refusal", "The delta scenario names a variable that is not a target of the plan."),
    _c("mi.mnar.constraint", "refusal", "A delta shift cannot honour declared bounds (draws are never clamped)."),
    # ---- storage (M06) ----
    _c("mi.store.integrity", "refusal", "The imputation set archive failed its integrity check (checksum, inventory "
       "or manifest mismatch); no data are read from it."),
    _c("mi.store.size_limit", "refusal", "The imputation set exceeds a configured size limit (archive, member or "
       "project storage)."),
    _c("mi.store.incomplete", "unavailable", "The imputation set is incomplete (cancelled, failed or crashed) or "
       "needs review; it is not eligible for pooled analysis."),
    _c("mi.store.deleted", "unavailable", "The imputation set was deleted: dependent results stay viewable with "
       "their provenance, but replay is unavailable (never silently recreated)."),
    _c("mi.store.delete_dependents", "refusal", "The set has dependent results; confirm deletion explicitly."),
    _c("mi.store.export_consent", "refusal", "Row-level original or imputed data are exported only with explicit "
       "consent."),
    _c("mi.store.schema", "refusal", "Unknown imputation set schema version."),
    _c("mi.store.index", "refusal", "Imputation index out of range."),
]))


class MIRefusal(Exception):
    """A typed refusal: stable capability id + human reason (+ structured detail). Nothing was computed or stored."""

    def __init__(self, capability_id: str, detail: str = "", **info: Any):
        cap = capability(capability_id)
        self.capability_id = capability_id
        self.kind = cap.kind
        self.detail = detail
        self.info = info
        self.reason = cap.reason + (f" ({detail})" if detail else "")
        super().__init__(f"[{capability_id}] {self.reason}")

    def to_dict(self) -> dict[str, Any]:
        return {"capability_id": self.capability_id, "kind": self.kind, "reason": self.reason, "detail": self.detail,
                "info": _plain(self.info)}


def _plain(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    return str(x)


def capability(capability_id: str) -> MICapability:
    try:
        return MI_CAPABILITIES[capability_id]
    except KeyError:
        raise KeyError(f"unknown MI capability id {capability_id!r}") from None


def reason(capability_id: str, detail: str = "") -> str:
    """The visible human reason of an id (fail closed on an unknown id)."""
    return capability(capability_id).reason + (f" ({detail})" if detail else "")
