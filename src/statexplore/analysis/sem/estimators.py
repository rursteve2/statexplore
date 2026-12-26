"""Estimator registry of the SEM engine (extension point: register_estimator).

An Estimator declares what it supports (continuous / ordered indicators, missing-data handling, groups) and the exact
lavaan arguments it generates. `check(model)` refuses unsupported combinations before any R runs; nothing is ever
dropped or substituted to obtain a fit.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable

from .refusals import SemRefused

if TYPE_CHECKING:
    from .model import SemModel


@dataclass(frozen=True)
class Estimator:
    name: str                              # option value (SemOptions.estimator)
    title: str
    lavaan_estimator: str                  # lavaan `estimator =`
    continuous: bool                       # continuous indicators allowed
    ordered: bool                          # ordered indicators allowed
    missing: dict[str, str]                # SemOptions.missing -> lavaan `missing =`
    description: str = ""
    requires_ordered: bool = False         # (reserved) an estimator that needs at least one ordered indicator
    extra_args: Callable[["SemModel"], dict[str, str]] = field(default=lambda m: {})   # more lavaan args (R text)

    def check(self, m: "SemModel") -> None:
        o = m.options
        if o.missing not in self.missing:
            if o.ordered and o.missing == "fiml":
                raise SemRefused("sem.options.ordinal_fiml", ", ".join(o.ordered))
            raise SemRefused("sem.options.unsupported", f"{self.name} with missing = {o.missing!r}")
        if o.ordered and not self.ordered:
            raise SemRefused("sem.options.ordered_requires_wlsmv", f"{self.name} with ordered {', '.join(o.ordered)}")
        if self.requires_ordered and not o.ordered:
            raise SemRefused("sem.options.unsupported", f"{self.name} needs ordered indicators")

    def lavaan_args(self, m: "SemModel") -> dict[str, str]:
        """R argument text (values already R literals) for lavaan::sem()."""
        args = {"estimator": f'"{self.lavaan_estimator}"', "missing": f'"{self.missing[m.options.missing]}"'}
        args.update(self.extra_args(m))
        return args


ESTIMATORS: dict[str, Estimator] = {}


def register_estimator(e: Estimator) -> None:
    if e.name in ESTIMATORS and ESTIMATORS[e.name] != e:
        raise ValueError(f"estimator {e.name!r} is already registered")
    ESTIMATORS[e.name] = e


# ---- v170/cfa (group B): predeclared lavaan options, passed explicitly (PLAN.md "Predeclared reference variants",
# WS_CFA_NOTES.md section 0) -- never left to lavaan's defaults, which differ between estimators. The ML optimizer pin
# (BFGS, reltol 1e-14) is the one group C introduced and the integrator accepted (DEV-170-01); it applies to ML and MLR.
# Merge note: this block supersedes the v170/path ML extra_args lambda (same options plus likelihood, meanstructure,
# se, test and the optional iteration limit).
_ML_PINNED = {"likelihood": '"normal"', "information": '"observed"', "h1.information": '"structured"',
              "observed.information": '"hessian"', "meanstructure": "TRUE", "optim.method": '"BFGS"',
              # v171/pre (OWN-171-14): the optimizer works on standardized parameters; the units stay the user's
              "optim.parscale": '"standardized"',
              # lavaan's test of the covariance matrix is in raw units and wrong for small ones; the application tests it
              # free of units (admissibility block)
              "check.vcov": "FALSE",
              # lavaan would refit the independence model behind CFI / TLI on internally rescaled data when units differ:
              # not needed with the optimizer above, and no model is to be fitted on rescaled data
              "rescale.data": "FALSE"}


def _ml_control(m: "SemModel") -> dict[str, str]:
    it = getattr(m.options, "iter_max", None)            # BFGS (stats::optim): maxit
    # abstol (v171/pre): lavaan stops BFGS below 2e-15, which a likelihood without the saturated constant can be
    return {"control": "list(reltol = 1e-14, abstol = -Inf" + (f", maxit = {int(it)}L" if it is not None else "") + ")"}


def _ml_args(m: "SemModel") -> dict[str, str]:
    return {**_ML_PINNED, **_ml_control(m)}          # se / test: lavaan's ML defaults ("standard"), recorded


def _mlr_args(m: "SemModel") -> dict[str, str]:
    return {**_ML_PINNED, **_ml_control(m)}          # se / test: lavaan's MLR defaults (robust.huber.white,
    # yuan.bentler.mplus), recorded in the contract's lavaan_options; not repeated so that refits that pass their own
    # se / test (v170/path bootstrap: se = "none", test = "none") stay valid


def _wlsmv_args(m: "SemModel") -> dict[str, str]:
    par = getattr(m.options, "parameterization", "delta")
    it = getattr(m.options, "iter_max", None)            # lavaan default optimizer nlminb: iter.max
    # information.bread = "observed": lavaan 0.7-4's WLSMV default, pinned explicitly (review B P2-2 / DEV-170-B02)
    return {"parameterization": f'"{par}"', "meanstructure": "TRUE", "se": '"robust.sem"',
            "test": '"scaled.shifted"', "information.bread": '"observed"',
            **({"control": f"list(iter.max = {int(it)}L)"} if it is not None else {})}
# ---- end v170/cfa


register_estimator(Estimator(
    "ML", "Maximum likelihood", "ML", continuous=True, ordered=False,
    missing={"listwise": "listwise", "fiml": "ml"},
    description="Normal-theory ML; standard errors from the observed information (Hessian); complete cases "
                "(listwise) or full-information ML under MAR (FIML).", extra_args=_ml_args))
register_estimator(Estimator(
    "MLR", "Robust maximum likelihood", "MLR", continuous=True, ordered=False,
    missing={"listwise": "listwise", "fiml": "ml"},
    description="ML point estimates with Huber-White robust standard errors (observed-information bread) and a "
                "scaled (Yuan-Bentler, Mplus variant) test statistic.", extra_args=_mlr_args))
register_estimator(Estimator(
    "WLSMV", "Diagonally weighted least squares (WLSMV)", "WLSMV", continuous=False, ordered=True,
    missing={"listwise": "listwise"}, requires_ordered=True,
    description="DWLS estimates with robust standard errors and a mean- and variance-adjusted (scaled-shifted) test; "
                "ordered indicators via polychoric correlations (probit link; delta or theta parameterization); "
                "complete cases only.", extra_args=_wlsmv_args))
