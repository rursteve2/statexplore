"""Practical educational R code (v1.5.0, contract 05; requirements R01-R06) -- API CONTRACT.

Three educational / exact modes per method and result:
- ``template_for_method(method_id)``  General template: generic names, clearly labelled example inputs.
- ``for_result(record)``               Your analysis in R (default educational view): concise runnable workflow
                                       (setup, fit, results, diagnostics, plots) generated from the exact immutable
                                       recorded analysis spec -- never from current controls or free text.
- Full reproducibility code stays the existing exact views (export/code_views.py), unchanged.

Copy / save / export only: nothing here executes code. The ``rcode`` workstream owns the implementation; other
workstreams (Teaching Studio, MI workspace) call only these functions and render ``EduCode``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

EXACT_EQUIVALENT = "EXACT_EQUIVALENT"
EQUIVALENT_ESTIMAND_DIFFERENT_METHOD = "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
ILLUSTRATIVE_TEMPLATE = "ILLUSTRATIVE_TEMPLATE"
NOT_AVAILABLE = "NOT_AVAILABLE"
STATUSES = (EXACT_EQUIVALENT, EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, ILLUSTRATIVE_TEMPLATE, NOT_AVAILABLE)


@dataclass(frozen=True)
class EduCode:
    route_id: str                                   # stable code-route id (manifest key)
    status: str                                     # one of STATUSES
    code: str                                       # the R code ("" when NOT_AVAILABLE)
    explanation: tuple[tuple[str, str], ...] = ()   # (code fragment / line, brief explanation)
    packages: tuple[tuple[str, str], ...] = ()      # (package, tested version)
    data_note: str = ""                             # explicit data / preprocessing precondition
    differences: str = ""                           # disclosed differences vs the app result (non-exact statuses)
    reason: str = ""                                # NOT_AVAILABLE: why, and where the exact code is
    meta: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError(f"unknown educational code status {self.status!r}")


def template_for_method(method_id: str) -> EduCode:
    """General template for a method (Teaching Studio, standalone). Stub until the rcode workstream lands."""
    return EduCode(route_id=f"template.{method_id}", status=NOT_AVAILABLE, code="",
                   reason="Educational R templates are not available in this build.")


def for_result(record: Any) -> EduCode:
    """Concise analysis-specific R workflow for a stored result record. Stub until the rcode workstream lands."""
    return EduCode(route_id="result.unknown", status=NOT_AVAILABLE, code="",
                   reason="Educational R code is not available for this result in this build; use the full "
                          "reproducibility code.")
