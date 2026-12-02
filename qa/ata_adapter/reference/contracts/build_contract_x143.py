"""Build ATA_Contract_v1_4_3.csv: the GLM checks of ATA-CONTRACT-1.4.3 (integrator decision on ATA-X14-F04).

Revision 1.4.3 = 1.3 + 1.4 + 1.4.1 unchanged + THIS file IN PLACE OF ATA_Contract_v1_4_2.csv (which stays byte-identical
and is still used to replay adapter-0.4.2 archives). Same 147 dual-leg keys of ATA-110 / ATA-111, same surfaces and
selectors as 1.4.2, oracle `X143:` = ../x14/ATA_X143_glm_expected.csv: values verbatim from the frozen 1.4 reference;
the SE / statistic / p / log10 p / CI / covariance keys that the declared convergence criterion moves carry a tolerance
derived from it (derive_x143_glm_tolerance.R -> x143_glm_declared_spread.csv -> build_x143.py, safety factor 10); every
other key keeps its 1.4.2 class.

  python build_contract_x143.py   (writes ATA_Contract_v1_4_3.csv next to this file)
"""
import csv, json
from pathlib import Path

from build_contract_x142 import surface

HERE = Path(__file__).resolve().parent


def main():
    rows = []
    with open(HERE.parent / 'x14/ATA_X143_glm_expected.csv', newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            # the policy follows the key (a p stays a p whatever its tolerance class), the 1.4.2 rule otherwise
            klass = 'GLM14_P' if r['key'].rsplit('.', 1)[1] == 'p' else r['class']
            table, sel, col, pol = surface(r['case_id'], r['key'], klass)
            rows.append(dict(case_id=r['case_id'], check_id='glm143.' + r['key'], oracle='X143:' + r['key'], surface='stored',
                             table=table, selector=json.dumps(sel, sort_keys=True), column=col, policy=pol,
                             estimand_status='APPROVED', note='dual-leg reference; tolerance of the declared control (1.4.3)'))
    with open(HERE / 'ATA_Contract_v1_4_3.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    ids = [(r['case_id'], r['check_id']) for r in rows]
    assert len(ids) == len(set(ids)), 'duplicate check id'
    print(len(rows), 'checks', {k: sum(r['case_id'] == k for r in rows) for k in sorted({r['case_id'] for r in rows})})


if __name__ == '__main__':
    main()
