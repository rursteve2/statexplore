"""Adapter 0.13.1 (v1.8.1, corrective release): ATA-CONTRACT-1.11.0, every scorer and the runtime rule CANDIDATE_INVENTORY_1.8.0 unchanged;
candidate 1.8.1; adapter 0.13.0 archives (v1.8.0 release e94dbf2e) replay with --legacy under their own rule.

Pure part (always). Evidence part (ATA_LEGACY130_ZIPS = the pinned v1.8.0 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY."""
import json, os, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x21  # noqa: E402
from test_v0121 import CONTRACT_111_PINS, SCORER_PINS, _lf, _pins  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG130 = [p for p in os.environ.get('ATA_LEGACY130_ZIPS', '').split(os.pathsep) if p]
DIGEST_0130 = '38f30eebcc2432c385e64f2e24ffd5d3ab24528ea0d9ac5e0b5a56b64a913285'     # the v1.8.0 ATA Pilot Kit controller (= its source, e94dbf2e)
ARCHIVES_0130 = {'25ab8cdde8e3cf3c8344c4a1c9948452007500389f5f82fb34e1b34b5d8b522c': ('ATA_Pilot_20261228_035545_111065f4.zip', 'source'),
                 '550c89f5f920d313d74026bb75aacea59d76846b1b8834d20b9a6a8cadb439ab': ('ATA_Pilot_20261228_040213_25a03f7b.zip', 'frozen'),
                 '3b56866bb8a01d959260b9b2aaf28384164abc96d812c2cfde57ac5833e4a444': ('ATA_Pilot_20261228_041212_88db9f2d.zip', 'killed')}


class Pure0131(unittest.TestCase):
    def test_versions_contract_and_scorers(self):
        self.assertEqual((A.ADAPTER_VERSION, A.CANDIDATE_APP_VERSION, review.CONTRACT_VERSION), ('0.13.1', '1.8.1', 'ATA-CONTRACT-1.11.0'))
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k.startswith('0.13.')}, {'0.13.0': '1.8.0', '0.13.1': '1.8.1'})
        self.assertEqual({k: _lf(f) for k, f in x21.FILES.items()}, CONTRACT_111_PINS)
        self.assertEqual({f: _lf(ROOT / 'controller' / f)[:16] for f in SCORER_PINS}, SCORER_PINS)
        self.assertEqual((A.PLANNED, len(A.PLANNED), review._M0131), (A.IDS_111, 57, review._M0130))
        self.assertEqual([c for c in A.PLANNED if A.gui_planned(c)], [c for c in A.PLANNED if A.gui_planned(c, '0.13.0')])
        self.assertEqual(len([c for c in A.PLANNED if A.gui_planned(c)]), 32)

    def test_runtime_rule_unchanged(self):
        self.assertEqual((runtime.RULE_CURRENT, runtime.INVENTORY_PIN_180, runtime.ADDITIONS_PIN_180, runtime.INVENTORY_BOUND_180),
                         ('CANDIDATE_INVENTORY_1.8.0', '6e8390f8eb5b20c13171dd80b570f3025174a11822d536287ca6fcfea90fb2d6', '0e14c1f68c825da754219db77dabf32311a5c3b527b6702a6e4ba39af8796f6d', True))

    def test_legacy_0130_declared(self):
        L = review.LEGACY['0.13.0']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']), (x21.VERSION, DIGEST_0130, review._M0130, True))
        self.assertEqual({h for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.13.0)')}, set(ARCHIVES_0130))
        for h, (name, _kind) in ARCHIVES_0130.items():
            self.assertIn(name[:-4], review.LEGACY_ARCHIVES[h])
        self.assertNotEqual(A.controller_digest(), DIGEST_0130); self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.13.1', 'SOURCE_CANDIDATE_UNACCEPTED', '1.8.1'), ('0.13.1', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.8.1'),
                                    ('0.13.1', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'), ('0.13.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.8.0')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-228'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                for wrong in {'1.4.0-alpha.2', '1.7.1', '1.8.0', '1.8.1', '1.8.1 ', '1.8.1-rc.1', '1.8.10'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_kit_texts(self):
        self.assertIn("KIT = 'StatExplore-1.8.1-ATA-Pilot-Kit'", (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8'))
        self.assertIn("$qaZip = 'StatExplore-1.8.1-portable'", (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8'))
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertIn('Application Testing Adapter v0.13.1, ATA-CONTRACT-1.11.0', kit); self.assertIn('168 R packages', kit); self.assertNotIn('StatExplore-1.8.0-', kit)
        self.assertIn('v0.13.1', (ROOT / 'README.md').read_text(encoding='utf-8').splitlines()[0])


@unittest.skipUnless(LEG130 and FIXT, 'ATA_LEGACY130_ZIPS (the pinned v1.8.0 0.13.0 archives) / ATA_FIXTURES_ZIP not set')
class Legacy0130(unittest.TestCase):
    def test_0130_archives_replay_with_legacy(self):
        from test_xver import review as spawn
        for z in LEG130:
            kind = ARCHIVES_0130[A.sha(Path(z))][1]
            rc, out, text, ver = spawn(z, '--legacy', python=sys.executable, pins=_pins(z))
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['runtime_rule']),
                             ('LEGACY_STRICT_REPLAY', '0.13.0', x21.VERSION, runtime.RULE_CURRENT))
            self.assertIs(out['consistent_with_claimed_summary'], True); self.assertIs(out['all_cases_pass'], kind != 'killed')
            if kind != 'killed':
                self.assertEqual((out['a1_status_counts'], out['a3_status_counts']), ({'CONTRACT_PASS': 55, 'REFUSAL_PASS': 2}, {'GUI_PASS': 32}))
            rc, out, text, ver = spawn(z, python=sys.executable, pins=_pins(z))               # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
