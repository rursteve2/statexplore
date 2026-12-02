"""Build ATA_X142_glm_expected.csv: the dual-leg GLM reference keys of ATA-110 / ATA-111 under the ATA-CONTRACT-1.4.2
tolerance classes (classes_x14.klass_142, AUD21-05). The expected VALUES are copied verbatim from the frozen
ATA_X14_expected.csv (both legs agreed within their class when it was built; nothing is recomputed and nothing comes
from the application); only the class / tolerance of the p tails changes (GLM14 1e-9 + 1e-7|e| -> GLM14_P log-p rule).
The B-01 assessment keys are bound by 1.4 already and are not repeated.

  python build_x142.py   (writes ATA_X142_glm_expected.csv next to this file)
"""
import csv
from pathlib import Path

import classes_x14 as cx

HERE = Path(__file__).resolve().parent


def main():
    out = []
    with open(HERE / 'ATA_X14_expected.csv', newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['case_id'] not in ('ATA-110', 'ATA-111') or r['key'].startswith('assess.'):
                continue
            k = cx.klass_142(r['case_id'], r['key'])
            assert (k == 'GLM14_P') or k == r['class'], (r['key'], k, r['class'])   # only the p tails change class
            if k == 'GLM14_P':
                a, rt = cx.glm_p_tolerance(float(r['expected']))
            else:
                a, rt = float(r['abs_tol']), float(r['rel_tol'])
            out.append({'case_id': r['case_id'], 'key': r['key'], 'expected': r['expected'], 'abs_tol': repr(a),
                        'rel_tol': repr(rt), 'class': k, 'oracle': r['oracle']})
    with open(HERE / 'ATA_X142_glm_expected.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator='\n'); w.writeheader(); w.writerows(out)
    print(len(out), 'keys', sum(r['class'] == 'GLM14_P' for r in out), 'GLM14_P')


if __name__ == '__main__':
    main()
