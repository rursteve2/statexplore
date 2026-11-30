"""PF034C-R1 additive reference package (W0.03). Writes MANIFEST.json, PF034C-R1_keys.csv and KEY_MAPPING.csv.

PF034C (Permanent Fixtures v0.16.0, fixed scale = 1) is preserved unchanged and stays UNSCORED for ATA-008, whose
application configuration is geepack's default ESTIMATED scale. PF034C-R1 is a separate, additive reference for that
configuration, computed by the two independent legs of ATA-SUP-1 (direct geepack script + NumPy matrix algebra). Status:
PROPOSED, NOT ADOPTED. Adoption needs Fable review, external independent verification and explicit owner adoption.

  python build_r1.py <pinned fixture zip>
"""
import csv, hashlib, io, json, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE.parent
SUP = REF / 'sup1'
MEMBER = 'StatExplore_Permanent_Fixtures_v0.16.0/PF019_031/datasets/SX004_Clustered_Longitudinal.csv'
PF034C_PLAN = 'StatExplore_Permanent_Fixtures_v0.16.0/PF034C/reference/case_plan.csv'
T = ['(Intercept)', 'Time', 'Stress']


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main(fixtures):
    sup = {r['key']: r for r in csv.DictReader(open(SUP / 'ATA_SUP1_expected.csv', newline='', encoding='utf-8')) if r['case_id'] == 'ATA-008'}
    keys = ([f'r1.coef.{t}' for t in T] + [f'r1.robust.{a}.{b}' for a in T for b in T] + [f'r1.naive.{a}.{b}' for a in T for b in T]
            + ['r1.QIC', 'r1.QICu', 'r1.Quasi Lik', 'r1.CIC', 'r1.scale']
            + [f'coef.{t}.estimate' for t in T] + [f'coef.{t}.robust_se' for t in T] + ['fit.QIC', 'fit.scale'])
    assert len(keys) == 34 and len(set(keys)) == 34 and all(k in sup for k in keys)
    surface = lambda k: 'native fit object (capture.json)' if k.startswith('r1.') else 'stored result table'
    with open(HERE / 'PF034C-R1_keys.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['key', 'expected', 'abs_tol', 'rel_tol', 'tolerance_class', 'surface'])
        for k in keys:
            r = sup[k]; w.writerow([k, r['expected'], r['abs_tol'], r['rel_tol'], r['class'], surface(k)])
    with zipfile.ZipFile(fixtures) as z:
        data = z.read(MEMBER)
        plan = z.read(PF034C_PLAN)
    old = [r for r in csv.DictReader(open(REF / 'Pilot_Reference_Keys.csv', newline='', encoding='utf-8')) if r['case_id'] == 'ATA-008']
    assert len(old) == 30
    repl = {'coef': 'r1.coef.*', 'robust_covariance': 'r1.robust.*', 'independence_naive_covariance': 'r1.naive.*',
            'QIC': 'r1.QIC / r1.QICu / r1.Quasi Lik / r1.CIC', 'initialized_scale': 'r1.scale (estimated, not initialized)',
            'score_zero': 'none (estimating equation solved exactly: identity link + independence = OLS; native geese$error = 0 asserted)'}
    with open(HERE / 'KEY_MAPPING.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['pf034c_key', 'status_for_ATA-008', 'replacement_in_PF034C-R1', 'reason'])
        for r in old:
            k = r['reference_key']; fam = k.rsplit('.', 1)[0]
            reason = ('fixed scale = 1 changes the naive covariance, QIC/CIC and the scale itself: a different estimand from the application default (estimated scale)'
                      if fam in ('independence_naive_covariance', 'QIC', 'initialized_scale') else
                      'value would coincide (OLS solution does not depend on the scale) but PF034C binds it to the fixed-scale configuration and its control (epsilon 1e-9, maxit 100); kept with its configuration')
            w.writerow([k, 'PRESERVED_UNSCORED', repl[fam], reason])
    scripts = {p.name: sha(p.read_bytes()) for p in (SUP / 'generate_sup1.R', SUP / 'verify_sup1.py', SUP / 'classes.py', SUP / 'tolerances.csv', SUP / 'sup1_R_output.csv', SUP / 'ATA_SUP1_expected.csv')}
    man = {
        'reference': 'PF034C-R1', 'version': '1', 'date': '2026-11-29', 'status': 'PROPOSED_NOT_ADOPTED',
        'additive_to': 'PF034C (Permanent Fixtures v0.16.0, ' + PF034C_PLAN + ', sha256 ' + sha(plan) + '); PF034C unchanged and unscored for ATA-008',
        'case': 'ATA-008', 'estimand': 'geepack::geeglm(Outcome ~ Time + Stress, id = ParticipantID, waves = Time + 1, family = gaussian(identity), corstr = "independence"), DEFAULT estimated scale (scale.fix = FALSE), geepack default control',
        'input': {'fixture_archive_sha256': '959c42ccf0aa6f5a837a18189d80f79391d6a2a86873e6d073dfdd9659db60f7', 'member': MEMBER, 'member_sha256': sha(data),
                  'rows': 1440, 'clusters': 288, 'order': 'ParticipantID, Time'},
        'conventions': {'beta': 'OLS of Outcome on (1, Time, Stress)', 'robust': '(X\'X)^-1 (sum_i U_i U_i\') (X\'X)^-1, U_i = X_i\' e_i per participant',
                        'scale': 'sum(e^2) / N (geepack Gaussian moment estimator; N = 1440, no df correction)', 'naive': 'scale * (X\'X)^-1',
                        'QIC': 'geepack convention: QL = -sum(e^2)/2, CIC = trace((X\'X/scale) V), QIC = -2 QL + 2 CIC, QICu = -2 QL + 2p (differs from the scaled QL of Pan 2001)'},
        'legs': {'leg1': 'generate_sup1.R section ATA-008 (direct geepack 1.3.13 on the canonical CSV; no application code)',
                 'leg2': 'verify_sup1.py section ATA-008 (NumPy: exact solve, sandwich, scale, QIC family)',
                 'agreement': 'all 34 keys within their class tolerance; observed leg disagreement <= 6e-14 relative (logs/sup1_verify_final_r11.txt)'},
        'runtime': {'R': '4.6.2 (accepted alpha.2 portable)', 'geepack': '1.3.13', 'python': '3.11.1', 'numpy': '2.4.6', 'scipy': '1.17.1'},
        'keys': 34, 'key_file_sha256': sha((HERE / 'PF034C-R1_keys.csv').read_bytes()), 'mapping_file_sha256': sha((HERE / 'KEY_MAPPING.csv').read_bytes()),
        'tolerances': 'provisional classes GEE_COEF (2e-9 + 2e-6|e|), GEE_COV (2e-7 + 2e-5|e|), GEE_QIC (2e-6 + 2e-5|e|); frozen before scoring; to be confirmed by the reviewers',
        'script_sha256': scripts,
        'review': {'fable': 'PENDING', 'external_independent': 'PENDING', 'owner_adoption': 'PENDING'},
    }
    (HERE / 'MANIFEST.json').write_text(json.dumps(man, indent=2) + '\n', encoding='utf-8')
    print('PF034C-R1 package written:', len(keys), 'keys,', len(old), 'PF034C keys preserved unscored')


if __name__ == '__main__':
    main(sys.argv[1])
