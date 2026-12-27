"""Practical educational R code (v1.5.0, contract 05; requirements R01-R06).

Three educational / exact modes per method and result:
- ``template_for_method(method_id)``  General template: generic names, clearly labelled example inputs.
- ``for_result(record)``               Your analysis in R (default educational view): concise runnable workflow
                                       (setup, fit, results, diagnostics, plots) generated from the exact immutable
                                       recorded analysis spec -- never from current controls or free text.
- Full reproducibility code stays the existing exact views (export/code_views.py), unchanged.

Copy / save / export only: nothing here executes code. Routes live in ``export/edu_code_routes``; the Teaching Studio
and the MI workspace call only these functions and render ``EduCode``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

EXACT_EQUIVALENT = "EXACT_EQUIVALENT"
EQUIVALENT_ESTIMAND_DIFFERENT_METHOD = "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
ILLUSTRATIVE_TEMPLATE = "ILLUSTRATIVE_TEMPLATE"
NOT_AVAILABLE = "NOT_AVAILABLE"
STATUSES = (EXACT_EQUIVALENT, EQUIVALENT_ESTIMAND_DIFFERENT_METHOD, ILLUSTRATIVE_TEMPLATE, NOT_AVAILABLE)
STATUS_LABELS = {
    EXACT_EQUIVALENT: "Exact equivalent: same data, coding and method; numbers agree with the result",
    EQUIVALENT_ESTIMAND_DIFFERENT_METHOD: "Same target, different method: some numbers differ (see the differences)",
    ILLUSTRATIVE_TEMPLATE: "Illustrative template: generic names and made-up example data",
    NOT_AVAILABLE: "Not available for this result",
}
EXACT_POINTER = "Use 'Full reproducibility code' (the exact script that produced the result)."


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
        if self.status == NOT_AVAILABLE and self.code:
            raise ValueError("a NOT_AVAILABLE route carries no code")
        if self.status != NOT_AVAILABLE and not self.code:
            raise ValueError("an available route must carry code")
        if self.status == EQUIVALENT_ESTIMAND_DIFFERENT_METHOD and not self.differences:
            raise ValueError("a different-method route must disclose its differences")

    @property
    def available(self) -> bool:
        return self.status != NOT_AVAILABLE

    def packages_text(self) -> str:
        """The 'copy required packages' text: one install line (text only) plus the tested versions."""
        if not self.packages:
            return "# Base R only: no extra packages are needed.\n"
        vec = ", ".join(f'"{p}"' for p, _v in self.packages)
        tested = ", ".join(f"{p} {v}".strip() for p, v in self.packages)
        return f"# Tested with: {tested}\ninstall.packages(c({vec}))\n"

    def explanation_text(self) -> str:
        lines = [f"Status: {STATUS_LABELS[self.status]}."]
        if self.differences:
            lines.append(f"Differences: {self.differences}")
        if self.reason:
            lines.append(f"Reason: {self.reason}")
        if self.data_note:
            lines.append(f"Data: {self.data_note}")
        if self.meta.get("omitted"):
            lines.append(f"Not shown in this short code: {self.meta['omitted']}.")
        lines += [f"- {frag}: {text}" for frag, text in self.explanation]
        return "\n".join(lines) + "\n"


def _from_script(s, **extra) -> EduCode:
    from .edu_code_routes.static import check

    code = s.render()
    problems = check(code)
    if problems:     # fail closed: generated code that breaks a safety rule is never shown
        return EduCode(route_id=s.route_id, status=NOT_AVAILABLE, code="",
                       reason="the generated code failed the safety check (" + "; ".join(problems) + "). "
                       + EXACT_POINTER)
    return EduCode(route_id=s.route_id, status=s.status, code=code, explanation=tuple(s.explanation),
                   packages=s.package_pairs(), data_note=s.data_note, differences=s.differences,
                   meta={**s.meta, **extra})


def _method_id(method_id: str) -> str:
    from .edu_code_routes import routes
    from .edu_code_routes.templates import T

    if method_id in T:
        return method_id
    r = routes().get(method_id)
    if r is not None and r.template in T:
        return r.template
    return method_id


def template_for_method(method_id: str) -> EduCode:
    """General template for a method (coverage-matrix id such as "C11", or a production key such as "lm")."""
    from .edu_code_routes.templates import T
    from .edu_code_routes.writer import Script

    mid = _method_id(str(method_id))
    t = T.get(mid)
    if t is None:
        return EduCode(route_id=f"template.{method_id}", status=NOT_AVAILABLE, code="",
                       reason=f"no general template is defined for {method_id!r}")
    title, pk, data, body, expl = t
    s = Script(title=f"General template: {title}", status=ILLUSTRATIVE_TEMPLATE, route_id=f"template.{mid}")
    s.head_notes.append("ILLUSTRATIVE TEMPLATE: generic names and made-up example data, not your result.")
    s.need(*pk)
    s.add("Example data (replace with your own)", *data.splitlines())
    s.add("Workflow", *body.splitlines())
    for frag, text in expl:
        s.explain(frag, text)
    s.data_note = "Uses simulated example data created at the top of the script; replace `my_data` with your data."
    return _from_script(s, method_id=mid)


NEEDS_PROJECT = ("a Compare approaches result is written from its fits, which live in the project: open it from its "
                 "project")


def for_result(record: Any, *, design: Mapping[str, Any] | None = None, project: Any = None) -> EduCode:
    """Concise analysis-specific R workflow for a stored result record (or, with `design`, a Research Design report).
    `project` (v1.6.0): the project holding the record, needed only by a Compare approaches result (its fits)."""
    from .edu_code_routes import route_key, routes
    from .edu_code_routes.record import RecordError, read

    if design is not None or (isinstance(record, Mapping) and "spec" in record and "r_code" in record):
        from .edu_code_routes.design import for_design

        rep = design if design is not None else record
        try:
            return _from_script(for_design(dict(rep)))
        except (KeyError, TypeError, ValueError) as e:
            return EduCode(route_id="edu.design", status=NOT_AVAILABLE, code="",
                           reason=f"the design record cannot be read ({e}). {EXACT_POINTER}")
    if record is None:
        return EduCode(route_id="result.none", status=NOT_AVAILABLE, code="", reason="no result")
    if getattr(record, "kind", None) == "meta_analysis":      # v1.8.0
        from ..analysis.meta.rviews import edu_code as meta_edu

        return meta_edu(record, project)
    from .edu_code_routes.mi import PlanError, app_from_record, for_plan, plan_from_record, plan_only_status

    mi = plan_from_record(record)
    if mi is not None:
        try:
            app = app_from_record(record)
            s = for_plan(*mi, app=app)
            return _from_script(s if app is not None else plan_only_status(s))
        except (PlanError, KeyError, TypeError, ValueError) as e:
            return EduCode(route_id="edu.mi", status=NOT_AVAILABLE, code="", reason=f"{e}. {EXACT_POINTER}")
    key = route_key(record)
    route = routes().get(key)
    if route is None:
        return EduCode(route_id=f"edu.{key}", status=NOT_AVAILABLE, code="",
                       reason=f"no educational code route exists for this kind of result ({key}). {EXACT_POINTER}")
    if key == "other.approach_comparison":
        from .edu_code_routes.more_v160 import approach_comparison

        if project is None:
            return EduCode(route_id=route.route_id, status=NOT_AVAILABLE, code="",
                           reason=f"{NEEDS_PROJECT}. {EXACT_POINTER}")
        try:
            return _from_script(approach_comparison(record, project), method_ids=route.method_ids)
        except (RecordError, KeyError, IndexError, TypeError, ValueError) as e:
            return EduCode(route_id=route.route_id, status=NOT_AVAILABLE, code="",
                           reason=f"this comparison has no concise faithful route ({e}). {EXACT_POINTER}")
    if route.build is None:
        return EduCode(route_id=route.route_id, status=NOT_AVAILABLE, code="", reason=f"{route.reason}. {EXACT_POINTER}")
    status_txt = getattr(getattr(record, "status", None), "value", "ok")
    if status_txt not in ("ok", "warning"):
        return EduCode(route_id=route.route_id, status=NOT_AVAILABLE, code="",
                       reason=f"the analysis did not complete (status {status_txt}); there is no fitted result to "
                              f"teach from. {EXACT_POINTER}")
    try:
        rv = read(record)
        s = route.build(rv)
    except (RecordError, KeyError, IndexError, TypeError, ValueError) as e:
        return EduCode(route_id=route.route_id, status=NOT_AVAILABLE, code="",
                       reason=f"this result's configuration has no concise faithful route ({e}). {EXACT_POINTER}")
    return _from_script(s, method_ids=route.method_ids)
