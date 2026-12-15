"""AMD + multiple imputation (v1.5.0 M12; MI-R18 / MI-R19): feasibility record and explicit refusals.

Decision (pool workstream, evidence below): neither MI model selection nor MI predictive validation is enabled in
v1.5.0. Both are refused with stable capability ids, a human reason and alternatives; the inherited v1.4 AMD validation
deferrals (GLMM / CLMM / MMRM / survey, registry.AMD_VALIDATION_DEFERRED) are unchanged and are NOT lifted by MI.

MI-R18 (selection / inference). A sound route needs a predeclared candidate roster with a common grammar in every
completed dataset, a predeclared rule using pooled nested tests (D1 / D3; never per-imputation winners, averaged AIC or
averaged p), a multiplicity / stopping rule, and post-selection inference caveats. The pooled D1 test this release
provides (statexplore.mi.pooling.joint) is the building block, but the AMD engine (discovery/*) searches large spaces
with information criteria and resampling stability; translating it into a pooled-test procedure is a new statistical
method whose operating characteristics (selection consistency, type I error over the search) are unverified. Refused.

MI-R19 (holdout / CV / bootstrap / forecast validation). Required: split the ORIGINAL incomplete data by unit first,
impute the training part with a model fitted on training rows only and the held-out rows with that training-only model,
proven per imputation method. Evidence (V15-PF12 `ignore_experiment.csv`, mice 3.20.0): with `ignore =` marking the
held-out rows and every held-out value adversarially perturbed, training imputations stay bitwise identical for pmm,
norm, norm.nob, midastouch, cart, sample, mean and logreg, but CHANGE for polr and polyreg (two of the mandatory core
categorical methods): those methods fit on ignored rows too, so held-out outcomes leak into training imputations.
rf could not run (ranger is not in the pinned library). Because the core categorical methods leak and the v1.5.0
imputation engine (mi workstream) has no per-method training-only fit contract, no leakage-free MI validation pipeline
can be offered. Refused; a future contract could restrict to methods proven isolated and add the held-out imputation
step with donor provenance checks.
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

FEASIBILITY_VERSION = "v1.5.0-pool-1"

REFUSALS: Mapping[str, str] = MappingProxyType({
    "mi.route.r18.refused": (
        "Automated model discovery on multiply-imputed data is not available in this release: no verified selection "
        "methodology (predeclared roster + pooled nested tests with a stopping rule) is implemented, and choosing each "
        "imputation's best model or averaging AIC / p values is invalid. Alternatives: fit a prespecified model with "
        "multiple imputation (pooled analysis), or run AMD on the original data (complete cases, labelled)."),
    "mi.route.r19.refused": (
        "Validation (holdout / cross-validation / bootstrap / forecast) with multiple imputation is not available in this "
        "release: a leakage-free pipeline needs training-only imputation of held-out units, and mice's ignore= does not "
        "isolate every method (polr and polyreg fit on ignored rows; evidence V15-PF12). Alternative: the existing "
        "original-data AMD validation (its v1.4 deferrals unchanged). StatExplore 1.6: the Structured Model Discovery "
        "workspace validates a FIXED structured candidate with training-only imputation of continuous targets (pmm / "
        "norm, test rows ignored) inside each part (method.V03); categorical targets and MI with the whole selection "
        "pipeline stay refused there (v03.mi.ignore_categorical_leak, mi.route.r18.refused)."),
})

IGNORE_EVIDENCE: Mapping[str, str] = MappingProxyType({
    "pmm": "isolated", "norm": "isolated", "norm.nob": "isolated", "midastouch": "isolated", "cart": "isolated",
    "sample": "isolated", "mean": "isolated", "logreg": "isolated", "polr": "LEAKS", "polyreg": "LEAKS",
    "rf": "not run (ranger not in the pinned library)",
})


def refusal(workflow: str) -> tuple[str, str]:
    """(capability id, reason) for an AMD + MI workflow: 'selection' (MI-R18) or 'validation' (MI-R19)."""
    cap = {"selection": "mi.route.r18.refused", "validation": "mi.route.r19.refused"}.get(workflow)
    if cap is None:
        raise KeyError(f"unknown AMD + MI workflow {workflow!r}")
    return cap, REFUSALS[cap]


def deferrals_unchanged() -> bool:
    """The inherited AMD validation deferrals stay in force (checked against the registry, single authority)."""
    from ..core.registry import AMD_VALIDATION_DEFERRED

    return set(AMD_VALIDATION_DEFERRED) == {"amd.validation.family.glmm", "amd.validation.family.clmm",
                                            "amd.validation.mmrm", "amd.validation.survey"}
