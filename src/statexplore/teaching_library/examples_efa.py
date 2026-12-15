"""v1.6.0 workstream D: worked examples of the PCA / EFA routes (F01-F08), registered into teaching_library.examples.

Expected values: tests/fixtures/v160/PF127_efa_teaching/examples_reference.R (independent native R ->
examples_expected.json there), appended to the package file data/examples_expected.json. Checked cells are numeric
table cells of the production result."""
from __future__ import annotations

SYM = ["fatigue", "weakness", "low_energy", "nausea", "appetite_loss", "stomach_pain", "worry", "low_mood",
       "irritability"]
CLI = [f"workload{i}" for i in range(1, 5)] + [f"support{i}" for i in range(1, 5)]
ABI = ["vocabulary", "reading", "verbal_analogies", "arithmetic", "number_series", "geometry"]

_EV = "Eigenvalues and explained variance"
_LC = "Component loadings: variable-component correlations"
CHECKS: dict[str, list[tuple]] = {
    "ex.F01": [(_EV, 0, "eigenvalue", "ev1"), (_EV, 1, "eigenvalue", "ev2"), (_EV, 0, "percent", "pct1"),
               (_LC, 0, "PC1", "load11"), (_LC, 3, "PC2", "load42")],
    "ex.F03": [("Analysed correlation matrix", 0, "workload2", "r12"),
               ("Thresholds (latent-response scale)", 0, "threshold_1", "tau11"),
               ("Thresholds (latent-response scale)", 0, "threshold_3", "tau13"),
               ("Sampling adequacy (KMO)", ("item", "Overall KMO"), "msa", "kmo")],
    "ex.F05": [("Scree: eigenvalues", 0, "pca_eigenvalue", "ev1"), ("Scree: eigenvalues", 0, "fa_eigenvalue_smc_reduced", "evr1"),
               ("Velicer MAP", 0, "map_squared", "map0"), ("Velicer MAP", 3, "map_squared", "map3"),
               ("Parallel analysis", 0, "null_pca", "null_pca1"), ("Parallel analysis", 2, "null_fa", "null_fa3")],
    "ex.F02": [("Pattern loadings", 0, "communality", "h2_1"), ("Pattern loadings", 0, "ML1", "p11"),
               ("Factor correlations (Phi)", 0, "ML2", "phi12"), ("ML fit statistics", 0, "value", "chi2", "stat"),
               ("ML fit statistics", 1, "value", "df", "df"), ("ML fit statistics", 4, "value", "rmsea")],
    "ex.F07": [("Pattern loadings", 0, "PA1", "p11"), ("Structure coefficients", 0, "PA2", "s12"),
               ("Factor correlations (Phi)", 0, "PA2", "phi12"), ("Pattern loadings", 0, "communality", "h2_1")],
    "ex.F08": [("Loadings (pattern = structure", 0, "ML1", "l11"), ("Factor score weights", 0, "ML1", "w11"),
               ("Factor scores", 0, "ML1", "score11"), ("Factor scores", 0, "ML2", "score12")],
}
_ML = ("psych::fa ML (L-BFGS-B) stops at its own optimiser tolerance; the reference replays the same call but the "
       "fit statistics are recomputed from the pinned formulas, so ML-based values agree to the PAR tier (abs 1e-4) of "
       "the binding contract")
TOLERANCE = {"ex.F02": (1e-4, _ML), "ex.F08": (1e-4, _ML)}


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    add("ex.F01", "method.F01", "Principal components of six ability tests", "ds.efa_ability6", "registry", "fa_pca",
        v(items=ABI), {"n_comp": 2},
        steps("Factor Analysis workspace > 3 PCA.", "Items: the six tests; PCA of the correlation matrix; keep 2 "
              "components.", "Run; read the eigenvalues, then BOTH loading tables (eigenvector coefficients and "
              "variable-component correlations)."),
        "Two components summarise most of the TOTAL variance of six tests; components are not common factors.")
    add("ex.F03", "method.F03", "Polychoric correlations and sampling adequacy of a ward-climate questionnaire",
        "ds.efa_climate8", "registry", "fa_matrix", v(items=CLI), {"matrix": "polychoric"},
        steps("Factor Analysis workspace > 1 Matrix & suitability.", "Items: workload1..support4 (ordinal 1-4); "
              "matrix: polychoric.", "Run; read the thresholds, the matrix diagnostics, KMO and why Bartlett's test "
              "is refused for a polychoric matrix (f04.bartlett.invalid_matrix)."),
        "Two-step polychoric correlations (no continuity correction), latent thresholds and KMO; Bartlett's test is "
        "not applied to a latent matrix.")
    add("ex.F05", "method.F05", "How many factors behind nine symptoms? Scree, parallel analysis and MAP",
        "ds.efa_symptoms9", "registry", "fa_retention", v(items=SYM), {"pa_B": 200, "pa_seed": 7},
        steps("Factor Analysis workspace > 2 Number of factors.", "Items: the nine symptoms; parallel analysis with a "
              "column-permutation null, B = 200, seed 7, 95th percentile; MAP on.",
              "Run; compare the PCA and common-factor criteria and MAP, then choose the number yourself."),
        "Retention evidence is descriptive: the criteria can disagree and none selects the number of factors for you.")
    add("ex.F02", "method.F02", "Three correlated symptom factors (ML extraction, oblimin rotation)",
        "ds.efa_symptoms9", "registry", "fa_efa", v(items=SYM), {"n_factors": 3, "method": "ml", "rotation": "oblimin"},
        steps("Factor Analysis workspace > 4 EFA.", "Items: the nine symptoms; 3 factors (your choice); ML; oblimin.",
              "Run; read the pattern, structure and Phi tables, the communalities and the ML fit statistics."),
        "ML common-factor model with correlated factors; fit statistics are valid here (complete-data Pearson).")
    add("ex.F07", "method.F07", "Pattern vs structure: workload and support factors (polychoric PAF, promax)",
        "ds.efa_climate8", "registry", "fa_efa", v(items=CLI),
        {"n_factors": 2, "method": "pa", "rotation": "promax", "matrix": "polychoric"},
        steps("Factor Analysis workspace > 4 EFA.", "Items: workload1..support4; matrix polychoric; 2 factors; "
              "principal axis; promax.", "Run; toggle the heat map between PATTERN and STRUCTURE coefficients."),
        "With negatively correlated factors a workload item correlates with the support factor (structure) although "
        "its pattern coefficient there is near zero.")
    add("ex.F08", "method.F08", "Factor scores for verbal and numerical ability (regression method)",
        "ds.efa_ability6", "registry", "fa_efa", v(items=ABI),
        {"n_factors": 2, "method": "ml", "rotation": "varimax", "scores": "regression"},
        steps("Factor Analysis workspace > 4 EFA.", "Items: the six tests; 2 factors; ML; varimax; scores: regression "
              "(Thurstone).", "Run; read the score weights and the row-aligned scores (complete respondents only)."),
        "Regression factor scores are estimates (factor indeterminacy); weights and training means / SDs are stored.")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)
