"""Workstream G (med) registrations: multilevel mediation (1-1-1, 2-1-1, 2-2-1), moderated mediation and indirect-effect
intervals, multilevel moderation (M01-M05; analysis.mlmed), their refusal / flag ids (ROUTE_ROSTER.csv workstream G plus
the ids listed in docs/v1.6.0/WS_MED_NOTES.md), the Multilevel Mediation & Moderation workspace, typed records (schema
0.12) and the 'Your analysis in R' routes.

Plain data at top level (read while shared modules import); application modules are imported inside the callables.
E's ids `l09.l2_varies_within` / `l09.alias` are reused, never redeclared.
"""
from __future__ import annotations

from statexplore.extensions import PageEntry

_ALT_FIXED = ("fixed a and b paths with separate equations and the cluster bootstrap, or the joint (stacked) model with "
              "the joint Monte Carlo interval")

REFUSALS = {
    # ---- M01 ----
    "m01.random_slopes.separate_models": (
        "random a and b paths estimated in two separate models leave Cov(a_j, b_j) unestimable, but the average "
        "within indirect effect is E[a_j b_j] = a b + Cov(a_j, b_j); a product of separate random-slope means would "
        "be biased whenever the paths covary",
        "random paths: the joint stacked model (Bauer, Preacher & Gil 2006) with the joint Monte Carlo interval; or "
        "fixed paths with separate equations"),
    "m01.conflated_levels": (
        "a coefficient that mixes the within- and between-cluster association (raw, undecomposed X or M) cannot be "
        "multiplied into a level-specific indirect effect",
        "decompose X and M into within and between components in both equations (done automatically by this route) "
        "and report a_w b_w and a_b b_b separately"),
    "m01.no_within_variance": (
        "a variable declared level-1 does not vary within clusters on the analysed rows, so its within path is not "
        "defined",
        "declare the design with that variable at level 2 (2-1-1 or 2-2-1 mediation)"),
    "m01.random_slopes.design": (
        "random a / b paths are defined only for the within paths of 1-1-1 mediation (level-2 predictors and "
        "mediators have no within-cluster slope)",
        "fixed paths for 2-1-1 / 2-2-1 designs, or a 1-1-1 design"),
    "m01.random_slopes.unverified": (
        "random a / b paths (joint stacked model, E[a_j b_j] = a b + Cov(a_j, b_j)) failed their predeclared calibration "
        "(PF117: interval coverage and random-path SD bias outside the bands with 30 clusters), so the route is not "
        "offered in this version (owner decision OWN-160-09)",
        "fixed a and b paths (separate equations with the cluster bootstrap); report that the indirect effect may vary "
        "between clusters"),
    "m01.random_slopes.bootstrap": (
        "a cluster bootstrap of the stacked random-path model (one nlme refit per replicate) exceeds the analysis run "
        "time, so it is not offered",
        "the joint Monte Carlo interval of the stacked model (variance parameters drawn from their approximate "
        "covariance)"),
    # ---- M02 / M03 ----
    "m03.too_few_clusters": (
        "fewer than 10 clusters: cluster-level paths and the cluster bootstrap are not identified reliably",
        "collect more clusters, or describe the clusters individually; with 10-29 clusters the route runs with a "
        "warning"),
    "m03.few_clusters": (
        "only 10-29 clusters: between-level paths and cluster-bootstrap intervals are imprecise and may undercover",
        "interpret the between-level estimates cautiously; more clusters improve them"),
    "m03.collinear_paths": (
        "the terms of a mediation equation are collinear on the analysed rows (e.g. the cluster-level M is an exact "
        "function of X), so a path is not identified and R would drop it silently",
        "check the variables (M must carry information beyond X at its level), or drop the redundant variable"),
    "m03.mc_joint_unavailable": (
        "the joint (stacked) model is not offered for 2-2-1 mediation: the a path is a cluster-level regression with "
        "one row per cluster",
        "the cluster bootstrap (default), or independent Monte Carlo draws of the cluster-level a path and the "
        "multilevel b path"),
    # ---- M04 ----
    "m04.nonlinear": (
        "the outcome or mediator is not continuous (nonlinear link), or a natural indirect effect was requested: a "
        "product of paths is not a validated indirect-effect estimand outside linear additive models",
        "use continuous mediator and outcome (linear additive models); binary / count outcomes can be analysed with "
        "multilevel moderation (GLMM, link scale) or a structured mixed model per path, without an indirect effect"),
    "m04.unaligned_draws": (
        "draws or bootstrap replicates of different paths do not come from the same replicates (different keys, "
        "seeds or orders), so their products would not have the joint distribution of the estimates",
        "compute every path, product and contrast from the same replicate / draw (as this route does), or use "
        "independent draws only with separate fixed-path equations (labelled)"),
    "m04.time_order": (
        "the declared measurement order contradicts the mediation path X -> M -> Y (the mediator or outcome was "
        "measured before its predictor)",
        "re-declare the order if it was entered wrongly, or analyse the association without a mediation model "
        "(multilevel moderation or a structured mixed model)"),
    "m04.concurrent": (
        "X, M and Y were declared as measured at the same time: temporal order is not established, so the indirect "
        "estimate describes an association pattern only",
        "a design that measures X before M before Y"),
    "m04.moderator_level": (
        "a level-1 moderator cannot moderate a between-cluster (level-2) path",
        "use the cluster mean of the moderator (D04 between component) as a level-2 moderator, or moderate the "
        "within indirect effect of a 1-1-1 design"),
    "m04.modmed_random": (
        "moderated mediation with random a / b paths is not a verified route",
        "moderated mediation with fixed paths (bootstrap or joint Monte Carlo)"),
    "m04.mc_cov_unavailable": (
        "the approximate covariance of the stacked model's variance parameters is not positive definite, so "
        "Cov(a_j, b_j) cannot be drawn and no Monte Carlo interval is formed",
        "fixed paths (cluster bootstrap), or simplify the random part"),
    "m04.unstable_bootstrap": (
        "more than 5 % of the bootstrap replicates failed (errors or non-convergence), so the bootstrap interval is "
        "withheld",
        "report the point estimates with the replicate counts shown; the joint Monte Carlo interval; more clusters"),
    # ---- M05 ----
    "m05.causal_language": (
        "the text uses causal wording (e.g. 'causes', 'mediates', 'effect of'), but no identification assumptions were "
        "declared: observational multilevel associations do not identify causal (mediated) effects",
        "describe the result as an indirect association, or declare the identification assumptions explicitly "
        "(randomised / unconfounded X, no unmeasured M-Y confounding at each level, temporal order); they are then "
        "printed with every result"),
    "m05.uncentred_level1": (
        "a level-1 variable of the interaction also varies between clusters, so its coefficient and the product term "
        "mix within- and between-cluster associations",
        "create D04 within / between components (Dataset Explorer > derived variables) and use the within component "
        "for a within-level or cross-level interaction"),
    "m05.moderator_values": (
        "the moderator values must be finite numbers separated by commas",
        "enter values such as '-1, 0, 1', or leave the field empty for mean -1 SD / mean / +1 SD"),
}
# flags (attached warnings, never refusals)
med_flags = ("m03.few_clusters", "m04.concurrent", "m05.uncentred_level1")

NEW_KEYS = {"mlmed_mediation", "mlmed_moderation"}

GUI_PAGES = [PageEntry("Multilevel Mediation & Moderation", "statexplore.gui.pages.mlmed:MlmedPage",
                       after="Survey Analysis")]


def ANALYSIS_SPECS():
    from statexplore.analysis.mlmed import specs

    return specs()


def CAPABILITIES():
    from statexplore.analysis.mlmed import capabilities

    return capabilities()


def TYPED_KINDS():
    from statexplore.analysis.mlmed import typed_kinds

    return typed_kinds()


def EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.mlmed import routes

    return routes(Route)
