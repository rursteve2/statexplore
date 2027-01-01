"""Adapter 0.14.0 (v1.9.0, count and survival models): ATA-CONTRACT-1.11.0 and every scorer unchanged; candidate 1.9.0; new runtime rule
CANDIDATE_INVENTORY_1.9.0 (+ pscl 1.5.9, OWN-190-03); adapter 0.13.1 archives (v1.8.1 release d0d2b185) replay with --legacy under
their own rule.

Pure part (always). Evidence part (ATA_LEGACY131_ZIPS = the pinned v1.8.1 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY."""
import json, os, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x21  # noqa: E402
from test_v0121 import CONTRACT_111_PINS, SCORER_PINS, _lf, _pins  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG131 = [p for p in os.environ.get('ATA_LEGACY131_ZIPS', '').split(os.pathsep) if p]
DIGEST_0131 = 'b4e4518e2e3cfb189cf91f74d295d87e99e2826adc9b2fd1ce7c55c260214d2b'     # the v1.8.1 ATA Pilot Kit controller (= its source, d0d2b185)
ARCHIVES_0131 = {'95da9600657870560a70f08a0dc481562583f7bf4659a20fbe811eb2efa1e64d': ('ATA_Pilot_20261230_042239_368fa7e7.zip', 'source'),
                 '8cd434ea14658995670bc9fd6d5ef11ddbc7ca3df3a996457c6399516558ac59': ('ATA_Pilot_20261230_042909_1cf595e9.zip', 'frozen'),
                 '8e8821bd26e3961414fe0cf2b4f5ee0e97942e1cd00ce3c9856772628bf82ce4': ('ATA_Pilot_20261230_043740_67de2b82.zip', 'killed')}
NEW = ('pscl',)


class Pure0140(unittest.TestCase):
    def test_versions_contract_and_scorers(self):
        self.assertEqual((A.ADAPTER_VERSION, A.CANDIDATE_APP_VERSION, review.CONTRACT_VERSION), ('0.14.0', '1.9.0', 'ATA-CONTRACT-1.11.0'))
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k.startswith(('0.13.', '0.14.'))}, {'0.13.0': '1.8.0', '0.13.1': '1.8.1', '0.14.0': '1.9.0'})
        self.assertEqual({k: _lf(f) for k, f in x21.FILES.items()}, CONTRACT_111_PINS)
        self.assertEqual({f: _lf(ROOT / 'controller' / f)[:16] for f in SCORER_PINS}, SCORER_PINS)
        self.assertEqual((A.PLANNED, len(A.PLANNED), review._M0140), (A.IDS_111, 57, review._M0131))
        self.assertEqual(A.GUI_2XX, A.GUI_2XX_111)
        self.assertEqual([c for c in A.PLANNED if A.gui_planned(c)], [c for c in A.PLANNED if A.gui_planned(c, '0.13.1')])
        self.assertEqual(len([c for c in A.PLANNED if A.gui_planned(c)]), 32)

    def test_legacy_0131_declared(self):
        L = review.LEGACY['0.13.1']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']), (x21.VERSION, DIGEST_0131, review._M0131, True))
        self.assertEqual({h for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.13.1)')}, set(ARCHIVES_0131))
        for h, (name, _kind) in ARCHIVES_0131.items():
            self.assertIn(name[:-4], review.LEGACY_ARCHIVES[h])
        self.assertNotEqual(A.controller_digest(), DIGEST_0131); self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.14.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.9.0'), ('0.14.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.9.0'),
                                    ('0.14.0', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'), ('0.13.1', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.8.1')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-228'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                for wrong in {'1.4.0-alpha.2', '1.8.0', '1.8.1', '1.9.0', '1.9.0 ', '1.9.0-rc.1', '1.9.00'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_runtime_rule_is_180_plus_the_v190_lock(self):
        self.assertEqual((runtime.RULE_CURRENT, runtime.RULES[-1]), ('CANDIDATE_INVENTORY_1.9.0',) * 2)
        self.assertEqual(runtime.rule_files(runtime.RULE_CURRENT)[1:], (runtime.INVENTORY_190, runtime.INVENTORY_PIN_190, runtime.ADDITIONS_190, runtime.ADDITIONS_PIN_190))
        self.assertEqual((runtime.INVENTORY_PIN_180, runtime.ADDITIONS_PIN_180, runtime.INVENTORY_BOUND_180),
                         ('6e8390f8eb5b20c13171dd80b570f3025174a11822d536287ca6fcfea90fb2d6', '0e14c1f68c825da754219db77dabf32311a5c3b527b6702a6e4ba39af8796f6d', True))
        b = runtime.ADDITIONS_190.read_bytes()
        self.assertEqual(runtime.sha_bytes(b), runtime.ADDITIONS_PIN_190); self.assertTrue(b.startswith(runtime.ADDITIONS_180.read_bytes()))
        old, new = runtime.approved_additions(runtime.RULE_CANDIDATE_180), runtime.approved_additions(runtime.RULE_CURRENT)
        lock = json.loads((REPO / 'r/packages_v190_additions.lock.json').read_text(encoding='utf-8'))
        self.assertEqual({k: v for k, v in new.items() if k not in old}, lock['packages']); self.assertEqual(sorted(lock['packages']), sorted(NEW))
        self.assertEqual(len(runtime.expected_packages(runtime.RULE_CURRENT)['packages']), 169)

    def test_inventory_adds_only_the_new_folders(self):
        inv, i18 = runtime.inventory(runtime.RULE_CURRENT), runtime.inventory(runtime.RULE_CANDIDATE_180)
        self.assertEqual(runtime.sha_file(runtime.INVENTORY_190), runtime.INVENTORY_PIN_190)
        self.assertEqual((inv['candidate'], len(inv['packages'])), ('1.9.0', 169))
        extra = set(inv['files']) - set(i18['files'])
        self.assertEqual({tuple(k.split('/')[:2]) for k in extra}, {('rlib', p) for p in NEW})
        self.assertFalse([k for k in extra if k.endswith('.exe') or k.split('/')[2] in ('doc', 'tests', 'help', 'html')])
        self.assertEqual(set(i18['files']) - set(inv['files']), set())
        self.assertEqual([k for k in i18['files'] if i18['files'][k] != inv['files'][k]], [runtime.LOCK_REL])

    def test_reviewer_accepts_the_current_rule_only(self):
        def fields(rule):
            _c, _i, pin, _a, add = runtime.rule_files(rule); inv = runtime.inventory(rule)
            return {'runtime_rule': rule, 'runtime_files_verified': len(inv['files']), 'runtime_inventory_sha256': pin, 'approved_additions_sha256': add,
                    'rscript_sha256': inv['rscript_sha256']}
        review._check_runtime_fields(fields(runtime.RULE_CURRENT))
        with self.assertRaisesRegex(ValueError, 'unknown runtime rule'):
            review._check_runtime_fields(fields(runtime.RULE_CANDIDATE_180))

    def test_kit_texts_and_provisional_guard(self):
        bk = (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8')
        self.assertIn("KIT = 'StatExplore-1.9.0-ATA-Pilot-Kit'", bk); self.assertIn('if not runtime.INVENTORY_BOUND_190:', bk)
        self.assertIn("$qaZip = 'StatExplore-1.9.0-portable'", (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8'))
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertIn('Application Testing Adapter v0.14.0, ATA-CONTRACT-1.11.0', kit); self.assertIn('169 R packages', kit); self.assertNotIn('StatExplore-1.8.1-', kit)
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        for n in ('Candidate_Runtime_Inventory_1.9.0.json', 'Approved_R_Package_Additions_1.9.0.csv', 'Candidate_Runtime_Inventory_1.8.0.json'):
            self.assertIn(n, spec, n)
        self.assertIn('v0.14.0', (ROOT / 'README.md').read_text(encoding='utf-8').splitlines()[0])


@unittest.skipUnless(LEG131 and FIXT, 'ATA_LEGACY131_ZIPS (the pinned v1.8.1 0.13.1 archives) / ATA_FIXTURES_ZIP not set')
class Legacy0131(unittest.TestCase):
    def test_0131_archives_replay_with_legacy(self):
        from test_xver import review as spawn
        for z in LEG131:
            kind = ARCHIVES_0131[A.sha(Path(z))][1]
            rc, out, text, ver = spawn(z, '--legacy', python=sys.executable, pins=_pins(z))
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['runtime_rule']),
                             ('LEGACY_STRICT_REPLAY', '0.13.1', x21.VERSION, runtime.RULE_CANDIDATE_180))
            self.assertIs(out['consistent_with_claimed_summary'], True); self.assertIs(out['all_cases_pass'], kind != 'killed')
            if kind != 'killed':
                self.assertEqual((out['a1_status_counts'], out['a3_status_counts']), ({'CONTRACT_PASS': 55, 'REFUSAL_PASS': 2}, {'GUI_PASS': 32}))
            rc, out, text, ver = spawn(z, python=sys.executable, pins=_pins(z))               # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
