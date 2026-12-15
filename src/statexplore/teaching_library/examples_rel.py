"""v1.6.0 workstream B: worked examples of the reliability routes (R01-R08), registered into teaching_library.examples.

Expected values: tests/fixtures/v160/PF127_rel_teaching/examples_reference.R (independent native R ->
examples_expected.json there), appended to the package file data/examples_expected.json. Checked cells are numeric table cells of the production result."""
from __future__ import annotations

WB = [f"wb{i}" for i in range(1, 7)]
SYM = ["tired", "sleep", "energy", "concentrate", "nausea", "appetite", "taste", "bowel", "pain_day", "pain_night",
       "pain_move", "pain_rest"]

CHECKS: dict[str, list[tuple]] = {
    "ex.R01": [("Reliability coefficients", 0, "estimate", "alpha"), ("Reliability coefficients", 1, "estimate", "std_alpha"),
               ("Reliability coefficients", 0, "ci_low", "feldt_low"), ("Reliability coefficients", 0, "ci_high", "feldt_high"),
               ("Item statistics", 0, "item_rest_r", "item_rest_1"), ("Item statistics", 0, "alpha_if_deleted", "alpha_drop_1")],
    "ex.R02": [("Omega coefficients", 0, "estimate", "omega_obs"), ("Omega coefficients", 1, "estimate", "omega_model")],
    "ex.R03": [("Omega hierarchical", 0, "estimate", "omega_h"), ("Omega hierarchical", 2, "estimate", "ecv")],
    "ex.R05": [("Split-half reliability", 0, "half_r", "r"), ("Split-half reliability", 0, "estimate", "sb"),
               ("Split-half reliability", 1, "estimate", "fr")],
    "ex.R06": [("Ordinal reliability", 0, "estimate", "ordinal_alpha"), ("Ordinal reliability", 1, "estimate", "omega_latent"),
               ("Ordinal reliability", 2, "estimate", "green_yang")],
    "ex.R07": [("KR coefficients", 0, "estimate", "kr20"), ("KR coefficients", 1, "estimate", "kr21")],
    "ex.R08": [("Scale comparison", 0, "estimate", "alpha_a"), ("Scale comparison", 1, "estimate", "alpha_b"),
               ("Scale comparison", 2, "estimate", "diff")],
}
TOLERANCE = {
    "ex.R02": (1e-4, "stats::factanal stops at its own optimiser tolerance; the reference minimises the same ML "
                     "objective independently (optim, factr = 1), so omega agrees to the PAR tier (abs 1e-4) of the "
                     "binding contract"),
}


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    add("ex.R01", "method.R01", "Internal consistency of a six-item wellbeing scale", "ds.wellbeing6", "registry",
        "rel_alpha", v(items=WB), {"ci": "feldt"},
        steps("Reliability workspace > Cronbach's alpha with item analysis.", "Items: wb1..wb6; interval: Feldt F.",
              "Run; read the coefficient table, then the item statistics (same respondents for every column)."),
        "Raw and standardized alpha with a Feldt interval, corrected item-total correlations and alpha if deleted.")
    add("ex.R02", "method.R02", "Omega total of the wellbeing scale (one-factor model)", "ds.wellbeing6", "registry",
        "rel_omega", v(items=WB), {"ci": "none", "if_deleted": False},
        steps("Reliability workspace > McDonald's omega total.", "Items: wb1..wb6; no interval.",
              "Run; compare the observed-denominator and model-implied omega and read the dimensionality diagnostics."),
        "Omega total of the unit-weighted sum under the congeneric one-factor model.")
    add("ex.R03", "method.R03", "General-factor saturation of a 12-symptom checklist", "ds.symptoms12", "registry",
        "rel_omega_h", v(items=SYM), {"method": "schmid_leiman", "groups": 3},
        steps("Reliability workspace > Omega hierarchical (exploratory).", "Items: the 12 symptoms; Schmid-Leiman; "
              "3 group factors.", "Run; read omega_h next to omega total and the ECV."),
        "Exploratory Schmid-Leiman omega hierarchical: how much of the total score reflects one general factor.")
    add("ex.R05", "method.R05", "Odd / even split-half reliability", "ds.wellbeing6", "registry", "rel_split_half",
        v(items=WB), {"split": "odd_even", "ci": "none"},
        steps("Reliability workspace > Split-half reliability.", "Items: wb1..wb6; split: odd / even positions.",
              "Run; check the split composition table."),
        "One declared split: Spearman-Brown for equal halves and Flanagan-Rulon.")
    add("ex.R06", "method.R06", "Ordinal pain-interference items: latent and observed-score reliability",
        "ds.pain_ordinal5", "registry", "rel_ordinal", v(items=[f"pain{i}" for i in range(1, 6)]), {},
        steps("Reliability workspace > Ordinal reliability.", "Items: pain1..pain5 (ordinal 0-3).",
              "Run; distinguish the latent-response coefficients from the observed-score Green-Yang omega."),
        "Polychoric ordinal alpha and latent omega (latent responses) versus the reliability of the observed sum.")
    add("ex.R07", "method.R07", "KR-20 and KR-21 of an eight-question quiz", "ds.quiz8", "registry", "rel_kr",
        v(items=[f"q{i}" for i in range(1, 9)]), {},
        steps("Reliability workspace > KR-20 / KR-21.", "Items: q1..q8 (0 / 1).",
              "Run; read the KR-21 warning about unequal difficulty."),
        "KR-20 equals raw alpha for 0/1 items; KR-21 assumes equal difficulty and is lower here.")
    add("ex.R08", "method.R08", "Does dropping item 6 change reliability? (same respondents)", "ds.wellbeing6",
        "registry", "rel_compare", v(items=WB), {"version_b": "1-5", "ci": "none"},
        steps("Reliability workspace > Compare two scale versions.", "Items: wb1..wb6; version A = all, version B = "
              "items 1-5; identical respondents.", "Run; the difference A - B is on the same respondents."),
        "Paired comparison of raw alpha between two versions of the scale on identical respondents.")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)
