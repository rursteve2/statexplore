"""v1.9.0 group A registrations: time to an event (analysis.survival). Plain data at top level."""
from __future__ import annotations

REFUSALS = {
    "s01.status.unmapped": ("The column that says how the observation ended contains codes without a meaning",
                            "assign every code to event, censored or competing event, or filter those rows with a stated reason"),
    "s01.time.invalid": ("Time must be a number of 0 or more", "correct the rows named here; time starts at 0 when observation begins"),
    "s01.rows.repeated": ("Several rows belong to the same person or admission, so they are not independent",
                          "keep one row per person, for example the first admission"),
    "s01.events.none": ("No analysed row has the event of interest, so no curve, median or hazard ratio can be estimated",
                        "check the event code; otherwise report the number observed and the length of follow-up"),
    "s01.km.competing": ("A competing event prevents the event of interest, so a survival curve that treats it as censored does not show the observed risk",
                         "use cumulative incidence, or confirm that you want the net risk"),
    "s02.cif.no_competing": ("No analysed row ends with a competing event", "use the survival curve (Kaplan-Meier)"),
    "s03.cox.monotone": ("A hazard ratio is infinite: in one direction of the predictors every event has the highest value of all people still at risk "
                         "(for example, a group without any event)",
                         "merge or remove the category, simplify the model, or compare the curves"),
}
NEW_KEYS = {"surv_km", "surv_cif", "surv_cox"}


def ANALYSIS_SPECS():
    from statexplore.analysis.survival import specs

    return specs()


def CAPABILITIES():
    from statexplore.analysis.survival import capabilities

    return capabilities()


def TYPED_KINDS():
    from statexplore.analysis.survival import typed_kinds

    return typed_kinds()


def V170_EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.survival import routes

    return routes(Route)
