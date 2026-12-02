"""Tolerance classes of ATA-CONTRACT-1.4 (ATA-X14), fixed from the oracle side BEFORE any application value was scored
(docs/w1/ATA_EXPANSION_PLAN.md section 1). A key's class follows from what produced the reference value, never from an
application result. Archived PF keys (oracle PFX:) keep the archive's own tolerance and are not classed here."""
CLASSES = {
    'EXACT':   (0.0, 0.0, 'count, integer df, boolean, seed or label: exact'),
    'CLOSED':  (1e-12, 1e-9, 'closed-form double computation (means, sums of squares, OLS / HC3 algebra, quantiles of recorded draws)'),
    'PROB':    (0.0, 1e-9, 'p-value of a closed-form or exact statistic: relative tolerance, no absolute floor'),
    'SHAPIRO': (1e-9, 1e-7, 'Shapiro-Wilk (Royston AS R94 approximation), same class as ATA-SUP-1'),
    'NCT_ES':  (1e-9, 1e-7, 'exact noncentral-t inversion (iterative root finding), same class as ATA-SUP-1'),
    'GLM14':   (1e-9, 1e-7, 'GLM fitted to the score root (R IRLS epsilon 1e-14 / statsmodels Newton 1e-14); quantities derived from the fit'),
    'POWER':   (1e-10, 1e-8, 'power by the noncentral t distribution (R pt / SciPy nct) and root finding to 1e-14'),
}
EXACT_TAIL = {'n', 'n1', 'n2', 'events', 'df1', 'U', 'rank', 'df_residual', 'likelihood_df', 'converged', 'equivalent', 'p0',
              'draws_requested', 'draws_successful', 'draws_failed', 'seed', 'min_n', 'min_n2', 'total_analyzable', 'recruited'}


def klass(case, key):
    tail = key.split('.')[-1]
    if key.endswith('.p.value'):         # emmeans column name contains a dot (the tail alone would read "value")
        return 'PROB'
    if tail in EXACT_TAIL:
        return 'EXACT'
    if tail in ('df', 'df2') and case not in ('ATA-101', 'ATA-107'):     # Welch df are fractional
        return 'EXACT'
    if case == 'ATA-101' and key == 'welch.df1':
        return 'EXACT'
    if 'shapiro' in key or key.startswith('assess.normality.'):
        return 'SHAPIRO'
    if case == 'ATA-112' and key.startswith('effect.') and '.ci_' in key:
        return 'NCT_ES'
    if case in ('ATA-110', 'ATA-111'):
        return 'GLM14'
    if case == 'ATA-114':
        return 'POWER'
    if tail in ('p', 'p_adjusted', 'p_change', 'p.value', 'p_lower', 'p_upper', 'p_tost'):
        return 'PROB'
    return 'CLOSED'


def tolerance(case, key):
    k = klass(case, key)
    a, r, why = CLASSES[k]
    return k, a, r, why

