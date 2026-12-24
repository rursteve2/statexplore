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


register_estimator(Estimator(
    "ML", "Maximum likelihood", "ML", continuous=True, ordered=False,
    missing={"listwise": "listwise", "fiml": "ml"},
    description="Normal-theory ML; standard errors from the observed information (PLAN.md predeclared reference "
                "variant); complete cases (listwise) or full-information ML under MAR (FIML).",
    # v170/path: PLAN.md "Predeclared reference variants" -- the information options are passed explicitly; the
    # optimizer is pinned to quasi-Newton BFGS with reltol 1e-14 because lavaan's default nlminb stops at a gradient
    # of ~1e-7 (estimate error ~1e-6, the size of the PLAN tolerance); see WS_PATH_NOTES.md
    extra_args=lambda m: {"information": '"observed"', "h1.information": '"structured"',
                          "observed.information": '"hessian"', "optim.method": '"BFGS"',
                          "control": "list(reltol = 1e-14)"}))
register_estimator(Estimator(
    "MLR", "Robust maximum likelihood", "MLR", continuous=True, ordered=False,
    missing={"listwise": "listwise", "fiml": "ml"},
    description="ML point estimates with Huber-White robust standard errors and a scaled (Yuan-Bentler) test "
                "statistic."))
register_estimator(Estimator(
    "WLSMV", "Diagonally weighted least squares (WLSMV)", "WLSMV", continuous=True, ordered=True,
    missing={"listwise": "listwise"},
    description="DWLS estimates with robust standard errors and a mean- and variance-adjusted test; ordered "
                "indicators via polychoric correlations (delta parameterization); complete cases only."))
