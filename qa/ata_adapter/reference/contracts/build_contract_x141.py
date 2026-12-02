"""Build ATA_Contract_v1_4_1.csv: the ADDITIVE checks of ATA-CONTRACT-1.4.1 (integrator decisions after the ATA-X14
corrections). ATA_Contract_v1.csv (1.3) and ATA_Contract_v1_4.csv (1.4) are NOT touched; revision 1.4.1 = both of them
unchanged + this file. Archives of adapter 0.4.0 (ATA-CONTRACT-1.4) are replayed by the reviewer's --legacy mode with the
1.4 rows only.

New rows (same columns, surfaces and policies as 1.4, plus):
  surface  typed        table = a dotted path into the typed record (hypotheses, estimand, fit, estimate.intervals,
                        bootstrap, sample); a list is selected by the selector, a dict needs the empty selector
           table_notes  the notes of the stored result table named in `table` (result.json); A3: the displayed page text
                        of that table (between its title and the next table's title)
  policy   contains_text  the selected text contains the EXACT oracle string

Oracles (never application output):
  ATA-108 / ATA-109 typed records: X14:<key> of the frozen dual-leg 1.4 reference (ATA_X14_expected.csv: R direct and
  NumPy / statsmodels HC3; R and an independent R-RNG reimplementation for the bootstrap), the same keys the stored
  tables are already checked against.
  ATA-102 note: the text R's emmeans writes for this fit (the 0.4.0 evidence's own R stderr, r_log.json of ATA-102:
  "NOTE: Results may be misleading due to involvement in interactions", once per main-effect marginal-means table).

  python build_contract_x141.py   (writes ATA_Contract_v1_4_1.csv next to this file)
"""
import csv, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = []
EMM_NOTE = 'NOTE: Results may be misleading due to involvement in interactions'


def add(case, check, oracle, surface, table, selector, column, policy, note=''):
    rows.append(dict(case_id=case, check_id=check, oracle=oracle, surface=surface, table=table,
                     selector=json.dumps(selector, sort_keys=True), column=column, policy=policy,
                     estimand_status='APPROVED', note=note))


def typed(case, check, key, table, selector, column, policy='numeric'):
    add(case, 'typed.' + check, 'X14:' + key, 'typed', table, selector, column, policy)


def typed_exact(case, check, value, table, selector, column):
    add(case, 'typed.' + check, 'EXACT:' + json.dumps(value), 'typed', table, selector, column, 'exact_cell')


def main():
    # ATA-108 lm_robust (C13), HC3: typed hypotheses, estimand, fit
    c = 'ATA-108'
    add(c, 'typed.record', 'EXACT:"ok"', 'typed', 'record', {}, 'record', 'typed_record',
        note='the application derives the typed record of this result without error (adapter added in 1.4.1)')
    for t in ('(Intercept)', 'Stress'):
        sel = {'key': 'coef:' + t}
        for col, key, pol in (('estimate', 'estimate', 'numeric'), ('se', 'robust_se', 'numeric'),
                              ('classical_se', 'classical_se', 'numeric'), ('statistic.value', 't', 'numeric'),
                              ('distribution.df', 'df', 'exact'), ('p_raw', 'p', 'probability'),
                              ('log10_p.value', 'log10_p', 'numeric'), ('ci.low', 'ci_low', 'numeric'),
                              ('ci.high', 'ci_high', 'numeric')):
            typed(c, f'coef.{t}.{key}', f'coef.{t}.{key}', 'hypotheses', sel, col, pol)
    typed_exact(c, 'estimand.covariance', 'HC3', 'estimand', {}, 'covariance')
    for a in ('(Intercept)', 'Stress'):
        for b in ('(Intercept)', 'Stress'):
            typed(c, f'vcov.{a}.{b}', f'vcov.{a}.{b}', 'fit', {}, f'covariance.matrix.{a}.{b}')
    typed(c, 'fit.df_residual', 'fit.df_residual', 'fit', {}, 'residual_df', 'exact')
    typed(c, 'fit.R2', 'fit.R2', 'fit', {}, 'metrics.R2')
    typed(c, 'fit.n', 'fit.n', 'sample', {}, 'n_used', 'exact')
    # ATA-109 boot_paired (C14), B = 2000, seed 20261202: typed estimate, intervals, protocol, BCa parameters
    c = 'ATA-109'
    add(c, 'typed.record', 'EXACT:"ok"', 'typed', 'record', {}, 'record', 'typed_record',
        note='the application derives the typed record of this result without error (adapter added in 1.4.1)')
    typed(c, 'estimate', 'boot.estimate', 'estimate', {}, 'value')
    for m in ('percentile', 'basic', 'BCa'):
        typed(c, f'ci.{m}.ci_low', f'ci.{m}.ci_low', 'estimate.intervals', {'method': m}, 'low')
        typed(c, f'ci.{m}.ci_high', f'ci.{m}.ci_high', 'estimate.intervals', {'method': m}, 'high')
        typed_exact(c, f'ci.{m}.status', 'ok', 'estimate.intervals', {'method': m}, 'status')
    for k in ('z0', 'acceleration', 'adjusted_level_low', 'adjusted_level_high'):
        typed(c, f'bca.{k}', f'bca.{k}', 'bootstrap', {}, f'bca.{k}')
    for k in ('bootstrap_mean', 'bootstrap_se', 'bias'):
        typed(c, f'settings.{k}', f'settings.{k}', 'bootstrap', {}, k)
    for k in ('draws_requested', 'draws_successful', 'draws_failed', 'seed'):
        typed(c, f'settings.{k}', f'settings.{k}', 'bootstrap', {}, k, 'exact')
    typed_exact(c, 'settings.rng', 'Mersenne-Twister / Inversion / Rejection', 'bootstrap', {}, 'rng')
    typed(c, 'sample.n', 'sample.n', 'sample', {}, 'n_used', 'exact')
    # ATA-102: R's emmeans note is shown with each main-effect marginal-means table (W1.07: every native note shown)
    for f in ('A', 'B'):
        add('ATA-102', f'notes.emm_{f}.emmeans_interaction_note', 'EXACT:' + json.dumps(EMM_NOTE), 'table_notes',
            f'Estimated marginal means: {f}', {}, 'notes', 'contains_text',
            note='emmeans note for this fit (R stderr in the 0.4.0 evidence); A3: shown under that table')
    with open(HERE / 'ATA_Contract_v1_4_1.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    ids = [(r['case_id'], r['check_id']) for r in rows]
    assert len(ids) == len(set(ids)), 'duplicate check id'
    print(len(rows), 'checks', {k: sum(r['case_id'] == k for r in rows) for k in sorted({r['case_id'] for r in rows})})


if __name__ == '__main__':
    main()
