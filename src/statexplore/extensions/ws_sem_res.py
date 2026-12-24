"""v1.7.0 workstream res (E) registrations: the educational R code route of SEM results (edu.sem, export/sem_edu.py)
and the teaching routes of SEM results (analysis/sem/report.py TEACHING_ROUTES; lessons method.SEM01 / method.SEM02).
Plain data at top level; application modules are imported inside the callables."""
from __future__ import annotations

TEACHING_ROUTES = ("sem:cfa", "sem:latent", "sem:path", "sem:multigroup", "sem:ordered", "sem:defined")


def EDU_CODE_ROUTES(Route):
    from statexplore.export.sem_edu import ROUTES

    return ROUTES(Route)
