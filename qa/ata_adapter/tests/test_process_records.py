"""AUD-ATA4-01 process-record controls W0-PROC-01..14 (directive SX-REV4-W0W1-02, section 3.3).

The QA-ATA.4 reviewer (adapter 0.3.2) checked only that the 'worker' / 'gui' keys of process.json were present and
treated a JSON null record like an absent legacy record: both null mutations of a passing archive replayed as
'STRICT_REPLAY CONSISTENT ... All cases pass'. Adapter 0.3.3 validates the whole process record file.

Schema tests need no archive. Archive tests mutate TEST COPIES (manifest regenerated, so the review exercises semantic
validation; checksum failure is tested separately) of:
  ATA_CURRENT_ARCHIVE    fresh QA pilot archive of THIS adapter (A1 + A3), unmodified original: FROZEN in a qualification
                         run (ATA_REQUIRE_FROZEN=1, enforced by test_xver); a candidate-source archive otherwise
  ATA_CURRENT_KILLED     fresh archive of THIS adapter in which real workers were killed (SR04): frozen likewise
  ATA_QA4_ARCHIVE        the original (unredacted) QA-ATA.4 final dry-run archive ATA_Pilot_20261130_155143_340ded39.zip
  ATA_QA4_KILLED         the original QA-ATA.4 forced-termination archive ATA_Pilot_20261130_155258_23c05f7d.zip
  ATA_QA3_ARCHIVE        the original QA-ATA.3 archive (adapter 0.3.1, no process records)
  ATA_FIXTURES_ZIP       StatExplore_Permanent_Fixtures_v0.16.0.zip
Without them the archive tests are SKIPPED (never counted as passed). W0-PROC-08/09 (nonzero exit after a result,
real kill after COMPLETED) run end to end in test_negative_controls.EndToEndControls and on the SR04 archives here.
"""
import json, os, shutil, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller.adapter import (ProcessEvidenceError, _valid_record, process_records, process_failure,  # noqa: E402
                                failed_status, record_process, mark_killed, detail, load, ADAPTER_VERSION, IDS, IDS_13, REFUSAL)
from controller import review as R  # noqa: E402
from test_xver import review, rezip, jedit, runtimes, PYTHONS, FIXT, QA3  # noqa: E402

CURRENT = os.environ.get('ATA_CURRENT_ARCHIVE')
CURRENT_KILLED = os.environ.get('ATA_CURRENT_KILLED')
QA4 = os.environ.get('ATA_QA4_ARCHIVE')
QA4_KILLED = os.environ.get('ATA_QA4_KILLED')
QA4_SHA = {'ATA_Pilot_20261130_155143_340ded39.zip': '1d797ce51bb00dc9f9197d3452c799f3300632132761384abe370f8798b01de7',
           'ATA_Pilot_20261130_155258_23c05f7d.zip': '01957c2d7806f21f4be5f2b64eb4e5af241de25aa937f77dc558290c4af5eb53'}
OK = {'exit_code': 0, 'killed': False, 'reason': None}
KILLED = {'exit_code': None, 'killed': True, 'reason': 'timeout after 2 s'}


# test_xver.jedit writes the callback's return value when it is not None: mutators below return None explicitly
def never_all_pass(test, rc, out, text):
    test.assertNotEqual((rc, out and out.get('all_cases_pass')), (2, True), f'false PASS: {text[-600:]}')
    test.assertNotIn('All cases pass.', text)


class RecordSchema(unittest.TestCase):
    """W0-PROC-06 / 07 at the validator: every malformed or contradictory record is invalid evidence, never 'absent'."""

    def test_valid_records(self):
        self.assertEqual(_valid_record('worker', dict(OK)), OK)
        self.assertEqual(_valid_record('gui', dict(KILLED)), KILLED)
        self.assertEqual(_valid_record('worker', {'exit_code': 3, 'killed': False, 'reason': None})['exit_code'], 3)
        self.assertEqual(_valid_record('worker', {'exit_code': -1073741510, 'killed': False, 'reason': None})['exit_code'], -1073741510)

    def test_invalid_records(self):
        bad = [None, [], 'ok', 0, True, {},                                                   # null / non-object / empty
               {'exit_code': 0, 'killed': False},                                             # missing field
               {'exit_code': 0, 'killed': False, 'reason': None, 'extra': 1},                 # unknown field
               {'exit_code': True, 'killed': False, 'reason': None},                          # boolean is not an exit code
               {'exit_code': False, 'killed': False, 'reason': None},
               {'exit_code': '0', 'killed': False, 'reason': None},
               {'exit_code': 0.0, 'killed': False, 'reason': None},
               {'exit_code': None, 'killed': False, 'reason': None},                          # exited without a code
               {'exit_code': 0, 'killed': 'false', 'reason': None},
               {'exit_code': 0, 'killed': 0, 'reason': None},
               {'exit_code': 0, 'killed': None, 'reason': None},
               {'exit_code': 0, 'killed': False, 'reason': 'timeout after 2 s'},              # reason without a kill
               {'exit_code': 0, 'killed': True, 'reason': 'timeout after 2 s'},               # killed with an exit code
               {'exit_code': None, 'killed': True, 'reason': None},                           # kill without a reason
               {'exit_code': None, 'killed': True, 'reason': ' '},
               {'exit_code': None, 'killed': True, 'reason': 7}]
        for rec in bad:
            for kind in ('worker', 'gui'):
                with self.assertRaises(ProcessEvidenceError, msg=repr(rec)):
                    _valid_record(kind, rec)

    def test_controller_writes_only_valid_records(self):
        with tempfile.TemporaryDirectory() as td:
            proc = {}
            record_process(td, proc, 'worker', 0, False)
            record_process(td, proc, 'gui', None, True, 'timeout after 2 s')
            self.assertEqual(sorted(process_records(td, True)), ['gui', 'worker'])

    def test_w0d06_controller_owns_the_process_file(self):
        # a worker writes below the case folder: a pre-seeded or edited process.json is never merged (AUD-W0D-06)
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / 'process.json').write_text(json.dumps({'gui': OK}), encoding='utf-8')
            with self.assertRaisesRegex(ProcessEvidenceError, 'changed outside the controller'):
                record_process(td, {}, 'worker', 0, False)
        with tempfile.TemporaryDirectory() as td:
            proc = {}
            record_process(td, proc, 'worker', 0, False)
            (Path(td) / 'process.json').write_text(json.dumps({'worker': OK, 'gui': OK}), encoding='utf-8')
            with self.assertRaisesRegex(ProcessEvidenceError, 'changed outside the controller'):
                record_process(td, proc, 'gui', 0, False)

    def test_w0d03_not_started_record(self):
        rec = {'exit_code': None, 'killed': False, 'reason': 'not started: OSError: [WinError 193] not a valid Win32 application'}
        self.assertEqual(_valid_record('worker', dict(rec)), rec)
        for why in (None, 'not started: ', 'not started:', 'never ran', ' not started: x'):
            with self.assertRaises(ProcessEvidenceError, msg=why):
                _valid_record('worker', dict(rec, reason=why))

    def test_w0d06_deep_nesting_is_invalid_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / 'process.json').write_text('[' * 200000 + ']' * 200000, encoding='utf-8')
            with self.assertRaises(ProcessEvidenceError):
                process_records(td, True)
            with self.assertRaisesRegex(ValueError, 'nested too deeply'):
                load(Path(td) / 'process.json')

    def test_w0d04_detail_is_relative_to_the_case(self):
        d = Path(tempfile.gettempdir()) / 'tmpabc' / 'cases' / 'ATA-001'
        for e in (FileNotFoundError(2, 'No such file or directory', str(d / 'raw' / 'result.json')), ValueError(f'bad {d.as_posix()}/raw/x')):
            t = detail(e, d)
            self.assertNotIn('tmpabc', t)
            self.assertIn('<case>', t)


class ProcessFile(unittest.TestCase):
    """W0-PROC-02..07 and 11 at the file level, independent of any archive."""

    def setUp(self):
        self.td = Path(tempfile.mkdtemp(prefix='ata-proc-'))
        (self.td / 'raw').mkdir()
        (self.td / 'gui').mkdir()

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def write(self, data, raw=False):
        (self.td / 'process.json').write_text(data if raw else json.dumps(data), encoding='utf-8')

    def invalid(self, gui_planned=True, *kinds):
        with self.assertRaises(ProcessEvidenceError):
            process_records(self.td, gui_planned)
        for k in kinds or ('worker', 'gui'):
            with self.assertRaises(ProcessEvidenceError):
                process_failure(self.td, k)

    def test_proc01_valid(self):
        self.write({'worker': OK, 'gui': OK})
        process_records(self.td, True)
        self.assertIsNone(process_failure(self.td, 'worker'))
        self.assertIsNone(process_failure(self.td, 'gui'))

    def test_proc02_03_null_records(self):
        self.write({'worker': None, 'gui': OK}); self.invalid(True, 'worker')
        self.write({'worker': OK, 'gui': None}); self.invalid(True, 'gui')

    def test_proc04_05_missing_keys(self):
        self.write({'gui': OK}); self.invalid(True, 'worker')
        self.write({'worker': OK})
        process_records(self.td, True)                 # whether the GUI record must exist depends on the A1 outcome
        with self.assertRaises(ProcessEvidenceError):  # ... but asking for it never returns 'no failure'
            process_failure(self.td, 'gui')

    def test_proc06_missing_malformed_nonobject_empty(self):
        self.invalid(True)                                             # no file
        for raw in ('', '{', 'null', '[]', '"worker"', '{"worker": {"exit_code": 0, "killed": false, "reason": null}, "worker": null}',
                    '{"worker": {"exit_code": NaN, "killed": false, "reason": null}}'):
            self.write(raw, raw=True)
            self.invalid(True)
        self.write({}); self.invalid(True)
        self.write({'worker': {}}); self.invalid(True, 'worker')
        self.write({'worker': OK, 'gui': OK, 'other': OK})
        with self.assertRaises(ProcessEvidenceError):
            process_records(self.td, True)

    def test_proc07_types_fields_contradictions(self):
        self.write({'worker': {'exit_code': True, 'killed': False, 'reason': None}}); self.invalid(True, 'worker')
        self.write({'worker': {'exit_code': 0, 'killed': True, 'reason': 'x'}}); self.invalid(True, 'worker')
        # kill recorded but the status file does not say so (and vice versa)
        self.write({'worker': KILLED})
        with self.assertRaisesRegex(ProcessEvidenceError, 'disagree'):
            process_failure(self.td, 'worker')
        self.write({'worker': OK})
        mark_killed(self.td / 'raw/worker_status.json', 'timeout after 2 s')
        with self.assertRaisesRegex(ProcessEvidenceError, 'disagree'):
            process_failure(self.td, 'worker')

    def test_proc08_nonzero_exit_is_a_failure_not_invalid(self):
        (self.td / 'raw/worker_status.json').write_text('{"status": "COMPLETED"}', encoding='utf-8')
        (self.td / 'raw/result.json').write_text('{"status": "ok"}', encoding='utf-8')
        self.write({'worker': {'exit_code': 5, 'killed': False, 'reason': None}})
        self.assertEqual(process_failure(self.td, 'worker'), 'worker exit 5')
        self.assertEqual(failed_status(ValueError('worker exit 5'), self.td, 'raw/result.json'), 'FAIL')

    def test_w0d05_kill_reason_must_match_the_status_file(self):
        mark_killed(self.td / 'raw/worker_status.json', 'timeout after 2 s')
        self.write({'worker': dict(KILLED, reason='timeout after 600 s')})
        with self.assertRaisesRegex(ProcessEvidenceError, 'kill reason'):
            process_failure(self.td, 'worker')
        self.write({'worker': KILLED})
        self.assertEqual(process_failure(self.td, 'worker'), 'worker timeout')

    def test_w0d03_not_started_is_a_failure_with_its_reason(self):
        shutil.rmtree(self.td / 'raw'); shutil.rmtree(self.td / 'gui')     # a worker that never started wrote nothing
        self.write({'worker': {'exit_code': None, 'killed': False, 'reason': 'not started: OSError: denied'}})
        self.assertEqual(process_failure(self.td, 'worker'), 'worker not started: OSError: denied')
        self.assertEqual(failed_status(ValueError('worker not started: OSError: denied'), self.td, 'raw/result.json'), 'BLOCKED')

    def test_proc09_kill_after_completed_is_a_timeout(self):
        (self.td / 'raw/worker_status.json').write_text('{"status": "COMPLETED"}', encoding='utf-8')
        mark_killed(self.td / 'raw/worker_status.json', 'timeout after 2 s')
        self.write({'worker': KILLED})
        self.assertEqual(process_failure(self.td, 'worker'), 'worker timeout')

    def test_proc11_refusal_case_has_no_gui_record(self):
        self.write({'worker': OK, 'gui': OK})
        with self.assertRaisesRegex(ProcessEvidenceError, 'without a planned GUI run'):
            process_records(self.td, False)
        self.write({'worker': OK})
        process_records(self.td, False)

    def test_legacy_031_without_file_knows_only_the_kill(self):
        self.assertIsNone(process_failure(self.td, 'worker', required=False))
        mark_killed(self.td / 'raw/worker_status.json', 'timeout after 2 s')
        self.assertEqual(process_failure(self.td, 'worker', required=False), 'worker timeout')
        self.write({'worker': None})                       # a file that exists is validated in every mode
        with self.assertRaises(ProcessEvidenceError):
            process_failure(self.td, 'worker', required=False)

    def test_evidence_invalid_is_distinguishable(self):
        self.assertEqual(failed_status(ProcessEvidenceError('x'), self.td, 'raw/result.json'), 'EVIDENCE_INVALID')
        self.assertEqual(failed_status(ValueError('worker timeout'), self.td, 'raw/result.json'), 'BLOCKED')
        self.assertNotIn('EVIDENCE_INVALID', R.PASS_STATUS)


def review_pinned(z, args):
    """In-process review with the test copy temporarily added to the legacy archive pins (AUD-W0D-08 pins the
    historical archives by SHA-256, so a mutated copy is otherwise refused before any semantic validation). Test only:
    the reviewer has no switch or environment hook for this."""
    import contextlib, hashlib, io
    from unittest import mock
    from test_xver import frozen_args
    buf = io.StringIO()
    with mock.patch.dict(R.LEGACY_ARCHIVES, {hashlib.sha256(Path(z).read_bytes()).hexdigest(): 'test copy'}), contextlib.redirect_stdout(buf):
        rc = R.cli([str(z), FIXT, *frozen_args(z), *args])
    text = buf.getvalue()
    out = json.loads(text[text.index('{'):text.rindex('}') + 1]) if '{' in text else None
    return rc, out, text


class Mutations:
    """Mixin: mutate a test copy of SOURCE, regenerate its manifest, run the reviewer with EXTRA arguments."""
    SOURCE = None
    EXTRA = ()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='ata-proc-m-'))
        self.n = 0
        self.reset()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def reset(self):
        shutil.rmtree(self.tmp / 'run', ignore_errors=True)
        with zipfile.ZipFile(self.SOURCE) as z:
            z.extractall(self.tmp / 'run')

    def pj(self, c='ATA-001'):
        return self.tmp / 'run' / 'cases' / c / 'process.json'

    def replay(self, *extra, runtime=None):
        self.n += 1
        z = rezip(self.tmp / 'run', self.tmp / f'm{self.n}.zip')
        rc, out, text = self.run_review(z, [*self.EXTRA, *extra], runtime)
        self.reset()
        return rc, out, text

    def run_review(self, z, args, runtime):
        from test_xver import frozen_args
        rc, out, text, ver = review(z, *args, pins=frozen_args(self.SOURCE), **(runtime or dict(python=PYTHONS[0])))
        return rc, out, text


    def check_rejected(self, mutate, reason, runtime=None):
        mutate()
        rc, out, text = self.replay(runtime=runtime)
        never_all_pass(self, rc, out, text)
        self.assertIn(rc, (1, 3), text[-600:])
        self.assertIn(reason, text, text[-800:])
        return rc, out, text

    def test_proc01_positive_control(self):
        rc, out, text = self.replay()
        self.assertEqual(rc, 2, text[-600:])
        self.assertIs(out['consistent_with_claimed_summary'], True)
        self.assertIs(out['all_cases_pass'], True)
        self.assertEqual((out['anchor_checks'], out['anchor_passes']), (55, 55))
        self.assertEqual(out['process_records'], 'required and validated')

    def test_proc02_worker_null_every_runtime(self):
        for rt in runtimes():
            self.check_rejected(lambda: jedit(self.pj(), lambda d: d.__setitem__('worker', None)), 'worker process record is not an object', rt)

    def test_proc03_gui_null_every_runtime(self):
        for rt in runtimes():
            self.check_rejected(lambda: jedit(self.pj(), lambda d: d.__setitem__('gui', None)), 'GUI worker process record is not an object', rt)

    def test_proc02_03_null_in_every_case(self):
        for c in IDS[:8]:
            for k in ('worker', 'gui'):
                self.check_rejected(lambda: jedit(self.pj(c), lambda d: d.__setitem__(k, None)), 'process record is not an object')
        self.check_rejected(lambda: jedit(self.pj('ATA-R01'), lambda d: d.__setitem__('worker', None)), 'process record is not an object')

    def test_proc04_05_missing_keys(self):
        self.check_rejected(lambda: jedit(self.pj(), lambda d: [d.pop('worker'), None][1]), 'missing worker process record')
        self.check_rejected(lambda: jedit(self.pj(), lambda d: [d.pop('gui'), None][1]), 'missing GUI worker process record')

    def test_proc06_file_level(self):
        self.check_rejected(lambda: self.pj().unlink(), 'missing process record file')
        self.check_rejected(lambda: self.pj().write_text('{"worker": ', encoding='utf-8'), 'unreadable process record file')
        for raw, why in (('null', 'not an object'), ('[]', 'not an object'), ('{}', 'missing worker process record')):
            self.check_rejected(lambda: self.pj().write_text(raw, encoding='utf-8'), why)
        self.check_rejected(lambda: jedit(self.pj(), lambda d: d.__setitem__('worker', {})), 'process record fields')
        self.check_rejected(lambda: jedit(self.pj(), lambda d: d.__setitem__('worker', [0, False, None])), 'not an object')
        self.check_rejected(lambda: jedit(self.pj(), lambda d: d.__setitem__('extra', dict(OK))), 'unknown process records')

    def test_proc07_types_fields_contradictions(self):
        for mut, why in ((lambda d: d['worker'].__setitem__('exit_code', True), 'integer exit_code'),
                         (lambda d: d['worker'].__setitem__('exit_code', '0'), 'integer exit_code'),
                         (lambda d: d['worker'].__setitem__('exit_code', None), 'integer exit_code'),
                         (lambda d: d['worker'].__setitem__('killed', 'false'), 'not a boolean'),
                         (lambda d: [d['worker'].pop('reason'), None][1], 'process record fields'),
                         (lambda d: d['worker'].__setitem__('reason', 'timeout after 2 s'), 'integer exit_code and reason null'),
                         (lambda d: d['gui'].__setitem__('killed', True), 'a killed worker must have exit_code null'),
                         (lambda d: d['gui'].update(killed=True, exit_code=None, reason='timeout after 2 s'), 'disagree'),
                         (lambda d: d['worker'].__setitem__('exit_code', 1), 'worker exit 1')):
            self.check_rejected(lambda: jedit(self.pj(), mut), why)

    def test_proc11_fabricated_gui_record_on_refusal(self):
        self.check_rejected(lambda: jedit(self.pj('ATA-R01'), lambda d: d.__setitem__('gui', dict(OK))), 'without a planned GUI run')

    def test_proc14_checksum_failure_without_regenerated_manifest(self):
        z = self.tmp / 'h.zip'
        with zipfile.ZipFile(self.SOURCE) as src, zipfile.ZipFile(z, 'w') as dst:
            for i in src.infolist():
                b = src.read(i.filename)
                if i.filename == 'cases/ATA-001/process.json':
                    b = json.dumps(dict(json.loads(b), worker=None)).encode()
                dst.writestr(i, b)
        rc, out, text = self.run_review(z, list(self.EXTRA), None)
        self.assertEqual(rc, 1)
        self.assertIn('tampered artifact cases/ATA-001/process.json', text)


@unittest.skipUnless(FIXT and CURRENT, 'ATA_FIXTURES_ZIP / ATA_CURRENT_ARCHIVE not set')
class CurrentMutations(Mutations, unittest.TestCase):
    """W0-PROC-01..07, 11, 14 on fresh current evidence (strict replay)."""
    SOURCE = CURRENT

    def test_proc01_original_is_strict_consistent_every_runtime(self):
        for rt in runtimes():
            rc, out, text, ver = review(CURRENT, **rt)
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertEqual(out['mode'], 'STRICT_REPLAY')
            self.assertEqual(out['archive_adapter'], ADAPTER_VERSION)
            self.assertIs(out['all_cases_pass'], True)
            self.assertIn('All cases pass.', text)

    def test_proc14_identity_tampering_no_fallback(self):
        rc, out, text = self.check_rejected(lambda: jedit(self.tmp / 'run/run_manifest.json', lambda d: d.__setitem__('controller_digest', '0' * 64)), 'other controller code')
        self.assertEqual(rc, 1)
        for field, value, why in (('adapter', '0.3.2', 'use --legacy'), ('worker_sha256', '0' * 64, 'run mode/worker mismatch'),
                                  ('contract_sha256', '0' * 64, 'use --legacy'), ('fixture_sha256', '0' * 64, 'run contract mismatch')):
            self.check_rejected(lambda: jedit(self.tmp / 'run/run_manifest.json', lambda d: d.__setitem__(field, value)), why)
        # legacy mode never accepts the current archive or a copy relabelled 0.3.2: neither is a pinned historical archive
        # (AUD-W0D-08); behind the pin, the 0.3.2 digest check is exercised by QA4Mutations.test_proc14_legacy_digest_pin
        rc, out, text = self.replay('--legacy')
        self.assertEqual(rc, 1, text[-400:])
        self.assertIn('only the pinned historical archives', text)
        jedit(self.tmp / 'run/run_manifest.json', lambda d: d.__setitem__('adapter', '0.3.2'))
        rc, out, text = self.replay('--legacy')
        self.assertEqual(rc, 1, text[-400:])
        self.assertIn('only the pinned historical archives', text)
        jedit(self.tmp / 'run/run_manifest.json', lambda d: d.__setitem__('adapter', '0.3.2'))
        rc, out, text = review_pinned(rezip(self.tmp / 'run', self.tmp / 'p32.zip'), ['--legacy']); self.reset()
        self.assertEqual(rc, 1, text[-400:])
        self.assertIn('pinned controller digest', text)
        rc, out, text = self.replay('--rescore')
        self.assertEqual(rc, 4)
        self.assertIsNone(out['consistent_with_claimed_summary'])

    def test_w0d01_relabelled_as_older_adapter(self):
        # a current archive relabelled 0.3.1 / 0.3.0 does not escape the process-record validation (AUD-W0D-01)
        m = self.tmp / 'run/run_manifest.json'
        from controller import x14

        def as13(d):   # adapter >= 0.4.0 archives: also relabel the contract and drop the 1.4.x digests, so that the
            d['contract'] = 'ATA-CONTRACT-1.3'   # replay reaches the manifest-shape / process-record checks it targets
            for k in x14.FILES_142.keys() | x14.FILES.keys():
                d.pop(k, None)
        jedit(m, lambda d: [d.__setitem__('adapter', '0.3.1'), None][1])
        rc, out, text = self.replay('--legacy')                         # AUD-W0D-08: not a pinned historical archive
        self.assertEqual(rc, 1, text[-400:]); self.assertIn('only the pinned historical archives', text)
        # the manifest-shape checks behind the pin, exercised with the copy pinned in-process
        # BETA1-ATA-02: each relabelling must reach the safeguard it targets. as13 alone leaves the 1.5.0 ... 1.8.0
        # digests and the runtime-rule fields of a >= 0.5.0 archive, so the process-record check was never reached (the
        # replay stopped at the manifest-shape check). shaped() writes EXACTLY the fields the older adapter wrote.
        def shaped(d, keys):
            d['adapter'] = '0.3.1'; d['contract'] = 'ATA-CONTRACT-1.3'
            if 'controller_tree_sha256' in keys:
                d['controller_tree_sha256'] = d.pop('controller_digest')
            for k in set(d) - set(keys):
                d.pop(k)
            assert set(d) == set(keys), sorted(set(keys) - set(d))
        # (a) the 0.3.2 field set labelled 0.3.1 (controller_digest instead of controller_tree_sha256): only the
        #     manifest-shape safeguard (AUD-W0D-01) can refuse it
        jedit(m, lambda d: [shaped(d, R._M032), None][1])
        rc, out, text = review_pinned(rezip(self.tmp / 'run', self.tmp / 'p1.zip'), ['--legacy']); self.reset()
        self.assertEqual(rc, 1, text[-400:]); self.assertIn('adapter 0.3.1 archives have other run-manifest fields', text)
        # (b) exactly the 0.3.1 field set: the manifest-shape check passes and the process-record safeguard refuses it
        jedit(m, lambda d: [shaped(d, R._M031), None][1])
        jedit(self.pj(), lambda d: [d.pop('worker'), None][1])
        rc, out, text = review_pinned(rezip(self.tmp / 'run', self.tmp / 'p2.zip'), ['--legacy']); self.reset()
        self.assertEqual(rc, 1, text[-400:]); self.assertIn('adapter 0.3.1 archives have no process records', text)
        self.assertNotIn('other run-manifest fields', text)
        # (c) positive control of (b): the same 0.3.1 shape WITHOUT any process record file passes both checks and
        #     is refused only later (its 39 cases are not the 1.3 plan), so (b) was refused for its process records
        jedit(m, lambda d: [shaped(d, R._M031), None][1])
        for f in (self.tmp / 'run' / 'cases').glob('*/process.json'):
            f.unlink()
        rc, out, text = review_pinned(rezip(self.tmp / 'run', self.tmp / 'p3.zip'), ['--legacy']); self.reset()
        self.assertEqual(rc, 1, text[-400:]); self.assertIn('run contract mismatch', text)
        self.assertNotIn('process records', text); self.assertNotIn('other run-manifest fields', text)
        jedit(m, lambda d: [d.__setitem__('adapter', '0.3.0'), None][1])
        jedit(self.pj(), lambda d: [d.pop('worker'), None][1])
        planned = json.loads(m.read_text(encoding='utf-8'))['planned']
        if planned != IDS_13:   # adapter >= 0.4.0 archive: as a 0.3.0 archive it may only hold the 1.3 cases
            jedit(m, lambda d: [d.__setitem__('planned', list(IDS_13)), as13(d), None][2])
            for c in set(planned) - set(IDS_13):
                shutil.rmtree(self.tmp / 'run' / 'cases' / c)
            jedit(self.tmp / 'run' / 'summary.json', lambda d: d.__setitem__(slice(None), [x for x in d if x['case_id'] in IDS_13]))
        rc, out, text = self.replay('--rescore')
        self.assertEqual(rc, 4, text[-600:])
        self.assertIs(out['all_cases_pass'], False)
        self.assertEqual(next(x for x in out['cases'] if x['case_id'] == 'ATA-001')['status'], 'EVIDENCE_INVALID')
        self.assertNotIn('All cases pass.', text)

    def test_w0d02_inconsistent_replay_keeps_the_recomputed_outcome(self):
        jedit(self.pj(), lambda d: [d.pop('gui'), None][1])
        rc, out, text = self.replay()
        self.assertEqual(rc, 3, text[-600:])
        self.assertIs(out['all_cases_pass'], False)
        a1 = next(x for x in out['cases'] if x['case_id'] == 'ATA-001')
        self.assertEqual(a1['status'], 'CONTRACT_PASS', a1)               # the A1 result really recomputes as a pass
        self.assertEqual(a1['gui']['status'], 'EVIDENCE_INVALID', a1)     # ... and the A3 evidence is invalid
        self.assertIn('claimed result not verified', a1['detail'])
        self.assertEqual(out['a3_status_counts'].get('EVIDENCE_INVALID'), 1)
        # a recomputed all-pass whose claims differ is never reported as all-pass
        jedit(self.tmp / 'run/summary.json', lambda d: [d[0].__setitem__('note', 'x'), None][1])
        rc, out, text = self.replay()
        self.assertEqual(rc, 3)
        self.assertIs(out['all_cases_pass'], False)
        self.assertIn('NOT all cases pass', text)

    def test_w0d07_reviewer_note_in_the_claim_is_not_consistent(self):
        note = 'claimed result not verified: summary inconsistent with recomputed result ATA-001'
        jedit(self.tmp / 'run/summary.json', lambda d: [d[0].__setitem__('detail', note), None][1])
        rc, out, text = self.replay()
        self.assertEqual(rc, 3, text[-600:])
        self.assertIs(out['all_cases_pass'], False)

    def test_w0d09_not_started_record_beside_real_output(self):
        jedit(self.pj(), lambda d: [d.__setitem__('worker', {'exit_code': None, 'killed': False, 'reason': 'not started: OSError: x'}), None][1])
        rc, out, text = self.replay()
        never_all_pass(self, rc, out, text)
        self.assertIn('says not started, but the case folder holds output', text)

    def test_w0d11_not_started_with_output_elsewhere(self):
        # AUD-W0D-11: output in another layout (raw as a file, another folder) is also a contradiction
        import shutil as sh
        jedit(self.pj(), lambda d: [d.__setitem__('worker', {'exit_code': None, 'killed': False, 'reason': 'not started: OSError: x'}), d.pop('gui'), None][2])
        c = self.tmp / 'run' / 'cases' / 'ATA-001'
        sh.move(str(c / 'raw'), str(c / 'raw_elsewhere'))
        rc, out, text = self.replay()
        never_all_pass(self, rc, out, text)
        self.assertIn('says not started, but the case folder holds output', text)

    def test_proc_rescore_also_validates_process_records(self):
        jedit(self.pj(), lambda d: d.__setitem__('worker', None))
        rc, out, text = self.replay('--rescore')
        self.assertEqual(rc, 4)
        self.assertIs(out['all_cases_pass'], False)
        a1 = next(x for x in out['cases'] if x['case_id'] == 'ATA-001')
        self.assertEqual(a1['status'], 'EVIDENCE_INVALID', a1)


@unittest.skipUnless(FIXT and QA4, 'ATA_FIXTURES_ZIP / ATA_QA4_ARCHIVE not set')
class QA4Mutations(Mutations, unittest.TestCase):
    """The original AUD-ATA4-01 controls: the untouched QA-ATA.4 dry-run archive (adapter 0.3.2), historical replay."""
    SOURCE = QA4
    EXTRA = ('--legacy',)

    def run_review(self, z, args, runtime):   # semantic validation of mutated historical copies (see review_pinned)
        return review_pinned(z, args)

    def test_w0d08_unpinned_copy_is_refused(self):
        z = rezip(self.tmp / 'run', self.tmp / 'u.zip')          # same content, re-packed: another SHA-256
        for rt in runtimes():
            rc, out, text, ver = review(z, '--legacy', **rt)
            self.assertEqual(rc, 1, text[-400:])
            self.assertIn('only the pinned historical archives', text)

    def test_original_identity(self):
        import hashlib
        self.assertEqual(hashlib.sha256(Path(QA4).read_bytes()).hexdigest(), QA4_SHA[Path(QA4).name])

    def test_proc01_original_legacy_replay_every_runtime(self):
        for rt in runtimes():
            rc, out, text, ver = review(QA4, '--legacy', **rt)
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertEqual(out['mode'], 'LEGACY_STRICT_REPLAY')
            self.assertIn('0.3.2', out['legacy_basis'])
            self.assertIs(out['all_cases_pass'], True)
            rc, out, text, ver = review(QA4, **rt)          # never relabelled as current evidence
            self.assertEqual(rc, 1, text[-400:])
            self.assertIn('use --legacy', text)

    def test_proc14_legacy_digest_pin(self):
        rc, out, text = self.check_rejected(lambda: jedit(self.tmp / 'run/run_manifest.json', lambda d: d.__setitem__('controller_digest', '0' * 64)), 'pinned controller digest')
        self.assertEqual(rc, 1)


@unittest.skipUnless(FIXT and QA4_KILLED, 'ATA_FIXTURES_ZIP / ATA_QA4_KILLED not set')
class QA4Interrupted(unittest.TestCase):
    """W0-PROC-13: the original QA-ATA.4 forced-termination archive reproduces its truthful outcomes (historical replay):
    4 statistical passes, 3 blocked, 1 failed, 1 correct refusal, 4 blocked GUI runs."""

    def test_proc13_truthful_replay_every_runtime(self):
        outs = []
        for rt in runtimes():
            rc, out, text, ver = review(QA4_KILLED, '--legacy', **rt)
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertIs(out['consistent_with_claimed_summary'], True)
            self.assertIs(out['all_cases_pass'], False)
            self.assertEqual(out['a1_status_counts'], {'BLOCKED': 3, 'CONTRACT_PASS': 4, 'FAIL': 1, 'REFUSAL_PASS': 1})
            self.assertEqual(out['a3_status_counts'], {'BLOCKED': 4})
            outs.append(out)
        for o in outs[1:]:
            self.assertEqual(o['cases'], outs[0]['cases'])


@unittest.skipUnless(FIXT and CURRENT_KILLED, 'ATA_FIXTURES_ZIP / ATA_CURRENT_KILLED not set')
class CurrentInterrupted(unittest.TestCase):
    """W0-PROC-09 / 10 on fresh evidence: real workers killed by THIS controller (SR04, 2 s limit)."""

    def test_proc09_10_killed_and_never_started_gui(self):
        rc, out, text, ver = review(CURRENT_KILLED, python=PYTHONS[0])
        self.assertEqual(rc, 2, text[-600:])
        self.assertIs(out['all_cases_pass'], False)
        self.assertIn('NOT all cases pass', text)
        with zipfile.ZipFile(CURRENT_KILLED) as z:
            for x in out['cases']:
                pr = json.loads(z.read(f"cases/{x['case_id']}/process.json"))
                if x['case_id'] in REFUSAL:
                    self.assertNotIn('gui', pr)
                    continue
                if x['status'] in ('FAIL', 'BLOCKED'):           # W0-PROC-10: the GUI never started: no record, no GUI result
                    self.assertNotIn('gui', x)
                    self.assertNotIn('gui', pr)
                    if pr['worker']['killed']:
                        self.assertEqual(x['detail'], 'worker timeout')
                        self.assertEqual(json.loads(z.read(f"cases/{x['case_id']}/raw/worker_status.json"))['status'], 'KILLED_BY_CONTROLLER')
                if 'gui' in x and x['gui']['status'] != 'GUI_PASS':
                    self.assertTrue(pr['gui']['killed'] or pr['gui']['exit_code'] != 0, x)

    def test_proc10_fabricated_gui_record_after_failed_a1(self):
        tmp = Path(tempfile.mkdtemp(prefix='ata-proc-k-'))
        try:
            with zipfile.ZipFile(CURRENT_KILLED) as z:
                z.extractall(tmp / 'run')
            summ = json.loads((tmp / 'run/summary.json').read_text(encoding='utf-8'))
            victim = next(x['case_id'] for x in summ if x['status'] in ('FAIL', 'BLOCKED'))
            jedit(tmp / 'run/cases' / victim / 'process.json', lambda d: d.__setitem__('gui', dict(OK)))
            rc, out, text, ver = review(rezip(tmp / 'run', tmp / 'f.zip'), python=PYTHONS[0])
            never_all_pass(self, rc, out, text)
            self.assertEqual(rc, 3, text[-600:])
            v = next(x for x in out['cases'] if x['case_id'] == victim)
            self.assertEqual(v['status'], 'EVIDENCE_INVALID', v)
            self.assertIn('GUI process record present', v['detail'])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_proc09_erasing_the_kill_cannot_make_a_pass(self):
        tmp = Path(tempfile.mkdtemp(prefix='ata-proc-k-'))
        try:
            with zipfile.ZipFile(CURRENT_KILLED) as z:
                z.extractall(tmp / 'run')
            summ = json.loads((tmp / 'run/summary.json').read_text(encoding='utf-8'))
            for x in summ:
                d = tmp / 'run/cases' / x['case_id']
                pr = json.loads((d / 'process.json').read_text(encoding='utf-8'))
                if pr['worker']['killed']:
                    pr['worker'] = dict(OK)
                    (d / 'process.json').write_text(json.dumps(pr), encoding='utf-8')
                    st = json.loads((d / 'raw/worker_status.json').read_text(encoding='utf-8'))
                    (d / 'raw/worker_status.json').write_text(json.dumps(st['worker_reported'] or {'status': 'COMPLETED'}), encoding='utf-8')
            rc, out, text, ver = review(rezip(tmp / 'run', tmp / 'e.zip'), python=PYTHONS[0])
            never_all_pass(self, rc, out, text)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
