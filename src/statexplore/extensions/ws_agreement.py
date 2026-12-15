"""Workstream C (agree) registrations: rater agreement, ICC and measurement-error routes A01-A09
(analysis.agreement), their refusal / flag ids (ROUTE_ROSTER.csv, workstream C, plus the bootstrap-withheld flags of
CONTRACTS.md section 0 and two declared data-level refusals), the Agreement workspace, typed records (schema 0.12),
viz panel types, the ICC / variance-components teaching simulation and the 'Your analysis in R' routes.

Plain data at top level (read while shared modules import); application modules are imported inside the callables.
"""
from __future__ import annotations

from statexplore.extensions import PageEntry

# id -> (kind, reason, supported alternative); kind "refusal" (route refused) or "flag" (warning attached to a result).
# The single source of these texts: analysis.agreement.REFUSALS and core.refusals both read them from here.
agreement_defs = {
    # A01
    'a01.kappa.degenerate_chance': (
        'refusal',
        'Chance agreement p_e equals 1 (every rating falls where the weights give full agreement by chance, '
        'e.g. both raters used one single category), so kappa = (p_o - p_e) / (1 - p_e) is 0/0 and undefined.',
        "Report the observed percent agreement and the confusion matrix shown with this result; Gwet's AC1 "
        '(Krippendorff / Gwet analysis) keeps its chance term below 1.'),
    'a01.kappa.weights_nominal': (
        'refusal',
        'Weighted kappa needs ordered categories; at least one rater variable is nominal (unordered), so '
        'distances between its categories are not defined.',
        "Use unweighted Cohen's kappa, or declare the rater variables ordinal with an explicit category order"
        ' first.'),
    'a01.kappa.custom_weights_invalid': (
        'refusal',
        'Custom agreement weights must form a K x K matrix (K = number of declared categories) that is '
        'symmetric, has 1 on the diagonal and every entry in [0, 1].',
        'Correct the weight matrix, or use linear or quadratic agreement weights.'),
    'a01.kappa.missing_pairs': (
        'flag',
        'Some subjects lack one of the two ratings; they are excluded from the kappa and counted (never '
        'imputed).',
        "Krippendorff's alpha / Gwet's AC1 use every available rating of incompletely rated subjects."),
    'a01.kappa.unstable_bootstrap': (
        'flag',
        'More than 5 % of the bootstrap replicates were degenerate (kappa undefined), so the bootstrap '
        'interval is withheld.',
        'Use the Fleiss-Cohen-Everitt Wald interval.'),
    # A02
    'a02.fleiss.varying_raters': (
        'refusal',
        "Fleiss' kappa needs the same number of ratings for every subject; here the number of ratings per "
        'subject varies.',
        "Krippendorff's alpha or Gwet's AC1 (Krippendorff / Gwet analysis) handle a varying number of raters."),
    'a02.light.not_crossed': (
        'refusal',
        "Light's kappa averages pairwise Cohen kappas and needs fully crossed raters (every rater rates every"
        ' subject); some subjects are not rated by all raters.',
        "Fleiss' kappa (same number of ratings per subject), Krippendorff's alpha / Gwet's AC1 (missing "
        'ratings), or filter to subjects rated by every rater.'),
    'a02.fleiss.weighted': (
        'refusal',
        'A weighted Fleiss / Light kappa is not provided: no verified chance-agreement convention is '
        'implemented for it.',
        "Gwet's AC2 (linear / quadratic / ordinal weights) or Krippendorff's alpha with the ordinal distance."),
    'a02.fleiss.degenerate_chance': (
        'refusal',
        "Chance agreement equals 1 (every rating is in one category), so Fleiss' / Light's kappa is "
        'undefined.',
        "Report the category distribution; Gwet's AC1 keeps its chance term below 1."),
    'a02.unstable_bootstrap': (
        'flag',
        'More than 5 % of the bootstrap replicates were degenerate, so the bootstrap interval is withheld.',
        'Report the point estimate with the replicate counts shown; a larger sample.'),
    # A03
    'a03.kripp.distance_unverified': (
        'refusal',
        "Only the nominal, ordinal, interval and ratio distances of Krippendorff's alpha are verified; "
        'circular, bipolar and custom distances are not provided.',
        'Choose the nominal, ordinal, interval or ratio distance.'),
    'a03.undefined_expected': (
        'refusal',
        'All pairable values are identical (expected disagreement D_e = 0), so alpha = 1 - D_o / D_e is '
        'undefined.',
        'Report the observed distribution of values; agreement cannot be separated from chance without '
        'variation.'),
    'a03.gwet.weights_nominal': (
        'refusal',
        'AC2 weights need ordered categories; at least one rater variable is nominal.',
        'Use unweighted AC1, or declare the rater variables ordinal with an explicit order.'),
    'a03.kripp.ratio_negative': (
        'refusal',
        'The ratio distance needs non-negative values with a true zero; some values are negative.',
        'Use the interval distance.'),
    'a03.unstable_bootstrap': (
        'flag',
        'More than 5 % of the bootstrap replicates had an undefined alpha, so the bootstrap interval is '
        'withheld.',
        'Report the point estimate with the replicate counts shown.'),
    # A04
    'a04.kendall.incomplete': (
        'refusal',
        "Kendall's W needs complete rankings: some subjects are not ranked by every rater.",
        "Rank complete subjects only (filter), or use Krippendorff's alpha (ordinal distance) which allows "
        'missing ratings.'),
    'a04.kendall.all_tied': (
        'refusal',
        'Every rater gave every subject the same rank, so the tie-corrected denominator of W is zero.',
        'There is no ranking information; report the ratings descriptively.'),
    # A05
    'a05.icc.oneway_consistency': (
        'refusal',
        "A one-way model has no rater effect to remove, so a 'consistency' ICC is not defined for it.",
        'Use the one-way (absolute) ICC, or a two-way model with consistency when the same raters rate every '
        'subject.'),
    'a05.icc.unbalanced': (
        'refusal',
        'The ANOVA ICC needs a complete, balanced subjects x raters table; some ratings are missing.',
        "ICC from variance components (REML, unbalanced design: 'ICC from variance components'), whose "
        'estimand is named separately (ICC_vc).'),
    'a05.icc.zero_variance': (
        'refusal',
        'Every mean square is zero (all ratings identical), so every ICC denominator is zero.',
        'There is no between-subject or rater variation to partition; report the ratings descriptively.'),
    'a05.icc.ambiguous_universe': (
        'refusal',
        'The rater universe is not declared: a two-way ICC must say whether raters are a random sample '
        '(generalise to other raters) or fixed (these raters only).',
        "Choose 'random raters' or 'fixed raters' under Rater universe."),
    'a05.icc.negative': (
        'flag',
        'The ICC estimate is negative (within-subject variation exceeds between-subject variation). It is '
        'reported as computed, not truncated to 0.',
        'Inspect the mean squares and the subject x rater plot; a negative estimate usually reflects little '
        'between-subject variance or a design problem.'),
    # A06
    'a06.icc.vc.average_unbalanced': (
        'refusal',
        'An average-measure ICC needs one number k of ratings per subject; here k varies between subjects.',
        'Use the single-measure ICC_vc, or the ANOVA ICC on a complete balanced table.'),
    'a06.icc.vc.disconnected': (
        'refusal',
        'The subjects x raters design is disconnected (groups of subjects rated by disjoint groups of '
        'raters), so the rater and subject variance components are not separately identified.',
        'Analyse each connected block separately, or use the one-way variance-component ICC.'),
    'a06.icc.vc.singular': (
        'flag',
        'The REML fit is singular: a variance component is estimated on its boundary (0). The point estimate '
        'is reported on the boundary and the bootstrap interval is disclosed with this flag.',
        'Interpret the boundary estimate with care; more subjects / raters improve identification.'),
    'a06.icc.vc.unstable_bootstrap': (
        'flag',
        'More than 5 % of the parametric bootstrap refits failed or did not converge, so the interval is '
        'withheld.',
        'Report the point estimate; simplify the design or increase the sample.'),
    # A07
    'a07.ba.log_nonpositive': (
        'refusal',
        'The log-ratio Bland-Altman analysis needs strictly positive values; some values are zero or '
        'negative.',
        'Use the ordinary difference scale, or check the measurement units.'),
    'a07.ba.repeated_rows': (
        'refusal',
        'Several rows belong to the same subject: the differences are not independent, so ordinary limits of '
        'agreement would be too narrow.',
        'Repeated-measure Bland-Altman (Bland & Altman 2007 variance decomposition or LMM on the '
        'differences).'),
    # A08
    'a08.ba.unpaired_replicates': (
        'refusal',
        'This method needs replicates paired in time (each row a simultaneous A/B pair); the replicates are '
        'declared not paired.',
        "Use the 'true value constant' method (Bland & Altman 2007), which does not need paired replicates."),
    'a08.ba.target_undeclared': (
        'refusal',
        'The intended future comparison is not declared; the limits of agreement depend on it.',
        'Declare the future comparison: a single measurement by each method.'),
    'a08.ba.negative_component': (
        'flag',
        'The between-subject variance component of the differences was estimated below 0 by the method of '
        'moments; it is set to its boundary 0 (stated) when the total SD is formed.',
        'Compare with the LMM method.'),
    'a08.unstable_bootstrap': (
        'flag',
        'More than 5 % of the cluster bootstrap replicates were invalid, so the interval is withheld.',
        'Report the point estimates; increase the number of subjects.'),
    # A08 interval (OWN-160-16; integration workstream ifix, PF110 mc/PROTOCOL.md amendment 2)
    'a08.ci.bootstrap_uncalibrated': (
        'flag',
        'The cluster-bootstrap percentile interval of the repeated-measures bias and limits is not calibrated: '
        'it covered 0.890 instead of 0.95 in MC-A08-FULL (24 subjects, unequal replicates).',
        "Use the MOVER interval (default) with the 'true value varies' method."),
    'a08.mover.unverified_method': (
        'flag',
        "The MOVER interval is calibrated only for the 'true value varies' method (MC-A08-MOVER); for this "
        'method the interval of the bias and limits is withheld.',
        "Use 'true value varies' with paired replicates for the calibrated MOVER interval, or choose the cluster "
        'bootstrap interval explicitly (not calibrated; labelled).'),
    'a08.mover.undefined': (
        'flag',
        'The MOVER interval needs at least one subject with two or more paired replicates (N - n >= 1) and a '
        'replicate divisor lambda >= 1; it is withheld.',
        'Report the point estimates; collect replicated measurements.'),
    # A09
    'a09.ccc.degenerate': (
        'refusal',
        'Both measurements are constant, so the concordance correlation is 0/0 and undefined.',
        'Report the (identical or constant) values descriptively.'),
    'a09.sem.invalid_reliability': (
        'refusal',
        'The declared reliability coefficient must lie in [0, 1]; SEM = SD sqrt(1 - reliability) is not '
        'defined otherwise (e.g. a negative ICC).',
        'Declare a reliability in [0, 1] with its source, or use SEM from the test-retest residual '
        '(sqrt(MSE)).'),
    'a09.mdc.as_mcid': (
        'refusal',
        'The minimal detectable change is a measurement-error threshold, not a clinically important '
        'difference; it cannot be labelled as an MCID / minimal (clinically) important difference.',
        "Keep the label 'MDC' (or another neutral label); establish an MCID with an anchor-based study."),
    'a09.ccc.repeated': (
        'refusal',
        'Several rows belong to the same subject; a concordance correlation for repeated measurements '
        '(variance-component CCC) is not verified.',
        'Use one row per subject (e.g. the first replicate or subject means, stated), or repeated-measure '
        'Bland-Altman.'),
}
REFUSALS = {k: (v[1], v[2]) for k, v in agreement_defs.items()}

agreement_keys = ("agree_kappa", "agree_multi", "agree_kripp", "agree_kendall", "agree_icc", "agree_icc_vc", "agree_ba",
                  "agree_ba_repeated", "agree_ccc", "agree_sem")
NEW_KEYS = set(agreement_keys)
SIM_IDS = ("SIM13",)       # ICC / variance-components simulation (teaching_library/sim_agreement.py)

GUI_PAGES = [PageEntry("Agreement", "statexplore.gui.pages.agreement:AgreementPage", after="Analysis Builder")]


def ANALYSIS_SPECS():
    from statexplore.analysis.agreement import specs

    return specs()


def CAPABILITIES():
    from statexplore.analysis.agreement import capabilities

    return capabilities()


def TYPED_KINDS():
    from statexplore.analysis.agreement import typed_kinds

    return typed_kinds()


def VIZ_ADAPTERS():
    from statexplore.viz.agreement_viz import ADAPTERS

    return dict(ADAPTERS)


def EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.agreement import routes

    return routes(Route)
