"""Workstream E (mixed) registrations: structured model builder and advanced mixed models L01-L05, L09-L12
(analysis.model_builder, analysis.mixed_struct) with their refusal / flag ids (ROUTE_ROSTER.csv, workstream E).
Plain data at top level; application modules are imported inside the callables."""
from __future__ import annotations

from statexplore.extensions import PageEntry

GUI_PAGES = [PageEntry("Structured Mixed Models", "statexplore.gui.pages.mixed_builder:MixedBuilderPage",
                       after="Mixed & Longitudinal Models")]

# Flags (attached warnings, never refusals)
mixed_flags = ("l02.singular", "l02.crossed.disconnected", "l04.nb2.poisson_boundary")

_SUPPORTED = ("Supported structures: Gaussian LMM (lme4, REML/ML); binary/binomial, Poisson and Gamma GLMM by Laplace "
              "(glmer), NB2 by Laplace (glmer.nb); AGHQ for a scalar random intercept (glmer) or, with one grouping "
              "factor, NB2 / Gamma / Poisson random intercept + slopes (GLMMadaptive); ordinal clmm")

REFUSALS = {
    # ---- L01 builder / editor ----
    "l01.editor.free_form": (
        "the formula contains something outside the structured grammar (only registered variables, + * : | || / ( ), "
        "I(x^2), log(x), offset(log(exposure)) and cbind(events, trials - events)); nothing is evaluated as R code",
        "build the model in the guided builder, or write the formula with registered variable names and the listed "
        "operators only"),
    "l01.nesting.ambiguous": (
        "two grouping factors share IDs across each other's levels, so it is undecidable whether the same ID in "
        "different groups is one unit (crossed) or two units (IDs numbered within groups)",
        "declare the nesting explicitly ((1 | site/person) = person IDs numbered within site) or declare the "
        "crossing (same ID = same unit) in the builder"),
    "l01.re.levels_ge_obs": (
        "a grouping factor has at least as many levels as there are observations; its variance is not identified "
        "separately from the residual",
        "remove that random-effect block or use a grouping factor with repeated observations per level"),
    "l01.method.unstated": (
        "the estimation method (ML / REML), the likelihood approximation (GLMM) and the inference method must be "
        "stated explicitly; REML exists only for Gaussian models",
        "choose them in the builder (pre-filled: REML + Satterthwaite for Gaussian; ML + Laplace + Wald z for GLMMs)"),
    "l01.family.unsupported": (
        "this outcome type / family combination is not offered for structured mixed models",
        _SUPPORTED),
    "l01.transform.domain": (
        "the transform is not defined for this variable (log needs positive numeric values; squares need a numeric "
        "variable)",
        "use a derived variable (D01) with an explicit rule, or the untransformed variable"),
    "l01.terms.hierarchy": (
        "an interaction (or squared term) lacks one of its lower-order terms; a non-hierarchical model is never fitted "
        "silently",
        "add the missing lower-order terms (the guided builder adds them when you choose an interaction)"),
    "l01.design.rank_deficient": (
        "the fixed-effect design is rank deficient (aliased columns) and the integrated-likelihood engine "
        "(GLMMadaptive) cannot report the aliased coefficients as not estimable",
        "remove the aliased terms listed, or use the Laplace route, which keeps them as not estimable"),
    # ---- L02 / L03 ----
    "l02.singular": (
        "boundary (singular) fit: a variance is estimated at zero or a random-effect correlation at +/-1; the fitted "
        "model is reported unchanged",
        "inspect the variance components; a simpler random structure may be considered (suggestion only, never "
        "applied automatically)"),
    "l02.grouping.one_level": (
        "a grouping factor has only one level on the analysed rows; no between-group variance can be estimated",
        "remove the block or analyse data with at least two groups"),
    "l02.crossed.disconnected": (
        "the crossed design is disconnected: some groups of one factor never share observations with groups of the "
        "other, so parts of the variance components rest on separate sub-designs",
        "report the components with this caveat, or analyse the connected component(s) separately"),
    "l03.slope.factor_double_bar": (
        "independent random effects (||) with a categorical slope are not a diagonal covariance in lme4 (the "
        "factor's dummy columns stay correlated)",
        "use a correlated block (1 + f | g) or a numeric slope with ||"),
    "l03.slope.non_varying": (
        "a random-slope variable is constant within every level of its grouping factor, so the slope variance is "
        "not identified",
        "remove the random slope (keep the fixed effect) or use a predictor that varies within groups"),
    # ---- L04 count GLMM ----
    "l04.count.noninteger": (
        "a count (or events/trials) model needs non-negative integer counts", "use the Gaussian or Gamma family for "
        "continuous outcomes, or correct the data"),
    "l04.count.negative": ("counts cannot be negative", "correct the data or choose a family for signed outcomes"),
    "l04.exposure.nonpositive": (
        "the exposure must be numeric, finite and > 0 (its log is the offset)",
        "remove or correct the rows with zero / missing exposure explicitly (filter), then refit"),
    "l04.exposure.twice": (
        "the exposure would enter twice (an offset in the formula and a declared exposure, or the exposure also as a "
        "fixed term); it is applied exactly once",
        "declare the exposure once (builder field or offset(log(exposure)))"),
    "l04.family_substitution": (
        "a different family or engine than requested would be used (e.g. Poisson replaced by NB2, or a simplified "
        "optimizer); requested models are never substituted",
        "fit the family you want explicitly; compare families with the comparison tool on the same sample"),
    "l04.link.unsupported": (
        "count models and exposure offsets use the log link only", "use the log link"),
    "l04.aghq.vector_re_glmer": (
        "lme4::glmer offers adaptive quadrature only for one scalar random intercept",
        "use the AGHQ route (GLMMadaptive, chosen automatically) or the Laplace approximation"),
    "l04.aghq.crossed": (
        "adaptive Gauss-Hermite quadrature integrates the random effects of one grouping factor; crossed or nested "
        "grouping factors are not integrated",
        "use the Laplace approximation (labelled) for crossed / nested random effects"),
    "l04.compare.unlike_approximation": (
        "estimates from different likelihood approximations (Laplace, AGHQ, exact) are different estimators and "
        "are never compared or ranked as one",
        "compare models fitted with the same approximation and engine"),
    "l04.nb2.poisson_boundary": (
        "the NB2 dispersion parameter theta is at its boundary (theta -> infinity, the Poisson limit); inference on "
        "the NB2 parameters is withheld and the model is not switched to Poisson",
        "fit the Poisson GLMM explicitly and compare on the same sample"),
    # ---- L05 ----
    "l05.gamma.nonpositive": ("a Gamma model needs strictly positive outcomes",
                              "correct the data, or use a family that allows zeros (e.g. Gaussian on a transformed "
                              "scale)"),
    "l05.gamma.laplace_unverified": (
        "the Laplace Gamma GLMM (lme4::glmer) failed its predeclared verification: its log-likelihood does not equal "
        "the Laplace approximation computed independently (dispersion handling), so its estimates and comparisons "
        "are not offered (OWN-160-09)",
        "use the Gamma GLMM with adaptive Gauss-Hermite quadrature (integrated ML, GLMMadaptive)"),
    "l05.gamma.link": ("the Gamma GLMM is offered with the log link only", "use the log link"),
    "l05.binary.separation": (
        "complete or quasi-complete separation in the fixed part (detectseparation): some coefficients are infinite "
        "and Wald inference is invalid",
        "remove or combine the separating predictor categories explicitly, or report descriptive tables"),
    "l05.clmm.nominal_effects": ("nominal / scale effects in mixed ordinal models are not offered",
                                 "fit the proportional-odds clmm and check proportional odds with the inherited "
                                 "single-level tools"),
    "l05.mblogit.random_slope": ("multinomial mixed models with random slopes are not offered",
                                 "use the inherited random-intercept multinomial model"),
    "l05.covariance.unsupported": ("this random-effect covariance structure is not a verified route for this "
                                   "family / approximation", _SUPPORTED),
    # ---- L09 cross-level interactions / contrasts ----
    "l09.l2_varies_within": (
        "a predictor declared as a level-2 (cluster-level) moderator varies within its clusters",
        "use the cluster mean (D04 between component) as the level-2 moderator, or declare it level-1"),
    "l09.alias": (
        "the contrast uses a column that is not in the model or is aliased (not estimable)",
        "build the contrast from estimable columns of the fitted design (see the design preview)"),
    # ---- L10 ----
    "l10.pred.unsupported_pi": (
        "this interval would be labelled a full prediction interval although it contains only fixed-effect "
        "uncertainty (plug-in)",
        "use the labelled fixed-effect interval, or the parametric bootstrap prediction route"),
    "l10.pred.extrapolation": (
        "the prediction point lies outside the analysed data range or in an empty cell of the categorical "
        "predictors", "predict within the observed range and observed category combinations"),
    "l10.vpc.universal_scalar": (
        "with random slopes the variance partition depends on the predictor value; no single scalar ICC exists",
        "report the VPC at declared predictor values (VPC at x)"),
    "l10.icc.obs_scale_unverified": (
        "an observation-scale VPC for NB2 / Gamma models is not a verified route",
        "report the latent (link) scale variance components, or the Poisson observation-scale approximation where "
        "the model is Poisson"),
    # ---- L11 ----
    "l11.compare.different_sample": (
        "the models were fitted to different rows (or weights / offsets); likelihoods are not comparable",
        "refit both models on the same sample (shared complete cases)"),
    "l11.compare.reml_different_fixed": (
        "REML likelihoods of models with different fixed effects are not comparable",
        "compare ML refits (done automatically for fixed-effect comparisons)"),
    "l11.compare.incompatible_likelihood": (
        "the models have different responses, families, links, engines or likelihood approximations",
        "compare models of the same family, link, engine and approximation"),
    "l11.compare.boundary_naive": (
        "an ordinary chi-square LRT for a variance component on the boundary (sigma^2 = 0) is invalid",
        "use the 50:50 chi-bar-square mixture (one variance component) or the parametric bootstrap LRT"),
    "l11.kr.ml": ("Kenward-Roger df are defined for REML fits", "use REML, or Satterthwaite df with ML"),
    "l11.df.glmm": ("Satterthwaite / Kenward-Roger df are defined for Gaussian LMMs only",
                    "GLMMs report asymptotic Wald z tests and likelihood-ratio comparisons"),
    # ---- L12 ----
    "l12.recommend.auto_refit": (
        "recommendations are suggestions; the fitted model is never refitted or replaced automatically",
        "fit the suggested model yourself; both fits are kept and can be compared"),
    "l12.zero_inflation_claim": (
        "the zero-count diagnostic compares observed and expected zeros only; it does not establish zero inflation "
        "and no zero-inflated model was fitted",
        "report the descriptive comparison; a zero-inflated model is not offered in this release"),
}

NEW_KEYS = {"mixed_structured"}


def ANALYSIS_SPECS():
    from statexplore.analysis.mixed_struct import specs

    return specs()


def CAPABILITIES():
    from statexplore.analysis.mixed_struct import capabilities

    return capabilities()


def TYPED_KINDS():
    from statexplore.analysis.mixed_struct import typed_kinds

    return typed_kinds()


# ---- teaching (T01-T04, workstream E): SIM14, lesson routes of the structured workspace, 'Your analysis in R' ----
SIM_IDS = ("SIM14",)      # teaching simulation (teaching_library/sim_mixed.py)


def TEACHING_ROUTES():
    """Route ids of the Structured Mixed Models workspace (derived from model_builder's declared choices); the Analysis
    Builder spec adds its own registry:mixed_structured?... routes. Lessons method.L02 / method.L04 map them."""
    from statexplore.analysis import model_builder as MB

    out = ["mixedstruct:builder", "mixedstruct:editor", "mixedstruct:offset", "mixedstruct:predict",
           "mixedstruct:vpc", "mixedstruct:contrast", "mixedstruct:diagnostics", "mixedstruct:influence"]
    out += [f"mixedstruct:family={k}" for k in MB.FAMILY_LINKS]
    out += [f"mixedstruct:engine={k}" for k in MB.ENGINES]
    out += [f"mixedstruct:approximation={k}" for k in MB.APPROXIMATIONS]
    out += [f"mixedstruct:method={k}" for k in MB.METHODS]
    out += [f"mixedstruct:inference={k}" for k in MB.INFERENCE]
    out += [f"mixedstruct:structure={k}" for k in ("nested", "crossed", "random_slope", "independent_slopes")]
    out += [f"mixedstruct:compare={k}" for k in ("lrt", "chibar", "pboot", "ic")]
    return out


def EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.mixed_struct import routes

    return routes(Route)
