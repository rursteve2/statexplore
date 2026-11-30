"""Build ATA_Contract_v1.csv: every mandatory check of the eight pilot contracts (W0.02), frozen before scoring.

One row = one check of ONE application surface against ONE oracle value:
  surface  stored  = the serialized production result (result.json table / column, semantic row selector)
           native  = read-only capture of the native R fit object after the result was serialized (capture.json)
  oracle   SUP1:<key>          ../sup1/ATA_SUP1_expected.csv (dual-leg reference, this W0 revision)
           PF:<member>:<key>   archived Permanent Fixtures v0.16.0 key (bound here; anchors stay in Pilot_Reference_Keys.csv)
           R1:<key>            PF034C-R1 (ATA-008 default-scale GEE), proposed, NOT adopted: scored, case stays BLOCKED
  policy   numeric | exact | boolean | probability | probability_log10 (app p vs reference log10 p, underflow aware)
           | decision (scored and reported, but a pending owner decision keeps the case at REVIEW)
The displayed GUI layer is checked separately (W0.05, A3). Fields of the stored tables that are NOT in this contract
are listed in out_of_scope.csv with a reason (nothing is silently omitted).

  python build_contract.py   (writes ATA_Contract_v1.csv next to this file; deterministic)
"""
import csv, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUP = HERE.parent / 'sup1' / 'ATA_SUP1_expected.csv'
T6 = ['(Intercept)', 'Time', 'Stress']
rows = []


def add(case, check, oracle, surface, table, selector, column, policy, note=''):
    rows.append(dict(case_id=case, check_id=check, oracle=oracle, surface=surface, table=table,
                     selector=json.dumps(selector, sort_keys=True), column=column, policy=policy,
                     estimand_status=status_of(case, check, policy), note=note))


def status_of(case, check, policy):
    """APPROVED: estimand fixed by an approved specification / accepted reference. NATIVE_CONVENTION: the
    application's own (native package) convention, reproduced independently but not settled by an approved
    specification (reported separately, FABLE-W0-02-03). DECISION: owner decision pending."""
    if policy == 'decision':
        return 'DECISION'
    if case == 'ATA-001' and check.startswith('effect.') and '.ci_' in check:
        return 'NATIVE_CONVENTION'      # C03: unpooled standardized-effect CI unresolved
    if case == 'ATA-006' and check.startswith('traj.') and '.ci_' in check:
        return 'NATIVE_CONVENTION'      # unadjusted vcov + normal quantile (W0-Q02)
    return 'APPROVED'


def stored(case, key, table, selector, column, policy=None, note=''):
    pol = policy or ('probability' if column in ('p', 'p.value', 'shapiro_p') or (column == 'p' and True) else 'numeric')
    add(case, key, 'SUP1:' + key, 'stored', table, selector, column, pol, note)


def main():
    sup = [r for r in csv.DictReader(open(SUP, newline='', encoding='utf-8'))]
    keys = {(r['case_id'], r['key']): r for r in sup}
    for (c, k), r in sorted(keys.items()):
        p = k.split('.')
        exact = r['class'] == 'EXACT'
        num = 'exact' if exact else 'numeric'
        if c == 'ATA-001':
            if p[0] == 'welch': stored(c, k, 'Welch t-test', {}, p[1], 'probability' if p[1] == 'p' else num)
            elif p[0] == 'desc': stored(c, k, 'Group descriptives', {'group': p[1]}, p[2], 'probability' if p[2] == 'shapiro_p' else num)
            elif p[0] == 'effect':
                m = {'d': "Cohen's d", 'g': "Hedges' g"}[p[1]]
                note = '' if p[2] == 'estimate' else 'C03: unpooled standardized-effect CI is an unresolved approved contract; bound to the native effectsize convention (reproduced independently)'
                stored(c, k, 'Effect size', {'measure': m}, p[2], num, note)
            elif p[0] == 'levene': stored(c, k, "Levene's test (median-centred)", {}, p[1], 'probability' if p[1] == 'p' else num)
        elif c == 'ATA-002':
            if p[0] == 'paired': stored(c, k, 'Paired-samples t-test', {}, p[1], 'probability' if p[1] == 'p' else num)
            elif k == 'effect.dz.estimate': stored(c, k, 'Effect size', {'measure': "Cohen's d_z"}, 'estimate', num)
            elif p[0] == 'effect':
                col, conv = p[2], p[3]
                if conv == 'nct':      # owner decision W0-Q01: noncentral-t interval (accepted PF026 / PF037)
                    stored(c, k, 'Effect size', {'measure': "Cohen's d_z"}, col, 'numeric', 'W0-Q01: noncentral-t CI')
                # conv == 'rm_z' (normal approximation): reference value only, not a contract check after W0-Q01
            elif p[0] == 'shapiro': stored(c, k, 'Assumption check', {'check': 'Shapiro-Wilk on differences'}, p[1], 'probability' if p[1] == 'p' else num)
        elif c == 'ATA-003':
            if p[0] == 'anova': stored(c, k, 'ANOVA table', {'effect': 'Group'}, p[1], 'probability' if p[1] == 'p' else num)
            elif p[0] == 'emm': stored(c, k, 'Estimated marginal means: Group', {'Group': p[1]}, '.'.join(p[2:]), num)
            elif p[0] == 'pair':
                lab, col = p[1], '.'.join(p[2:])
                stored(c, k, 'Pairwise comparisons: Group', {'contrast': lab}, col, 'probability' if col == 'p.value' else num)
            elif p[0] == 'levene': stored(c, k, "Levene's test (median-centred, across cells)", {}, p[1], 'probability' if p[1] == 'p' else num)
        elif c == 'ATA-004':
            stored(c, k, 'Pearson correlation', {}, p[1], 'probability' if p[1] == 'p' else num)
        elif c == 'ATA-005':
            if p[0] == 'coef': stored(c, k, 'Coefficients', {'term': p[1]}, p[2], 'probability' if p[2] == 'p' else num)
            elif p[0] == 'vcov': add(c, k, 'SUP1:' + k, 'native', 'vcov', {'row': p[1], 'col': p[2]}, '', 'numeric')
            elif p[0] == 'fit': stored(c, k, 'Model fit', {}, p[1], 'boolean' if p[1] in ('separation', 'converged') else ('probability' if p[1] == 'p' else num))
            elif p[0] == 'lr': stored(c, k, 'Term tests (likelihood-ratio)', {'term': p[1]}, p[2], 'probability' if p[2] == 'p' else num)
            elif p[0] == 'pred': stored(c, k, 'Predicted probabilities', {'_row': int(p[1])}, p[2], num)
        elif c == 'ATA-006':
            if p[0] == 'fx':
                if p[2] == 'log10_p': stored(c, k, 'Fixed effects', {'term': p[1]}, 'p', 'probability_log10')
                else: stored(c, k, 'Fixed effects', {'term': p[1]}, p[2], num)
            elif p[0] == 'vcov': add(c, k, 'SUP1:' + k, 'native', 'vcov', {'row': p[1], 'col': p[2]}, '', 'numeric')
            elif p[0] == 'term':
                if p[2] == 'log10_p':
                    stored(c, k, 'Fixed-effect term tests', {'term': p[1]}, 'log10_p', 'numeric')
                    add(c, k + '#p', 'SUP1:' + k, 'stored', 'Fixed-effect term tests', {'term': p[1]}, 'p', 'probability_log10')
                else: stored(c, k, 'Fixed-effect term tests', {'term': p[1]}, p[2], num)
            elif p[0] == 're':
                sel = {'group': 'ParticipantID', 'term': '(Intercept)'} if p[1] == 'ParticipantID' else {'group': 'Residual', 'term': '(residual)'}
                stored(c, k, 'Random effects (variance components)', sel, 'variance_or_cov' if p[2] == 'variance' else 'sd_or_corr', num)
            elif p[0] == 'fit': stored(c, k, 'Model fit', {}, p[1], num)
            elif p[0] == 'groups': stored(c, k, 'Grouping levels', {'level': 'ParticipantID'}, p[1], num)
            elif p[0] == 'avail': stored(c, k, 'Outcome availability by time point', {'time': p[1]}, p[2], num)
            elif p[0] == 'traj': stored(c, k, 'Population-level trajectory', {'_row': int(p[1])}, p[2], num)
        elif c == 'ATA-007':
            if p[0] == 'mean' and k != 'mean.design_effect.wor': stored(c, k, 'Weighted means', {'variable': 'y'}, p[1], num)
            # mean.design_effect.wor (without replacement): reference value only (W0-Q03 reports SRS WITH replacement)
            elif p[0] == 'design': stored(c, k, 'Survey design', {}, p[1], num)
        elif c == 'ATA-008':
            if p[0] == 'r1':
                if p[1] == 'coef': add(c, k, 'R1:' + k, 'native', 'coef', {'row': p[2]}, '', 'numeric')
                elif p[1] in ('robust', 'naive'): add(c, k, 'R1:' + k, 'native', 'covariance' if p[1] == 'robust' else 'naive', {'row': p[2], 'col': p[3]}, '', 'numeric')
                elif p[1] == 'scale': add(c, k, 'R1:' + k, 'native', 'scale', {}, '', 'numeric')
                else: add(c, k, 'R1:' + k, 'native', 'qic', {'key': '.'.join(p[1:])}, '', 'numeric')
            elif p[0] == 'coef':
                ref = 'R1:' if p[2] in ('estimate', 'robust_se') else 'SUP1:'
                if p[2] == 'log10_p': add(c, k, 'SUP1:' + k, 'stored', 'Coefficients (population-average)', {'term': p[1]}, 'p', 'probability_log10')
                else: add(c, k, ref + k, 'stored', 'Coefficients (population-average)', {'term': p[1]}, p[2], 'numeric')
            elif p[0] == 'term':
                if p[2] == 'log10_p': add(c, k, 'SUP1:' + k, 'stored', 'Term tests (robust Wald)', {'term': p[1]}, 'p', 'probability_log10')
                else: add(c, k, 'SUP1:' + k, 'stored', 'Term tests (robust Wald)', {'term': p[1]}, p[2], num)
            elif p[0] == 'fit':
                ref = 'R1:' if p[1] in ('QIC', 'scale') else 'SUP1:'
                add(c, k, ref + k, 'stored', 'Model fit', {}, p[1], num)
    # Archived Permanent Fixtures keys newly bound to application fields (W0.02); the 25 frozen anchors stay as they are.
    PF = 'PF019_031/evidence/expected.csv'
    add('ATA-002', 'pf.PF026.paired.dz.g.1', f'PF:{PF}:PF026,paired.dz.g.1', 'stored', 'Effect size', {'measure': "Cohen's d_z"}, 'estimate', 'numeric')
    for i, col in ((1, 'ci_low'), (2, 'ci_high')):
        add('ATA-002', f'pf.PF026.paired.delta.ci.{i}', f'PF:{PF}:PF026,paired.delta.ci.{i}', 'stored', 'Effect size', {'measure': "Cohen's d_z"}, col, 'numeric',
            'W0-Q01: accepted reference (noncentral t)')
    add('ATA-003', 'pf.PF026.anova.effects.1', f'PF:{PF}:PF026,anova.effects.1', 'stored', 'ANOVA table', {'effect': 'Group'}, 'partial_eta2', 'numeric')
    for i, t in enumerate(T6[:1] + ['Stress', 'age10'], 1):
        add('ATA-005', f'pf.PF024.binary.se.{i}', f'PF:{PF}:PF024,binary.se.{i}', 'stored', 'Coefficients', {'term': t}, 'se', 'numeric')
    add('ATA-005', 'pf.PF024.binary.ic.2', f'PF:{PF}:PF024,binary.ic.2', 'stored', 'Model fit', {}, 'AIC', 'numeric')
    add('ATA-005', 'pf.PF024.binary.ic.3', f'PF:{PF}:PF024,binary.ic.3', 'stored', 'Model fit', {}, 'BIC', 'numeric')
    # Exact configuration facts read from the result (not numeric references)
    add('ATA-001', 'order.descriptives', 'EXACT:["Control","Simulation"]', 'stored', 'Group descriptives', {}, 'group', 'exact_list', 'group order = analysed factor order; difference = first minus second')
    add('ATA-003', 'order.pairs', 'EXACT:["Control - Education","Control - Simulation","Education - Simulation"]', 'stored', 'Pairwise comparisons: Group', {}, 'contrast', 'exact_list', 'emmeans orientation earlier minus later level')
    add('ATA-006', 'fit.method', 'EXACT:"ML"', 'stored', 'Model fit', {}, 'method', 'exact_value', 'ML, not REML')
    add('ATA-006', 'fit.singular', 'EXACT:false', 'stored', 'Model fit', {}, 'singular', 'exact_value')
    add('ATA-005', 'pred.grid_rows', 'EXACT:6', 'stored', 'Predicted probabilities', {}, '', 'row_count', '6 displayed rows of a 100-point grid (rows 1, 21, 41, 60, 80, 100)')
    add('ATA-006', 'traj.grid_rows', 'EXACT:50', 'stored', 'Population-level trajectory', {}, '', 'row_count', '50-point time grid, Stress at its mean')
    add('ATA-006', 'fit.diagnostics', 'EXACT:"clean"', 'stored', 'Model fit', {}, 'diagnostics', 'exact_value')
    add('ATA-006', 'fit.optimizer', 'EXACT:"nlminb"', 'stored', 'Model fit', {}, 'optimizer', 'exact_value', 'first optimizer of the application ladder succeeded')
    add('ATA-006', 'fit.apVar', 'EXACT:"positive definite"', 'stored', 'Model fit', {}, 'apVar', 'exact_value')
    add('ATA-006', 'fit.clusters', 'EXACT:null', 'stored', 'Model fit', {}, 'clusters', 'exact_value', 'no cluster level above participant')
    add('ATA-006', 're.estimated', 'EXACT:["estimated","estimated"]', 'stored', 'Random effects (variance components)', {}, 'estimated', 'exact_list')
    add('ATA-006', 're.with', 'EXACT:["",""]', 'stored', 'Random effects (variance components)', {}, 'with', 'exact_list')
    add('ATA-006', 'optimizer.status', 'EXACT:["fitted"]', 'stored', 'Optimizer attempts', {}, 'status', 'exact_list')
    add('ATA-006', 'optimizer.error', 'EXACT:[""]', 'stored', 'Optimizer attempts', {}, 'error', 'exact_list')
    add('ATA-006', 'optimizer.warnings', 'EXACT:[""]', 'stored', 'Optimizer attempts', {}, 'warnings', 'exact_list')
    basis = ['at an observed time point'] + ['model-based (no observed outcomes at this time)'] * 48 + ['at an observed time point']
    add('ATA-006', 'traj.basis', 'EXACT:' + json.dumps(basis), 'stored', 'Population-level trajectory', {}, 'basis', 'exact_list',
        'grid step 4/49: only Time 0 and 4 coincide with observed occasions')
    add('ATA-008', 'corr.structure', 'EXACT:["Independence"]', 'stored', 'Working correlation', {}, 'structure', 'exact_list')
    add('ATA-008', 'corr.parameter', 'EXACT:[null]', 'stored', 'Working correlation', {}, 'parameter', 'exact_list')
    add('ATA-008', 'corr.estimate', 'EXACT:[null]', 'stored', 'Working correlation', {}, 'estimate', 'exact_list')
    for col, v in (('time', ['0', '1', '2', '3', '4']), ('records', [288] * 5), ('observed', [288] * 5), ('missing', [0] * 5), ('percent_missing', [0] * 5)):
        add('ATA-008', f'avail.{col}', 'EXACT:' + json.dumps(v), 'stored', 'Outcome availability by time point', {}, col, 'exact_list')
    add('ATA-002', 'effect.ci_method', 'EXACT:["noncentral t"]', 'stored', 'Effect size', {}, 'ci_method', 'exact_list', 'W0-Q01: CI method labelled')
    add('ATA-007', 'mean.deff_reference', 'EXACT:["SRS with replacement"]', 'stored', 'Weighted means', {}, 'deff_reference', 'exact_list', 'W0-Q03: design-effect reference labelled')
    INV = {'ATA-001': ["Welch t-test", "Group descriptives", "Effect size", "Levene's test (median-centred)"],
           'ATA-002': ["Paired-samples t-test", "Effect size", "Assumption check"],
           'ATA-003': ["ANOVA table", "Estimated marginal means: Group", "Pairwise comparisons: Group", "Levene's test (median-centred, across cells)"],
           'ATA-004': ["Pearson correlation"],
           'ATA-005': ["Coefficients", "Model fit", "Term tests (likelihood-ratio)", "Predicted probabilities"],
           'ATA-006': ["Fixed effects", "Fixed-effect term tests", "Random effects (variance components)", "Model fit", "Grouping levels",
                       "Optimizer attempts", "Residual autocorrelation by lag", "Outcome availability by time point", "Population-level trajectory"],
           'ATA-007': ["Survey design", "Weighted means"],
           'ATA-008': ["Coefficients (population-average)", "Term tests (robust Wald)", "Working correlation", "Model fit", "Outcome availability by time point"]}
    for c, names in INV.items():   # FABLE-W0-02-04: an extra, missing or reordered table is a failure, not ignored
        add(c, 'tables.inventory', 'EXACT:' + json.dumps(names), 'stored', '*', {}, '', 'table_inventory')
    for c in ('ATA-006', 'ATA-008'):
        add(c, 'values.fit_check', 'EXACT:"fitted model = requested specification"', 'stored', 'values', {}, 'fit_check', 'values_exact')
    for c in ('ATA-006', 'ATA-007', 'ATA-008'):
        add(c, 'values.n_excluded', 'EXACT:0', 'stored', 'values', {}, 'n_excluded', 'values_exact')
    # FABLE-W0-03-02: accepted PF025 GEE independence keys (same configuration: OLS + participant sandwich; the scale
    # does not enter) bound to the native fit. PF025's QIC uses Pan's scaled convention and is NOT bound to geepack's QIC.
    for i, t in enumerate(T6, 1):
        add('ATA-008', f'pf.PF025.gee.independence.coef.{i}', f'PF:{PF}:PF025,gee.independence.coef.{i}', 'native', 'coef', {'row': t}, '', 'numeric')
    for k in range(9):
        i, j = k % 3, k // 3          # R vec(): column-major
        add('ATA-008', f'pf.PF025.gee.independence.robust.{k + 1}', f'PF:{PF}:PF025,gee.independence.robust.{k + 1}', 'native', 'covariance', {'row': T6[i], 'col': T6[j]}, '', 'numeric')
    out = HERE / 'ATA_Contract_v1.csv'
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    ids = [(r['case_id'], r['check_id']) for r in rows]
    assert len(ids) == len(set(ids)), 'duplicate check id'
    print(out, len(rows), 'checks')
    oos = [('ATA-006', 'Residual autocorrelation by lag', '*', 'application-defined diagnostic of normalized residuals (successive rows / occasion gaps); not an inference quantity of the W0.02 contract, no approved definition to bind an independent oracle to; covered by the inherited suite')]
    with open(HERE / 'out_of_scope.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['case_id', 'table', 'column', 'reason']); w.writerows(oos)


if __name__ == '__main__':
    main()
