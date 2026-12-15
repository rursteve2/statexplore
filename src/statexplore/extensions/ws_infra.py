"""Workstream A (infra) registrations: refusal / flag ids of D01-D04 (ROUTE_ROSTER.csv) and the shared-data
workspaces. Plain data only at top level (this module is imported while shared modules load)."""
from __future__ import annotations

from statexplore.extensions import PageEntry

REFUSALS = {
    # D01 derived-variable lineage
    "d01.derive.cycle": ("the derivation would make the variable depend on itself (a cycle in the derived-variable "
                         "lineage)", "derive from imported variables or from derived variables that do not depend on "
                                     "the target"),
    "d01.derive.stale_source": ("a source of this derived variable changed after it was derived; it is never refreshed "
                                "silently", "re-derive it explicitly (Lineage panel > Re-derive), which creates a new "
                                            "version; past results keep the values they were fitted on"),
    "d01.derive.reserved_name": ("the name is reserved or already used (compared case-insensitively after Unicode NFC "
                                 "normalisation)", "choose another name; reserved: .imp, .id, .sx_imp, .sx_id, row_id "
                                                   "and every existing variable name"),
    "d01.derive.overwrite_source": ("a derived variable can never overwrite an imported (source) variable",
                                    "give the derived variable a new name; the imported data stay unchanged"),
    "d01.derive.free_formula": ("free formulas or code are not accepted; derived variables use the closed list of "
                                "operations", "use one of the listed operations (recode, mean/sum of items, reverse, "
                                              "centring, log, ...) or prepare the variable outside StatExplore"),
    "d01.derive.unknown_source": ("a source variable of the derivation does not exist in this dataset",
                                  "choose sources from the dataset's variables"),
    "d01.derive.cancelled": ("the derivation was cancelled; nothing was added", "run the derivation again"),
    # D02 questionnaire scoring
    "d02.score.duplicate_item": ("the same item is listed more than once in one scale or subscale",
                                 "list every item once (use an explicit weight if an item should count more)"),
    "d02.score.out_of_range": ("a value lies outside the item's declared valid range; it is excluded from this "
                               "respondent's score and flagged, never clipped", "correct the data or the declared "
                                                                               "range"),
    "d02.score.zero_answered": ("the respondent answered none of the scored items: no score (no division by zero)",
                                "none needed; the respondent is reported with score NA"),
    "d02.score.structural_item": ("a structurally absent (not applicable) item was left out of the denominator by the "
                                  "declared rule", "declare a different structural rule if this is not intended"),
    "d02.score.inferred_direction": ("item direction is never inferred from correlations or loadings",
                                     "declare each reversed item explicitly in the scale definition"),
    "d02.score.weights_implicit": ("item weights are used only when declared explicitly for every item",
                                   "declare a weight for each item, or score unweighted"),
    "d02.score.auto_impute": ("scoring never imputes missing answers or drops items automatically",
                              "use the min-answered / prorated rule, or the Missing Data & Imputation workspace "
                              "(item-level multiple imputation)"),
    "d02.score.zero_variance_item": ("an item has zero variance in the scored sample (the score is still computed)",
                                     "check the item; it adds a constant to every score"),
    "d02.score.invalid_definition": ("the scale definition is incomplete or inconsistent",
                                     "complete the definition: items, valid ranges, reversed items, rule and minimum "
                                     "answered"),
    "d02.score.inconsistent_scoring": ("items of one scale have inconsistent declared ranges or category sets for the "
                                       "chosen scoring", "declare ranges per item, or score subscales separately"),
    "d02.score.all_missing_item": ("an item is missing for every respondent", "check the item or remove it from the "
                                                                              "definition explicitly"),
    # D03 longitudinal reshape / inspector
    "d03.reshape.duplicate_cell": ("two or more rows have the same (person, time) cell and no aggregation policy was "
                                   "declared", "remove the duplicates in the data, or declare an explicit aggregation "
                                               "(mean / first / last) which is then recorded"),
    "d03.time.row_order_inferred": ("the measurement schedule is never inferred from the row order",
                                    "declare a time variable or an explicit column-to-time mapping"),
    "d03.keys.ambiguous_nesting": ("local person ids are reused across groups and no nesting was declared",
                                   "declare the person key as nested in the group (composite key group + person)"),
    "d03.time.equidistant_substitution": ("irregular measurement times are never replaced by an occasion index "
                                          "silently", "keep the recorded times, or declare an ordered-visit coding "
                                                      "explicitly"),
    "d03.reshape.invalid_spec": ("the reshape specification is incomplete or inconsistent",
                                 "declare the person key, the time key / mapping and the value columns"),
    # D04 centring
    "d04.center.singleton": ("a group has a single eligible observation: its within-group value is 0 by construction",
                             "keep the flag in mind when interpreting within-group effects"),
    "d04.center.stale_sample": ("the centred variable was computed on a different sample than the analysed one",
                                "re-derive the centred variable on the analysed sample (a new version)"),
    "d04.center.mixed_ids": ("the group key has missing or mixed-type ids", "clean the group key (one type, no "
                                                                            "missing ids) or filter those rows"),
}

# v1.6.0 D02 (roster gui_surface "new Scale Development workspace: Score definition tab"), promoted from the Dataset
# Explorer tab once the inherited 19-section inventory pins were superseded (INT-160-02, workstream infra2). The
# Dataset Explorer keeps a "Scale scoring" tab as a shortcut to this workspace.
GUI_PAGES = [PageEntry("Scale Development", "statexplore.gui.pages.scale:ScaleWorkspace",
                       after="Exploratory Data Analysis")]
