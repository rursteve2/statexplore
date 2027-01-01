"""Adapter 0.4.4 (Alpha.3 W1.10 qualification): the application version a case must report follows the run's mode.

Adapters <= 0.4.3 required the accepted baseline string '1.4.0-alpha.2' in every mode, so the Alpha.3 candidate
(version 1.4.0-alpha.3) could not be run in candidate-source or frozen QA mode. 0.4.4: baseline source mode -> 1.4.0-alpha.2,
candidate source / frozen QA -> 1.4.0-alpha.3; archives of earlier adapters are always judged against 1.4.0-alpha.2 (their
own rule). The contract (ATA-CONTRACT-1.4.3) is unchanged; 0.4.3 archives are replayed with --legacy.
Archive part (skipped without): ATA_LEGACY43_ZIPS (adapter-0.4.3 archives pinned in review.LEGACY_ARCHIVES), ATA_FIXTURES_ZIP.
"""
import json, os, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from controller import adapter, review, x14  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG43 = [p for p in os.environ.get('ATA_LEGACY43_ZIPS', '').split(os.pathsep) if p]
LEG44 = [p for p in os.environ.get('ATA_LEGACY44_ZIPS', '').split(os.pathsep) if p]
# frozen 0.4.4 archives ran the fc01c93 QA program: its pins (outside trust anchors, the 07d7365 kit's RELEASE_HASHES.txt)
LEG44_PINS = (os.environ.get('ATA_LEGACY44_QA_SHA256'), os.environ.get('ATA_LEGACY44_TREE_SHA256'))
MODES = ('SOURCE_REAL_R_PILOT_NOT_PORTABLE', 'SOURCE_CANDIDATE_UNACCEPTED', 'FROZEN_QA_PILOT_UNACCEPTED_HOST')


def case_dir(tmp, adapter_version, mode):
    run = Path(tmp) / 'run'; d = run / 'cases' / 'ATA-001'; d.mkdir(parents=True, exist_ok=True)
    (run / 'run_manifest.json').write_text(json.dumps({'adapter': adapter_version, 'mode': mode}), encoding='utf-8')
    return d


class AppVersion144(unittest.TestCase):
    def test_versions(self):
        self.assertEqual((adapter.ADAPTER_VERSION, x14.VERSION), ('0.14.0', 'ATA-CONTRACT-1.4.3'))   # 0.5.0 - 0.14.0 keep 1.4.3
        self.assertEqual(adapter.CANDIDATE_RULE_ADAPTERS, ('0.4.4', '0.4.5', '0.5.0', '0.6.0', '0.7.0', '0.8.0', '0.9.0', '0.10.0', '0.10.1', '0.11.0', '0.11.1', '0.11.2', '0.11.3', '0.12.0', '0.12.1', '0.13.0', '0.13.1', '0.14.0'))
        self.assertEqual((adapter.BASELINE_APP_VERSION, adapter.CANDIDATE_APP_VERSION), ('1.4.0-alpha.2', '1.9.0'))   # adapter 0.14.0 (test_v0140)
        self.assertEqual({v: adapter.CANDIDATE_RULE[v] for v in ('0.4.4', '0.4.5')}, {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3'})

    def test_expected_version_by_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            want = {'SOURCE_REAL_R_PILOT_NOT_PORTABLE': '1.4.0-alpha.2', 'SOURCE_CANDIDATE_UNACCEPTED': '1.4.0-alpha.3',
                    'FROZEN_QA_PILOT_UNACCEPTED_HOST': '1.4.0-alpha.3'}
            for ver in ('0.4.4', '0.4.5'):                              # 0.4.4 introduced the rule, 0.4.5 kept it (0.5.0: test_x15)
                for mode in MODES:
                    self.assertEqual(adapter.expected_app_version(case_dir(tmp, ver, mode)), want[mode], (ver, mode))
            for old in ('0.3.3', '0.4.0', '0.4.1', '0.4.2', '0.4.3'):     # earlier adapters: their own (alpha.2) rule
                for mode in MODES:
                    self.assertEqual(adapter.expected_app_version(case_dir(tmp, old, mode)), '1.4.0-alpha.2', (old, mode))

    def test_every_version_check_uses_the_mode_rule(self):
        """No hard-coded version string is left in the case evaluators (A1, refusal, A3, 1.3 and 1.4 cases)."""
        for f in ('controller/adapter.py', 'controller/x14.py'):
            src = (ROOT / f).read_text(encoding='utf-8')
            self.assertNotIn("app_version']=='1.4.0", src.replace(' ', ''), f)
            self.assertGreaterEqual(src.count('expected_app_version(d)'), 2, f)

    def test_a_candidate_run_reporting_the_baseline_version_is_refused(self):
        """A frozen / candidate-source run of this adapter whose worker reports 1.4.0-alpha.2 (e.g. an unbumped tree)
        fails the environment check, and a baseline source run reporting 1.4.0-alpha.3 does too."""
        with tempfile.TemporaryDirectory() as tmp:
            for mode, reported in (('FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-alpha.2'),
                                   ('SOURCE_CANDIDATE_UNACCEPTED', '1.4.0-alpha.2'),
                                   ('SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.3')):
                d = case_dir(tmp, '0.4.5', mode)   # the Alpha.3 rule (0.5.0: test_x15.test_expected_version_table)
                env = {'app_version': reported, 'frozen': False}
                with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                    x14._env_checks(adapter, d, env, None, None)

    def test_frozen_controller_bundles_every_reference_file_it_reads(self):
        """The 0.4.0-0.4.3 kit spec bundled only the 1.3 files: the frozen controller stopped at X14_Case_Map.csv
        (FileNotFoundError) before any new case. Every file of every contract revision and the 1.3 files must be in the
        spec's data list, and the dynamically imported reference module in its hidden imports."""
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        from controller import contract
        files = {f for rev in x14.REVISION_FILES.values() for f in rev.values()} | set(x14.REVISION_CONTRACTS[x14.VERSION]) \
            | {x14.CONTRACT_142, x14.EXPECTED_142, contract.CONTRACT, contract.SUP1}
        for f in sorted(files):
            self.assertIn('"%s"' % Path(f).name, spec, Path(f).name)
            self.assertIn('"%s"' % Path(f).parent.name, spec, Path(f))
        self.assertIn('"build_contract_x14"', spec)
        self.assertIn('"controller.x14"', spec)

    def test_legacy_044_is_declared(self):
        L = review.LEGACY['0.4.4']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys']),
                         (x14.VERSION, 'eac9f448b99a13e49acffeb5da25c7ce2eadfcbf7cc1dad3a296dedfa03cff00', review.LEGACY['0.4.3']['manifest_keys']))
        self.assertEqual(sum(v.endswith('(0.4.4)') for v in review.LEGACY_ARCHIVES.values()), 3)

    def test_legacy_043_is_declared(self):
        L = review.LEGACY['0.4.3']
        self.assertEqual((L['contract'], L['controller_digest']),
                         (x14.VERSION, '058502b555850dba57fd880730da2e7372f1b82dc396502b082e211f39296185'))
        self.assertEqual(L['manifest_keys'], tuple(sorted(set(review._M033) | set(x14.FILES))))
        self.assertEqual(sum(v.endswith('(0.4.3)') for v in review.LEGACY_ARCHIVES.values()), 1)


class OptionalRuntime145(unittest.TestCase):
    """Adapter 0.4.5 (AUD22-06): a QA build may omit the R installer's uninstall log (it records the installing user and
    computer); if present it must still equal the accepted file, and nothing else of R/ or rlib/ may be missing or
    differ. Exercised on the controller's own run-time check with a synthetic accepted portable."""
    def _run(self, files, accepted):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp); zp = tmp / 'p.zip'
            with zipfile.ZipFile(zp, 'w') as z:
                for n, b in accepted.items():
                    z.writestr('StatExplore/' + n, b)
                z.writestr(adapter.LOCK_MEMBER, (ROOT / 'reference/Accepted_R_Package_Lock.json').read_bytes())
            base = tmp / 'q'
            files = {**files, 'rlib/packages.lock.json': (ROOT / 'reference/Accepted_R_Package_Lock.json').read_bytes()}
            for n, b in files.items():
                (base / n).parent.mkdir(parents=True, exist_ok=True); (base / n).write_bytes(b)
            (base / 'rlib').mkdir(exist_ok=True)
            try:
                return adapter.verify_runtime(zp, base / 'R/bin/x64/Rscript.exe', base / 'rlib')
            except ValueError as e:
                return str(e)

    ACC = {'R/bin/x64/Rscript.exe': b'rs', 'R/unins000.dat': b'log', 'R/unins000.exe': b'uninst', 'rlib/pkg/DESCRIPTION': b'd'}

    def test_omitted_uninstall_log_is_accepted(self):
        files = {k: v for k, v in self.ACC.items() if not k.startswith('R/unins000')}
        self.assertEqual(self._run(files, self.ACC), 3)                    # Rscript, DESCRIPTION, lock verified
        self.assertEqual(self._run(dict(self.ACC), self.ACC), 5)             # present and equal: verified too

    def test_present_but_different_uninstall_log_is_refused(self):
        self.assertIn('runtime payload mismatch R/unins000.dat', self._run({**self.ACC, 'R/unins000.dat': b'other'}, self.ACC))

    def test_any_other_missing_or_extra_runtime_file_is_still_refused(self):
        files = {k: v for k, v in self.ACC.items() if k != 'rlib/pkg/DESCRIPTION'}
        self.assertIn('runtime payload mismatch rlib/pkg/DESCRIPTION', self._run(files, self.ACC))
        self.assertIn('unexpected or missing runtime files', self._run({**self.ACC, 'R/extra.dll': b'x'}, self.ACC))
        self.assertIn('runtime payload mismatch R/unins000.dat', self._run({**self.ACC, 'R/unins000.dat': b''}, self.ACC))


@unittest.skipUnless(LEG43 and FIXT, 'ATA_LEGACY43_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy043(unittest.TestCase):
    def test_strict_refused_legacy_identical(self):
        for z in LEG43:
            with self.assertRaises(ValueError):
                review.audit(Path(z), Path(FIXT))
            out = review.audit(Path(z), Path(FIXT), legacy=True)
            self.assertEqual(out['mode'], 'LEGACY_STRICT_REPLAY'); self.assertTrue(out['consistent_with_claimed_summary'], z)
            self.assertEqual(out['cases'], json.loads(zipfile.ZipFile(z).read('summary.json')))
            self.assertEqual(x14.ACTIVE, x14.VERSION)


@unittest.skipUnless(LEG44 and FIXT, 'ATA_LEGACY44_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy044(unittest.TestCase):
    def test_strict_refused_legacy_identical(self):
        for z in LEG44:
            frozen = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))['worker_sha256'] is not None
            pins = dict(worker_sha=LEG44_PINS[0], worker_tree_sha=LEG44_PINS[1]) if frozen else {}
            if frozen:
                self.assertTrue(all(LEG44_PINS), 'ATA_LEGACY44_QA_SHA256 / ATA_LEGACY44_TREE_SHA256 needed for ' + z)
            with self.assertRaises(ValueError):
                review.audit(Path(z), Path(FIXT), **pins)
            out = review.audit(Path(z), Path(FIXT), legacy=True, **pins)
            self.assertEqual(out['mode'], 'LEGACY_STRICT_REPLAY'); self.assertTrue(out['consistent_with_claimed_summary'], z)
            self.assertEqual(out['cases'], json.loads(zipfile.ZipFile(z).read('summary.json')))


if __name__ == '__main__':
    unittest.main(verbosity=2)
