"""Workstream V / J (amd) registrations: structured model discovery over mixed / longitudinal candidates (V01), grouped
and time-aware predictive validation (V02), training-only preprocessing and imputation inside folds (V03) and the
transfer of a selected candidate to the structured builders (V04) - discovery.amd16 / amd16_cv - with their refusal
ids (ROUTE_ROSTER.csv workstream V rows; extra ids are listed in docs/v1.6.0/WS_AMD_NOTES.md). Plain data at top
level; application modules are imported inside the callables."""
from __future__ import annotations

from statexplore.extensions import PageEntry

GUI_PAGES = [PageEntry("Structured Model Discovery", "statexplore.gui.pages.amd_structured:StructuredDiscoveryPage",
                       after="Automated Model Discovery")]

_SPLIT = ("split the roster into one search per engine and likelihood (random-effect structures in lme4; residual "
          "covariance structures in mmrm; Poisson / NB2 counts together)")

REFUSALS = {
    # ---- V01 search ----
    "v01.amd.incompatible_likelihood": (
        "the candidates cannot be ranked against each other: they differ in engine, likelihood, approximation or "
        "analysed rows, so their information criteria are not comparable",
        _SPLIT + ", on the same rows"),
    "v01.amd.reml_fixed": (
        "REML likelihoods are comparable only between models with an identical fixed part; this roster selects fixed "
        "effects (or is not Gaussian)",
        "use ML for every candidate (the default), or keep the fixed part identical and compare only random / "
        "covariance structures by REML"),
    "v01.amd.auto_alter": (
        "the search never alters a model by itself: no automatic term deletion, hierarchy-violating simplification "
        "or refit of a failing candidate",
        "add the simpler model to the roster explicitly as its own candidate; failed or singular candidates stay "
        "listed with their reasons"),
    # ---- V02 validation ----
    "amd.validation.survey": (
        "AMD validation of survey-design-aware models stays deferred (owner scope decision 42A-02): there is no "
        "design-based splitting, weighting or held-out metric",
        "fit the survey model in Survey Analysis; validate an unweighted model only as a labelled sensitivity "
        "analysis"),
    "v02.cv.leakage": (
        "the split would put rows of the same subject / cluster (or a later time) in the training part of its own "
        "test rows; prediction for new clusters would be overstated",
        "use the new-cluster target (all rows of a unit held out together) or the forward-chaining forecast target"),
    "v02.cv.singleton_folds": (
        "a part has fewer than 2 test or 2 training units: held-out metrics of single units are not reported as "
        "cross-validation",
        "use fewer folds (K at most half the number of units) or more units"),
    "v02.forecast.unsupported_engine": (
        "conditional forecasts need the random-effect modes of an lme4 / clmm fit; residual-covariance (mmrm / nlme) "
        "models cannot forecast occasions that were not observed in the training part",
        "validate new subjects (target: new clusters / subjects), or use a random-effects growth model for forecasts"),
    "v02.validation.glmm.uncalibrated": (
        "AMD validation of GLMM candidates did not pass its predeclared calibration (OWN-160-09); the failed evidence "
        "is listed in the release record",
        "validate the Gaussian (LMM) version of the model, or assess the GLMM on independent data"),
    "v02.validation.clmm.uncalibrated": (
        "AMD validation of cumulative-link mixed models did not pass its predeclared calibration (OWN-160-09)",
        "assess the ordinal mixed model on independent data, or validate a single-level ordinal model"),
    "v02.validation.mmrm.uncalibrated": (
        "AMD validation of mmrm candidates did not pass its predeclared calibration (OWN-160-09)",
        "validate a random-effects growth model (lme4)"),
    # ---- V03 training-only preprocessing / MI ----
    "v03.mi.ignore_categorical_leak": (
        "training-only imputation of categorical variables is not offered: mice's polr / polyreg methods fit on the "
        "rows marked ignore, so held-out values leak into the training imputations (evidence V15-PF12, PF126)",
        "impute continuous variables (pmm / norm), use complete cases for the categorical variable, or impute the "
        "whole data set once outside the validation (labelled as not leakage-free)"),
    "mi.route.r18.refused": (
        "automated model selection on multiply imputed data is not available: no verified pooled selection "
        "methodology exists; per-imputation winners or averaged AIC / p values are invalid",
        "validate a fixed candidate with training-only imputation, or run the selection pipeline on complete cases"),
    "v03.preprocess.full_data_learned": (
        "a model variable was standardized / centred / factor-scored with parameters learned on ALL rows; its held-out "
        "values would leak into the training part",
        "declare the variable for training-only re-derivation (scaling or factor scoring inside each part), or use "
        "its source variable"),
    # ---- V04 transfer ----
    "v04.stale_fit": (
        "the search result is stale: the data view changed after the search, or the stored candidate does not match "
        "its recorded identity",
        "run the search again on the current data before transferring a candidate"),
    "v04.causal_claim": (
        "a model selected from the data cannot support causal or confirmatory claims",
        "report the selected model as exploratory, and test it on independent data with a prespecified analysis"),
    "v04.hidden_fallback": (
        "the transfer would not reproduce exactly the selected candidate (a different, failed or unfitted model would "
        "be used in its place)",
        "transfer a fitted candidate whose structure the target builder offers, or fit it in Structured Model "
        "Discovery"),
}


def TEACHING_ROUTES():
    return ["amd:structured_search", "amd:structured_search.growth", "amd:structured_search.guided",
            "amd:validation.cluster", "amd:validation.forecast", "amd:validation.crossed",
            "amd:validation.pipeline", "amd:validation.train_only", "amd:transfer"]



def TYPED_KINDS():
    """Typed records (schema 0.12) of the two workspace kinds (integration round 3; discovery.amd16_typed)."""
    from statexplore.discovery.amd16_typed import typed_kinds

    return typed_kinds()
