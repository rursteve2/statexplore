"""Workstream I (mi) registrations: multiple-imputation expansion I01-I08 (statexplore.mi.contrasts, mi.plan PMM
guidance, mi.multilevel, mi.pooled_mixed, mi.transformed, mi.factor_mi, mi.survey_mi) and their refusal / flag ids
(ROUTE_ROSTER.csv, workstream I). Plan flags of the inherited MI service (mi.plan.pmm_tail_risk,
mi.plan.pmm_interaction_risk) live in statexplore.mi.capabilities with the other mi.plan ids. Plain data only."""
from __future__ import annotations

# id -> (reason, supported alternative)
REFUSALS = {
    # ---- I07 custom pooled contrasts, joint tests and margin decisions ----
    "i07.contrast.invalid_adjustment": (
        "the multiplicity adjustment is not one of Holm, Bonferroni or none, or a contrast asks for a confidence level "
        "different from the analysis' level (pooled intervals are reported at one stated level)",
        "choose Holm, Bonferroni or none; change the confidence level of the analysis itself and rerun"),
    "i07.contrast.invalid_spec": (
        "the custom contrast is not a valid linear combination (no non-zero finite weight, duplicate id, unknown "
        "alternative, non-finite null value or invalid margin)",
        "give at least one finite non-zero weight on a pooled coefficient, a finite null value and two.sided / greater "
        "/ less"),
    "i07.contrast.unknown_term": (
        "a weight refers to a coefficient that the pooled route does not estimate (absent, aliased or excluded such "
        "as the ANCOVA intercept)",
        "use the coefficient ids listed in the term table of the pooled result"),
    "i07.contrast.basis": (
        "the coefficient basis of this run differs from the basis the contrast was written for (different terms, "
        "coding or reference level), so the weights would mean a different estimand",
        "rewrite the contrast on the coefficients of the current pooled result"),
    "i07.contrast.route": (
        "custom contrasts need a pooled coefficient vector; this route pools a single summary (or a chi-square "
        "statistic) whose contrast is not defined",
        "use a regression route (lm, ANCOVA, logistic, Poisson, ...) or the route's own pooled estimate"),
    "i07.joint.invalid": (
        "the joint test is not defined: no rows, a duplicated or unknown row, a null vector of the wrong length, a "
        "one-sided request (joint tests are two-sided F tests) or an unknown method",
        "select at least one coefficient or defined contrast and method D1 or D2"),
    "i07.joint.rank_deficient": (
        "the rows of the joint hypothesis are linearly dependent (a row is a combination of the others), so the Wald "
        "statistic is not defined",
        "remove the redundant row(s)"),
    "i07.joint.d2_quasi": (
        "D2 combines per-imputation chi-square statistics; with a Pearson-scaled (quasi-likelihood / Gamma) covariance "
        "the Wald statistic is not chi-square under the null",
        "use D1 (pooled Wald test with the same covariances)"),
    # ---- I02 questionnaire items ----
    "i02.score_items_inconsistent": (
        "a scale score and its own items would be imputed separately (both as targets or the score as a predictor of "
        "its items), so the completed score need not equal the score of the completed items",
        "impute the items only and compute the score in every completed dataset (post-imputation scoring), or make the "
        "score passive (recomputed from the imputed items)"),
    "i02.score.definition": (
        "the scale definition cannot be scored after imputation: an item of the definition is not in the imputation "
        "set, or the definition is not a confirmed scale version",
        "confirm the scale version (Scale Development) and include every item of it in the imputation plan"),
    # ---- I03 design-aware multilevel / longitudinal imputation ----
    "i03.crossed": (
        "crossed classifications (units belonging to two non-nested grouping factors) are not represented by the "
        "two-level imputation methods available here (mice 2l.* handle one cluster variable)",
        "impute with the primary cluster as the level-2 unit and add the other factor's cluster means as auxiliaries "
        "only after explicit justification, or analyse the complete cases with a crossed mixed model"),
    "i03.multilevel_categorical": (
        "two-level imputation of an ordinal or nominal variable with more than 2 categories is not available "
        "(owner decision OWN-160-11: jomo is not added; mice's built-in 2l methods cover continuous and binary targets)",
        "single-level imputation with the cluster as a fixed-effect indicator where clusters are few and large, or a "
        "binary recoding chosen by you (never automatic)"),
    "i03.irregular_time_wide": (
        "wide-format imputation needs one common visit schedule; with irregular or person-specific times the wide "
        "columns would mix different occasions",
        "impute in long format with a two-level method (time as a level-1 predictor), or define common visit windows "
        "explicitly (D03 reshape with a declared mapping)"),
    "i03.three_level": (
        "three-level (or deeper) imputation is not available with the bundled mice methods",
        "impute at two levels with the lowest grouping as the cluster and the higher-level means as level-2 "
        "auxiliaries (explicit choice), or analyse the complete cases"),
    "i03.flatten_grouped": (
        "the data are clustered / repeated and the analysis is design-aware, but the plan imputes every target with "
        "single-level chained equations, which ignores the clustering (between-cluster variance is attenuated)",
        "choose a two-level method (2l.norm / 2l.lmer / 2l.bin, 2lonly.* for level-2 variables) with the cluster "
        "variable declared, or a wide-format plan for a fixed visit schedule"),
    "i03.level2_inconsistent": (
        "a variable declared as level-2 (constant within cluster) has different observed values within a cluster, so "
        "imputing it once per cluster and broadcasting would change observed values",
        "declare it level-1 (time-varying) or correct the data; level-2 values are never overwritten"),
    "i03.cluster_invalid": (
        "the cluster variable must be observed in every row (never imputed), and two-level imputation needs at least 2 "
        "clusters with observed values of the target",
        "complete the cluster identifiers or exclude the rows explicitly (filter), then freeze the view again"),
    "i03.method_level": (
        "the two-level method does not match the variable's level or type (2l.norm / 2l.lmer: continuous level-1; "
        "2l.bin: binary level-1; 2lonly.norm / 2lonly.pmm: level-2 continuous)",
        "choose the method listed for the variable's level and type"),
    # ---- I04 pooled mixed-model fixed effects ----
    "i04.pool.failed_fit": (
        "the mixed model failed, did not converge or was singular in at least one completed dataset; a pooled result "
        "over the remaining imputations would be selective",
        "inspect the per-imputation status table; simplify the random-effect structure explicitly for every "
        "imputation, or report the complete-case mixed model"),
    "i04.pool.estimand_mismatch": (
        "the completed-data fits do not estimate the same fixed-effect vector (different coefficient names, levels, "
        "coding, link, sample, formula or fit method across imputations)",
        "check that the categorical variables keep every level in every completed dataset and that the same model is "
        "fitted; rerun with the fixed specification"),
    "i04.pool.unsupported_model": (
        "pooling is verified for lme4 LMM (REML or ML) and binomial / Poisson GLMM (Laplace) fixed effects only; MMRM, "
        "GEE, CLMM and AGHQ engines have no verified MI pooling contract in this release",
        "use the LMM / GLMM route with a two-level imputation, or the complete-case analysis in the mixed-model "
        "workspace"),
    "i04.pool.imputation_design": (
        "the imputation set was made with single-level chained equations although the analysis is a mixed model with "
        "the plan's cluster variable; pooling would rest on an imputation model without the clustering",
        "make a two-level imputation set (I03) with the same cluster variable and pool that set"),
    # ---- I05 pooled reliability / ICC / variance components ----
    "i05.pool.bounded_naive": (
        "Rubin's rules on a bounded coefficient (alpha, ICC, a variance) on its raw scale give intervals that can leave "
        "the parameter space and have no verified coverage",
        "use the transformed-scale pooling routes (ln(1 - alpha), ICC z-transform, log variance)"),
    "i05.pool.singular": (
        "a variance component is at the boundary (0) or the coefficient is outside its transform's domain (alpha >= 1, "
        "ICC <= -1/(k-1) or >= 1) in at least one completed dataset",
        "report the per-imputation values descriptively; the transformed-scale pooled interval is not defined"),
    "i05.pool.missing_within_var": (
        "no valid within-imputation variance is available for the coefficient in at least one completed dataset",
        "report the per-imputation values descriptively"),
    "i05.pool.calibration_failed": (
        "the predeclared calibration of this pooled coefficient route did not pass (OWN-160-09): bias or coverage "
        "outside the band; the route is withheld with the failed evidence",
        "report the per-imputation coefficients descriptively, or the complete-case coefficient"),
    # ---- I06 factor analysis after MI ----
    "i06.efa.pooled_inference": (
        "pooled factor-loading inference after MI (Rubin's rules on aligned loadings) is released only when its "
        "predeclared calibration passes (OWN-160-09); it did not pass, so standard errors and intervals are withheld",
        "use the aligned descriptive summary (labelled exploratory) or the EFA of one completed dataset per imputation"),
    "i06.efa.unaligned_average": (
        "averaging loadings across imputations without aligning factor order and sign averages different factors",
        "use the aligned summary (Procrustes alignment to the reference solution with sign / permutation recorded)"),
    "i06.efa.structure_mismatch": (
        "the factor solutions differ in structure across imputations (number of factors, rotation, extraction, an "
        "alignment congruence below 0.90 or a Heywood case), so no common factor solution exists to summarise",
        "fix the number of factors / rotation in the specification, or report the solutions per imputation"),
    # ---- I08 survey-design MI feasibility ----
    "i08.survey.feasibility": (
        "feasibility route (labelled): survey-weighted regression on completed datasets whose imputation model "
        "includes the strata, PSU and weights as predictors; design-based within-imputation variances; not a claim of "
        "full design-consistent survey imputation",
        "inspect the design-based complete-case analysis alongside"),
    "i08.survey.unsupported_design": (
        "this survey design is outside the feasibility route (replicate weights, finite-population corrections, "
        "domain estimation, calibration / raking, more than one stage, or the design variables are missing)",
        "the design-based complete-case analysis (Survey workspace), or the unweighted MI routes labelled as such"),
}

# kinds of the I07 refusal ids as they appear in pooled records (documentation; never used to decide)
mi_flags = ("i08.survey.feasibility",)

UI_REFUSALS = {
    "UI-MI-CON-NO-BASE": "missing data workspace: custom contrasts need a pooled coefficient result shown (run the "
                         "pooled analysis first, then define contrasts on its coefficients)",
    "UI-MI-CON-EMPTY": "missing data workspace: no custom contrast or joint test is defined yet",
    "UI-MI-PMM-NO-PLAN": "missing data workspace: the norm comparison needs a confirmed plan with a PMM target",
}

# teaching routes of workstream I (lessons mi.MI16 - mi.MI18 map them)
mi_teaching_routes = ("mi:I01.pmm_guidance", "mi:I01.norm_alternative", "mi:I02.items_scoring", "mi:I03.two_level",
                      "mi:I04.pooled_mixed", "mi:I05.bounded", "mi:I06.efa", "mi:I07.custom_contrast",
                      "mi:I07.joint_test", "mi:I07.margin_decision", "mi:I07.sensitivity",
                      "mi:I08.survey_feasibility")


def TEACHING_ROUTES():
    return list(mi_teaching_routes)
