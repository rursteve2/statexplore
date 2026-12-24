"""FREEZE163-03 successor (runner F170 and later): contained stage processes, interruption, recovery and sealed evidence.

Standard library only (ctypes on Windows; no psutil). Reusable by the v1.7.0 kit workstream (runner FQ170); the
inherited runner.command / package_evidence of the published F151 body (and of the bound F160..F163 runners) are
unchanged history.

Inherited defects this replaces (v1.6.3 Q1, suite_g8, [WinError 1455] paging file too small):
  * runner.command tracks the stage tree by SAMPLING psutil children; observe() only catches psutil.Error, so an OSError
    from the host (WinError 8 / 1455) escapes; the `except BaseException: clean()` handler calls observe() again, which
    raises again, so the tree is never killed. The orphaned pytest tree kept writing into the stage folder.
  * package_evidence hashes the files, then re-reads them into the ZIP and verifies afterwards: a late writer gives a
    sealed package whose own SHA256SUMS does not verify (SX_F163_Q1_20261223_131144_7645feb2.zip).
  * combined.py --retry-blocked overwrites the session record of the blocked attempt (its folder stays, unsealed).

Design:
  * `run_tree` starts the stage root SUSPENDED, assigns it to a fresh Windows Job Object (KILL_ON_JOB_CLOSE, no
    breakaway) and resumes it, so every descendant is contained from its first instruction; cleanup is
    TerminateJobObject (never an image-name or PID-list kill, never a process outside the job). POSIX: a new session,
    killpg. Observation errors are recorded and never prevent cleanup; cleanup is verified (job has 0 active processes)
    before the call returns or raises. Result keys of runner.command are kept (exit, timeout, elapsed_s,
    owned_descendants_remaining_before_cleanup), so runner.score / combined.clean_proc work unchanged.
  * interruption (operator stop callback, KeyboardInterrupt, persistent observation failure, runner exception): the tree
    is killed and verified dead, then StageInterrupted (KeyboardInterrupt is re-raised, with `.sx_process`) carries the
    process record. Timeout keeps the inherited behaviour (record returned, timeout=True).
  * `seal_attempt` freezes an interrupted / blocked stage folder as adverse evidence (ATTEMPT.json + ATTEMPT_SHA256SUMS.txt)
    once its tree is dead; `begin_attempt` (resume) keeps every earlier attempt record append-only in `prior_attempts`,
    seals a still-unsealed earlier folder (hard crash) and opens a fresh retry_<hex> folder; `verify_attempts` re-checks
    every preserved attempt folder.
  * `seal_evidence` hashes each file from the same bytes it writes into the ZIP (manifest == ZIP by construction),
    verifies the ZIP, publishes it atomically (never over an existing name) and then re-hashes the folder: anything
    written after sealing is reported as `late_writes` (adverse) in the returned seal record and <zip>.seal.json.
    A stale unpublished <zip>.partial from a crash during an earlier seal is recorded (`stale_partial_removed`) and
    removed (v1.6.4 review R164-07); `verify_attempts` skips only retry_* folders the session records (R164-06).

API:
    run_tree(args, log, cwd, env, timeout, *, stop=None, poll=0.2, grace=3.0, fault=None) -> process record
    StageInterrupted(reason, process), ContainmentFailure(process)
    begin_attempt(stages, name, e) -> Path | None ; finish_attempt(stages, name, result, d) ; seal_attempt(d, status, process)
    verify_attempts(e, stages) -> list[str] (problems) ; seal_evidence(e, dst) -> seal record ; verify_sealed(zip) -> int
    pid_alive(pid) -> bool
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
import uuid
import zipfile
from pathlib import Path

VERSION = '1.0.0-F170.0-proc'
OBSERVATION_FAILURE_LIMIT = 25        # consecutive failed samples (5 s at 0.2 s) before the stage is interrupted
RETRYABLE = ('BLOCKED_OR_INTERRUPTED', 'NOT_RUN')
ATTEMPT_RECORD, ATTEMPT_SUMS = 'ATTEMPT.json', 'ATTEMPT_SHA256SUMS.txt'
WIN = os.name == 'nt'


class StageInterrupted(Exception):
    def __init__(self, reason: str, process: dict):
        super().__init__(f'stage interrupted ({reason}); process tree terminated and verified')
        self.reason, self.process = reason, process


class ContainmentFailure(RuntimeError):
    def __init__(self, process: dict):
        super().__init__(f'stage process tree still alive after cleanup: {process.get("remaining_after_cleanup")}')
        self.process = process


# ------------------------------------------------------------------------------------------------ Windows job object
if WIN:
    import ctypes
    from ctypes import wintypes as wt

    _k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    _ntdll = ctypes.WinDLL('ntdll')
    _k32.CreateJobObjectW.restype = wt.HANDLE
    _k32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wt.LPCWSTR)
    _k32.SetInformationJobObject.argtypes = (wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD)
    _k32.QueryInformationJobObject.argtypes = (wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p)
    _k32.AssignProcessToJobObject.argtypes = (wt.HANDLE, wt.HANDLE)
    _k32.TerminateJobObject.argtypes = (wt.HANDLE, wt.UINT)
    _k32.CloseHandle.argtypes = (wt.HANDLE,)
    _k32.OpenProcess.restype = wt.HANDLE
    _k32.OpenProcess.argtypes = (wt.DWORD, wt.BOOL, wt.DWORD)
    _k32.GetExitCodeProcess.argtypes = (wt.HANDLE, ctypes.POINTER(wt.DWORD))
    _ntdll.NtResumeProcess.argtypes = (wt.HANDLE,)

    class _IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ('r', 'w', 'o', 'rb', 'wb', 'ob')]

    class _BASIC_LIMIT(ctypes.Structure):
        _fields_ = [('PerProcessUserTimeLimit', ctypes.c_longlong), ('PerJobUserTimeLimit', ctypes.c_longlong),
                    ('LimitFlags', wt.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                    ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wt.DWORD),
                    ('Affinity', ctypes.c_size_t), ('PriorityClass', wt.DWORD), ('SchedulingClass', wt.DWORD)]

    class _EXT_LIMIT(ctypes.Structure):
        _fields_ = [('Basic', _BASIC_LIMIT), ('Io', _IO), ('ProcessMemoryLimit', ctypes.c_size_t),
                    ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t),
                    ('PeakJobMemoryUsed', ctypes.c_size_t)]

    class _ACCOUNTING(ctypes.Structure):
        _fields_ = [('TotalUserTime', ctypes.c_longlong), ('TotalKernelTime', ctypes.c_longlong),
                    ('ThisPeriodTotalUserTime', ctypes.c_longlong), ('ThisPeriodTotalKernelTime', ctypes.c_longlong),
                    ('TotalPageFaultCount', wt.DWORD), ('TotalProcesses', wt.DWORD), ('ActiveProcesses', wt.DWORD),
                    ('TotalTerminatedProcesses', wt.DWORD)]

    class _PIDS(ctypes.Structure):
        _fields_ = [('Assigned', wt.DWORD), ('InList', wt.DWORD), ('Ids', ctypes.c_size_t * 4096)]

    _KILL_ON_CLOSE, _SUSPENDED = 0x2000, 0x4

    def _err(what):
        e = ctypes.get_last_error()
        return OSError(e, f'{what} failed', None, e)


def pid_alive(pid: int) -> bool:
    """True when a process with this PID is running (test / diagnostic helper; never used to kill)."""
    if WIN:
        h = _k32.OpenProcess(0x1000, False, int(pid))             # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = wt.DWORD()
            return bool(_k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259     # STILL_ACTIVE
        finally:
            _k32.CloseHandle(h)
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:                                                          # a zombie is not alive
        with open(f'/proc/{int(pid)}/stat') as f:
            return f.read().split(') ', 1)[1][:1] != 'Z'
    except OSError:
        return True


class _Tree:
    """the stage root and every descendant, contained from the first instruction."""

    def __init__(self, args, out, cwd, env):
        self.job = None
        if WIN:
            self.job = _k32.CreateJobObjectW(None, None)
            if not self.job:
                raise _err('CreateJobObject')
            info = _EXT_LIMIT()
            info.Basic.LimitFlags = _KILL_ON_CLOSE
            if not _k32.SetInformationJobObject(self.job, 9, ctypes.byref(info), ctypes.sizeof(info)):
                e = _err('SetInformationJobObject'); _k32.CloseHandle(self.job); raise e
            self.p = subprocess.Popen(args, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT,
                                      stdin=subprocess.DEVNULL, creationflags=_SUSPENDED)
            if not _k32.AssignProcessToJobObject(self.job, int(self.p._handle)):
                e = _err('AssignProcessToJobObject'); self.p.kill(); self.p.wait(); _k32.CloseHandle(self.job); raise e
            if _ntdll.NtResumeProcess(int(self.p._handle)) != 0:
                self.kill(); self.close(); raise OSError('NtResumeProcess failed')
            self.containment = 'WINDOWS_JOB_OBJECT_KILL_ON_CLOSE'
        else:
            self.p = subprocess.Popen(args, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT,
                                      stdin=subprocess.DEVNULL, start_new_session=True)
            self.containment = 'POSIX_SESSION_PROCESS_GROUP'

    def sample(self) -> tuple[list[int], int]:
        """(PIDs in the tree, peak job commit bytes or 0); raises OSError when the host refuses the query."""
        if WIN:
            ids = _PIDS()
            if not _k32.QueryInformationJobObject(self.job, 3, ctypes.byref(ids), ctypes.sizeof(ids), None):
                raise _err('QueryInformationJobObject(ProcessIdList)')
            ext = _EXT_LIMIT()
            if not _k32.QueryInformationJobObject(self.job, 9, ctypes.byref(ext), ctypes.sizeof(ext), None):
                raise _err('QueryInformationJobObject(ExtendedLimit)')
            return [int(ids.Ids[i]) for i in range(ids.InList)], int(ext.PeakJobMemoryUsed)
        return ([self.p.pid] if self.active() else []), 0

    def active(self) -> int:
        if WIN:
            acc = _ACCOUNTING()
            if not _k32.QueryInformationJobObject(self.job, 1, ctypes.byref(acc), ctypes.sizeof(acc), None):
                raise _err('QueryInformationJobObject(Accounting)')
            return int(acc.ActiveProcesses)
        try:
            os.killpg(self.p.pid, 0)
        except ProcessLookupError:
            return 0
        except PermissionError:
            return 1
        return 1 if self.p.poll() is None or self._group_has_live() else 0

    def _group_has_live(self) -> bool:
        try:
            for d in os.listdir('/proc'):
                if d.isdigit():
                    with open(f'/proc/{d}/stat') as f:
                        st = f.read().split(') ', 1)[1].split()
                    if int(st[2]) == self.p.pid and st[0] != 'Z':
                        return True
        except OSError:
            return True
        return False

    def kill(self) -> None:
        """terminate exactly the contained tree."""
        if WIN:
            _k32.TerminateJobObject(self.job, 1)
        else:
            import signal
            try:
                os.killpg(self.p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def wait_empty(self, seconds: float) -> int:
        deadline = time.monotonic() + seconds
        n = 1
        while time.monotonic() < deadline:
            if self.p.poll() is not None:
                try:
                    n = self.active()
                except OSError:
                    n = 1
                if n == 0:
                    return 0
            time.sleep(0.1)
        return n

    def close(self) -> None:
        if WIN and self.job:
            _k32.CloseHandle(self.job)                 # KILL_ON_JOB_CLOSE: anything left in the job ends here too
            self.job = None


def run_tree(args, log, cwd, env, timeout, *, stop=None, poll: float = 0.2, grace: float = 3.0, fault=None) -> dict:
    """Successor of runner.command. `stop()` (optional) is polled: truthy -> interrupt (OPERATOR_STOP); it may also raise
    KeyboardInterrupt. `fault()` (tests only) is called before each sample and may raise to simulate host failures."""
    log = Path(log)
    print('Running:', log.parent.name, flush=True)
    start = time.monotonic()
    rec = {'containment': None, 'exit': None, 'timeout': False, 'interrupted': None, 'elapsed_s': None,
           'observed_peak_job_commit_bytes': 0, 'tree_pids_seen': [], 'observation_errors': [],
           'owned_descendants_remaining_before_cleanup': [], 'remaining_after_cleanup': None,
           'tracking_limit': 'job object (Windows) / process group (POSIX): every descendant is contained; '
                             'peak memory is the job commit peak, not RSS'}
    seen, pending, fails = [], None, 0
    with log.open('wb') as f:
        tree = _Tree([str(x) for x in args], f, str(cwd), env)
        rec['containment'] = tree.containment
        try:
            while tree.p.poll() is None:
                try:
                    if fault is not None:
                        fault()
                    pids, peak = tree.sample()
                    fails = 0
                    seen.extend(x for x in pids if x not in seen)
                    rec['observed_peak_job_commit_bytes'] = max(rec['observed_peak_job_commit_bytes'], peak)
                except Exception as x:                               # recorded; never blocks cleanup
                    fails += 1
                    if len(rec['observation_errors']) < 50:
                        rec['observation_errors'].append(f'{type(x).__name__}: {x}')
                    if fails >= OBSERVATION_FAILURE_LIMIT:
                        rec['interrupted'] = 'OBSERVATION_FAILURE'; break
                if time.monotonic() - start > timeout:
                    rec['timeout'] = True; break
                if stop is not None and stop():
                    rec['interrupted'] = 'OPERATOR_STOP'; break
                time.sleep(poll)
        except BaseException as x:                                   # KeyboardInterrupt, runner exception
            pending = x
            rec['interrupted'] = 'KEYBOARD_INTERRUPT' if isinstance(x, KeyboardInterrupt) else 'RUNNER_EXCEPTION'
        finally:
            try:
                if rec['interrupted'] or rec['timeout']:
                    tree.kill()
                else:                                                # normal exit: let workers stop, then contain
                    if tree.wait_empty(grace):
                        try:
                            rec['owned_descendants_remaining_before_cleanup'] = [x for x in tree.sample()[0]] or ['unlisted']
                        except OSError:
                            rec['owned_descendants_remaining_before_cleanup'] = ['unlisted']
                        tree.kill()
                left = tree.wait_empty(15)
                if left:
                    tree.kill(); left = tree.wait_empty(15)
                rec['remaining_after_cleanup'] = [] if not left else [f'{left} active process(es) in the stage job']
                try:
                    tree.p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
                rec['exit'] = tree.p.returncode
            finally:
                tree.close()
    rec['tree_pids_seen'] = seen
    rec['elapsed_s'] = time.monotonic() - start
    if rec['remaining_after_cleanup']:
        raise ContainmentFailure(rec)
    if isinstance(pending, KeyboardInterrupt):
        pending.sx_process = rec
        raise pending
    if rec['interrupted']:
        raise StageInterrupted(rec['interrupted'], rec) from pending
    return rec


# ------------------------------------------------------------------------------------------------ evidence
def _sha_file(p: Path) -> str:
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def _files(d: Path, skip=()) -> list[Path]:
    out = sorted(p for p in d.rglob('*') if p.is_file() and p.relative_to(d).as_posix() not in skip)
    if any(p.is_symlink() for p in out):
        raise ValueError('Evidence symlink')
    return out


def _dump(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + '\n', encoding='utf-8')


def seal_attempt(d, status: str, process: dict | None, note: str = '') -> dict:
    """Freeze an attempt folder as adverse evidence (call only once its tree is verified dead)."""
    d = Path(d)
    rec = {'status': status, 'note': note, 'sealed_at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'process': process}
    _dump(d / ATTEMPT_RECORD, rec)
    files = _files(d, skip=(ATTEMPT_SUMS,))
    (d / ATTEMPT_SUMS).write_text(''.join(f'{_sha_file(p)}  {p.relative_to(d).as_posix()}\n' for p in files), encoding='utf-8')
    return {**rec, 'attempt_sums_sha256': _sha_file(d / ATTEMPT_SUMS)}


def _verify_attempt_dir(d: Path, later=frozenset()) -> list[str]:
    """`later`: names of the retry_* children of `d` that the session records as later attempts (R164-06: only those
    are skipped; any other file below a retry_* folder is reported as added)."""
    sums = d / ATTEMPT_SUMS
    if not sums.is_file():
        return [f'{d.name}: not sealed']
    want = {}
    for line in sums.read_text(encoding='utf-8').splitlines():
        h, _, n = line.partition('  ')
        want[n] = h
    have = {p.relative_to(d).as_posix() for p in _files(d, skip=(ATTEMPT_SUMS,))}
    nested = {n for n in have if '/' in n and n.split('/', 1)[0] in later and n not in want}   # recorded later attempts
    probs = [f'{d.name}: missing {n}' for n in sorted(set(want) - have)]
    probs += [f'{d.name}: added {n}' for n in sorted(have - set(want) - nested)]
    probs += [f'{d.name}: changed {n}' for n in sorted(want) if n in have and _sha_file(d / n) != want[n]]
    return probs


def begin_attempt(stages: dict, name: str, e) -> Path | None:
    """Resume rule: a completed stage is never re-run (None). A retryable earlier attempt stays recorded append-only in
    `prior_attempts`; its folder is sealed now if the runner died before sealing it; the new attempt gets a fresh folder."""
    e = Path(e)
    prior = stages.get(name)
    if prior and prior.get('status') not in RETRYABLE:
        return None
    history = []
    if prior:
        history = list(prior.get('prior_attempts', []))
        last = {k: v for k, v in prior.items() if k != 'prior_attempts'}
        pd = e / last['evidence']
        if pd.is_dir() and not (pd / ATTEMPT_SUMS).is_file():
            last['sealed_at_resume'] = seal_attempt(pd, last.get('status', 'BLOCKED_OR_INTERRUPTED'), last.get('process'),
                                                    'unsealed at interruption (runner ended); sealed at resume')['attempt_sums_sha256']
        elif (pd / ATTEMPT_SUMS).is_file():
            last['attempt_sums_sha256'] = _sha_file(pd / ATTEMPT_SUMS)
        history.append(last)
    d = e / name
    d.mkdir(parents=True, exist_ok=True)
    if any(d.iterdir()):
        d = d / ('retry_' + uuid.uuid4().hex[:8])
        d.mkdir()
    stages[name] = {'status': 'BLOCKED_OR_INTERRUPTED', 'evidence': d.relative_to(e).as_posix(),
                    'note': 'started; not yet completed', 'prior_attempts': history}
    return d


def finish_attempt(stages: dict, name: str, result: dict, d, e) -> dict:
    """Record the attempt result (prior attempts kept); a non-passing attempt folder is sealed as adverse evidence."""
    d, e = Path(d), Path(e)
    history = stages.get(name, {}).get('prior_attempts', [])
    rec = dict(result, evidence=d.relative_to(e).as_posix(), prior_attempts=history)
    if rec.get('status') in RETRYABLE:
        rec['attempt_sums_sha256'] = seal_attempt(d, rec['status'], rec.get('process'), rec.get('error', ''))['attempt_sums_sha256']
    stages[name] = rec
    return rec


def verify_attempts(e, stages: dict) -> list[str]:
    """Every preserved attempt folder (earlier attempts, and the current one once it was sealed as blocked) still
    matches its seal. An attempt still running has no seal yet and is not checked."""
    e, probs = Path(e), []
    recorded = {a['evidence'] for rec in stages.values() for a in [*rec.get('prior_attempts', []), rec] if a.get('evidence')}
    for name, rec in sorted(stages.items()):
        for a in [*rec.get('prior_attempts', []), *([rec] if rec.get('attempt_sums_sha256') else [])]:
            d = e / a['evidence']
            later = frozenset(r.rsplit('/', 1)[1] for r in recorded
                              if r.startswith(a['evidence'] + '/') and r.count('/') == a['evidence'].count('/') + 1
                              and r.rsplit('/', 1)[1].startswith('retry_'))
            probs += [f'{name}: {p}' for p in (_verify_attempt_dir(d, later) if d.is_dir() else [f'{a["evidence"]} missing'])]
            want = a.get('attempt_sums_sha256') or a.get('sealed_at_resume')
            if want and (d / ATTEMPT_SUMS).is_file() and _sha_file(d / ATTEMPT_SUMS) != want:
                probs.append(f'{name}: {a["evidence"]} seal differs from the session record')
    return probs


def verify_sealed(z, name: str = 'SHA256SUMS.txt') -> int:
    """the inherited runner.verify_manifest rule: CRC, complete manifest, every member hash."""
    with zipfile.ZipFile(z) as zf:
        if zf.testzip() is not None:
            raise ValueError('Archive CRC failure')
        files = {i.filename.casefold() for i in zf.infolist() if not i.is_dir()}
        entries = {}
        for line in zf.read(name).decode('utf-8-sig').splitlines():
            if not line.strip():
                continue
            h, sep, n = line.partition('  ')
            if not sep or len(h) != 64 or n.casefold() in entries:
                raise ValueError('Malformed or duplicate manifest row')
            entries[n.casefold()] = (n, h)
        if set(entries) != files - {name.casefold()}:
            raise ValueError('Missing/extra manifest payload')
        for n, h in entries.values():
            with zf.open(n) as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() != h:
                    raise ValueError('Evidence hash mismatch: ' + n)
    return len(entries)


def seal_evidence(e, dst) -> dict:
    """Successor of runner.package_evidence: the ZIP and its SHA256SUMS.txt are built from the same bytes; published
    atomically; post-seal changes in the folder are reported, never silently packaged."""
    e, dst = Path(e), Path(dst)
    if dst.exists():
        raise FileExistsError(f'{dst} exists (evidence is never overwritten)')
    part = dst.with_name(dst.name + '.partial')
    stale = None
    if part.is_symlink() or (part.exists() and not part.is_file()):
        raise FileExistsError(f'{part} exists and is not a regular file (left for manual review)')
    if part.is_file():
        # R164-07: an unpublished build left by a crash during an earlier seal to this name (the final name does not
        # exist, so it was never published). It is recorded (size, SHA-256) in the seal record and removed.
        stale = {'name': part.name, 'bytes': part.stat().st_size, 'sha256': _sha_file(part)}
        part.unlink()
    files = _files(e, skip=('SHA256SUMS.txt',))
    rows = []
    with zipfile.ZipFile(part, 'x', zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for p in files:
            rel = p.relative_to(e).as_posix()
            data = p.read_bytes()                                     # one read: the hash is of the packaged bytes
            rows.append((hashlib.sha256(data).hexdigest(), rel))
            z.writestr(zipfile.ZipInfo.from_file(p, rel), data, zipfile.ZIP_DEFLATED)
        manifest = ''.join(f'{h}  {n}\n' for h, n in rows)
        (e / 'SHA256SUMS.txt').write_text(manifest, encoding='utf-8')
        z.writestr('SHA256SUMS.txt', manifest.encode('utf-8'), zipfile.ZIP_DEFLATED)
    entries = verify_sealed(part)
    os.rename(part, dst)                                              # refuses an existing name on Windows
    sealed = dict((n, h) for h, n in rows)
    now = {p.relative_to(e).as_posix(): p for p in _files(e, skip=('SHA256SUMS.txt',))}
    late = sorted([f'changed {n}' for n, p in now.items() if n in sealed and _sha_file(p) != sealed[n]]
                  + [f'added {n}' for n in now if n not in sealed] + [f'removed {n}' for n in sealed if n not in now])
    seal = {'archive': dst.name, 'sha256': _sha_file(dst), 'entries': entries,
            'manifest_sha256': hashlib.sha256(manifest.encode('utf-8')).hexdigest(), 'late_writes': late,
            'status': 'SEALED' if not late else 'SEALED_LATE_WRITES_DETECTED'}
    if stale:
        seal['stale_partial_removed'] = stale
    _dump(dst.with_name(dst.name + '.seal.json'), seal)
    return seal
