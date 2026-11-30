"""W0.01: archive selection in the owner launcher (wrong archive explained + reselect, cancel, unreadable folder/file).

Unit tests drive launcher/ata_controller.py `check` / `find` directly. The PowerShell tests dot-source the real
Run_ATA_Pilot.ps1 (functions only) with a scripted picker and the source controller, against the real pinned
archives. They need Windows PowerShell and:
  ATA_SOURCE_ZIP   accepted statexplore-1.4.0-alpha.2-source.zip
  ATA_QA_SOURCE_ZIP  statexplore-1.4.0-alpha.2-QA-ATA-source.zip (a realistic wrong pick)
Without them those tests are SKIPPED (never counted as passed).
"""
import contextlib, hashlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'launcher'))
import ata_controller as ac  # noqa: E402

SRC = os.environ.get('ATA_SOURCE_ZIP')
QASRC = os.environ.get('ATA_QA_SOURCE_ZIP')
PS = shutil.which('powershell.exe') or shutil.which('powershell')


def run(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*a)
    return rc, json.loads(buf.getvalue().strip().splitlines()[-1])


class Check(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.good = self.td / 'good.zip'; self.good.write_bytes(b'accepted bytes')
        self.bad = self.td / 'bad.zip'; self.bad.write_bytes(b'other bytes')
        h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        self.pins = {'source': h(self.good), 'portable': '0' * 64, 'fixtures': '1' * 64}
        self.p = mock.patch.object(ac, 'pins', lambda: dict(self.pins))
        self.p.start()

    def tearDown(self):
        self.p.stop(); shutil.rmtree(self.td, ignore_errors=True)

    def test_match(self):
        rc, j = run(ac.check, 'source', str(self.good))
        self.assertEqual((rc, j['ok']), (0, True))

    def test_wrong_hash_is_explained_not_accepted(self):
        rc, j = run(ac.check, 'source', str(self.bad))
        self.assertEqual((rc, j['ok']), (1, False))
        self.assertIn('does not match', j['message'])
        self.assertEqual(j['expected_name'], 'statexplore-1.4.0-alpha.2-source.zip')
        self.assertEqual(j['expected_sha256'], self.pins['source'])

    def test_expected_name_with_wrong_bytes_is_rejected(self):
        # acceptance is by SHA-256 only: the exact expected file name with other bytes is refused (FABLE-W0-G01-01)
        decoy = self.td / 'statexplore-1.4.0-alpha.2-source.zip'; decoy.write_bytes(b'not the accepted archive')
        rc, j = run(ac.check, 'source', str(decoy))
        self.assertEqual((rc, j['ok']), (1, False))
        self.assertIn('does not match', j['message'])

    def test_known_wrong_archive_is_named(self):
        qa = 'b9ea5216bb65cbc330192432af475b8581f624a02a289a402ca16a2130121acd'
        with mock.patch('controller.adapter.sha', lambda p: qa):
            rc, j = run(ac.check, 'source', str(self.bad))
        self.assertEqual(rc, 1)
        self.assertIn('QA-ATA source archive', j['message'])

    def test_archive_of_another_role(self):
        self.pins['fixtures'] = self.pins['source']; self.pins['source'] = '2' * 64
        rc, j = run(ac.check, 'source', str(self.good))
        self.assertEqual(rc, 1)
        self.assertIn('pinned fixtures archive', j['message'])

    def test_missing_and_folder(self):
        for p in (self.td / 'nope.zip', self.td):
            rc, j = run(ac.check, 'source', str(p))
            self.assertEqual((rc, j['ok']), (1, False))
            self.assertIn('not a file', j['message'])

    def test_unreadable_file(self):
        with mock.patch('controller.adapter.sha', side_effect=PermissionError(13, 'denied')):
            rc, j = run(ac.check, 'source', str(self.good))
        self.assertEqual((rc, j['ok']), (1, False))
        self.assertIn('cannot be read (PermissionError)', j['message'])

    def test_unknown_role(self):
        rc, j = run(ac.check, 'other', str(self.good))
        self.assertEqual(rc, 64)

    def test_usage_error_is_64(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ac.main(['check', 'source']), 64)


class Find(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Windows ACL')
    def test_really_inaccessible_folder_is_reported_not_fatal(self):
        # a REAL folder whose listing is denied to the current user (icacls), not a mock (FABLE-W0-G01-02)
        td = Path(tempfile.mkdtemp()); locked = td / 'locked'; locked.mkdir()
        user = os.environ['USERNAME']
        try:
            subprocess.run(['icacls', str(locked), '/deny', f'{user}:(RD)'], check=True, capture_output=True)
            rc, j = run(ac.find, str(locked))
            self.assertEqual((rc, j['found']), (0, {}))
            self.assertEqual(j['skipped'], [{'path': str(locked), 'error': 'PermissionError'}])
        finally:
            subprocess.run(['icacls', str(locked), '/remove:d', user], capture_output=True)
            shutil.rmtree(td, ignore_errors=True)

    def test_missing_folder_is_reported(self):
        rc, j = run(ac.find, str(Path(tempfile.gettempdir()) / 'ata-no-such-folder-0f69'))
        self.assertEqual((rc, j['found']), (0, {}))
        self.assertEqual(j['skipped'][0]['error'], 'FileNotFoundError')

    def test_unreadable_file_is_skipped(self):
        td = Path(tempfile.mkdtemp())
        try:
            (td / 'a.zip').write_bytes(b'x')
            with mock.patch.object(ac, 'SIZES', {1}), \
                    mock.patch('controller.adapter.sha', side_effect=PermissionError(13, 'denied')):
                rc, j = run(ac.find, str(td))
            self.assertEqual((rc, j['found']), (0, {}))
            self.assertEqual(len(j['skipped']), 1)
        finally:
            shutil.rmtree(td, ignore_errors=True)


@unittest.skipUnless(PS and SRC and QASRC and os.name == 'nt', 'Windows PowerShell + ATA_SOURCE_ZIP/ATA_QA_SOURCE_ZIP needed')
class LauncherRetry(unittest.TestCase):
    """Real launcher functions; only the dialog is scripted."""

    def ps(self, picks):
        td = Path(tempfile.mkdtemp())
        try:
            ctl = td / 'ctl.cmd'
            ctl.write_text(f'@"{sys.executable}" -X utf8 "{ROOT / "launcher" / "ata_controller.py"}" %*\r\n', encoding='ascii')
            arr = ','.join("'" + p.replace("'", "''") + "'" if p else '$null' for p in picks)
            script = td / 't.ps1'
            script.write_text(
                f". '{ROOT / 'launcher' / 'Run_ATA_Pilot.ps1'}'\n"
                f"$ctl = '{ctl}'\n"
                f"$script:queue = [System.Collections.ArrayList]@({arr})\n"
                "$picker = { param($t, $f) $x = $script:queue[0]; $script:queue.RemoveAt(0); $x }\n"
                "try { $r = Select-Archive 'source' 'accepted source' $picker; Write-Output \"RESULT=$r\"; "
                "Write-Output \"LEFT=$($script:queue.Count)\" } catch { Write-Output \"THROWN=$_\" }\n",
                encoding='utf-8-sig')
            env = dict(os.environ, PYTHONPATH=str(ROOT))
            p = subprocess.run([PS, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script)],
                               capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300, env=env)
            return p.stdout + p.stderr
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_wrong_then_right(self):
        out = self.ps([QASRC, SRC])
        self.assertIn('QA-ATA source archive', out)
        self.assertIn('attempt 2 of 5', out)
        self.assertIn('RESULT=' + SRC, out)
        self.assertIn('LEFT=0', out)

    def test_cancel_blocks_before_execution(self):
        out = self.ps([None])
        self.assertIn('THROWN=BLOCKED: cancelled while selecting', out)

    def test_wrong_then_cancel(self):
        out = self.ps([QASRC, None])
        self.assertIn('QA-ATA source archive', out)
        self.assertIn('THROWN=BLOCKED: cancelled', out)

    def test_five_wrong_picks_block(self):
        out = self.ps([QASRC] * 5)
        self.assertIn('THROWN=BLOCKED: no matching accepted source selected after 5 attempts', out)

    def test_expected_name_wrong_bytes_then_right(self):
        td = Path(tempfile.mkdtemp())
        try:
            decoy = td / 'statexplore-1.4.0-alpha.2-source.zip'; decoy.write_bytes(b'decoy')
            out = self.ps([str(decoy), SRC])
            self.assertIn('does not match the pinned archive', out)
            self.assertIn('RESULT=' + SRC, out)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_unreadable_selection_is_explained(self):
        td = Path(tempfile.mkdtemp()); f = td / 'locked.zip'; f.write_bytes(b'x' * 10); user = os.environ['USERNAME']
        try:
            subprocess.run(['icacls', str(f), '/deny', f'{user}:(R)'], check=True, capture_output=True)
            out = self.ps([str(f), SRC])
            self.assertIn('cannot be read (PermissionError)', out)
            self.assertIn('RESULT=' + SRC, out)
        finally:
            subprocess.run(['icacls', str(f), '/remove:d', user], capture_output=True)
            shutil.rmtree(td, ignore_errors=True)

    def test_inaccessible_selection_is_explained(self):
        out = self.ps([r'C:\definitely\not\here.zip', SRC])
        self.assertIn('not a file', out)
        self.assertIn('RESULT=' + SRC, out)


if __name__ == '__main__':
    unittest.main()


class FrozenControllerData(unittest.TestCase):
    def test_every_reference_file_the_controller_reads_is_bundled(self):
        """A data file missing from the PyInstaller spec breaks only the frozen kit (qa.ata.1 lock file, qa.ata.2
        Refusal_Case_Map.csv): every reference file named in controller code must be listed in the spec."""
        import re
        spec = (ROOT / 'launcher' / 'ata_controller.spec').read_text(encoding='utf-8')
        code = ''.join((ROOT / 'controller' / f).read_text(encoding='utf-8') for f in ('adapter.py', 'review.py', 'contract.py', 'display.py'))
        names = set(re.findall(r"reference/(?:[\w]+/)*([\w.-]+\.(?:csv|json))", code))
        self.assertTrue({'Refusal_Case_Map.csv', 'ATA_Contract_v1.csv', 'ATA_SUP1_expected.csv'} <= names, names)
        missing = sorted(n for n in names if n not in spec)
        self.assertEqual(missing, [], 'not bundled in launcher/ata_controller.spec')
