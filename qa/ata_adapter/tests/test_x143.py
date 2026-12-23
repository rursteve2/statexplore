"""Adapter 0.4.3 / ATA-CONTRACT-1.4.3 (integrator decision on ATA-X14-F04): the ATA-110 / ATA-111 GLM keys with the
tolerance of the DECLARED convergence criterion (native R glm(), epsilon 1e-11, maxit 200), derived in R from the exact
datasets (reference/x14/derive_x143_glm_tolerance.R -> x143_glm_declared_spread.csv -> build_x143.py, safety factor 10).

Unit part: 1.4.2 file byte-identical to what adapter 0.4.2 recorded; 1.4.3 replaces it within its revision; values
verbatim; only keys the stopping point moves get GLM_DECL, each = 10 x its measured spread; a value off by 10 x the bound
FAILS for every GLM_DECL key, and so does the earlier p x 10 mutant.
Archive part (skipped without): ATA_LEGACY42_ZIPS (adapter-0.4.2 archives pinned in review.LEGACY_ARCHIVES), ATA_FIXTURES_ZIP.
"""
import csv, hashlib, json, os, sys, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter, review, x14  # noqa: E402
from test_x14 import expected_refs, synthetic  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG42 = [p for p in os.environ.get('ATA_LEGACY42_ZIPS', '').split(os.pathsep) if p]
X14DIR = ROOT / 'reference/x14'
# contract_x142_sha256 recorded by the adapter-0.4.2 run 053776d7: the 1.4.2 file must never change
SHA142 = '5fbaf59c5a2bf49550e8a5c4f1d4b3f132c13960fd4250bca91f6b9757226495'
MOVED = ('se', 'z', 't', 'p', 'log10_p', 'ci_low', 'ci_high', 'ratio_ci_low', 'ratio_ci_high')


def rows(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def moved(key):
    return key.startswith('vcov.') or (key.startswith('coef.') and key.rsplit('.', 1)[1] in MOVED) or \
        (key.startswith('term.') and key.rsplit('.', 1)[1] in ('p', 'log10_p'))


class Revision143(unittest.TestCase):
    def test_versions_files_and_revisions(self):
        self.assertEqual((adapter.ADAPTER_VERSION, x14.VERSION), ('0.11.3', 'ATA-CONTRACT-1.4.3'))   # 0.4.4 / 0.4.5 keep the 1.4.3 contract; 0.5.0 / 0.6.0 / 0.7.0 / 0.8.0 add 1.5.0 / 1.6.0 / 1.7.0 / 1.8.0 on top (unchanged 1.4.3 rows); 0.9.0 keeps 1.8.0
        self.assertEqual(hashlib.sha256(x14.CONTRACT_142.read_bytes()).hexdigest(), SHA142)   # byte-identical
        self.assertEqual(set(x14.FILES) - set(x14.FILES_141), {'contract_x143_sha256', 'x143_expected_sha256'})
        r = rows(x14.CONTRACT) + rows(x14.CONTRACT_141) + rows(x14.CONTRACT_143)
        self.assertEqual(x14.load_contract(), r)                                  # 1.4.3 replaces the 1.4.2 file
        r142 = rows(x14.CONTRACT_142); r143 = rows(x14.CONTRACT_143)
        strip = lambda rr: [(x['case_id'], x['table'], x['selector'], x['column']) for x in rr]
        self.assertEqual(strip(r142), strip(r143))                              # the same 147 keys and surfaces

    def test_values_verbatim_and_only_moved_keys_get_the_declared_tolerance(self):
        x142 = {(r['case_id'], r['key']): r for r in rows(x14.EXPECTED_142)}
        spread = {(r['case_id'], r['key']): r for r in rows(X14DIR / 'x143_glm_declared_spread.csv')}
        n = 0
        for r in rows(x14.EXPECTED_143):
            o = x142[r['case_id'], r['key']]
            self.assertEqual(r['expected'], o['expected'], r['key'])
            if r['class'] == 'GLM_DECL':
                n += 1
                self.assertTrue(moved(r['key']), r['key'])
                self.assertEqual((float(r['abs_tol']), float(r['rel_tol'])), (0.0, 10 * float(spread[r['case_id'], r['key']]['max_rel_dev'])))
                self.assertGreater(float(r['rel_tol']) * abs(float(r['expected'])), float(o['abs_tol']) + float(o['rel_tol']) * abs(float(o['expected'])))
            else:
                self.assertEqual((r['class'], r['abs_tol'], r['rel_tol']), (o['class'], o['abs_tol'], o['rel_tol']), r['key'])
        self.assertEqual(n, 30)
        self.assertTrue(all(s['all_converged'] == 'TRUE' and int(s['runs']) == 8 for s in spread.values()))

    def test_ten_times_the_bound_fails_every_declared_key(self):
        ref = expected_refs()
        for case in ('ATA-110', 'ATA-111'):
            res, extra = synthetic(case, ref)
            bad = {r['check_id']: r['verdict'] for r in x14.evaluate_checks(case, res, extra, ref) if r['verdict'] != 'PASS'}
            self.assertEqual(bad, {}, case)                                       # the reference values themselves pass
            for k in (r for r in rows(x14.EXPECTED_143) if r['case_id'] == case and r['class'] == 'GLM_DECL'):
                res, extra = synthetic(case, ref)
                row = next(c for c in rows(x14.CONTRACT_143) if c['case_id'] == case and c['oracle'] == 'X143:' + k['key'])
                t = next(t for t in res['tables'] if t['name'] == row['table']); sel = json.loads(row['selector'])
                hit = next(x for x in t['rows'] if all(x[t['columns'].index(a)] == b for a, b in sel.items()))
                j = t['columns'].index(row['column']); e = float(k['expected'])
                hit[j] = e + 10 * float(k['rel_tol']) * abs(e) * (1 if e >= 0 else -1)
                if row['policy'] == 'probability' and not 0 < hit[j] <= 1:
                    hit[j] = e * (1 - 10 * float(k['rel_tol'])) if 10 * float(k['rel_tol']) < 1 else e / 10
                v = {r['check_id']: r['verdict'] for r in x14.evaluate_checks(case, res, extra, ref)}[row['check_id']]
                self.assertEqual(v, 'FAIL', (case, k['key']))

    def test_p_times_ten_still_fails(self):
        ref = expected_refs()
        res, extra = synthetic('ATA-110', ref)
        t = next(t for t in res['tables'] if t['name'] == 'Coefficients')
        row = next(r for r in t['rows'] if r[t['columns'].index('term')] == 'Workload')
        row[t['columns'].index('p')] *= 10
        recs = {r['check_id']: r['verdict'] for r in x14.evaluate_checks('ATA-110', res, extra, ref)}
        self.assertEqual(recs['glm143.coef.Workload.p'], 'FAIL')

    def test_legacy_042_is_declared(self):
        L = review.LEGACY['0.4.2']
        self.assertEqual(L['contract'], x14.VERSION_142)
        self.assertTrue('contract_x142_sha256' in L['manifest_keys'] and 'contract_x143_sha256' not in L['manifest_keys'])
        self.assertEqual(sum(v.endswith('(0.4.2)') for v in review.LEGACY_ARCHIVES.values()), 1)


@unittest.skipUnless(LEG42 and FIXT, 'ATA_LEGACY42_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy042(unittest.TestCase):
    def test_strict_refused_legacy_identical(self):
        for z in LEG42:
            with self.assertRaises(ValueError):
                review.audit(Path(z), Path(FIXT))
            out = review.audit(Path(z), Path(FIXT), legacy=True)
            self.assertEqual(out['mode'], 'LEGACY_STRICT_REPLAY'); self.assertTrue(out['consistent_with_claimed_summary'], z)
            self.assertEqual(out['cases'], json.loads(zipfile.ZipFile(z).read('summary.json')))
            self.assertEqual(x14.ACTIVE, x14.VERSION)


if __name__ == '__main__':
    unittest.main(verbosity=2)
