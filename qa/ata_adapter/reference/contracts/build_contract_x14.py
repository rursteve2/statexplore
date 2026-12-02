"""Build ATA_Contract_v1_4.csv: the mandatory checks of the NEW cases of ATA-CONTRACT-1.4 (ATA-101 ... ATA-114,
ATA-R02), frozen before scoring. ATA_Contract_v1.csv (ATA-CONTRACT-1.3, cases ATA-001 ... ATA-008) is NOT touched;
revision 1.4 = that file unchanged + this file.

One row = one check of ONE application surface against ONE oracle value:
  surface  stored   = a table cell of the serialized production result (result.json), semantic row selector
           values   = a value inside result.json "values" (selector {"path": [...]}), e.g. the stored plot band
           typed    = the application's typed result record (typed.json) of that result, selector by effect_id
           keyfacts = a displayed "Key facts" sentence of the report (key_facts.json); selector {"regex", "group"}
           design   = the Research Design engine report (design_report.json), selector {"path": [...]}
  oracle   X14:<key>             ../x14/ATA_X14_expected.csv (dual-leg reference, this revision)
           X14V:<case>:draws     ../x14/ATA_X14_boot_draws.csv (dual-leg: R and an independent R-RNG reimplementation)
           PFX:<member>:<case>,<metric>  archived Permanent Fixtures v0.16.0 key (read from the pinned archive at run time,
                                 the archive's own tolerance)
           EXACT:<json>          a declared configuration / label fact
  policy   numeric | exact | boolean | probability | table_inventory | exact_cell (selected cell equals the JSON
           value, same type) | exact_length | text_prefix (selected text starts with the value) | nonempty_text |
           vector_numeric (every element within the class tolerance) | displayed / displayed_probability (number in a
           displayed sentence, display rule) | typed_record (the typed record exists, derived without error)

  python build_contract_x14.py   (writes ATA_Contract_v1_4.csv and out_of_scope_x14.csv next to this file)
"""
import csv, io, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
X14 = HERE.parent / 'x14'
PF_PREFIX = 'StatExplore_Permanent_Fixtures_v0.16.0/'
# archived reference files bound here: member -> (case column, metric column, value column, abs tol column, rel tol column)
PF_FILES = {'SX006_PF002/reference/expected.csv': ('case', 'metric', 'value', 'abs_tol', 'rel_tol'),
            'PF004_007/evidence/PF005_expected.csv': ('case', 'metric', 'value', 'abs_tol', 'rel_tol'),
            'PF004_007/evidence/PF007_expected.csv': ('case', 'metric', 'value', 'abs_tol', 'rel_tol'),
            'PF009/evidence/expected.csv': ('case', 'metric', 'value', 'abs_tol', 'rel_tol')}
rows, oos, bindings = [], [], []
T_COEF = ['(Intercept)', 'Intervention', 'Workload', 'Intervention:Workload']


def add(case, check, oracle, surface, table, selector, column, policy, status='APPROVED', note=''):
    rows.append(dict(case_id=case, check_id=check, oracle=oracle, surface=surface, table=table,
                     selector=json.dumps(selector, sort_keys=True), column=column, policy=policy,
                     estimand_status=status, note=note))


def x(case, key, table, selector, column, policy=None, surface='stored', status='APPROVED', note=''):
    add(case, key, 'X14:' + key, surface, table, selector, column, policy or auto_policy(case, key, column), status, note)


def pfx(case, member, pcase, metric, table, selector, column, policy, covers, surface='stored', note=''):
    o = f'PFX:{member}:{pcase},{metric}'
    add(case, f'pf.{pcase}.{metric}', o, surface, table, selector, column, policy, note=note)
    bindings.append((o, (case, covers)))


def exact(case, check, value, table, selector, column, policy='exact_cell', surface='stored', note=''):
    add(case, check, 'EXACT:' + json.dumps(value), surface, table, selector, column, policy, note=note)


def inventory(case, names):
    add(case, 'inventory.tables', 'EXACT:' + json.dumps(names), 'stored', '*', {}, '*', 'table_inventory')


def out(case, table, columns, reason):
    oos.append(dict(case_id=case, table=table, columns=columns, reason=reason))


_E = None   # build_x14.py sets the legs' values here before the expected file exists (PF cross-check)


def expected_keys():
    if _E is not None:
        return _E
    with open(X14 / 'ATA_X14_expected.csv', newline='', encoding='utf-8') as f:
        return {(r['case_id'], r['key']): r for r in csv.DictReader(f)}


def auto_policy(case, key, column):
    k = expected_keys()[case, key]
    if k['expected'] in ('TRUE', 'FALSE'):
        return 'boolean'
    if k['class'] == 'EXACT':
        return 'exact'
    if k['class'] == 'PROB':
        return 'probability'
    return 'numeric'


def pf_bindings():
    if not bindings:
        build()
    return list(bindings)


def pf_value(z, oracle):
    """(expected string, abs tol, rel tol) of an archived key, read from the pinned fixture archive."""
    _, member, ck = oracle.split(':', 2)
    pcase, metric = ck.split(',', 1)
    cc, mc, vc, ac, rc = PF_FILES[member]
    hit = [r for r in csv.DictReader(io.TextIOWrapper(z.open(PF_PREFIX + member), encoding='utf-8')) if r[cc] == pcase and r[mc] == metric]
    if len(hit) != 1:
        raise ValueError(f'archived key {oracle}: {len(hit)} rows')
    return hit[0][vc], float(hit[0][ac]), float(hit[0][rc])


def build():
    rows.clear(); oos.clear(); bindings.clear()
    E = expected_keys()

    def keys(case, prefix=''):
        return [k for (c, k) in sorted(E) if c == case and k.startswith(prefix)]

    # ATA-101 Welch one-way ANOVA ------------------------------------------------------------------------------------
    c = 'ATA-101'
    inventory(c, ['Welch one-way ANOVA', 'Effect size', 'Group descriptives', 'Pairwise Welch t-tests'])
    for k in keys(c):
        p = k.split('.')
        if p[0] == 'welch': x(c, k, 'Welch one-way ANOVA', {}, p[1])
        elif p[0] == 'effect': x(c, k, 'Effect size', {'measure': 'eta squared (approximation)'}, 'estimate')
        elif p[0] == 'desc': x(c, k, 'Group descriptives', {'group': p[1]}, p[2])
        elif p[0] == 'pair':
            a, b = p[1].split('|'); x(c, k, 'Pairwise Welch t-tests', {'first': a, 'second': b}, p[2])
    out(c, 'Effect size', 'ci_low, ci_high', 'AUD10-06 (owner decision open): no eta-squared interval expectation is added')

    # ATA-102 factorial Type II ----------------------------------------------------------------------------------------
    c = 'ATA-102'
    inventory(c, ['ANOVA table', 'Estimated marginal means: A', 'Pairwise comparisons: A', 'Estimated marginal means: B',
                  'Pairwise comparisons: B', 'Estimated marginal means: all cells', "Levene's test (median-centred, across cells)",
                  'Assumption assessment'])
    for k in keys(c):
        p = k.split('.')
        if p[0] == 'anova': x(c, k, 'ANOVA table', {'effect': p[1]}, p[2])
        elif p[0] == 'assess': x(c, k, 'Assumption assessment', {'check': 'Residual normality'}, p[2])
    pn = float(E[c, 'assess.normality.p']['expected'])
    exact(c, 'assess.normality.status', 'review_recommended' if pn < 0.05 else 'no_detected_concern', 'Assumption assessment',
          {'check': 'Residual normality'}, 'status', note='declared rule p < .05 applied to the oracle p')
    out(c, 'Estimated marginal means / Pairwise comparisons / Levene', 'all', 'EMMs and contrasts of factorial designs are C10 (not in this step); Levene covered by ATA-112')

    # ATA-103 hierarchical regression ----------------------------------------------------------------------------------
    c = 'ATA-103'
    inventory(c, ['Hierarchical steps', 'Coefficients (final model)'])
    for k in keys(c):
        p = k.split('.')
        if p[0] == 'step': x(c, k, 'Hierarchical steps', {'model': int(p[1])}, p[2])
        elif p[0] == 'coef': x(c, k, 'Coefficients (final model)', {'term': p[1]}, p[2])
    exact(c, 'step.1.added', 'Age', 'Hierarchical steps', {'model': 1}, 'added')
    exact(c, 'step.2.added', 'Stress', 'Hierarchical steps', {'model': 2}, 'added')

    # ATA-104 exact binomial -----------------------------------------------------------------------------------------------
    c = 'ATA-104'
    inventory(c, ['Exact binomial test'])
    for k in keys(c):
        x(c, k, 'Exact binomial test', {}, k.split('.')[1])
    exact(c, 'binom.ci_method', 'Clopper-Pearson exact', 'Exact binomial test', {}, 'ci_method')
    exact(c, 'binom.alternative', 'two.sided', 'Exact binomial test', {}, 'alternative')

    # ATA-105 Mann-Whitney exact + rank effects ------------------------------------------------------------------------
    c = 'ATA-105'; M2 = 'SX006_PF002/reference/expected.csv'
    inventory(c, ['Mann-Whitney U test', 'Group descriptives', 'Effect size'])
    for col in ('n1', 'n2', 'log10_p'):
        x(c, 'mw.' + col, 'Mann-Whitney U test', {}, col)
    pfx(c, M2, 'u_exact_untied', 'statistic', 'Mann-Whitney U test', {}, 'U', 'exact', 'mw.U')
    pfx(c, M2, 'u_exact_untied', 'p_value', 'Mann-Whitney U test', {}, 'p', 'probability', 'mw.p')
    exact(c, 'mw.method', 'exact permutation', 'Mann-Whitney U test', {}, 'method')
    for key, meas, eid in (('effect.ps.estimate', 'Probability of superiority', 'rank.prob_superiority'),
                           ('effect.rb.estimate', "Rank-biserial correlation (= Cliff's delta)", 'rank.rank_biserial')):
        x(c, key, 'Effect size', {'measure': meas}, 'estimate')
        exact(c, key.replace('estimate', 'ci_displayed'), 'unavailable', 'Effect size', {'measure': meas}, 'ci', 'text_prefix',
              note='declared unavailable interval: the displayed cell must say so')
        add(c, key.replace('estimate', 'typed_estimate'), 'X14:' + key, 'typed', 'effects', {'effect_id': eid}, 'estimate', 'numeric')
        exact(c, key.replace('estimate', 'typed_ci_status'), 'unavailable', 'effects', {'effect_id': eid}, 'ci.status', surface='typed')
        add(c, key.replace('estimate', 'typed_ci_reason'), 'EXACT:"nonempty"', 'typed', 'effects', {'effect_id': eid}, 'ci.reason', 'nonempty_text')

    # ATA-106 Kruskal-Wallis ---------------------------------------------------------------------------------------------
    c = 'ATA-106'
    inventory(c, ['Kruskal-Wallis test', 'Group rank summary'])
    for k in keys(c):
        p = k.split('.')
        if p[0] == 'kw': x(c, k, 'Kruskal-Wallis test', {}, p[1])
        else: x(c, k, 'Group rank summary', {'group': p[1]}, p[2])

    # ATA-107 TOST (PF005 welch_equiv) -------------------------------------------------------------------------------------
    c = 'ATA-107'; M5 = 'PF004_007/evidence/PF005_expected.csv'; T = 'Equivalence test (TOST, raw-unit margins)'
    inventory(c, [T, 'Descriptives', 'Conventional test of no difference (context only)'])
    pfx(c, M5, 'welch_equiv', 'n1', 'Descriptives', {'group': 'treatment'}, 'n', 'exact', 'desc.treatment.n')
    pfx(c, M5, 'welch_equiv', 'n2', 'Descriptives', {'group': 'control'}, 'n', 'exact', 'desc.control.n')
    for m, col, pol in (('estimate', 'estimate', 'numeric'), ('se', 'se', 'numeric'), ('df', 'df', 'numeric'), ('t_lower', 't_lower', 'numeric'),
                        ('t_upper', 't_upper', 'numeric'), ('ci_lower', 'ci_low', 'numeric'), ('ci_upper', 'ci_high', 'numeric'),
                        ('p_lower', 'p_lower', 'probability'), ('p_upper', 'p_upper', 'probability'), ('primary_p', 'p_tost', 'probability')):
        pfx(c, M5, 'welch_equiv', m, T, {}, col, pol, 'tost.' + {'ci_lower': 'ci_low', 'ci_upper': 'ci_high', 'primary_p': 'p_tost'}.get(m, m))
    for k in ('tost.log10_p_lower', 'tost.log10_p_upper', 'tost.equivalent'):
        x(c, k, T, {}, k.split('.')[1])
    for g in ('treatment', 'control'):
        for col in ('mean', 'sd'):
            x(c, f'desc.{g}.{col}', 'Descriptives', {'group': g}, col)
    exact(c, 'tost.lower_margin', -2, T, {}, 'lower_margin'); exact(c, 'tost.upper_margin', 2, T, {}, 'upper_margin')
    exact(c, 'tost.ci_level', 0.9, T, {}, 'ci_level')
    out(c, 'Conventional test of no difference (context only)', 'all', 'context only, not the equivalence decision')

    # ATA-108 OLS HC3 + plot band -----------------------------------------------------------------------------------------
    c = 'ATA-108'
    inventory(c, ['Coefficients (HC3 robust)', 'Robust covariance (HC3)', 'Model fit'])
    for k in keys(c):
        p = k.split('.')
        if p[0] == 'coef': x(c, k, 'Coefficients (HC3 robust)', {'term': p[1]}, p[2])
        elif p[0] == 'vcov': x(c, k, 'Robust covariance (HC3)', {'row': p[1], 'col': p[2]}, 'covariance')
        elif p[0] == 'fit': x(c, k, 'Model fit', {}, p[1])
        elif k == 'band.quantile': x(c, k, 'values', {'path': ['plot_data', 'grid', 'quantile']}, 'value', surface='values')
        else:
            i = int(p[1]); x(c, k, 'values', {'path': ['plot_data', 'grid', p[2], i - 1]}, 'value', surface='values')
    exact(c, 'fit.covariance', 'HC3', 'Model fit', {}, 'covariance')
    exact(c, 'band.grid_points', 60, 'values', {'path': ['plot_data', 'grid', 'x']}, 'length', 'exact_length', surface='values')

    # ATA-109 bootstrap -------------------------------------------------------------------------------------------------------
    c = 'ATA-109'; T = 'Bootstrap confidence intervals'
    inventory(c, [T, 'Sample', 'Bootstrap settings', 'BCa parameters'])
    for k in keys(c):
        p = k.split('.')
        if k == 'boot.estimate':
            for iv in ('percentile', 'basic', 'BCa'): add(c, f'{iv}.estimate', 'X14:' + k, 'stored', T, {'interval': iv}, 'estimate', 'numeric')
        elif p[0] == 'ci': x(c, k, T, {'interval': p[1]}, p[2])
        elif p[0] == 'sample': x(c, k, 'Sample', {}, p[1])
        elif p[0] == 'settings': x(c, k, 'Bootstrap settings', {}, p[1])
        elif p[0] == 'bca': x(c, k, 'BCa parameters', {}, p[1])
    for iv in ('percentile', 'basic', 'BCa'):
        exact(c, f'ci.{iv}.status', 'ok', T, {'interval': iv}, 'status')
    exact(c, 'settings.rng', 'Mersenne-Twister / Inversion / Rejection', 'Bootstrap settings', {}, 'rng')
    add(c, 'draws', 'X14V:ATA-109:draws', 'values', 'values', {'path': ['bootstrap_draws']}, 'value', 'vector_numeric',
        note='all 2000 draws, in draw order, against both RNG legs')

    # ATA-110 / ATA-111 GLMs (PF009) ----------------------------------------------------------------------------------------
    M9 = 'PF009/evidence/expected.csv'
    for c, pc, stat, ratio, fam in (('ATA-110', 'poisson', 'z', 'rate_ratio', 'poisson'), ('ATA-111', 'gamma', 't', 'mean_ratio', 'gamma')):
        tests = 'Term tests (likelihood-ratio)' if fam == 'poisson' else 'Term tests (deviance F)'
        inventory(c, ['Coefficients', 'Coefficient covariance', 'Model fit'] + (['Unavailable fit criteria'] if fam == 'gamma' else [])
                  + [tests, 'Predicted means', 'Assumption assessment'])
        for tn in T_COEF:
            pn = 'Intercept' if tn == '(Intercept)' else tn
            for m, col, pol, xk in (('beta', 'B', 'numeric', 'B'), ('SE', 'se', 'numeric', 'se'), ('statistic', stat, 'numeric', stat),
                                    ('CI_low', 'ci_low', 'numeric', 'ci_low'), ('CI_high', 'ci_high', 'numeric', 'ci_high'),
                                    ('ratio', ratio, 'numeric', 'ratio'), ('ratio_low', 'ratio_ci_low', 'numeric', 'ratio_ci_low'),
                                    ('ratio_high', 'ratio_ci_high', 'numeric', 'ratio_ci_high'), ('p', 'p', 'probability', 'p'),
                                    ('log10_p', 'log10_p', 'numeric', 'log10_p')):
                pfx(c, M9, pc, f'{pn}/{m}', 'Coefficients', {'term': tn}, col, pol, f'coef.{tn}.{xk}')
            for t2 in T_COEF:
                p2 = 'Intercept' if t2 == '(Intercept)' else t2
                pfx(c, M9, pc, f'cov/{pn}/{p2}', 'Coefficient covariance', {'row': tn, 'col': t2}, 'covariance', 'numeric', f'vcov.{tn}.{t2}')
        fit_pf = ['n', 'rank', 'df_residual', 'deviance', 'pearson_chisq', 'pearson_over_df', 'inference_dispersion', 'sum_fitted']
        if fam == 'poisson':
            fit_pf += ['log_likelihood', 'likelihood_df', 'AIC', 'BIC']
        for m in fit_pf:
            pfx(c, M9, pc, m, 'Model fit', {}, m, 'exact' if m in ('n', 'rank', 'df_residual', 'likelihood_df') else 'numeric', 'fit.' + m)
        x(c, 'fit.null_deviance', 'Model fit', {}, 'null_deviance'); x(c, 'fit.converged', 'Model fit', {}, 'converged')
        sel = {'term': 'Intervention:Workload'}
        if fam == 'poisson':
            for m, col, pol, xk in (('nested_LRT', 'LR_chi2', 'numeric', 'LR_chi2'), ('nested_LRT_df_num', 'df', 'exact', 'df'),
                                    ('nested_LRT_p', 'p', 'probability', 'p'), ('nested_LRT_log10_p', 'log10_p', 'numeric', 'log10_p'),
                                    ('reduced_log_likelihood', 'reduced_log_likelihood', 'numeric', 'reduced_log_likelihood')):
                pfx(c, M9, pc, m, tests, sel, col, pol, 'term.Intervention:Workload.' + xk)
            for k in keys(c, 'assess.'):
                p = k.split('.'); x(c, k, 'Assumption assessment', {'check': {'overdispersion': 'Overdispersion', 'zeros': 'Excess zeros'}[p[1]]}, p[2])
            po = float(E[c, 'assess.overdispersion.p']['expected']); zz = abs(float(E[c, 'assess.zeros.statistic']['expected']))
            exact(c, 'assess.overdispersion.status', 'review_recommended' if po < 0.05 else 'no_detected_concern', 'Assumption assessment',
                  {'check': 'Overdispersion'}, 'status', note='declared rule p < .05 applied to the oracle p')
            exact(c, 'assess.zeros.status', 'review_recommended' if zz > 1.96 else 'no_detected_concern', 'Assumption assessment',
                  {'check': 'Excess zeros'}, 'status', note='declared rule |z| > 1.96 applied to the oracle z')
            out(c, 'Predicted means', 'all', 'prediction grid not bound in this step (PF009 pred keys use another grid)')
        else:
            for m, col, pol, xk in (('nested_deviance_F', 'F', 'numeric', 'F'), ('nested_deviance_F_df_num', 'df1', 'exact', 'df1'),
                                    ('nested_deviance_F_p', 'p', 'probability', 'p'), ('nested_deviance_F_log10_p', 'log10_p', 'numeric', 'log10_p'),
                                    ('reduced_deviance', 'reduced_deviance', 'numeric', 'reduced_deviance')):
                pfx(c, M9, pc, m, tests, sel, col, pol, 'term.Intervention:Workload.' + xk)
            x(c, 'term.Intervention:Workload.df2', tests, sel, 'df2')
            for crit in ('log_likelihood', 'AIC', 'BIC', 'likelihood_ratio_test'):
                exact(c, f'unavailable.{crit}', 'unavailable', 'Unavailable fit criteria', {'criterion': crit}, 'status',
                      note='PF009 status gamma likelihood_comparison NOT_IN_SCOPE: declared unavailable, never a number')
            out(c, 'Predicted means / Assumption assessment', 'all', 'prediction grid not bound; Gamma positive support is an eligibility rule')
        exact(c, 'fit.family', fam, 'Model fit', {}, 'family'); exact(c, 'fit.link', 'log', 'Model fit', {}, 'link')

    # ATA-112 Student t, d / g, key facts -------------------------------------------------------------------------------
    c = 'ATA-112'
    inventory(c, ['Independent-samples t-test (Student)', 'Group descriptives', 'Effect size', "Levene's test (median-centred)"])
    for k in keys(c):
        p = k.split('.')
        if p[0] == 't': x(c, k, 'Independent-samples t-test (Student)', {}, p[1])
        elif p[0] == 'desc': x(c, k, 'Group descriptives', {'group': p[1]}, p[2])
        elif p[0] == 'effect': x(c, k, 'Effect size', {'measure': {'d': "Cohen's d", 'g': "Hedges' g"}[p[1]]}, p[2])
        elif p[0] == 'levene': x(c, k, "Levene's test (median-centred)", {}, p[1])
    for m in ("Cohen's d", "Hedges' g"):
        exact(c, f'effect.{m[-1]}.ci_method', 'noncentral t', 'Effect size', {'measure': m}, 'ci_method')
    N = r'(-?[0-9][0-9.,]*(?:e-?[0-9]+)?)'
    first = (r'^First test \(Independent-samples t-test \(Student\)\): t\(' + N + r'\) = ' + N + r', p = ' + N
             + r'; difference = ' + N + r', 95% CI \[' + N + r', ' + N + r'\]$')
    for g, key in enumerate(('t.df', 't.t', 't.p', 't.difference', 't.ci_low', 't.ci_high'), 1):
        add(c, 'keyfacts.' + key, 'X14:' + key, 'keyfacts', 'key facts', {'regex': first, 'group': g}, 'text',
            'displayed_probability' if key == 't.p' else 'displayed')
    sizes = r'^Group sizes \(Group descriptives\): Control n = ' + N + r', Education n = ' + N + r'$'
    for g, key in enumerate(('desc.Control.n', 'desc.Education.n'), 1):
        add(c, 'keyfacts.' + key, 'X14:' + key, 'keyfacts', 'key facts', {'regex': sizes, 'group': g}, 'text', 'displayed')
    for m, s in (("Cohen's d", 'd'), ("Hedges' g", 'g')):
        rx = r'^Effect size: ' + re.escape(m) + r' = ' + N + r' \[' + N + r', ' + N + r'\]$'
        for g, col in enumerate(('estimate', 'ci_low', 'ci_high'), 1):
            add(c, f'keyfacts.effect.{s}.{col}', f'X14:effect.{s}.{col}', 'keyfacts', 'key facts', {'regex': rx, 'group': g}, 'text', 'displayed')

    # ATA-113 one-way effects ------------------------------------------------------------------------------------------------
    c = 'ATA-113'
    inventory(c, ['ANOVA table', 'Estimated marginal means: Group', 'Pairwise comparisons: Group', "Levene's test (median-centred, across cells)"])
    for k in keys(c):
        p = k.split('.', 2)
        if p[0] == 'anova': x(c, k, 'ANOVA table', {'effect': 'Group'}, p[2])
        elif p[0] == 'pair':
            lab, col = k[len('pair.'):].split('.', 1); x(c, k, 'Pairwise comparisons: Group', {'contrast': lab}, col)
    add(c, 'typed.eta2.estimate', 'X14:anova.Group.eta2', 'typed', 'effects', {'effect_id': 'var.eta2.oneway'}, 'estimate', 'numeric')
    add(c, 'typed.omega2.estimate', 'X14:anova.Group.omega2', 'typed', 'effects', {'effect_id': 'var.omega2.oneway'}, 'estimate', 'numeric')
    exact(c, 'typed.omega2.ci_status', 'unavailable', 'effects', {'effect_id': 'var.omega2.oneway'}, 'ci.status', surface='typed')
    add(c, 'typed.omega2.ci_reason', 'EXACT:"nonempty"', 'typed', 'effects', {'effect_id': 'var.omega2.oneway'}, 'ci.reason', 'nonempty_text')
    out(c, 'typed var.eta2.oneway / values.supplement', 'ci', 'AUD10-06 (owner decision open): the eta-squared interval is not checked')
    out(c, "Estimated marginal means: Group / Levene's test", 'all', 'EMM table is C10; Levene covered by ATA-112')

    # ATA-114 power (PF007 two_t) ------------------------------------------------------------------------------------------
    c = 'ATA-114'; M7 = 'PF004_007/evidence/PF007_expected.csv'
    for m, path, pol in (('power_at_n', ['power_at_n', 'power'], 'probability'), ('min_n', ['sample_size', 'min_n'], 'exact'),
                         ('power_at_min', ['sample_size', 'power_at_min'], 'probability'), ('power_previous', ['sample_size', 'power_previous'], 'probability'),
                         ('min_n2', ['sample_size', 'counts', 'n2'], 'exact'), ('total_analyzable', ['sample_size', 'counts', 'total_analyzable'], 'exact'),
                         ('recruited', ['sample_size', 'counts', 'recruited'], 'exact'), ('mde', ['mde', 'effect'], 'numeric'),
                         ('power_at_mde', ['mde', 'power'], 'probability')):
        pfx(c, M7, 'two_t', m, 'design', {'path': path}, 'value', pol, 'design.' + m, surface='design')
    exact(c, 'design.planned_n', 60, 'design', {'path': ['power_at_n', 'n']}, 'value', surface='design')
    exact(c, 'design.previous_n', 63, 'design', {'path': ['sample_size', 'previous_n']}, 'value', surface='design',
          note='the n before the PF007 minimal n (64): the power_previous key is evaluated there')
    exact(c, 'design.design', 'two_t', 'design', {'path': ['spec', 'design']}, 'value', surface='design')


TYPED = ('ATA-101', 'ATA-102', 'ATA-103', 'ATA-104', 'ATA-105', 'ATA-106', 'ATA-107', 'ATA-110', 'ATA-111', 'ATA-112', 'ATA-113')


def typed_checks():
    """Every case whose analysis the registry declares typed (W1.01) must yield its typed record (lm_robust and the bootstrap
    analyses have no typed adapter in this release: reported as a gap, not checked)."""
    for c in TYPED:
        add(c, 'typed.record', 'EXACT:"ok"', 'typed', 'record', {}, 'record', 'typed_record',
            note='the application derives the typed record of this result without error')


def main():
    build(); typed_checks()
    with open(HERE / 'ATA_Contract_v1_4.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    with open(HERE / 'out_of_scope_x14.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(oos[0]), lineterminator='\n'); w.writeheader(); w.writerows(oos)
    ids = [(r['case_id'], r['check_id']) for r in rows]
    assert len(ids) == len(set(ids)), 'duplicate check id'
    per = {}
    for r in rows:
        per[r['case_id']] = per.get(r['case_id'], 0) + 1
    print(len(rows), 'checks', per)


if __name__ == '__main__':
    main()
