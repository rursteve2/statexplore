"""v1.9.0 group A registrations: time to an event (analysis.survival). Plain data at top level."""
from __future__ import annotations

REFUSALS = {
    "s01.status.unmapped": ("The column that says how the observation ended contains codes without a meaning",
                            "assign every code to event, censored or competing event. If several codes have the same meaning, recode them into one first. Do not filter such rows out: that changes the result"),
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
    "s01.entry.invalid": ("The start of observation must be a number of 0 or more that lies before the end of the same row",
                          "correct the rows named here; a person who has the event at the moment of entry was never at risk"),
    "s04.fg.size": ("The Fine-Gray calculation would need too many weighted rows",
                    "round the times to coarser units, for example days instead of minutes, or use cause-specific Cox regression"),
    "s05.ss.no_id": ("Rows without a person or admission number cannot be put in order", "add the number, or exclude these rows with a stated reason"),
    "s05.ss.overlap": ("Rows of the same person overlap in time", "correct the start and end times so that each row begins at or after the end of the row before"),
    "s05.ss.after_end": ("A row that ends with the event or the competing event is followed by another row of the same person",
                         "keep only the time up to the first event; repeated events are not supported"),
    "s05.ss.future": ("A predictor changes between the rows of a person. Its values must be known at the start of each row, otherwise the result uses the future",
                      "check how the values were recorded, move each change to the row that begins after it, and then confirm the option for this"),
    "s06.aft.competing": ("A competing event prevents the event of interest, so a model for the time to this event describes a setting without the competing event",
                          "confirm that you want this, or use cumulative incidence or the Fine-Gray model for the observed probability"),
    "s06.aft.zero_time": ("This model uses the logarithm of time, so a time of 0 is not possible",
                          "record the time more precisely, or use Cox regression"),
    "s06.aft.infinite": ("A time ratio is infinite: one group or direction of the predictors has no event",
                         "merge or remove the category, or simplify the model"),
}
NEW_KEYS = {"surv_km", "surv_cif", "surv_cox", "surv_fg", "surv_cox_ss", "surv_aft"}


def ANALYSIS_SPECS():
    from statexplore.analysis.survival import specs
    from statexplore.analysis.survival_ext import specs as more

    return specs() + more()


def CAPABILITIES():
    from statexplore.analysis.survival import capabilities

    return capabilities()


def TYPED_KINDS():
    from statexplore.analysis.survival import typed_kinds

    return typed_kinds()


def V170_EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.survival import routes

    return routes(Route)
