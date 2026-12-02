"""Adapter 0.4.2 / ATA-CONTRACT-1.4.2 (ALPHA3-AUD21-03 / -05): the additive dual-leg GLM binding of ATA-110 / ATA-111
with the log-p rule for GLM p-values (no absolute floor), and the --legacy replay of adapter-0.4.1 archives.

Unit part: 1.3, 1.4 and 1.4.1 files unchanged; 1.4.2 values verbatim from the frozen 1.4 reference; only p tails change
class; a p-value mutant that the 1.4 GLM14 tolerance (absolute floor 1e-9) passed fails under 1.4.2.
Archive part (skipped without):
  ATA_FIXTURES_ZIP    StatExplore_Permanent_Fixtures_v0.16.0.zip
  ATA_LEGACY41_ZIPS   os.pathsep-separated adapter-0.4.1 archives pinned in review.LEGACY_ARCHIVES
"""
import csv, hashlib, json, os, sys, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / 'reference/x14'))
from controller import adapter, review, x14  # noqa: E402
from test_x14 import expected_refs, synthetic  # noqa: E402
import classes_x14 as cx  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG41 = [p for p in os.environ.get('ATA_LEGACY41_ZIPS', '').split(os.pathsep) if p]
CONTRACT_141_SHA = 'd105b65ccd4a'   # prefix of contract_x141_sha256 in the 0.4.1 run manifests


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rows(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


class Revision142(unittest.TestCase):
    def test_versions_and_files(self):
        self.assertEqual(x14.VERSION_142, 'ATA-CONTRACT-1.4.2')
        self.assertTrue(sha(x14.CONTRACT_141).startswith(CONTRACT_141_SHA))
        self.assertEqual(set(x14.FILES_142) - set(x14.FILES_141), {'contract_x142_sha256', 'x142_expected_sha256'})
        r14 = rows(x14.CONTRACT); r141 = rows(x14.CONTRACT_141); r142 = rows(x14.CONTRACT_142)
        with x14.revision(x14.VERSION_142):
            self.assertEqual(x14.load_contract(), r14 + r141 + r142)
        self.assertEqual({r['case_id'] for r in r142}, {'ATA-110', 'ATA-111'})
        self.assertTrue(all(r['oracle'].startswith('X142:') and r['check_id'].startswith('glm142.') for r in r142))

    def test_values_verbatim_only_p_tails_reclassed(self):
        old = {(r['case_id'], r['key']): r for r in rows(x14.EXPECTED)}
        new = rows(x14.EXPECTED_142)
        self.assertEqual(len(new), 147)
        for r in new:
            o = old[r['case_id'], r['key']]
            self.assertEqual(r['expected'], o['expected'], r['key'])                    # oracle values only, verbatim
            if r['key'].split('.')[-1] in cx.P_TAILS:
                self.assertEqual((r['class'], float(r['abs_tol'])), ('GLM14_P', 0.0), r['key'])
                self.assertEqual(float(r['rel_tol']), cx.glm_p_tolerance(float(r['expected']))[1])
            else:
                self.assertEqual((r['class'], r['abs_tol'], r['rel_tol']), (o['class'], o['abs_tol'], o['rel_tol']), r['key'])
        self.assertEqual(cx.klass('ATA-110', 'coef.Workload.p'), 'GLM14')       # the 1.4 class (frozen file) is unchanged
        self.assertEqual(cx.klass_142('ATA-110', 'coef.Workload.p'), 'GLM14_P')

    def test_p_mutant_passed_by_the_14_tolerance_fails_under_142(self):
        """AUD21-05: the 1.4 GLM14 class gave p an absolute floor of 1e-9, so p x 10 (or p = 1e-12 for 2e-67) passed."""
        ref = expected_refs()
        res, extra = synthetic('ATA-110', ref)
        t = next(t for t in res['tables'] if t['name'] == 'Coefficients')
        row = next(r for r in t['rows'] if r[t['columns'].index('term')] == 'Workload')
        row[t['columns'].index('p')] *= 10                                       # 2.13e-67 -> 2.13e-66
        with x14.revision(x14.VERSION_142):
            recs = {r['check_id']: r for r in x14.evaluate_checks('ATA-110', res, extra, ref)}
        a, at, rt = row[t['columns'].index('p')], *map(float, ref['X14:coef.Workload.p', 'ATA-110'][1:3])
        e = float(ref['X14:coef.Workload.p', 'ATA-110'][0])
        self.assertLessEqual(abs(a - e), at + rt * abs(e))                       # what the 1.4 GLM14 tolerance allowed
        self.assertEqual(recs['glm142.coef.Workload.p']['verdict'], 'FAIL')     # 1.4.2: relative, log-p rule
        res2, _ = synthetic('ATA-110', ref)
        with x14.revision(x14.VERSION_142):
            bad = {r['check_id']: r['verdict'] for r in x14.evaluate_checks('ATA-110', res2, extra, ref) if r['verdict'] != 'PASS'}
        self.assertEqual(bad, {})

    @unittest.skipUnless(FIXT, 'ATA_FIXTURES_ZIP not set')
    def test_controller_binds_the_142_tolerances(self):
        """The scoring references (x14.load_references) carry the 1.4.2 classes for X142 p keys: no absolute floor."""
        ref = x14.load_references(FIXT)
        for r in rows(x14.EXPECTED_142):
            got = ref['X142:' + r['key'], r['case_id']]
            self.assertEqual(got, (r['expected'], float(r['abs_tol']), float(r['rel_tol']), r['class']), r['key'])
        e, at, rt, k = ref['X142:coef.Workload.p', 'ATA-110']
        self.assertEqual((at, k), (0.0, 'GLM14_P')); self.assertLess(rt * float(e), 1e-60)

    def test_legacy_041_is_declared(self):
        L = review.LEGACY['0.4.1']
        self.assertEqual((L['contract'], L['controller_digest'][:12]), (x14.VERSION_141, 'a8c3f4fb09e7'))
        self.assertTrue('contract_x141_sha256' in L['manifest_keys'] and 'contract_x142_sha256' not in L['manifest_keys'])
        self.assertEqual(sum(v.endswith('(0.4.1)') for v in review.LEGACY_ARCHIVES.values()), 2)


@unittest.skipUnless(LEG41 and FIXT, 'ATA_LEGACY41_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy041(unittest.TestCase):
    def test_strict_refused_legacy_identical(self):
        for z in LEG41:
            with self.assertRaises(ValueError):
                review.audit(Path(z), Path(FIXT))
            out = review.audit(Path(z), Path(FIXT), legacy=True)
            self.assertEqual(out['mode'], 'LEGACY_STRICT_REPLAY'); self.assertTrue(out['consistent_with_claimed_summary'], z)
            self.assertEqual(out['cases'], json.loads(zipfile.ZipFile(z).read('summary.json')))
            self.assertEqual(x14.ACTIVE, x14.VERSION)


if __name__ == '__main__':
    unittest.main(verbosity=2)
