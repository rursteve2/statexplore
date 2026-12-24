"""v1.7.0 workstream res (E) registrations: the educational R code route of SEM results (edu.sem, export/sem_edu.py; hook V170_EDU_CODE_ROUTES)
and the teaching routes of SEM results (analysis/sem/report.py TEACHING_ROUTES; lessons method.SEM01 / method.SEM02).
Plain data at top level; application modules are imported inside the callables."""
from __future__ import annotations

TEACHING_ROUTES = ("sem:cfa", "sem:latent", "sem:path", "sem:multigroup", "sem:ordered", "sem:defined")


def V170_EDU_CODE_ROUTES(Route):
    """v1.7.0-scoped education-code routes (integ, REC7-01): read by export/edu_code_routes._routes, NOT through the
    v1.6.0 EDU_CODE_ROUTES hook, whose routes feed the frozen v1.6.x capability-register generators."""
    from statexplore.export.sem_edu import ROUTES

    return ROUTES(Route)
