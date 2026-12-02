"""Adapter 0.4.1 / ATA-CONTRACT-1.4.1: the Windows error mode at controller start, the additive 1.4.1 rows (C13 / C14
typed records, the ATA-102 emmeans note on the page) and the --legacy replay of adapter-0.4.0 archives.

Unit part (no archive): 1.3 and 1.4 files byte-identical to what 0.4.0 recorded; 1.4.1 rows additive and bound to the
frozen dual-leg references; scoring under the 1.4 revision has no 1.4.1 rows; each new check fails closed when its value
is tampered / missing; the controller sets the error mode before anything else and a non-PE '.exe' worker then fails at
once (WinError 216) instead of blocking in a system dialog (red on 0.4.0: test_w0d03 hung).

Archive part (skipped without):
  ATA_FIXTURES_ZIP    StatExplore_Permanent_Fixtures_v0.16.0.zip
  ATA_LEGACY40_ZIPS   os.pathsep-separated adapter-0.4.0 archives pinned in review.LEGACY_ARCHIVES
"""
import copy, hashlib, json, os, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter, review, x14  # noqa: E402
from test_x14 import expected_refs, synthetic  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG40 = [p for p in os.environ.get('ATA_LEGACY40_ZIPS', '').split(os.pathsep) if p]
# what every adapter-0.4.0 run manifest recorded (ATA_Pilot_..._840d64bd and _6d59570a)
FILES_040 = {'contract_x14_sha256': 'a702c4edf3e40ae24af60c268a924105ece74c717561143d22535e8ed71aab8d',
             'x14_expected_sha256': '8fa664a7be546bc9859b82e0f9c6c353793ce7c87b27655b71e435b9383ef041',
             'x14_rosters_sha256': '0dccc3f84d27689b1c33bbe5da42ff32485255dda986a83eb021bdc00da347b0',
             'x14_draws_sha256': '58f3d4c45dd4769c0be6a7bd212fa59aa05f756219cb8f5913dc8c03772a9841',
             'x14_case_map_sha256': 'e94e75286101c3042ddb75519276e536548a9e1e433ba9fc56ff09103c3ad7a6'}
NOTE = 'NOTE: Results may be misleading due to involvement in interactions'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Revision(unittest.TestCase):
    def test_14_files_unchanged_and_141_is_additive(self):
        self.assertEqual({k: sha(f) for k, f in x14.FILES_14.items()}, FILES_040)
        self.assertEqual(set(x14.FILES_141) - set(x14.FILES_14), {'contract_x141_sha256'})
        self.assertEqual((x14.VERSION_141, x14.VERSION_14), ('ATA-CONTRACT-1.4.1', 'ATA-CONTRACT-1.4'))
        rows141 = x14._csv(x14.CONTRACT_141); rows14 = x14._csv(x14.CONTRACT)
        self.assertEqual({r['case_id'] for r in rows141}, {'ATA-102', 'ATA-108', 'ATA-109'})
        self.assertFalse({(r['case_id'], r['check_id']) for r in rows141} & {(r['case_id'], r['check_id']) for r in rows14})
        with x14.revision(x14.VERSION_141):
            self.assertEqual(x14.load_contract(), rows14 + rows141)
        with x14.revision(x14.VERSION_14):
            self.assertEqual(x14.load_contract(), rows14)
            self.assertEqual(x14.summarize([])['contract'], x14.VERSION_14)
        self.assertEqual(x14.ACTIVE, x14.VERSION)
        ref = expected_refs()
        for r in rows141:   # every number from the frozen dual-leg reference, never application output
            self.assertTrue(r['oracle'].startswith(('X14:', 'EXACT:')), r)
            if r['oracle'].startswith('X14:'):
                self.assertIn((r['oracle'], r['case_id']), ref, r['check_id'])
        self.assertEqual(sum(r['surface'] == 'typed' for r in rows141 if r['case_id'] == 'ATA-108'), 27)
        self.assertEqual(sum(r['surface'] == 'typed' for r in rows141 if r['case_id'] == 'ATA-109'), 24)

    def test_legacy_040_is_declared(self):
        L = review.LEGACY['0.4.0']
        self.assertEqual(L['contract'], x14.VERSION_14)
        self.assertEqual(L['controller_digest'], '6aadfc7b4d77a8e571acf2776bc8dc3476ca1493df1a0952c7bd287317aaccb5')
        self.assertTrue(set(FILES_040) <= set(L['manifest_keys']) and 'contract_x141_sha256' not in L['manifest_keys'])
        self.assertEqual(sum(v.endswith('(0.4.0)') for v in review.LEGACY_ARCHIVES.values()), 2)


class Scoring141(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = expected_refs()

    def score(self, case, result, extra):
        return {r['check_id']: r for r in x14.evaluate_checks(case, result, extra, self.ref)}

    def test_synthetic_new_rows_pass(self):
        for case in ('ATA-102', 'ATA-108', 'ATA-109'):
            res, extra = synthetic(case, self.ref)
            s = self.score(case, res, extra)
            self.assertEqual({k: r['verdict'] for k, r in s.items() if r['verdict'] != 'PASS'}, {}, case)
            self.assertTrue(all(r['contract'] == x14.ACTIVE for r in s.values()))

    def test_typed_robust_value_tampered_or_absent(self):
        res, extra = synthetic('ATA-108', self.ref)
        hyp = extra['typed']['record']['hypotheses']
        next(h for h in hyp if h['key'] == 'coef:Stress')['se'] *= 1 + 1e-6
        self.assertEqual(self.score('ATA-108', res, extra)['typed.coef.Stress.robust_se']['verdict'], 'FAIL')
        extra['typed']['record']['estimand']['covariance'] = 'HC0'
        self.assertEqual(self.score('ATA-108', res, extra)['typed.estimand.covariance']['verdict'], 'FAIL')
        del extra['typed']['record']['hypotheses']
        self.assertEqual(self.score('ATA-108', res, extra)['typed.coef.Stress.t']['verdict'], 'MISSING')
        extra['typed'] = {'typeable': True, 'record': None, 'error': 'TypedResultError: lm_robust: no typed adapter yet'}
        s = self.score('ATA-108', res, extra)
        self.assertEqual(s['typed.record']['verdict'], 'FAIL'); self.assertEqual(s['typed.fit.R2']['verdict'], 'MISSING')

    def test_typed_bootstrap_interval_and_protocol(self):
        res, extra = synthetic('ATA-109', self.ref)
        rec = extra['typed']['record']
        next(i for i in rec['estimate']['intervals'] if i['method'] == 'BCa')['low'] += 1e-6
        rec['bootstrap']['seed'] = 1
        s = self.score('ATA-109', res, extra)
        self.assertEqual((s['typed.ci.BCa.ci_low']['verdict'], s['typed.settings.seed']['verdict']), ('FAIL', 'FAIL'))
        rec['estimate']['intervals'].append(dict(rec['estimate']['intervals'][0]))   # a duplicated method
        self.assertEqual(self.score('ATA-109', res, extra)['typed.ci.percentile.ci_low']['verdict'], 'FAIL')
        rec['bootstrap'] = [rec['bootstrap']]                                     # a list where a dict is declared
        self.assertEqual(self.score('ATA-109', res, extra)['typed.bca.z0']['verdict'], 'MISSING')

    def test_stored_note_absent_or_elsewhere(self):
        res, extra = synthetic('ATA-102', self.ref)
        t = next(t for t in res['tables'] if t['name'] == 'Estimated marginal means: A'); t['notes'] = ''
        self.assertEqual(self.score('ATA-102', res, extra)['notes.emm_A.emmeans_interaction_note']['verdict'], 'FAIL')
        res['tables'] = [x for x in res['tables'] if x['name'] != 'Estimated marginal means: B']
        s = self.score('ATA-102', res, extra)
        self.assertEqual(s['notes.emm_B.emmeans_interaction_note']['verdict'], 'MISSING')

    def test_displayed_note_must_be_under_its_table(self):
        tabs = [{'title': n, 'rows': []} for n in ('ANOVA table', 'Estimated marginal means: A', 'Pairwise comparisons: A',
                                                   'Estimated marginal means: B', 'Pairwise comparisons: B')]
        def text(a, b):
            return '\n'.join(['ANOVA table', 'x', 'Estimated marginal means: A', '1', a, 'Pairwise comparisons: A', '2',
                              'Estimated marginal means: B', '3', b, 'Pairwise comparisons: B', '4'])
        rec = lambda t: {r['check_id']: r['verdict'] for r in x14._display_notes('ATA-102', {'tables': tabs, 'text': t})}
        good = 'emmeans reported: ' + NOTE
        self.assertEqual(rec(text(good, good)), {'notes.emm_A.emmeans_interaction_note': 'PASS',
                                                 'notes.emm_B.emmeans_interaction_note': 'PASS'})
        self.assertEqual(rec(text('', good + ' ' + good))['notes.emm_A.emmeans_interaction_note'], 'FAIL')   # only under B
        self.assertEqual(rec(text(good, good).replace('Estimated marginal means: A\n', ''))['notes.emm_A.emmeans_interaction_note'], 'MISSING')
        with x14.revision(x14.VERSION_14):
            self.assertEqual(x14._display_notes('ATA-102', {'tables': tabs, 'text': text('', '')}), [])


class ErrorMode(unittest.TestCase):
    def test_main_sets_the_error_mode_first(self):
        calls = []
        orig, argv = adapter.suppress_error_dialogs, sys.argv
        try:
            adapter.suppress_error_dialogs = lambda: calls.append(1)
            sys.argv = ['adapter.py']                         # argparse refuses (missing arguments) after the call
            with self.assertRaises(SystemExit):
                adapter.main()
        finally:
            adapter.suppress_error_dialogs, sys.argv = orig, argv
        self.assertEqual(calls, [1])

    @unittest.skipUnless(sys.platform == 'win32', 'Windows error mode')
    def test_non_pe_worker_fails_fast_with_the_controllers_error_mode(self):
        """A fresh interpreter with the DEFAULT error mode (no wrapper): only the controller's own call may prevent the
        modal 'Unsupported 16-Bit Application' box. Red on 0.4.0: the Popen below blocked until the 60 s limit."""
        with tempfile.TemporaryDirectory(prefix='ata-em-') as td:
            fake = Path(td) / 'fake_worker.exe'
            fake.write_bytes(b'this is not a program')
            code = ('import sys, subprocess, time; sys.path.insert(0, sys.argv[1]); from controller import adapter; '
                    'old = adapter.suppress_error_dialogs(); t = time.time()\n'
                    'try:\n    subprocess.Popen([sys.argv[2]]); print("STARTED")\n'
                    'except OSError as e:\n    print("OSError", getattr(e, "winerror", None), round(time.time() - t, 2))')
            p = subprocess.run([sys.executable, '-c', code, str(ROOT), str(fake)], capture_output=True, text=True,
                               timeout=60, creationflags=getattr(subprocess, 'CREATE_DEFAULT_ERROR_MODE', 0))
            out = p.stdout.split()
            self.assertEqual(out[:2], ['OSError', '216'], p.stdout + p.stderr)
            self.assertLess(float(out[2]), 5.0)


@unittest.skipUnless(LEG40 and FIXT, 'ATA_LEGACY40_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy040(unittest.TestCase):
    """Adapter-0.4.0 archives: STRICT replay by 0.4.1 refuses them; --legacy replays them under ATA-CONTRACT-1.4 with
    exactly the outcome their own summary and checks claim; --rescore scores them diagnostically under 1.4.1."""

    def test_strict_refused_legacy_identical_rescore_diagnostic(self):
        for z in LEG40:
            with self.assertRaises(ValueError):
                review.audit(Path(z), Path(FIXT))
            out = review.audit(Path(z), Path(FIXT), legacy=True)
            self.assertEqual(out['mode'], 'LEGACY_STRICT_REPLAY'); self.assertTrue(out['consistent_with_claimed_summary'], z)
            self.assertEqual(out['cases'], json.loads(zipfile.ZipFile(z).read('summary.json')))
            self.assertEqual(x14.ACTIVE, x14.VERSION)                       # the revision is restored after the replay
            r = review.audit(Path(z), Path(FIXT), rescore=True)
            self.assertEqual(r['mode'], 'DIAGNOSTIC_RESCORE')

    def test_a_relabelled_040_archive_is_not_legacy(self):
        with tempfile.TemporaryDirectory(prefix='ata-l40-') as td:
            with zipfile.ZipFile(LEG40[0]) as z:
                z.extractall(Path(td) / 'e')
            from test_x14 import jedit, rezip
            jedit(Path(td) / 'e/run_manifest.json', lambda d: d.__setitem__('contract', x14.VERSION))
            with self.assertRaises(ValueError):    # not a pinned archive any more, and not a 1.4.1 run either
                review.audit(rezip(Path(td) / 'e', Path(td) / 'a.zip'), Path(FIXT), legacy=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
