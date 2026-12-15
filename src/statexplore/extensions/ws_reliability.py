"""Workstream B (rel) registrations: reliability routes R01-R08 (analysis.reliability), item screening R09
(analysis.item_screening), the Scale Development assistant R10 and their refusal / flag ids (ROUTE_ROSTER.csv,
workstream B). Plain data at top level; application modules are imported inside the callables."""
from __future__ import annotations

from statexplore.extensions import PageEntry

SIM_IDS = ("SIM12",)      # teaching simulation (teaching_library/sim_reliability.py)
NEW_KEYS = {"rel_alpha", "rel_omega", "rel_omega_h", "rel_split_half", "rel_kr", "rel_ordinal", "rel_compare"}

# id -> (reason, supported alternative). Flags (attached warnings, never refusals): r04.if_deleted.changed_sample,
# r07.kr21.unequal_difficulty.
rel_flags = ("r04.if_deleted.changed_sample", "r07.kr21.unequal_difficulty")
_defs = {
    "r01.alpha.too_few_items": (
        "refusal", "Cronbach's alpha (and KR-20 / split-half) needs at least 2 items.",
        "Choose two or more items of the scale."),
    "r01.alpha.zero_total_variance": (
        "refusal", "The total score is the same for every analysed respondent, so the coefficient is 0/0 (undefined).",
        "Check the item coding and the analysed rows; describe the items in Item screening."),
    "r01.alpha.std.constant_item": (
        "refusal", "Standardized alpha needs every inter-item correlation; a constant item has none, so standardized "
                   "alpha is not defined. Raw alpha is still reported (with this warning).",
        "Report raw alpha, or define a new scale version without the constant item (explicit confirmation)."),
    "r01.alpha.pairwise": (
        "refusal", "Pairwise-deletion covariances mix different respondents for each item pair: the coefficient "
                   "describes no single sample and the matrix may not be positive definite.",
        "Use listwise complete cases (default), or the multiple-imputation routes in the Missing Data workspace."),
    "r02.omega.heywood": (
        "refusal", "The one-factor ML solution is inadmissible: an item's uniqueness is at the lower bound (Heywood "
                   "case, communality >= 1). Omega is never computed from a clipped solution.",
        "Inspect near-duplicate or problematic items and the sample size; report alpha with its assumptions, or "
        "examine the dimensionality in the PCA/EFA workspace."),
    "r02.omega.nonconvergence": (
        "refusal", "The one-factor ML fit (stats::factanal) did not converge from any of the 10 deterministic starts.",
        "Inspect the items (constant, duplicated or nearly collinear items) and the sample; alpha is still available."),
    "r02.omega.underidentified": (
        "refusal", "A one-factor model is not identified here: it needs at least 3 non-constant items with a "
                   "nonsingular correlation matrix.",
        "Use alpha or split-half reliability for fewer items, or add items."),
    "r02.omega.correlated_errors": (
        "refusal", "A congeneric model with correlated errors needs a confirmatory factor model (CFA workspace, "
                   "planned for v1.8); it is not fitted here.",
        "Fit the congeneric model without correlated errors and read the residual correlations shown as "
        "dimensionality diagnostics."),
    "r02.omega.ordinal_unconfirmed": (
        "refusal", "Ordinal (or binary) items would be treated as interval scores without your confirmation.",
        "Use latent-response (ordinal) reliability, or confirm 'treat ordinal codes as interval scores' explicitly."),
    "r03.omega_h.two_group_factors": (
        "refusal", "A Schmid-Leiman / bifactor general factor with only 2 group factors is not identified without an "
                   "arbitrary equality constraint.",
        "Use at least 3 group factors (each with enough items), or report omega total."),
    "r03.omega_h.cfa_bifactor": (
        "refusal", "A confirmatory bifactor model needs a CFA engine (lavaan), which StatExplore does not ship (owner "
                   "decision OWN-160-07).",
        "Use the exploratory Schmid-Leiman or exploratory bifactor omega hierarchical (labelled exploratory)."),
    "r03.omega_h.unidentified": (
        "refusal", "Omega hierarchical needs an identified general factor; an unrotated or single-level EFA has none.",
        "Use the Schmid-Leiman or exploratory bifactor solution with >= 3 group factors."),
    "r03.omega_h.inadmissible": (
        "refusal", "The hierarchical / bifactor solution is inadmissible (Heywood case, negative general-factor "
                   "loadings, an unconverged or replaced rotation, or a second-order loading >= 1).",
        "Inspect the items and the number of group factors in the PCA/EFA workspace; report omega total."),
    "r04.item_rest.zero_variance": (
        "refusal", "The corrected item-total correlation is undefined because the item or the rest score is constant.",
        "Inspect the item distribution in Item screening."),
    "r04.if_deleted.changed_sample": (
        "warning", "This coefficient was computed on a DIFFERENT sample (respondents complete on the remaining items): "
                   "it is not comparable with the same-sample table.",
        "Compare scale versions on identical respondents (same-sample if-deleted table or the paired comparison)."),
    "r05.sb.unequal_halves": (
        "refusal", "The Spearman-Brown step-up assumes two halves of equal length; these halves differ in length.",
        "Use the Flanagan-Rulon (Guttman) split-half coefficient, which is defined for any split."),
    "r05.split.search_max": (
        "refusal", "Choosing the highest coefficient after searching over splits capitalizes on chance and is not a "
                   "reliability estimate of a declared split.",
        "Declare one split (odd/even, first/last, a seeded random split or your own items) before computing it."),
    "r05.sb.undefined": (
        "refusal", "The split-half coefficient is undefined: a half score is constant or the half correlation is -1.",
        "Check the split composition and item coding; the Flanagan-Rulon coefficient may still be defined."),
    "r06.polychoric.sparse_cell": (
        "refusal", "A declared category is unobserved or a bivariate item table has an empty cell; StatExplore applies "
                   "no hidden continuity correction.",
        "Collapse categories through an explicit, confirmed recoding, or use observed-score alpha on the codes."),
    "r06.polychoric.non_pd": (
        "refusal", "The polychoric / tetrachoric matrix is not positive definite; it is not smoothed silently.",
        "Inspect sparse categories and item pairs; use observed-score coefficients."),
    "r06.latent_as_observed": (
        "refusal", "A latent-response coefficient (ordinal alpha / latent omega) is not the reliability of the "
                   "observed sum score and cannot be used as one.",
        "Use the Green-Yang observed-score omega (categorical omega) or observed-score alpha."),
    "r07.kr.non_binary": (
        "refusal", "KR-20 / KR-21 need items explicitly scored 0/1; at least one item has other values.",
        "Score the items 0/1 explicitly (Score definition), or use Cronbach's alpha."),
    "r07.kr21.unequal_difficulty": (
        "warning", "KR-21 assumes equal item difficulties; the item proportions differ by more than the chosen "
                   "descriptive threshold, so KR-21 understates reliability.",
        "Report KR-20 (identical to raw alpha for 0/1 items)."),
    "r08.compare.different_samples": (
        "refusal", "Coefficients computed on different respondents are not a paired comparison.",
        "Compare the versions on identical respondents (same-sample paired bootstrap), or show the coefficients side "
        "by side as a descriptive, labelled changed-sample comparison."),
    "r08.ci.unstable_bootstrap": (
        "refusal", "The bootstrap interval is withheld: more than 5 % of the replicates are invalid, or the BCa "
                   "correction is undefined.",
        "Report the point estimate with the replicate counts; consider a larger sample or the percentile interval."),
    "r08.ci.unverified_method": (
        "refusal", "This interval method is not verified for this coefficient (no blanket Wald intervals).",
        "Use the respondent bootstrap (BCa or percentile), or the Feldt F interval for raw alpha / KR-20."),
    "r10.auto_removal": (
        "refusal", "Items are never removed automatically; diagnostics only suggest what to inspect.",
        "Select the items yourself and confirm the new scale version explicitly."),
    "r10.unconfirmed_step": (
        "refusal", "This step has not been confirmed; the assistant does not advance without your confirmation.",
        "Review the step's diagnostics and confirm it (or go back and change it)."),
}
REFUSALS = {k: (v[1], v[2]) for k, v in _defs.items()}

# The R10 Scale Development Assistant (gui/pages/scale_dev.py) is a tab of the single "Scale Development" workspace
# registered by ws_infra (gui/pages/scale.py ScaleWorkspace), next to the D02 "Score definition" tab (integration).
GUI_PAGES = [PageEntry("Reliability", "statexplore.gui.pages.reliability:ReliabilityPage", after="Analysis Builder")]


def ANALYSIS_SPECS():
    from statexplore.analysis.reliability import specs

    return specs()


def CAPABILITIES():
    from statexplore.analysis.reliability import capabilities

    return capabilities()


def EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.reliability import routes

    return routes(Route)


def TYPED_KINDS():
    from statexplore.analysis.reliability import typed_kinds

    return typed_kinds()
