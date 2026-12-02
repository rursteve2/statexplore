"""Build ATA_X143_glm_expected.csv: the ATA-110 / ATA-111 GLM keys of ATA-CONTRACT-1.4.3 with tolerances DERIVED from the
declared convergence criterion (integrator decision on ATA-X14-F04), and x143_tolerance_vs_pf009.csv.

Inputs (no application code or output):
  ATA_X142_glm_expected.csv       the 1.4.2 keys: values verbatim from the frozen 1.4 dual-leg reference, 1.4.2 classes
  x143_glm_declared_spread.csv    derive_x143_glm_tolerance.R: per key, the largest distance between the declared
                                  stopping point (glm.control(epsilon = 1e-11, maxit = 200), 7 plausible starts + one
                                  extra iteration) and the score root, on the exact datasets of the two cases

Rule (fixed before any comparison with application output; SAFETY = 10):
  keys of the families the stopping point moves -- SE, z / t, p, log10 p, CI limits, ratio CI limits, covariance --
  get class GLM_DECL: abs 0, rel = SAFETY x max_rel_dev(key), UNLESS the 1.4.2 tolerance at that key is already at least
  as wide (then the 1.4.2 class is kept); every other key (B, ratio, deviance, fit table, term statistic) keeps its 1.4.2
  class. Values are never changed.

  python build_x143.py <StatExplore_Permanent_Fixtures_v0.16.0.zip>
"""
import csv, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'contracts'))
SAFETY = 10.0
DECL_TAILS = ('se', 'z', 't', 'p', 'log10_p', 'ci_low', 'ci_high', 'ratio_ci_low', 'ratio_ci_high')


def moved_by_stopping_point(key):
    return key.startswith('vcov.') or (key.startswith('coef.') and key.rsplit('.', 1)[1] in DECL_TAILS) or \
        (key.startswith('term.') and key.rsplit('.', 1)[1] in ('p', 'log10_p'))


def allowed(e, a, r):
    return float(a) + float(r) * abs(float(e))


def main(fixtures):
    spread = {(r['case_id'], r['key']): r for r in csv.DictReader(open(HERE / 'x143_glm_declared_spread.csv', encoding='utf-8'))}
    out = []
    for r in csv.DictReader(open(HERE / 'ATA_X142_glm_expected.csv', encoding='utf-8')):
        row = dict(r)
        sp = spread.get((r['case_id'], r['key']))
        if moved_by_stopping_point(r['key']):
            assert sp is not None, r['key']
            assert abs(float(sp['score_root']) - float(r['expected'])) <= allowed(r['expected'], r['abs_tol'], r['rel_tol']), r['key']
            rel = SAFETY * float(sp['max_rel_dev'])
            if rel * abs(float(r['expected'])) > allowed(r['expected'], r['abs_tol'], r['rel_tol']):
                row.update(abs_tol=repr(0.0), rel_tol=repr(rel), **{'class': 'GLM_DECL'})
        row['derivation'] = (f"declared spread rel {float(sp['max_rel_dev']):.3g} ({sp['worst_run']}) x {SAFETY:g}" if sp else 'not moved')
        out.append(row)
    with open(HERE / 'ATA_X143_glm_expected.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator='\n'); w.writeheader(); w.writerows(out)
    # where the archived PF009 key binds the same quantity: its allowed error against the 1.4.3 one
    import build_contract_x14 as bc
    cmp = []
    by_key = {(r['case_id'], r['key']): r for r in out}
    with zipfile.ZipFile(fixtures) as z:
        for oracle, (case, key) in bc.pf_bindings():
            if case not in ('ATA-110', 'ATA-111') or (case, key) not in by_key:
                continue
            e, at, rt = bc.pf_value(z, oracle); x = by_key[case, key]
            pf, new = allowed(e, at, rt), allowed(x['expected'], x['abs_tol'], x['rel_tol'])
            cmp.append({'case_id': case, 'key': key, 'pf009_oracle': oracle, 'pf009_allowed': repr(pf),
                        'x143_allowed': repr(new), 'pf009_over_x143': f'{pf / new:.3g}' if new else 'inf', 'x143_class': x['class']})
    with open(HERE / 'x143_tolerance_vs_pf009.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(cmp[0]), lineterminator='\n'); w.writeheader(); w.writerows(cmp)
    n = sum(r['class'] == 'GLM_DECL' for r in out)
    print(len(out), 'keys,', n, 'GLM_DECL;', len(cmp), 'PF009-bound keys compared;',
          sum(float(c['pf009_over_x143']) > 1 for c in cmp if c['pf009_over_x143'] != 'inf'), 'where PF009 allows more')


if __name__ == '__main__':
    main(sys.argv[1])
