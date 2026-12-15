"""v1.6.0 integration workstream (ifix) registrations: refusal / flag ids of the integration features (D01 factor-score
derived variables from a stored EFA solution). Plain data only at top level."""
from __future__ import annotations

REFUSALS = {
    "d01.derive.factor_solution_mismatch": (
        "the factor-score definition does not match the stored factor solution (edited digest, items, factor or "
        "dimensions), or the data are not the data the solution was fitted on (the stored scores are not reproduced)",
        "create the score variable again from the stored EFA result on the same data, or rerun the EFA with factor "
        "scores on the current data"),
    "d01.derive.factor_scores_unavailable": (
        "the chosen result has no stored factor scores (not an exploratory factor analysis, scores = none, matrix "
        "input or a refused result)",
        "rerun the EFA on raw data with a factor-score method (regression, Bartlett or ten Berge), then save its "
        "scores as variables"),
}
