"""Build ATA_Contract_v1_4_2.csv: the ADDITIVE checks of ATA-CONTRACT-1.4.2 (ALPHA3-AUD21-05, integrator decision).
1.3, 1.4 and 1.4.1 files are NOT touched; revision 1.4.2 = all of them unchanged + this file.

ATA-110 (Poisson with exposure) and ATA-111 (Gamma) were bound in 1.4 to the archived PF009 keys only (the archive's
own tolerances: covariances abs 1e-7, coefficient p relative 2e-5). 1.4.2 binds IN ADDITION every dual-leg reference key
of the two fits (oracle `X142:` = ../x14/ATA_X142_glm_expected.csv, values verbatim from the frozen 1.4 reference, GLM p
tails under the log-p rule, build_x142.py): coefficients (B, SE, statistic, p, log10 p, CI, ratio and its CI), the full
coefficient covariance, the fit table and the nested term test of the interaction. Same surfaces and policies as 1.4.

  python build_contract_x142.py   (writes ATA_Contract_v1_4_2.csv next to this file)
"""
import csv, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TERMS = ['(Intercept)', 'Intervention', 'Workload', 'Intervention:Workload']
TERM_TABLE = {'ATA-110': 'Term tests (likelihood-ratio)', 'ATA-111': 'Term tests (deviance F)'}
RATIO = {'ATA-110': 'rate_ratio', 'ATA-111': 'mean_ratio'}   # exposure offset -> rate ratio; Gamma -> mean ratio


def surface(case, key, klass):
    """(table, selector, column, policy) of one reference key on the stored result."""
    head, rest = key.split('.', 1)
    pol = 'probability' if klass == 'GLM14_P' else 'exact' if klass == 'EXACT' else 'numeric'
    if head == 'coef':
        term, col = rest.rsplit('.', 1)
        return 'Coefficients', {'term': term}, RATIO[case] if col == 'ratio' else col, pol
    if head == 'vcov':
        a, b = next((a, b) for a in TERMS for b in TERMS if rest == f'{a}.{b}')
        return 'Coefficient covariance', {'row': a, 'col': b}, 'covariance', pol
    if head == 'fit':
        return 'Model fit', {}, rest, 'boolean' if rest == 'converged' else pol
    if head == 'term':
        term, col = rest.rsplit('.', 1)
        return TERM_TABLE[case], {'term': term}, col, pol
    raise ValueError(key)


def main():
    rows = []
    with open(HERE.parent / 'x14/ATA_X142_glm_expected.csv', newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            table, sel, col, pol = surface(r['case_id'], r['key'], r['class'])
            rows.append(dict(case_id=r['case_id'], check_id='glm142.' + r['key'], oracle='X142:' + r['key'], surface='stored',
                             table=table, selector=json.dumps(sel, sort_keys=True), column=col, policy=pol,
                             estimand_status='APPROVED', note='dual-leg score-root reference (1.4.2), in addition to PF009'))
    with open(HERE / 'ATA_Contract_v1_4_2.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    ids = [(r['case_id'], r['check_id']) for r in rows]
    assert len(ids) == len(set(ids)), 'duplicate check id'
    print(len(rows), 'checks', {k: sum(r['case_id'] == k for r in rows) for k in sorted({r['case_id'] for r in rows})})


if __name__ == '__main__':
    main()
