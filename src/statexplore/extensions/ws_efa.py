"""Workstream D (efa) registrations: PCA and exploratory factor analysis F01-F09 (analysis.factor,
analysis.factor_compare), the Factor Analysis workspace, the SIM15 extraction / rotation simulation and the refusal /
flag ids of ROUTE_ROSTER.csv workstream D (plus two declared additional ids, WS_EFA_NOTES.md section 4).
Plain data at top level; application modules are imported inside the callables."""
from __future__ import annotations

from statexplore.extensions import PageEntry

SIM_IDS = ("SIM15",)       # factor extraction / rotation simulation (teaching_library/sim_factor.py)
NEW_KEYS = {"fa_matrix", "fa_pca", "fa_retention", "fa_efa"}

# id -> (kind, reason, supported alternative). Flags (attached warnings, never refusals): f01.pca.rank_deficient.
efa_flags = ("f01.pca.rank_deficient",)
_defs = {
    # F01
    "f01.pca.constant_column": (
        "refusal", "An item is constant in the analysed rows: it has no correlation with any other item, so the "
                   "correlation matrix (and every component or factor of it) is undefined.",
        "Leave the constant item out (explicit choice), or check its coding and the analysed rows."),
    "f01.pca.matrix_only_scores": (
        "refusal", "Component scores need the respondents' item values; a correlation matrix alone has none.",
        "Run the PCA on the raw data (one row per respondent) to obtain row-aligned scores."),
    "f01.pca.rank_deficient": (
        "flag", "The matrix is rank deficient: eigenvalues at or below 1e-10 x the largest are reported as zero (no "
                "ridge, no smoothing); those components carry no variance and have no standardized scores.",
        "Look for items that are exact linear combinations of others (e.g. a total score) and decide explicitly."),
    # F02
    "f02.efa.heywood": (
        "refusal", "The solution is improper (Heywood case): an item's communality reached 1 (uniqueness at the lower "
                   "bound 0.005 or below). It is reported, never clipped or fixed silently, and not used further.",
        "Inspect near-duplicate items, the number of factors and the sample size; try another extraction method or "
        "fewer factors (your explicit choice)."),
    "f02.efa.nonconvergence": (
        "refusal", "The factor extraction did not converge (iteration limit, or a non-zero gradient at the returned "
                   "solution); unconverged estimates are not reported as a solution.",
        "Try fewer factors or another extraction method; inspect problematic items."),
    "f02.efa.non_pd": (
        "refusal", "The analysed correlation matrix is not positive definite (or has undefined entries); no factor "
                   "model is fitted to it and it is never smoothed without your consent.",
        "Use listwise complete cases and inspect sparse categories / collinear items. Consented eigenvalue smoothing "
        "(Correlation matrix step) shows a sensitivity comparison with the original matrix only; it does not enable "
        "factor extraction (OWN-160-19)."),
    "f02.efa.too_many_factors": (
        "refusal", "Too many factors for maximum likelihood: the model has negative degrees of freedom "
                   "((p - m)^2 - (p + m))/2 < 0 and is not identified.",
        "Choose fewer factors, or add items."),
    "f02.efa.fit_tests_invalid_matrix": (
        "refusal", "Normal-theory ML fit statistics (chi-square, RMSEA, TLI, BIC) are valid only for ML on a Pearson "
                   "matrix of complete continuous data with known n; they are not reported for this matrix / method.",
        "Interpret the residual correlations and RMSR descriptively, or use ML on a complete-data Pearson matrix."),
    # F03
    "f03.polychoric.sparse_cells": (
        "refusal", "A bivariate table of two items has an empty cell, or a declared category is unobserved; "
                   "StatExplore applies no hidden continuity correction to polychoric / tetrachoric correlations.",
        "Collapse categories through an explicit, confirmed recoding, or analyse the item codes with a Pearson matrix "
        "(confirming interval treatment)."),
    "f03.matrix.hidden_smoothing": (
        "refusal", "Smoothing, ridging or a continuity correction would change the analysed matrix; this needs your "
                   "explicit consent.",
        "Tick the consent box (the original matrix and a sensitivity comparison are kept), or analyse a positive "
        "definite matrix."),
    "f03.matrix.ordinal_unconfirmed": (
        "refusal", "Ordinal or binary item codes would be treated as interval scores in a Pearson matrix without your "
                   "confirmation.",
        "Use a polychoric / tetrachoric matrix, or confirm 'treat ordinal codes as interval scores' explicitly."),
    # F04
    "f04.bartlett.invalid_matrix": (
        "refusal", "Bartlett's sphericity test assumes a Pearson matrix from complete multivariate-normal data; it is "
                   "not an exact test for a pairwise, polychoric, mixed, smoothed or unknown matrix.",
        "Report KMO and the eigenvalues descriptively, or use a listwise Pearson matrix from raw data."),
    "f04.kmo.singular": (
        "refusal", "The correlation matrix is singular or not positive definite: its inverse (anti-image) and "
                   "determinant are undefined, so KMO and Bartlett cannot be computed.",
        "Remove exactly collinear items (explicit choice) or resolve the non-positive-definite pairwise / sparse matrix."),
    "f04.bartlett.n_unknown": (
        "refusal", "Bartlett's test needs the sample size, which was not declared for this correlation matrix.",
        "Declare n for the matrix input, or run on the raw data."),
    # F05
    "f05.pa.ordinal_normal_null": (
        "refusal", "A multivariate-normal null does not have the ordinal structure of polychoric correlations; it is "
                   "not a verified null for them.",
        "Use the permutation null (polychoric recomputed per replicate)."),
    "f05.retention.auto_select": (
        "refusal", "The number of factors is never selected automatically; scree, parallel analysis and MAP are "
                   "descriptive evidence that can disagree.",
        "Review the criteria and choose the number of factors yourself (it is recorded as your selection)."),
    # F06
    "f06.map.singular": (
        "refusal", "Velicer's MAP (and the SMC-reduced eigenvalues) need a positive definite correlation matrix; this "
                   "one is singular or not positive definite.",
        "Remove exactly collinear items or resolve the non-positive-definite matrix; the PCA eigenvalues remain "
        "available in the PCA route."),
    # F07
    "f07.rot.nonconvergence": (
        "refusal", "The rotation did not converge from any start; an unconverged rotation is not reported.",
        "Try another rotation or fewer factors; the unrotated solution is available with rotation 'none'."),
    # F08
    "f08.scores.matrix_only": (
        "refusal", "Factor scores need each respondent's item values; a correlation matrix alone has none.",
        "Run the EFA on the raw data to obtain row-aligned scores."),
    "f08.scores.missing_items": (
        "refusal", "A respondent with a missing item has no factor score: scoring missing patterns is not verified.",
        "Score complete respondents only (default), or impute the items in the Missing Data workspace first."),
    "f08.scores.unidentified": (
        "refusal", "Factor scores need an identified, proper solution; this one is improper (Heywood) or did not "
                   "converge.",
        "Resolve the extraction problem first (fewer factors, another method, inspect items)."),
    "f08.bootstrap.unaligned": (
        "refusal", "Bootstrap loadings are averaged only after sign / permutation alignment; unaligned loadings mix "
                   "arbitrary factor orders and signs.",
        "Use the aligned bootstrap summaries (congruence and aligned percentile intervals)."),
    "f08.bootstrap.unstable": (
        "refusal", "The bootstrap loading intervals are withheld: more than 5 % of the replicates were invalid or "
                   "could not be matched to the full-sample factors.",
        "Report the full-sample solution with the replicate counts; consider fewer factors or a larger sample."),
    # F09
    "f09.auto_delete": (
        "refusal", "Items are never deleted automatically; loading diagnostics only describe what to inspect.",
        "Select the items yourself and confirm a new item set explicitly (recorded with your reason)."),
    "f09.compare.different_samples": (
        "refusal", "These solutions were computed on different samples (different n or rows); they are not a "
                   "same-sample comparison.",
        "Refit the specifications on identical respondents, or read the side-by-side table as a labelled "
        "different-sample description."),
}
REFUSALS = {k: (v[1], v[2]) for k, v in _defs.items()}

GUI_PAGES = [PageEntry("Factor Analysis", "statexplore.gui.pages.factor:FactorPage", after="Analysis Builder")]


def ANALYSIS_SPECS():
    from statexplore.analysis.factor import specs

    return specs()


def CAPABILITIES():
    from statexplore.analysis.factor import capabilities

    return capabilities()


def TYPED_KINDS():
    from statexplore.analysis.factor import typed_kinds

    return typed_kinds()


def VIZ_ADAPTERS():
    from statexplore.viz.factor_viz import ADAPTERS

    return dict(ADAPTERS)


def EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.factor import routes

    return routes(Route)
