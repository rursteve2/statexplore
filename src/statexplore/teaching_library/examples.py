"""Worked examples (T06): one or more per method, each bound to a synthetic dataset (teaching_library.datasets), an
actual production route with explicit variables and options, the steps, the expected results under the pinned engine
and a narrative.

Expected values come from an INDEPENDENT native-R reference script (tests/fixtures/v150/V15-PF14/examples_reference.R,
run with the pinned package library) and are pinned in ``data/examples_expected.json``; tests run every example through
the production route (analysis.framework.run_analysis) and compare each checked cell with the pinned value
(tests/test_v150_teach_examples.py). The Teaching Studio shows the pinned values (formatted through core.numfmt) and
can open the dataset as a separate synthetic sandbox project to rerun the example; it never touches the user's
project.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from typing import Any


@dataclass(frozen=True)
class Check:
    """One result cell: table (name prefix), row (index or (column, value)), column -> expected value name."""
    table: str
    row: Any
    column: str
    name: str
    kind: str = "estimate"        # numfmt kind
    label: str = ""               # shown next to the value


@dataclass(frozen=True)
class WorkedExample:
    id: str
    lesson: str
    title: str
    dataset: str
    surface: str                  # "registry" (analysis.builders key) | "power" | "mixed" | "survey" | "eda"
    # (for mixed / survey / eda examples ``options`` holds the workspace specification: MixedSpec fields, the survey
    # design + variables, or the EDA variables)
    key: str
    variables: dict[str, list[str]]
    options: dict[str, Any]
    steps: tuple[str, ...]
    narrative: str
    checks: tuple[Check, ...] = ()
    notes: tuple[str, ...] = field(default_factory=tuple)


def _v(**kw) -> dict[str, list[str]]:
    return {k: (v if isinstance(v, list) else [v]) for k, v in kw.items()}


def _steps(*s: str) -> tuple[str, ...]:
    return tuple(s)


C = Check
_E: list[WorkedExample] = []


def _add(*a, **k) -> None:
    _E.append(WorkedExample(*a, **k))


_add("ex.C01", "method.C01", "Is post-operative pain different from 5 points?", "ds.pain_prepost", "registry",
     "t_one_sample", _v(dependent="pain_post"), {"mu": 5.0},
     _steps("Open the dataset as a sandbox project.", "Analysis Builder > t-tests > One-sample t-test.",
            "Dependent: pain_post; test value 5; two-sided; 95% CI.", "Run and read the t-test table."),
     "The mean pain after the intervention is compared with the fixed reference value 5 on the 0-10 scale.")
_add("ex.C02", "method.C02", "Mobility by programme (Student t)", "ds.wards", "registry", "t_independent",
     _v(dependent="mobility", group="program"), {},
     _steps("Analysis Builder > t-tests > Independent-samples t-test (Student).",
            "Dependent: mobility; group: program (two levels; the difference is first level minus second).", "Run."),
     "Difference in mean discharge mobility between the two programme groups assuming equal variances.")
_add("ex.C03", "method.C03", "Mobility by programme (Welch t)", "ds.wards", "registry", "t_welch",
     _v(dependent="mobility", group="program"), {},
     _steps("Analysis Builder > t-tests > Welch t-test.", "Dependent: mobility; group: program.", "Run."),
     "The same mean difference without assuming equal variances (Welch-Satterthwaite df).")
_add("ex.C04", "method.C04", "Pain after vs before (paired t)", "ds.pain_prepost", "registry", "t_paired",
     _v(first="pain_post", second="pain_pre"), {},
     _steps("Analysis Builder > t-tests > Paired-samples t-test.", "First: pain_post; second: pain_pre "
            "(difference = post minus pre).", "Run."),
     "Mean within-patient change in pain (post minus pre) over complete pairs.")
_add("ex.C05", "method.C05", "Exam score by teaching method (one-way ANOVA)", "ds.education", "registry",
     "anova_oneway", _v(dependent="exam_score", factors="method"), {},
     _steps("Analysis Builder > ANOVA > One-way ANOVA.", "Dependent: exam_score; factor: method.", "Run."),
     "Omnibus F test of equal mean exam scores across three teaching methods.")
_add("ex.C06", "method.C06", "Exam score by teaching method (Welch ANOVA)", "ds.education", "registry",
     "anova_welch", _v(dependent="exam_score", factor="method"), {},
     _steps("Analysis Builder > ANOVA > Welch one-way ANOVA.", "Dependent: exam_score; factor: method.", "Run."),
     "Equality of means allowing unequal group variances (Welch F with approximate denominator df).")
_add("ex.C07", "method.C07", "Method x class size (factorial ANOVA, Type III)", "ds.education", "registry",
     "anova_factorial", _v(dependent="exam_score", factors=["method", "class_size"]), {"ss_type": "3"},
     _steps("Analysis Builder > ANOVA > Factorial ANOVA.", "Dependent: exam_score; factors: method, class_size; "
            "Type III sums of squares.", "Run and read the interaction row first."),
     "Main effects and interaction of teaching method and class size on exam score.")
_add("ex.C08", "method.C08", "Teaching method adjusted for prior score (ANCOVA)", "ds.education", "registry",
     "ancova", _v(dependent="exam_score", factors="method", covariates="prior_score"), {},
     _steps("Analysis Builder > ANOVA > ANCOVA.", "Dependent: exam_score; factor: method; covariate: prior_score.",
            "Run."),
     "Method differences in exam score holding prior score constant (adjusted means at the covariate mean).")
_add("ex.C09", "method.C09", "Mobility over four weeks (repeated-measures ANOVA)", "ds.mobility_long", "registry",
     "anova_rm", _v(dependent="mobility", id="patient", within="occasion"), {},
     _steps("Analysis Builder > ANOVA > Repeated-measures ANOVA.", "Dependent: mobility; id: patient; within: "
            "occasion.", "Run; read sphericity and the corrected tests."),
     "Change in mean mobility across four occasions within the same patients.")
_add("ex.C10", "method.C10", "Pairwise method comparisons with Tukey adjustment", "ds.education", "registry",
     "anova_oneway", _v(dependent="exam_score", factors="method"), {"adjust": "tukey"},
     _steps("One-way ANOVA as in ex.C05 with post-hoc adjustment Tukey.", "Read the pairwise contrasts table."),
     "All three pairwise differences of method means with familywise (Tukey) adjustment.")
_add("ex.C11", "method.C11", "Mobility explained by programme, frailty and shift", "ds.wards", "registry", "lm",
     _v(dependent="mobility", predictors=["program", "frailty", "shift"]), {},
     _steps("Analysis Builder > Regression > Linear regression.", "Dependent: mobility; predictors: program, frailty, "
            "shift; no interactions.", "Run; coefficients are differences in mean mobility holding the others fixed."),
     "Conditional associations of programme, frailty and shift with mobility.")
_add("ex.C12", "method.C12", "Blockwise regression of mobility", "ds.wards", "registry", "lm_hierarchical",
     _v(dependent="mobility", block1=["age", "sex"], block2="frailty", block3="program"), {},
     _steps("Analysis Builder > Regression > Hierarchical regression.", "Block 1: age, sex; block 2: frailty; block 3: "
            "program.", "Run; read the R^2 change and F-change per step."),
     "How much variance in mobility each block adds over the previous blocks.")
_add("ex.C13", "method.C13", "Mobility regression with HC3 robust standard errors", "ds.wards", "registry",
     "lm_robust", _v(dependent="mobility", predictors=["program", "frailty", "shift"]), {"hc_type": "HC3"},
     _steps("Analysis Builder > Regression > Linear regression with robust (HC) SE.", "Same model as ex.C11; HC3.",
            "Run; compare the SEs with ex.C11 (same coefficients)."),
     "OLS coefficients with heteroskedasticity-consistent (HC3) standard errors.")
_add("ex.C14", "method.C14", "Bootstrap CI of the paired pain change", "ds.pain_prepost", "registry",
     "boot_paired", _v(first="pain_post", second="pain_pre"), {"boot_draws": 2000, "seed": 2026},
     _steps("Analysis Builder > Bootstrap > Paired mean difference.", "First: pain_post; second: pain_pre; 2000 "
            "draws; seed 2026.", "Run; the interval replays exactly with the same seed."),
     "Percentile-type bootstrap interval for the mean of the paired differences.")
_add("ex.C14m", "method.C14", "Bootstrap CI of mean post-operative pain", "ds.pain_prepost", "registry",
     "boot_mean", _v(dependent="pain_post"), {"boot_draws": 2000, "seed": 2026},
     _steps("Analysis Builder > Bootstrap > One-sample mean.", "Dependent: pain_post; 2000 draws; seed 2026.", "Run."),
     "Bootstrap percentile, basic and BCa intervals for the mean pain score.")
_add("ex.C14t", "method.C14", "Bootstrap CI of the programme difference in mobility", "ds.wards", "registry",
     "boot_two_group", _v(dependent="mobility", group="program"), {"boot_draws": 2000, "seed": 2026},
     _steps("Analysis Builder > Bootstrap > Difference of two independent means.", "Dependent: mobility; group: program "
            "(first level minus second); 2000 draws; seed 2026.", "Run; groups are resampled separately."),
     "Bootstrap interval for the difference in mean mobility, resampling within each group.")
_add("ex.C09m", "method.C09", "Mobility over four weeks by group (mixed-design ANOVA)", "ds.mobility_long",
     "registry", "anova_mixed", _v(dependent="mobility", id="patient", within="occasion", between="group"), {},
     _steps("Analysis Builder > ANOVA > Mixed-design ANOVA.", "Dependent: mobility; id: patient; within: occasion; "
            "between: group.", "Run; the occasion x group interaction asks whether change differs by group."),
     "Whether the change in mobility over time differs between the exercise and control groups.")
_add("ex.C15m", "method.C15", "Correlation matrix with Holm-adjusted p-values", "ds.wards", "registry", "cor_matrix",
     _v(variables=["mobility", "confidence", "frailty", "age"]), {"method": "pearson", "adjust": "holm"},
     _steps("Analysis Builder > Correlation > Correlation matrix.", "Variables: mobility, confidence, frailty, age; "
            "Pearson; Holm adjustment over the 6 pairs.", "Run."),
     "All pairwise Pearson correlations with a familywise (Holm) adjustment of their p-values.")
_add("ex.C15", "method.C15", "Pearson correlation of mobility and walking confidence", "ds.wards", "registry",
     "cor_pair", _v(x="mobility", y="confidence"), {"method": "pearson"},
     _steps("Analysis Builder > Correlation > Correlation (two variables).", "x: mobility; y: confidence; Pearson.",
            "Run."), "Linear association between discharge mobility and walking confidence.")
_add("ex.C16", "method.C16", "Spearman correlation of mobility and walking confidence", "ds.wards", "registry",
     "cor_pair", _v(x="mobility", y="confidence"), {"method": "spearman"},
     _steps("As ex.C15 with method Spearman."), "Monotone (rank) association of the same two variables.")
_add("ex.C17", "method.C17", "Partial correlation controlling for frailty", "ds.wards", "registry", "cor_partial",
     _v(x="mobility", y="confidence", controls="frailty"), {"method": "pearson"},
     _steps("Analysis Builder > Correlation > Partial correlation.", "x: mobility; y: confidence; control: frailty.",
            "Run."), "Association of mobility and confidence after removing the linear effect of frailty from both.")
_add("ex.C18", "method.C18", "Kendall tau-b of mobility and walking confidence", "ds.wards", "registry", "cor_pair",
     _v(x="mobility", y="confidence"), {"method": "kendall"},
     _steps("As ex.C15 with method Kendall."), "Concordance-based rank association (tau-b, tie-corrected).")
_add("ex.C19", "method.C19", "Readmission proportion against 30%", "ds.wards", "registry", "prop_one",
     _v(outcome="readmitted"), {"event": "Yes", "p0": 0.3},
     _steps("Analysis Builder > Categorical > One-proportion test.", "Outcome: readmitted; event Yes; p0 = 0.3.",
            "Run."), "Score test of the readmission proportion against 0.30 with its interval.")
_add("ex.C20", "method.C20", "Readmission by programme (two proportions)", "ds.wards", "registry", "prop_two",
     _v(outcome="readmitted", group="program"), {"event": "Yes"},
     _steps("Analysis Builder > Categorical > Two independent proportions.", "Outcome: readmitted (event Yes); "
            "group: program.", "Run."), "Difference in readmission proportions between programmes.")
_add("ex.C21", "method.C21", "Fatigue in week 3 against 50% (exact binomial)", "ds.mobility_wide", "registry",
     "binom_exact", _v(outcome="fatigue_t3"), {"event": "Yes", "p0": 0.5},
     _steps("Analysis Builder > Categorical > Exact binomial test.", "Outcome: fatigue_t3; event Yes; p0 0.5.", "Run."),
     "Exact test and Clopper-Pearson interval for the proportion fatigued in week 3.")
_add("ex.C22", "method.C22", "Discharge destinations against planned shares", "ds.wards", "registry", "gof_chisq",
     _v(variable="destination"), {"probs": "0.1, 0.7, 0.2"},
     _steps("Analysis Builder > Categorical > Chi-square goodness of fit.", "Variable: destination; expected "
            "proportions in the category order (Care home, Home, Rehabilitation): 0.1, 0.7, 0.2.", "Run."),
     "Whether observed destination shares fit a planned 70% home / 20% rehabilitation / 10% care home split.")
_add("ex.C23", "method.C23", "Destination by programme (chi-square)", "ds.wards", "registry", "assoc_table",
     _v(row="destination", col="program"), {"test": "chisq"},
     _steps("Analysis Builder > Categorical Association > Chi-square / Fisher.", "Row: destination; column: program; "
            "Pearson chi-square.", "Run."), "Association between discharge destination and programme.")
_add("ex.C24", "method.C24", "Fatigue in week 3 by group (Fisher exact)", "ds.mobility_wide", "registry",
     "assoc_table", _v(row="group", col="fatigue_t3"), {"test": "fisher"},
     _steps("As ex.C23 with Fisher's exact test.", "Row: group; column: fatigue_t3."),
     "Exact conditional test of association in a 2 x 2 table.")
_add("ex.C25", "method.C25", "Fatigue week 1 vs week 3 (McNemar)", "ds.mobility_wide", "registry", "mcnemar",
     _v(first="fatigue_t1", second="fatigue_t3"), {"event": "Yes", "method": "exact"},
     _steps("Analysis Builder > Categorical > McNemar test.", "First: fatigue_t1; second: fatigue_t3; event Yes; "
            "exact.", "Run."), "Change in the paired proportion fatigued, using only the discordant pairs.")
_add("ex.C26", "method.C26", "Fatigue across three weeks (Cochran's Q)", "ds.mobility_wide", "registry",
     "cochran_q", _v(conditions=["fatigue_t1", "fatigue_t2", "fatigue_t3"]), {"event": "Yes"},
     _steps("Analysis Builder > Categorical > Cochran's Q.", "Conditions: fatigue_t1..t3; event Yes.", "Run."),
     "Equality of the proportion fatigued across three matched occasions.")
_add("ex.C27", "method.C27", "Readmission risk by programme (2 x 2 measures)", "ds.wards", "registry", "assoc_2x2",
     _v(outcome="readmitted", group="program"), {"event": "Yes", "outcome_ref": "No", "exposed": "Mobility programme", "comparison": "Usual care"},
     _steps("Analysis Builder > Categorical Association > 2 x 2 table.", "Outcome: readmitted (event Yes); group: "
            "program (exposed = Mobility programme).", "Run."),
     "Odds ratio, risk ratio and risk difference of readmission for the programme vs usual care.")
_add("ex.C28", "method.C28", "Sign test of post-operative pain against 5", "ds.pain_prepost", "registry",
     "sign_one_sample", _v(dependent="pain_post"), {"mu": 5.0},
     _steps("Analysis Builder > Nonparametric > Sign test (one sample).", "Dependent: pain_post; median 5.", "Run."),
     "Whether more than half of the pain scores lie on one side of 5.")
_add("ex.C29", "method.C29", "Paired sign test of pain change", "ds.pain_prepost", "registry", "sign_paired",
     _v(first="pain_post", second="pain_pre"), {},
     _steps("Analysis Builder > Nonparametric > Sign test (paired).", "First: pain_post; second: pain_pre.", "Run."),
     "Whether decreases outnumber increases.")
_add("ex.C30", "method.C30", "Wilcoxon signed-rank of pain against 5", "ds.pain_prepost", "registry",
     "wilcoxon_one_sample", _v(dependent="pain_post"), {"mu": 5.0},
     _steps("Analysis Builder > Nonparametric > Wilcoxon signed-rank (one sample).", "Dependent: pain_post; mu 5.",
            "Run."), "Symmetric location shift of pain relative to 5 (pseudo-median).")
_add("ex.C31", "method.C31", "Wilcoxon signed-rank of the pain change", "ds.pain_prepost", "registry",
     "wilcoxon_paired", _v(first="pain_post", second="pain_pre"), {},
     _steps("Analysis Builder > Nonparametric > Wilcoxon signed-rank (paired).", "First: pain_post; second: pain_pre.",
            "Run."), "Location shift of the paired differences post minus pre.")
_add("ex.C32", "method.C32", "Satisfaction by programme (Mann-Whitney)", "ds.wards", "registry", "mann_whitney",
     _v(dependent="satisfaction", group="program"), {},
     _steps("Analysis Builder > Nonparametric > Mann-Whitney U.", "Dependent: satisfaction; group: program.", "Run."),
     "Whether satisfaction tends to be higher in one programme (probability of superiority).")
_add("ex.C33", "method.C33", "Exam score by method (Kruskal-Wallis)", "ds.education", "registry", "kruskal_wallis",
     _v(dependent="exam_score", group="method"), {},
     _steps("Analysis Builder > Nonparametric > Kruskal-Wallis.", "Dependent: exam_score; group: method.", "Run."),
     "Rank-based omnibus comparison of three independent groups.")
_add("ex.C34", "method.C34", "Mobility across four weeks (Friedman)", "ds.mobility_wide", "registry", "friedman",
     _v(conditions=["mob_t1", "mob_t2", "mob_t3", "mob_t4"]), {},
     _steps("Analysis Builder > Nonparametric > Friedman.", "Conditions: mob_t1..mob_t4.", "Run."),
     "Within-patient rank comparison of four occasions.")
_add("ex.C35", "method.C35", "Length of stay distributions by programme (KS)", "ds.wards", "registry",
     "ks_two_sample", _v(dependent="stay_days", group="program"), {},
     _steps("Analysis Builder > Nonparametric > Kolmogorov-Smirnov (two samples).", "Dependent: stay_days; group: "
            "program.", "Run."), "Largest vertical distance between the two empirical distribution functions.")
_add("ex.C36", "method.C36", "Dunn post-hoc after Kruskal-Wallis", "ds.education", "registry", "dunn",
     _v(dependent="exam_score", group="method"), {"adjust": "holm"},
     _steps("Analysis Builder > Nonparametric > Dunn post-hoc.", "Dependent: exam_score; group: method; Holm.",
            "Run."), "Pairwise rank comparisons using the pooled ranks of all groups.")
_add("ex.C37", "method.C37", "Pairwise Wilcoxon rank-sum tests", "ds.education", "registry", "pairwise_wilcoxon",
     _v(dependent="exam_score", group="method"), {"design": "independent", "adjust": "holm", "method": "asymptotic"},
     _steps("Analysis Builder > Nonparametric > Pairwise Wilcoxon.", "Dependent: exam_score; group: method; "
            "independent; Holm.", "Run."), "Each pair of methods compared by its own rank-sum test.")
_add("ex.C38", "method.C38", "Equivalence of walking confidence between sexes (TOST)", "ds.wards", "registry",
     "equivalence_tost", _v(dependent="confidence", group="sex"),
     {"design": "welch", "lower": -1.0, "upper": 1.0, "rationale": "Synthetic teaching margin of one point"},
     _steps("Analysis Builder > Equivalence > TOST.", "Design: two groups (Welch); margins -1 and +1 point "
            "(prespecified).", "Run; equivalence requires BOTH one-sided tests to reject."),
     "Whether the mean confidence difference lies within +/- 1 point.")
_add("ex.C39", "method.C39", "Noninferiority of the programme on mobility", "ds.wards", "registry", "noninferiority",
     _v(dependent="mobility", group="program"),
     {"design": "welch", "margin": -3.0, "direction": "higher_better",
      "rationale": "Synthetic teaching margin of three points"},
     _steps("Analysis Builder > Equivalence > Noninferiority.", "Design: Welch; difference = Mobility programme minus Usual care; margin M = -3 points on the "
            "difference scale (H0: d <= -3); higher is better.",
            "Run."), "Whether mobility under the compared group is not worse than the reference by more than 3 points.")
_add("ex.C40", "method.C40", "Readmission by programme and frailty (logistic)", "ds.wards", "registry", "logistic",
     _v(dependent="readmitted", predictors=["program", "frailty"]), {"event": "Yes"},
     _steps("Analysis Builder > Regression > Binary logistic.", "Dependent: readmitted (event Yes); predictors: "
            "program, frailty.", "Run; exp(B) are odds ratios."), "Conditional odds ratios of readmission.")
_add("ex.C41", "method.C41", "Satisfaction by programme and frailty (ordinal logistic)", "ds.wards", "registry",
     "ordinal_reg", _v(dependent="satisfaction", predictors=["program", "frailty"]), {},
     _steps("Analysis Builder > Regression > Ordinal logistic.", "Dependent: satisfaction; predictors: program, "
            "frailty.", "Run."), "Proportional-odds model for the ordered satisfaction categories.")
_add("ex.C41L", "method.C41L", "Satisfaction: Gaussian vs ordinal sensitivity", "ds.wards", "registry",
     "likert_sensitivity", _v(dependent="satisfaction", predictors=["program", "frailty"]), {},
     _steps("Analysis Builder > Regression > Likert sensitivity.", "Same variables as ex.C41.", "Run."),
     "Whether treating the 1-5 scores as numeric changes the conclusions compared with the ordinal model.")
_add("ex.C42", "method.C42", "Discharge destination (multinomial logistic)", "ds.wards", "registry", "multinom_reg",
     _v(dependent="destination", predictors=["frailty", "program"]), {"reference": "Home"},
     _steps("Analysis Builder > Regression > Multinomial logistic.", "Dependent: destination (reference Home); "
            "predictors: frailty, program.", "Run."), "Relative risk ratios of each destination vs home.")
_add("ex.C43", "method.C43", "Falls with exposure time (Poisson)", "ds.wards", "registry", "glm_poisson",
     _v(dependent="falls", predictors=["program", "frailty"], exposure="exposure_days"), {},
     _steps("Analysis Builder > Regression > Poisson regression.", "Dependent: falls; predictors: program, frailty; "
            "exposure: exposure_days (log offset).", "Run; exp(B) are rate ratios."), "Fall rate ratios per day at risk.")
_add("ex.C44", "method.C44", "Falls with exposure time (negative binomial)", "ds.wards", "registry", "glm_nb2",
     _v(dependent="falls", predictors=["program", "frailty"], exposure="exposure_days"), {},
     _steps("As ex.C43 with NB2."), "Rate ratios allowing extra-Poisson variation (theta estimated).")
_add("ex.C45", "method.C45", "Falls with exposure time (quasi-Poisson)", "ds.wards", "registry", "glm_quasipoisson",
     _v(dependent="falls", predictors=["program", "frailty"], exposure="exposure_days"), {},
     _steps("As ex.C43 with quasi-Poisson."), "Same rate ratios as Poisson with dispersion-scaled SEs.")
_add("ex.C46", "method.C46", "Length of stay (Gamma, log link)", "ds.wards", "registry", "glm_gamma",
     _v(dependent="stay_days", predictors=["program", "frailty"]), {},
     _steps("Analysis Builder > Regression > Gamma regression.", "Dependent: stay_days; predictors: program, frailty.",
            "Run; exp(B) are ratios of mean stay."), "Multiplicative effects on mean length of stay.")
_add("ex.C47", "method.C47", "Does mobility mediate frailty and confidence?", "ds.wards", "registry", "mediation",
     _v(x="frailty", mediator="mobility", dependent="confidence"), {"boot": 1000, "seed": 2026},
     _steps("Analysis Builder > Mediation.", "X: frailty; mediator: mobility; outcome: confidence; 1000 bootstrap "
            "draws; seed 2026.", "Run; the indirect effect interval is a bootstrap interval."),
     "Product-of-coefficients indirect effect under strong causal assumptions (observational data).")
_add("ex.C52", "method.C52", "Internal consistency of a five-item scale", "ds.scale_items", "registry", "alpha",
     _v(items=["item1", "item2", "item3", "item4", "item5"]), {},
     _steps("Analysis Builder > Psychometrics > Cronbach's alpha.", "Items: item1..item5.", "Run."),
     "Cronbach's alpha of the five items (a lower bound of reliability only under assumptions).")


# ---- Research Design (power / sample size, design.power): prospective planning examples -------------------------
_PW = _steps("Research Design > choose the design.", "Enter the planning assumptions (never an observed effect).",
             "Calculate: the minimum analysable n, its power, and the preceding n (which must fall below the target).")
for _id, _title, _opts in (
        ("ex.P01", "One-sample t: n to detect d = 0.5", {"design": "one_t", "effect": 0.5}),
        ("ex.P02", "Paired t: pairs to detect d_z = 0.4", {"design": "paired_t", "effect": 0.4}),
        ("ex.P03", "Two-group t: n per group for d = 0.5 (PF007)", {"design": "two_t", "effect": 0.5}),
        ("ex.P04", "One proportion: 0.30 vs p0 = 0.20", {"design": "one_prop", "effect": 0.3, "p0": 0.2}),
        ("ex.P05", "Two proportions: 0.20 vs 0.35", {"design": "two_prop", "effect": 0.35, "p0": 0.2}),
        ("ex.P06", "Correlation r = 0.3", {"design": "correlation", "effect": 0.3}),
        ("ex.P07", "One-way ANOVA, 3 groups, f = 0.25", {"design": "anova", "effect": 0.25, "k": 3}),
        ("ex.P08", "Regression with 4 predictors, f^2 = 0.15", {"design": "regression_overall", "effect": 0.15, "k": 4}),
        ("ex.P09", "R^2 change of 2 of 5 predictors, f^2 = 0.1",
         {"design": "regression_incremental", "effect": 0.1, "k": 5, "u": 2}),
        ("ex.P10", "Chi-square, df 2, w = 0.3", {"design": "chi_square", "effect": 0.3, "u": 2}),
        ("ex.P11", "Two-group t with 15% attrition", {"design": "two_t", "effect": 0.5, "attrition": 0.15}),
        ("ex.P12", "Two-group t, clusters of 10, ICC 0.05",
         {"design": "two_t", "effect": 0.5, "cluster_size": 10, "icc": 0.05})):
    _add(_id, "power." + _id[3:], _title, "", "power", _opts["design"], {}, dict(_opts, alpha=0.05, target=0.8), _PW,
         "Prospective sample size under stated assumptions (alpha 0.05 two-sided, target power 0.80).")

# ---- Mixed & Longitudinal, Survey and EDA workspaces ---------------------------------------------------------------
_add("ex.C48", "method.C48", "Mobility trajectories: linear mixed model", "ds.mobility_long", "mixed", "lme4", {},
     {"outcome": "mobility", "id": "patient", "time": "week", "predictors": ["group"]},
     _steps("Mixed & Longitudinal Models.", "Outcome: mobility; ID: patient; time: week (continuous); predictor: group; "
            "time x predictor interaction; random intercept; REML; Satterthwaite df.", "Fit."),
     "Subject-specific model: average change per week in each group, with patient random intercepts.")
_add("ex.C49", "method.C49", "Fatigue over weeks: logistic mixed model", "ds.mobility_long", "mixed", "glmer", {},
     {"outcome": "fatigue", "id": "patient", "time": "week", "predictors": ["group"], "family": "binomial",
      "interactions": "none"},
     _steps("Mixed & Longitudinal Models.", "Outcome: fatigue (binary, event Yes); ID: patient; time: week; predictor: "
            "group; family binomial; random intercept; Laplace.", "Fit; odds ratios are CONDITIONAL on the patient."),
     "Conditional (subject-specific) odds ratios of fatigue per week and for the exercise group.")
_add("ex.C50", "method.C50", "Mobility trajectories: GEE (population average)", "ds.mobility_long", "mixed", "geepack",
     {}, {"outcome": "mobility", "id": "patient", "time": "week", "predictors": ["group"], "estimator": "gee",
          "random": "none", "gee_corstr": "exchangeable"},
     _steps("Mixed & Longitudinal Models > estimator GEE.", "Same variables as ex.C48; exchangeable working "
            "correlation; robust (sandwich) SE.", "Fit."),
     "Population-average change per week with robust standard errors.")
_SD = {"weight": "weight", "psu": "hospital", "strata": "region"}
_SST = _steps("Survey Analysis.", "Design: weights = weight, PSU = hospital, strata = region (nested PSUs).")
_add("ex.C53", "method.C53", "Weighted mean burnout (design-based SE)", "ds.staff_survey", "survey", "mean", {},
     {"design": _SD, "variables": ["burnout"], "outcome": None}, _SST + ("Analysis: weighted means of burnout.",),
     "Population mean burnout with Taylor-linearised design-based standard error.")
_add("ex.C54", "method.C54", "Survey-weighted regression of burnout", "ds.staff_survey", "survey", "linear", {},
     {"design": _SD, "variables": ["role", "years"], "outcome": "burnout"},
     _SST + ("Analysis: survey-weighted linear regression, outcome burnout, predictors role and years.",),
     "Design-based coefficients with design degrees of freedom.")
_add("ex.C55", "method.C55", "Role and intention to leave (Rao-Scott)", "ds.staff_survey", "survey", "crosstab", {},
     {"design": _SD, "variables": ["role", "intent_leave"], "outcome": None},
     _SST + ("Analysis: survey-adjusted cross-tabulation of role by intent_leave.",),
     "Design-adjusted test of independence (Rao-Scott second-order F).")
_add("ex.C56", "method.C56", "Burnout by role (design-based rank test)", "ds.staff_survey", "survey", "rank", {},
     {"design": _SD, "variables": ["role"], "outcome": "burnout"},
     _SST + ("Analysis: design-based rank test of burnout across role (Wilcoxon scores).",),
     "Difference in mean rank score between roles, with a design-based t test.")
_add("ex.C51", "method.C51", "Describing mobility and length of stay", "ds.wards", "eda", "describe", {},
     {"variables": ["mobility", "stay_days"]},
     _steps("Exploratory Data Analysis > Describe.", "Variables: mobility, stay_days.", "Run."),
     "Centre, spread and shape of two outcomes before any test.")

EXAMPLES: dict[str, WorkedExample] = {e.id: e for e in _E}


def example_ids() -> list[str]:
    return sorted(EXAMPLES)


@lru_cache(maxsize=1)
def expected() -> dict[str, dict[str, float]]:
    """Pinned expected values (native R reference) per example id."""
    p = resources.files(__package__) / "data" / "examples_expected.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


# ---- checked result cells (table name prefix, row, column) -> expected value name, per example -----------------------
T1 = "One-sample t-test"
_CHECKS: dict[str, list[tuple]] = {
    "ex.C01": [(T1, 0, "mean", "mean"), (T1, 0, "t", "t", "stat"), (T1, 0, "df", "df", "df"), (T1, 0, "p", "p", "p"),
               (T1, 0, "ci_low", "ci_low"), (T1, 0, "ci_high", "ci_high")],
    "ex.C02": [("Independent-samples t-test", 0, c, c, k) for c, k in (("difference", "estimate"), ("t", "stat"),
               ("df", "df"), ("p", "p"), ("ci_low", "estimate"), ("ci_high", "estimate"))]
              + [("Effect size", ("measure", "Cohen's d"), "estimate", "d")],
    "ex.C03": [("Welch t-test", 0, c, c, k) for c, k in (("difference", "estimate"), ("t", "stat"), ("df", "df"),
               ("p", "p"), ("ci_low", "estimate"), ("ci_high", "estimate"))],
    "ex.C04": [("Paired-samples t-test", 0, c, c, k) for c, k in (("mean_difference", "estimate"), ("t", "stat"),
               ("df", "df"), ("p", "p"), ("ci_low", "estimate"), ("ci_high", "estimate"))]
              + [("Effect size", ("measure", "Cohen's d_z"), "estimate", "d_z")],
    "ex.C05": [("ANOVA table", 0, "F", "F", "stat"), ("ANOVA table", 0, "df1", "df1", "df"),
               ("ANOVA table", 0, "df2", "df2", "df"), ("ANOVA table", 0, "p", "p", "p"),
               ("ANOVA table", 0, "eta2", "eta2"), ("ANOVA table", 0, "omega2", "omega2")],
    "ex.C06": [("Welch one-way ANOVA", 0, "F", "F", "stat"), ("Welch one-way ANOVA", 0, "df2", "df2", "df"),
               ("Welch one-way ANOVA", 0, "p", "p", "p")],
    "ex.C07": [("ANOVA table", ("effect", "method"), "F", "F_method", "stat"),
               ("ANOVA table", ("effect", "method"), "p", "p_method", "p"),
               ("ANOVA table", ("effect", "method:class_size"), "F", "F_inter", "stat"),
               ("ANOVA table", ("effect", "method:class_size"), "p", "p_inter", "p")],
    "ex.C08": [("ANOVA table", ("effect", "method"), "F", "F_method", "stat"),
               ("ANOVA table", ("effect", "method"), "p", "p_method", "p"),
               ("Estimated marginal means: method", ("method", "Flipped"), "emmean", "adj_flipped"),
               ("Estimated marginal means: method", ("method", "Lecture"), "emmean", "adj_lecture"),
               ("Pairwise comparisons: method", ("contrast", "Flipped - Lecture"), "estimate", "diff_flipped_lecture")],
    "ex.C09": [("Within-subject tests", 0, "F", "F", "stat"), ("Within-subject tests", 0, "GG_epsilon", "gg_epsilon"),
               ("Within-subject tests", 0, "p_GG", "p_gg", "p"),
               ("Estimated marginal means: occasion", ("occasion", "T1"), "emmean", "mean_T1"),
               ("Estimated marginal means: occasion", ("occasion", "T4"), "emmean", "mean_T4")],
    "ex.C10": [("Pairwise comparisons: method", ("contrast", "Flipped - Lecture"), "estimate", "diff_fl"),
               ("Pairwise comparisons: method", ("contrast", "Flipped - Lecture"), "p.value", "p_fl", "p"),
               ("Pairwise comparisons: method", ("contrast", "Flipped - Lecture"), "upper.CL", "upr_fl")],
    "ex.C11": [("Coefficients", ("term", "program=Usual care"), "estimate", "b_program"),
               ("Coefficients", ("term", "program=Usual care"), "se", "se_program", "se"),
               ("Coefficients", ("term", "program=Usual care"), "t", "t_program", "stat"),
               ("Coefficients", ("term", "frailty"), "estimate", "b_frailty"),
               ("Coefficients", ("term", "frailty"), "p", "p_frailty", "p"), ("Model fit", 0, "R2", "r2")],
    "ex.C12": [("Hierarchical steps", 0, "R2", "r2_1"), ("Hierarchical steps", 1, "F_change", "F_change_2", "stat"),
               ("Hierarchical steps", 2, "F_change", "F_change_3", "stat"),
               ("Hierarchical steps", 2, "delta_R2", "delta_r2_3")],
    "ex.C13": [("Coefficients (HC3 robust)", ("term", "program=Usual care"), "robust_se", "robust_se_program", "se"),
               ("Coefficients (HC3 robust)", ("term", "frailty"), "robust_se", "robust_se_frailty", "se"),
               ("Coefficients (HC3 robust)", ("term", "shift=Night"), "p", "p_shift", "p")],
    "ex.C14": [("Bootstrap confidence intervals", ("interval", "percentile"), "estimate", "estimate"),
               ("Bootstrap confidence intervals", ("interval", "percentile"), "ci_low", "perc_low"),
               ("Bootstrap confidence intervals", ("interval", "percentile"), "ci_high", "perc_high"),
               ("Bootstrap confidence intervals", ("interval", "basic"), "ci_low", "basic_low"),
               ("Bootstrap settings", 0, "bootstrap_se", "boot_se", "se")],
    "ex.C14m": [("Bootstrap confidence intervals", ("interval", "percentile"), "estimate", "estimate"),
                ("Bootstrap confidence intervals", ("interval", "percentile"), "ci_low", "perc_low"),
                ("Bootstrap confidence intervals", ("interval", "percentile"), "ci_high", "perc_high"),
                ("Bootstrap settings", 0, "bootstrap_se", "boot_se", "se")],
    "ex.C14t": [("Bootstrap confidence intervals", ("interval", "percentile"), "estimate", "estimate"),
                ("Bootstrap confidence intervals", ("interval", "percentile"), "ci_low", "perc_low"),
                ("Bootstrap confidence intervals", ("interval", "percentile"), "ci_high", "perc_high"),
                ("Bootstrap confidence intervals", ("interval", "basic"), "ci_high", "basic_high")],
    "ex.C09m": [("ANOVA table", ("effect", "group"), "F", "F_group", "stat"),
                ("ANOVA table", ("effect", "group"), "p", "p_group", "p"),
                ("Within-subject tests", ("effect", "group:occasion"), "F", "F_inter", "stat"),
                ("Within-subject tests", ("effect", "group:occasion"), "p_uncorrected", "p_inter_uncorrected", "p")],
    "ex.C15m": [("Correlation matrix (pairs)", 1, "r", "r_mob_frail", "correlation"),
                ("Correlation matrix (pairs)", 1, "p_adjusted", "padj_mob_frail", "p"),
                ("Correlation matrix (pairs)", 2, "p_adjusted", "padj_mob_age", "p"),
                ("Correlation matrix (pairs)", 2, "ci_low", "ci_low_mob_age", "correlation")],
    **{f"ex.P{i:02d}": [("sample_size", None, "min_n", "min_n", "count"),
                        ("sample_size", None, "power_at_min", "power_at_min", "probability"),
                        ("sample_size", None, "previous_n", "previous_n", "count"),
                        ("sample_size", None, "power_previous", "power_previous", "probability")] for i in range(1, 11)},
    "ex.P11": [("sample_size", None, "min_n", "min_n", "count"), ("counts", None, "recruited", "recruited", "count")],
    "ex.P12": [("sample_size", None, "min_n", "min_n", "count"), ("cluster", None, "design_effect", "design_effect"),
               ("cluster", None, "participants", "participants", "count")],
    "ex.C48": [("Fixed effects", ("term", "week:group=Exercise"), "estimate", "b_int"),
               ("Fixed effects", ("term", "week:group=Exercise"), "se", "se_int", "se"),
               ("Fixed effects", ("term", "week:group=Exercise"), "df", "df_int", "df"),
               ("Fixed effects", ("term", "week:group=Exercise"), "p", "p_int", "p"),
               ("Random effects", 0, "variance_or_cov", "var_patient"),
               ("Random effects", 1, "variance_or_cov", "var_resid")],
    "ex.C49": [("Fixed effects", ("term", "week"), "log_odds", "b_week"), ("Fixed effects", ("term", "week"), "se", "se_week", "se"),
               ("Random effects", 0, "variance_or_cov", "var_patient")],
    "ex.C50": [("Coefficients (population-average)", ("term", "week:group=Exercise"), "estimate", "b_int"),
               ("Coefficients (population-average)", ("term", "week:group=Exercise"), "robust_se", "se_int", "se"),
               ("Working correlation", 0, "estimate", "alpha")],
    "ex.C53": [("Weighted means", 0, "mean", "mean"), ("Weighted means", 0, "se", "se", "se"),
               ("Weighted means", 0, "ci_low", "ci_low"), ("Weighted means", 0, "design_effect", "deff")],
    "ex.C54": [("Survey-weighted coefficients", ("term", "role=RN"), "estimate", "b_rn"),
               ("Survey-weighted coefficients", ("term", "role=RN"), "se", "se_rn", "se"),
               ("Survey-weighted coefficients", ("term", "role=RN"), "p", "p_rn", "p")],
    "ex.C55": [("Design-adjusted test of independence", 0, "F", "F", "stat"),
               ("Design-adjusted test of independence", 0, "p", "p", "p")],
    "ex.C56": [("Design-based rank test", 0, "estimate", "estimate"), ("Design-based rank test", 0, "t", "t", "stat"),
               ("Design-based rank test", 0, "p", "p", "p")],
    "ex.C51": [("describe", 0, "mean", "mean_mob"), ("describe", 0, "sd", "sd_mob", "se"),
               ("describe", 0, "median", "median_mob"), ("describe", 1, "mean", "mean_stay")],
    "ex.C15": [("Pearson correlation", 0, "r", "r", "correlation"), ("Pearson correlation", 0, "statistic", "t", "stat"),
               ("Pearson correlation", 0, "ci_low", "ci_low", "correlation"),
               ("Pearson correlation", 0, "ci_high", "ci_high", "correlation")],
    "ex.C16": [("Spearman correlation", 0, "r", "rho", "correlation"), ("Spearman correlation", 0, "statistic", "S", "stat")],
    "ex.C17": [("Partial correlation", 0, "r_partial", "r_partial", "correlation"),
               ("Partial correlation", 0, "statistic", "t", "stat"),
               ("Partial correlation", 0, "ci_low", "ci_low", "correlation"),
               ("Partial correlation", 0, "ci_high", "ci_high", "correlation")],
    "ex.C18": [("Kendall tau-b correlation", 0, "r", "tau", "correlation"),
               ("Kendall tau-b correlation", 0, "statistic", "z", "stat"), ("Kendall tau-b correlation", 0, "p", "p", "p")],
    "ex.C19": [("One-proportion score test", 0, c, c, k) for c, k in (("proportion", "probability"),
               ("chi_square", "stat"), ("p", "p"), ("ci_low", "probability"), ("ci_high", "probability"))],
    "ex.C20": [("Two-proportion test", 0, "chi_square", "chi_square", "stat"), ("Two-proportion test", 0, "p", "p", "p"),
               ("Effect measures (unadjusted)", 0, "estimate", "rd"),
               ("Effect measures (unadjusted)", 0, "ci_low", "rd_wald_low"),
               ("Effect measures (unadjusted)", 1, "ci_low", "newcombe_low"),
               ("Effect measures (unadjusted)", 1, "ci_high", "newcombe_high"),
               ("Effect measures (unadjusted)", ("measure", "Risk ratio"), "estimate", "rr", "ratio"),
               ("Effect measures (unadjusted)", ("measure", "Risk ratio"), "ci_low", "rr_low", "ratio")],
    "ex.C21": [("Exact binomial test", 0, "p", "p", "p"), ("Exact binomial test", 0, "ci_low", "ci_low", "probability"),
               ("Exact binomial test", 0, "ci_high", "ci_high", "probability")],
    "ex.C22": [("Chi-square goodness-of-fit test", 0, "chi_square", "chi_square", "stat"),
               ("Chi-square goodness-of-fit test", 0, "p", "p", "p"),
               ("Chi-square goodness-of-fit test", 0, "cohens_w", "w")],
    "ex.C23": [("Test of independence", 0, "statistic", "chi_square", "stat"), ("Test of independence", 0, "p", "p", "p"),
               ("Association measures", 0, "estimate", "cramers_v")],
    "ex.C24": [("Test of independence", ("test", "Fisher's exact test"), "p", "p", "p")],
    "ex.C25": [("McNemar test", 0, "b", "b", "count"), ("McNemar test", 0, "c", "c", "count"),
               ("McNemar test", 0, "p", "p", "p"), ("Paired effect measures", 0, "estimate", "rd")],
    "ex.C26": [("Cochran's Q test", 0, "Q", "Q", "stat"), ("Cochran's Q test", 0, "p", "p", "p")],
    "ex.C27": [("Effect measures (unadjusted)", 0, "estimate", "or", "ratio"),
               ("Effect measures (unadjusted)", 0, "ci_low", "or_low", "ratio"),
               ("Effect measures (unadjusted)", 0, "ci_high", "or_high", "ratio"),
               ("Effect measures (unadjusted)", 1, "estimate", "or_cmle", "ratio"),
               ("Effect measures (unadjusted)", 2, "ci_high", "rr_high", "ratio"),
               ("Effect measures (unadjusted)", 3, "ci_high", "newcombe_high"), ("Test", 0, "p", "fisher_p", "p")],
    "ex.C28": [("Sign test", 0, "p", "p", "p"), ("Sign test", 0, "ci_low", "ci_low", "probability"),
               ("Sign test", 0, "ci_high", "ci_high", "probability")],
    "ex.C29": [("Sign test", 0, "p", "p", "p"), ("Sign test", 0, "ci_low", "ci_low", "probability"),
               ("Sign test", 0, "ci_high", "ci_high", "probability")],
    "ex.C30": [("Wilcoxon signed-rank test", 0, "V", "V", "stat"), ("Wilcoxon signed-rank test", 0, "p", "p", "p")],
    "ex.C31": [("Wilcoxon signed-rank test", 0, "V", "V", "stat"), ("Wilcoxon signed-rank test", 0, "p", "p", "p")],
    "ex.C32": [("Mann-Whitney U test", 0, "U", "U", "stat"), ("Mann-Whitney U test", 0, "p", "p", "p"),
               ("Effect size", ("measure", "Probability of superiority"), "estimate", "ps", "probability")],
    "ex.C33": [("Kruskal-Wallis test", 0, "H", "H", "stat"), ("Kruskal-Wallis test", 0, "p", "p", "p")],
    "ex.C34": [("Friedman test", 0, "Q", "Q", "stat"), ("Friedman test", 0, "p", "p", "p")],
    "ex.C35": [("Two-sample Kolmogorov-Smirnov test", 0, "D", "D", "stat"),
               ("Two-sample Kolmogorov-Smirnov test", 0, "p", "p", "p")],
    "ex.C36": [("Dunn pairwise comparisons", 2, "z", "z_fl", "stat"), ("Dunn pairwise comparisons", 2, "p", "p_fl", "p"),
               ("Dunn pairwise comparisons", 2, "p_adjusted", "padj_fl", "p")],
    "ex.C37": [("Pairwise Wilcoxon tests", 2, "U", "U_fl", "stat"), ("Pairwise Wilcoxon tests", 2, "p", "p_fl", "p"),
               ("Pairwise Wilcoxon tests", 2, "p_adjusted", "padj_fl", "p")],
    "ex.C38": [("Equivalence test (TOST", 0, c, c, k) for c, k in (("estimate", "estimate"), ("se", "se"), ("df", "df"),
               ("p_lower", "p"), ("p_upper", "p"), ("ci_low", "estimate"), ("ci_high", "estimate"))],
    "ex.C39": [("Noninferiority test", 0, "estimate", "estimate"), ("Noninferiority test", 0, "t", "t", "stat"),
               ("Noninferiority test", 0, "p", "p", "p"), ("Noninferiority test", 0, "decision_bound", "bound")],
    "ex.C40": [("Coefficients", ("term", "program=Usual care"), "B", "b_program"),
               ("Coefficients", ("term", "program=Usual care"), "se", "se_program", "se"),
               ("Coefficients", ("term", "program=Usual care"), "odds_ratio", "or_program", "ratio"),
               ("Coefficients", ("term", "frailty"), "p", "p_frailty", "p"), ("Model fit", 0, "LR_chi2", "lr_chi2", "stat")],
    "ex.C41": [("Coefficients (cumulative logit)", ("term", "program=Usual care"), "B", "b_program"),
               ("Coefficients (cumulative logit)", ("term", "frailty"), "B", "b_frailty"),
               ("Thresholds", ("cut", "1|2"), "estimate", "cut12"), ("Model fit", 0, "logLik", "logLik")],
    "ex.C41L": [("Gaussian vs ordinal", ("term", "program=Usual care"), "gaussian_B", "gaussian_b_program")],
    "ex.C42": [("Coefficients (baseline-category logits)", 1, "B", "b_care_frailty"),
               ("Coefficients (baseline-category logits)", 4, "B", "b_rehab_frailty"), ("Model fit", 0, "deviance", "deviance")],
    "ex.C43": [("Coefficients", ("term", "program=Usual care"), "B", "b_program"),
               ("Coefficients", ("term", "program=Usual care"), "se", "se_program", "se"),
               ("Coefficients", ("term", "program=Usual care"), "rate_ratio", "rr_program", "ratio"),
               ("Model fit", 0, "pearson_over_df", "pearson_over_df")],
    "ex.C44": [("Coefficients", ("term", "program=Usual care"), "B", "b_program"),
               ("Coefficients", ("term", "program=Usual care"), "se", "se_program", "se"), ("Model fit", 0, "theta", "theta")],
    "ex.C45": [("Coefficients", ("term", "program=Usual care"), "se", "se_program", "se"),
               ("Coefficients", ("term", "program=Usual care"), "p", "p_program", "p"),
               ("Model fit", 0, "inference_dispersion", "dispersion")],
    "ex.C46": [("Coefficients", ("term", "frailty"), "B", "b_frailty"), ("Coefficients", ("term", "frailty"), "se", "se_frailty", "se"),
               ("Coefficients", ("term", "frailty"), "mean_ratio", "ratio_frailty", "ratio"),
               ("Model fit", 0, "inference_dispersion", "dispersion")],
    "ex.C47": [("Mediation paths", 0, "estimate", "a"), ("Mediation paths", 1, "estimate", "b"),
               ("Mediation paths", 2, "estimate", "direct"), ("Mediation paths", 3, "estimate", "total"),
               ("Summary", 0, "indirect", "indirect")],
    "ex.C52": [("Reliability", 0, "raw_alpha", "alpha"), ("Reliability", 0, "std_alpha", "std_alpha")],
}


# Tolerance classes (relative). Default 1e-7: closed-form or exactly replayed computations (native R reference uses the
# same estimator; only floating-point order differs). Iterative ML fits converge to the optimiser's own tolerance, so
# the app and a tighter-converged reference agree only to that precision (lessons.md: derive tolerance from the
# declared configuration, never borrow one).
TOLERANCE: dict[str, tuple[float, str]] = {
    "ex.C49": (1e-5, "lme4::glmer Laplace fits stop at the optimiser's tolerance (nloptwrap / bobyqa); the reference "
                     "refits with the same likelihood, so estimates agree to the optimiser precision"),
    "ex.C42": (1e-5, "nnet::multinom in the app stops at its default reltol 1e-8 on the deviance; the reference is "
                     "converged to reltol 1e-12, so coefficients agree to ~1e-6 relative"),
}


def checks(example_id: str) -> tuple[Check, ...]:
    return tuple(Check(*c) for c in _CHECKS.get(example_id, ()))


def run_example(e: WorkedExample, session: Any, folder: Any) -> Any:
    """Run a worked example through its production route in a NEW synthetic dataset (never the user's project).
    Returns the AnalysisResult (registry / mixed / survey / eda) or the power report dict."""
    if e.surface == "power":
        return power_report(e)
    from .datasets import to_dataset

    ds = to_dataset(e.dataset, folder)
    if e.surface == "registry":
        from ..analysis.builders import BY_KEY
        from ..analysis.framework import run_analysis

        return run_analysis(session, ds, BY_KEY[e.key], e.variables, dict(e.options))[0]
    if e.surface == "mixed":
        from ..analysis import mixed

        return mixed.run(session, ds, mixed.MixedSpec(**e.options))[0]
    if e.surface == "survey":
        from ..analysis import survey

        o = e.options
        return survey.run(session, ds, survey.SurveyDesign(**o["design"]), e.key, list(o["variables"]),
                          outcome=o["outcome"])[0]
    if e.surface == "eda":
        from ..analysis import eda

        return eda.describe(session, ds, list(e.options["variables"]))
    raise ValueError(f"unknown example surface {e.surface!r}")


def power_report(e: WorkedExample) -> dict[str, Any]:
    """The Research Design report of a power example (design.power, the production planning route)."""
    from ..design import power as pw

    return pw.report(pw.DesignSpec(**e.options))


def find_power_cell(rep: dict[str, Any], chk: Check) -> Any:
    ss = rep["sample_size"]
    if chk.table == "sample_size":
        return ss[chk.column]
    if chk.table == "counts":
        return ss["counts"][chk.column]
    if chk.table == "cluster":
        return ss["cluster"][chk.column]
    raise LookupError(chk.table)


def find_cell(result: Any, chk: Check) -> Any:
    """The stored value of a checked cell (exact table / row / column lookup; never a pattern over text)."""
    tabs = [t for t in result.tables if t.name.startswith(chk.table)]
    if len(tabs) != 1:
        raise LookupError(f"{chk.table!r}: {len(tabs)} matching tables in {[t.name for t in result.tables]}")
    t = tabs[0]
    ci = list(t.columns).index(chk.column)
    if isinstance(chk.row, int):
        return t.rows[chk.row][ci]
    col, val = chk.row
    rows = [r for r in t.rows if r[list(t.columns).index(col)] == val]
    if len(rows) != 1:
        raise LookupError(f"{chk.table!r}: {len(rows)} rows with {col} = {val!r}")
    return rows[0][ci]


# v1.6.0 workstream B: reliability worked examples (teaching_library/examples_rel.py)
from .examples_rel import register as _register_rel  # noqa: E402

_register_rel(_add, _v, _steps, _CHECKS, TOLERANCE)

# v1.6.0 workstream D: PCA / EFA worked examples (teaching_library/examples_efa.py)
from .examples_efa import register as _register_efa  # noqa: E402

_register_efa(_add, _v, _steps, _CHECKS, TOLERANCE)

# v1.6.0 workstream E: structured mixed-model worked examples (teaching_library/examples_mixed.py)
from .examples_mixed import register as _register_mixed  # noqa: E402

_register_mixed(_add, _v, _steps, _CHECKS, TOLERANCE)
EXAMPLES.update({e.id: e for e in _E if e.id not in EXAMPLES})

# v1.6.0 workstream H: power-planning worked examples (teaching_library/examples_power.py)
from .examples_power import register as _register_power  # noqa: E402

_register_power(_add, _v, _steps, _CHECKS, TOLERANCE)
EXAMPLES.update({e.id: e for e in _E if e.id not in EXAMPLES})

# v1.6.0 workstream F: longitudinal worked examples (teaching_library/examples_long.py). ex.W06 derives its D04
# within / between variables in the new synthetic dataset before the production route (examples_long.run).
from .examples_long import DERIVE as _LONG_DERIVE  # noqa: E402
from .examples_long import register as _register_long  # noqa: E402
from .examples_long import run as _run_long  # noqa: E402

_register_long(_add, _v, _steps, _CHECKS, TOLERANCE)
EXAMPLES.update({e.id: e for e in _E if e.id not in EXAMPLES})
_run_example_inherited = run_example


def run_example(e: WorkedExample, session: Any, folder: Any) -> Any:  # noqa: F811
    """run_example of the inherited surfaces, plus the derivation step of the workstream F examples (``DERIVE``)."""
    if e.id in _LONG_DERIVE:
        return _run_long(e, session, folder)
    return _run_example_inherited(e, session, folder)

# v1.6.0 integration (ifix): agreement worked examples (teaching_library/examples_agree.py)
from .examples_agree import register as _register_agree  # noqa: E402

_register_agree(_add, _v, _steps, _CHECKS, TOLERANCE)
EXAMPLES.update({e.id: e for e in _E if e.id not in EXAMPLES})

# v1.6.0 workstream G: multilevel mediation / moderation worked examples (teaching_library/examples_med.py)
from .examples_med import register as _register_med  # noqa: E402

_register_med(_add, _v, _steps, _CHECKS, TOLERANCE)
EXAMPLES.update({e.id: e for e in _E if e.id not in EXAMPLES})

# v1.6.0 integration round 3 (ifix3): the Structured Model Discovery worked example (teaching_library/examples_amd.py);
# ex.V01 runs discovery.amd16.run_search (examples_amd.run), every other example the route above.
from .examples_amd import RUN as _AMD_RUN  # noqa: E402
from .examples_amd import register as _register_amd  # noqa: E402
from .examples_amd import run as _run_amd  # noqa: E402

_register_amd(_add, _v, _steps, _CHECKS, TOLERANCE)
EXAMPLES.update({e.id: e for e in _E if e.id not in EXAMPLES})
_run_example_v160 = run_example


def run_example(e: WorkedExample, session: Any, folder: Any) -> Any:  # noqa: F811
    """run_example of every surface above, plus the Structured Model Discovery example (``_AMD_RUN``)."""
    if e.id in _AMD_RUN:
        return _run_amd(e, session, folder)
    return _run_example_v160(e, session, folder)

# v1.7.0 integration (integ): the CFA / SEM worked example (teaching_library/examples_sem.py, workstream res) on the
# new surface "sem" (analysis.sem.engine); its native-R reference is examples_expected_v170.py (the values of
# tests/fixtures/v170/integ/examples_expected_v170.json, tools/integ170/sem_example_reference.R, plain lavaan).
from . import examples_sem as _SEMX  # noqa: E402

_add(_SEMX.EXAMPLE_ID, "method.SEM01", _SEMX.TITLE, "ds.sem_nursing_attitudes", "sem", "cfa", {}, {},
     _SEMX.STEPS, _SEMX.INTERPRETATION, notes=(_SEMX.NOT_VALIDATED,))
_CHECKS[_SEMX.EXAMPLE_ID] = [("Model fit", ("measure", k), "value", k, kind) for k, kind in
                             (("npar", "count"), ("chisq", "stat"), ("df", "df"), ("cfi", "estimate"),
                              ("tli", "estimate"), ("rmsea", "estimate"), ("srmr", "estimate"),
                              ("logl", "estimate"))]
EXAMPLES.update({e.id: e for e in _E if e.id not in EXAMPLES})
_expected_v160 = expected


@lru_cache(maxsize=1)
def expected() -> dict[str, dict[str, float]]:  # noqa: F811
    """Pinned expected values: the v1.5 / v1.6 file unchanged, plus the v1.7.0 SEM reference file."""
    from .examples_expected_v170 import EXPECTED as _V170

    out = dict(_expected_v160())
    out.update({k: dict(v) for k, v in _V170.items()})
    return out


_run_example_v163 = run_example


def run_example(e: WorkedExample, session: Any, folder: Any) -> Any:  # noqa: F811
    """run_example of every surface above, plus the v1.7.0 SEM surface (the example's CFA on a NEW dataset)."""
    if e.surface == "sem":
        from ..analysis.sem import engine as _E

        return _E.fit(session, _SEMX.to_dataset(folder), _SEMX.cfa_model())[0]
    return _run_example_v163(e, session, folder)


# v1.8.0 (package E): the meta-analysis worked example (teaching_library/examples_meta.py) on the new surface "meta"
# (analysis.meta.engine); reference: examples_expected_v180.py (tools/teach180/meta_example_reference.py).
from . import examples_meta as _METAX  # noqa: E402

_add(_METAX.EXAMPLE_ID, "method.META01", _METAX.TITLE, "ds.meta_training_restraint", "meta", "random", {}, {},
     _METAX.STEPS, _METAX.INTERPRETATION, notes=(_METAX.INVENTED_TEXT,))
_CHECKS[_METAX.EXAMPLE_ID] = [
    ("Pooled result", 0, "k", "k", "count"), ("Pooled result", 0, "estimate", "estimate"),
    ("Pooled result", 0, "ci_low", "ci_low"), ("Pooled result", 0, "ci_high", "ci_high"),
    ("Pooled result", 0, "p", "p", "p"), ("Prediction interval", 0, "low", "pi_low"),
    ("Prediction interval", 0, "high", "pi_high"), ("Heterogeneity", ("quantity", "Q"), "value", "Q", "stat"),
    ("Heterogeneity", ("quantity", "I2 from Q (percent)"), "value", "I2"),
    ("Heterogeneity", ("quantity", "tau2"), "value", "tau2")]
EXAMPLES.update({e.id: e for e in _E if e.id not in EXAMPLES})
_expected_v170 = expected


@lru_cache(maxsize=1)
def expected() -> dict[str, dict[str, float]]:  # noqa: F811
    """Pinned expected values up to v1.7.0, plus the v1.8.0 meta-analysis reference."""
    from .examples_expected_v180 import EXPECTED as _V180

    out = dict(_expected_v170())
    out.update({k: dict(v) for k, v in _V180.items()})
    return out


_run_example_v170 = run_example


def run_example(e: WorkedExample, session: Any, folder: Any) -> Any:  # noqa: F811
    """run_example of every surface above, plus the v1.8.0 meta-analysis surface."""
    if e.surface == "meta":
        from ..analysis.meta import engine as _E

        return _E.fit(session, _METAX.to_dataset(folder), _METAX.synthesis())[0]
    return _run_example_v170(e, session, folder)


# v1.9.0: worked examples (teaching_library/examples_surv.py, examples_counts.py) on the registry surface
from . import examples_counts as _CNTX  # noqa: E402
from . import examples_surv as _SURVX  # noqa: E402

_SURVX.register(_add, _v, _steps, _CHECKS, TOLERANCE)
_CNTX.register(_add, _v, _steps, _CHECKS, TOLERANCE)
EXAMPLES.update({e.id: e for e in _E if e.id not in EXAMPLES})
_expected_v180 = expected


@lru_cache(maxsize=1)
def expected() -> dict[str, dict[str, float]]:  # noqa: F811
    """Pinned expected values up to v1.8.0, plus the v1.9.0 time-to-event references."""
    return {**_expected_v180(), **{k: dict(v) for k, v in {**_SURVX.EXPECTED, **_CNTX.EXPECTED}.items()}}
