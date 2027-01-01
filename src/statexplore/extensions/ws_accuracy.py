"""v1.9.0 group C registrations: diagnostic accuracy (analysis.accuracy). Plain data at top level."""
from __future__ import annotations

REFUSALS = {
    "d01.reference.unmapped": ("The reference contains codes without a meaning",
                               "assign every code to present, absent, or not clear; people whose follow-up is not finished are not clear, never absent"),
    "d01.rows.repeated": ("Several rows belong to the same person, so they are not independent",
                          "keep one row per person; to compare two scores of the same people, put them in two columns"),
    "d01.class.empty": ("Accuracy needs people with and people without the condition", "check the codes; with only one of the two classes, no ROC curve and no likelihood ratio exist"),
    "d02.cutoff.missing": ("A score needs a cutoff", "enter a cutoff that was fixed before you saw the data, or use the ROC curve, which shows all cutoffs"),
    "d02.result.unmapped": ("The test result contains categories without a meaning", "choose the categories for positive, negative and not clear"),
    "d04.prevalence.invalid": ("An assumed prevalence must be a percentage between 0 and 100", "enter numbers separated by commas, for example 1, 10, 35"),
}
NEW_KEYS = {"dx_table", "dx_roc"}


def ANALYSIS_SPECS():
    from statexplore.analysis.accuracy import specs

    return specs()


def CAPABILITIES():
    from statexplore.analysis.accuracy import capabilities

    return capabilities()


def TYPED_KINDS():
    from statexplore.analysis.accuracy import typed_kinds

    return typed_kinds()
