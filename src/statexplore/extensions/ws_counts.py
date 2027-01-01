"""v1.9.0 group B registrations: zero-inflated, hurdle and zero-truncated counts (analysis.counts). Plain data at top level."""
from __future__ import annotations

REFUSALS = {
    "n01.count.invalid": ("Counts must be whole numbers of 0 or more", "correct the rows named here; for amounts that are not counts use another regression"),
    "n01.exposure.invalid": ("The exposure is missing, 0 or negative in rows that are otherwise complete",
                             "correct the exposure, or filter these rows with a stated reason; a count without time at risk gives no rate"),
    "n01.rows.repeated": ("Several rows belong to the same person, so they are not independent",
                          "add up the counts and the exposure per person, or use a mixed count model (Structured Mixed Models)"),
    "n02.zeros.all": ("All counts are 0, so no rate and no ratio can be estimated", "report the number of persons, the total exposure and that no event was seen"),
    "n02.zeros.none": ("There is no zero in the data, so the zero part of this model cannot be estimated",
                       "use ordinary Poisson or negative binomial regression; use the zero-truncated model only if a zero cannot occur by design"),
    "n03.trunc.zeros": ("The data contain zeros, so a zero can occur and a zero-truncated model does not fit the design",
                        "use an ordinary, zero-inflated or hurdle model; do not delete the zeros"),
    "n03.trunc.reason": ("A zero-truncated model needs a reason why a zero cannot occur", "write the reason in the option, for example: only patients with at least one visit were recorded"),
    "n04.part.infinite": ("An estimate is infinite in one part of the model", "merge or remove the category, or leave this predictor out of that part"),
}
NEW_KEYS = {"cnt_zi", "cnt_hurdle", "cnt_trunc"}


def ANALYSIS_SPECS():
    from statexplore.analysis.counts import specs

    return specs()


def CAPABILITIES():
    from statexplore.analysis.counts import capabilities

    return capabilities()


def TYPED_KINDS():
    from statexplore.analysis.counts import typed_kinds

    return typed_kinds()


def V170_EDU_CODE_ROUTES(Route):
    """Count models and diagnostic accuracy."""
    from statexplore.export.edu_code_routes.counts import routes

    return routes(Route)
