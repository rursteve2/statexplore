"""Workstream F (long) registrations: within/between and contextual effects (L06), growth (L07), verified spline /
nonlinear growth and Gaussian residual covariance structures (L08) - analysis.long_struct on top of the structured
mixed-model route - with their refusal / flag ids (ROUTE_ROSTER.csv workstream F; extra ids are listed in
docs/v1.6.0/WS_LONG_NOTES.md). Plain data at top level; application modules are imported inside the callables.
The l09.* ids are declared by workstream E (ws_mixed) and reused here."""
from __future__ import annotations

from statexplore.extensions import PageEntry

GUI_PAGES = [PageEntry("Longitudinal Growth & Covariance", "statexplore.gui.pages.long_builder:LongBuilderPage",
                       after="Structured Mixed Models")]

_RESID = ("compound symmetry / AR(1) / heterogeneous AR(1) / heterogeneous CS / Toeplitz / unstructured (mmrm, no random "
          "effects), continuous-time AR(1) (mmrm sp_exp without, nlme corCAR1 with a subject random block), "
          "heterogeneous independent variances (nlme gls varIdent), AR(1) with a subject random block (nlme lme)")

REFUSALS = {
    # ---- L06 within / between ----
    "l06.l2_not_constant": (
        "a predictor declared at level 2 (cluster / person level) is not constant within its cluster on the analysed "
        "rows (exact check, tolerance 0)",
        "use its cluster mean (D04 group mean) as the level-2 predictor and the within component at level 1, or "
        "declare it as a level-1 predictor"),
    "l06.wb.recentered_subset": (
        "the within / between variables were centred on a different set of rows than the current analysis (for "
        "example a filter added after centring); the means are never recomputed silently on the filtered subset",
        "re-derive the within / between variables explicitly for the current rows (D04, recorded eligible rows), or "
        "remove the filter"),
    "l06.wb.inconsistent": (
        "the within / between declaration does not match its derived variables (source, grouping factor, eligible "
        "rows, operation) or the model (main effects, random-block grouping)",
        "create the decomposition with the within-between builder (D04 within-centred variable and group mean of the "
        "same source, group and eligible rows) and enter both as main effects with a random block on that group"),
    "l06.wb.conditional": (
        "the within / between components are in interaction terms, so their effects are conditional on the "
        "moderators at 0 / the reference level",
        "read the within / between / contextual effects at the moderator values you need (simple slopes)"),
    # ---- L07 growth ----
    "l07.duplicate_time": (
        "a subject has more than one analysed row at the same time value; a growth model needs one observation per "
        "subject and time",
        "aggregate the duplicates with an explicit, recorded rule (long-to-wide reshape with an aggregation policy) "
        "or correct the time values"),
    "l07.extrapolation": (
        "a requested curve value, derivative or profile lies outside the analysed time range or the observed values "
        "/ categories of the other predictors",
        "request times and profiles within the analysed data"),
    "l07.knot_outside_range": (
        "a knot (or a boundary knot) is not strictly inside the analysed time range, or the distinct analysed times "
        "cannot identify the time basis",
        "place knots strictly between the first and last analysed time, with data on both sides"),
    "l07.time.undeclared": (
        "the time variable, its units, origin or basis is not declared explicitly (the schedule is never inferred "
        "from row order or from a second coding of time)",
        "declare a numeric time variable with units and origin in the growth builder"),
    # ---- L08 splines / nonlinear / residual covariance ----
    "l08.resid.ar1_irregular": (
        "a discrete AR(1)-type structure (AR(1), heterogeneous AR(1), Toeplitz) needs equally spaced occasions; the "
        "analysed times are irregular, and an occasion index would silently assume equal spacing",
        "use the continuous-time AR(1) structure (car1) on the actual times"),
    "l08.resid.us_sparse": (
        "an unstructured residual covariance needs every pair of occasions observed together in enough subjects "
        "(>= 5) and more subjects than occasions",
        "use a structure with fewer parameters (Toeplitz, heterogeneous AR(1), compound symmetry) or continuous-time "
        "AR(1)"),
    "l08.resid.sparse_occasion": (
        "a structure with occasion-specific parameters needs at least 5 subjects observed at every occasion",
        "use a homogeneous structure (compound symmetry, AR(1), continuous-time AR(1))"),
    "l08.resid.unidentified_combo": (
        "random effects together with this residual covariance are not identified (a random intercept duplicates "
        "the compound-symmetry part; unstructured / Toeplitz residuals absorb any random-effect covariance)",
        "use either the random effects with independent / AR(1) / CAR(1) residuals, or the residual structure "
        "without random effects (marginal model)"),
    "l08.resid.combo_unverified": (
        "this combination of random effects and residual covariance is not a verified route",
        "Supported: " + _RESID),
    "l08.resid.duplicate_time": (
        "a subject has two analysed rows at the same time; the residual covariance needs distinct times within "
        "each subject",
        "aggregate the duplicates with an explicit, recorded rule or correct the time values"),
    "l08.resid.non_gaussian": (
        "residual covariance structures are offered for Gaussian outcomes only",
        "use a Gaussian outcome, or a GLMM with random effects for the within-subject dependence"),
    "l08.resid.not_pd": (
        "the fitted residual covariance matrix is not positive definite; inference on the fixed effects is withheld",
        "use a structure with fewer parameters or check the occasion coverage"),
    "l08.df.unavailable": (
        "Satterthwaite / Kenward-Roger df are not available for this nlme engine (gls / lme / nlme); no df are "
        "invented",
        "use asymptotic Wald z inference, or a residual structure without random effects (mmrm, Satterthwaite / "
        "Kenward-Roger df)"),
    "l08.nonlinear.generic": (
        "arbitrary nonlinear model code is not offered; the verified nonlinear growth routes are the asymptotic "
        "(SSasymp) and three-parameter logistic (SSlogis) curves with a random asymptote and no covariates",
        "use SSasymp or SSlogis, or a spline growth model (natural cubic / B-spline) in the linear mixed model"),
    "l08.nonlinear.reml_unverified": (
        "REML for the nonlinear growth models failed its predeclared verification (OWN-160-09): nlme's nonlinear "
        "'REML' returns the ML fixed effects and the ML variance ratio with the residual variance rescaled by "
        "N / (N - p), which no independent REML criterion reproduces",
        "fit the nonlinear growth model by ML (Lindstrom-Bates approximation, verified against an independent "
        "implementation)"),
    "l08.option.unsupported": (
        "this post-fit option (predictions, VPC, influence refits, custom contrasts of the structured workspace) is "
        "not offered with the nlme / mmrm engines",
        "use the growth curve / derivative tables at declared times of the longitudinal builder"),
}

NEW_KEYS = {"mixed_longitudinal"}
SIM_IDS = ("SIM16",)      # teaching simulation: within / between effects with sign reversal (teaching_library/sim_long.py)


def CAPABILITIES():
    from statexplore.analysis.long_struct import capabilities

    return capabilities()


def TYPED_KINDS():
    from statexplore.analysis.long_struct import typed_kinds

    return typed_kinds()


def ANALYSIS_SPECS():
    from statexplore.analysis.long_struct import specs

    return specs()


def VIZ_ADAPTERS():
    from statexplore.viz.long_viz import ADAPTERS

    return dict(ADAPTERS)


# ---- teaching (T01-T04, workstream F): lesson routes of the longitudinal workspace and 'Your analysis in R' ----
def TEACHING_ROUTES():
    """Route ids of the Longitudinal Growth & Covariance workspace (derived from long_struct's declared choices); the
    Analysis Builder spec adds its own registry:mixed_longitudinal?... routes. Lessons method.L06-L08 map them."""
    from statexplore.analysis import long_struct as LS

    out = ["long:wb", "long:wb.mundlak", "long:wb.centred_between", "long:level2", "long:derivative", "long:curve",
           "long:profile_difference", "long:traces", "long:resid.random_ar1"]
    out += [f"long:growth.form={k}" for k in LS.FORMS]
    out += [f"long:resid={k}" for k in LS.STRUCTURES]
    out += [f"long:nonlinear={k}" for k in LS.NONLINEAR]
    return out


def EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.long_struct import routes

    return routes(Route)
