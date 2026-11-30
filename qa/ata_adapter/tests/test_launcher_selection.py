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
    def test_inaccessible_folder_is_skipped_not_fatal(self):
        with mock.patch.object(Path, 'glob', side_effect=PermissionError(13, 'denied')):
            rc, j = run(ac.find, 'C:/nowhere')
        self.assertEqual(rc, 0)
        self.assertEqual(j['found'], {})
        self.assertEqual(j['skipped'][0]['error'], 'PermissionError')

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

    def test_inaccessible_selection_is_explained(self):
        out = self.ps([r'C:\definitely\not\here.zip', SRC])
        self.assertIn('not a file', out)
        self.assertIn('RESULT=' + SRC, out)


if __name__ == '__main__':
    unittest.main()
