"""Tolerance classes for ATA-SUP-1 (revision 1.2; revision 1 frozen 2026-11-29 from the oracle-vs-oracle calibration, BEFORE any application
value was scored against SUP-1). Writes tolerances.csv. Each class names its reason; a key's class follows from
what produced the reference value, never from an application result."""
import csv, re, sys

CLASSES = {
    'EXACT':      (0, 0, 'count, integer df or boolean: exact'),
    'CLOSED':     (1e-12, 1e-9, 'closed-form double computation; legs agree <= 1e-13 rel; 4 orders headroom for platform/BLAS'),
    'PROB':       (0, 1e-9, 'p-value of a closed-form statistic: relative (log-aware) tolerance, no absolute floor'),
    'SHAPIRO':    (1e-9, 1e-7, "Shapiro-Wilk (Royston AS R94 approximation); legs agree <= 4.1e-9 rel"),
    'NCT_ES':     (1e-9, 1e-7, "effectsize noncentral-t interval inversion (iterative); legs agree <= 1.1e-8 rel"),
    'TUKEY_CL':   (1e-8, 1e-8, 'studentized-range quantile by numerical integration (qtukey); legs agree <= 8.9e-10 abs'),
    'TUKEY_P':    (1e-11, 1e-6, 'studentized-range probability by numerical integration (ptukey); legs agree <= 8.8e-13 abs (3.4e-4 rel at p = 2.6e-9)'),
    'GLM':        (2e-9, 2e-6, 'glm IRLS: application uses R defaults (epsilon 1e-8) vs reference 1e-14; archived PF024/PF019_031 convention'),
    'GLM_COV':    (2.5e-8, 2e-6, 'ATA-CONTRACT-1.1: native glm vcov at the application configuration (R defaults epsilon 1e-8, 4 IRLS iterations) deviates from the strict fit by <= 8.46e-9 abs / 9.1e-6 rel (oracle-side analysis logs/glm_convergence_analysis.txt); 3x margin'),
    'PROFILE':    (1e-6, 5e-5, 'stats::confint.glm profile likelihood is grid + spline interpolated; legs agree <= 8.9e-6 rel'),
    # ATA-CONTRACT-1.2 (FABLE-W0-02-02): the PF025 coefficient convention (2e-4 + 5e-4) was too loose for covariance
    # elements, SEs and CIs. nlme at the application configuration (default lmeControl) agrees with the strict fit to
    # <= 1.5e-12 rel (calibration/lme_convergence_output.txt); legs agree <= 5.3e-9 rel.
    'LME_EST':    (1e-10, 2e-8, 'nlme ML fixed effects / predictions: default vs strict control <= 8e-14 rel, legs <= 2.8e-10 rel; 2e-8 still separates REML from ML estimates (1.5e-7 rel)'),
    'LME':        (1e-10, 1e-6, 'nlme ML SE, CI, vcov, variance components, fit statistics: default vs strict control <= 1.5e-12 rel, legs <= 5.3e-9 rel; 1e-6 detects adjustSigma (1.0e-3), t vs normal quantile (1.0e-3), REML variances (4e-3)'),
    'GEE_COEF':   (2e-9, 2e-6, 'GEE independence = OLS (exact solve); PF034C-R1 provisional coefficient tolerance'),
    'GEE_COV':    (2e-7, 2e-5, 'sandwich / naive covariance; PF034C-R1 provisional covariance tolerance'),
    'GEE_QIC':    (2e-6, 2e-5, 'QIC family; PF034C-R1 provisional tolerance'),
}
EXACT_TAIL = {'n', 'n_pairs', 'df1', 'df2', 'events', 'non_events', 'observations', 'participants', 'obs_per_participant_min',
              'obs_per_participant_max', 'parameters', 'BIC_n', 'groups', 'min_size', 'max_size', 'records', 'observed', 'missing',
              'percent_missing', 'rows_in_design', 'rows_analysed', 'PSUs', 'strata', 'design_df', 'clusters_max_size',
              'separation', 'converged'}


def klass(case, key):
    tail = key.split('.')[-1]
    if tail in EXACT_TAIL: return 'EXACT'
    if case in ('ATA-001', 'ATA-002', 'ATA-003', 'ATA-004') and tail == 'df' and key != 'welch.df': return 'EXACT'
    if case == 'ATA-005' and key in ('fit.df',) or re.fullmatch(r'lr\.\w+\.df', key): return 'EXACT'
    if case == 'ATA-008' and re.fullmatch(r'term\.\w+\.df', key): return 'EXACT'
    if case == 'ATA-006' and (re.fullmatch(r'fx\..+\.df', key)): return 'EXACT'
    if case == 'ATA-003' and re.fullmatch(r'(emm|pair)\..+\.df', key): return 'EXACT'
    if 'shapiro' in key: return 'SHAPIRO'
    if case == 'ATA-001' and key.startswith('effect.') and 'estimate' not in key: return 'NCT_ES'
    if case == 'ATA-002' and key.startswith('effect.dz.ci_') and key.endswith('.nct'): return 'NCT_ES'
    if case == 'ATA-003' and key.startswith('pair.') and key.endswith('.p.value'): return 'TUKEY_P'
    if case == 'ATA-003' and key.startswith('pair.') and key.endswith('.CL'): return 'TUKEY_CL'
    if case == 'ATA-005':
        if 'or_ci' in key: return 'PROFILE'
        if key.startswith('vcov.'): return 'GLM_COV'
        if key.startswith('pred.') and (key.endswith('.Stress') or key.endswith('.age10')): return 'CLOSED'
        return 'GLM'
    if case == 'ATA-006':
        if key.startswith('avail.'): return 'EXACT'
        if key.startswith('traj.') and (key.endswith('.Time') or key.endswith('.Stress')): return 'CLOSED'
        if (key.startswith('fx.') and key.endswith('.estimate')) or (key.startswith('traj.') and key.endswith('.predicted')): return 'LME_EST'
        return 'LME'
    if case == 'ATA-008':
        if key.startswith('r1.coef') or key in ('r1.scale', 'fit.scale') or re.fullmatch(r'coef\..+\.(estimate|ci_low|ci_high)', key): return 'GEE_COEF'
        if key.startswith(('r1.robust', 'r1.naive')) or re.fullmatch(r'(coef|term)\..+\.(robust_se|Wald_chi2|log10_p)', key): return 'GEE_COV'
        if key in ('r1.QIC', 'r1.QICu', 'r1.Quasi Lik', 'r1.CIC', 'fit.QIC'): return 'GEE_QIC'
    if tail in ('p', 'p.value'): return 'PROB'
    return 'CLOSED'


def main(r_csv, out):
    rows = list(csv.DictReader(open(r_csv, newline='', encoding='utf-8')))
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['case_id', 'key', 'class', 'abs_tol', 'rel_tol', 'reason'])
        for r in rows:
            k = klass(r['case_id'], r['key']); a, rt, why = CLASSES[k]
            w.writerow([r['case_id'], r['key'], k, repr(float(a)), repr(float(rt)), why])


if __name__ == '__main__':
    main(*sys.argv[1:3])
