"""Adapter 0.13.0 (v1.8.0, meta-analysis): ATA-CONTRACT-1.11.0 and every scorer unchanged; candidate 1.8.0; new runtime rule
CANDIDATE_INVENTORY_1.8.0 (+ metafor 5.2-1, metadat, mathjaxr, pbapply, digest; OWN-180-05); adapter 0.12.1 archives (v1.7.1 release
ce067660) replay with --legacy under their own rule.

Pure part (always). Evidence part (ATA_LEGACY121_ZIPS = the pinned v1.7.1 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY."""
import json, os, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x21  # noqa: E402
from test_v0121 import CONTRACT_111_PINS, SCORER_PINS, _lf, _pins  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG121 = [p for p in os.environ.get('ATA_LEGACY121_ZIPS', '').split(os.pathsep) if p]
DIGEST_0121 = '413cdf03b00bfbd1d55a62b4b088cfaf19187a12ba0efcc808b5b67610cc3a50'     # the v1.7.1 ATA Pilot Kit controller (= its source, ce067660)
ARCHIVES_0121 = {'e352742e3ed9d18d9b0aaaf3f2d19dc165f976d7271f76fd6dc1c02b0e08d99f': ('ATA_Pilot_20261226_164603_f9849440.zip', 'source'),
                 '0079f40c9a3d4be30128a727ea2a42fa80f214584d053fcb5942bc7c978e9e03': ('ATA_Pilot_20261226_165306_89e8d494.zip', 'frozen'),
                 '08e7a079b98c13e7d397d3ba2243abcf654ac276bd84f2f90ac767840e845baf': ('ATA_Pilot_20261226_170357_5c417af6.zip', 'killed')}
NEW = ('digest', 'mathjaxr', 'metadat', 'metafor', 'pbapply')


class Pure0130(unittest.TestCase):
    def test_versions_contract_and_scorers(self):
        # adapter 0.13.1 (v1.8.1, test_v0131) moved 0.13.0 to --legacy: its candidate rule (1.8.0), contract, plan and runtime rule are kept
        self.assertEqual((review.LEGACY['0.13.0']['contract'], review.CONTRACT_VERSION), ('ATA-CONTRACT-1.11.0',) * 2)
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k.startswith(('0.12.', '0.13.')) and k not in (A.ADAPTER_VERSION, '0.13.1')}, {'0.12.0': '1.7.0', '0.12.1': '1.7.1', '0.13.0': '1.8.0'})
        self.assertEqual({k: _lf(f) for k, f in x21.FILES.items()}, CONTRACT_111_PINS)
        self.assertEqual({f: _lf(ROOT / 'controller' / f)[:16] for f in SCORER_PINS}, SCORER_PINS)
        self.assertEqual((A.PLANNED, len(A.PLANNED), review._M0130), (A.IDS_111, 57, review._M0121))
        self.assertEqual(A.GUI_2XX, A.GUI_2XX_111)
        self.assertEqual([c for c in A.PLANNED if A.gui_planned(c, '0.13.0')], [c for c in A.PLANNED if A.gui_planned(c, '0.12.1')])

    def test_legacy_0121_declared(self):
        L = review.LEGACY['0.12.1']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']), (x21.VERSION, DIGEST_0121, review._M0121, True))
        self.assertEqual({h for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.12.1)')}, set(ARCHIVES_0121))
        for h, (name, _kind) in ARCHIVES_0121.items():
            self.assertIn(name[:-4], review.LEGACY_ARCHIVES[h])
        self.assertNotEqual(A.controller_digest(), DIGEST_0121); self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.13.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.8.0'), ('0.13.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.8.0'),
                                    ('0.13.0', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'), ('0.12.1', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.7.1')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-228'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                for wrong in {'1.4.0-alpha.2', '1.7.0', '1.7.1', '1.8.0', '1.8.0 ', '1.8.0-rc.1', '1.8.00'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_runtime_rule_is_170_plus_the_v180_lock(self):
        self.assertEqual((runtime.RULE_CANDIDATE_180, runtime.RULES[6]), ('CANDIDATE_INVENTORY_1.8.0',) * 2)   # RULE_CURRENT until 0.14.0 (test_v0140)
        self.assertEqual(runtime.rule_files(runtime.RULE_CANDIDATE_180)[1:], (runtime.INVENTORY_180, runtime.INVENTORY_PIN_180, runtime.ADDITIONS_180, runtime.ADDITIONS_PIN_180))
        self.assertEqual((runtime.INVENTORY_PIN_170, runtime.ADDITIONS_PIN_170, runtime.INVENTORY_BOUND_170),
                         ('cfffa71779f8850b52ff76ce8d6b86a69a4c11596139d36492c3f3913227f126', '6564f5a652ddf2f22215284cd51f551a450d8622169291972750077494a463ba', True))
        b = runtime.ADDITIONS_180.read_bytes()
        self.assertEqual(runtime.sha_bytes(b), runtime.ADDITIONS_PIN_180); self.assertTrue(b.startswith(runtime.ADDITIONS_170.read_bytes()))
        old, new = runtime.approved_additions(runtime.RULE_CANDIDATE_170), runtime.approved_additions(runtime.RULE_CANDIDATE_180)
        lock = json.loads((REPO / 'r/packages_v180_additions.lock.json').read_text(encoding='utf-8'))
        self.assertEqual({k: v for k, v in new.items() if k not in old}, lock['packages']); self.assertEqual(sorted(lock['packages']), sorted(NEW))
        self.assertEqual(len(runtime.expected_packages(runtime.RULE_CANDIDATE_180)['packages']), 168)

    def test_inventory_adds_only_the_new_folders(self):
        inv, i17 = runtime.inventory(runtime.RULE_CANDIDATE_180), runtime.inventory(runtime.RULE_CANDIDATE_170)
        self.assertEqual(runtime.sha_file(runtime.INVENTORY_180), runtime.INVENTORY_PIN_180)
        self.assertEqual((inv['candidate'], len(inv['packages'])), ('1.8.0', 168))
        extra = set(inv['files']) - set(i17['files'])
        self.assertEqual({tuple(k.split('/')[:2]) for k in extra}, {('rlib', p) for p in NEW})
        self.assertFalse([k for k in extra if k.endswith('.exe') or k.split('/')[2] in ('doc', 'tests', 'help', 'html')])
        self.assertEqual(set(i17['files']) - set(inv['files']), set())
        self.assertEqual([k for k in i17['files'] if i17['files'][k] != inv['files'][k]], [runtime.LOCK_REL])

    def test_reviewer_accepts_the_current_rule_only(self):
        def fields(rule):
            _c, _i, pin, _a, add = runtime.rule_files(rule); inv = runtime.inventory(rule)
            return {'runtime_rule': rule, 'runtime_files_verified': len(inv['files']), 'runtime_inventory_sha256': pin, 'approved_additions_sha256': add,
                    'rscript_sha256': inv['rscript_sha256']}
        review._check_runtime_fields(fields(runtime.RULE_CURRENT))
        with self.assertRaisesRegex(ValueError, 'unknown runtime rule'):
            review._check_runtime_fields(fields(runtime.RULE_CANDIDATE_170))

    def test_kit_texts_and_provisional_guard(self):
        # the kit names and texts of 0.13.0 are those of the released v1.8.0 kit; the current ones are pinned in test_v0131 / test_v0140
        self.assertIn('if not runtime.INVENTORY_BOUND_', (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8'))             # adapter 0.14.0: the 1.9.0 guard
        self.assertIn('INVENTORY_BOUND_180 = True', (ROOT / 'controller/runtime.py').read_text(encoding='utf-8'))                   # bound at the freeze
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        for n in ('Candidate_Runtime_Inventory_1.8.0.json', 'Approved_R_Package_Additions_1.8.0.csv', 'Candidate_Runtime_Inventory_1.7.0.json'):
            self.assertIn(n, spec, n)
        self.assertIn('# StatExplore Application Testing Adapter v0.13.0', (ROOT / 'README.md').read_text(encoding='utf-8'))       # its section is kept


@unittest.skipUnless(LEG121 and FIXT, 'ATA_LEGACY121_ZIPS (the pinned v1.7.1 0.12.1 archives) / ATA_FIXTURES_ZIP not set')
class Legacy0121(unittest.TestCase):
    def test_0121_archives_replay_with_legacy(self):
        from test_xver import review as spawn
        for z in LEG121:
            kind = ARCHIVES_0121[A.sha(Path(z))][1]
            rc, out, text, ver = spawn(z, '--legacy', python=sys.executable, pins=_pins(z))
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['runtime_rule']),
                             ('LEGACY_STRICT_REPLAY', '0.12.1', x21.VERSION, runtime.RULE_CANDIDATE_170))
            self.assertIs(out['consistent_with_claimed_summary'], True); self.assertIs(out['all_cases_pass'], kind != 'killed')
            if kind != 'killed':
                self.assertEqual((out['a1_status_counts'], out['a3_status_counts']), ({'CONTRACT_PASS': 55, 'REFUSAL_PASS': 2}, {'GUI_PASS': 32}))
            rc, out, text, ver = spawn(z, python=sys.executable, pins=_pins(z))               # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
